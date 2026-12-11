# 5. A customer managed KMS key for personal data, secrets and logs

Date: 2026-12-11

## Status

Accepted

## Context

Project 2 (driftlink) kept AWS managed keys because it stored nothing personal. This
app stores CV text, where someone applied and what they heard back, all of which is
personal data. Semgrep flagged the secrets and log groups for not using a customer
managed key (CMK).

## Decision

One CMK, `alias/hiretrack-<env>-data`, with yearly rotation, encrypts the RDS
storage, Performance Insights, the RDS-managed owner secret, the app's secrets and
all CloudWatch log groups. Its policy lets the account administer it and lets the
logs service use it only for this project's log groups. The task execution role can
decrypt with it, which it needs to read the secrets.

The load balancer access-log bucket is the exception: ELB can only write to buckets
encrypted with S3-managed keys. That finding (trivy AVD-AWS-0132) is suppressed on
the encryption resource with that reason. The bucket blocks public access, denies
non-TLS requests and expires logs after 30 days.

## Consequences

- About $1 a month for the key, plus per-request charges that are negligible at one
  user's traffic.
- Disabling or scheduling the key for deletion makes the database and logs
  unreadable. `terraform destroy` schedules deletion with the default 30-day window,
  so a mistaken destroy can still be undone by cancelling the deletion.
- Access to the data can be audited and revoked in one place (the key policy and
  CloudTrail's KMS events).
