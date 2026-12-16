"""Ventas. El vendedor registra y consulta disponibilidad; el feed y la cancelación son de socios."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from .. import schemas
from ..database import get_db
from ..models import RolUsuario, Usuario
from ..security import get_current_user
from ..services import ventas as servicio

router = APIRouter(prefix="/api/v1/ventas", tags=["Ventas"])


def _para(usuario: Usuario, venta):
    """Al vendedor nunca se le manda de qué socio es un par, ni comisiones (se decide aquí, en el servidor)."""
    if usuario.rol == RolUsuario.ADMIN:
        return schemas.VentaOut.model_validate(venta)
    return schemas.VentaVendedorOut.model_validate(venta)


@router.post("", response_model=None)
def registrar(
    payload: schemas.VentaIn, db: Session = Depends(get_db), usuario: Usuario = Depends(get_current_user)
) -> schemas.VentaOut | schemas.VentaVendedorOut:
    return _para(usuario, servicio.registrar_venta(db, usuario, payload))


@router.get("/disponibles", response_model=dict[str, int])
def disponibles(
    modelo_id: int = Query(...), db: Session = Depends(get_db), usuario: Usuario = Depends(get_current_user)
):
    return servicio.disponibles(db, usuario, modelo_id)
