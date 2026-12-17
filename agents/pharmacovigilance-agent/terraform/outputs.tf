output "vpc_id" {
  description = "VPC ID"
  value       = aws_vpc.main.id
}

output "alb_dns_name" {
  description = "Application Load Balancer DNS name"
  value       = aws_lb.main.dns_name
}

output "api_url" {
  description = "PV Agent API base URL"
  value       = "https://${aws_lb.main.dns_name}"
}

output "rds_endpoint" {
  description = "RDS Aurora PostgreSQL endpoint"
  value       = aws_rds_cluster.main.endpoint
  sensitive   = true
}

output "redis_endpoint" {
  description = "ElastiCache Redis endpoint"
  value       = aws_elasticache_replication_group.main.primary_endpoint_address
  sensitive   = true
}

output "ecr_api_url" {
  description = "ECR repository URL for the API image"
  value       = aws_ecr_repository.api.repository_url
}

output "ecr_mcp_url" {
  description = "ECR repository URL for the MCP server image"
  value       = aws_ecr_repository.mcp.repository_url
}

output "ecr_ui_url" {
  description = "ECR repository URL for the UI image"
  value       = aws_ecr_repository.ui.repository_url
}

output "ecs_cluster_name" {
  description = "ECS cluster name"
  value       = aws_ecs_cluster.main.name
}

output "ecs_api_service_name" {
  description = "ECS API service name"
  value       = aws_ecs_service.api.name
}

output "cloudwatch_api_log_group" {
  description = "CloudWatch log group for API container"
  value       = aws_cloudwatch_log_group.api.name
}

output "cloudwatch_mcp_log_group" {
  description = "CloudWatch log group for MCP server container"
  value       = aws_cloudwatch_log_group.mcp.name
}
