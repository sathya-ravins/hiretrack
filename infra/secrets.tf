# Generated here so the web and API tasks share it without anyone copying it.
# It is in Terraform state, which is why state lives in an encrypted bucket.
resource "random_password" "api_token" {
  length  = 48
  special = false
}

resource "random_password" "auth_session" {
  length  = 48
  special = false
}

resource "aws_secretsmanager_secret" "api_token" {
  name        = "${local.name}/api-token-secret"
  description = "Signs the per-request tokens from the web app to the API"
  kms_key_id  = aws_kms_key.data.arn
}

resource "aws_secretsmanager_secret_version" "api_token" {
  secret_id     = aws_secretsmanager_secret.api_token.id
  secret_string = random_password.api_token.result
}

resource "aws_secretsmanager_secret" "auth_session" {
  name        = "${local.name}/auth-secret"
  description = "Auth.js session cookie encryption key"
  kms_key_id  = aws_kms_key.data.arn
}

resource "aws_secretsmanager_secret_version" "auth_session" {
  secret_id     = aws_secretsmanager_secret.auth_session.id
  secret_string = random_password.auth_session.result
}

# Set once by hand after the database exists (docs/deploy.md): they contain the
# hiretrack_api password, which Terraform never sees.
resource "aws_secretsmanager_secret" "database_url" {
  name        = "${local.name}/database-url"
  description = "postgresql+psycopg URL for the hiretrack_api role"
  kms_key_id  = aws_kms_key.data.arn
}

resource "aws_secretsmanager_secret" "migration_database_url" {
  name        = "${local.name}/migration-database-url"
  description = "postgresql+psycopg URL for the schema owner, used by the migration task"
  kms_key_id  = aws_kms_key.data.arn
}

resource "aws_secretsmanager_secret" "cognito_client" {
  name        = "${local.name}/cognito-client-secret"
  description = "Cognito app client secret for Auth.js"
  kms_key_id  = aws_kms_key.data.arn
}

resource "aws_secretsmanager_secret_version" "cognito_client" {
  secret_id     = aws_secretsmanager_secret.cognito_client.id
  secret_string = aws_cognito_user_pool_client.web.client_secret
}
