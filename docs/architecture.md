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

## Requests

```mermaid
sequenceDiagram
    participant B as Browser
    participant W as Next.js (server)
    participant A as FastAPI
    participant P as Postgres
    B->>W: GET /insights (session cookie)
    W->>W: auth() reads the Auth.js session
    W->>A: GET /insights/ghosting<br/>Bearer HS256 {email, aud, exp: +60s}
    A->>A: verify token, look up user by email
    A->>P: BEGIN; set_config('app.user_id', ..., true)
    A->>P: SELECT ... (RLS filters to this user)
    P-->>A: rows
    A->>A: Kaplan-Meier fit (lifelines)
    A-->>W: curves, intervals, forecast
    W-->>B: HTML with the SVG chart
```

Server components render on the server, so the browser receives HTML and only the
JavaScript for forms. No page needs client-side state.

## Analysis

- `survival.py` turns each application's event history into one wait per stage: days
  from reaching the stage to the next reply, or censored at withdrawal or today. It
  fits Kaplan-Meier curves with lifelines (95% intervals, exponential Greenwood) and
  answers "chance of a reply in the next 30 days, given N days of silence" as
  `1 - S(N + 30) / S(N)`. That needs the data to reach day N + 30; otherwise the answer
  is withheld, because the curve is flat past the last observation by construction.
- `reply_rates.py` gives each CV version a reply rate over settled applications with a
  Wilson score interval.
- `cv_diff.py` is a word-level diff with `difflib.SequenceMatcher` (autojunk off).
- `job_posts.py` holds the parser and embedder interfaces and their rules, hashing and
  Ollama implementations.

## Deployment

See [ADR 0004](decisions/0004-aws-deploy-shape.md) and [deploy.md](deploy.md).
