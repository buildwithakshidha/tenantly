# Tenantly — Multi-Tenant B2B SaaS Platform

A multi-tenant team workspace built with **FastAPI**, **PostgreSQL (Row-Level Security)** and **Redis**.
One codebase serves many organizations with strict data isolation, role-based access,
expiring email invites, and plan-based quotas enforced via payment webhooks.

> Status: Phase 1 (auth + migrations). Live demo: https://tenantly-api-8mxx.onrender.com/docs

- Auth (JWT, bcrypt)
- Multi-tenant organizations, users can belong to many orgs
- Role-based access (owner / admin / member)

## Planned features
- Organization workspaces, users in multiple orgs, tenant switching
- PostgreSQL RLS so Org A can never read Org B's data (with automated tests)
- RBAC: Owner / Admin / Member
- Email invites with hashed, expiring, single-use tokens
- Tiered plan limits via Razorpay/Stripe webhooks

## Tech stack
FastAPI · SQLAlchemy 2.0 · Alembic · PostgreSQL · Redis · Docker · GitHub Actions · Render

## Run locally
```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env
docker compose up -d          # Postgres + Redis
uvicorn app.main:app --reload
```
Open http://localhost:8000/docs

## Test
```bash
pytest -q
```

## Docs
See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).
