"""Corte de caja. Cada usuario ve y cierra su caja de hoy; los socios ven los cortes de cualquier día."""
from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session, selectinload

from .. import schemas
from ..database import get_db
from ..models import Corte, Usuario
from ..security import get_current_user, require_admin
from ..services import reportes

router = APIRouter(prefix="/api/v1/cortes", tags=["Corte de caja"])


@router.get("/hoy", response_model=schemas.CorteMioOut)
def mi_caja(db: Session = Depends(get_db), usuario: Usuario = Depends(get_current_user)):
    return reportes.mi_corte(db, usuario)


@router.post("", response_model=schemas.CorteOut)
def cerrar(payload: schemas.CierreIn, db: Session = Depends(get_db), usuario: Usuario = Depends(get_current_user)):
    return reportes.cerrar_caja(db, usuario, payload.efectivo_contado, payload.nota)


@router.get("/dia", response_model=schemas.CorteDiaOut)
def del_dia(
    fecha: date,
    ubicacion_id: int | None = None,
    usuario_id: int | None = None,
    db: Session = Depends(get_db),
    _: Usuario = Depends(require_admin),
):
    return reportes.corte_del_dia(db, fecha, ubicacion_id, usuario_id)


@router.get("", response_model=list[schemas.CorteOut])
def listar(
    desde: date,
    hasta: date,
    usuario_id: int | None = None,
    limite: int = Query(200, ge=1, le=1000),
    db: Session = Depends(get_db),
    _: Usuario = Depends(require_admin),
):
    consulta = (
        db.query(Corte)
        .options(selectinload(Corte.usuario), selectinload(Corte.ubicacion))
        .filter(Corte.fecha >= desde, Corte.fecha <= hasta)
    )
    if usuario_id is not None:
        consulta = consulta.filter(Corte.usuario_id == usuario_id)
    return consulta.order_by(Corte.fecha.desc(), Corte.id.desc()).limit(limite).all()
