variable "project_name" {
  description = "Project name used for resource naming"
  type        = string
  default     = "tax-compliance-agent"
}

variable "environment" {
  description = "Deployment environment (dev, staging, prod)"
  type        = string
  default     = "prod"
  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "Environment must be dev, staging, or prod."
  }
}

variable "us_region" {
  description = "AWS region for US data residency"
  type        = string
  default     = "us-east-1"
}

variable "eu_region" {
  description = "AWS region for EU data residency"
  type        = string
  default     = "eu-west-1"
}

variable "vpc_cidr_us" {
  description = "CIDR block for US VPC"
  type        = string
  default     = "10.0.0.0/16"
}

variable "vpc_cidr_eu" {
  description = "CIDR block for EU VPC"
  type        = string
  default     = "10.1.0.0/16"
}

variable "db_instance_class" {
  description = "RDS instance class"
  type        = string
  default     = "db.r6g.large"
}

variable "db_allocated_storage" {
  description = "RDS allocated storage in GB"
  type        = number
  default     = 100
}

variable "db_username" {
  description = "RDS master username"
  type        = string
  default     = "taxagent"
  sensitive   = true
}

variable "db_password" {
  description = "RDS master password"
  type        = string
  sensitive   = true
}

variable "ecs_cpu" {
  description = "ECS task CPU units (1024 = 1 vCPU)"
  type        = number
  default     = 1024
}

variable "ecs_memory" {
  description = "ECS task memory in MB"
  type        = number
  default     = 2048
}

variable "ecs_desired_count" {
  description = "Desired number of ECS tasks"
  type        = number
  default     = 2
}

variable "elasticache_node_type" {
  description = "ElastiCache node type"
  type        = string
  default     = "cache.r6g.large"
}

variable "bedrock_model_id" {
  description = "Bedrock model ID for the agent"
  type        = string
  default     = "anthropic.claude-sonnet-4-20250514"
}

variable "ecr_image_tag" {
  description = "ECR image tag to deploy"
  type        = string
  default     = "latest"
}

variable "domain_name" {
  description = "Domain name for the API (optional)"
  type        = string
  default     = ""
}

variable "tags" {
  description = "Common tags for all resources"
  type        = map(string)
  default = {
    Project     = "tax-compliance-agent"
    ManagedBy   = "terraform"
    Application = "TaxComplianceAgent"
  }
}
