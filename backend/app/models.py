"""Modelos de la base de datos. Todos viven aquí para que Alembic los detecte."""
import enum
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


class RolUsuario(str, enum.Enum):
    ADMIN = "ADMIN"
    VENDEDOR = "VENDEDOR"


class TipoUbicacion(str, enum.Enum):
    LOCAL = "LOCAL"
    TIANGUIS = "TIANGUIS"
    EVENTO = "EVENTO"  # la ubicación propia de cada evento de tianguis (no se lista en /ubicaciones)


class MetodoPago(str, enum.Enum):
    EFECTIVO = "EFECTIVO"
    TARJETA = "TARJETA"
    TRANSFERENCIA = "TRANSFERENCIA"


class MotivoAsignacion(str, enum.Enum):
    """Por qué un par vendido quedó a nombre de un socio (PLAN-DESARROLLO §2.1)."""

    UNICO = "UNICO"
    ALTERNA = "ALTERNA"
    INICIO_MAS = "INICIO_MAS"
    VOLADO = "VOLADO"
    CAMBIO = "CAMBIO"  # renglón que solo cobra la diferencia de un cambio: no es un par y no mueve inventario


class EstadoEvento(str, enum.Enum):
    ABIERTO = "ABIERTO"
    CERRADO = "CERRADO"


class EstadoVenta(str, enum.Enum):
    ACTIVA = "ACTIVA"
    CANCELADA = "CANCELADA"


class Socio(Base):
    """Dueño de pares del inventario: NEGRO (Saúl) o VERDE."""

    __tablename__ = "socios"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    clave: Mapped[str] = mapped_column(String(10), unique=True)
    nombre: Mapped[str] = mapped_column(String(60))


class Ubicacion(Base):
    """Lugar de venta: el Local, un tianguis (lugar fijo) o la ubicación propia de un evento de tianguis."""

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


class Existencia(Base):
    """Cuántos pares hay de un modelo y talla, de un socio, en una ubicación. Solo se mueve con
    services.inventario.sumar_existencia."""

    __tablename__ = "existencias"
    __table_args__ = (
        UniqueConstraint("modelo_id", "talla", "socio_id", "ubicacion_id", name="uq_existencia"),
        CheckConstraint("cantidad >= 0", name="ck_existencia_no_negativa"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    modelo_id: Mapped[int] = mapped_column(ForeignKey("modelos.id"), index=True)
    talla: Mapped[Decimal] = mapped_column(Numeric(3, 1))
    socio_id: Mapped[int] = mapped_column(ForeignKey("socios.id"))
    ubicacion_id: Mapped[int] = mapped_column(ForeignKey("ubicaciones.id"))
    cantidad: Mapped[int] = mapped_column(Integer, default=0)


class Entrada(Base):
    """Mercancía que llega (siempre al Local) y cómo se repartió entre los socios."""

    __tablename__ = "entradas"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    fecha: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), index=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    ubicacion_id: Mapped[int] = mapped_column(ForeignKey("ubicaciones.id"))
    nota: Mapped[str | None] = mapped_column(String(200), nullable=True)
    total_pares: Mapped[int] = mapped_column(Integer)

    usuario: Mapped[Usuario] = relationship()
    ubicacion: Mapped[Ubicacion] = relationship()
    detalle: Mapped[list["EntradaDetalle"]] = relationship(
        back_populates="entrada", cascade="all, delete-orphan", order_by="EntradaDetalle.id"
    )


class EntradaDetalle(Base):
    __tablename__ = "entrada_detalle"
    __table_args__ = (CheckConstraint("cantidad > 0", name="ck_entrada_detalle_positiva"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    entrada_id: Mapped[int] = mapped_column(ForeignKey("entradas.id"), index=True)
    modelo_id: Mapped[int] = mapped_column(ForeignKey("modelos.id"))
    talla: Mapped[Decimal] = mapped_column(Numeric(3, 1))
    socio_id: Mapped[int] = mapped_column(ForeignKey("socios.id"))
    cantidad: Mapped[int] = mapped_column(Integer)

    entrada: Mapped[Entrada] = relationship(back_populates="detalle")
    modelo: Mapped[Modelo] = relationship()
    socio: Mapped[Socio] = relationship()


class Bitacora(Base):
    """Registro de acciones sensibles (ajustes de inventario; en fases siguientes, cancelaciones y cierres)."""

    __tablename__ = "bitacora"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    fecha: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), index=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    accion: Mapped[str] = mapped_column(String(40), index=True)
    detalle: Mapped[dict] = mapped_column(JSONB)

    usuario: Mapped[Usuario] = relationship()


class TasaTarjeta(Base):
    """Comisión adicional por modalidad de tarjeta (contado y MSI). Se edita sin tocar código."""

    __tablename__ = "tasas_tarjeta"
    __table_args__ = (CheckConstraint("tasa_msi >= 0 AND tasa_msi < 1", name="ck_tasa_msi_rango"),)

    clave: Mapped[str] = mapped_column(String(10), primary_key=True)
    nombre: Mapped[str] = mapped_column(String(20))
    orden: Mapped[int] = mapped_column(Integer, default=0)
    tasa_msi: Mapped[Decimal] = mapped_column(Numeric(6, 4))


class ParametroCobro(Base):
    """comision_base_pct, cargo_fijo e iva_comision (ver comisiones-tarjeta.md)."""

    __tablename__ = "parametros_cobro"

    clave: Mapped[str] = mapped_column(String(30), primary_key=True)
    valor: Mapped[Decimal] = mapped_column(Numeric(6, 4))


class Venta(Base):
    """Un ticket. Nunca se borra: se cancela completo (estado CANCELADA)."""

    __tablename__ = "ventas"
    __table_args__ = (
        CheckConstraint(
            "(metodo_pago = 'TARJETA') = (modalidad_tarjeta IS NOT NULL)", name="ck_venta_modalidad_solo_tarjeta"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    fecha: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), index=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    ubicacion_id: Mapped[int] = mapped_column(ForeignKey("ubicaciones.id"), index=True)
    metodo_pago: Mapped[MetodoPago] = mapped_column(Enum(MetodoPago, name="metodo_pago"))
    modalidad_tarjeta: Mapped[str | None] = mapped_column(ForeignKey("tasas_tarjeta.clave"), nullable=True)
    total: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    total_promocion: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    comision_total: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    estado: Mapped[EstadoVenta] = mapped_column(
        Enum(EstadoVenta, name="estado_venta"), default=EstadoVenta.ACTIVA, index=True
    )
    cancelada_en: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    cancelada_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"), nullable=True)
    motivo_cancelacion: Mapped[str | None] = mapped_column(String(200), nullable=True)

    usuario: Mapped[Usuario] = relationship(foreign_keys=[usuario_id])
    cancelada_por: Mapped[Usuario | None] = relationship(foreign_keys=[cancelada_por_id])
    ubicacion: Mapped[Ubicacion] = relationship()
    renglones: Mapped[list["VentaRenglon"]] = relationship(
        back_populates="venta", cascade="all, delete-orphan", order_by="VentaRenglon.id"
    )


class VentaRenglon(Base):
    """Un par vendido, con su dueño, el motivo de la asignación y el dinero tal como quedó al vender."""

    __tablename__ = "venta_renglones"
    __table_args__ = (
        CheckConstraint("precio > 0", name="ck_renglon_precio_positivo"),
        Index("ix_renglon_modelo_talla_venta", "modelo_id", "talla", "venta_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    venta_id: Mapped[int] = mapped_column(ForeignKey("ventas.id"))
    modelo_id: Mapped[int] = mapped_column(ForeignKey("modelos.id"))
    talla: Mapped[Decimal] = mapped_column(Numeric(3, 1))
    socio_id: Mapped[int] = mapped_column(ForeignKey("socios.id"))
    motivo: Mapped[MotivoAsignacion] = mapped_column(Enum(MotivoAsignacion, name="motivo_asignacion"))
    precio_lista: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    precio: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    comision: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    neto: Mapped[Decimal] = mapped_column(Numeric(10, 2))

    venta: Mapped[Venta] = relationship(back_populates="renglones")
    modelo: Mapped[Modelo] = relationship()
    socio: Mapped[Socio] = relationship()
    cambios: Mapped[list["Cambio"]] = relationship(
        back_populates="renglon", foreign_keys="Cambio.renglon_id", lazy="selectin", order_by="Cambio.id"
    )

    @property
    def diferencia_cambio(self) -> bool:
        return self.motivo == MotivoAsignacion.CAMBIO

    @property
    def cambiado(self) -> bool:
        return bool(self.cambios)


class Cambio(Base):
    """Un cliente regresó el par de un renglón y se llevó otro. El renglón pasa a ser el par nuevo (y su dinero,
    al dueño del par nuevo); aquí queda qué salió y qué entró. Si el par nuevo cuesta más, la diferencia se cobra
    en una venta aparte (`venta_diferencia_id`)."""

    __tablename__ = "cambios"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    fecha: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    ubicacion_id: Mapped[int] = mapped_column(ForeignKey("ubicaciones.id"))  # donde se hizo el cambio
    venta_id: Mapped[int] = mapped_column(ForeignKey("ventas.id"), index=True)
    renglon_id: Mapped[int] = mapped_column(ForeignKey("venta_renglones.id"), index=True)
    sale_modelo_id: Mapped[int] = mapped_column(ForeignKey("modelos.id"))
    sale_talla: Mapped[Decimal] = mapped_column(Numeric(3, 1))
    sale_socio_id: Mapped[int] = mapped_column(ForeignKey("socios.id"))
    entra_modelo_id: Mapped[int] = mapped_column(ForeignKey("modelos.id"))
    entra_talla: Mapped[Decimal] = mapped_column(Numeric(3, 1))
    entra_socio_id: Mapped[int] = mapped_column(ForeignKey("socios.id"))
    diferencia: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    venta_diferencia_id: Mapped[int | None] = mapped_column(ForeignKey("ventas.id"), nullable=True, index=True)
    motivo: Mapped[str] = mapped_column(String(200))

    renglon: Mapped[VentaRenglon] = relationship(back_populates="cambios", foreign_keys=[renglon_id])


class Corte(Base):
    """Cierre de caja de un usuario en un día: lo esperado en efectivo, lo que contó y la diferencia."""

    __tablename__ = "cortes"
    __table_args__ = (UniqueConstraint("usuario_id", "fecha", name="uq_corte_usuario_dia"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    fecha: Mapped[date] = mapped_column(Date, index=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    ubicacion_id: Mapped[int] = mapped_column(ForeignKey("ubicaciones.id"))
    creado_en: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    efectivo_esperado: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    efectivo_contado: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    diferencia: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    totales: Mapped[dict] = mapped_column(JSONB)  # foto por método de pago al cerrar
    nota: Mapped[str | None] = mapped_column(String(200), nullable=True)

    usuario: Mapped[Usuario] = relationship()
    ubicacion: Mapped[Ubicacion] = relationship()


class EventoTianguis(Base):
    """Un día de tianguis. Tiene su propia ubicación (tipo EVENTO) para su inventario y su alternancia."""

    __tablename__ = "eventos_tianguis"
    __table_args__ = (
        UniqueConstraint("tianguis_id", "fecha", name="uq_evento_tianguis_fecha"),
        CheckConstraint("precio > 0", name="ck_evento_precio_positivo"),
        Index(
            "uq_evento_abierto_por_tianguis", "tianguis_id", unique=True,
            postgresql_where=text("estado = 'ABIERTO'"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tianguis_id: Mapped[int] = mapped_column(ForeignKey("ubicaciones.id"))
    ubicacion_id: Mapped[int] = mapped_column(ForeignKey("ubicaciones.id"), unique=True)
    fecha: Mapped[date] = mapped_column(Date)
    precio: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    estado: Mapped[EstadoEvento] = mapped_column(
        Enum(EstadoEvento, name="estado_evento"), default=EstadoEvento.ABIERTO
    )
    nota: Mapped[str | None] = mapped_column(String(200), nullable=True)
    creado_en: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    creado_por_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    cerrado_en: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    cerrado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"), nullable=True)

    tianguis: Mapped[Ubicacion] = relationship(foreign_keys=[tianguis_id])
    ubicacion: Mapped[Ubicacion] = relationship(foreign_keys=[ubicacion_id])


class Traspaso(Base):
    """Mercancía nueva que se lleva a un evento de tianguis, con su reparto por socio. No sale del Local."""

    __tablename__ = "traspasos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    evento_id: Mapped[int] = mapped_column(ForeignKey("eventos_tianguis.id"), index=True)
    fecha: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    total_pares: Mapped[int] = mapped_column(Integer)

    usuario: Mapped[Usuario] = relationship()
    detalle: Mapped[list["TraspasoDetalle"]] = relationship(
        back_populates="traspaso", cascade="all, delete-orphan", order_by="TraspasoDetalle.id"
    )


class TraspasoDetalle(Base):
    __tablename__ = "traspaso_detalle"
    __table_args__ = (CheckConstraint("cantidad > 0", name="ck_traspaso_detalle_positiva"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    traspaso_id: Mapped[int] = mapped_column(ForeignKey("traspasos.id"), index=True)
    modelo_id: Mapped[int] = mapped_column(ForeignKey("modelos.id"))
    talla: Mapped[Decimal] = mapped_column(Numeric(3, 1))
    socio_id: Mapped[int] = mapped_column(ForeignKey("socios.id"))
    cantidad: Mapped[int] = mapped_column(Integer)

    traspaso: Mapped[Traspaso] = relationship(back_populates="detalle")
    modelo: Mapped[Modelo] = relationship()
    socio: Mapped[Socio] = relationship()
