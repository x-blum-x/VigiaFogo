from vigiafogo.application.use_cases.check_health import CheckHealth


class FakeDatabase:
    def __init__(self, healthy: bool) -> None:
        self.healthy = healthy

    def is_healthy(self) -> bool:
        return self.healthy


def test_ok_when_database_healthy() -> None:
    assert CheckHealth(FakeDatabase(True)).execute().ok


def test_not_ok_when_database_down() -> None:
    result = CheckHealth(FakeDatabase(False)).execute()
    assert not result.ok
    assert not result.database_ok
