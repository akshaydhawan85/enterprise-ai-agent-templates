output "ecs_cluster_name" {
  value = aws_ecs_cluster.main.name
}

output "backend_ecr_url" {
  value = aws_ecr_repository.backend.repository_url
}

output "mcp_server_ecr_url" {
  value = aws_ecr_repository.mcp_server.repository_url
}

output "log_group" {
  value = aws_cloudwatch_log_group.app.name
}
