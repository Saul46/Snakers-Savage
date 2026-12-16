"""Entradas de mercancía (solo socios)."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, selectinload

from .. import schemas
from ..database import get_db
from ..models import Entrada, EntradaDetalle, Usuario
from ..security import require_admin
from ..services.inventario import registrar_entrada

router = APIRouter(prefix="/api/v1/entradas", tags=["Entradas"])


def _con_relaciones(db: Session):
    return db.query(Entrada).options(
        selectinload(Entrada.usuario),
        selectinload(Entrada.ubicacion),
        selectinload(Entrada.detalle).selectinload(EntradaDetalle.modelo),
        selectinload(Entrada.detalle).selectinload(EntradaDetalle.socio),
    )


@router.post("", response_model=schemas.EntradaOut)
def crear(payload: schemas.EntradaIn, db: Session = Depends(get_db), usuario: Usuario = Depends(require_admin)):
    return registrar_entrada(db, usuario, payload)


@router.get("", response_model=list[schemas.EntradaOut])
def listar(limite: int = Query(30, ge=1, le=200), db: Session = Depends(get_db), _: Usuario = Depends(require_admin)):
    return _con_relaciones(db).order_by(Entrada.fecha.desc(), Entrada.id.desc()).limit(limite).all()


@router.get("/{entrada_id}", response_model=schemas.EntradaOut)
def obtener(entrada_id: int, db: Session = Depends(get_db), _: Usuario = Depends(require_admin)):
    entrada = _con_relaciones(db).filter(Entrada.id == entrada_id).first()
    if not entrada:
        raise HTTPException(status_code=404, detail="Entrada no encontrada")
    return entrada
