# 3. Next.js 16, and how the web app proves who it is acting for

Date: 2026-12-11

## Status

Accepted

## Context

The spec named Next.js 15. `npm audit` on 15.5.29 (the newest 15.x older than a week)
reports a high-severity PostCSS advisory (GHSA-qx2v-qp2m-jg93 and three related
source-map advisories) through the PostCSS version Next 15 pins. The fix is only in
Next 16.3 and later.

Separately, the FastAPI service needs to know which user a request is for. The web app
already has a session (Auth.js); the API should not have to understand Auth.js cookies.

## Decision

- Use Next.js 16.4.6 with React 19.3. Version 16.4.6 is the newest 16.x that was older
  than seven days when the project started, which matches the cooldown used for every
  dependency. The App Router code is the same as it would be on 15: async `params` and
  `searchParams`, server actions, no middleware.
- Pages are server components that call the API from the server. For each call the
  server signs a JWT (HS256, audience `hiretrack-api`, 60-second lifetime, the user's
  email) with `API_TOKEN_SECRET`. The API refuses tokens with a lifetime over five
  minutes, `alg: none`, and anything when the secret is unset.
- The browser never sees that token or the API URL. In AWS the API is reachable only
  from the web service's security group.

## Consequences

- One shared secret to rotate. In AWS it lives in Secrets Manager and both tasks read
  it at start; rotation means restarting both services.
- Local sign-in (`AUTH_LOCAL_LOGIN=1`, email only) exists so the app and the e2e test
  run with no identity provider. It is refused whenever `AUTH_COGNITO_ID` is set.
- Moving to Cognito-issued access tokens verified by the API (JWKS) would remove the
  shared secret. It was not done because it ties local development to Cognito.
