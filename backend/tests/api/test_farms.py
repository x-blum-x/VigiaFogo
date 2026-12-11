import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

PASSWORD = "senha-forte"
FARM = {"name": "Fazenda Boa Vista", "latitude": -15.6, "longitude": -56.1}
CAMERA = {"name": "Torre Norte", "stream_url": "rtsp://10.0.0.5:554/s1", "heading_degrees": 90}


def _auth(client: TestClient, email: str, plan: str | None = None) -> dict:
    body = {"email": email, "name": "Pessoa", "password": PASSWORD}
    if plan:
        body["plan_code"] = plan
    assert client.post("/auth/register", json=body).status_code == 201
    tokens = client.post("/auth/login", json={"email": email, "password": PASSWORD}).json()
    return {"Authorization": f"Bearer {tokens['access_token']}"}


@pytest.fixture
def owner(client: TestClient) -> dict:
    return _auth(client, "dono@vigia.com")


@pytest.fixture
def intruder(client: TestClient) -> dict:
    return _auth(client, "intruso@vigia.com")


def test_farm_and_camera_crud(client: TestClient, owner: dict) -> None:
    farm = client.post("/farms", headers=owner, json=FARM)
    assert farm.status_code == 201, farm.text
    farm_id = farm.json()["id"]
    assert farm.json()["access"] == "owner"

    camera = client.post(
        f"/farms/{farm_id}/cameras",
        headers=owner,
        json={
            **CAMERA,
            "camera_type": "ptz",
            "credentials": {"username": "admin", "password": "x"},
        },
    )
    assert camera.status_code == 201, camera.text
    body = camera.json()
    assert body["has_credentials"] is True and body["username"] == "admin"
    assert "password" not in body and "encrypted_password" not in body
    camera_id = body["id"]

    assert client.get(f"/farms/{farm_id}", headers=owner).json()["camera_count"] == 1
    assert [c["id"] for c in client.get(f"/farms/{farm_id}/cameras", headers=owner).json()] == [
        camera_id
    ]

    patched = client.patch(
        f"/cameras/{camera_id}", headers=owner, json={"status": "inactive", "credentials": None}
    )
    assert patched.status_code == 200
    assert patched.json()["status"] == "inactive"
    assert patched.json()["has_credentials"] is False

    renamed = client.patch(f"/farms/{farm_id}", headers=owner, json={"name": "Boa Vista II"})
    assert renamed.json()["name"] == "Boa Vista II"

    assert client.delete(f"/cameras/{camera_id}", headers=owner).status_code == 204
    assert client.get(f"/cameras/{camera_id}", headers=owner).status_code == 404
    assert client.delete(f"/farms/{farm_id}", headers=owner).status_code == 204
    assert client.get("/farms", headers=owner).json() == []


def test_password_is_encrypted_in_database(client: TestClient, owner: dict, engine: Engine) -> None:
    farm_id = client.post("/farms", headers=owner, json=FARM).json()["id"]
    client.post(
        f"/farms/{farm_id}/cameras",
        headers=owner,
        json={**CAMERA, "credentials": {"username": "admin", "password": "senha-da-camera"}},
    )

    with engine.connect() as connection:
        stored = connection.execute(text("SELECT encrypted_password FROM cameras")).scalar_one()
    assert "senha-da-camera" not in stored
    assert client.app.state.container.farms.cipher.decrypt(stored) == "senha-da-camera"


def test_intruder_gets_404_everywhere(client: TestClient, owner: dict, intruder: dict) -> None:
    farm_id = client.post("/farms", headers=owner, json=FARM).json()["id"]
    camera_id = client.post(f"/farms/{farm_id}/cameras", headers=owner, json=CAMERA).json()["id"]

    assert client.get("/farms", headers=intruder).json() == []
    for method, url in [
        ("GET", f"/farms/{farm_id}"),
        ("PATCH", f"/farms/{farm_id}"),
        ("DELETE", f"/farms/{farm_id}"),
        ("GET", f"/farms/{farm_id}/cameras"),
        ("POST", f"/farms/{farm_id}/cameras"),
        ("GET", f"/cameras/{camera_id}"),
        ("PATCH", f"/cameras/{camera_id}"),
        ("DELETE", f"/cameras/{camera_id}"),
    ]:
        json = CAMERA if method == "POST" else ({} if method == "PATCH" else None)
        response = client.request(method, url, headers=intruder, json=json)
        assert response.status_code == 404, (method, url, response.text)

    # E nada foi alterado.
    assert client.get(f"/cameras/{camera_id}", headers=owner).status_code == 200


def test_plan_limits_and_usage(client: TestClient, owner: dict) -> None:
    farm_id = client.post("/farms", headers=owner, json=FARM).json()["id"]

    second = client.post("/farms", headers=owner, json=FARM)
    assert second.status_code == 403
    assert second.json()["error"]["code"] == "plan_limit_reached"

    for i in range(4):
        response = client.post(
            f"/farms/{farm_id}/cameras", headers=owner, json={**CAMERA, "name": f"C{i}"}
        )
        assert response.status_code == 201
    fifth = client.post(f"/farms/{farm_id}/cameras", headers=owner, json=CAMERA)
    assert fifth.status_code == 403

    usage = client.get("/users/me/usage", headers=owner).json()
    assert usage == {
        "plan_code": "standard",
        "farms": {"used": 1, "limit": 1},
        "cameras": {"used": 4, "limit": 4},
        "collaborators": {"used": 0, "limit": 2},
    }


def test_validation_errors(client: TestClient, owner: dict) -> None:
    assert client.post("/farms", headers=owner, json={**FARM, "latitude": 95}).status_code == 422
    assert client.post("/farms", headers=owner, json={"name": "Sem local"}).status_code == 422
    farm_id = client.post("/farms", headers=owner, json=FARM).json()["id"]

    embedded = client.post(
        f"/farms/{farm_id}/cameras",
        headers=owner,
        json={**CAMERA, "stream_url": "rtsp://admin:123@10.0.0.5/s1"},
    )
    assert embedded.status_code == 422
    assert "credenciais" in embedded.json()["error"]["message"]

    bad_scheme = client.post(
        f"/farms/{farm_id}/cameras", headers=owner, json={**CAMERA, "stream_url": "ftp://x/y"}
    )
    assert bad_scheme.status_code == 422

    assert client.get("/farms").status_code == 401
