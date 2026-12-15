# Architecture (Phase 0 draft)

## Tenancy model
Shared database, shared schema. Every tenant-owned table has an `org_id`.
Isolation is enforced by PostgreSQL Row-Level Security (Phase 3), with
tenant context set per request/transaction.

## Core entities
```
users ──< memberships >── organizations
                │              │
              role          subscriptions
                              invites
                              projects ──< tasks   (all carry org_id)
                              audit_logs
```

- users: id, email, password_hash, created_at
- organizations: id, name, slug, created_at
- memberships: user_id, org_id, role (owner | admin | member)
- invites: id, org_id, email, role, token_hash, expires_at, accepted_at
- subscriptions: org_id, plan, status, provider_customer_id, current_period_end
- projects / tasks: org_id, ...
- audit_logs: org_id, actor_id, action, target, created_at

## Roles
| Action              | Owner | Admin | Member |
|---------------------|:-----:|:-----:|:------:|
| Manage billing      |   ✓   |       |        |
| Invite/remove users |   ✓   |   ✓   |        |
| Create/edit content |   ✓   |   ✓   |   ✓    |

## Decisions
- FastAPI + SQLAlchemy 2.0 + Alembic migrations
- PostgreSQL RLS for isolation (not just app-level filtering)
- Razorpay (test mode) for plans; webhooks must be signature-verified and idempotent
- Hosted on Render; Postgres (Neon/Supabase) and Redis (Upstash)
