from dataclasses import dataclass

from vigiafogo.application.ports.health import DatabaseHealthCheck


@dataclass(frozen=True)
class HealthStatus:
    database_ok: bool

    @property
    def ok(self) -> bool:
        return self.database_ok


class CheckHealth:
    def __init__(self, database: DatabaseHealthCheck) -> None:
        self._database = database

    def execute(self) -> HealthStatus:
        return HealthStatus(database_ok=self._database.is_healthy())
