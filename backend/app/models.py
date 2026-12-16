"""Modelos de la base de datos. Todos viven aquí para que Alembic los detecte."""
import enum
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


class RolUsuario(str, enum.Enum):
    ADMIN = "ADMIN"
    VENDEDOR = "VENDEDOR"


class TipoUbicacion(str, enum.Enum):
    LOCAL = "LOCAL"
    TIANGUIS = "TIANGUIS"


class Socio(Base):
    """Dueño de pares del inventario: NEGRO (Saúl) o VERDE."""

    __tablename__ = "socios"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    clave: Mapped[str] = mapped_column(String(10), unique=True)
    nombre: Mapped[str] = mapped_column(String(60))


class Ubicacion(Base):
    """Lugar fijo de venta: el Local o un tianguis. Los eventos semanales de tianguis llegan en la Fase 4."""

    __tablename__ = "ubicaciones"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nombre: Mapped[str] = mapped_column(String(80), unique=True)
    tipo: Mapped[TipoUbicacion] = mapped_column(Enum(TipoUbicacion, name="tipo_ubicacion"))
    activa: Mapped[bool] = mapped_column(Boolean, default=True)


class Usuario(Base):
    __tablename__ = "usuarios"
    __table_args__ = (
        CheckConstraint(
            "rol <> 'VENDEDOR' OR (ubicacion_id IS NOT NULL AND socio_id IS NULL)",
            name="ck_vendedor_con_ubicacion",
        ),
        CheckConstraint("rol <> 'ADMIN' OR ubicacion_id IS NULL", name="ck_admin_sin_ubicacion"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(30), unique=True, index=True)
    nombre: Mapped[str] = mapped_column(String(80))
    password_hash: Mapped[str] = mapped_column(String(100))
    rol: Mapped[RolUsuario] = mapped_column(Enum(RolUsuario, name="rol_usuario"))
    socio_id: Mapped[int | None] = mapped_column(ForeignKey("socios.id"), nullable=True)
    ubicacion_id: Mapped[int | None] = mapped_column(ForeignKey("ubicaciones.id"), nullable=True)
    activo: Mapped[bool] = mapped_column(Boolean, default=True)
    # Va dentro del JWT ("ver"). Subirlo invalida todas las sesiones abiertas del usuario.
    token_version: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    creado_en: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    socio: Mapped[Socio | None] = relationship()
    ubicacion: Mapped[Ubicacion | None] = relationship()


class Modelo(Base):
    """Un modelo por color (p. ej. Nike "Cushlon Blanco/Cremita"). No se borra: se desactiva."""

    __tablename__ = "modelos"
    __table_args__ = (
        UniqueConstraint("marca", "nombre", name="uq_modelo_marca_nombre"),
        CheckConstraint("precio_local > 0", name="ck_modelo_precio_positivo"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    marca: Mapped[str] = mapped_column(String(60))
    nombre: Mapped[str] = mapped_column(String(100))
    precio_local: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    foto: Mapped[str | None] = mapped_column(String(60), nullable=True)
    activo: Mapped[bool] = mapped_column(Boolean, default=True)
    creado_en: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    @property
    def foto_url(self) -> str | None:
        return f"/api/v1/fotos/{self.foto}" if self.foto else None
