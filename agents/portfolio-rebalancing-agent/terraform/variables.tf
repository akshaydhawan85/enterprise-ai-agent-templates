variable "project_name" {
  description = "Project name used for resource naming"
  type        = string
  default     = "portfolio-rebalancing-agent"
}

variable "environment" {
  description = "Deployment environment"
  type        = string
  default     = "staging"

  validation {
    condition     = contains(["development", "staging", "production"], var.environment)
    error_message = "Environment must be development, staging, or production."
  }
}

variable "aws_region" {
  description = "AWS region"
  type        = string
  default     = "us-east-1"
}

variable "db_instance_class" {
  description = "RDS instance class"
  type        = string
  default     = "db.t3.medium"
}

variable "db_username" {
  description = "Database master username"
  type        = string
  default     = "portfolio_admin"
  sensitive   = true
}

variable "db_password" {
  description = "Database master password"
  type        = string
  sensitive   = true
}

variable "ecr_repository_url" {
  description = "ECR repository URL for backend Docker image"
  type        = string
}

variable "backend_cpu" {
  description = "CPU units for backend task"
  type        = string
  default     = "512"
}

variable "backend_memory" {
  description = "Memory (MB) for backend task"
  type        = string
  default     = "1024"
}

variable "backend_desired_count" {
  description = "Number of backend task instances"
  type        = number
  default     = 2
}
