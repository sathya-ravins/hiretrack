# hiretrack

A job application tracker that learns from your own history: how long companies take
to reply before they go quiet, and which version of your CV gets replies.

![Insights page: survival curves of days until a reply, overall and by company size](docs/images/insights.png)

*The insights page on the seeded demo account (synthetic data, every company is
marked "(demo)").*

## What it does

- **Stage board.** Each application moves through applied, screening, interview,
  offer, rejected or withdrawn. The history is a list of dated events, not one status
  column, because the analysis needs to know when each step happened.
- **Ghosting forecast.** Kaplan-Meier curves (lifelines) of days until a reply, after
  applying, screening or an interview, overall and per company size. Applications still
  waiting are censored rather than counted as "no reply", so open applications do not
  drag the curve down and the long silences are not ignored. Enter how long you have
  waited and it gives the chance of a reply in the next 30 days. With fewer than 10
  applications or 5 replies in a group it shows the counts and no curve.
- **CV version attribution.** Each application records the CV version sent. The CV
  page shows the reply rate per version with a 95% Wilson interval, counting only
  applications that have had a reply or waited 30 days, and hides the rate below 8 of
  those. Any two versions can be compared word by word.
- **Job posts.** Paste a post and it is parsed into title, location, working pattern,
  salary and skills. The parser sits behind an interface: rules locally, a local
  Ollama model, or a hosted model later. Each post is also embedded and stored in
  pgvector, and the application page lists past applications with similar posts and
  which CV went with them.

## How it fits together

```mermaid
flowchart LR
    browser[Browser] -->|HTTPS| web[Next.js 16<br/>server components]
    web -->|per-request HS256 token| api[FastAPI]
    api -->|RLS: app.user_id| db[(Postgres 17<br/>+ pgvector)]
    api -. optional .-> ollama[Ollama]
```

- The browser only talks to Next.js. Pages are server components that call the API
  from the server with a 60-second token naming the signed-in user
  ([ADR 0003](docs/decisions/0003-next-16-and-api-tokens.md)).
- Tenant isolation is enforced three times: the API scopes queries, Postgres
  row-level security filters every tenant table, and composite foreign keys stop one
  user's application pointing at another's company
  ([ADR 0002](docs/decisions/0002-tenant-isolation-in-postgres.md)).
- AWS design: two Fargate services, RDS, Cognito
  ([ADR 0004](docs/decisions/0004-aws-deploy-shape.md), [docs/deploy.md](docs/deploy.md)),
  with one customer managed key over the data, secrets and logs
  ([ADR 0005](docs/decisions/0005-customer-managed-key.md)).
  The Terraform validates but has not been applied.

More in [docs/architecture.md](docs/architecture.md).

## Running locally

Needs Docker (Colima is fine), uv and Node 22 or later.

```bash
make up                      # Postgres with pgvector on 127.0.0.1:5433
make migrate
cp .env.example .env         # set API_TOKEN_SECRET to any long random string
PYTHONPATH=src uv run uvicorn --factory hiretrack.api:create_app --port 8000
```

In another shell:

```bash
cd web
cp .env.example .env.local   # same API_TOKEN_SECRET; AUTH_SECRET from `openssl rand -base64 33`
npm ci
npm run dev
```

Open http://localhost:3000 and sign in with any email (local sign-in, no password).
For a populated account: `PYTHONPATH=src uv run python -m hiretrack.demo_seed you@example.com`.

To parse job posts with a local model instead of rules, run Ollama with
`qwen2.5:3b-instruct` and `nomic-embed-text` pulled and set `LLM_BACKEND=ollama`.

## Tests

```bash
make lint test               # ruff, mypy --strict, pytest against Postgres
cd web && npm run lint && npm run typecheck && npm test
cd web && npm run build && npm run e2e   # needs the database up and seeded
```

The last recorded run (72 pytest tests at 98% line coverage, 15 Vitest, 3 Playwright
paths) is in [docs/results/test-run-2026-12-11.md](docs/results/test-run-2026-12-11.md).

## Known gaps

- The Ollama parser and embedder are tested against recorded HTTP shapes only. A local
  run against a real model has not been done yet, so there is no accuracy figure for
  the model parser.
- The rules parser recognises about 30 skills by name. It is a fallback, not a
  taxonomy.
- The hashing embedder matches shared words, not meaning: "data engineer" and "ETL
  developer" score as unrelated. Similar applications are only useful with the Ollama
  embedder or a hosted one.
- Reply-rate intervals are per version and not adjusted for comparing several versions
  at once, and the attribution ignores everything else that changed between
  applications (role, company size, time of year).
- Nothing has been deployed. Cognito sign-in is configured in Terraform and Auth.js but
  has not been exercised.

## What I learned

### Technical

### Design decisions I'd revisit

### What surprised me
