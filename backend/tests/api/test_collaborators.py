import pytest
from fastapi.testclient import TestClient

PASSWORD = "senha-forte"
FARM = {"latitude": -15.6, "longitude": -56.1}


def _auth(client: TestClient, email: str, plan: str | None = None) -> dict:
    body = {"email": email, "name": email.split("@")[0], "password": PASSWORD}
    if plan:
        body["plan_code"] = plan
    assert client.post("/auth/register", json=body).status_code == 201
    tokens = client.post("/auth/login", json={"email": email, "password": PASSWORD}).json()
    return {"Authorization": f"Bearer {tokens['access_token']}"}


@pytest.fixture
def setup(client: TestClient) -> dict:
    owner = _auth(client, "dono@vigia.com", plan="medium")
    farms = {
        name: client.post("/farms", headers=owner, json={"name": name, **FARM}).json()["id"]
        for name in ("A", "B")
    }
    cams = {}
    for farm, name in [("A", "a1"), ("A", "a2"), ("B", "b1"), ("B", "b2")]:
        response = client.post(
            f"/farms/{farms[farm]}/cameras",
            headers=owner,
            json={"name": name, "stream_url": "rtsp://h/s"},
        )
        cams[name] = response.json()["id"]
    bia = _auth(client, "bia@vigia.com")
    bia_id = client.get("/users/me", headers=bia).json()["id"]
    return {"owner": owner, "bia": bia, "bia_id": bia_id, "farms": farms, "cams": cams}


def _invite(client: TestClient, s: dict, **grants) -> dict:
    response = client.post(
        "/collaborators/invitations",
        headers=s["owner"],
        json={"email": "bia@vigia.com", **grants},
    )
    assert response.status_code == 201, response.text
    return response.json()


def _accept(client: TestClient, s: dict, token: str):
    return client.post("/invitations/accept", headers=s["bia"], json={"token": token})


def test_full_collaboration_flow(client: TestClient, setup: dict) -> None:
    s = setup
    invitation = _invite(client, s, farm_ids=[s["farms"]["A"]], camera_ids=[s["cams"]["b1"]])
    assert invitation["status"] == "pending"
    assert invitation["dev_accept_token"]
    pending = client.get("/collaborators/invitations", headers=s["owner"]).json()
    assert [i["id"] for i in pending] == [invitation["id"]]
    assert "dev_accept_token" not in pending[0]

    accepted = _accept(client, s, invitation["dev_accept_token"])
    assert accepted.status_code == 200, accepted.text

    farms = client.get("/farms", headers=s["bia"]).json()
    assert [(f["name"], f["access"], f["camera_count"]) for f in farms] == [
        ("A", "full", 2),
        ("B", "partial", 1),
    ]
    b_cams = client.get(f"/farms/{s['farms']['B']}/cameras", headers=s["bia"]).json()
    assert [c["name"] for c in b_cams] == ["b1"]
    assert b_cams[0]["access"] == "partial"
    assert b_cams[0]["has_credentials"] is None  # info do titular, oculta

    collaborators = client.get("/collaborators", headers=s["owner"]).json()
    assert collaborators[0]["email"] == "bia@vigia.com"
    assert collaborators[0]["farm_ids"] == [s["farms"]["A"]]
    assert collaborators[0]["camera_ids"] == [s["cams"]["b1"]]

    usage = client.get("/users/me/usage", headers=s["owner"]).json()
    assert usage["collaborators"] == {"used": 1, "limit": 10}


def test_collaborator_permissions_via_http(client: TestClient, setup: dict) -> None:
    s = setup
    _accept(client, s, _invite(client, s, camera_ids=[s["cams"]["a1"]])["dev_accept_token"])
    a1, a2 = s["cams"]["a1"], s["cams"]["a2"]

    assert client.get(f"/cameras/{a1}", headers=s["bia"]).status_code == 200
    assert client.get(f"/cameras/{a2}", headers=s["bia"]).status_code == 404
    assert client.get(f"/farms/{s['farms']['B']}", headers=s["bia"]).status_code == 404

    # Vê, mas não altera: 403. O que não vê: 404.
    assert client.patch(f"/cameras/{a1}", headers=s["bia"], json={}).status_code == 403
    assert client.delete(f"/cameras/{a1}", headers=s["bia"]).status_code == 403
    assert client.patch(f"/cameras/{a2}", headers=s["bia"], json={}).status_code == 404
    farm_a = s["farms"]["A"]
    assert client.delete(f"/farms/{farm_a}", headers=s["bia"]).status_code == 403
    assert client.get("/collaborators", headers=s["bia"]).json() == []


def test_owner_manages_grants(client: TestClient, setup: dict) -> None:
    s = setup
    _accept(client, s, _invite(client, s)["dev_accept_token"])
    base = f"/collaborators/{s['bia_id']}"
    assert client.get("/farms", headers=s["bia"]).json() == []

    assert client.put(f"{base}/farms/{s['farms']['B']}", headers=s["owner"]).status_code == 204
    assert client.put(f"{base}/farms/{s['farms']['B']}", headers=s["owner"]).status_code == 204
    assert client.put(f"{base}/cameras/{s['cams']['a2']}", headers=s["owner"]).status_code == 204
    farms = client.get("/farms", headers=s["bia"]).json()
    assert {f["name"]: f["access"] for f in farms} == {"A": "partial", "B": "full"}

    assert client.delete(f"{base}/farms/{s['farms']['B']}", headers=s["owner"]).status_code == 204
    assert [f["name"] for f in client.get("/farms", headers=s["bia"]).json()] == ["A"]

    assert client.delete(base, headers=s["owner"]).status_code == 204
    assert client.get("/farms", headers=s["bia"]).json() == []
    assert client.get(base, headers=s["owner"]).status_code == 404


def test_invitation_errors(client: TestClient, setup: dict) -> None:
    s = setup
    invitation = _invite(client, s)
    again = client.post(
        "/collaborators/invitations", headers=s["owner"], json={"email": "bia@vigia.com"}
    )
    assert again.status_code == 409

    intruder = _auth(client, "intruso@vigia.com")
    wrong_user = client.post(
        "/invitations/accept", headers=intruder, json={"token": invitation["dev_accept_token"]}
    )
    assert wrong_user.status_code == 403
    assert wrong_user.json()["error"]["code"] == "invitation_email_mismatch"

    revoke = client.delete(f"/collaborators/invitations/{invitation['id']}", headers=s["owner"])
    assert revoke.status_code == 204
    assert _accept(client, s, invitation["dev_accept_token"]).status_code == 404

    # Recurso de outro titular no convite: 404.
    other_farm = client.post("/farms", headers=intruder, json={"name": "X", **FARM}).json()["id"]
    foreign = client.post(
        "/collaborators/invitations",
        headers=s["owner"],
        json={"email": "z@vigia.com", "farm_ids": [other_farm]},
    )
    assert foreign.status_code == 404


def test_collaborator_limit_via_http(client: TestClient) -> None:
    owner = _auth(client, "pequeno@vigia.com")  # Standard: 2 colaboradores
    for i in range(2):
        response = client.post(
            "/collaborators/invitations", headers=owner, json={"email": f"c{i}@vigia.com"}
        )
        assert response.status_code == 201
    third = client.post("/collaborators/invitations", headers=owner, json={"email": "c3@vigia.com"})
    assert third.status_code == 403
    assert third.json()["error"]["code"] == "plan_limit_reached"
