data "aws_caller_identity" "current" {}

locals {
  api_url = "http://api:8000"
  logs = {
    for service in ["api", "web", "migrate"] : service => {
      logDriver = "awslogs"
      options = {
        awslogs-group         = aws_cloudwatch_log_group.service[service].name
        awslogs-region        = var.region
        awslogs-stream-prefix = service
      }
    }
  }
  common_container = {
    essential              = true
    readonlyRootFilesystem = true
    user                   = "10001"
    linuxParameters        = { initProcessEnabled = true }
  }
}

resource "aws_ecs_cluster" "main" {
  name = local.name
  setting {
    name  = "containerInsights"
    value = "enhanced"
  }
}

# Service Connect gives the web tasks a stable "api" name without a second load
# balancer or public DNS for the API.
resource "aws_service_discovery_http_namespace" "main" {
  name = local.name
}

resource "aws_cloudwatch_log_group" "service" {
  for_each          = toset(["api", "web", "migrate"])
  name              = "/${local.name}/${each.key}"
  retention_in_days = 30
  kms_key_id        = aws_kms_key.data.arn
}

resource "aws_iam_role" "execution" {
  name = "${local.name}-task-execution"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "ecs-tasks.amazonaws.com" }
      Action    = "sts:AssumeRole"
      Condition = { StringEquals = { "aws:SourceAccount" = data.aws_caller_identity.current.account_id } }
    }]
  })
}

resource "aws_iam_role_policy_attachment" "execution" {
  role       = aws_iam_role.execution.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy"
}

resource "aws_iam_role_policy" "execution_secrets" {
  role = aws_iam_role.execution.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = "kms:Decrypt"
      Resource = aws_kms_key.data.arn
      }, {
      Effect = "Allow"
      Action = "secretsmanager:GetSecretValue"
      Resource = [
        aws_secretsmanager_secret.api_token.arn,
        aws_secretsmanager_secret.auth_session.arn,
        aws_secretsmanager_secret.database_url.arn,
        aws_secretsmanager_secret.migration_database_url.arn,
        aws_secretsmanager_secret.cognito_client.arn,
      ]
    }]
  })
}

resource "aws_ecs_task_definition" "api" {
  family                   = "${local.name}-api"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = 512
  memory                   = 1024
  execution_role_arn       = aws_iam_role.execution.arn
  runtime_platform {
    cpu_architecture        = "ARM64"
    operating_system_family = "LINUX"
  }

  container_definitions = jsonencode([merge(local.common_container, {
    name         = "api"
    image        = "${aws_ecr_repository.service["api"].repository_url}:${var.image_tag}"
    portMappings = [{ name = "api", containerPort = 8000, protocol = "tcp" }]
    environment  = [{ name = "LLM_BACKEND", value = "rules" }]
    secrets = [
      { name = "DATABASE_URL", valueFrom = aws_secretsmanager_secret.database_url.arn },
      { name = "API_TOKEN_SECRET", valueFrom = aws_secretsmanager_secret.api_token.arn },
    ]
    logConfiguration = local.logs.api
  })])
}

# Run once per release before the services update: `alembic upgrade head` as the
# schema owner (docs/deploy.md).
resource "aws_ecs_task_definition" "migrate" {
  family                   = "${local.name}-migrate"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = 256
  memory                   = 512
  execution_role_arn       = aws_iam_role.execution.arn
  runtime_platform {
    cpu_architecture        = "ARM64"
    operating_system_family = "LINUX"
  }

  container_definitions = jsonencode([merge(local.common_container, {
    name    = "migrate"
    image   = "${aws_ecr_repository.service["api"].repository_url}:${var.image_tag}"
    command = ["alembic", "upgrade", "head"]
    secrets = [
      { name = "MIGRATION_DATABASE_URL", valueFrom = aws_secretsmanager_secret.migration_database_url.arn },
    ]
    logConfiguration = local.logs.migrate
  })])
}

resource "aws_ecs_task_definition" "web" {
  family                   = "${local.name}-web"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = 512
  memory                   = 1024
  execution_role_arn       = aws_iam_role.execution.arn
  runtime_platform {
    cpu_architecture        = "ARM64"
    operating_system_family = "LINUX"
  }

  container_definitions = jsonencode([merge(local.common_container, {
    name         = "web"
    image        = "${aws_ecr_repository.service["web"].repository_url}:${var.image_tag}"
    portMappings = [{ name = "web", containerPort = 3000, protocol = "tcp" }]
    # Next.js writes its fetch cache under .next/cache; that one path is writable.
    mountPoints = [{ sourceVolume = "next-cache", containerPath = "/app/.next/cache" }]
    environment = [
      { name = "API_URL", value = local.api_url },
      { name = "AUTH_URL", value = "https://${var.domain_name}" },
      { name = "AUTH_TRUST_HOST", value = "true" },
      { name = "AUTH_COGNITO_ID", value = aws_cognito_user_pool_client.web.id },
      { name = "AUTH_COGNITO_ISSUER", value = "https://cognito-idp.${var.region}.amazonaws.com/${aws_cognito_user_pool.main.id}" },
    ]
    secrets = [
      { name = "AUTH_SECRET", valueFrom = aws_secretsmanager_secret.auth_session.arn },
      { name = "API_TOKEN_SECRET", valueFrom = aws_secretsmanager_secret.api_token.arn },
      { name = "AUTH_COGNITO_SECRET", valueFrom = aws_secretsmanager_secret.cognito_client.arn },
    ]
    logConfiguration = local.logs.web
  })])

  volume {
    name = "next-cache"
  }
}

resource "aws_ecs_service" "api" {
  name            = "api"
  cluster         = aws_ecs_cluster.main.id
  task_definition = aws_ecs_task_definition.api.arn
  desired_count   = 1
  launch_type     = "FARGATE"

  network_configuration {
    subnets          = aws_subnet.public[*].id
    security_groups  = [aws_security_group.api.id]
    assign_public_ip = true
  }

  service_connect_configuration {
    enabled   = true
    namespace = aws_service_discovery_http_namespace.main.arn
    service {
      port_name = "api"
      client_alias {
        dns_name = "api"
        port     = 8000
      }
    }
  }

  deployment_circuit_breaker {
    enable   = true
    rollback = true
  }
}

resource "aws_ecs_service" "web" {
  name            = "web"
  cluster         = aws_ecs_cluster.main.id
  task_definition = aws_ecs_task_definition.web.arn
  desired_count   = 1
  launch_type     = "FARGATE"

  network_configuration {
    subnets          = aws_subnet.public[*].id
    security_groups  = [aws_security_group.web.id]
    assign_public_ip = true
  }

  load_balancer {
    target_group_arn = aws_lb_target_group.web.arn
    container_name   = "web"
    container_port   = 3000
  }

  service_connect_configuration {
    enabled   = true
    namespace = aws_service_discovery_http_namespace.main.arn
  }

  deployment_circuit_breaker {
    enable   = true
    rollback = true
  }

  depends_on = [aws_lb_listener.https]
}
