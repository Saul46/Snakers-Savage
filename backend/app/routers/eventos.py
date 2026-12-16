"""Eventos de tianguis: alta, consulta y edición. Todo es de socios."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session, selectinload

from .. import schemas
from ..database import get_db
from ..models import EstadoEvento, EventoTianguis, Traspaso, TraspasoDetalle, Usuario
from ..security import require_admin
from ..services import reportes, tianguis
from ..services.inventario import tabla_inventario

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


@router.post("/{evento_id}/traspasos", response_model=schemas.TraspasoOut)
def traspasar(
    evento_id: int,
    payload: schemas.TraspasoIn,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(require_admin),
):
    return tianguis.traspasar(db, usuario, evento_id, payload)


@router.get("/{evento_id}/traspasos", response_model=list[schemas.TraspasoOut])
def traspasos(evento_id: int, db: Session = Depends(get_db), _: Usuario = Depends(require_admin)):
    tianguis.obtener_evento(db, evento_id)
    return (
        db.query(Traspaso)
        .options(
            selectinload(Traspaso.usuario),
            selectinload(Traspaso.detalle).selectinload(TraspasoDetalle.modelo),
            selectinload(Traspaso.detalle).selectinload(TraspasoDetalle.socio),
        )
        .filter(Traspaso.evento_id == evento_id)
        .order_by(Traspaso.id.desc())
        .all()
    )


@router.get("/{evento_id}/inventario", response_model=list[schemas.FilaInventario])
def inventario(
    evento_id: int, q: str | None = None, db: Session = Depends(get_db), _: Usuario = Depends(require_admin)
):
    evento = tianguis.obtener_evento(db, evento_id)
    return tabla_inventario(db, evento.ubicacion_id, None, q, True)


@router.post("/{evento_id}/cerrar", response_model=schemas.CierreEventoOut)
def cerrar(evento_id: int, db: Session = Depends(get_db), usuario: Usuario = Depends(require_admin)):
    evento, regresados = tianguis.cerrar_evento(db, usuario, evento_id)
    return {"evento": tianguis.evento_out(db, evento), "regresados": regresados}


@router.get("/{evento_id}/resumen", response_model=schemas.ResumenEventoOut)
def resumen(evento_id: int, db: Session = Depends(get_db), _: Usuario = Depends(require_admin)):
    evento = tianguis.obtener_evento(db, evento_id)
    return {"evento": tianguis.evento_out(db, evento), **reportes.resumen_evento(db, evento)}
