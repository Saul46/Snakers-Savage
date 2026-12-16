"""Configuración leída del entorno. El backend no arranca sin DATABASE_URL ni JWT_SECRET_KEY."""
import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    database_url: str
    jwt_secret_key: str
    admin_initial_password: str | None
    frontend_origins: list[str]
    media_dir: str


def _cargar() -> Settings:
    database_url = os.getenv("DATABASE_URL", "").strip()
    if not database_url:
        raise RuntimeError("Falta DATABASE_URL")
    jwt_secret_key = os.getenv("JWT_SECRET_KEY", "")
    if len(jwt_secret_key) < 32:
        raise RuntimeError("Falta JWT_SECRET_KEY (mínimo 32 caracteres)")
    origenes = [o.strip() for o in os.getenv("FRONTEND_ORIGINS", "http://localhost:3001").split(",") if o.strip()]
    return Settings(
        database_url=database_url,
        jwt_secret_key=jwt_secret_key,
        admin_initial_password=os.getenv("ADMIN_INITIAL_PASSWORD") or None,
        frontend_origins=origenes,
        media_dir=os.getenv("MEDIA_DIR", "/data/fotos"),
    )


settings = _cargar()
