variable "aws_region" {
  description = "AWS region for deployment"
  type        = string
  default     = "us-east-1"
}

variable "environment" {
  description = "Deployment environment (dev, staging, prod)"
  type        = string
  default     = "dev"
}

variable "project_name" {
  description = "Project name for resource naming"
  type        = string
  default     = "crewai-research-agent"
}

variable "ecr_backend_image" {
  description = "ECR image URI for the backend container"
  type        = string
  default     = ""
}

variable "ecr_ui_image" {
  description = "ECR image URI for the UI container"
  type        = string
  default     = ""
}

variable "ecr_mcp_image" {
  description = "ECR image URI for the MCP server container"
  type        = string
  default     = ""
}

variable "anthropic_api_key_arn" {
  description = "ARN of Secrets Manager secret containing the Anthropic API key"
  type        = string
  default     = ""
}

variable "jwt_secret_arn" {
  description = "ARN of Secrets Manager secret containing the JWT signing secret"
  type        = string
  default     = ""
}

variable "desired_count" {
  description = "Number of ECS tasks to run"
  type        = number
  default     = 1
}

variable "cpu" {
  description = "Fargate task CPU units (256, 512, 1024, 2048, 4096)"
  type        = number
  default     = 512
}

variable "memory" {
  description = "Fargate task memory in MB"
  type        = number
  default     = 1024
}

variable "vpc_id" {
  description = "VPC ID for the ECS cluster"
  type        = string
  default     = ""
}

variable "private_subnet_ids" {
  description = "Private subnet IDs for ECS tasks"
  type        = list(string)
  default     = []
}

variable "public_subnet_ids" {
  description = "Public subnet IDs for the ALB"
  type        = list(string)
  default     = []
}
