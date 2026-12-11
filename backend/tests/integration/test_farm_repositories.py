"""Fazendas e câmeras contra o banco real: contagens, cascata e cifra."""

from datetime import UTC, datetime

import pytest
from sqlalchemy import Engine

from vigiafogo.adapters.outbound.persistence.database import make_session_factory
from vigiafogo.adapters.outbound.persistence.repositories import SqlAlchemyUnitOfWork
from vigiafogo.adapters.outbound.security.cipher import FernetCipher
from vigiafogo.domain.camera import Camera, CameraCredentials
from vigiafogo.domain.farm import Farm
from vigiafogo.domain.user import User

NOW = datetime(2026, 1, 1, 12, tzinfo=UTC)


@pytest.fixture
def uow(engine: Engine) -> SqlAlchemyUnitOfWork:
    return SqlAlchemyUnitOfWork(make_session_factory(engine))


def _setup(uow: SqlAlchemyUnitOfWork, email: str, n_farms: int, cams_per_farm: int):
    user = User.create(email=email, name="X", password_hash="h", now=NOW)
    farms = [
        Farm.create(owner_id=user.id, name=f"F{i}", latitude=-15, longitude=-56, now=NOW)
        for i in range(n_farms)
    ]
    with uow:
        uow.users.add(user)
        uow.commit()
        for farm in farms:
            uow.farms.add(farm)
        uow.commit()
        for farm in farms:
            for j in range(cams_per_farm):
                uow.cameras.add(
                    Camera.create(farm_id=farm.id, name=f"C{j}", stream_url="rtsp://h/s", now=NOW)
                )
        uow.commit()
    return user, farms


def test_counts_are_per_owner(uow: SqlAlchemyUnitOfWork) -> None:
    alice, alice_farms = _setup(uow, "alice@x.com", 2, 3)
    bob, _ = _setup(uow, "bob@x.com", 1, 1)

    with uow:
        assert uow.farms.count_by_owner(alice.id) == 2
        assert uow.cameras.count_by_owner(alice.id) == 6
        assert uow.cameras.count_by_farm(alice_farms[0].id) == 3
        assert uow.cameras.count_by_owner(bob.id) == 1
        assert [f.name for f in uow.farms.list_by_owner(alice.id)] == ["F0", "F1"]


def test_delete_farm_cascades_cameras(uow: SqlAlchemyUnitOfWork) -> None:
    alice, farms = _setup(uow, "alice@x.com", 2, 2)

    with uow:
        uow.farms.delete(farms[0].id)
        uow.commit()

    with uow:
        assert uow.farms.get_by_id(farms[0].id) is None
        assert uow.cameras.count_by_owner(alice.id) == 2


def test_camera_roundtrip_with_credentials(uow: SqlAlchemyUnitOfWork) -> None:
    _, farms = _setup(uow, "alice@x.com", 1, 0)
    cipher = FernetCipher(FernetCipher.derive_key("segredo", "teste"))
    camera = Camera.create(
        farm_id=farms[0].id,
        name="Térmica",
        stream_url="rtsps://cam.local/live",
        camera_type="thermal",
        heading_degrees=270.5,
        field_of_view_degrees=60,
        latitude=-15.1,
        longitude=-56.2,
        now=NOW,
    )
    camera.set_credentials(CameraCredentials("admin", cipher.encrypt("s3nha")), NOW)
    with uow:
        uow.cameras.add(camera)
        uow.commit()

    with uow:
        loaded = uow.cameras.get_by_id(camera.id)

    assert loaded == camera
    assert cipher.decrypt(loaded.credentials.encrypted_password) == "s3nha"


def test_subscription_lock_query_runs(uow: SqlAlchemyUnitOfWork) -> None:
    """FOR UPDATE é aceito no Postgres e ignorado no SQLite."""
    alice, _ = _setup(uow, "alice@x.com", 0, 0)
    with uow:
        assert uow.subscriptions.get_current_for_user(alice.id, for_update=True) is None
