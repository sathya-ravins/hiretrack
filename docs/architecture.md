# Architecture

## Data model

```mermaid
erDiagram
    users ||--o{ companies : owns
    users ||--o{ cv_versions : owns
    users ||--o{ applications : owns
    companies ||--o{ applications : "applied to"
    cv_versions ||--o{ applications : "sent with"
    applications ||--o{ stage_events : "moves through"
```

An application's history is a list of stage events (`applied`, `screening`,
`interview`, `offer`, `rejected`, `withdrawn`). The first event other than `applied`
or `withdrawn` is the company's reply. An application with no reply yet is censored at
today, or at the withdrawal date. The survival analysis depends on keeping that
distinction rather than storing a single status column.

Tenant isolation is described in [ADR 0002](decisions/0002-tenant-isolation-in-postgres.md).
