output "alb_dns_name" {
  description = "DNS name of the Application Load Balancer"
  value       = aws_lb.store_ops.dns_name
}

output "alb_zone_id" {
  description = "Route53 zone ID for the ALB (for alias records)"
  value       = aws_lb.store_ops.zone_id
}

output "rds_endpoint" {
  description = "RDS PostgreSQL endpoint"
  value       = aws_db_instance.store_ops.endpoint
}

output "rds_port" {
  description = "RDS PostgreSQL port"
  value       = aws_db_instance.store_ops.port
}

output "redis_endpoint" {
  description = "ElastiCache Redis endpoint"
  value       = aws_elasticache_cluster.store_ops.cache_nodes[0].address
}

output "ecs_cluster_name" {
  description = "ECS cluster name"
  value       = aws_ecs_cluster.store_ops.name
}

output "ecs_service_name" {
  description = "ECS service name for the backend"
  value       = aws_ecs_service.backend.name
}

output "backend_log_group" {
  description = "CloudWatch log group for backend service"
  value       = aws_cloudwatch_log_group.backend.name
}
