output "backend_ecr_url" {
  description = "ECR repository URL for the backend image"
  value       = aws_ecr_repository.backend.repository_url
}

output "mcp_server_ecr_url" {
  description = "ECR repository URL for the MCP server image"
  value       = aws_ecr_repository.mcp_server.repository_url
}

output "rds_endpoint" {
  description = "RDS PostgreSQL endpoint"
  value       = aws_db_instance.esg.endpoint
}

output "alb_dns" {
  description = "Application Load Balancer DNS name"
  value       = aws_lb.esg.dns_name
}

output "ecs_cluster_name" {
  description = "ECS cluster name"
  value       = aws_ecs_cluster.esg.name
}

output "ecs_service_name" {
  description = "ECS service name for the backend"
  value       = aws_ecs_service.backend.name
}
