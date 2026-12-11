from datetime import UTC, datetime
from uuid import uuid4

import pytest

from vigiafogo.domain.camera import Camera, CameraCredentials, CameraStatus, CameraType
from vigiafogo.domain.errors import ValidationError
from vigiafogo.domain.farm import Farm

NOW = datetime(2026, 1, 1, tzinfo=UTC)


def _farm(**overrides) -> Farm:
    data = {"name": "Boa Vista", "latitude": -15.6, "longitude": -56.1, **overrides}
    return Farm.create(owner_id=uuid4(), now=NOW, **data)


def _camera(**overrides) -> Camera:
    data = {"name": "Torre Norte", "stream_url": "rtsp://10.0.0.5:554/s1", **overrides}
    return Camera.create(farm_id=uuid4(), now=NOW, **data)


def test_farm_create_and_update() -> None:
    farm = _farm(name="  Boa Vista  ")
    assert farm.name == "Boa Vista"

    farm.update({"latitude": -16.0}, NOW)
    assert farm.latitude == -16.0


@pytest.mark.parametrize(
    "overrides",
    [{"name": " "}, {"latitude": 91}, {"longitude": -181}, {"latitude": None}],
)
def test_farm_rejects_invalid(overrides: dict) -> None:
    with pytest.raises(ValidationError):
        _farm(**overrides)


def test_farm_update_rejects_owner_change() -> None:
    with pytest.raises(ValidationError):
        _farm().update({"owner_id": uuid4()}, NOW)


def test_camera_defaults() -> None:
    camera = _camera()
    assert camera.camera_type is CameraType.FIXED
    assert camera.status is CameraStatus.ACTIVE
    assert camera.credentials is None


@pytest.mark.parametrize(
    "overrides",
    [
        {"stream_url": "ftp://10.0.0.5/s1"},
        {"stream_url": "rtsp://"},
        {"stream_url": "rtsp://admin:1234@10.0.0.5/s1"},  # credencial embutida
        {"heading_degrees": 360},
        {"field_of_view_degrees": 0},
        {"latitude": -15.0},  # sem longitude
        {"camera_type": "drone"},
        {"inventado": 1},
    ],
)
def test_camera_rejects_invalid(overrides: dict) -> None:
    with pytest.raises((ValidationError, ValueError)):
        _camera(**overrides)


def test_camera_credentials() -> None:
    camera = _camera()
    camera.set_credentials(CameraCredentials(username=" admin ", encrypted_password="x"), NOW)
    assert camera.credentials.username == "admin"

    with pytest.raises(ValidationError):
        camera.set_credentials(CameraCredentials(username=" ", encrypted_password="x"), NOW)

    camera.set_credentials(None, NOW)
    assert camera.credentials is None
