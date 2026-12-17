terraform {
  required_version = ">= 1.5"
  required_providers {
    aws = { source = "hashicorp/aws", version = "~> 5.0" }
  }
  backend "s3" {
    bucket = "example-terraform-state"
    key    = "esg-reporting-agent/terraform.tfstate"
    region = "us-east-1"
  }
}

provider "aws" {
  region = var.aws_region
  default_tags { tags = { Project = "esg-reporting-agent", ManagedBy = "terraform" } }
}

# ── VPC ───────────────────────────────────────────────────────────────────
data "aws_vpc" "main" { filter { name = "tag:Name"; values = [var.vpc_name] } }
data "aws_subnets" "private" {
  filter { name = "vpc-id"; values = [data.aws_vpc.main.id] }
  filter { name = "tag:Tier"; values = ["private"] }
}

# ── ECR ───────────────────────────────────────────────────────────────────
resource "aws_ecr_repository" "backend" {
  name                 = "esg-reporting-agent/backend"
  image_tag_mutability = "MUTABLE"
  image_scanning_configuration { scan_on_push = true }
}

resource "aws_ecr_repository" "mcp_server" {
  name                 = "esg-reporting-agent/mcp-server"
  image_tag_mutability = "MUTABLE"
  image_scanning_configuration { scan_on_push = true }
}

# ── RDS PostgreSQL ────────────────────────────────────────────────────────
resource "aws_db_subnet_group" "esg" {
  name       = "esg-reporting-db"
  subnet_ids = data.aws_subnets.private.ids
}

resource "aws_security_group" "rds" {
  name   = "esg-reporting-rds"
  vpc_id = data.aws_vpc.main.id
  ingress { from_port = 5432; to_port = 5432; protocol = "tcp"; cidr_blocks = [data.aws_vpc.main.cidr_block] }
  egress { from_port = 0; to_port = 0; protocol = "-1"; cidr_blocks = ["0.0.0.0/0"] }
}

resource "aws_db_instance" "esg" {
  identifier             = "esg-reporting"
  engine                 = "postgres"
  engine_version         = "16.4"
  instance_class         = var.db_instance_class
  allocated_storage      = 50
  max_allocated_storage  = 200
  db_name                = "esg_reporting"
  username               = "esg_admin"
  password               = var.db_password
  db_subnet_group_name   = aws_db_subnet_group.esg.name
  vpc_security_group_ids = [aws_security_group.rds.id]
  multi_az               = var.environment == "production"
  storage_encrypted      = true
  skip_final_snapshot    = var.environment != "production"
  backup_retention_period = 7
}

# ── ECS Cluster ───────────────────────────────────────────────────────────
resource "aws_ecs_cluster" "esg" {
  name = "esg-reporting"
  setting { name = "containerInsights"; value = "enabled" }
}

resource "aws_iam_role" "ecs_task" {
  name = "esg-reporting-ecs-task"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{ Action = "sts:AssumeRole", Effect = "Allow", Principal = { Service = "ecs-tasks.amazonaws.com" } }]
  })
}

resource "aws_iam_role_policy" "bedrock" {
  name = "bedrock-invoke"
  role = aws_iam_role.ecs_task.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream"]
      Resource = "arn:aws:bedrock:${var.aws_region}::foundation-model/anthropic.*"
    }]
  })
}

resource "aws_iam_role" "ecs_execution" {
  name = "esg-reporting-ecs-exec"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{ Action = "sts:AssumeRole", Effect = "Allow", Principal = { Service = "ecs-tasks.amazonaws.com" } }]
  })
}

resource "aws_iam_role_policy_attachment" "ecs_execution" {
  role       = aws_iam_role.ecs_execution.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy"
}

# ── ECS Task Definition ──────────────────────────────────────────────────
resource "aws_cloudwatch_log_group" "backend" {
  name              = "/ecs/esg-reporting/backend"
  retention_in_days = 30
}

resource "aws_ecs_task_definition" "backend" {
  family                   = "esg-reporting-backend"
  network_mode             = "awsvpc"
  requires_compatibilities = ["FARGATE"]
  cpu                      = 1024
  memory                   = 2048
  execution_role_arn       = aws_iam_role.ecs_execution.arn
  task_role_arn            = aws_iam_role.ecs_task.arn

  container_definitions = jsonencode([{
    name      = "backend"
    image     = "${aws_ecr_repository.backend.repository_url}:latest"
    essential = true
    portMappings = [{ containerPort = 8000, protocol = "tcp" }]
    environment = [
      { name = "ESG_DATABASE_URL", value = "postgresql+asyncpg://esg_admin:${var.db_password}@${aws_db_instance.esg.endpoint}/esg_reporting" },
      { name = "ESG_AWS_REGION", value = var.aws_region },
      { name = "ESG_BEDROCK_MODEL_ID", value = var.bedrock_model_id },
      { name = "ESG_LOG_LEVEL", value = "INFO" },
    ]
    secrets = [{ name = "ESG_JWT_SECRET", valueFrom = var.jwt_secret_arn }]
    logConfiguration = {
      logDriver = "awslogs"
      options   = { "awslogs-group" = aws_cloudwatch_log_group.backend.name, "awslogs-region" = var.aws_region, "awslogs-stream-prefix" = "ecs" }
    }
  }])
}

# ── ALB ───────────────────────────────────────────────────────────────────
resource "aws_security_group" "alb" {
  name   = "esg-reporting-alb"
  vpc_id = data.aws_vpc.main.id
  ingress { from_port = 443; to_port = 443; protocol = "tcp"; cidr_blocks = ["0.0.0.0/0"] }
  egress { from_port = 0; to_port = 0; protocol = "-1"; cidr_blocks = ["0.0.0.0/0"] }
}

resource "aws_lb" "esg" {
  name               = "esg-reporting"
  internal           = false
  load_balancer_type = "application"
  security_groups    = [aws_security_group.alb.id]
  subnets            = data.aws_subnets.private.ids
}

resource "aws_lb_target_group" "backend" {
  name        = "esg-backend"
  port        = 8000
  protocol    = "HTTP"
  vpc_id      = data.aws_vpc.main.id
  target_type = "ip"
  health_check { path = "/health"; interval = 30; healthy_threshold = 2; unhealthy_threshold = 3 }
}

# ── ECS Service ───────────────────────────────────────────────────────────
resource "aws_security_group" "ecs" {
  name   = "esg-reporting-ecs"
  vpc_id = data.aws_vpc.main.id
  ingress { from_port = 8000; to_port = 8000; protocol = "tcp"; security_groups = [aws_security_group.alb.id] }
  egress { from_port = 0; to_port = 0; protocol = "-1"; cidr_blocks = ["0.0.0.0/0"] }
}

resource "aws_ecs_service" "backend" {
  name            = "esg-reporting-backend"
  cluster         = aws_ecs_cluster.esg.id
  task_definition = aws_ecs_task_definition.backend.arn
  desired_count   = var.environment == "production" ? 2 : 1
  launch_type     = "FARGATE"

  network_configuration {
    subnets         = data.aws_subnets.private.ids
    security_groups = [aws_security_group.ecs.id]
  }

  load_balancer {
    target_group_arn = aws_lb_target_group.backend.arn
    container_name   = "backend"
    container_port   = 8000
  }
}
