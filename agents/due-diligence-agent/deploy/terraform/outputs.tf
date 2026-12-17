# ---------------------------------------------------------------------------
# M&A Due Diligence Agent -- Terraform Outputs
# ---------------------------------------------------------------------------

output "api_endpoint" {
  description = "Public API endpoint URL"
  value       = "https://${aws_lb.main.dns_name}"
}

output "rds_endpoint" {
  description = "Aurora PostgreSQL cluster endpoint"
  value       = aws_rds_cluster.main.endpoint
}

output "opensearch_endpoint" {
  description = "OpenSearch domain endpoint"
  value       = aws_opensearch_domain.main.endpoint
}

output "s3_bucket" {
  description = "S3 bucket name for document storage"
  value       = aws_s3_bucket.docs.id
}

output "ecs_cluster" {
  description = "ECS cluster name"
  value       = aws_ecs_cluster.main.name
}

output "ecr_repository" {
  description = "ECR repository URL for API image"
  value       = aws_ecr_repository.api.repository_url
}

output "kms_key_arn" {
  description = "Platform KMS key ARN"
  value       = aws_kms_key.platform.arn
}

output "ingestion_queue_url" {
  description = "SQS queue URL for document ingestion"
  value       = aws_sqs_queue.ingestion.url
}

output "analysis_queue_url" {
  description = "SQS queue URL for analysis jobs"
  value       = aws_sqs_queue.analysis.url
}
