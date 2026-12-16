"""Tianguis: lugares fijos, eventos (cada uno con su propia ubicación), traspasos y cierre."""
from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import schemas
from ..models import (
    EstadoEvento,
    EventoTianguis,
    Existencia,
    TipoUbicacion,
    Ubicacion,
    Usuario,
)


def _nombre_igual(db: Session, nombre: str, excepto: int | None = None) -> Ubicacion | None:
    consulta = db.query(Ubicacion).filter(func.lower(Ubicacion.nombre) == nombre.lower())
    if excepto is not None:
        consulta = consulta.filter(Ubicacion.id != excepto)
    return consulta.first()


def _tianguis(db: Session, ubicacion_id: int) -> Ubicacion:
    u = db.get(Ubicacion, ubicacion_id)
    if u is None or u.tipo == TipoUbicacion.EVENTO:
        raise HTTPException(status_code=404, detail="Ese lugar no existe")
    return u


def crear_tianguis(db: Session, nombre: str) -> Ubicacion:
    if _nombre_igual(db, nombre):
        raise HTTPException(status_code=409, detail=f"Ya existe un lugar llamado {nombre}")
    u = Ubicacion(nombre=nombre, tipo=TipoUbicacion.TIANGUIS, activa=True)
    db.add(u)
    db.commit()
    db.refresh(u)
    return u


def renombrar(db: Session, ubicacion_id: int, nombre: str) -> Ubicacion:
    u = _tianguis(db, ubicacion_id)
    if _nombre_igual(db, nombre, excepto=u.id):
        raise HTTPException(status_code=409, detail=f"Ya existe un lugar llamado {nombre}")
    u.nombre = nombre
    db.commit()
    db.refresh(u)
    return u


def cambiar_activa(db: Session, ubicacion_id: int, activa: bool) -> Ubicacion:
    u = _tianguis(db, ubicacion_id)
    if u.tipo == TipoUbicacion.LOCAL and not activa:
        raise HTTPException(status_code=400, detail="El Local no se puede desactivar")
    if not activa and evento_abierto(db, u.id):
        raise HTTPException(status_code=409, detail=f"{u.nombre} tiene un evento abierto: ciérralo primero")
    u.activa = activa
    db.commit()
    db.refresh(u)
    return u


def ids_de_ubicacion(db: Session, ubicacion_id: int) -> list[int]:
    """El lugar mismo y, si es un tianguis, las ubicaciones de todos sus eventos."""
    eventos = db.scalars(select(EventoTianguis.ubicacion_id).where(EventoTianguis.tianguis_id == ubicacion_id)).all()
    return [ubicacion_id, *eventos]


def evento_abierto(db: Session, tianguis_id: int, bloquear: bool = False) -> EventoTianguis | None:
    consulta = select(EventoTianguis).where(
        EventoTianguis.tianguis_id == tianguis_id, EventoTianguis.estado == EstadoEvento.ABIERTO
    )
    if bloquear:
        consulta = consulta.with_for_update()
    return db.scalars(consulta).first()


def obtener_evento(db: Session, evento_id: int, bloquear: bool = False) -> EventoTianguis:
    consulta = select(EventoTianguis).where(EventoTianguis.id == evento_id)
    if bloquear:
        consulta = consulta.with_for_update().execution_options(populate_existing=True)
    evento = db.scalars(consulta).first()
    if evento is None:
        raise HTTPException(status_code=404, detail="Ese evento no existe")
    return evento


def exigir_abierto(evento: EventoTianguis) -> None:
    if evento.estado != EstadoEvento.ABIERTO:
        raise HTTPException(status_code=409, detail="El evento ya está cerrado")


def pares_en(db: Session, ubicacion_id: int) -> int:
    return int(db.scalar(
        select(func.coalesce(func.sum(Existencia.cantidad), 0)).where(Existencia.ubicacion_id == ubicacion_id)
    ))


def evento_out(db: Session, evento: EventoTianguis) -> dict:
    datos = schemas.EventoOut.model_validate(evento).model_dump()
    datos["pares_en_evento"] = pares_en(db, evento.ubicacion_id)
    return datos


def crear_evento(db: Session, usuario: Usuario, payload: schemas.EventoIn) -> EventoTianguis:
    tianguis = _tianguis(db, payload.tianguis_id)
    if tianguis.tipo != TipoUbicacion.TIANGUIS:
        raise HTTPException(status_code=422, detail="Los eventos solo se crean en un tianguis")
    if not tianguis.activa:
        raise HTTPException(status_code=422, detail=f"{tianguis.nombre} está desactivado")
    if evento_abierto(db, tianguis.id):
        raise HTTPException(status_code=409, detail=f"Ya hay un evento abierto en {tianguis.nombre}: ciérralo primero")
    if db.scalar(select(EventoTianguis.id).where(
        EventoTianguis.tianguis_id == tianguis.id, EventoTianguis.fecha == payload.fecha
    )):
        raise HTTPException(status_code=409, detail=f"{tianguis.nombre} ya tiene un evento con esa fecha")
    ubicacion = Ubicacion(
        nombre=f"{tianguis.nombre} {payload.fecha:%d/%m/%Y}", tipo=TipoUbicacion.EVENTO, activa=True
    )
    evento = EventoTianguis(
        tianguis=tianguis, ubicacion=ubicacion, fecha=payload.fecha, precio=payload.precio,
        nota=payload.nota, creado_por_id=usuario.id,
    )
    try:
        db.add(evento)
        db.commit()
    except IntegrityError:  # otro socio abrió uno al mismo tiempo, o el nombre de la ubicación ya existe
        db.rollback()
        detalle = f"Ya hay un evento abierto o con esa fecha en {tianguis.nombre}"
        raise HTTPException(status_code=409, detail=detalle) from None
    db.refresh(evento)
    return evento


def editar_evento(db: Session, evento_id: int, payload: schemas.EventoCambioIn) -> EventoTianguis:
    evento = obtener_evento(db, evento_id, bloquear=True)
    exigir_abierto(evento)
    if payload.precio is not None:
        evento.precio = payload.precio
    if "nota" in payload.model_fields_set:
        evento.nota = payload.nota
    db.commit()
    db.refresh(evento)
    return evento
