"""Datos iniciales. Idempotente: se puede correr en cada arranque."""
import logging
import secrets

from sqlalchemy.orm import Session

from .config import settings
from .models import RolUsuario, Socio, TipoUbicacion, Ubicacion, Usuario
from .security import hash_password

log = logging.getLogger("uvicorn.error")

SOCIOS = [("NEGRO", "Saúl"), ("VERDE", "Verde")]


def sembrar(db: Session) -> None:
    for clave, nombre in SOCIOS:
        if not db.query(Socio).filter_by(clave=clave).first():
            db.add(Socio(clave=clave, nombre=nombre))
    if not db.query(Ubicacion).filter_by(tipo=TipoUbicacion.LOCAL).first():
        db.add(Ubicacion(nombre="Local", tipo=TipoUbicacion.LOCAL, activa=True))
    if db.query(Usuario).count() == 0:
        password = settings.admin_initial_password
        if not password:
            password = secrets.token_urlsafe(12)
            log.warning("Usuario inicial 'admin' creado con la contraseña: %s (cámbiala al entrar)", password)
        db.add(Usuario(username="admin", nombre="Administrador", password_hash=hash_password(password),
                       rol=RolUsuario.ADMIN, activo=True))
    db.commit()
