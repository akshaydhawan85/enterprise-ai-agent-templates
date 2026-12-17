output "vpc_id" {
  description = "ID of the HIPAA-compliant VPC."
  value       = aws_vpc.main.id
}

output "private_subnet_ids" {
  description = "IDs of private subnets (PHI services)."
  value       = aws_subnet.private[*].id
}

output "database_subnet_ids" {
  description = "IDs of isolated database subnets."
  value       = aws_subnet.database[*].id
}

output "ecs_cluster_name" {
  description = "Name of the ECS Fargate cluster."
  value       = aws_ecs_cluster.main.name
}

output "ecs_cluster_arn" {
  description = "ARN of the ECS Fargate cluster."
  value       = aws_ecs_cluster.main.arn
}

output "api_service_name" {
  description = "Name of the API ECS service."
  value       = aws_ecs_service.api.name
}

output "mcp_service_name" {
  description = "Name of the MCP server ECS service."
  value       = aws_ecs_service.mcp.name
}

output "rds_endpoint" {
  description = "RDS PostgreSQL endpoint (internal only — no public access)."
  value       = aws_db_instance.main.endpoint
  sensitive   = true
}

output "rds_arn" {
  description = "ARN of the RDS instance."
  value       = aws_db_instance.main.arn
}

output "s3_bucket_name" {
  description = "Name of the HIPAA-compliant S3 bucket."
  value       = aws_s3_bucket.data.id
}

output "s3_bucket_arn" {
  description = "ARN of the S3 bucket."
  value       = aws_s3_bucket.data.arn
}

output "kms_key_arn" {
  description = "ARN of the customer-managed KMS key."
  value       = aws_kms_key.main.arn
}

output "cloudtrail_arn" {
  description = "ARN of the CloudTrail trail."
  value       = aws_cloudtrail.main.arn
}

output "s3_vpc_endpoint_id" {
  description = "ID of the S3 VPC endpoint."
  value       = aws_vpc_endpoint.s3.id
}

output "bedrock_vpc_endpoint_id" {
  description = "ID of the Bedrock VPC endpoint."
  value       = aws_vpc_endpoint.bedrock.id
}
