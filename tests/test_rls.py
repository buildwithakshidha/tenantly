"""Row-Level Security tests. They need a real PostgreSQL (SQLite has no RLS).

Run locally:  TEST_DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/tenantly_test
The URL must point at a superuser/owner role on a THROWAWAY database: the schema is dropped.
"""
import os
import subprocess
import sys
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import sessionmaker

from app.db.session import get_db
from app.main import app

URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not URL, reason="TEST_DATABASE_URL not set")

ROOT = Path(__file__).resolve().parent.parent
SET = text("SELECT set_config('app.current_org', :o, true)")
ORG_A, ORG_B = uuid.uuid4(), uuid.uuid4()


SAFE_HOSTS = {"localhost", "127.0.0.1", "::1"}


@pytest.fixture(scope="module")
def engines():
    # These tests DROP the public schema, so never allow them near a real database.
    target = make_url(URL)
    if target.host not in SAFE_HOSTS or "test" not in (target.database or ""):
        pytest.fail(
            "Refusing to run: TEST_DATABASE_URL must point at localhost and a database whose "
            f"name contains 'test' (got host={target.host!r}, db={target.database!r})."
        )
    admin = create_engine(URL, isolation_level="AUTOCOMMIT")
    with admin.connect() as c:
        c.execute(text("DROP SCHEMA public CASCADE"))
        c.execute(text("CREATE SCHEMA public"))
    # Run the REAL migrations, exactly as production does
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        check=True, cwd=ROOT, env={**os.environ, "DATABASE_URL": URL},
    )
    with admin.connect() as c:
        c.execute(text("ALTER ROLE tenantly_app WITH LOGIN PASSWORD 'tenantly_app'"))
        for org, slug in ((ORG_A, "alpha"), (ORG_B, "beta")):
            c.execute(
                text("INSERT INTO organizations (id, name, slug, created_at) "
                     "VALUES (:i, :n, :s, now())"),
                {"i": org, "n": slug, "s": slug},
            )
        for org, name in ((ORG_A, "a-one"), (ORG_A, "a-two"), (ORG_B, "b-one")):
            c.execute(
                text("INSERT INTO projects (id, org_id, name, created_at) "
                     "VALUES (:i, :o, :n, now())"),
                {"i": uuid.uuid4(), "o": org, "n": name},
            )
    app_engine = create_engine(
        make_url(URL).set(username="tenantly_app", password="tenantly_app")
    )
    yield admin, app_engine
    app_engine.dispose()
    admin.dispose()


def names_visible_to(engine, org):
    with engine.begin() as c:
        if org is not None:
            c.execute(SET, {"o": str(org)})
        # NOTE: deliberately no WHERE clause. The database alone must limit the rows.
        return c.execute(text("SELECT name FROM projects ORDER BY name")).scalars().all()


def test_app_role_cannot_bypass_rls(engines):
    _, app_engine = engines
    with app_engine.connect() as c:
        row = c.execute(
            text("SELECT rolsuper, rolbypassrls FROM pg_roles WHERE rolname = current_user")
        ).one()
    assert (row.rolsuper, row.rolbypassrls) == (False, False)


def test_rls_enabled_and_forced_on_projects(engines):
    admin, _ = engines
    with admin.connect() as c:
        row = c.execute(
            text("SELECT relrowsecurity, relforcerowsecurity FROM pg_class "
                 "WHERE relname = 'projects'")
        ).one()
    assert (row.relrowsecurity, row.relforcerowsecurity) == (True, True)


def test_each_tenant_sees_only_its_own_rows(engines):
    _, app_engine = engines
    assert names_visible_to(app_engine, ORG_A) == ["a-one", "a-two"]
    assert names_visible_to(app_engine, ORG_B) == ["b-one"]


def test_no_tenant_context_sees_nothing(engines):
    _, app_engine = engines
    assert names_visible_to(app_engine, None) == []


def test_context_does_not_leak_between_transactions(engines):
    _, app_engine = engines
    assert names_visible_to(app_engine, ORG_A) == ["a-one", "a-two"]
    assert names_visible_to(app_engine, None) == []  # same pool, next transaction


def test_cannot_insert_row_for_another_tenant(engines):
    _, app_engine = engines
    with pytest.raises(DBAPIError), app_engine.begin() as c:
        c.execute(SET, {"o": str(ORG_A)})
        c.execute(
            text("INSERT INTO projects (id, org_id, name, created_at) "
                 "VALUES (:i, :o, 'evil', now())"),
            {"i": uuid.uuid4(), "o": ORG_B},
        )


def test_cannot_move_row_into_another_tenant(engines):
    _, app_engine = engines
    with pytest.raises(DBAPIError), app_engine.begin() as c:
        c.execute(SET, {"o": str(ORG_A)})
        c.execute(text("UPDATE projects SET org_id = :b"), {"b": ORG_B})


def test_cannot_update_or_delete_other_tenants_rows(engines):
    admin, app_engine = engines
    with app_engine.begin() as c:
        c.execute(SET, {"o": str(ORG_A)})
        # Unfiltered statements, yet they can only touch tenant A's own rows
        assert c.execute(text("DELETE FROM projects WHERE name = 'b-one'")).rowcount == 0
        assert c.execute(text("UPDATE projects SET name = 'pwned' "
                              "WHERE name = 'b-one'")).rowcount == 0
    with admin.connect() as c:
        assert c.execute(text("SELECT count(*) FROM projects WHERE name = 'b-one'")).scalar() == 1


def test_api_end_to_end_on_postgres_as_restricted_role(engines):
    """Full request path: tenant context set by the dependency, kept across commits."""
    _, app_engine = engines
    Session = sessionmaker(bind=app_engine, autoflush=False, expire_on_commit=False)

    def override():
        db = Session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override
    try:
        client = TestClient(app)

        def signup(email, org):
            body = {"email": email, "password": "supersecret1", "org_name": org}
            assert client.post("/auth/register", json=body).status_code == 201
            r = client.post("/auth/login", json={"email": email, "password": "supersecret1"})
            return {"Authorization": f"Bearer {r.json()['access_token']}"}

        h_x = signup("x@example.com", "Xylo")
        h_y = signup("y@example.com", "Yarn")
        made = client.post("/orgs/xylo/projects", json={"name": "X-only"}, headers=h_x)
        assert made.status_code == 201
        assert [p["name"] for p in client.get("/orgs/xylo/projects", headers=h_x).json()] == [
            "X-only"
        ]
        pid = made.json()["id"]
        assert client.get("/orgs/xylo/projects", headers=h_y).status_code == 404
        assert client.get(f"/orgs/yarn/projects/{pid}", headers=h_y).status_code == 404
        assert client.get("/orgs/yarn/projects", headers=h_y).json() == []
    finally:
        app.dependency_overrides.clear()
