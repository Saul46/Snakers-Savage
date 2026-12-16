from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

router = APIRouter(prefix="/api/v1/auth", tags=["Autenticación"])


class LoginRequest(BaseModel):
    username: str
    password: str


@router.post("/login")
def iniciar_sesion(payload: LoginRequest):
    # Provisional: el login real llega en la Tarea 3.
    raise HTTPException(status_code=401, detail="Usuario o contraseña incorrectos")
