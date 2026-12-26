"""Ventas. El vendedor registra y consulta disponibilidad; el feed y la cancelación son de socios."""
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from .. import schemas
from ..database import get_db
from ..models import RolUsuario, Usuario, Venta
from ..security import get_current_user, require_admin
from ..services import cambios as servicio_cambios
from ..services import ventas as servicio
from ..services.inventario import ids_de_ubicacion
from ..tallas import validar_talla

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


@router.get("/modelos", response_model=list[schemas.ModeloOut])
def modelos(
    q: str | None = None,
    evento_id: int | None = None,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(get_current_user),
):
    """El buscador de Vender: solo los modelos con pares en el lugar donde vende quien llama."""
    return servicio.modelos_disponibles(db, usuario, q, evento_id)


@router.get("/cambiables", response_model=None)
def cambiables(
    q: str | None = None,
    fecha: date | None = None,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(get_current_user),
) -> list[schemas.VentaOut] | list[schemas.VentaVendedorOut]:
    """Ventas que se pueden cambiar: de los últimos 30 días, o de `fecha` (el vendedor solo ve las de su lugar)."""
    return [_para(usuario, v) for v in servicio_cambios.ventas_cambiables(db, usuario, q, fecha)]


@router.post("/{venta_id}/renglones/{renglon_id}/cambio", response_model=schemas.CambioOut)
def cambiar(
    venta_id: int,
    renglon_id: int,
    payload: schemas.CambioIn,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(get_current_user),
):
    """El cliente regresa ese par y se lleva otro. Socios y vendedores (estos, sin saber de quién es cada par)."""
    cambio = servicio_cambios.cambiar_par(db, usuario, venta_id, renglon_id, payload)
    return {"id": cambio.id, "diferencia": cambio.diferencia, "venta_diferencia_id": cambio.venta_diferencia_id}


@router.get("/existencias", response_model=schemas.ExistenciasLugarOut)
def existencias(
    q: str | None = None,
    talla: str | None = None,
    evento_id: int | None = None,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(get_current_user),
):
    """Qué hay para vender en el lugar de quien llama, por modelo y talla (sin socios: también para el vendedor)."""
    if talla is not None:
        try:
            talla = validar_talla(talla)
        except ValueError:
            raise HTTPException(status_code=422, detail="Esa talla no existe") from None
    return servicio.existencias_del_lugar(db, usuario, q, talla, evento_id)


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
