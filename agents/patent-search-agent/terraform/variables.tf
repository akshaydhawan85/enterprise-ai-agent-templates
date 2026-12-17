variable "aws_region" {
  description = "AWS region"
  type        = string
  default     = "us-east-1"
}

variable "environment" {
  description = "Deployment environment"
  type        = string
  default     = "staging"
}

variable "vpc_name" {
  description = "Name tag of the VPC to deploy into"
  type        = string
  default     = "example-main-vpc"
}

variable "db_instance_class" {
  description = "RDS instance class"
  type        = string
  default     = "db.t4g.medium"
}

variable "db_password" {
  description = "Database master password"
  type        = string
  sensitive   = true
}

variable "ecr_repo_url" {
  description = "ECR repository URL for backend image"
  type        = string
}

variable "bedrock_model_id" {
  description = "AWS Bedrock model ID"
  type        = string
  default     = "anthropic.claude-sonnet-4-20250514"
}

variable "task_cpu" {
  description = "ECS task CPU units"
  type        = string
  default     = "1024"
}

variable "task_memory" {
  description = "ECS task memory (MB)"
  type        = string
  default     = "2048"
}

variable "desired_count" {
  description = "Number of ECS tasks to run"
  type        = number
  default     = 2
}
