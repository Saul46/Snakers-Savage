"""Catálogos: ubicaciones (el Local y los tianguis) y socios."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from .. import schemas
from ..database import get_db
from ..models import Socio, TipoUbicacion, Ubicacion, Usuario
from ..security import get_current_user, require_admin
from ..services import tianguis

router = APIRouter(prefix="/api/v1", tags=["Catálogos"])


@router.get("/ubicaciones", response_model=list[schemas.UbicacionOut])
def listar_ubicaciones(db: Session = Depends(get_db), _: Usuario = Depends(get_current_user)):
    """Lugares fijos. Las ubicaciones propias de cada evento no se listan: están en /eventos."""
    return (
        db.query(Ubicacion)
        .filter(Ubicacion.tipo != TipoUbicacion.EVENTO)
        .order_by(Ubicacion.tipo, Ubicacion.nombre)
        .all()
    )


@router.post("/ubicaciones", response_model=schemas.UbicacionOut)
def crear_tianguis(payload: schemas.TianguisIn, db: Session = Depends(get_db), _: Usuario = Depends(require_admin)):
    return tianguis.crear_tianguis(db, payload.nombre)


@router.put("/ubicaciones/{ubicacion_id}", response_model=schemas.UbicacionOut)
def renombrar(
    ubicacion_id: int, payload: schemas.TianguisIn, db: Session = Depends(get_db), _: Usuario = Depends(require_admin)
):
    return tianguis.renombrar(db, ubicacion_id, payload.nombre)


@router.post("/ubicaciones/{ubicacion_id}/desactivar", response_model=schemas.UbicacionOut)
def desactivar(ubicacion_id: int, db: Session = Depends(get_db), _: Usuario = Depends(require_admin)):
    return tianguis.cambiar_activa(db, ubicacion_id, False)


@router.post("/ubicaciones/{ubicacion_id}/activar", response_model=schemas.UbicacionOut)
def activar(ubicacion_id: int, db: Session = Depends(get_db), _: Usuario = Depends(require_admin)):
    return tianguis.cambiar_activa(db, ubicacion_id, True)


@router.get("/socios", response_model=list[schemas.SocioOut])
def listar_socios(db: Session = Depends(get_db), _: Usuario = Depends(require_admin)):
    return db.query(Socio).order_by(Socio.id).all()
