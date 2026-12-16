from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from .. import schemas
from ..database import get_db
from ..models import Usuario
from ..security import (
    cerrar_sesiones,
    emitir_token,
    get_current_user,
    hash_password,
    limpiar_intentos_login,
    registrar_login_fallido,
    verificar_bloqueo_login,
    verify_password,
)

router = APIRouter(prefix="/api/v1/auth", tags=["Autenticación"])


def normalizar_username(username: str) -> str:
    return "".join(username.split()).lower()


@router.post("/login", response_model=schemas.LoginResponse)
def iniciar_sesion(payload: schemas.LoginRequest, request: Request, db: Session = Depends(get_db)):
    username = normalizar_username(payload.username)
    ip = request.client.host if request.client else "desconocida"
    clave_intentos = f"{ip}:{username}"

    verificar_bloqueo_login(clave_intentos)

    user = db.query(Usuario).filter(Usuario.username == username, Usuario.activo == True).first()
    if not user or not verify_password(payload.password, user.password_hash):
        registrar_login_fallido(clave_intentos)
        raise HTTPException(status_code=401, detail="Usuario o contraseña incorrectos")

    limpiar_intentos_login(clave_intentos)
    return {"access_token": emitir_token(user), "token_type": "bearer", "user": user}


@router.get("/me", response_model=schemas.UsuarioOut)
def mi_usuario(current_user: Usuario = Depends(get_current_user)):
    return current_user


@router.post("/change-password")
def cambiar_mi_password(
    payload: schemas.ChangePasswordRequest,
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(get_current_user),
):
    # 400 (no 401) para que el frontend no cierre la sesión si la contraseña actual es incorrecta
    if not verify_password(payload.password_actual, current_user.password_hash):
        raise HTTPException(status_code=400, detail="La contraseña actual es incorrecta")
    if payload.password_actual == payload.password_nueva:
        raise HTTPException(status_code=400, detail="La nueva contraseña debe ser distinta a la actual")
    current_user.password_hash = hash_password(payload.password_nueva)
    cerrar_sesiones(current_user)  # cierra las otras sesiones; esta recibe un token nuevo
    db.commit()
    return {"detail": "Contraseña actualizada", "access_token": emitir_token(current_user)}
