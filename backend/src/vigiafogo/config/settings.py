from functools import lru_cache
from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

INSECURE_SECRETS = {"dev-insecure-secret", "troque-este-valor"}


class Settings(BaseSettings):
    """Configuração da aplicação.

    Só DATABASE_URL e JWT_SECRET costumam ir no .env; o resto tem padrão aqui.
    """

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite:///./vigiafogo.db"
    jwt_secret: str = "dev-insecure-secret"

    environment: Literal["local", "test", "production"] = "local"
    log_level: str = "INFO"
    access_token_ttl_minutes: int = 15
    refresh_token_ttl_days: int = 7
    default_plan_code: str = "standard"
    # Chave Fernet para cifrar senhas de câmera. Em dev, se vazia, é derivada do JWT_SECRET.
    # Como gerar: veja .env.example.
    camera_credentials_key: str | None = None
    # Origens autorizadas a chamar a API pelo navegador (app web/Expo). Separe por vírgula.
    # Em produção, liste os domínios reais; "*" só é aceito fora de produção.
    cors_origins: str = "*"

    @model_validator(mode="after")
    def _require_strong_secret_in_production(self) -> "Settings":
        if self.environment == "production" and (
            self.jwt_secret in INSECURE_SECRETS or len(self.jwt_secret) < 32
        ):
            raise ValueError("JWT_SECRET precisa ser definido (>= 32 caracteres) em produção.")
        if self.environment == "production" and not self.camera_credentials_key:
            raise ValueError("CAMERA_CREDENTIALS_KEY precisa ser definida em produção.")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
