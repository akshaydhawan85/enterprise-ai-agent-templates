output "alb_dns_name" {
  description = "ALB DNS name for the API"
  value       = aws_lb.main.dns_name
}

output "rds_endpoint" {
  description = "Aurora PostgreSQL endpoint"
  value       = aws_rds_cluster.main.endpoint
}

output "redis_endpoint" {
  description = "ElastiCache Redis endpoint"
  value       = aws_elasticache_cluster.main.cache_nodes[0].address
}

output "ecr_backend_url" {
  description = "ECR repository URL for backend image"
  value       = aws_ecr_repository.backend.repository_url
}

output "ecr_mcp_server_url" {
  description = "ECR repository URL for MCP server image"
  value       = aws_ecr_repository.mcp_server.repository_url
}

output "ecs_cluster_name" {
  description = "ECS cluster name"
  value       = aws_ecs_cluster.main.name
}

output "ecs_service_name" {
  description = "ECS service name"
  value       = aws_ecs_service.backend.name
}
