# 2. Tenant isolation in Postgres, not only in the API

Date: 2026-12-11

## Status

Accepted

## Context

Every user's applications, CV versions and notes are private. The usual approach is a
`WHERE user_id = :me` on every query. One missed filter in one endpoint leaks another
user's data, and code review is the only thing that catches it.

## Decision

Three layers, each of which would stop a leak on its own:

1. Every tenant table has a `user_id` column, and the API scopes its queries by it.
2. Postgres row-level security on `companies`, `cv_versions`, `applications` and
   `stage_events`. The API logs in as `hiretrack_api` (a member of `hiretrack_app`),
   which is neither superuser nor table owner, so the policies apply to it. Each request
   runs in a transaction that sets `app.user_id` with `set_config(..., true)`; the
   setting ends with the transaction, so a pooled connection cannot carry it into the
   next request.
3. Child rows reference parents through `(id, user_id)` composite foreign keys, so an
   application cannot point at another user's company or CV version, even from a role
   that skips RLS.

`users` has no policy: it holds only id and email, and the API looks a user up by the
email in the verified token before any tenant transaction starts.

## Consequences

- A forgotten `set_config` returns no rows rather than all rows. The policy wraps the
  setting in `NULLIF(..., '')` because a pooled connection that has used the setting
  once reads it back as an empty string, not NULL.
- Migrations and admin scripts connect as the owner and see everything. That role's
  credentials never reach the API task.
- RLS adds a filter to every query plan. At one user's scale (hundreds of rows) this
  is not measurable; the `(user_id, applied_on)` index covers the main list query.
