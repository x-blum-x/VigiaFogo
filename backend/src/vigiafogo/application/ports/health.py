from typing import Protocol


class DatabaseHealthCheck(Protocol):
    """Porta para verificar se o banco de dados responde."""

    def is_healthy(self) -> bool: ...
