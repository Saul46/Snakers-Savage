"""Schemas Pydantic de entrada y salida."""
from pydantic import BaseModel, ConfigDict, Field

from .models import RolUsuario, TipoUbicacion


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=60)
    password: str = Field(min_length=1, max_length=200)


class ChangePasswordRequest(BaseModel):
    password_actual: str = Field(min_length=1, max_length=200)
    password_nueva: str = Field(min_length=6, max_length=200)


class SocioOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    clave: str
    nombre: str


class UbicacionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    nombre: str
    tipo: TipoUbicacion
    activa: bool


class UsuarioOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    username: str
    nombre: str
    rol: RolUsuario
    activo: bool
    socio: SocioOut | None
    ubicacion: UbicacionOut | None


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UsuarioOut
