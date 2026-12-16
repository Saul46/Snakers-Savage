"""Aplica las migraciones de Alembic al arrancar la API (upgrade head)."""
from pathlib import Path

from alembic import command
from alembic.config import Config


def _config() -> Config:
    cfg = Config()
    cfg.set_main_option("script_location", str(Path(__file__).parent / "migrations"))
    return cfg


def aplicar_migraciones() -> None:
    command.upgrade(_config(), "head")
