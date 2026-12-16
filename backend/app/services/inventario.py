"""Movimientos de inventario. `sumar_existencia` es la única forma de cambiar una existencia."""
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import schemas
from ..models import Entrada, EntradaDetalle, Existencia, Modelo, Socio, TipoUbicacion, Ubicacion, Usuario


class ExistenciaNegativa(ValueError):
    pass


def sumar_existencia(db: Session, modelo_id: int, talla: Decimal, socio_id: int, ubicacion_id: int, delta: int) -> int:
    """Suma `delta` (puede ser negativo) a la existencia y devuelve la cantidad nueva. No hace commit.

    Es un upsert atómico: dos movimientos simultáneos sobre la misma fila no se pisan.
    Si la cantidad quedara negativa, el CHECK de la BD lo impide y se lanza ExistenciaNegativa.
    """
    stmt = (
        insert(Existencia)
        .values(modelo_id=modelo_id, talla=talla, socio_id=socio_id, ubicacion_id=ubicacion_id, cantidad=delta)
        .on_conflict_do_update(
            constraint="uq_existencia", set_={"cantidad": Existencia.cantidad + delta}
        )
        .returning(Existencia.cantidad)
    )
    try:
        with db.begin_nested():
            return db.execute(stmt).scalar_one()
    except IntegrityError:
        raise ExistenciaNegativa("La existencia no puede quedar en negativo") from None


def ubicacion_local(db: Session) -> Ubicacion:
    return db.query(Ubicacion).filter(Ubicacion.tipo == TipoUbicacion.LOCAL).order_by(Ubicacion.id).first()


def socios_por_clave(db: Session) -> dict[str, Socio]:
    return {s.clave: s for s in db.query(Socio).all()}


def registrar_entrada(db: Session, usuario: Usuario, payload: schemas.EntradaIn) -> Entrada:
    """Guarda la entrada, su detalle y suma las existencias en el Local, todo en una transacción."""
    ids = {r.modelo_id for r in payload.renglones}
    modelos = {m.id: m for m in db.scalars(select(Modelo).where(Modelo.id.in_(ids)))}
    faltantes = sorted(ids - modelos.keys())
    if faltantes:
        raise HTTPException(status_code=404, detail=f"No existe el modelo {faltantes[0]}")
    inactivos = [m for m in modelos.values() if not m.activo]
    if inactivos:
        m = inactivos[0]
        raise HTTPException(status_code=422, detail=f"El modelo {m.marca} {m.nombre} está desactivado")

    local = ubicacion_local(db)
    socios = socios_por_clave(db)
    entrada = Entrada(
        usuario_id=usuario.id,
        ubicacion_id=local.id,
        nota=payload.nota,
        total_pares=sum(r.total for r in payload.renglones),
    )
    db.add(entrada)
    try:
        for r in payload.renglones:
            for clave, cantidad in (("NEGRO", r.negro), ("VERDE", r.verde)):
                if cantidad == 0:
                    continue
                socio = socios[clave]
                entrada.detalle.append(
                    EntradaDetalle(modelo_id=r.modelo_id, talla=r.talla, socio_id=socio.id, cantidad=cantidad)
                )
                sumar_existencia(db, r.modelo_id, r.talla, socio.id, local.id, cantidad)
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(entrada)
    return entrada
