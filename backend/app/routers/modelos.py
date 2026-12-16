"""Catálogo de modelos (cualquiera lo consulta; solo los socios lo editan) y fotos públicas."""
import unicodedata

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import schemas
from ..database import get_db
from ..models import Modelo, Usuario
from ..security import get_current_user, require_admin
from ..services.fotos import PESO_MAXIMO, FotoInvalida, borrar_foto, guardar_foto, ruta_foto

router = APIRouter(prefix="/api/v1/modelos", tags=["Modelos"])
router_fotos = APIRouter(prefix="/api/v1/fotos", tags=["Modelos"])


def _sin_acentos(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texto.lower()) if unicodedata.category(c) != "Mn")


def _obtener(db: Session, modelo_id: int) -> Modelo:
    modelo = db.get(Modelo, modelo_id)
    if not modelo:
        raise HTTPException(status_code=404, detail="Modelo no encontrado")
    return modelo


def _validar_unico(db: Session, payload: schemas.ModeloIn, excluir_id: int | None = None) -> None:
    q = db.query(Modelo).filter(
        func.lower(Modelo.marca) == payload.marca.lower(), func.lower(Modelo.nombre) == payload.nombre.lower()
    )
    if excluir_id is not None:
        q = q.filter(Modelo.id != excluir_id)
    if q.first():
        raise HTTPException(status_code=409, detail=f"Ya existe el modelo {payload.marca} {payload.nombre}")


def _guardar(db: Session, modelo: Modelo, payload: schemas.ModeloIn) -> Modelo:
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409, detail=f"Ya existe el modelo {payload.marca} {payload.nombre}"
        ) from None
    db.refresh(modelo)
    return modelo


@router.get("", response_model=list[schemas.ModeloOut])
def listar(
    activos: bool = True,
    q: str | None = None,
    db: Session = Depends(get_db),
    _: Usuario = Depends(get_current_user),
):
    consulta = db.query(Modelo)
    if activos:
        consulta = consulta.filter(Modelo.activo == True)
    modelos = consulta.order_by(Modelo.marca, Modelo.nombre).all()
    if q and q.strip():
        # Filtro en memoria (sin acentos ni mayúsculas): suficiente para el tamaño del catálogo (~100 modelos)
        buscado = _sin_acentos(q.strip())
        modelos = [m for m in modelos if buscado in _sin_acentos(f"{m.marca} {m.nombre}")]
    return modelos


@router.get("/{modelo_id}", response_model=schemas.ModeloOut)
def obtener(modelo_id: int, db: Session = Depends(get_db), _: Usuario = Depends(get_current_user)):
    return _obtener(db, modelo_id)


@router.post("", response_model=schemas.ModeloOut)
def crear(payload: schemas.ModeloIn, db: Session = Depends(get_db), _: Usuario = Depends(require_admin)):
    _validar_unico(db, payload)
    modelo = Modelo(marca=payload.marca, nombre=payload.nombre, precio_local=payload.precio_local, activo=True)
    db.add(modelo)
    return _guardar(db, modelo, payload)


@router.put("/{modelo_id}", response_model=schemas.ModeloOut)
def editar(
    modelo_id: int, payload: schemas.ModeloIn, db: Session = Depends(get_db), _: Usuario = Depends(require_admin)
):
    modelo = _obtener(db, modelo_id)
    _validar_unico(db, payload, excluir_id=modelo_id)
    modelo.marca, modelo.nombre, modelo.precio_local = payload.marca, payload.nombre, payload.precio_local
    return _guardar(db, modelo, payload)


def _cambiar_activo(db: Session, modelo_id: int, activo: bool) -> Modelo:
    modelo = _obtener(db, modelo_id)
    modelo.activo = activo
    db.commit()
    db.refresh(modelo)
    return modelo


@router.post("/{modelo_id}/desactivar", response_model=schemas.ModeloOut)
def desactivar(modelo_id: int, db: Session = Depends(get_db), _: Usuario = Depends(require_admin)):
    return _cambiar_activo(db, modelo_id, False)


@router.post("/{modelo_id}/activar", response_model=schemas.ModeloOut)
def activar(modelo_id: int, db: Session = Depends(get_db), _: Usuario = Depends(require_admin)):
    return _cambiar_activo(db, modelo_id, True)


@router.post("/{modelo_id}/foto", response_model=schemas.ModeloOut)
def subir_foto(
    modelo_id: int,
    archivo: UploadFile = File(...),
    db: Session = Depends(get_db),
    _: Usuario = Depends(require_admin),
):
    # `def` (no async): FastAPI la corre en el threadpool, así reducir una foto no congela al único worker
    modelo = _obtener(db, modelo_id)
    contenido = archivo.file.read(PESO_MAXIMO + 1)
    if len(contenido) > PESO_MAXIMO:
        raise HTTPException(status_code=413, detail="La foto pesa más de 5 MB")
    try:
        nuevo = guardar_foto(contenido)
    except FotoInvalida as e:
        raise HTTPException(status_code=422, detail=str(e)) from None
    anterior, modelo.foto = modelo.foto, nuevo
    try:
        db.commit()
    except Exception:
        db.rollback()
        borrar_foto(nuevo)  # no dejar un archivo que nadie referencia
        raise
    borrar_foto(anterior)
    db.refresh(modelo)
    return modelo


@router_fotos.get("/{archivo}")
def servir_foto(archivo: str):
    ruta = ruta_foto(archivo)
    if not ruta:
        raise HTTPException(status_code=404, detail="Foto no encontrada")
    return FileResponse(ruta, media_type="image/webp", headers={"Cache-Control": "public, max-age=31536000, immutable"})
