from fastapi.testclient import TestClient


def test_login_success_sets_session_cookie(client: TestClient):
    r = client.post(
        "/api/auth/login",
        json={"username": "user", "password": "password"},
    )
    assert r.status_code == 200
    assert r.json() == {"username": "user"}
    assert "session" in r.cookies


def test_login_wrong_password_returns_401(client: TestClient):
    r = client.post(
        "/api/auth/login",
        json={"username": "user", "password": "wrong"},
    )
    assert r.status_code == 401


def test_login_wrong_username_returns_401(client: TestClient):
    r = client.post(
        "/api/auth/login",
        json={"username": "nope", "password": "password"},
    )
    assert r.status_code == 401


def test_me_without_cookie_returns_401(client: TestClient):
    r = client.get("/api/auth/me")
    assert r.status_code == 401


def test_me_with_cookie_returns_username(auth_client: TestClient):
    r = auth_client.get("/api/auth/me")
    assert r.status_code == 200
    assert r.json() == {"username": "user"}


def test_logout_clears_session(auth_client: TestClient):
    auth_client.post("/api/auth/logout")
    r = auth_client.get("/api/auth/me")
    assert r.status_code == 401
