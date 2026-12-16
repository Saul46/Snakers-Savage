"""Inventario por socio, ajustes manuales y bitácora (solo socios)."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session, selectinload

from .. import schemas
from ..database import get_db
from ..models import Bitacora, Usuario
from ..security import require_admin
from ..services.inventario import ajustar_existencia, tabla_inventario

router = APIRouter(prefix="/api/v1/inventario", tags=["Inventario"])
router_bitacora = APIRouter(prefix="/api/v1/bitacora", tags=["Inventario"])


@router.get("", response_model=list[schemas.FilaInventario])
def ver_inventario(
    ubicacion_id: int | None = None,
    socio: schemas.ClaveSocio | None = None,
    q: str | None = None,
    solo_con_existencia: bool = True,
    db: Session = Depends(get_db),
    _: Usuario = Depends(require_admin),
):
    return tabla_inventario(db, ubicacion_id, socio, q, solo_con_existencia)


@router.post("/ajustes", response_model=schemas.AjusteOut)
def ajustar(payload: schemas.AjusteIn, db: Session = Depends(get_db), usuario: Usuario = Depends(require_admin)):
    return ajustar_existencia(db, usuario, payload)


@router_bitacora.get("", response_model=list[schemas.BitacoraOut])
def ver_bitacora(
    accion: str | None = None,
    limite: int = Query(50, ge=1, le=500),
    db: Session = Depends(get_db),
    _: Usuario = Depends(require_admin),
):
    consulta = db.query(Bitacora).options(selectinload(Bitacora.usuario))
    if accion:
        consulta = consulta.filter(Bitacora.accion == accion)
    return consulta.order_by(Bitacora.fecha.desc(), Bitacora.id.desc()).limit(limite).all()
