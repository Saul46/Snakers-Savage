"""Fixtures de pruebas.

Las pruebas corren contra una BD Postgres aparte (`<bd>_test`, se recrea en cada ejecución), nunca contra la real.
Ejecutar dentro del contenedor de desarrollo:  docker compose exec backend pytest
"""
import os
from urllib.parse import urlsplit, urlunsplit

import psycopg2
import pytest


def _url_con_bd(url: str, bd: str) -> str:
    partes = urlsplit(url)
    return urlunsplit(partes._replace(path=f"/{bd}"))


_URL_ORIGINAL = os.environ.get("DATABASE_URL", "")
_URL_TEST = os.environ.get("TEST_DATABASE_URL") or _url_con_bd(
    _URL_ORIGINAL, urlsplit(_URL_ORIGINAL).path.lstrip("/") + "_test"
)
_NOMBRE_BD_TEST = urlsplit(_URL_TEST).path.lstrip("/")
assert _NOMBRE_BD_TEST.endswith("_test"), "Por seguridad, la BD de pruebas debe terminar en _test"

# Debe configurarse ANTES de importar la app (config.py lee el entorno al importarse)
os.environ["DATABASE_URL"] = _URL_TEST
os.environ["ADMIN_INITIAL_PASSWORD"] = "admin-test-123"
os.environ.setdefault("JWT_SECRET_KEY", "clave-solo-para-pruebas-" + "x" * 32)


def _recrear_bd_test() -> None:
    conn = psycopg2.connect(_url_con_bd(_URL_TEST, "postgres"))
    conn.autocommit = True
    with conn.cursor() as cur:
        cur.execute(f'DROP DATABASE IF EXISTS "{_NOMBRE_BD_TEST}" WITH (FORCE)')
        cur.execute(f'CREATE DATABASE "{_NOMBRE_BD_TEST}"')
    conn.close()


_recrear_bd_test()

from fastapi.testclient import TestClient  # noqa: E402

from app import security  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402

ADMIN_PASSWORD = "admin-test-123"
VENDEDOR_PASSWORD = "vende-123"


@pytest.fixture(scope="session")
def client():
    # El lifespan aplica migraciones y semillas sobre la BD de pruebas
    with TestClient(app) as c:
        yield c


@pytest.fixture(autouse=True)
def limpiar_datos(client):
    security._intentos_fallidos.clear()
    yield


@pytest.fixture
def db():
    sesion = SessionLocal()
    yield sesion
    sesion.close()


def login(client, username: str, password: str) -> dict:
    res = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


@pytest.fixture
def admin_headers(client):
    return login(client, "admin", ADMIN_PASSWORD)


@pytest.fixture
def crear_vendedor(db):
    """Provisional (Tarea 3): inserta directo en la BD. En la Tarea 4 pasa a usar la API."""
    from app.models import RolUsuario, Ubicacion, Usuario

    def _crear(username: str = "vendedor_test", password: str = VENDEDOR_PASSWORD) -> int:
        existente = db.query(Usuario).filter_by(username=username).first()
        if existente:
            return existente.id
        local = db.query(Ubicacion).filter_by(nombre="Local").one()
        u = Usuario(username=username, nombre="Vendedor Pruebas", password_hash=security.hash_password(password),
                    rol=RolUsuario.VENDEDOR, ubicacion_id=local.id, activo=True)
        db.add(u)
        db.commit()
        return u.id

    return _crear


@pytest.fixture
def vendedor_headers(client, crear_vendedor):
    crear_vendedor()
    return login(client, "vendedor_test", VENDEDOR_PASSWORD)
