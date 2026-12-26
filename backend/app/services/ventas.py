"""Registrar y cancelar ventas. Cada operación es una sola transacción: todo o nada."""
from collections.abc import Callable
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from .. import schemas
from ..models import (
    Bitacora,
    Cambio,
    EstadoEvento,
    EstadoVenta,
    EventoTianguis,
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
from ..texto import sin_acentos
from .asignacion import asignar_par, volado_seguro
from .comisiones import calcular_comision, cargar_tasas, q, repartir_igual, repartir_proporcional
from .inventario import sumar_existencia, ubicacion_local
from .tianguis import evento_abierto, exigir_abierto, obtener_evento

CERO = Decimal("0.00")


def ubicacion_de_venta(
    db: Session, usuario: Usuario, evento_id: int | None = None, bloquear: bool = False
) -> tuple[Ubicacion, EventoTianguis | None]:
    """Dónde vende quien llama.

    - Socio: en el Local, o en el evento abierto que elija (`evento_id`).
    - Vendedor del Local: en el Local. Vendedor de tianguis: en el evento abierto de su tianguis (no elige).
    Con `bloquear`, la fila del evento queda bloqueada (siempre antes que las existencias), para que no se
    cierre a media venta.
    """
    if usuario.rol == RolUsuario.ADMIN:
        if evento_id is None:
            return ubicacion_local(db), None
        evento = obtener_evento(db, evento_id, bloquear=bloquear)
        exigir_abierto(evento)
        return evento.ubicacion, evento
    ubicacion = usuario.ubicacion
    if ubicacion.tipo != TipoUbicacion.TIANGUIS:
        return ubicacion, None
    evento = evento_abierto(db, ubicacion.id, bloquear=bloquear)
    if evento is None:
        raise HTTPException(status_code=409, detail=f"No hay un tianguis abierto en {ubicacion.nombre}")
    return evento.ubicacion, evento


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
    try:
        ubicacion, evento = ubicacion_de_venta(db, usuario, payload.evento_id, bloquear=True)
        modelos = _modelos(db, {r.modelo_id for r in payload.renglones})
    except Exception:
        db.rollback()
        raise
    # Mismo orden en todos los tickets: dos ventas simultáneas toman los bloqueos en el mismo orden
    renglones = sorted(payload.renglones, key=lambda r: (r.modelo_id, r.talla))

    def lista(r) -> Decimal:
        """En un evento el precio de lista es el del evento; en el Local, el del modelo."""
        if r.precio is not None:
            return r.precio
        return evento.precio if evento else modelos[r.modelo_id].precio_local

    precios_lista = [q(lista(r)) for r in renglones]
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


def disponibles(db: Session, usuario: Usuario, modelo_id: int, evento_id: int | None = None) -> dict[str, int]:
    """Pares disponibles por talla en el lugar del usuario, sumando a los dos socios (sin decir de quién son)."""
    if not db.get(Modelo, modelo_id):
        raise HTTPException(status_code=404, detail="Ese modelo no existe")
    ubicacion, _ = ubicacion_de_venta(db, usuario, evento_id)
    filas = db.execute(
        select(Existencia.talla, func.sum(Existencia.cantidad))
        .where(Existencia.modelo_id == modelo_id, Existencia.ubicacion_id == ubicacion.id)
        .group_by(Existencia.talla)
    ).all()
    por_talla = {texto_talla(t): int(n) for t, n in filas}
    return {texto_talla(t): por_talla.get(texto_talla(t), 0) for t in TALLAS}


def modelos_disponibles(
    db: Session, usuario: Usuario, q: str | None = None, evento_id: int | None = None
) -> list[Modelo]:
    """Modelos activos con al menos un par en el lugar donde vende el usuario (el buscador de Vender).

    El vendedor de un tianguis solo ve lo que se llevó al evento; el del Local, lo del Local.
    """
    ubicacion, _ = ubicacion_de_venta(db, usuario, evento_id)
    con_pares = (
        select(Existencia.modelo_id)
        .where(Existencia.ubicacion_id == ubicacion.id, Existencia.cantidad > 0)
        .distinct()
    )
    modelos = db.scalars(
        select(Modelo).where(Modelo.activo == True, Modelo.id.in_(con_pares))  # noqa: E712
        .order_by(Modelo.marca, Modelo.nombre)
    ).all()
    if q and q.strip():
        buscado = sin_acentos(q.strip())
        modelos = [m for m in modelos if buscado in sin_acentos(f"{m.marca} {m.nombre}")]
    return list(modelos)


def existencias_del_lugar(
    db: Session, usuario: Usuario, q: str | None = None, talla=None, evento_id: int | None = None
) -> dict:
    """Lo que hay para vender donde vende el usuario, por modelo y talla, sumando a los dos socios.

    Es la consulta rápida del vendedor ("¿tienes el 5 de este?"): nunca dice de quién es cada par.
    `talla` deja solo los modelos con al menos un par de esa talla.
    """
    ubicacion, evento = ubicacion_de_venta(db, usuario, evento_id)
    filas = db.execute(
        select(Existencia.modelo_id, Existencia.talla, func.sum(Existencia.cantidad))
        .join(Modelo, Modelo.id == Existencia.modelo_id)
        .where(Existencia.ubicacion_id == ubicacion.id, Existencia.cantidad > 0, Modelo.activo == True)  # noqa: E712
        .group_by(Existencia.modelo_id, Existencia.talla)
    ).all()
    por_modelo: dict[int, dict[str, int]] = {}
    for modelo_id, t, n in filas:
        por_modelo.setdefault(modelo_id, {})[texto_talla(t)] = int(n)
    if talla is not None:
        por_modelo = {m: c for m, c in por_modelo.items() if c.get(texto_talla(talla), 0) > 0}
    modelos = db.scalars(
        select(Modelo).where(Modelo.id.in_(list(por_modelo))).order_by(Modelo.marca, Modelo.nombre)
    ).all()
    if q and q.strip():
        buscado = sin_acentos(q.strip())
        modelos = [m for m in modelos if buscado in sin_acentos(f"{m.marca} {m.nombre}")]
    lugar = {
        "ubicacion": ubicacion,
        "evento": {"id": evento.id, "nombre": ubicacion.nombre, "precio": evento.precio} if evento else None,
    }
    return {
        "lugar": lugar,
        "modelos": [
            {
                "modelo": m,
                "precio": evento.precio if evento else m.precio_local,
                "tallas": {texto_talla(t): por_modelo[m.id].get(texto_talla(t), 0) for t in TALLAS},
                "total": sum(por_modelo[m.id].values()),
            }
            for m in modelos
        ],
    }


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
        if db.scalar(select(Cambio.id).where(Cambio.venta_diferencia_id == venta.id).limit(1)) is not None:
            raise HTTPException(status_code=409, detail="Es la diferencia de un cambio: cancela la venta original")
        # Las diferencias cobradas por cambios de esta venta se cancelan con ella (se bloquean después de la venta)
        diferencias = db.scalars(
            select(Venta)
            .join(Cambio, Cambio.venta_diferencia_id == Venta.id)
            .where(Cambio.venta_id == venta.id, Venta.estado == EstadoVenta.ACTIVA)
            .order_by(Venta.id)
            .with_for_update(of=Venta)
        ).all()
        # Si se vendió en un evento: se bloquea el evento (antes que las existencias, como la venta y el cierre).
        # Si el evento ya cerró, el par regresa al Local, donde se puede volver a vender.
        destino = venta.ubicacion_id
        evento = db.scalar(
            select(EventoTianguis).where(EventoTianguis.ubicacion_id == venta.ubicacion_id).with_for_update()
        )
        if evento is not None and evento.estado == EstadoEvento.CERRADO:
            destino = ubicacion_local(db).id
        # Orden global de bloqueo (modelo, talla, socio), el mismo que usa la venta: así no se traban
        # (si hubo cambios, el renglón ya es el par que se llevó el cliente: ese es el que regresa)
        pares = [r for r in venta.renglones if not r.diferencia_cambio]
        for r in sorted(pares, key=lambda r: (r.modelo_id, r.talla, r.socio_id)):
            sumar_existencia(db, r.modelo_id, r.talla, r.socio_id, destino, 1)
        for v in (venta, *diferencias):
            v.estado = EstadoVenta.CANCELADA
            v.cancelada_en = func.now()  # mismo reloj que la fecha de venta (la BD)
            v.cancelada_por_id = usuario.id
            v.motivo_cancelacion = motivo
        db.add(Bitacora(usuario_id=usuario.id, accion="CANCELACION_VENTA", detalle={
            "venta_id": venta.id,
            "total": str(venta.total),
            "diferencias_canceladas": [v.id for v in diferencias],
            "motivo": motivo,
            "pares": [
                {"modelo": f"{r.modelo.marca} {r.modelo.nombre}", "talla": texto_talla(r.talla), "socio": r.socio.clave}
                for r in pares
            ],
        }))
        db.commit()
    except Exception:
        db.rollback()
        raise
    return con_relaciones(db).filter(Venta.id == venta_id).one()
