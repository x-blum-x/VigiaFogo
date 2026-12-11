"""Garantias que só um PostgreSQL real consegue provar (o SQLite não tem FOR UPDATE).

Rodam com DATABASE_URL apontando para Postgres; no SQLite são puladas.
"""

import threading
import time

import pytest
from fastapi.testclient import TestClient

from vigiafogo.adapters.outbound.persistence.repositories import SqlAlchemyFarmRepository
from vigiafogo.config.settings import Settings
from vigiafogo.domain.errors import PlanLimitReached

FARM = {"name": "Concorrente", "latitude": -15.6, "longitude": -56.1}


@pytest.fixture(autouse=True)
def _only_postgres(settings: Settings) -> None:
    if not settings.database_url.startswith("postgresql"):
        pytest.skip("requer PostgreSQL")


def test_concurrent_creates_do_not_exceed_plan_limit(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """10 threads tentam criar fazenda ao mesmo tempo no Standard (limite 1).

    Uma pausa entre "contar fazendas" e "gravar" escancara a janela da corrida: sem o lock
    na assinatura, várias threads leriam count=0 e todas gravariam."""
    original_count = SqlAlchemyFarmRepository.count_by_owner

    def slow_count(self, owner_id):
        count = original_count(self, owner_id)
        time.sleep(0.2)
        return count

    monkeypatch.setattr(SqlAlchemyFarmRepository, "count_by_owner", slow_count)
    container = client.app.state.container
    user = container.register_user().execute(
        email="corrida@vigia.com", name="Corrida", password="senha-forte"
    )
    barrier = threading.Barrier(10)
    results: list[str] = []
    lock = threading.Lock()

    def attempt() -> None:
        barrier.wait()
        try:
            container.create_farm().execute(actor=user, data=FARM)
            outcome = "ok"
        except PlanLimitReached:
            outcome = "limit"
        except Exception as exc:  # pragma: no cover - registra erro inesperado
            outcome = f"erro: {exc!r}"
        with lock:
            results.append(outcome)

    threads = [threading.Thread(target=attempt) for _ in range(10)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)

    assert sorted(results) == ["limit"] * 9 + ["ok"], results
    assert container.get_my_usage().execute(actor=user).farms == 1
