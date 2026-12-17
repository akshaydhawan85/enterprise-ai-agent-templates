variable "aws_region" {
  description = "AWS region"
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

variable "vpc_name" {
  description = "Name tag of the VPC to deploy into"
  type        = string
  default     = "example-main-vpc"
}

variable "bedrock_model_id" {
  description = "AWS Bedrock model ID for the AI agent"
  type        = string
  default     = "anthropic.claude-sonnet-4-20250514"
}

variable "backend_cpu" {
  description = "CPU units for backend Fargate task"
  type        = string
  default     = "512"
}

variable "backend_memory" {
  description = "Memory (MB) for backend Fargate task"
  type        = string
  default     = "1024"
}

variable "backend_desired_count" {
  description = "Desired number of backend task instances"
  type        = number
  default     = 2
}
