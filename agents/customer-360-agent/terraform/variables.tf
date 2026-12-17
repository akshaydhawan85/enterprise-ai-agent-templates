variable "project_name" {
  description = "Project name for resource naming"
  type        = string
  default     = "customer-360"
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
  description = "AWS region for all resources"
  type        = string
  default     = "us-east-1"
}

variable "db_instance_class" {
  description = "RDS instance class"
  type        = string
  default     = "db.t3.medium"
}

variable "db_password" {
  description = "Database master password"
  type        = string
  sensitive   = true
}

variable "db_password_secret_arn" {
  description = "ARN of the Secrets Manager secret for DB password"
  type        = string
  default     = ""
}

variable "jwt_secret_arn" {
  description = "ARN of the Secrets Manager secret for JWT key"
  type        = string
  default     = ""
}

variable "bedrock_model_id" {
  description = "AWS Bedrock model ID for Claude"
  type        = string
  default     = "anthropic.claude-3-sonnet-20240229-v1:0"
}

variable "backend_cpu" {
  description = "Backend task CPU (1024 = 1 vCPU)"
  type        = number
  default     = 512
}

variable "backend_memory" {
  description = "Backend task memory in MB"
  type        = number
  default     = 1024
}

variable "backend_desired_count" {
  description = "Number of backend task replicas"
  type        = number
  default     = 2
}
