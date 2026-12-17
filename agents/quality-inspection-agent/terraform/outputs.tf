output "ecs_cluster_name" {
  description = "ECS cluster name"
  value       = aws_ecs_cluster.main.name
}

output "backend_ecr_url" {
  description = "ECR repository URL for backend image"
  value       = aws_ecr_repository.backend.repository_url
}

output "mcp_ecr_url" {
  description = "ECR repository URL for MCP server image"
  value       = aws_ecr_repository.mcp_server.repository_url
}

output "backend_service_name" {
  description = "ECS service name for the backend"
  value       = aws_ecs_service.backend.name
}

output "backend_security_group_id" {
  description = "Security group ID for the backend"
  value       = aws_security_group.backend.id
}

output "cloudwatch_log_group_backend" {
  description = "CloudWatch log group for backend"
  value       = aws_cloudwatch_log_group.backend.name
}
