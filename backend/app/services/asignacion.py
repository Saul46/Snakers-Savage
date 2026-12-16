"""Asignación "uno y uno" (PLAN-DESARROLLO §2.1): de qué socio es el par que se vende.

Se llama dentro de la transacción de la venta. Bloquea las existencias de (modelo, talla, ubicación) en orden de
socio_id, así dos ventas simultáneas de esa talla se hacen una detrás de otra y la segunda ve a la primera.
"""
import secrets
from collections.abc import Callable
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import EstadoVenta, Existencia, Modelo, MotivoAsignacion, Socio, Venta, VentaRenglon
from ..tallas import texto_talla
from .inventario import ExistenciaNegativa


class SinExistencia(ExistenciaNegativa):
    """Ningún socio tiene ese par en esa ubicación."""


def volado_seguro() -> str:
    return secrets.choice(["NEGRO", "VERDE"])


def _ultimo_socio_vendido(db: Session, modelo_id: int, talla: Decimal, ubicacion_id: int) -> int | None:
    """Socio del par más reciente de una venta ACTIVA (incluye los renglones ya agregados en esta transacción)."""
    return db.scalar(
        select(VentaRenglon.socio_id)
        .join(Venta, Venta.id == VentaRenglon.venta_id)
        .where(
            Venta.estado == EstadoVenta.ACTIVA,
            Venta.ubicacion_id == ubicacion_id,
            VentaRenglon.modelo_id == modelo_id,
            VentaRenglon.talla == talla,
        )
        .order_by(Venta.id.desc(), VentaRenglon.id.desc())
        .limit(1)
    )


def asignar_par(
    db: Session,
    modelo_id: int,
    talla: Decimal,
    ubicacion_id: int,
    tirar_volado: Callable[[], str] = volado_seguro,
) -> tuple[Socio, MotivoAsignacion]:
    """Decide de qué socio es el par. No descuenta la existencia: eso lo hace quien vende."""
    filas = db.scalars(
        select(Existencia)
        .where(Existencia.modelo_id == modelo_id, Existencia.talla == talla, Existencia.ubicacion_id == ubicacion_id)
        .order_by(Existencia.socio_id)
        .with_for_update()
        # sumar_existencia actualiza con SQL directo: sin esto, el segundo par del mismo ticket vería cantidades viejas
        .execution_options(populate_existing=True)
    ).all()
    socios = {s.id: s for s in db.query(Socio).all()}
    con_existencia = {f.socio_id: f.cantidad for f in filas if f.cantidad > 0}

    if not con_existencia:
        modelo = db.get(Modelo, modelo_id)
        nombre = f"{modelo.marca} {modelo.nombre}" if modelo else f"el modelo {modelo_id}"
        raise SinExistencia(f"No hay existencia de {nombre} talla {texto_talla(talla)}")
    if len(con_existencia) == 1:
        return socios[next(iter(con_existencia))], MotivoAsignacion.UNICO

    ultimo = _ultimo_socio_vendido(db, modelo_id, talla, ubicacion_id)
    if ultimo is not None:
        otro = next(sid for sid in con_existencia if sid != ultimo)
        return socios[otro], MotivoAsignacion.ALTERNA

    (a, ca), (b, cb) = sorted(con_existencia.items())
    if ca != cb:
        return socios[a if ca > cb else b], MotivoAsignacion.INICIO_MAS
    clave = tirar_volado()
    return next(s for s in socios.values() if s.clave == clave), MotivoAsignacion.VOLADO
