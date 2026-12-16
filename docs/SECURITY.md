# Tenant isolation

Tenantly is multi-tenant on a **shared database, shared schema**. Isolation is enforced
in three independent layers, so one bug is never enough to leak data:

1. **Membership check.** `get_org_context` resolves `/orgs/{slug}/...` and returns 404
   unless the caller is a member (404, not 403, so org existence is not revealed).
2. **Application filter.** Every tenant query also filters `org_id == ctx.org.id`.
3. **PostgreSQL Row-Level Security.** `projects` has `ENABLE` + `FORCE ROW LEVEL SECURITY`
   with a policy `org_id = current_setting('app.current_org')`. The tenant id is set per
   transaction (`set_config(..., true)`), and the policy has both `USING` (reads, updates,
   deletes) and `WITH CHECK` (inserts, updates), so a tenant cannot write rows into
   another tenant either. With no tenant set, no rows match (fail closed).

## The restricted database role (important)
Superusers and roles with `BYPASSRLS` skip RLS completely, and managed providers such as
Neon give you an owner role that has this. So the app runs as a separate role,
`tenantly_app` (`NOSUPERUSER NOBYPASSRLS`), created by migration `0002`:

- `DATABASE_URL`     -> owner role, used only by Alembic.
- `APP_DATABASE_URL` -> `tenantly_app`, used by the running app.

One-time setup (run as the owner, e.g. in Neon's SQL editor):

    ALTER ROLE tenantly_app WITH LOGIN PASSWORD '<a long random password>';

At startup in production the app refuses to boot if its role could bypass RLS.

## Adding a new tenant table
Give it an `org_id`, then in its migration enable and force RLS and add the same policy
(copy `0002`). `tenantly_app` receives DML grants automatically via default privileges.

## Tests
`tests/test_rls.py` runs the real migrations against PostgreSQL and attacks the database
directly with unfiltered SQL as the restricted role. It runs in CI against a Postgres
service container. Locally: set `TEST_DATABASE_URL` to a throwaway database.
