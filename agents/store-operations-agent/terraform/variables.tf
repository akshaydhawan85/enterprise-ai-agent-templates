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

variable "vpc_name" {
  description = "Name tag of the VPC to deploy into"
  type        = string
  default     = "example-main-vpc"
}

# --- Database ---

variable "db_instance_class" {
  description = "RDS instance class"
  type        = string
  default     = "db.t4g.medium"
}

variable "db_username" {
  description = "Database master username"
  type        = string
  default     = "store_ops"
  sensitive   = true
}

variable "db_password" {
  description = "Database master password"
  type        = string
  sensitive   = true
}

# --- Redis ---

variable "redis_node_type" {
  description = "ElastiCache node type"
  type        = string
  default     = "cache.t4g.micro"
}

# --- ECS ---

variable "backend_image" {
  description = "Docker image for the backend service"
  type        = string
  default     = "store-ops-backend:latest"
}

variable "backend_cpu" {
  description = "CPU units for backend task (1024 = 1 vCPU)"
  type        = number
  default     = 512
}

variable "backend_memory" {
  description = "Memory in MiB for backend task"
  type        = number
  default     = 1024
}

variable "backend_desired_count" {
  description = "Number of backend task instances"
  type        = number
  default     = 2
}

# --- Bedrock ---

variable "bedrock_model_id" {
  description = "AWS Bedrock model ID"
  type        = string
  default     = "anthropic.claude-3-5-sonnet-20241022-v2:0"
}

# --- Secrets ---

variable "jwt_secret_arn" {
  description = "ARN of the Secrets Manager secret for JWT signing key"
  type        = string
}

variable "certificate_arn" {
  description = "ARN of the ACM certificate for HTTPS"
  type        = string
}
