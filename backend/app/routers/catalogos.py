"""Catálogos de solo lectura: ubicaciones y socios."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from .. import schemas
from ..database import get_db
from ..models import Socio, Ubicacion, Usuario
from ..security import get_current_user, require_admin

router = APIRouter(prefix="/api/v1", tags=["Catálogos"])


@router.get("/ubicaciones", response_model=list[schemas.UbicacionOut])
def listar_ubicaciones(db: Session = Depends(get_db), _: Usuario = Depends(get_current_user)):
    return db.query(Ubicacion).order_by(Ubicacion.tipo, Ubicacion.nombre).all()


@router.get("/socios", response_model=list[schemas.SocioOut])
def listar_socios(db: Session = Depends(get_db), _: Usuario = Depends(require_admin)):
    return db.query(Socio).order_by(Socio.id).all()
