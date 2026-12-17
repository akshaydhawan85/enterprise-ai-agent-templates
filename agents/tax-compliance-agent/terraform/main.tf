# =============================================================================
# Tax Compliance Agent — Multi-Region AWS Infrastructure
#
# Data residency: US data in us-east-1, EU data in eu-west-1.
# Region selection logic is at the application layer; infrastructure is
# deployed in both regions with identical topology.
# =============================================================================

terraform {
  required_version = ">= 1.6"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }

  backend "s3" {
    bucket         = "tax-compliance-terraform-state"
    key            = "infra/terraform.tfstate"
    region         = "us-east-1"
    dynamodb_table = "terraform-locks"
    encrypt        = true
  }
}

# ---------------------------------------------------------------------------
# Providers — one per region
# ---------------------------------------------------------------------------
provider "aws" {
  region = var.us_region
  alias  = "us"

  default_tags {
    tags = merge(var.tags, { Region = var.us_region, Environment = var.environment })
  }
}

provider "aws" {
  region = var.eu_region
  alias  = "eu"

  default_tags {
    tags = merge(var.tags, { Region = var.eu_region, Environment = var.environment })
  }
}

locals {
  name_prefix = "${var.project_name}-${var.environment}"
  us_azs      = ["${var.us_region}a", "${var.us_region}b", "${var.us_region}c"]
  eu_azs      = ["${var.eu_region}a", "${var.eu_region}b", "${var.eu_region}c"]
}

# =============================================================================
# ECR — shared image repository (in US region)
# =============================================================================
resource "aws_ecr_repository" "app" {
  provider = aws.us
  name     = local.name_prefix

  image_tag_mutability = "IMMUTABLE"
  image_scanning_configuration {
    scan_on_push = true
  }

  encryption_configuration {
    encryption_type = "KMS"
  }
}

resource "aws_ecr_lifecycle_policy" "app" {
  provider   = aws.us
  repository = aws_ecr_repository.app.name

  policy = jsonencode({
    rules = [{
      rulePriority = 1
      description  = "Keep last 20 images"
      selection = {
        tagStatus   = "any"
        countType   = "imageCountMoreThan"
        countNumber = 20
      }
      action = { type = "expire" }
    }]
  })
}

# =============================================================================
# VPC — US Region
# =============================================================================
resource "aws_vpc" "us_vpc" {
  provider             = aws.us
  cidr_block           = var.vpc_cidr_us
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = { Name = "${local.name_prefix}-us-vpc" }
}

resource "aws_subnet" "us_private" {
  provider          = aws.us
  count             = 3
  vpc_id            = aws_vpc.us_vpc.id
  cidr_block        = cidrsubnet(var.vpc_cidr_us, 4, count.index)
  availability_zone = local.us_azs[count.index]

  tags = { Name = "${local.name_prefix}-us-private-${count.index}" }
}

resource "aws_subnet" "us_public" {
  provider                = aws.us
  count                   = 3
  vpc_id                  = aws_vpc.us_vpc.id
  cidr_block              = cidrsubnet(var.vpc_cidr_us, 4, count.index + 3)
  availability_zone       = local.us_azs[count.index]
  map_public_ip_on_launch = true

  tags = { Name = "${local.name_prefix}-us-public-${count.index}" }
}

resource "aws_internet_gateway" "us_igw" {
  provider = aws.us
  vpc_id   = aws_vpc.us_vpc.id
  tags     = { Name = "${local.name_prefix}-us-igw" }
}

resource "aws_nat_gateway" "us_nat" {
  provider      = aws.us
  allocation_id = aws_eip.us_nat.id
  subnet_id     = aws_subnet.us_public[0].id
  tags          = { Name = "${local.name_prefix}-us-nat" }
}

resource "aws_eip" "us_nat" {
  provider = aws.us
  domain   = "vpc"
}

resource "aws_route_table" "us_public" {
  provider = aws.us
  vpc_id   = aws_vpc.us_vpc.id

  route {
    cidr_block = "0.0.0.0/0"
    gateway_id = aws_internet_gateway.us_igw.id
  }

  tags = { Name = "${local.name_prefix}-us-public-rt" }
}

resource "aws_route_table_association" "us_public" {
  provider       = aws.us
  count          = 3
  subnet_id      = aws_subnet.us_public[count.index].id
  route_table_id = aws_route_table.us_public.id
}

resource "aws_route_table" "us_private" {
  provider = aws.us
  vpc_id   = aws_vpc.us_vpc.id

  route {
    cidr_block     = "0.0.0.0/0"
    nat_gateway_id = aws_nat_gateway.us_nat.id
  }

  tags = { Name = "${local.name_prefix}-us-private-rt" }
}

resource "aws_route_table_association" "us_private" {
  provider       = aws.us
  count          = 3
  subnet_id      = aws_subnet.us_private[count.index].id
  route_table_id = aws_route_table.us_private.id
}

# =============================================================================
# VPC — EU Region
# =============================================================================
resource "aws_vpc" "eu_vpc" {
  provider             = aws.eu
  cidr_block           = var.vpc_cidr_eu
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = { Name = "${local.name_prefix}-eu-vpc" }
}

resource "aws_subnet" "eu_private" {
  provider          = aws.eu
  count             = 3
  vpc_id            = aws_vpc.eu_vpc.id
  cidr_block        = cidrsubnet(var.vpc_cidr_eu, 4, count.index)
  availability_zone = local.eu_azs[count.index]

  tags = { Name = "${local.name_prefix}-eu-private-${count.index}" }
}

resource "aws_subnet" "eu_public" {
  provider                = aws.eu
  count                   = 3
  vpc_id                  = aws_vpc.eu_vpc.id
  cidr_block              = cidrsubnet(var.vpc_cidr_eu, 4, count.index + 3)
  availability_zone       = local.eu_azs[count.index]
  map_public_ip_on_launch = true

  tags = { Name = "${local.name_prefix}-eu-public-${count.index}" }
}

resource "aws_internet_gateway" "eu_igw" {
  provider = aws.eu
  vpc_id   = aws_vpc.eu_vpc.id
  tags     = { Name = "${local.name_prefix}-eu-igw" }
}

resource "aws_nat_gateway" "eu_nat" {
  provider      = aws.eu
  allocation_id = aws_eip.eu_nat.id
  subnet_id     = aws_subnet.eu_public[0].id
  tags          = { Name = "${local.name_prefix}-eu-nat" }
}

resource "aws_eip" "eu_nat" {
  provider = aws.eu
  domain   = "vpc"
}

resource "aws_route_table" "eu_public" {
  provider = aws.eu
  vpc_id   = aws_vpc.eu_vpc.id

  route {
    cidr_block = "0.0.0.0/0"
    gateway_id = aws_internet_gateway.eu_igw.id
  }

  tags = { Name = "${local.name_prefix}-eu-public-rt" }
}

resource "aws_route_table_association" "eu_public" {
  provider       = aws.eu
  count          = 3
  subnet_id      = aws_subnet.eu_public[count.index].id
  route_table_id = aws_route_table.eu_public.id
}

resource "aws_route_table" "eu_private" {
  provider = aws.eu
  vpc_id   = aws_vpc.eu_vpc.id

  route {
    cidr_block     = "0.0.0.0/0"
    nat_gateway_id = aws_nat_gateway.eu_nat.id
  }

  tags = { Name = "${local.name_prefix}-eu-private-rt" }
}

resource "aws_route_table_association" "eu_private" {
  provider       = aws.eu
  count          = 3
  subnet_id      = aws_subnet.eu_private[count.index].id
  route_table_id = aws_route_table.eu_private.id
}

# =============================================================================
# Security Groups
# =============================================================================
resource "aws_security_group" "us_ecs" {
  provider    = aws.us
  name_prefix = "${local.name_prefix}-us-ecs-"
  vpc_id      = aws_vpc.us_vpc.id

  ingress {
    from_port       = 8000
    to_port         = 8000
    protocol        = "tcp"
    security_groups = [aws_security_group.us_alb.id]
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_security_group" "us_alb" {
  provider    = aws.us
  name_prefix = "${local.name_prefix}-us-alb-"
  vpc_id      = aws_vpc.us_vpc.id

  ingress {
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  ingress {
    from_port   = 80
    to_port     = 80
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_security_group" "us_rds" {
  provider    = aws.us
  name_prefix = "${local.name_prefix}-us-rds-"
  vpc_id      = aws_vpc.us_vpc.id

  ingress {
    from_port       = 5432
    to_port         = 5432
    protocol        = "tcp"
    security_groups = [aws_security_group.us_ecs.id]
  }
}

resource "aws_security_group" "us_redis" {
  provider    = aws.us
  name_prefix = "${local.name_prefix}-us-redis-"
  vpc_id      = aws_vpc.us_vpc.id

  ingress {
    from_port       = 6379
    to_port         = 6379
    protocol        = "tcp"
    security_groups = [aws_security_group.us_ecs.id]
  }
}

# EU security groups (mirror US)
resource "aws_security_group" "eu_ecs" {
  provider    = aws.eu
  name_prefix = "${local.name_prefix}-eu-ecs-"
  vpc_id      = aws_vpc.eu_vpc.id

  ingress {
    from_port       = 8000
    to_port         = 8000
    protocol        = "tcp"
    security_groups = [aws_security_group.eu_alb.id]
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_security_group" "eu_alb" {
  provider    = aws.eu
  name_prefix = "${local.name_prefix}-eu-alb-"
  vpc_id      = aws_vpc.eu_vpc.id

  ingress {
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  ingress {
    from_port   = 80
    to_port     = 80
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_security_group" "eu_rds" {
  provider    = aws.eu
  name_prefix = "${local.name_prefix}-eu-rds-"
  vpc_id      = aws_vpc.eu_vpc.id

  ingress {
    from_port       = 5432
    to_port         = 5432
    protocol        = "tcp"
    security_groups = [aws_security_group.eu_ecs.id]
  }
}

resource "aws_security_group" "eu_redis" {
  provider    = aws.eu
  name_prefix = "${local.name_prefix}-eu-redis-"
  vpc_id      = aws_vpc.eu_vpc.id

  ingress {
    from_port       = 6379
    to_port         = 6379
    protocol        = "tcp"
    security_groups = [aws_security_group.eu_ecs.id]
  }
}

# =============================================================================
# RDS — PostgreSQL (US)
# =============================================================================
resource "aws_db_subnet_group" "us_db" {
  provider   = aws.us
  name       = "${local.name_prefix}-us-db"
  subnet_ids = aws_subnet.us_private[*].id
}

resource "aws_db_instance" "us_postgres" {
  provider                = aws.us
  identifier              = "${local.name_prefix}-us-pg"
  engine                  = "postgres"
  engine_version          = "16.4"
  instance_class          = var.db_instance_class
  allocated_storage       = var.db_allocated_storage
  max_allocated_storage   = var.db_allocated_storage * 2
  storage_encrypted       = true
  db_name                 = "taxagent"
  username                = var.db_username
  password                = var.db_password
  db_subnet_group_name    = aws_db_subnet_group.us_db.name
  vpc_security_group_ids  = [aws_security_group.us_rds.id]
  multi_az                = true
  backup_retention_period = 30
  deletion_protection     = true
  skip_final_snapshot     = false
  final_snapshot_identifier = "${local.name_prefix}-us-final"

  performance_insights_enabled = true
  monitoring_interval          = 60
  monitoring_role_arn          = aws_iam_role.rds_monitoring.arn
}

# RDS — PostgreSQL (EU)
resource "aws_db_subnet_group" "eu_db" {
  provider   = aws.eu
  name       = "${local.name_prefix}-eu-db"
  subnet_ids = aws_subnet.eu_private[*].id
}

resource "aws_db_instance" "eu_postgres" {
  provider                = aws.eu
  identifier              = "${local.name_prefix}-eu-pg"
  engine                  = "postgres"
  engine_version          = "16.4"
  instance_class          = var.db_instance_class
  allocated_storage       = var.db_allocated_storage
  max_allocated_storage   = var.db_allocated_storage * 2
  storage_encrypted       = true
  db_name                 = "taxagent"
  username                = var.db_username
  password                = var.db_password
  db_subnet_group_name    = aws_db_subnet_group.eu_db.name
  vpc_security_group_ids  = [aws_security_group.eu_rds.id]
  multi_az                = true
  backup_retention_period = 30
  deletion_protection     = true
  skip_final_snapshot     = false
  final_snapshot_identifier = "${local.name_prefix}-eu-final"

  performance_insights_enabled = true
  monitoring_interval          = 60
  monitoring_role_arn          = aws_iam_role.rds_monitoring.arn
}

# =============================================================================
# ElastiCache — Redis
# =============================================================================
resource "aws_elasticache_subnet_group" "us_redis" {
  provider   = aws.us
  name       = "${local.name_prefix}-us-redis"
  subnet_ids = aws_subnet.us_private[*].id
}

resource "aws_elasticache_replication_group" "us_redis" {
  provider                   = aws.us
  replication_group_id       = "${local.name_prefix}-us"
  description                = "Tax Compliance Agent Redis — US"
  node_type                  = var.elasticache_node_type
  num_cache_clusters         = 2
  engine                     = "redis"
  engine_version             = "7.1"
  port                       = 6379
  subnet_group_name          = aws_elasticache_subnet_group.us_redis.name
  security_group_ids         = [aws_security_group.us_redis.id]
  at_rest_encryption_enabled = true
  transit_encryption_enabled = true
  automatic_failover_enabled = true
}

resource "aws_elasticache_subnet_group" "eu_redis" {
  provider   = aws.eu
  name       = "${local.name_prefix}-eu-redis"
  subnet_ids = aws_subnet.eu_private[*].id
}

resource "aws_elasticache_replication_group" "eu_redis" {
  provider                   = aws.eu
  replication_group_id       = "${local.name_prefix}-eu"
  description                = "Tax Compliance Agent Redis — EU"
  node_type                  = var.elasticache_node_type
  num_cache_clusters         = 2
  engine                     = "redis"
  engine_version             = "7.1"
  port                       = 6379
  subnet_group_name          = aws_elasticache_subnet_group.eu_redis.name
  security_group_ids         = [aws_security_group.eu_redis.id]
  at_rest_encryption_enabled = true
  transit_encryption_enabled = true
  automatic_failover_enabled = true
}

# =============================================================================
# S3 — Evidence Document Storage
# =============================================================================
resource "aws_s3_bucket" "us_evidence" {
  provider = aws.us
  bucket   = "${local.name_prefix}-evidence-us"
}

resource "aws_s3_bucket_versioning" "us_evidence" {
  provider = aws.us
  bucket   = aws_s3_bucket.us_evidence.id
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "us_evidence" {
  provider = aws.us
  bucket   = aws_s3_bucket.us_evidence.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "aws:kms"
    }
    bucket_key_enabled = true
  }
}

resource "aws_s3_bucket_public_access_block" "us_evidence" {
  provider                = aws.us
  bucket                  = aws_s3_bucket.us_evidence.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket" "eu_evidence" {
  provider = aws.eu
  bucket   = "${local.name_prefix}-evidence-eu"
}

resource "aws_s3_bucket_versioning" "eu_evidence" {
  provider = aws.eu
  bucket   = aws_s3_bucket.eu_evidence.id
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "eu_evidence" {
  provider = aws.eu
  bucket   = aws_s3_bucket.eu_evidence.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "aws:kms"
    }
    bucket_key_enabled = true
  }
}

resource "aws_s3_bucket_public_access_block" "eu_evidence" {
  provider                = aws.eu
  bucket                  = aws_s3_bucket.eu_evidence.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

# =============================================================================
# IAM — ECS Task Role with Bedrock, S3, RDS access
# =============================================================================
resource "aws_iam_role" "ecs_task_role" {
  provider = aws.us
  name     = "${local.name_prefix}-ecs-task"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action = "sts:AssumeRole"
      Effect = "Allow"
      Principal = { Service = "ecs-tasks.amazonaws.com" }
    }]
  })
}

resource "aws_iam_role_policy" "ecs_bedrock" {
  provider = aws.us
  name     = "bedrock-access"
  role     = aws_iam_role.ecs_task_role.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "bedrock:InvokeModel",
          "bedrock:InvokeModelWithResponseStream",
          "bedrock:Converse",
          "bedrock:ConverseStream"
        ]
        Resource = "arn:aws:bedrock:*::foundation-model/${var.bedrock_model_id}"
      },
      {
        Effect = "Allow"
        Action = [
          "s3:GetObject",
          "s3:PutObject",
          "s3:ListBucket",
          "s3:GetObjectVersion",
          "s3:ListBucketVersions"
        ]
        Resource = [
          aws_s3_bucket.us_evidence.arn,
          "${aws_s3_bucket.us_evidence.arn}/*",
          aws_s3_bucket.eu_evidence.arn,
          "${aws_s3_bucket.eu_evidence.arn}/*"
        ]
      }
    ]
  })
}

resource "aws_iam_role" "ecs_execution_role" {
  provider = aws.us
  name     = "${local.name_prefix}-ecs-execution"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action = "sts:AssumeRole"
      Effect = "Allow"
      Principal = { Service = "ecs-tasks.amazonaws.com" }
    }]
  })
}

resource "aws_iam_role_policy_attachment" "ecs_execution" {
  provider   = aws.us
  role       = aws_iam_role.ecs_execution_role.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy"
}

resource "aws_iam_role" "rds_monitoring" {
  provider = aws.us
  name     = "${local.name_prefix}-rds-monitoring"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action = "sts:AssumeRole"
      Effect = "Allow"
      Principal = { Service = "monitoring.rds.amazonaws.com" }
    }]
  })
}

resource "aws_iam_role_policy_attachment" "rds_monitoring" {
  provider   = aws.us
  role       = aws_iam_role.rds_monitoring.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AmazonRDSEnhancedMonitoringRole"
}

# =============================================================================
# ECS — Fargate Cluster & Service (US)
# =============================================================================
resource "aws_ecs_cluster" "us_cluster" {
  provider = aws.us
  name     = "${local.name_prefix}-us"

  setting {
    name  = "containerInsights"
    value = "enabled"
  }
}

resource "aws_cloudwatch_log_group" "us_ecs" {
  provider          = aws.us
  name              = "/ecs/${local.name_prefix}-us"
  retention_in_days = 90
}

resource "aws_ecs_task_definition" "us_api" {
  provider                 = aws.us
  family                   = "${local.name_prefix}-us-api"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = var.ecs_cpu
  memory                   = var.ecs_memory
  execution_role_arn       = aws_iam_role.ecs_execution_role.arn
  task_role_arn            = aws_iam_role.ecs_task_role.arn

  container_definitions = jsonencode([{
    name  = "api"
    image = "${aws_ecr_repository.app.repository_url}:${var.ecr_image_tag}"

    portMappings = [{
      containerPort = 8000
      protocol      = "tcp"
    }]

    environment = [
      { name = "AWS_REGION", value = var.us_region },
      { name = "BEDROCK_MODEL_ID", value = var.bedrock_model_id },
      { name = "S3_BUCKET_NAME", value = aws_s3_bucket.us_evidence.id },
      { name = "S3_REGION", value = var.us_region },
    ]

    secrets = [
      {
        name      = "DATABASE_URL"
        valueFrom = "arn:aws:ssm:${var.us_region}:*:parameter/${local.name_prefix}/us/database-url"
      },
      {
        name      = "REDIS_URL"
        valueFrom = "arn:aws:ssm:${var.us_region}:*:parameter/${local.name_prefix}/us/redis-url"
      },
    ]

    logConfiguration = {
      logDriver = "awslogs"
      options = {
        "awslogs-group"         = aws_cloudwatch_log_group.us_ecs.name
        "awslogs-region"        = var.us_region
        "awslogs-stream-prefix" = "api"
      }
    }

    healthCheck = {
      command     = ["CMD-SHELL", "curl -f http://localhost:8000/health || exit 1"]
      interval    = 30
      timeout     = 5
      retries     = 3
      startPeriod = 15
    }
  }])
}

resource "aws_ecs_service" "us_api" {
  provider        = aws.us
  name            = "${local.name_prefix}-us-api"
  cluster         = aws_ecs_cluster.us_cluster.id
  task_definition = aws_ecs_task_definition.us_api.arn
  desired_count   = var.ecs_desired_count
  launch_type     = "FARGATE"

  network_configuration {
    subnets         = aws_subnet.us_private[*].id
    security_groups = [aws_security_group.us_ecs.id]
  }

  load_balancer {
    target_group_arn = aws_lb_target_group.us_api.arn
    container_name   = "api"
    container_port   = 8000
  }

  deployment_circuit_breaker {
    enable   = true
    rollback = true
  }
}

# =============================================================================
# ECS — Fargate Cluster & Service (EU)
# =============================================================================
resource "aws_ecs_cluster" "eu_cluster" {
  provider = aws.eu
  name     = "${local.name_prefix}-eu"

  setting {
    name  = "containerInsights"
    value = "enabled"
  }
}

resource "aws_cloudwatch_log_group" "eu_ecs" {
  provider          = aws.eu
  name              = "/ecs/${local.name_prefix}-eu"
  retention_in_days = 90
}

resource "aws_ecs_task_definition" "eu_api" {
  provider                 = aws.eu
  family                   = "${local.name_prefix}-eu-api"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = var.ecs_cpu
  memory                   = var.ecs_memory
  execution_role_arn       = aws_iam_role.ecs_execution_role.arn
  task_role_arn            = aws_iam_role.ecs_task_role.arn

  container_definitions = jsonencode([{
    name  = "api"
    image = "${aws_ecr_repository.app.repository_url}:${var.ecr_image_tag}"

    portMappings = [{
      containerPort = 8000
      protocol      = "tcp"
    }]

    environment = [
      { name = "AWS_REGION", value = var.eu_region },
      { name = "BEDROCK_MODEL_ID", value = var.bedrock_model_id },
      { name = "S3_BUCKET_NAME", value = aws_s3_bucket.eu_evidence.id },
      { name = "S3_REGION", value = var.eu_region },
    ]

    secrets = [
      {
        name      = "DATABASE_URL"
        valueFrom = "arn:aws:ssm:${var.eu_region}:*:parameter/${local.name_prefix}/eu/database-url"
      },
      {
        name      = "REDIS_URL"
        valueFrom = "arn:aws:ssm:${var.eu_region}:*:parameter/${local.name_prefix}/eu/redis-url"
      },
    ]

    logConfiguration = {
      logDriver = "awslogs"
      options = {
        "awslogs-group"         = aws_cloudwatch_log_group.eu_ecs.name
        "awslogs-region"        = var.eu_region
        "awslogs-stream-prefix" = "api"
      }
    }

    healthCheck = {
      command     = ["CMD-SHELL", "curl -f http://localhost:8000/health || exit 1"]
      interval    = 30
      timeout     = 5
      retries     = 3
      startPeriod = 15
    }
  }])
}

resource "aws_ecs_service" "eu_api" {
  provider        = aws.eu
  name            = "${local.name_prefix}-eu-api"
  cluster         = aws_ecs_cluster.eu_cluster.id
  task_definition = aws_ecs_task_definition.eu_api.arn
  desired_count   = var.ecs_desired_count
  launch_type     = "FARGATE"

  network_configuration {
    subnets         = aws_subnet.eu_private[*].id
    security_groups = [aws_security_group.eu_ecs.id]
  }

  load_balancer {
    target_group_arn = aws_lb_target_group.eu_api.arn
    container_name   = "api"
    container_port   = 8000
  }

  deployment_circuit_breaker {
    enable   = true
    rollback = true
  }
}

# =============================================================================
# ALB — US
# =============================================================================
resource "aws_lb" "us_alb" {
  provider           = aws.us
  name               = "${local.name_prefix}-us"
  internal           = false
  load_balancer_type = "application"
  security_groups    = [aws_security_group.us_alb.id]
  subnets            = aws_subnet.us_public[*].id

  enable_deletion_protection = true
}

resource "aws_lb_target_group" "us_api" {
  provider    = aws.us
  name        = "${local.name_prefix}-us-api"
  port        = 8000
  protocol    = "HTTP"
  vpc_id      = aws_vpc.us_vpc.id
  target_type = "ip"

  health_check {
    path                = "/health"
    interval            = 30
    timeout             = 5
    healthy_threshold   = 2
    unhealthy_threshold = 3
  }
}

resource "aws_lb_listener" "us_http" {
  provider          = aws.us
  load_balancer_arn = aws_lb.us_alb.arn
  port              = 80
  protocol          = "HTTP"

  default_action {
    type = "redirect"
    redirect {
      port        = "443"
      protocol    = "HTTPS"
      status_code = "HTTP_301"
    }
  }
}

# =============================================================================
# ALB — EU
# =============================================================================
resource "aws_lb" "eu_alb" {
  provider           = aws.eu
  name               = "${local.name_prefix}-eu"
  internal           = false
  load_balancer_type = "application"
  security_groups    = [aws_security_group.eu_alb.id]
  subnets            = aws_subnet.eu_public[*].id

  enable_deletion_protection = true
}

resource "aws_lb_target_group" "eu_api" {
  provider    = aws.eu
  name        = "${local.name_prefix}-eu-api"
  port        = 8000
  protocol    = "HTTP"
  vpc_id      = aws_vpc.eu_vpc.id
  target_type = "ip"

  health_check {
    path                = "/health"
    interval            = 30
    timeout             = 5
    healthy_threshold   = 2
    unhealthy_threshold = 3
  }
}

resource "aws_lb_listener" "eu_http" {
  provider          = aws.eu
  load_balancer_arn = aws_lb.eu_alb.arn
  port              = 80
  protocol          = "HTTP"

  default_action {
    type = "redirect"
    redirect {
      port        = "443"
      protocol    = "HTTPS"
      status_code = "HTTP_301"
    }
  }
}
