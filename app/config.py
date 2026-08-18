import os
from functools import lru_cache


class Settings:
    def __init__(self) -> None:
        self.database_url: str = self._normalize_db_url(
            os.environ.get("DATABASE_URL", "sqlite:///./controle_financeiro.db")
        )
        self.secret_key: str = os.environ.get("SECRET_KEY", "dev-secret-change-me")
        self.admin_username: str = os.environ.get("ADMIN_USERNAME", "admin")
        self.admin_password: str = os.environ.get("ADMIN_PASSWORD", "mudeisso123")
        self.meses_alvo_emergencia: int = int(os.environ.get("MESES_ALVO_EMERGENCIA", "4"))

    @staticmethod
    def _normalize_db_url(url: str) -> str:
        # Railway/Heroku-style URLs come as postgres:// ; SQLAlchemy needs postgresql://
        if url.startswith("postgres://"):
            url = url.replace("postgres://", "postgresql://", 1)
        return url


@lru_cache
def get_settings() -> Settings:
    return Settings()
