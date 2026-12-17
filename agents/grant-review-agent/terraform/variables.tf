variable "project_name" {
  description = "Project name used for resource naming"
  type        = string
  default     = "grant-review-agent"
}

variable "aws_region" {
  description = "AWS region for deployment"
  type        = string
  default     = "us-east-1"
}

variable "environment" {
  description = "Deployment environment"
  type        = string
  default     = "development"
  validation {
    condition     = contains(["development", "staging", "production"], var.environment)
    error_message = "Environment must be development, staging, or production."
  }
}

variable "db_instance_class" {
  description = "RDS instance class"
  type        = string
  default     = "db.t3.medium"
}

variable "db_password" {
  description = "Database password"
  type        = string
  sensitive   = true
}

variable "backend_cpu" {
  description = "ECS task CPU units"
  type        = number
  default     = 512
}

variable "backend_memory" {
  description = "ECS task memory (MiB)"
  type        = number
  default     = 1024
}

variable "backend_desired_count" {
  description = "Number of backend ECS tasks"
  type        = number
  default     = 2
}
