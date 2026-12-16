"""Movimientos de inventario. `sumar_existencia` es la única forma de cambiar una existencia."""
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import schemas
from ..models import (
    Bitacora,
    Entrada,
    EntradaDetalle,
    EventoTianguis,
    Existencia,
    Modelo,
    Socio,
    TipoUbicacion,
    Ubicacion,
    Usuario,
)
from ..tallas import TALLAS, texto_talla


class ExistenciaNegativa(ValueError):
    """No hay pares suficientes. main.py la convierte en 409 con un mensaje en español."""


def ids_de_ubicacion(db: Session, ubicacion_id: int) -> list[int]:
    """El lugar mismo y, si es un tianguis, las ubicaciones de todos sus eventos."""
    eventos = db.scalars(select(EventoTianguis.ubicacion_id).where(EventoTianguis.tianguis_id == ubicacion_id)).all()
    return [ubicacion_id, *eventos]


def sumar_existencia(db: Session, modelo_id: int, talla: Decimal, socio_id: int, ubicacion_id: int, delta: int) -> int:
    """Suma `delta` (puede ser negativo) a la existencia y devuelve la cantidad nueva. No hace commit.

    Es un upsert atómico: dos movimientos simultáneos sobre la misma fila no se pisan.
    Si la cantidad quedara negativa, el CHECK de la BD lo impide y se lanza ExistenciaNegativa.
    """
    if delta >= 0:
        # Upsert: crea la fila o suma. (Con delta negativo no sirve: Postgres revisa el CHECK de la fila
        # propuesta del INSERT antes de detectar el conflicto.)
        stmt = (
            insert(Existencia)
            .values(modelo_id=modelo_id, talla=talla, socio_id=socio_id, ubicacion_id=ubicacion_id, cantidad=delta)
            .on_conflict_do_update(constraint="uq_existencia", set_={"cantidad": Existencia.cantidad + delta})
            .returning(Existencia.cantidad)
        )
    else:
        stmt = (
            update(Existencia)
            .where(
                Existencia.modelo_id == modelo_id,
                Existencia.talla == talla,
                Existencia.socio_id == socio_id,
                Existencia.ubicacion_id == ubicacion_id,
            )
            .values(cantidad=Existencia.cantidad + delta)
            .returning(Existencia.cantidad)
        )
    try:
        with db.begin_nested():
            cantidad = db.execute(stmt).scalar_one_or_none()
    except IntegrityError as e:
        # Solo el CHECK de no negativos se traduce; una FK inválida u otra regla es un error de verdad
        if getattr(getattr(e.orig, "diag", None), "constraint_name", None) != "ck_existencia_no_negativa":
            raise
        raise ExistenciaNegativa("La existencia no puede quedar en negativo") from None
    if cantidad is None:  # se quiso restar de una fila que no existe
        raise ExistenciaNegativa("La existencia no puede quedar en negativo")
    return cantidad


def ubicacion_local(db: Session) -> Ubicacion:
    return db.query(Ubicacion).filter(Ubicacion.tipo == TipoUbicacion.LOCAL).order_by(Ubicacion.id).first()


def socios_por_clave(db: Session) -> dict[str, Socio]:
    return {s.clave: s for s in db.query(Socio).all()}


def registrar_entrada(db: Session, usuario: Usuario, payload: schemas.EntradaIn) -> Entrada:
    """Guarda la entrada, su detalle y suma las existencias en el Local, todo en una transacción."""
    ids = {r.modelo_id for r in payload.renglones}
    modelos = {m.id: m for m in db.scalars(select(Modelo).where(Modelo.id.in_(ids)))}
    faltantes = sorted(ids - modelos.keys())
    if faltantes:
        raise HTTPException(status_code=404, detail=f"No existe el modelo {faltantes[0]}")
    inactivos = [m for m in modelos.values() if not m.activo]
    if inactivos:
        m = inactivos[0]
        raise HTTPException(status_code=422, detail=f"El modelo {m.marca} {m.nombre} está desactivado")

    local = ubicacion_local(db)
    socios = socios_por_clave(db)
    entrada = Entrada(
        usuario_id=usuario.id,
        ubicacion_id=local.id,
        nota=payload.nota,
        total_pares=sum(r.total for r in payload.renglones),
    )
    db.add(entrada)
    try:
        # Orden global de bloqueo (modelo, talla, socio), igual que ventas y cancelaciones: así no se traban
        movimientos = [
            (r, socios[clave], cantidad)
            for r in payload.renglones
            for clave, cantidad in (("NEGRO", r.negro), ("VERDE", r.verde))
            if cantidad
        ]
        for r, socio, cantidad in sorted(movimientos, key=lambda x: (x[0].modelo_id, x[0].talla, x[1].id)):
            entrada.detalle.append(
                EntradaDetalle(modelo_id=r.modelo_id, talla=r.talla, socio_id=socio.id, cantidad=cantidad)
            )
            sumar_existencia(db, r.modelo_id, r.talla, socio.id, local.id, cantidad)
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(entrada)
    return entrada


def _sin_acentos(texto: str) -> str:
    import unicodedata

    return "".join(c for c in unicodedata.normalize("NFD", texto.lower()) if unicodedata.category(c) != "Mn")


def tabla_inventario(
    db: Session,
    ubicacion_id: int | None,
    socio: str | None,
    q: str | None,
    solo_con_existencia: bool,
) -> list[dict]:
    """Una fila por modelo con las 12 tallas y lo que tiene cada socio. Sin ubicación, suma todas."""
    socios = {s.id: s.clave for s in db.query(Socio).all()}
    consulta = (
        db.query(Existencia.modelo_id, Existencia.talla, Existencia.socio_id, func.sum(Existencia.cantidad))
        .group_by(Existencia.modelo_id, Existencia.talla, Existencia.socio_id)
    )
    if ubicacion_id is not None:
        consulta = consulta.filter(Existencia.ubicacion_id.in_(ids_de_ubicacion(db, ubicacion_id)))

    cantidades: dict[int, dict[str, dict[str, int]]] = {}
    for modelo_id, talla, socio_id, cantidad in consulta.all():
        clave = socios[socio_id]
        if socio and clave != socio:
            continue
        celdas = cantidades.setdefault(modelo_id, {})
        celdas.setdefault(texto_talla(talla), {"NEGRO": 0, "VERDE": 0})[clave] += int(cantidad)

    modelos = db.query(Modelo).order_by(Modelo.marca, Modelo.nombre).all()
    if q and q.strip():
        buscado = _sin_acentos(q.strip())
        modelos = [m for m in modelos if buscado in _sin_acentos(f"{m.marca} {m.nombre}")]

    filas = []
    for m in modelos:
        celdas_modelo = cantidades.get(m.id, {})
        celdas = {texto_talla(t): celdas_modelo.get(texto_talla(t), {"NEGRO": 0, "VERDE": 0}) for t in TALLAS}
        total_negro = sum(c["NEGRO"] for c in celdas.values())
        total_verde = sum(c["VERDE"] for c in celdas.values())
        if solo_con_existencia and total_negro + total_verde == 0:
            continue
        if not solo_con_existencia and not m.activo and total_negro + total_verde == 0:
            continue  # un modelo desactivado y sin pares no aporta nada a la tabla
        filas.append({"modelo": m, "celdas": celdas, "total_negro": total_negro, "total_verde": total_verde})
    return filas


def ajustar_existencia(db: Session, usuario: Usuario, payload: schemas.AjusteIn) -> dict:
    """Fija la existencia a `cantidad_nueva` y deja constancia en la bitácora, en una transacción."""
    modelo = db.get(Modelo, payload.modelo_id)
    if not modelo:
        raise HTTPException(status_code=404, detail="Modelo no encontrado")
    ubicacion = db.get(Ubicacion, payload.ubicacion_id)
    if not ubicacion:
        raise HTTPException(status_code=404, detail="La ubicación no existe")
    socio = socios_por_clave(db)[payload.socio_clave]

    if ubicacion.tipo == TipoUbicacion.TIANGUIS:
        raise HTTPException(
            status_code=422, detail="En un tianguis los pares están en sus eventos: corrige en el evento o en el Local"
        )
    try:
        if ubicacion.tipo == TipoUbicacion.EVENTO:
            # Como venta, traspaso y cierre: primero el evento (que siga abierto), luego las existencias
            from . import tianguis  # import tardío: tianguis importa este módulo

            evento_id = db.scalar(select(EventoTianguis.id).where(EventoTianguis.ubicacion_id == ubicacion.id))
            tianguis.exigir_abierto(tianguis.obtener_evento(db, evento_id, bloquear=True))
        # Bloquea la fila (o la crea en 0) para leer la cantidad actual sin carreras
        sumar_existencia(db, modelo.id, payload.talla, socio.id, ubicacion.id, 0)
        fila = (
            db.query(Existencia)
            .filter_by(modelo_id=modelo.id, talla=payload.talla, socio_id=socio.id, ubicacion_id=ubicacion.id)
            .with_for_update()
            .one()
        )
        antes = fila.cantidad
        if antes == payload.cantidad_nueva:
            raise HTTPException(status_code=400, detail="La cantidad nueva es igual a la actual")
        despues = sumar_existencia(db, modelo.id, payload.talla, socio.id, ubicacion.id, payload.cantidad_nueva - antes)
        db.add(Bitacora(
            usuario_id=usuario.id,
            accion="AJUSTE_INVENTARIO",
            detalle={
                "modelo_id": modelo.id,
                "modelo": f"{modelo.marca} {modelo.nombre}",
                "talla": texto_talla(payload.talla),
                "socio": socio.clave,
                "ubicacion": ubicacion.nombre,
                "antes": antes,
                "despues": despues,
                "motivo": payload.motivo,
            },
        ))
        db.commit()
    except Exception:
        db.rollback()
        raise
    return {"antes": antes, "despues": despues}
