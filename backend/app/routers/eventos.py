"""Eventos de tianguis: alta, consulta y edición. Todo es de socios."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from .. import schemas
from ..database import get_db
from ..models import EstadoEvento, EventoTianguis, Usuario
from ..security import require_admin
from ..services import tianguis

router = APIRouter(prefix="/api/v1/eventos", tags=["Tianguis"])


@router.get("", response_model=list[schemas.EventoOut])
def listar(
    tianguis_id: int | None = None,
    estado: EstadoEvento | None = None,
    limite: int = Query(50, ge=1, le=500),
    db: Session = Depends(get_db),
    _: Usuario = Depends(require_admin),
):
    consulta = db.query(EventoTianguis)
    if tianguis_id is not None:
        consulta = consulta.filter(EventoTianguis.tianguis_id == tianguis_id)
    if estado is not None:
        consulta = consulta.filter(EventoTianguis.estado == estado)
    eventos = consulta.order_by(EventoTianguis.estado, EventoTianguis.fecha.desc(), EventoTianguis.id.desc())
    return [tianguis.evento_out(db, e) for e in eventos.limit(limite).all()]


@router.post("", response_model=schemas.EventoOut)
def crear(payload: schemas.EventoIn, db: Session = Depends(get_db), usuario: Usuario = Depends(require_admin)):
    return tianguis.evento_out(db, tianguis.crear_evento(db, usuario, payload))


@router.get("/{evento_id}", response_model=schemas.EventoOut)
def obtener(evento_id: int, db: Session = Depends(get_db), _: Usuario = Depends(require_admin)):
    return tianguis.evento_out(db, tianguis.obtener_evento(db, evento_id))


@router.put("/{evento_id}", response_model=schemas.EventoOut)
def editar(
    evento_id: int, payload: schemas.EventoCambioIn, db: Session = Depends(get_db), _: Usuario = Depends(require_admin)
):
    return tianguis.evento_out(db, tianguis.editar_evento(db, evento_id, payload))
