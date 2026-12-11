# Deploying to AWS

Nothing here has been applied yet. It needs an AWS account, a domain with an ACM
certificate in eu-west-2, and Docker. Every step below is reversible with the
teardown at the end.

## 1. Infrastructure

```bash
cd infra
cp terraform.tfvars.example terraform.tfvars   # fill in domain, certificate, email
terraform init
terraform plan -out hiretrack.tfplan
terraform apply hiretrack.tfplan
```

Point `domain_name` at the `load_balancer_dns_name` output.

## 2. Images

Build both images for ARM64 and push them with the git SHA as the tag (the ECR
repositories are immutable, so a tag is never reused):

```bash
tag=$(git rev-parse --short HEAD)
aws ecr get-login-password | docker login --username AWS --password-stdin <account>.dkr.ecr.eu-west-2.amazonaws.com
docker build --platform linux/arm64 -t <api repo>:$tag .
docker build --platform linux/arm64 -t <web repo>:$tag web
docker push <api repo>:$tag && docker push <web repo>:$tag
```

Set `image_tag` to the same value and apply again.

## 3. Database roles (once)

The owner password is in the secret named by `database_owner_secret_arn`. From a
machine that can reach the database (for example a one-off task in the API security
group), run `infra/local/app-role.sql` with a strong password in place of
`local-dev-only`, then store the two URLs:

```bash
aws secretsmanager put-secret-value --secret-id hiretrack-dev/database-url \
  --secret-string 'postgresql+psycopg://hiretrack_api:<password>@<endpoint>:5432/hiretrack?sslmode=require'
aws secretsmanager put-secret-value --secret-id hiretrack-dev/migration-database-url \
  --secret-string 'postgresql+psycopg://hiretrack_owner:<owner password>@<endpoint>:5432/hiretrack?sslmode=require'
```

## 4. Migrate, then start the services

```bash
aws ecs run-task --cluster hiretrack-dev --launch-type FARGATE \
  --task-definition <migrate_task_definition> \
  --network-configuration 'awsvpcConfiguration={subnets=[<task_subnets>],securityGroups=[<api_security_group>],assignPublicIp=ENABLED}'
aws ecs update-service --cluster hiretrack-dev --service api --force-new-deployment
aws ecs update-service --cluster hiretrack-dev --service web --force-new-deployment
```

## Teardown

```bash
cd infra && terraform destroy
```

In `dev` the database has no deletion protection and skips the final snapshot. In
`prod` both are on, so set `environment = "dev"` and apply before destroying, or
delete the snapshot by hand afterwards. The Cognito user pool is protected in `prod`
for the same reason.
