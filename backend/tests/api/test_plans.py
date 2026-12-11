import pytest
from fastapi.testclient import TestClient

PASSWORD = "senha-forte"


def _auth(client: TestClient, email: str, *, admin: bool = False, plan: str | None = None):
    body = {"email": email, "name": "Pessoa", "password": PASSWORD}
    if plan:
        body["plan_code"] = plan
    assert client.post("/auth/register", json=body).status_code == 201
    if admin:
        client.app.state.container.promote_to_admin().execute(email=email)
    tokens = client.post("/auth/login", json={"email": email, "password": PASSWORD}).json()
    return {"Authorization": f"Bearer {tokens['access_token']}"}


@pytest.fixture
def admin_headers(client: TestClient) -> dict:
    return _auth(client, "admin@vigia.com", admin=True)


@pytest.fixture
def user_headers(client: TestClient) -> dict:
    return _auth(client, "ana@vigia.com")


def _plan_id(client: TestClient, headers: dict, code: str) -> str:
    plans = client.get("/admin/plans", headers=headers).json()
    return next(p["id"] for p in plans if p["code"] == code)


def test_public_plans_listing(client: TestClient) -> None:
    response = client.get("/plans")

    assert response.status_code == 200
    plans = response.json()
    assert [p["code"] for p in plans] == ["standard", "medium", "premium", "envolve"]
    standard = plans[0]
    assert standard["price_cents"] == 9900
    assert standard["price"] == "99.00"
    assert standard["limits"] == {"max_farms": 1, "max_cameras": 4, "max_collaborators": 2}
    assert "is_active" not in standard  # campo administrativo
    assert plans[2]["limits"]["max_cameras"] is None  # ilimitado
    assert [p["contact_only"] for p in plans] == [False, False, False, True]
    assert plans[1]["is_highlighted"] is True


def test_admin_full_crud(client: TestClient, admin_headers: dict) -> None:
    created = client.post(
        "/admin/plans",
        headers=admin_headers,
        json={
            "code": "enterprise",
            "name": "Enterprise",
            "description": "Sob medida para cooperativas.",
            "icon": "building-2",
            "price_cents": 199900,
            "billing_period": "yearly",
            "max_farms": None,
            "max_cameras": 500,
            "max_collaborators": None,
            "features": ["Câmeras sem limite prático", "Gerente de conta"],
            "is_public": False,
        },
    )
    assert created.status_code == 201, created.text
    plan = created.json()
    assert plan["is_public"] is False and plan["is_active"] is True

    # Fora da vitrine, mas acessível por link direto.
    assert "enterprise" not in [p["code"] for p in client.get("/plans").json()]
    assert client.get(f"/plans/{plan['id']}").status_code == 200

    patched = client.patch(
        f"/admin/plans/{plan['id']}",
        headers=admin_headers,
        json={"price_cents": 249900, "max_cameras": None, "is_highlighted": True},
    )
    assert patched.status_code == 200
    body = patched.json()
    assert body["price"] == "2499.00"
    assert body["limits"]["max_cameras"] is None
    assert body["name"] == "Enterprise"  # não enviado = não muda

    archived = client.post(f"/admin/plans/{plan['id']}/archive", headers=admin_headers)
    assert archived.json()["is_active"] is False
    assert client.get(f"/plans/{plan['id']}").status_code == 404
    assert client.get(f"/admin/plans/{plan['id']}", headers=admin_headers).status_code == 200

    restored = client.post(f"/admin/plans/{plan['id']}/restore", headers=admin_headers)
    assert restored.json()["is_active"] is True


def test_admin_validation_errors(client: TestClient, admin_headers: dict) -> None:
    plan_id = _plan_id(client, admin_headers, "standard")

    duplicate = client.post(
        "/admin/plans",
        headers=admin_headers,
        json={"code": "standard", "name": "X", "price_cents": 1},
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "plan_code_already_exists"

    for bad in ({"name": None}, {"price_cents": -5}, {"code": "novo"}, {"currency": "REAL"}):
        response = client.patch(f"/admin/plans/{plan_id}", headers=admin_headers, json=bad)
        assert response.status_code == 422, bad

    cant_archive = client.post(f"/admin/plans/{plan_id}/archive", headers=admin_headers)
    assert cant_archive.status_code == 409


def test_non_admin_gets_403(client: TestClient, user_headers: dict, admin_headers: dict) -> None:
    plan_id = _plan_id(client, admin_headers, "standard")

    assert client.get("/admin/plans", headers=user_headers).status_code == 403
    assert client.get(f"/admin/plans/{plan_id}", headers=user_headers).status_code == 403
    assert (
        client.patch(
            f"/admin/plans/{plan_id}", headers=user_headers, json={"price_cents": 0}
        ).status_code
        == 403
    )
    assert client.get("/admin/plans").status_code == 401


def test_register_assigns_plan_and_subscription_endpoint(client: TestClient) -> None:
    default_headers = _auth(client, "padrao@vigia.com")
    chosen_headers = _auth(client, "premium@vigia.com", plan="premium")

    default_sub = client.get("/users/me/subscription", headers=default_headers).json()
    chosen_sub = client.get("/users/me/subscription", headers=chosen_headers).json()

    assert default_sub["plan"]["code"] == "standard"
    assert default_sub["status"] == "trialing"
    assert default_sub["trial_ends_at"] is not None
    assert chosen_sub["plan"]["code"] == "premium"
    assert chosen_sub["price_cents"] == 59900


def test_register_with_invalid_plan_is_rejected(client: TestClient) -> None:
    response = client.post(
        "/auth/register",
        json={"email": "x@vigia.com", "name": "X", "password": PASSWORD, "plan_code": "gold"},
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "plan_unavailable"
