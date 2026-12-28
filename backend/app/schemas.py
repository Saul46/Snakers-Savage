"""Schemas Pydantic de entrada y salida."""
import re
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator, model_validator
from pydantic_core import PydanticCustomError

from .models import EstadoEvento, EstadoVenta, MetodoPago, MotivoAsignacion, RolUsuario, TipoUbicacion
from .tallas import texto_talla, validar_talla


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


class _ConTalla(BaseModel):
    @field_serializer("talla", check_fields=False)
    def _talla_texto(self, t: Decimal) -> str:
        return texto_talla(t)


class RenglonEntrada(BaseModel):
    modelo_id: int
    talla: Decimal
    total: int = Field(ge=1, le=500)
    negro: int = Field(ge=0, le=500)
    verde: int = Field(ge=0, le=500)

    @field_validator("talla", mode="before")
    @classmethod
    def _talla(cls, v) -> Decimal:
        return validar_talla(v)

    @model_validator(mode="after")
    def _cuadra(self):
        suma = self.negro + self.verde
        if suma != self.total:
            raise PydanticCustomError(
                "reparto_no_cuadra",
                "en la talla {talla} el reparto Negro + Verde ({suma}) no da el total ({total})",
                {"talla": texto_talla(self.talla), "suma": suma, "total": self.total},
            )
        return self


class EntradaIn(BaseModel):
    nota: str | None = Field(default=None, max_length=200)
    renglones: list[RenglonEntrada] = Field(min_length=1, max_length=200)

    @field_validator("nota")
    @classmethod
    def _nota(cls, v: str | None) -> str | None:
        v = " ".join(v.split()) if v else ""
        return v or None

    @model_validator(mode="after")
    def _sin_repetidos(self):
        vistos: set[tuple[int, Decimal]] = set()
        for r in self.renglones:
            clave = (r.modelo_id, r.talla)
            if clave in vistos:
                raise PydanticCustomError(
                    "renglon_repetido",
                    "el modelo {modelo_id} en la talla {talla} viene repetido: júntalo en un solo renglón",
                    {"modelo_id": r.modelo_id, "talla": texto_talla(r.talla)},
                )
            vistos.add(clave)
        return self


class UsuarioCorto(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    nombre: str


class UbicacionCorta(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    nombre: str


class SocioCorto(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    clave: str
    nombre: str


class EntradaDetalleOut(_ConTalla):
    model_config = ConfigDict(from_attributes=True)
    modelo: ModeloOut
    talla: Decimal
    socio: SocioCorto
    cantidad: int


class EntradaOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    fecha: datetime
    usuario: UsuarioCorto
    ubicacion: UbicacionCorta
    nota: str | None
    total_pares: int
    detalle: list[EntradaDetalleOut]



ClaveSocio = Literal["NEGRO", "VERDE"]


class CeldaInventario(BaseModel):
    NEGRO: int
    VERDE: int


class FilaInventario(BaseModel):
    modelo: ModeloOut
    celdas: dict[str, CeldaInventario]
    total_negro: int
    total_verde: int


class AjusteIn(BaseModel):
    modelo_id: int
    talla: Decimal
    socio_clave: ClaveSocio
    ubicacion_id: int
    cantidad_nueva: int = Field(ge=0, le=10000)
    motivo: str = Field(max_length=200)

    @field_validator("talla", mode="before")
    @classmethod
    def _talla(cls, v) -> Decimal:
        return validar_talla(v)

    @field_validator("motivo")
    @classmethod
    def _motivo(cls, v: str) -> str:
        v = " ".join(v.split())
        if len(v) < 3:
            raise PydanticCustomError("motivo_corto", "escribe el motivo (al menos 3 letras)")
        return v


class AjusteOut(BaseModel):
    antes: int
    despues: int


class BitacoraOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    fecha: datetime
    usuario: UsuarioCorto
    accion: str
    detalle: dict


class TasaOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    clave: str
    nombre: str
    tasa_msi: Decimal


class ConfigCobroOut(BaseModel):
    parametros: dict[str, Decimal]
    tasas: list[TasaOut]


class TasaIn(BaseModel):
    tasa_msi: Decimal = Field(ge=0, lt=1, max_digits=6, decimal_places=4)


class ParametroIn(BaseModel):
    valor: Decimal = Field(ge=0, lt=100, max_digits=6, decimal_places=4)


# --- Ventas -------------------------------------------------------------------------------------------------------

ModalidadTarjeta = Literal["regular", "msi3", "msi6", "msi9"]
Dinero = Annotated[Decimal, Field(gt=0, max_digits=10, decimal_places=2)]


class RenglonVentaIn(BaseModel):
    modelo_id: int
    talla: Decimal
    precio: Dinero | None = None

    @field_validator("talla", mode="before")
    @classmethod
    def _talla(cls, v) -> Decimal:
        return validar_talla(v)


class VentaIn(BaseModel):
    evento_id: int | None = None  # solo para socios: vender en un evento abierto. Al vendedor se le ignora
    metodo_pago: MetodoPago
    modalidad_tarjeta: ModalidadTarjeta | None = None
    total_promocion: Dinero | None = None
    renglones: list[RenglonVentaIn] = Field(min_length=1, max_length=50)

    @model_validator(mode="after")
    def _modalidad(self):
        if self.metodo_pago == MetodoPago.TARJETA and not self.modalidad_tarjeta:
            raise PydanticCustomError("modalidad_requerida", "con tarjeta elige contado o meses sin intereses")
        if self.metodo_pago != MetodoPago.TARJETA and self.modalidad_tarjeta:
            raise PydanticCustomError("modalidad_sin_tarjeta", "la modalidad solo aplica a pagos con tarjeta")
        if self.total_promocion is not None and self.total_promocion < Decimal("0.01") * len(self.renglones):
            raise PydanticCustomError(
                "promocion_insuficiente", "el total de promoción debe dar al menos $0.01 por par"
            )
        return self


class RenglonVentaOut(_ConTalla):
    model_config = ConfigDict(from_attributes=True)
    id: int
    modelo: ModeloOut
    talla: Decimal
    socio: SocioCorto
    motivo: MotivoAsignacion
    precio_lista: Decimal
    precio: Decimal
    comision: Decimal
    neto: Decimal
    cambiado: bool = False  # el cliente cambió este par: el renglón ya es el par nuevo
    diferencia_cambio: bool = False  # solo cobra la diferencia de un cambio (no es un par)


class VentaOut(BaseModel):
    """Para socios: con el dueño de cada par, la comisión y el neto."""

    model_config = ConfigDict(from_attributes=True)
    id: int
    fecha: datetime
    usuario: UsuarioCorto
    ubicacion: UbicacionCorta
    metodo_pago: MetodoPago
    modalidad_tarjeta: str | None
    total: Decimal
    total_promocion: Decimal | None
    comision_total: Decimal
    estado: EstadoVenta
    cancelada_en: datetime | None
    cancelada_por: UsuarioCorto | None
    motivo_cancelacion: str | None
    renglones: list[RenglonVentaOut]


class RenglonVendedorOut(_ConTalla):
    model_config = ConfigDict(from_attributes=True)
    id: int
    modelo: ModeloOut
    talla: Decimal
    precio_lista: Decimal  # el precio del lugar al vender (no dice nada de socios): base de la diferencia de un cambio
    precio: Decimal
    cambiado: bool = False
    diferencia_cambio: bool = False


class VentaVendedorOut(BaseModel):
    """Para vendedores: sin socio, comisión ni neto (CLAUDE.md §6)."""

    model_config = ConfigDict(from_attributes=True)
    id: int
    fecha: datetime
    metodo_pago: MetodoPago
    modalidad_tarjeta: str | None
    total: Decimal
    renglones: list[RenglonVendedorOut]


class CancelacionIn(BaseModel):
    motivo: str = Field(max_length=200)

    @field_validator("motivo")
    @classmethod
    def _motivo(cls, v: str) -> str:
        v = " ".join(v.split())
        if len(v) < 3:
            raise PydanticCustomError("motivo_corto", "escribe el motivo (al menos 3 letras)")
        return v


class CambioIn(BaseModel):
    """El par que se lleva el cliente a cambio del que regresa. `evento_id`: solo socios (cambiar en un evento)."""

    modelo_id: int
    talla: Decimal
    motivo: str = Field(max_length=200)
    evento_id: int | None = None
    metodo_pago: MetodoPago | None = None  # solo si el par nuevo cuesta más: cómo se paga la diferencia
    modalidad_tarjeta: ModalidadTarjeta | None = None

    @field_validator("talla", mode="before")
    @classmethod
    def _talla(cls, v) -> Decimal:
        return validar_talla(v)

    @field_validator("motivo")
    @classmethod
    def _motivo(cls, v: str) -> str:
        v = " ".join(v.split())
        if len(v) < 3:
            raise PydanticCustomError("motivo_corto", "escribe el motivo (al menos 3 letras)")
        return v

    @model_validator(mode="after")
    def _modalidad(self):
        if self.metodo_pago == MetodoPago.TARJETA and not self.modalidad_tarjeta:
            raise PydanticCustomError("modalidad_requerida", "con tarjeta elige contado o meses sin intereses")
        if self.metodo_pago != MetodoPago.TARJETA and self.modalidad_tarjeta:
            raise PydanticCustomError("modalidad_sin_tarjeta", "la modalidad solo aplica a pagos con tarjeta")
        return self


class CambioOut(BaseModel):
    """Igual para socios y vendedores: no dice de quién es ningún par."""

    id: int
    diferencia: Decimal
    venta_diferencia_id: int | None


# --- Corte de caja ------------------------------------------------------------------------------------------------


class TotalMetodo(BaseModel):
    tickets: int = 0
    pares: int = 0
    total: Decimal = Decimal("0.00")


class Canceladas(BaseModel):
    tickets: int = 0
    total: Decimal = Decimal("0.00")


class CorteOut(BaseModel):
    """Un cierre de caja registrado. No lleva socios ni comisiones: lo puede ver el vendedor."""

    model_config = ConfigDict(from_attributes=True)
    id: int
    fecha: date
    usuario: UsuarioCorto
    ubicacion: UbicacionCorta
    creado_en: datetime
    efectivo_esperado: Decimal
    efectivo_contado: Decimal
    diferencia: Decimal
    nota: str | None


class CorteMioOut(BaseModel):
    """La caja de hoy de quien la consulta. Sin comisión: también es la vista del vendedor."""

    fecha: date
    tickets: int
    pares: int
    por_metodo: dict[MetodoPago, TotalMetodo]
    total: Decimal
    efectivo_esperado: Decimal
    canceladas: Canceladas
    cierre: CorteOut | None
    vendido_despues_del_cierre: Decimal


class FilaCorte(BaseModel):
    usuario: UsuarioCorto
    ubicaciones: list[UbicacionCorta]  # donde vendió ese día, más la de su cierre
    tickets: int
    pares: int
    por_metodo: dict[MetodoPago, TotalMetodo]
    total: Decimal
    comision: Decimal
    canceladas: Canceladas
    cierre: CorteOut | None
    vendido_despues_del_cierre: Decimal


class TotalesCorte(BaseModel):
    tickets: int
    pares: int
    por_metodo: dict[MetodoPago, TotalMetodo]
    total: Decimal
    comision: Decimal
    canceladas: Canceladas


class CorteDiaOut(BaseModel):
    fecha: date
    por_vendedor: list[FilaCorte]
    totales: TotalesCorte


class CierreIn(BaseModel):
    efectivo_contado: Annotated[Decimal, Field(ge=0, max_digits=10, decimal_places=2)]
    nota: str | None = Field(default=None, max_length=200)

    @field_validator("nota")
    @classmethod
    def _nota(cls, v: str | None) -> str | None:
        v = " ".join(v.split()) if v else ""
        return v or None


# --- Resumen por socio --------------------------------------------------------------------------------------------


class CifrasSocio(BaseModel):
    pares: int
    bruto: Decimal
    comision: Decimal
    neto: Decimal


class ResumenSocio(CifrasSocio):
    clave: str
    nombre: str


class DiaResumen(BaseModel):
    fecha: date
    socios: dict[str, CifrasSocio]


class ResumenSociosOut(BaseModel):
    desde: date
    hasta: date
    socios: list[ResumenSocio]
    por_dia: list[DiaResumen]



# --- Tianguis -----------------------------------------------------------------------------------------------------


class TianguisIn(BaseModel):
    nombre: str = Field(max_length=60)

    @field_validator("nombre")
    @classmethod
    def _nombre(cls, v: str) -> str:
        v = " ".join(v.split())
        if len(v) < 2:
            raise PydanticCustomError("nombre_corto", "debe tener al menos 2 letras")
        return v


class EventoIn(BaseModel):
    tianguis_id: int
    fecha: date
    precio: Dinero
    nota: str | None = Field(default=None, max_length=200)

    @field_validator("nota")
    @classmethod
    def _nota(cls, v: str | None) -> str | None:
        v = " ".join(v.split()) if v else ""
        return v or None


class EventoCambioIn(BaseModel):
    precio: Dinero | None = None
    nota: str | None = Field(default=None, max_length=200)

    @field_validator("nota")
    @classmethod
    def _nota(cls, v: str | None) -> str | None:
        v = " ".join(v.split()) if v else ""
        return v or None


class EventoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    tianguis: UbicacionCorta
    ubicacion: UbicacionCorta
    fecha: date
    precio: Decimal
    estado: EstadoEvento
    nota: str | None
    creado_en: datetime
    cerrado_en: datetime | None
    pares_en_evento: int = 0


class RenglonTraspaso(BaseModel):
    modelo_id: int
    talla: Decimal
    negro: int = Field(ge=0, le=500)
    verde: int = Field(ge=0, le=500)

    @field_validator("talla", mode="before")
    @classmethod
    def _talla(cls, v) -> Decimal:
        return validar_talla(v)

    @model_validator(mode="after")
    def _algo(self):
        if self.negro + self.verde == 0:
            raise PydanticCustomError(
                "renglon_vacio", "en la talla {talla} no hay pares que agregar", {"talla": texto_talla(self.talla)}
            )
        return self


class TraspasoIn(BaseModel):
    renglones: list[RenglonTraspaso] = Field(min_length=1, max_length=200)

    @model_validator(mode="after")
    def _sin_repetidos(self):
        vistos: set[tuple[int, Decimal]] = set()
        for r in self.renglones:
            clave = (r.modelo_id, r.talla)
            if clave in vistos:
                raise PydanticCustomError(
                    "renglon_repetido",
                    "el modelo {modelo_id} en la talla {talla} viene repetido: júntalo en un solo renglón",
                    {"modelo_id": r.modelo_id, "talla": texto_talla(r.talla)},
                )
            vistos.add(clave)
        return self


class TraspasoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    evento_id: int
    fecha: datetime
    usuario: UsuarioCorto
    total_pares: int
    detalle: list[EntradaDetalleOut]



class EventoLugar(BaseModel):
    id: int
    nombre: str
    precio: Decimal


class LugarVentaOut(BaseModel):
    """Dónde vende quien llama. Sin socios: también lo ve el vendedor."""

    ubicacion: UbicacionCorta
    evento: EventoLugar | None


class ExistenciaModeloOut(BaseModel):
    """Pares de un modelo en el lugar donde se vende, sumando a los dos socios (sin decir de quién son)."""

    modelo: ModeloOut
    precio: Decimal  # el del lugar: precio_local, o el del evento
    tallas: dict[str, int]  # las 15 tallas
    total: int


class ExistenciasLugarOut(BaseModel):
    lugar: LugarVentaOut
    modelos: list[ExistenciaModeloOut]


class CierreEventoOut(BaseModel):
    evento: EventoOut
    regresados: dict[str, int]



class ResumenEventoSocio(BaseModel):
    llevados: int
    vendidos: int  # pares que salieron del evento en sus ventas, con el dueño que tenían al venderse
    regresados: int
    en_evento: int
    entraron_por_cambio: int  # pares que regresó un cliente en un cambio hecho en el evento
    salieron_por_cambio: int  # pares que se llevó un cliente en un cambio hecho en el evento
    bruto: Decimal
    comision: Decimal
    neto: Decimal


class ResumenEventoOut(BaseModel):
    evento: EventoOut
    por_socio: dict[str, ResumenEventoSocio]
    tickets: int
    por_metodo: dict[MetodoPago, TotalMetodo]
    total: Decimal


class TianguisVentas(BaseModel):
    id: int
    nombre: str
    eventos: int
    pares: int
    bruto: Decimal


class ModeloVentas(BaseModel):
    modelo: ModeloOut
    pares: int
    bruto: Decimal


class ReporteTianguisOut(BaseModel):
    desde: date
    hasta: date
    tianguis: list[TianguisVentas]
    modelos: list[ModeloVentas]
