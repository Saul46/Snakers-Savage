"""Schemas Pydantic de entrada y salida."""
import re
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from pydantic_core import PydanticCustomError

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


USERNAME_PATTERN = r"^[a-z0-9_.]{3,30}$"


class UsuarioCreate(BaseModel):
    username: str = Field(max_length=60)
    nombre: str = Field(max_length=80)
    password: str = Field(min_length=6, max_length=200)
    rol: RolUsuario
    socio_clave: Literal["NEGRO", "VERDE"] | None = None
    ubicacion_id: int | None = None

    @field_validator("username")
    @classmethod
    def _normalizar_username(cls, v: str) -> str:
        v = "".join(v.split()).lower()
        if not re.fullmatch(USERNAME_PATTERN, v):
            raise PydanticCustomError(
                "username_invalido", "debe tener de 3 a 30 caracteres: letras sin acento, números, punto o guion bajo"
            )
        return v

    @field_validator("nombre")
    @classmethod
    def _limpiar_nombre(cls, v: str) -> str:
        v = " ".join(v.split())
        if len(v) < 2:
            raise PydanticCustomError("nombre_corto", "debe tener al menos 2 letras")
        return v

    @model_validator(mode="after")
    def _segun_rol(self):
        if self.rol == RolUsuario.VENDEDOR:
            if self.ubicacion_id is None:
                raise PydanticCustomError("vendedor_sin_ubicacion", "un vendedor necesita una ubicación")
            if self.socio_clave is not None:
                raise PydanticCustomError("vendedor_con_socio", "un vendedor no pertenece a ningún socio")
        if self.rol == RolUsuario.ADMIN and self.ubicacion_id is not None:
            raise PydanticCustomError("admin_con_ubicacion", "un socio no se asigna a una ubicación")
        return self


class PasswordReset(BaseModel):
    password_nueva: str = Field(min_length=6, max_length=200)



def _texto_limpio(v: str) -> str:
    v = " ".join(v.split())
    if not v:
        raise PydanticCustomError("texto_vacio", "no puede ir vacío")
    return v


class ModeloIn(BaseModel):
    marca: str = Field(max_length=60)
    nombre: str = Field(max_length=100)
    precio_local: Decimal = Field(gt=0, max_digits=10, decimal_places=2)

    @field_validator("marca", "nombre")
    @classmethod
    def _limpiar(cls, v: str) -> str:
        return _texto_limpio(v)


class ModeloOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    marca: str
    nombre: str
    precio_local: Decimal
    foto_url: str | None
    activo: bool
