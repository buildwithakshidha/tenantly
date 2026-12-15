CREDS = {"email": "Asha@Example.com", "password": "supersecret1", "full_name": "Asha"}


def register(client, **overrides):
    return client.post("/auth/register", json={**CREDS, **overrides})


def login(client, email="asha@example.com", password="supersecret1"):
    return client.post("/auth/login", json={"email": email, "password": password})


def test_register_and_login_flow(client):
    r = register(client)
    assert r.status_code == 201
    assert r.json()["email"] == "asha@example.com"  # normalised to lowercase
    assert "password" not in r.json() and "password_hash" not in r.json()

    token = login(client).json()["access_token"]
    me = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["full_name"] == "Asha"


def test_duplicate_email_rejected(client):
    assert register(client).status_code == 201
    assert register(client, email="asha@example.com").status_code == 409


def test_wrong_password_rejected(client):
    register(client)
    assert login(client, password="wrongpassword").status_code == 401
    assert login(client, email="nobody@example.com").status_code == 401


def test_me_requires_valid_token(client):
    assert client.get("/auth/me").status_code == 401
    bad = client.get("/auth/me", headers={"Authorization": "Bearer not-a-token"})
    assert bad.status_code == 401


def test_short_password_rejected(client):
    assert register(client, password="short").status_code == 422
