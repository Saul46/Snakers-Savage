"""Reportes: corte de caja y resumen por socio. Todo el dinero se suma en Decimal."""
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, aliased, selectinload

from ..models import (
    Bitacora,
    Cambio,
    Corte,
    EstadoVenta,
    EventoTianguis,
    Existencia,
    MetodoPago,
    Modelo,
    MotivoAsignacion,
    RolUsuario,
    Socio,
    Traspaso,
    TraspasoDetalle,
    Ubicacion,
    Usuario,
    Venta,
    VentaRenglon,
)
from .inventario import ids_de_ubicacion, ubicacion_local

CERO = Decimal("0.00")


def _cuenta_pares():
    """Pares vendidos: los renglones que solo cobran la diferencia de un cambio no son pares."""
    return func.count(VentaRenglon.id).filter(VentaRenglon.motivo != MotivoAsignacion.CAMBIO)


# El par tal como se vendió: si el renglón se cambió, el que salió en la venta es el `sale_*` de su primer cambio.
# Los reportes de tianguis cuentan con él lo que salió del evento; el dinero sigue con el dueño actual del renglón.
_primer_cambio = (
    select(Cambio.renglon_id, func.min(Cambio.id).label("cambio_id")).group_by(Cambio.renglon_id).subquery()
)
_original = aliased(Cambio)
_SOCIO_VENDIDO = func.coalesce(_original.sale_socio_id, VentaRenglon.socio_id)
_MODELO_VENDIDO = func.coalesce(_original.sale_modelo_id, VentaRenglon.modelo_id)


def _con_par_vendido(consulta):
    return consulta.outerjoin(_primer_cambio, _primer_cambio.c.renglon_id == VentaRenglon.id).outerjoin(
        _original, _original.id == _primer_cambio.c.cambio_id
    )


def hoy(db: Session) -> date:
    """La fecha de la BD (America/Mexico_City), la misma con la que se guardan las ventas."""
    return db.scalar(select(func.current_date()))


def limites_dia(fecha: date) -> tuple[datetime, datetime]:
    """[fecha 00:00, fecha+1 00:00): las ventas se guardan en hora local sin zona."""
    inicio = datetime.combine(fecha, time.min)
    return inicio, inicio + timedelta(days=1)


def _metodos_vacios() -> dict:
    return {m: {"tickets": 0, "pares": 0, "total": CERO} for m in MetodoPago}


def _fila_vacia(usuario: Usuario) -> dict:
    return {
        "usuario": usuario,
        "ubicaciones": [],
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
        select(VentaRenglon.venta_id, _cuenta_pares().label("pares"))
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
        consulta = consulta.where(Venta.ubicacion_id.in_(ids_de_ubicacion(db, ubicacion_id)))
    if usuario_id is not None:
        consulta = consulta.where(Venta.usuario_id == usuario_id)
    return db.execute(consulta).all()


def _anotar_lugar(fila: dict, ubicacion: Ubicacion) -> None:
    if all(u.id != ubicacion.id for u in fila["ubicaciones"]):
        fila["ubicaciones"].append(ubicacion)


def corte_del_dia(db: Session, fecha: date, ubicacion_id: int | None = None, usuario_id: int | None = None) -> dict:
    """Una fila por usuario: cada quien cierra una sola caja al día, venda en el Local, su tianguis o un evento."""
    filas: dict[int, dict] = {}
    for venta, pares in _ventas_del_dia(db, fecha, ubicacion_id, usuario_id):
        fila = filas.setdefault(venta.usuario_id, _fila_vacia(venta.usuario))
        _anotar_lugar(fila, venta.ubicacion)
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
        cierres = cierres.filter(Corte.ubicacion_id.in_(ids_de_ubicacion(db, ubicacion_id)))
    if usuario_id is not None:
        cierres = cierres.filter(Corte.usuario_id == usuario_id)
    for cierre in cierres.all():
        fila = filas.setdefault(cierre.usuario_id, _fila_vacia(cierre.usuario))
        _anotar_lugar(fila, cierre.ubicacion)
        fila["cierre"] = cierre
        fila["vendido_despues_del_cierre"] = fila["por_metodo"][MetodoPago.EFECTIVO]["total"] - cierre.efectivo_esperado

    if ubicacion_id is not None:
        # La caja es de la persona, no del lugar: su cierre y lo vendido después cuentan todo su efectivo del día
        completo = {f["usuario"].id: f for f in corte_del_dia(db, fecha, None, usuario_id)["por_vendedor"]}
        for usuario_fila, fila in filas.items():
            fila["cierre"] = completo[usuario_fila]["cierre"]
            fila["vendido_despues_del_cierre"] = completo[usuario_fila]["vendido_despues_del_cierre"]

    por_vendedor = sorted(filas.values(), key=lambda f: f["usuario"].nombre)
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


# --- Resumen por socio --------------------------------------------------------------------------------------------

MAXIMO_DIAS = 366


def rango_periodo(periodo: str, fecha: date) -> tuple[date, date]:
    """(desde, hasta) inclusivos. La semana va de lunes a domingo."""
    if periodo == "dia":
        return fecha, fecha
    if periodo == "semana":
        lunes = fecha - timedelta(days=fecha.weekday())
        return lunes, lunes + timedelta(days=6)
    primero = fecha.replace(day=1)
    siguiente = (primero + timedelta(days=32)).replace(day=1)
    return primero, siguiente - timedelta(days=1)


def validar_rango(desde: date, hasta: date) -> None:
    if desde > hasta:
        raise HTTPException(status_code=422, detail="La fecha inicial no puede ser posterior a la final")
    if (hasta - desde).days + 1 > MAXIMO_DIAS:
        raise HTTPException(status_code=422, detail=f"El rango no puede pasar de {MAXIMO_DIAS} días")


def _cifras_vacias() -> dict:
    return {"pares": 0, "bruto": CERO, "comision": CERO, "neto": CERO}


def resumen_socios(db: Session, desde: date, hasta: date, ubicacion_id: int | None = None) -> dict:
    """Pares, bruto, comisión y neto de cada socio en el rango, y el desglose por día. Solo ventas activas."""
    validar_rango(desde, hasta)
    inicio, _ = limites_dia(desde)
    _, fin = limites_dia(hasta)
    dia = func.date(Venta.fecha).label("dia")
    consulta = (
        select(
            dia,
            VentaRenglon.socio_id,
            _cuenta_pares(),
            func.sum(VentaRenglon.precio),
            func.sum(VentaRenglon.comision),
            func.sum(VentaRenglon.neto),
        )
        .join(Venta, Venta.id == VentaRenglon.venta_id)
        .where(Venta.estado == EstadoVenta.ACTIVA, Venta.fecha >= inicio, Venta.fecha < fin)
        .group_by(dia, VentaRenglon.socio_id)
    )
    if ubicacion_id is not None:
        consulta = consulta.where(Venta.ubicacion_id.in_(ids_de_ubicacion(db, ubicacion_id)))

    socios = db.query(Socio).order_by(Socio.id).all()
    clave_de = {s.id: s.clave for s in socios}
    totales = {s.clave: _cifras_vacias() for s in socios}
    dias = {}
    d = desde
    while d <= hasta:
        dias[d] = {s.clave: _cifras_vacias() for s in socios}
        d += timedelta(days=1)

    for fecha, socio_id, pares, bruto, comision, neto in db.execute(consulta).all():
        clave = clave_de[socio_id]
        for destino in (totales[clave], dias[fecha][clave]):
            destino["pares"] += pares
            destino["bruto"] += bruto
            destino["comision"] += comision
            destino["neto"] += neto

    return {
        "desde": desde,
        "hasta": hasta,
        "socios": [{"clave": s.clave, "nombre": s.nombre, **totales[s.clave]} for s in socios],
        "por_dia": [{"fecha": f, "socios": c} for f, c in dias.items()],
    }


def resumen_evento(db: Session, evento: EventoTianguis) -> dict:
    """Por socio: llevados + entraron por cambio = vendidos + salieron por cambio + regresados + en_evento.

    `vendidos` cuenta los pares que salieron del evento en sus ventas, con el dueño que tenían al venderse: un cambio
    hecho en otro lugar no los mueve. Los cambios hechos en el evento meten el par que regresa y sacan el nuevo.
    El dinero (bruto, comisión, neto) es del dueño actual de cada renglón. No cuadra si se cancela una venta después
    del cierre, o una venta del evento cuyo par ya se había cambiado en otro lugar.
    """
    socios = db.query(Socio).order_by(Socio.id).all()
    clave_de = {s.id: s.clave for s in socios}
    por_socio = {
        s.clave: {
            "llevados": 0,
            "vendidos": 0,
            "regresados": 0,
            "en_evento": 0,
            "entraron_por_cambio": 0,
            "salieron_por_cambio": 0,
            **_cifras_vacias(),
        }
        for s in socios
    }
    del_evento = Venta.ubicacion_id == evento.ubicacion_id
    llevados = db.execute(
        select(TraspasoDetalle.socio_id, func.sum(TraspasoDetalle.cantidad))
        .join(Traspaso, Traspaso.id == TraspasoDetalle.traspaso_id)
        .where(Traspaso.evento_id == evento.id)
        .group_by(TraspasoDetalle.socio_id)
    ).all()
    for socio_id, cantidad in llevados:
        por_socio[clave_de[socio_id]]["llevados"] = int(cantidad)
    vendidos = db.execute(
        _con_par_vendido(
            select(_SOCIO_VENDIDO, _cuenta_pares()).join(Venta, Venta.id == VentaRenglon.venta_id)
        )
        .where(del_evento, Venta.estado == EstadoVenta.ACTIVA)
        .group_by(_SOCIO_VENDIDO)
    ).all()
    for socio_id, pares in vendidos:
        por_socio[clave_de[socio_id]].update(vendidos=pares, pares=pares)
    dinero = db.execute(
        select(
            VentaRenglon.socio_id,
            func.sum(VentaRenglon.precio),
            func.sum(VentaRenglon.comision),
            func.sum(VentaRenglon.neto),
        )
        .join(Venta, Venta.id == VentaRenglon.venta_id)
        .where(del_evento, Venta.estado == EstadoVenta.ACTIVA)
        .group_by(VentaRenglon.socio_id)
    ).all()
    for socio_id, bruto, comision, neto in dinero:
        por_socio[clave_de[socio_id]].update(bruto=bruto, comision=comision, neto=neto)
    # Cambios hechos en el evento (de cualquier venta): son movimientos de inventario, aunque luego se cancele la venta
    movimientos = ((Cambio.sale_socio_id, "entraron_por_cambio"), (Cambio.entra_socio_id, "salieron_por_cambio"))
    for columna, llave in movimientos:
        for socio_id, cantidad in db.execute(
            select(columna, func.count(Cambio.id))
            .where(Cambio.ubicacion_id == evento.ubicacion_id)
            .group_by(columna)
        ).all():
            por_socio[clave_de[socio_id]][llave] = cantidad
    quedan = db.execute(
        select(Existencia.socio_id, func.sum(Existencia.cantidad))
        .where(Existencia.ubicacion_id == evento.ubicacion_id)
        .group_by(Existencia.socio_id)
    ).all()
    for socio_id, cantidad in quedan:
        por_socio[clave_de[socio_id]]["en_evento"] = int(cantidad)
    cierre = db.scalar(
        select(Bitacora)
        .where(Bitacora.accion == "CIERRE_EVENTO", Bitacora.detalle["evento_id"].as_integer() == evento.id)
        .order_by(Bitacora.id.desc())
    )
    if cierre is not None:
        for clave, cantidad in cierre.detalle["regresados"].items():
            por_socio[clave]["regresados"] = cantidad

    pares = (
        select(VentaRenglon.venta_id, _cuenta_pares().label("pares"))
        .group_by(VentaRenglon.venta_id)
        .subquery()
    )
    por_metodo = _metodos_vacios()
    tickets, total = 0, CERO
    for metodo, n, cuantos, suma in db.execute(
        select(Venta.metodo_pago, func.count(Venta.id), func.sum(pares.c.pares), func.sum(Venta.total))
        .join(pares, pares.c.venta_id == Venta.id)
        .where(del_evento, Venta.estado == EstadoVenta.ACTIVA)
        .group_by(Venta.metodo_pago)
    ).all():
        por_metodo[metodo] = {"tickets": n, "pares": int(cuantos), "total": suma}
        tickets += n
        total += suma
    return {"por_socio": por_socio, "tickets": tickets, "por_metodo": por_metodo, "total": total}


def reporte_tianguis(db: Session, desde: date, hasta: date) -> dict:
    """Qué tianguis y qué modelos venden más en los eventos (ventas activas del rango), con el modelo como se vendió."""
    validar_rango(desde, hasta)
    inicio, _ = limites_dia(desde)
    _, fin = limites_dia(hasta)
    base = _con_par_vendido(
        select()
        .select_from(VentaRenglon)
        .join(Venta, Venta.id == VentaRenglon.venta_id)
        .join(EventoTianguis, EventoTianguis.ubicacion_id == Venta.ubicacion_id)
    ).where(Venta.estado == EstadoVenta.ACTIVA, Venta.fecha >= inicio, Venta.fecha < fin)
    pares, bruto = _cuenta_pares().label("pares"), func.sum(VentaRenglon.precio).label("bruto")
    tianguis = db.execute(
        base.add_columns(
            Ubicacion.id, Ubicacion.nombre, func.count(func.distinct(EventoTianguis.id)), pares, bruto
        )
        .join(Ubicacion, Ubicacion.id == EventoTianguis.tianguis_id)
        .group_by(Ubicacion.id, Ubicacion.nombre)
        .order_by(pares.desc(), Ubicacion.nombre)
    ).all()
    modelos = db.execute(
        base.add_columns(_MODELO_VENDIDO, pares, bruto)
        .group_by(_MODELO_VENDIDO)
        .order_by(pares.desc(), bruto.desc(), _MODELO_VENDIDO)
        .limit(10)
    ).all()
    por_id = {m.id: m for m in db.scalars(select(Modelo).where(Modelo.id.in_([m[0] for m in modelos])))}
    return {
        "desde": desde,
        "hasta": hasta,
        "tianguis": [
            {"id": i, "nombre": n, "eventos": e, "pares": p, "bruto": b} for i, n, e, p, b in tianguis
        ],
        "modelos": [{"modelo": por_id[m], "pares": p, "bruto": b} for m, p, b in modelos],
    }
