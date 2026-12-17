variable "project_name" {
  description = "Project name used as prefix for all resources."
  type        = string
  default     = "clinical-trial-agent"
}

variable "environment" {
  description = "Deployment environment (dev, staging, production)."
  type        = string
  default     = "production"
  validation {
    condition     = contains(["dev", "staging", "production"], var.environment)
    error_message = "Environment must be dev, staging, or production."
  }
}

variable "aws_region" {
  description = "AWS region. Must be a HIPAA-eligible region."
  type        = string
  default     = "us-east-1"
}

variable "vpc_cidr" {
  description = "CIDR block for the VPC."
  type        = string
  default     = "10.0.0.0/16"
}

variable "private_subnet_cidrs" {
  description = "CIDR blocks for private subnets (PHI services)."
  type        = list(string)
  default     = ["10.0.1.0/24", "10.0.2.0/24"]
}

variable "database_subnet_cidrs" {
  description = "CIDR blocks for database subnets (isolated)."
  type        = list(string)
  default     = ["10.0.10.0/24", "10.0.11.0/24"]
}

variable "availability_zones" {
  description = "Availability zones for multi-AZ deployment."
  type        = list(string)
  default     = ["us-east-1a", "us-east-1b"]
}

# ── ECS / Fargate ───────────────────────────────────────────────────────

variable "api_cpu" {
  description = "CPU units for API task (1024 = 1 vCPU)."
  type        = number
  default     = 1024
}

variable "api_memory" {
  description = "Memory in MB for API task."
  type        = number
  default     = 2048
}

variable "api_desired_count" {
  description = "Desired number of API task instances."
  type        = number
  default     = 2
}

variable "mcp_cpu" {
  description = "CPU units for MCP server task."
  type        = number
  default     = 512
}

variable "mcp_memory" {
  description = "Memory in MB for MCP server task."
  type        = number
  default     = 1024
}

variable "mcp_desired_count" {
  description = "Desired number of MCP server instances."
  type        = number
  default     = 2
}

variable "ecr_image_tag" {
  description = "Docker image tag for deployment."
  type        = string
  default     = "latest"
}

# ── RDS ─────────────────────────────────────────────────────────────────

variable "db_instance_class" {
  description = "RDS instance class."
  type        = string
  default     = "db.r6g.large"
}

variable "db_allocated_storage" {
  description = "Allocated storage in GB."
  type        = number
  default     = 100
}

variable "db_max_allocated_storage" {
  description = "Maximum auto-scaled storage in GB."
  type        = number
  default     = 500
}

variable "db_username" {
  description = "Database master username."
  type        = string
  default     = "clinical_admin"
  sensitive   = true
}

variable "db_password" {
  description = "Database master password."
  type        = string
  sensitive   = true
}

variable "db_backup_retention_period" {
  description = "Number of days to retain automated backups."
  type        = number
  default     = 35 # HIPAA: minimum 6 years for audit, 35 days for operational backups
}

variable "db_multi_az" {
  description = "Enable Multi-AZ for RDS."
  type        = bool
  default     = true
}

# ── S3 ──────────────────────────────────────────────────────────────────

variable "s3_lifecycle_glacier_days" {
  description = "Days before transitioning audit logs to Glacier."
  type        = number
  default     = 90
}

variable "s3_lifecycle_expire_days" {
  description = "Days before expiring objects (0 = never, HIPAA requires 6+ years for audit)."
  type        = number
  default     = 2555 # ~7 years
}

# ── Bedrock ─────────────────────────────────────────────────────────────

variable "bedrock_model_id" {
  description = "Amazon Bedrock model ID."
  type        = string
  default     = "anthropic.claude-sonnet-4-20250514"
}

# ── Tags ────────────────────────────────────────────────────────────────

variable "tags" {
  description = "Common tags for all resources."
  type        = map(string)
  default = {
    Project    = "clinical-trial-agent"
    Compliance = "HIPAA"
    ManagedBy  = "Terraform"
  }
}
