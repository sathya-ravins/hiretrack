# 4. AWS deploy shape: two Fargate services, one small RDS, no NAT gateway

Date: 2026-12-11

## Status

Accepted (designed and validated with `terraform validate`; not yet applied)

## Context

The app is two processes (Next.js and FastAPI) and one Postgres database with pgvector.
It has one user to start with, so cost matters more than scale. The spec allowed ECS
Fargate or App Runner.

## Decision

- ECS Fargate for both services, on ARM64. App Runner cannot place a service in a VPC
  security group that only another service can reach, and the API must not be public.
- Service Connect gives the web tasks the name `api` for the API. The API has no load
  balancer and no public DNS name. Its security group accepts port 8000 from the web
  group only.
- RDS for PostgreSQL 17 on `db.t4g.micro`, encrypted, in private subnets with no route
  out, `rds.force_ssl` on. RDS manages and rotates the owner password.
- No NAT gateway. Tasks run in public subnets with public IPs so they can reach ECR,
  Secrets Manager, CloudWatch and Cognito. Inbound is closed by security groups. A NAT
  gateway is roughly $35 a month in eu-west-2 before data charges, which is most of
  this project's budget; interface endpoints for the four services cost about the same.
- Migrations run as a one-off Fargate task from the API image, as the owner role,
  before each service update. The API task never holds owner credentials.

## Consequences

- Egress from tasks on 443 is open to the internet (trivy AVD-AWS-0104, suppressed
  inline with a pointer here). A compromised task could send data out over HTTPS. With
  a real user base, private subnets plus a NAT gateway with an egress firewall, or VPC
  endpoints, would close that.
- Two secrets (`database-url`, `migration-database-url`) are set by hand once, because
  they contain passwords Terraform should not hold.
- Rough monthly cost at rest in eu-west-2, from approximate on-demand list prices and
  not yet checked against the AWS Pricing Calculator or a bill: two 0.5 vCPU / 1 GB
  ARM tasks about $30, `db.t4g.micro` with 20 GB about $16, the load balancer about
  $20, and about $4 per public IPv4 address. That is over the $40 budget alert, so the
  first alert is expected; for a cheaper demo, scale both services to zero between
  uses. Check the calculator before the first apply.
