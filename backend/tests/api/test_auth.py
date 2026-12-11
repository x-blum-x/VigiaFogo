from fastapi.testclient import TestClient

USER = {"email": "ana@fazenda.com", "name": "Ana", "password": "senha-forte"}


def _register(client: TestClient, **overrides: str):
    return client.post("/auth/register", json={**USER, **overrides})


def _login(client: TestClient) -> dict:
    response = client.post(
        "/auth/login", json={"email": USER["email"], "password": USER["password"]}
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_full_flow_register_login_me_refresh_logout(client: TestClient) -> None:
    registered = _register(client)
    assert registered.status_code == 201
    body = registered.json()
    assert body["email"] == "ana@fazenda.com"
    assert "password" not in body and "password_hash" not in body

    tokens = _login(client)
    assert tokens["token_type"] == "bearer"
    assert tokens["expires_in"] == 15 * 60

    me = client.get("/users/me", headers={"Authorization": f"Bearer {tokens['access_token']}"})
    assert me.status_code == 200
    assert me.json()["id"] == body["id"]

    refreshed = client.post("/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert refreshed.status_code == 200
    new_tokens = refreshed.json()

    # O refresh antigo não vale mais (e o reuso derruba a sessão inteira).
    reused = client.post("/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert reused.status_code == 401
    after_reuse = client.post("/auth/refresh", json={"refresh_token": new_tokens["refresh_token"]})
    assert after_reuse.status_code == 401

    session = _login(client)
    logout = client.post("/auth/logout", json={"refresh_token": session["refresh_token"]})
    assert logout.status_code == 204
    gone = client.post("/auth/refresh", json={"refresh_token": session["refresh_token"]})
    assert gone.status_code == 401


def test_register_duplicate_email_returns_409(client: TestClient) -> None:
    _register(client)
    response = _register(client, email="ANA@fazenda.com")

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "email_already_registered"


def test_register_validation_errors_return_422(client: TestClient) -> None:
    assert _register(client, email="nao-e-email").status_code == 422
    weak = _register(client, password="curta")
    assert weak.status_code == 422
    assert weak.json()["error"]["code"] == "weak_password"


def test_login_wrong_password_returns_generic_401(client: TestClient) -> None:
    _register(client)
    wrong = client.post("/auth/login", json={"email": USER["email"], "password": "errada-123"})
    unknown = client.post("/auth/login", json={"email": "x@y.com", "password": "errada-123"})

    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_me_requires_valid_token(client: TestClient) -> None:
    assert client.get("/users/me").status_code == 401
    bad = client.get("/users/me", headers={"Authorization": "Bearer lixo"})
    assert bad.status_code == 401
    assert bad.headers["www-authenticate"] == "Bearer"
