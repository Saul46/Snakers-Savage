"""Administración de usuarios (solo socios). Los usuarios no se borran: se desactivan."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import schemas
from ..database import get_db
from ..models import RolUsuario, Socio, Ubicacion, Usuario
from ..security import cerrar_sesiones, hash_password, require_admin

router = APIRouter(prefix="/api/v1/auth/users", tags=["Usuarios"])


def _obtener(db: Session, user_id: int) -> Usuario:
    user = db.get(Usuario, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")
    return user


@router.get("", response_model=list[schemas.UsuarioOut])
def listar(db: Session = Depends(get_db), _: Usuario = Depends(require_admin)):
    return db.query(Usuario).order_by(Usuario.activo.desc(), Usuario.nombre).all()


@router.post("", response_model=schemas.UsuarioOut)
def crear(payload: schemas.UsuarioCreate, db: Session = Depends(get_db), _: Usuario = Depends(require_admin)):
    if db.query(Usuario).filter(Usuario.username == payload.username).first():
        raise HTTPException(status_code=409, detail=f"Ya existe el usuario '{payload.username}'")

    socio_id = None
    if payload.socio_clave:
        socio_id = db.query(Socio).filter(Socio.clave == payload.socio_clave).one().id
    if payload.ubicacion_id is not None and not db.get(Ubicacion, payload.ubicacion_id):
        raise HTTPException(status_code=404, detail="La ubicación no existe")

    user = Usuario(
        username=payload.username,
        nombre=payload.nombre,
        password_hash=hash_password(payload.password),
        rol=payload.rol,
        socio_id=socio_id,
        ubicacion_id=payload.ubicacion_id,
        activo=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.delete("/{user_id}", response_model=schemas.UsuarioOut)
def desactivar(user_id: int, db: Session = Depends(get_db), actual: Usuario = Depends(require_admin)):
    user = _obtener(db, user_id)
    if user.id == actual.id:
        raise HTTPException(status_code=400, detail="No puedes desactivar tu propia cuenta")
    if user.rol == RolUsuario.ADMIN and user.activo:
        admins_activos = db.query(Usuario).filter(Usuario.rol == RolUsuario.ADMIN, Usuario.activo == True).count()
        if admins_activos <= 1:
            raise HTTPException(status_code=400, detail="Debe quedar al menos un socio activo")
    user.activo = False
    cerrar_sesiones(user)  # al reactivarlo, sus tokens viejos ya no sirven
    db.commit()
    db.refresh(user)
    return user


@router.post("/{user_id}/activate", response_model=schemas.UsuarioOut)
def reactivar(user_id: int, db: Session = Depends(get_db), _: Usuario = Depends(require_admin)):
    user = _obtener(db, user_id)
    user.activo = True
    db.commit()
    db.refresh(user)
    return user


@router.put("/{user_id}/password")
def restablecer_password(
    user_id: int, payload: schemas.PasswordReset, db: Session = Depends(get_db), _: Usuario = Depends(require_admin)
):
    user = _obtener(db, user_id)
    user.password_hash = hash_password(payload.password_nueva)
    cerrar_sesiones(user)
    db.commit()
    return {"detail": "Contraseña restablecida"}
