output "us_alb_dns_name" {
  description = "DNS name of the US region ALB"
  value       = aws_lb.us_alb.dns_name
}

output "eu_alb_dns_name" {
  description = "DNS name of the EU region ALB"
  value       = aws_lb.eu_alb.dns_name
}

output "us_rds_endpoint" {
  description = "US RDS endpoint"
  value       = aws_db_instance.us_postgres.endpoint
  sensitive   = true
}

output "eu_rds_endpoint" {
  description = "EU RDS endpoint"
  value       = aws_db_instance.eu_postgres.endpoint
  sensitive   = true
}

output "us_redis_endpoint" {
  description = "US ElastiCache endpoint"
  value       = aws_elasticache_replication_group.us_redis.primary_endpoint_address
  sensitive   = true
}

output "eu_redis_endpoint" {
  description = "EU ElastiCache endpoint"
  value       = aws_elasticache_replication_group.eu_redis.primary_endpoint_address
  sensitive   = true
}

output "us_s3_bucket" {
  description = "US S3 bucket for evidence documents"
  value       = aws_s3_bucket.us_evidence.id
}

output "eu_s3_bucket" {
  description = "EU S3 bucket for evidence documents"
  value       = aws_s3_bucket.eu_evidence.id
}

output "ecr_repository_url" {
  description = "ECR repository URL"
  value       = aws_ecr_repository.app.repository_url
}

output "us_ecs_cluster_name" {
  description = "US ECS cluster name"
  value       = aws_ecs_cluster.us_cluster.name
}

output "eu_ecs_cluster_name" {
  description = "EU ECS cluster name"
  value       = aws_ecs_cluster.eu_cluster.name
}

output "region_routing_note" {
  description = "Data residency routing information"
  value       = "US data routes to ${var.us_region}, EU data routes to ${var.eu_region}. Jurisdiction-based routing is handled at the application layer."
}
