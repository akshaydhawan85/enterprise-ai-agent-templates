variable "project_name" {
  description = "Name prefix for all resources"
  type        = string
  default     = "reg-change-agent"
}

variable "environment" {
  description = "Deployment environment (dev, staging, prod)"
  type        = string
  default     = "dev"
}

variable "aws_region" {
  description = "AWS region for all resources"
  type        = string
  default     = "us-east-1"
}

# ---------------------------------------------------------------------------
# Networking
# ---------------------------------------------------------------------------

variable "vpc_cidr" {
  description = "CIDR block for the VPC"
  type        = string
  default     = "10.0.0.0/16"
}

variable "availability_zones" {
  description = "List of AZs to use (must be at least 2)"
  type        = list(string)
  default     = ["us-east-1a", "us-east-1b"]
}

variable "public_subnet_cidrs" {
  description = "CIDR blocks for public subnets (one per AZ)"
  type        = list(string)
  default     = ["10.0.1.0/24", "10.0.2.0/24"]
}

variable "private_subnet_cidrs" {
  description = "CIDR blocks for private subnets (one per AZ)"
  type        = list(string)
  default     = ["10.0.10.0/24", "10.0.11.0/24"]
}

# ---------------------------------------------------------------------------
# ECS / Fargate
# ---------------------------------------------------------------------------

variable "api_cpu" {
  description = "CPU units for the API task (1 vCPU = 1024)"
  type        = number
  default     = 512
}

variable "api_memory" {
  description = "Memory (MiB) for the API task"
  type        = number
  default     = 1024
}

variable "api_desired_count" {
  description = "Desired number of API task instances"
  type        = number
  default     = 2
}

variable "mcp_cpu" {
  description = "CPU units for the MCP server task"
  type        = number
  default     = 256
}

variable "mcp_memory" {
  description = "Memory (MiB) for the MCP server task"
  type        = number
  default     = 512
}

variable "mcp_desired_count" {
  description = "Desired number of MCP server task instances"
  type        = number
  default     = 1
}

variable "ecr_api_image" {
  description = "ECR image URI for the Python API"
  type        = string
  default     = ""
}

variable "ecr_mcp_image" {
  description = "ECR image URI for the MCP server"
  type        = string
  default     = ""
}

# ---------------------------------------------------------------------------
# RDS
# ---------------------------------------------------------------------------

variable "db_instance_class" {
  description = "RDS instance class"
  type        = string
  default     = "db.t4g.medium"
}

variable "db_allocated_storage" {
  description = "Allocated storage in GB"
  type        = number
  default     = 20
}

variable "db_name" {
  description = "Database name"
  type        = string
  default     = "regchange"
}

variable "db_username" {
  description = "Database master username"
  type        = string
  default     = "regadmin"
  sensitive   = true
}

variable "db_password" {
  description = "Database master password"
  type        = string
  sensitive   = true
}

# ---------------------------------------------------------------------------
# ElastiCache
# ---------------------------------------------------------------------------

variable "redis_node_type" {
  description = "ElastiCache Redis node type"
  type        = string
  default     = "cache.t4g.micro"
}

variable "redis_num_cache_nodes" {
  description = "Number of Redis cache nodes"
  type        = number
  default     = 1
}

# ---------------------------------------------------------------------------
# S3
# ---------------------------------------------------------------------------

variable "s3_bucket_name" {
  description = "S3 bucket name for regulation documents"
  type        = string
  default     = "regulatory-change-agent-docs"
}

# ---------------------------------------------------------------------------
# Bedrock
# ---------------------------------------------------------------------------

variable "bedrock_model_id" {
  description = "Amazon Bedrock model ID"
  type        = string
  default     = "anthropic.claude-sonnet-4-20250514"
}

# ---------------------------------------------------------------------------
# Application secrets
# ---------------------------------------------------------------------------

variable "api_secret_key" {
  description = "Secret key for API token signing"
  type        = string
  sensitive   = true
  default     = "change-me-in-production"
}

variable "mcp_bearer_token" {
  description = "Bearer token for MCP server authentication"
  type        = string
  sensitive   = true
  default     = "change-me-mcp-token"
}

variable "sec_edgar_user_agent" {
  description = "User-Agent string for SEC EDGAR API (company name + email)"
  type        = string
  default     = "CompanyName admin@company.com"
}

# ---------------------------------------------------------------------------
# Tags
# ---------------------------------------------------------------------------

variable "tags" {
  description = "Common tags applied to all resources"
  type        = map(string)
  default = {
    Project   = "regulatory-change-agent"
    ManagedBy = "terraform"
  }
}
