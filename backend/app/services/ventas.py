"""Registrar y cancelar ventas. Cada operación es una sola transacción: todo o nada."""
from collections.abc import Callable
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from .. import schemas
from ..models import (
    Bitacora,
    EstadoVenta,
    Existencia,
    MetodoPago,
    Modelo,
    RolUsuario,
    TipoUbicacion,
    Ubicacion,
    Usuario,
    Venta,
    VentaRenglon,
)
from ..tallas import TALLAS, texto_talla
from .asignacion import asignar_par, volado_seguro
from .comisiones import calcular_comision, cargar_tasas, q, repartir_igual, repartir_proporcional
from .inventario import sumar_existencia, ubicacion_local

CERO = Decimal("0.00")


def ubicacion_de_venta(db: Session, usuario: Usuario) -> Ubicacion:
    """El socio vende desde el Local; el vendedor, desde su lugar asignado."""
    if usuario.rol == RolUsuario.ADMIN:
        return ubicacion_local(db)
    ubicacion = usuario.ubicacion
    if ubicacion.tipo == TipoUbicacion.TIANGUIS:
        raise HTTPException(
            status_code=409, detail="Las ventas de tianguis se habilitan con los eventos de tianguis (Fase 4)"
        )
    return ubicacion


def _modelos(db: Session, ids: set[int]) -> dict[int, Modelo]:
    modelos = {m.id: m for m in db.query(Modelo).filter(Modelo.id.in_(ids)).all()}
    for mid in sorted(ids):
        if mid not in modelos:
            raise HTTPException(status_code=404, detail=f"El modelo {mid} no existe")
    for m in modelos.values():
        if not m.activo:
            raise HTTPException(status_code=422, detail=f"{m.marca} {m.nombre} está desactivado")
    return modelos


def registrar_venta(
    db: Session, usuario: Usuario, payload: schemas.VentaIn, tirar_volado: Callable[[], str] = volado_seguro
) -> Venta:
    ubicacion = ubicacion_de_venta(db, usuario)
    modelos = _modelos(db, {r.modelo_id for r in payload.renglones})
    # Mismo orden en todos los tickets: dos ventas simultáneas toman los bloqueos en el mismo orden
    renglones = sorted(payload.renglones, key=lambda r: (r.modelo_id, r.talla))

    precios_lista = [q(r.precio if r.precio is not None else modelos[r.modelo_id].precio_local) for r in renglones]
    if payload.total_promocion is not None:
        precios = repartir_igual(payload.total_promocion, len(renglones))
    else:
        precios = precios_lista
    total = sum(precios, CERO)

    if payload.metodo_pago == MetodoPago.TARJETA:
        comision_total = calcular_comision(total, payload.modalidad_tarjeta, cargar_tasas(db)).total
        comisiones = repartir_proporcional(comision_total, precios)
    else:
        comision_total, comisiones = CERO, [CERO] * len(renglones)

    venta = Venta(
        usuario_id=usuario.id,
        ubicacion_id=ubicacion.id,
        metodo_pago=payload.metodo_pago,
        modalidad_tarjeta=payload.modalidad_tarjeta,
        total=total,
        total_promocion=q(payload.total_promocion) if payload.total_promocion is not None else None,
        comision_total=comision_total,
    )
    try:
        db.add(venta)
        db.flush()
        for r, precio_lista, precio, comision in zip(renglones, precios_lista, precios, comisiones, strict=True):
            socio, motivo = asignar_par(db, r.modelo_id, r.talla, ubicacion.id, tirar_volado=tirar_volado)
            sumar_existencia(db, r.modelo_id, r.talla, socio.id, ubicacion.id, -1)
            venta.renglones.append(VentaRenglon(
                modelo_id=r.modelo_id, talla=r.talla, socio_id=socio.id, motivo=motivo,
                precio_lista=precio_lista, precio=precio, comision=comision, neto=precio - comision,
            ))
            db.flush()  # la alternancia del siguiente par ve este renglón
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(venta)
    return venta


def disponibles(db: Session, usuario: Usuario, modelo_id: int) -> dict[str, int]:
    """Pares disponibles por talla en el lugar del usuario, sumando a los dos socios (sin decir de quién son)."""
    if not db.get(Modelo, modelo_id):
        raise HTTPException(status_code=404, detail="Ese modelo no existe")
    ubicacion = ubicacion_de_venta(db, usuario)
    filas = db.execute(
        select(Existencia.talla, func.sum(Existencia.cantidad))
        .where(Existencia.modelo_id == modelo_id, Existencia.ubicacion_id == ubicacion.id)
        .group_by(Existencia.talla)
    ).all()
    por_talla = {texto_talla(t): int(n) for t, n in filas}
    return {texto_talla(t): por_talla.get(texto_talla(t), 0) for t in TALLAS}


def con_relaciones(db: Session):
    return db.query(Venta).options(
        selectinload(Venta.usuario),
        selectinload(Venta.ubicacion),
        selectinload(Venta.cancelada_por),
        selectinload(Venta.renglones).selectinload(VentaRenglon.modelo),
        selectinload(Venta.renglones).selectinload(VentaRenglon.socio),
    )


def cancelar_venta(db: Session, usuario: Usuario, venta_id: int, motivo: str) -> Venta:
    """Cancela el ticket completo: cada par regresa a su dueño en el lugar donde se vendió."""
    try:
        venta = db.scalar(select(Venta).where(Venta.id == venta_id).with_for_update())
        if not venta:
            raise HTTPException(status_code=404, detail="Esa venta no existe")
        if venta.estado == EstadoVenta.CANCELADA:
            raise HTTPException(status_code=409, detail="La venta ya estaba cancelada")
        # Orden global de bloqueo (modelo, talla, socio), el mismo que usa la venta: así no se traban
        for r in sorted(venta.renglones, key=lambda r: (r.modelo_id, r.talla, r.socio_id)):
            sumar_existencia(db, r.modelo_id, r.talla, r.socio_id, venta.ubicacion_id, 1)
        venta.estado = EstadoVenta.CANCELADA
        venta.cancelada_en = func.now()  # mismo reloj que la fecha de venta (la BD)
        venta.cancelada_por_id = usuario.id
        venta.motivo_cancelacion = motivo
        db.add(Bitacora(usuario_id=usuario.id, accion="CANCELACION_VENTA", detalle={
            "venta_id": venta.id,
            "total": str(venta.total),
            "motivo": motivo,
            "pares": [
                {"modelo": f"{r.modelo.marca} {r.modelo.nombre}", "talla": texto_talla(r.talla), "socio": r.socio.clave}
                for r in venta.renglones
            ],
        }))
        db.commit()
    except Exception:
        db.rollback()
        raise
    return con_relaciones(db).filter(Venta.id == venta_id).one()
