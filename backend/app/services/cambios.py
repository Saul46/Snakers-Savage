"""Cambios de pares (PLAN-DESARROLLO §2.8): el cliente regresa el par de un renglón y se lleva otro.

- El par que regresa vuelve a su dueño, en el lugar donde se hace el cambio.
- El par nuevo sale de ese lugar con la regla "uno y uno", como en cualquier venta.
- El renglón pasa a ser el par nuevo: su dinero (precio, comisión y neto, sin cambiar) ahora le cuenta al dueño
  del par nuevo. El ticket conserva su fecha y su total.
- Si el par nuevo cuesta más (precio de lista del lugar del cambio contra el de lista del par que regresa), la
  diferencia se cobra en una venta aparte, con un renglón de motivo CAMBIO que no es
  un par ni mueve inventario. Si cuesta menos, no se devuelve dinero.
"""
from collections.abc import Callable
from datetime import date, timedelta
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import schemas
from ..models import (
    Bitacora,
    Cambio,
    EstadoVenta,
    MetodoPago,
    Modelo,
    MotivoAsignacion,
    RolUsuario,
    Socio,
    Usuario,
    Venta,
    VentaRenglon,
)
from ..tallas import texto_talla
from ..texto import sin_acentos
from .asignacion import asignar_par, volado_seguro
from .comisiones import calcular_comision, cargar_tasas, q
from .inventario import ids_de_ubicacion, sumar_existencia
from .reportes import hoy, limites_dia
from .ventas import _modelos, con_relaciones, ubicacion_de_venta

CERO = Decimal("0.00")
DIAS_PARA_CAMBIAR = 30  # el buscador de cambios muestra las ventas de los últimos 30 días


def _exigir_lugar(db: Session, usuario: Usuario, venta: Venta) -> None:
    """El vendedor solo cambia ventas de su lugar (su tianguis incluye todos sus eventos). El socio, cualquiera."""
    if usuario.rol == RolUsuario.ADMIN:
        return
    if venta.ubicacion_id not in ids_de_ubicacion(db, usuario.ubicacion_id):
        raise HTTPException(status_code=403, detail="Esa venta no es de tu lugar")


def _par(db: Session, modelo_id: int, talla: Decimal, socio_id: int) -> dict:
    modelo = db.get(Modelo, modelo_id)
    return {
        "modelo": f"{modelo.marca} {modelo.nombre}",
        "talla": texto_talla(talla),
        "socio": db.get(Socio, socio_id).clave,
    }


def cambiar_par(
    db: Session,
    usuario: Usuario,
    venta_id: int,
    renglon_id: int,
    payload: schemas.CambioIn,
    tirar_volado: Callable[[], str] = volado_seguro,
) -> Cambio:
    try:
        # Orden de bloqueo: la venta, luego el evento donde se cambia, luego las existencias (como la cancelación)
        venta = db.scalar(select(Venta).where(Venta.id == venta_id).with_for_update())
        if not venta:
            raise HTTPException(status_code=404, detail="Esa venta no existe")
        renglon = next((r for r in venta.renglones if r.id == renglon_id), None)
        if renglon is None:
            raise HTTPException(status_code=404, detail="Ese par no es de esta venta")
        _exigir_lugar(db, usuario, venta)
        if venta.estado == EstadoVenta.CANCELADA:
            raise HTTPException(status_code=409, detail="La venta está cancelada")
        if renglon.diferencia_cambio:
            raise HTTPException(status_code=422, detail="Ese renglón es la diferencia de un cambio")
        ubicacion, evento = ubicacion_de_venta(db, usuario, payload.evento_id, bloquear=True)
        modelo = _modelos(db, {payload.modelo_id})[payload.modelo_id]

        # Precio de lista contra precio de lista: un descuento (promoción o precio cambiado a mano) se conserva
        precio_nuevo = q(evento.precio if evento else modelo.precio_local)
        diferencia = max(precio_nuevo - renglon.precio_lista, CERO)
        if diferencia > 0 and payload.metodo_pago is None:
            raise HTTPException(status_code=422, detail=f"Elige cómo se paga la diferencia de ${diferencia:,.2f}")

        sale = (renglon.modelo_id, renglon.talla, renglon.socio_id)

        def regresar() -> None:
            sumar_existencia(db, sale[0], sale[1], sale[2], ubicacion.id, 1)

        def sacar() -> tuple[Socio, MotivoAsignacion]:
            socio, motivo = asignar_par(db, payload.modelo_id, payload.talla, ubicacion.id, tirar_volado=tirar_volado)
            sumar_existencia(db, payload.modelo_id, payload.talla, socio.id, ubicacion.id, -1)
            return socio, motivo

        # Orden global de bloqueo (modelo, talla, socio): la talla menor primero. Si es la misma (un par con
        # defecto), primero sale el nuevo: asignar_par bloquea las filas de los dos socios en orden.
        if (sale[0], sale[1]) < (payload.modelo_id, payload.talla):
            regresar()
            socio, motivo = sacar()
        else:
            socio, motivo = sacar()
            regresar()

        renglon.modelo_id, renglon.talla, renglon.socio_id, renglon.motivo = (
            payload.modelo_id, payload.talla, socio.id, motivo,
        )

        venta_diferencia = None
        if diferencia > 0:
            if payload.metodo_pago == MetodoPago.TARJETA:
                comision = calcular_comision(diferencia, payload.modalidad_tarjeta, cargar_tasas(db)).total
            else:
                comision = CERO
            venta_diferencia = Venta(
                usuario_id=usuario.id, ubicacion_id=ubicacion.id, metodo_pago=payload.metodo_pago,
                modalidad_tarjeta=payload.modalidad_tarjeta, total=diferencia, comision_total=comision,
            )
            venta_diferencia.renglones.append(VentaRenglon(
                modelo_id=payload.modelo_id, talla=payload.talla, socio_id=socio.id, motivo=MotivoAsignacion.CAMBIO,
                precio_lista=diferencia, precio=diferencia, comision=comision, neto=diferencia - comision,
            ))
            db.add(venta_diferencia)
            db.flush()

        cambio = Cambio(
            usuario_id=usuario.id, ubicacion_id=ubicacion.id, venta_id=venta.id, renglon_id=renglon.id,
            sale_modelo_id=sale[0], sale_talla=sale[1], sale_socio_id=sale[2],
            entra_modelo_id=payload.modelo_id, entra_talla=payload.talla, entra_socio_id=socio.id,
            diferencia=diferencia, venta_diferencia_id=venta_diferencia.id if venta_diferencia else None,
            motivo=payload.motivo,
        )
        db.add(cambio)
        db.flush()
        db.add(Bitacora(usuario_id=usuario.id, accion="CAMBIO_PAR", detalle={
            "cambio_id": cambio.id,
            "venta_id": venta.id,
            "ubicacion": ubicacion.nombre,
            "sale": _par(db, *sale),
            "entra": _par(db, payload.modelo_id, payload.talla, socio.id),
            "diferencia": str(diferencia),
            "venta_diferencia_id": cambio.venta_diferencia_id,
            "motivo": payload.motivo,
        }))
        db.commit()
    except Exception:
        db.rollback()
        raise
    return cambio


def ventas_cambiables(
    db: Session, usuario: Usuario, q_texto: str | None = None, fecha: date | None = None
) -> list[Venta]:
    """Ventas activas que se pueden cambiar: las del lugar del vendedor, o todas (socio).

    Sin fecha, las de los últimos 30 días; con fecha, las de ese día (cualquiera, si no es futuro).
    """
    if fecha is None:
        desde, hasta = limites_dia(hoy(db) - timedelta(days=DIAS_PARA_CAMBIAR))[0], None
    else:
        if fecha > hoy(db):
            raise HTTPException(status_code=422, detail="La fecha no puede ser futura")
        desde, hasta = limites_dia(fecha)
    consulta = con_relaciones(db).filter(Venta.estado == EstadoVenta.ACTIVA, Venta.fecha >= desde)
    if hasta is not None:
        consulta = consulta.filter(Venta.fecha < hasta)
    if usuario.rol != RolUsuario.ADMIN:
        consulta = consulta.filter(Venta.ubicacion_id.in_(ids_de_ubicacion(db, usuario.ubicacion_id)))
    ventas = [
        v for v in consulta.order_by(Venta.id.desc()).limit(300).all()
        if any(not r.diferencia_cambio for r in v.renglones)
    ]
    if q_texto and q_texto.strip():
        buscado = sin_acentos(q_texto.strip())
        ventas = [
            v for v in ventas
            if any(buscado in sin_acentos(f"{r.modelo.marca} {r.modelo.nombre}") for r in v.renglones)
        ]
    return ventas[:50]
