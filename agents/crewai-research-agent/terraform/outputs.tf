output "alb_dns_name" {
  description = "DNS name of the Application Load Balancer"
  value       = aws_lb.main.dns_name
}

output "ecs_cluster_name" {
  description = "Name of the ECS cluster"
  value       = aws_ecs_cluster.main.name
}

output "backend_service_name" {
  description = "Name of the backend ECS service"
  value       = aws_ecs_service.backend.name
}

output "ui_service_name" {
  description = "Name of the UI ECS service"
  value       = aws_ecs_service.ui.name
}

output "backend_log_group" {
  description = "CloudWatch log group for the backend"
  value       = aws_cloudwatch_log_group.backend.name
}

output "ui_log_group" {
  description = "CloudWatch log group for the UI"
  value       = aws_cloudwatch_log_group.ui.name
}
