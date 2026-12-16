"""Reportes: corte de caja y resumen por socio. Todo el dinero se suma en Decimal."""
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from ..models import (
    Bitacora,
    Corte,
    EstadoVenta,
    MetodoPago,
    RolUsuario,
    Ubicacion,
    Usuario,
    Venta,
    VentaRenglon,
)
from .inventario import ubicacion_local

CERO = Decimal("0.00")


def hoy(db: Session) -> date:
    """La fecha de la BD (America/Mexico_City), la misma con la que se guardan las ventas."""
    return db.scalar(select(func.current_date()))


def limites_dia(fecha: date) -> tuple[datetime, datetime]:
    """[fecha 00:00, fecha+1 00:00): las ventas se guardan en hora local sin zona."""
    inicio = datetime.combine(fecha, time.min)
    return inicio, inicio + timedelta(days=1)


def _metodos_vacios() -> dict:
    return {m: {"tickets": 0, "pares": 0, "total": CERO} for m in MetodoPago}


def _fila_vacia(usuario: Usuario, ubicacion: Ubicacion) -> dict:
    return {
        "usuario": usuario,
        "ubicacion": ubicacion,
        "tickets": 0,
        "pares": 0,
        "por_metodo": _metodos_vacios(),
        "total": CERO,
        "comision": CERO,
        "canceladas": {"tickets": 0, "total": CERO},
        "cierre": None,
        "vendido_despues_del_cierre": CERO,
    }


def _ventas_del_dia(db: Session, fecha: date, ubicacion_id: int | None, usuario_id: int | None):
    """(venta, pares) de un día, con usuario y ubicación cargados."""
    inicio, fin = limites_dia(fecha)
    pares = (
        select(VentaRenglon.venta_id, func.count(VentaRenglon.id).label("pares"))
        .group_by(VentaRenglon.venta_id)
        .subquery()
    )
    consulta = (
        select(Venta, pares.c.pares)
        .join(pares, pares.c.venta_id == Venta.id)
        .where(Venta.fecha >= inicio, Venta.fecha < fin)
        .options(selectinload(Venta.usuario), selectinload(Venta.ubicacion))
        .order_by(Venta.id)
    )
    if ubicacion_id is not None:
        consulta = consulta.where(Venta.ubicacion_id == ubicacion_id)
    if usuario_id is not None:
        consulta = consulta.where(Venta.usuario_id == usuario_id)
    return db.execute(consulta).all()


def corte_del_dia(db: Session, fecha: date, ubicacion_id: int | None = None, usuario_id: int | None = None) -> dict:
    filas: dict[tuple[int, int], dict] = {}
    for venta, pares in _ventas_del_dia(db, fecha, ubicacion_id, usuario_id):
        fila = filas.setdefault((venta.usuario_id, venta.ubicacion_id), _fila_vacia(venta.usuario, venta.ubicacion))
        if venta.estado == EstadoVenta.CANCELADA:
            fila["canceladas"]["tickets"] += 1
            fila["canceladas"]["total"] += venta.total
            continue
        metodo = fila["por_metodo"][venta.metodo_pago]
        metodo["tickets"] += 1
        metodo["pares"] += pares
        metodo["total"] += venta.total
        fila["tickets"] += 1
        fila["pares"] += pares
        fila["total"] += venta.total
        fila["comision"] += venta.comision_total

    cierres = db.query(Corte).options(selectinload(Corte.usuario), selectinload(Corte.ubicacion)).filter(
        Corte.fecha == fecha
    )
    if ubicacion_id is not None:
        cierres = cierres.filter(Corte.ubicacion_id == ubicacion_id)
    if usuario_id is not None:
        cierres = cierres.filter(Corte.usuario_id == usuario_id)
    for cierre in cierres.all():
        fila = filas.setdefault((cierre.usuario_id, cierre.ubicacion_id), _fila_vacia(cierre.usuario, cierre.ubicacion))
        fila["cierre"] = cierre
        fila["vendido_despues_del_cierre"] = fila["por_metodo"][MetodoPago.EFECTIVO]["total"] - cierre.efectivo_esperado

    por_vendedor = sorted(filas.values(), key=lambda f: (f["ubicacion"].nombre, f["usuario"].nombre))
    totales = {
        "tickets": 0, "pares": 0, "por_metodo": _metodos_vacios(), "total": CERO, "comision": CERO,
        "canceladas": {"tickets": 0, "total": CERO},
    }
    for f in por_vendedor:
        for llave in ("tickets", "pares", "total", "comision"):
            totales[llave] += f[llave]
        for metodo, t in f["por_metodo"].items():
            for llave in ("tickets", "pares", "total"):
                totales["por_metodo"][metodo][llave] += t[llave]
        totales["canceladas"]["tickets"] += f["canceladas"]["tickets"]
        totales["canceladas"]["total"] += f["canceladas"]["total"]
    return {"fecha": fecha, "por_vendedor": por_vendedor, "totales": totales}


def mi_corte(db: Session, usuario: Usuario) -> dict:
    """La caja de hoy de un usuario, sumando todas sus ubicaciones. Sin comisión."""
    fecha = hoy(db)
    dia = corte_del_dia(db, fecha, usuario_id=usuario.id)
    t = dia["totales"]
    cierre = next((f["cierre"] for f in dia["por_vendedor"] if f["cierre"] is not None), None)
    efectivo = t["por_metodo"][MetodoPago.EFECTIVO]["total"]
    return {
        "fecha": fecha,
        "tickets": t["tickets"],
        "pares": t["pares"],
        "por_metodo": t["por_metodo"],
        "total": t["total"],
        "efectivo_esperado": efectivo,
        "canceladas": t["canceladas"],
        "cierre": cierre,
        "vendido_despues_del_cierre": efectivo - cierre.efectivo_esperado if cierre else CERO,
    }


def cerrar_caja(db: Session, usuario: Usuario, efectivo_contado: Decimal, nota: str | None) -> Corte:
    actual = mi_corte(db, usuario)
    if actual["cierre"] is not None:
        raise HTTPException(status_code=409, detail="Ya cerraste la caja de hoy")
    ubicacion = ubicacion_local(db) if usuario.rol == RolUsuario.ADMIN else usuario.ubicacion
    esperado = actual["efectivo_esperado"]
    corte = Corte(
        fecha=actual["fecha"],
        usuario_id=usuario.id,
        ubicacion_id=ubicacion.id,
        efectivo_esperado=esperado,
        efectivo_contado=efectivo_contado,
        diferencia=efectivo_contado - esperado,
        totales={m.value: {**t, "total": str(t["total"])} for m, t in actual["por_metodo"].items()},
        nota=nota,
    )
    try:
        db.add(corte)
        db.flush()
        db.add(Bitacora(usuario_id=usuario.id, accion="CIERRE_CAJA", detalle={
            "corte_id": corte.id,
            "fecha": str(corte.fecha),
            "ubicacion": ubicacion.nombre,
            "esperado": str(esperado),
            "contado": str(corte.efectivo_contado),
            "diferencia": str(corte.diferencia),
        }))
        db.commit()
    except IntegrityError:  # otro cierre del mismo usuario y día ganó la carrera
        db.rollback()
        raise HTTPException(status_code=409, detail="Ya cerraste la caja de hoy") from None
    except Exception:
        db.rollback()
        raise
    db.refresh(corte)
    return corte
