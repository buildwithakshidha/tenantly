from sqlalchemy import select

from app.models.organization import Membership, Organization
from app.models.user import User


def signup(client, email, org_name=None):
    body = {"email": email, "password": "supersecret1", "full_name": email.split("@")[0]}
    if org_name:
        body["org_name"] = org_name
    assert client.post("/auth/register", json=body).status_code == 201
    token = client.post(
        "/auth/login", json={"email": email, "password": "supersecret1"}
    ).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_signup_creates_default_org_with_owner_role(client):
    h = signup(client, "asha@example.com")
    orgs = client.get("/orgs", headers=h).json()
    assert len(orgs) == 1
    assert orgs[0]["role"] == "owner"
    assert orgs[0]["name"] == "asha's Workspace"


def test_signup_with_custom_org_name_and_slug(client):
    h = signup(client, "asha@example.com", org_name="Acme Corp")
    org = client.get("/orgs", headers=h).json()[0]
    assert org["slug"] == "acme-corp"


def test_duplicate_org_names_get_unique_slugs(client):
    h1 = signup(client, "a@example.com", org_name="Acme")
    h2 = signup(client, "b@example.com", org_name="Acme")
    s1 = client.get("/orgs", headers=h1).json()[0]["slug"]
    s2 = client.get("/orgs", headers=h2).json()[0]["slug"]
    assert s1 == "acme" and s2 != s1


def test_user_can_belong_to_many_orgs_and_switch(client):
    h = signup(client, "asha@example.com", org_name="First")
    created = client.post("/orgs", json={"name": "Second"}, headers=h)
    assert created.status_code == 201
    slugs = {o["slug"] for o in client.get("/orgs", headers=h).json()}
    assert slugs == {"first", "second"}
    for slug in slugs:  # "switching" = addressing a different tenant by slug
        r = client.get(f"/orgs/{slug}", headers=h)
        assert r.status_code == 200 and r.json()["slug"] == slug


def test_outsider_cannot_see_another_orgs_data(client):
    h_a = signup(client, "a@example.com", org_name="Alpha")
    h_b = signup(client, "b@example.com", org_name="Beta")
    assert client.get("/orgs/alpha", headers=h_b).status_code == 404
    assert client.get("/orgs/alpha/members", headers=h_b).status_code == 404
    assert client.patch("/orgs/alpha", json={"name": "Hacked"}, headers=h_b).status_code == 404
    # and the owner is unaffected
    assert client.get("/orgs/alpha", headers=h_a).json()["name"] == "Alpha"


def test_requires_authentication(client):
    assert client.get("/orgs").status_code == 401
    assert client.get("/orgs/anything").status_code == 401


def test_roles_are_enforced_on_rename(client, session_factory):
    h_owner = signup(client, "owner@example.com", org_name="Alpha")
    h_member = signup(client, "member@example.com", org_name="Other")
    h_admin = signup(client, "admin@example.com", org_name="Else")

    with session_factory() as db:
        org = db.scalar(select(Organization).where(Organization.slug == "alpha"))
        for email, role in (("member@example.com", "member"), ("admin@example.com", "admin")):
            user = db.scalar(select(User).where(User.email == email))
            db.add(Membership(user_id=user.id, org_id=org.id, role=role))
        db.commit()

    rename = {"name": "Renamed"}
    assert client.patch("/orgs/alpha", json=rename, headers=h_member).status_code == 403
    assert client.patch("/orgs/alpha", json=rename, headers=h_admin).status_code == 200
    assert client.patch("/orgs/alpha", json=rename, headers=h_owner).status_code == 200

    members = client.get("/orgs/alpha/members", headers=h_member).json()
    assert {m["role"] for m in members} == {"owner", "admin", "member"}
