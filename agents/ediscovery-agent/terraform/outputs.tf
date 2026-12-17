output "rds_endpoint" {
  value = aws_db_instance.main.endpoint
}

output "redis_endpoint" {
  value = aws_elasticache_cluster.main.cache_nodes[0].address
}

output "ecr_backend_url" {
  value = aws_ecr_repository.backend.repository_url
}

output "ecr_mcp_server_url" {
  value = aws_ecr_repository.mcp_server.repository_url
}

output "ecr_ui_url" {
  value = aws_ecr_repository.ui.repository_url
}

output "s3_documents_bucket" {
  value = aws_s3_bucket.documents.id
}

output "ecs_cluster_arn" {
  value = aws_ecs_cluster.main.arn
}
