"""Fixtures de pruebas.

Las pruebas corren contra una BD Postgres aparte (`<bd>_test`, se recrea en cada ejecución), nunca contra la real.
Ejecutar dentro del contenedor de desarrollo:  docker compose exec backend pytest
"""
import itertools
import os
import tempfile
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
os.environ["MEDIA_DIR"] = tempfile.mkdtemp(prefix="fotos_test_")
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
from sqlalchemy import text  # noqa: E402

from app import security  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.seeds import sembrar  # noqa: E402

ADMIN_PASSWORD = "admin-test-123"
VENDEDOR_PASSWORD = "vende-123"
_HASH_ADMIN = security.hash_password(ADMIN_PASSWORD)


@pytest.fixture(scope="session")
def client():
    # El lifespan aplica migraciones y semillas sobre la BD de pruebas
    with TestClient(app) as c:
        yield c


@pytest.fixture(autouse=True)
def limpiar_datos(client):
    """Cada prueba empieza solo con el admin (activo y con su contraseña original), socios y el Local."""
    sesion = SessionLocal()
    tablas = (
        "traspaso_detalle, traspasos, eventos_tianguis, cortes, venta_renglones, ventas, bitacora, "
        "entrada_detalle, entradas, existencias, modelos"
    )
    sesion.execute(text(f"TRUNCATE {tablas} RESTART IDENTITY CASCADE"))
    sesion.execute(text("DELETE FROM usuarios WHERE username <> 'admin'"))
    sesion.execute(text("DELETE FROM ubicaciones WHERE nombre <> 'Local'"))
    sesion.execute(text("UPDATE usuarios SET activo = true, password_hash = :h WHERE username = 'admin'"),
                   {"h": _HASH_ADMIN})
    # La configuración de cobro vuelve a sus valores sembrados
    sesion.execute(text("DELETE FROM tasas_tarjeta"))
    sesion.execute(text("DELETE FROM parametros_cobro"))
    sesion.commit()
    sembrar(sesion)
    sesion.close()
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
def ubicacion_local(db) -> int:
    from app.models import Ubicacion

    return db.query(Ubicacion).filter_by(nombre="Local").one().id


@pytest.fixture
def crear_vendedor(client, admin_headers, ubicacion_local):
    def _crear(username: str = "vendedor_test", password: str = VENDEDOR_PASSWORD) -> int:
        res = client.post("/api/v1/auth/users", headers=admin_headers, json={
            "username": username, "nombre": "Vendedor Pruebas", "password": password,
            "rol": "VENDEDOR", "ubicacion_id": ubicacion_local,
        })
        assert res.status_code == 200, res.text
        return res.json()["id"]

    return _crear


@pytest.fixture
def vendedor_id(crear_vendedor) -> int:
    return crear_vendedor()


@pytest.fixture
def vendedor_headers(client, vendedor_id):
    return login(client, "vendedor_test", VENDEDOR_PASSWORD)


_nombres = itertools.count(1)


@pytest.fixture
def crear_modelo(client, admin_headers):
    def _crear(**cambios) -> dict:
        datos = {"marca": "Nike", "nombre": f"Cushlon Blanco/Cremita {next(_nombres)}", "precio_local": "1299.00"}
        datos.update(cambios)
        res = client.post("/api/v1/modelos", headers=admin_headers, json=datos)
        assert res.status_code == 200, res.text
        return res.json()

    return _crear


def renglones_caja_25(modelo_id: int) -> list[dict]:
    """Caja de 25 pares en 5 tallas: Negro 13, Verde 12."""
    return [
        {"modelo_id": modelo_id, "talla": "4", "total": 5, "negro": 3, "verde": 2},
        {"modelo_id": modelo_id, "talla": "4.5", "total": 5, "negro": 3, "verde": 2},
        {"modelo_id": modelo_id, "talla": "5", "total": 5, "negro": 3, "verde": 2},
        {"modelo_id": modelo_id, "talla": "5.5", "total": 5, "negro": 2, "verde": 3},
        {"modelo_id": modelo_id, "talla": "6", "total": 5, "negro": 2, "verde": 3},
    ]


@pytest.fixture
def entrada_caja_25(client, admin_headers, crear_modelo) -> dict:
    """Registra la caja de 25 (Negro 13, Verde 12) y devuelve el modelo."""
    m = crear_modelo()
    res = client.post("/api/v1/entradas", headers=admin_headers, json={"renglones": renglones_caja_25(m["id"])})
    assert res.status_code == 200, res.text
    return m


@pytest.fixture
def existencias(db, ubicacion_local):
    """existencias(modelo_id, {"4": (negro, verde)}, ubicacion_id=Local): carga pares con sumar_existencia."""
    from decimal import Decimal

    from app.models import Socio
    from app.services.inventario import sumar_existencia

    socios = {s.clave: s.id for s in db.query(Socio).all()}

    def _cargar(modelo_id: int, por_talla: dict[str, tuple[int, int]], ubicacion_id: int | None = None) -> None:
        for talla, (negro, verde) in por_talla.items():
            for clave, n in (("NEGRO", negro), ("VERDE", verde)):
                if n:
                    sumar_existencia(db, modelo_id, Decimal(talla), socios[clave], ubicacion_id or ubicacion_local, n)
        db.commit()

    return _cargar


@pytest.fixture
def crear_tianguis(client, admin_headers):
    """crear_tianguis("Ecatepec") → id del lugar de tianguis."""
    def _crear(nombre: str = "Tianguis Ecatepec") -> int:
        res = client.post("/api/v1/ubicaciones", headers=admin_headers, json={"nombre": nombre})
        assert res.status_code == 200, res.text
        return res.json()["id"]

    return _crear


@pytest.fixture
def crear_evento(client, admin_headers):
    """crear_evento(tianguis_id, fecha="2026-12-20", precio="500") → EventoOut."""
    def _crear(tianguis_id: int, fecha: str = "2026-12-20", precio: str = "500.00") -> dict:
        res = client.post("/api/v1/eventos", headers=admin_headers,
                          json={"tianguis_id": tianguis_id, "fecha": fecha, "precio": precio})
        assert res.status_code == 200, res.text
        return res.json()

    return _crear
