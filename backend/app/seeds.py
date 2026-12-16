"""Datos iniciales. Idempotente: se puede correr en cada arranque."""
import logging
import secrets
from decimal import Decimal

from sqlalchemy.orm import Session

from .config import settings
from .models import ParametroCobro, RolUsuario, Socio, TasaTarjeta, TipoUbicacion, Ubicacion, Usuario
from .security import hash_password

log = logging.getLogger("uvicorn.error")

SOCIOS = [("NEGRO", "Saúl"), ("VERDE", "Verde")]
# comisiones-tarjeta.md. Solo se siembran si faltan: los socios pueden cambiarlos después
TASAS_TARJETA = [
    ("regular", "Contado", 0, Decimal("0")),
    ("msi3", "3 MSI", 1, Decimal("0.0457")),
    ("msi6", "6 MSI", 2, Decimal("0.0757")),
    ("msi9", "9 MSI", 3, Decimal("0.1107")),
]
PARAMETROS_COBRO = [
    ("comision_base_pct", Decimal("0.03")),
    ("cargo_fijo", Decimal("1.00")),
    ("iva_comision", Decimal("0.16")),
]


def sembrar(db: Session) -> None:
    for clave, nombre in SOCIOS:
        if not db.query(Socio).filter_by(clave=clave).first():
            db.add(Socio(clave=clave, nombre=nombre))
    if not db.query(Ubicacion).filter_by(tipo=TipoUbicacion.LOCAL).first():
        db.add(Ubicacion(nombre="Local", tipo=TipoUbicacion.LOCAL, activa=True))
    for clave, nombre, orden, tasa in TASAS_TARJETA:
        if not db.get(TasaTarjeta, clave):
            db.add(TasaTarjeta(clave=clave, nombre=nombre, orden=orden, tasa_msi=tasa))
    for clave, valor in PARAMETROS_COBRO:
        if not db.get(ParametroCobro, clave):
            db.add(ParametroCobro(clave=clave, valor=valor))
    if db.query(Usuario).count() == 0:
        password = settings.admin_initial_password
        if not password:
            password = secrets.token_urlsafe(12)
            log.warning("Usuario inicial 'admin' creado con la contraseña: %s (cámbiala al entrar)", password)
        db.add(Usuario(username="admin", nombre="Administrador", password_hash=hash_password(password),
                       rol=RolUsuario.ADMIN, activo=True))
    db.commit()
