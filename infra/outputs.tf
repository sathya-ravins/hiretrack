output "load_balancer_dns_name" {
  description = "Point domain_name at this (CNAME or alias record)."
  value       = aws_lb.web.dns_name
}

output "ecr_repositories" {
  value = { for name, repo in aws_ecr_repository.service : name => repo.repository_url }
}

output "database_endpoint" {
  value = aws_db_instance.main.address
}

output "database_owner_secret_arn" {
  description = "RDS-managed secret holding the hiretrack_owner password."
  value       = aws_db_instance.main.master_user_secret[0].secret_arn
}

output "cognito_user_pool_id" {
  value = aws_cognito_user_pool.main.id
}

output "migrate_task_definition" {
  value = aws_ecs_task_definition.migrate.arn
}

output "task_subnets" {
  value = aws_subnet.public[*].id
}

output "api_security_group" {
  value = aws_security_group.api.id
}
