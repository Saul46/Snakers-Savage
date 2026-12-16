"""Ventas. El vendedor registra y consulta disponibilidad; el feed y la cancelación son de socios."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from .. import schemas
from ..database import get_db
from ..models import RolUsuario, Usuario, Venta
from ..security import get_current_user, require_admin
from ..services import ventas as servicio
from ..services.inventario import ids_de_ubicacion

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
    modelo_id: int = Query(...),
    evento_id: int | None = None,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(get_current_user),
):
    return servicio.disponibles(db, usuario, modelo_id, evento_id)


@router.get("/lugar", response_model=schemas.LugarVentaOut)
def lugar(evento_id: int | None = None, db: Session = Depends(get_db), usuario: Usuario = Depends(get_current_user)):
    """Dónde vende quien llama (el socio puede pedir un evento abierto). La pantalla de vender lo muestra."""
    ubicacion, evento = servicio.ubicacion_de_venta(db, usuario, evento_id)
    return {
        "ubicacion": ubicacion,
        "evento": {"id": evento.id, "nombre": ubicacion.nombre, "precio": evento.precio} if evento else None,
    }


@router.get("", response_model=list[schemas.VentaOut])
def feed(
    despues_de: int | None = Query(None, ge=0),
    ubicacion_id: int | None = None,
    limite: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    _: Usuario = Depends(require_admin),
):
    """Más recientes primero. Con `despues_de`, solo las ventas nuevas (la pantalla consulta cada 3 s)."""
    consulta = servicio.con_relaciones(db)
    if despues_de is not None:
        consulta = consulta.filter(Venta.id > despues_de)
    if ubicacion_id is not None:
        consulta = consulta.filter(Venta.ubicacion_id.in_(ids_de_ubicacion(db, ubicacion_id)))
    return consulta.order_by(Venta.id.desc()).limit(limite).all()


@router.get("/{venta_id}", response_model=schemas.VentaOut)
def ver(venta_id: int, db: Session = Depends(get_db), _: Usuario = Depends(require_admin)):
    venta = servicio.con_relaciones(db).filter(Venta.id == venta_id).first()
    if not venta:
        raise HTTPException(status_code=404, detail="Esa venta no existe")
    return venta


@router.post("/{venta_id}/cancelar", response_model=schemas.VentaOut)
def cancelar(
    venta_id: int,
    payload: schemas.CancelacionIn,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(require_admin),
):
    return servicio.cancelar_venta(db, usuario, venta_id, payload.motivo)
