-- Roles for local runs and tests. The migration grants table rights to
-- hiretrack_app; the API logs in as hiretrack_api, which is neither superuser nor
-- table owner, so the row-level security policies apply to every query it makes.
-- Safe to run more than once.
DO $$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'hiretrack_app') THEN
    CREATE ROLE hiretrack_app NOLOGIN;
  END IF;
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'hiretrack_api') THEN
    CREATE ROLE hiretrack_api LOGIN PASSWORD 'local-dev-only' IN ROLE hiretrack_app;
  END IF;
END
$$;
