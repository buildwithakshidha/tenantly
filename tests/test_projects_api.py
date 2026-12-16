import uuid


def signup(client, email, org_name):
    body = {"email": email, "password": "supersecret1", "org_name": org_name}
    assert client.post("/auth/register", json=body).status_code == 201
    token = client.post("/auth/login", json={"email": email, "password": "supersecret1"})
    return {"Authorization": f"Bearer {token.json()['access_token']}"}


def test_create_list_get_project(client):
    h = signup(client, "a@example.com", "Alpha")
    r = client.post("/orgs/alpha/projects", json={"name": "Website"}, headers=h)
    assert r.status_code == 201
    pid = r.json()["id"]
    assert [p["name"] for p in client.get("/orgs/alpha/projects", headers=h).json()] == ["Website"]
    assert client.get(f"/orgs/alpha/projects/{pid}", headers=h).json()["name"] == "Website"


def test_projects_are_isolated_between_orgs(client):
    h_a = signup(client, "a@example.com", "Alpha")
    h_b = signup(client, "b@example.com", "Beta")
    pid = client.post("/orgs/alpha/projects", json={"name": "Secret"}, headers=h_a).json()["id"]

    # B cannot reach Alpha's routes at all...
    assert client.get("/orgs/alpha/projects", headers=h_b).status_code == 404
    assert client.get(f"/orgs/alpha/projects/{pid}", headers=h_b).status_code == 404
    # ...and cannot reach Alpha's project by guessing its id through B's own org
    assert client.get(f"/orgs/beta/projects/{pid}", headers=h_b).status_code == 404
    assert client.delete(f"/orgs/beta/projects/{pid}", headers=h_b).status_code == 404
    assert client.get("/orgs/beta/projects", headers=h_b).json() == []
    # Alpha's project is intact
    assert len(client.get("/orgs/alpha/projects", headers=h_a).json()) == 1


def test_unknown_project_id_404(client):
    h = signup(client, "a@example.com", "Alpha")
    assert client.get(f"/orgs/alpha/projects/{uuid.uuid4()}", headers=h).status_code == 404


def test_delete_requires_owner_or_admin(client, session_factory):
    from sqlalchemy import select

    from app.models.organization import Membership, Organization
    from app.models.user import User

    h_owner = signup(client, "owner@example.com", "Alpha")
    h_member = signup(client, "member@example.com", "Other")
    with session_factory() as db:
        org = db.scalar(select(Organization).where(Organization.slug == "alpha"))
        user = db.scalar(select(User).where(User.email == "member@example.com"))
        db.add(Membership(user_id=user.id, org_id=org.id, role="member"))
        db.commit()

    pid = client.post("/orgs/alpha/projects", json={"name": "P"}, headers=h_member).json()["id"]
    assert client.delete(f"/orgs/alpha/projects/{pid}", headers=h_member).status_code == 403
    assert client.delete(f"/orgs/alpha/projects/{pid}", headers=h_owner).status_code == 204
    assert client.get("/orgs/alpha/projects", headers=h_owner).json() == []
