"""Parámetros de cobro con tarjeta (solo socios)."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import schemas
from ..database import get_db
from ..models import ParametroCobro, TasaTarjeta, Usuario
from ..security import require_admin

router = APIRouter(prefix="/api/v1/config", tags=["Configuración"])

# Porcentajes guardados como fracción (0.03 = 3 %): un 3 aquí cobraría 300 %
_FRACCIONES = {"comision_base_pct", "iva_comision"}


def _config(db: Session) -> dict:
    return {
        "parametros": {p.clave: p.valor for p in db.query(ParametroCobro).order_by(ParametroCobro.clave).all()},
        "tasas": db.query(TasaTarjeta).order_by(TasaTarjeta.orden).all(),
    }


@router.get("/cobro", response_model=schemas.ConfigCobroOut)
def ver(db: Session = Depends(get_db), _: Usuario = Depends(require_admin)):
    return _config(db)


@router.put("/tasas/{clave}", response_model=schemas.ConfigCobroOut)
def cambiar_tasa(
    clave: str, payload: schemas.TasaIn, db: Session = Depends(get_db), _: Usuario = Depends(require_admin)
):
    tasa = db.get(TasaTarjeta, clave)
    if not tasa:
        raise HTTPException(status_code=404, detail="Esa modalidad de tarjeta no existe")
    tasa.tasa_msi = payload.tasa_msi
    db.commit()
    return _config(db)


@router.put("/parametros/{clave}", response_model=schemas.ConfigCobroOut)
def cambiar_parametro(
    clave: str, payload: schemas.ParametroIn, db: Session = Depends(get_db), _: Usuario = Depends(require_admin)
):
    parametro = db.get(ParametroCobro, clave)
    if not parametro:
        raise HTTPException(status_code=404, detail="Ese parámetro no existe")
    if clave in _FRACCIONES and payload.valor >= 1:
        raise HTTPException(
            status_code=422, detail="Este valor es un porcentaje como fracción: debe ser menor a 1 (3 % = 0.03)"
        )
    parametro.valor = payload.valor
    db.commit()
    return _config(db)
