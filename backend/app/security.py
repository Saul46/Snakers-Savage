"""Contraseñas (bcrypt), JWT, dependencias de autenticación y limitador de intentos de login."""
import threading
import time
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .config import settings
from .database import get_db
from .models import RolUsuario, Usuario

ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_HOURS = 12  # un turno completo

# auto_error=False: sin token respondemos 401 (no el 403 por defecto de HTTPBearer)
security_scheme = HTTPBearer(auto_error=False)


def hash_password(plain_password: str) -> str:
    return bcrypt.hashpw(plain_password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))
    except ValueError:
        return False


def create_access_token(user_id: int, username: str, rol: str, version: int) -> str:
    ahora = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "username": username,
        "rol": rol,
        "ver": version,
        "exp": ahora + timedelta(hours=ACCESS_TOKEN_EXPIRE_HOURS),
        "iat": ahora,
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=ALGORITHM)


def _no_autorizado(detalle: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=detalle)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(security_scheme),
    db: Session = Depends(get_db),
) -> Usuario:
    """Valida el JWT en cada petición y devuelve el usuario activo."""
    if credentials is None:
        raise _no_autorizado("Inicia sesión para continuar")
    try:
        payload = jwt.decode(credentials.credentials, settings.jwt_secret_key, algorithms=[ALGORITHM])
        user_id = int(payload.get("sub"))
        version = int(payload.get("ver"))
    except jwt.ExpiredSignatureError:
        raise _no_autorizado("Tu sesión expiró. Vuelve a iniciar sesión.") from None
    except (jwt.InvalidTokenError, ValueError, TypeError):
        raise _no_autorizado("Sesión no válida") from None

    user = db.query(Usuario).filter(Usuario.id == user_id, Usuario.activo == True).first()
    # Una versión distinta significa que la contraseña cambió o el usuario fue desactivado después de emitir el token
    if not user or user.token_version != version:
        raise _no_autorizado("Sesión no válida")
    return user


def emitir_token(user: Usuario) -> str:
    return create_access_token(user.id, user.username, user.rol.value, user.token_version)


def cerrar_sesiones(user: Usuario) -> None:
    """Invalida todos los tokens emitidos al usuario (hay que hacer commit después)."""
    user.token_version = (user.token_version or 0) + 1


def require_admin(current_user: Usuario = Depends(get_current_user)) -> Usuario:
    if current_user.rol != RolUsuario.ADMIN:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Solo los socios pueden hacer esto")
    return current_user


# ---------------------------------------------------------------------------
# Limitador de intentos de login (en memoria; requiere un solo worker de uvicorn)
# ---------------------------------------------------------------------------
MAX_INTENTOS_LOGIN = 5
VENTANA_BLOQUEO_SEG = 15 * 60

_intentos_fallidos: dict[str, list[float]] = {}
_lock_intentos = threading.Lock()


def _intentos_vigentes(clave: str, ahora: float) -> list[float]:
    vigentes = [t for t in _intentos_fallidos.get(clave, []) if ahora - t < VENTANA_BLOQUEO_SEG]
    if vigentes:
        _intentos_fallidos[clave] = vigentes
    else:
        _intentos_fallidos.pop(clave, None)
    return vigentes


def verificar_bloqueo_login(clave: str) -> None:
    """Lanza 429 si la clave (ip:usuario) acumuló demasiados intentos fallidos recientes."""
    ahora = time.time()
    with _lock_intentos:
        vigentes = _intentos_vigentes(clave, ahora)
        if len(vigentes) >= MAX_INTENTOS_LOGIN:
            minutos = int((VENTANA_BLOQUEO_SEG - (ahora - vigentes[0])) // 60) + 1
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Demasiados intentos fallidos. Intenta de nuevo en {minutos} minuto(s).",
            )


def registrar_login_fallido(clave: str) -> None:
    with _lock_intentos:
        _intentos_fallidos.setdefault(clave, []).append(time.time())


def limpiar_intentos_login(clave: str) -> None:
    with _lock_intentos:
        _intentos_fallidos.pop(clave, None)
