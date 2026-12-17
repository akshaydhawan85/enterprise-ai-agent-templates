# ---------------------------------------------------------------------------
# M&A Due Diligence Agent -- Terraform Variables
# ---------------------------------------------------------------------------

variable "aws_region" {
  description = "AWS region for all resources"
  type        = string
  default     = "us-east-1"
}

variable "environment" {
  description = "Deployment environment (e.g. production, staging)"
  type        = string
  default     = "production"
}

variable "vpc_cidr" {
  description = "CIDR block for the VPC"
  type        = string
  default     = "10.0.0.0/16"
}

variable "db_instance_class" {
  description = "RDS Aurora instance class"
  type        = string
  default     = "db.r6g.xlarge"
}

variable "ecs_api_cpu" {
  description = "CPU units for the API ECS task"
  type        = number
  default     = 1024
}

variable "ecs_api_memory" {
  description = "Memory (MiB) for the API ECS task"
  type        = number
  default     = 2048
}

variable "ecs_pipeline_cpu" {
  description = "CPU units for the pipeline worker ECS task"
  type        = number
  default     = 2048
}

variable "ecs_pipeline_memory" {
  description = "Memory (MiB) for the pipeline worker ECS task"
  type        = number
  default     = 4096
}

variable "certificate_arn" {
  description = "ACM certificate ARN for HTTPS"
  type        = string
}
