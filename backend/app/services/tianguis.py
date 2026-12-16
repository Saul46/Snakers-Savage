"""Tianguis: lugares fijos, eventos (cada uno con su propia ubicación), traspasos y cierre."""
from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import schemas
from ..models import (
    Bitacora,
    EstadoEvento,
    EventoTianguis,
    Existencia,
    Modelo,
    TipoUbicacion,
    Traspaso,
    TraspasoDetalle,
    Ubicacion,
    Usuario,
)
from ..tallas import texto_talla
from .asignacion import SinExistencia
from .inventario import ExistenciaNegativa, socios_por_clave, sumar_existencia, ubicacion_local

NOMBRE_SOCIO = {"NEGRO": "Negro", "VERDE": "Verde"}


def _nombre_igual(db: Session, nombre: str, excepto: int | None = None) -> Ubicacion | None:
    consulta = db.query(Ubicacion).filter(func.lower(Ubicacion.nombre) == nombre.lower())
    if excepto is not None:
        consulta = consulta.filter(Ubicacion.id != excepto)
    return consulta.first()


def _tianguis(db: Session, ubicacion_id: int) -> Ubicacion:
    u = db.get(Ubicacion, ubicacion_id)
    if u is None or u.tipo == TipoUbicacion.EVENTO:
        raise HTTPException(status_code=404, detail="Ese lugar no existe")
    return u


def crear_tianguis(db: Session, nombre: str) -> Ubicacion:
    if _nombre_igual(db, nombre):
        raise HTTPException(status_code=409, detail=f"Ya existe un lugar llamado {nombre}")
    u = Ubicacion(nombre=nombre, tipo=TipoUbicacion.TIANGUIS, activa=True)
    db.add(u)
    db.commit()
    db.refresh(u)
    return u


def renombrar(db: Session, ubicacion_id: int, nombre: str) -> Ubicacion:
    u = _tianguis(db, ubicacion_id)
    if _nombre_igual(db, nombre, excepto=u.id):
        raise HTTPException(status_code=409, detail=f"Ya existe un lugar llamado {nombre}")
    u.nombre = nombre
    db.commit()
    db.refresh(u)
    return u


def cambiar_activa(db: Session, ubicacion_id: int, activa: bool) -> Ubicacion:
    u = _tianguis(db, ubicacion_id)
    if u.tipo == TipoUbicacion.LOCAL and not activa:
        raise HTTPException(status_code=400, detail="El Local no se puede desactivar")
    if not activa and evento_abierto(db, u.id):
        raise HTTPException(status_code=409, detail=f"{u.nombre} tiene un evento abierto: ciérralo primero")
    u.activa = activa
    db.commit()
    db.refresh(u)
    return u


def ids_de_ubicacion(db: Session, ubicacion_id: int) -> list[int]:
    """El lugar mismo y, si es un tianguis, las ubicaciones de todos sus eventos."""
    eventos = db.scalars(select(EventoTianguis.ubicacion_id).where(EventoTianguis.tianguis_id == ubicacion_id)).all()
    return [ubicacion_id, *eventos]


def evento_abierto(db: Session, tianguis_id: int, bloquear: bool = False) -> EventoTianguis | None:
    consulta = select(EventoTianguis).where(
        EventoTianguis.tianguis_id == tianguis_id, EventoTianguis.estado == EstadoEvento.ABIERTO
    )
    if bloquear:
        consulta = consulta.with_for_update()
    return db.scalars(consulta).first()


def obtener_evento(db: Session, evento_id: int, bloquear: bool = False) -> EventoTianguis:
    consulta = select(EventoTianguis).where(EventoTianguis.id == evento_id)
    if bloquear:
        consulta = consulta.with_for_update().execution_options(populate_existing=True)
    evento = db.scalars(consulta).first()
    if evento is None:
        raise HTTPException(status_code=404, detail="Ese evento no existe")
    return evento


def exigir_abierto(evento: EventoTianguis) -> None:
    if evento.estado != EstadoEvento.ABIERTO:
        raise HTTPException(status_code=409, detail="El evento ya está cerrado")


def pares_en(db: Session, ubicacion_id: int) -> int:
    return int(db.scalar(
        select(func.coalesce(func.sum(Existencia.cantidad), 0)).where(Existencia.ubicacion_id == ubicacion_id)
    ))


def evento_out(db: Session, evento: EventoTianguis) -> dict:
    datos = schemas.EventoOut.model_validate(evento).model_dump()
    datos["pares_en_evento"] = pares_en(db, evento.ubicacion_id)
    return datos


def crear_evento(db: Session, usuario: Usuario, payload: schemas.EventoIn) -> EventoTianguis:
    tianguis = _tianguis(db, payload.tianguis_id)
    if tianguis.tipo != TipoUbicacion.TIANGUIS:
        raise HTTPException(status_code=422, detail="Los eventos solo se crean en un tianguis")
    if not tianguis.activa:
        raise HTTPException(status_code=422, detail=f"{tianguis.nombre} está desactivado")
    if evento_abierto(db, tianguis.id):
        raise HTTPException(status_code=409, detail=f"Ya hay un evento abierto en {tianguis.nombre}: ciérralo primero")
    if db.scalar(select(EventoTianguis.id).where(
        EventoTianguis.tianguis_id == tianguis.id, EventoTianguis.fecha == payload.fecha
    )):
        raise HTTPException(status_code=409, detail=f"{tianguis.nombre} ya tiene un evento con esa fecha")
    ubicacion = Ubicacion(
        nombre=f"{tianguis.nombre} {payload.fecha:%d/%m/%Y}", tipo=TipoUbicacion.EVENTO, activa=True
    )
    evento = EventoTianguis(
        tianguis=tianguis, ubicacion=ubicacion, fecha=payload.fecha, precio=payload.precio,
        nota=payload.nota, creado_por_id=usuario.id,
    )
    try:
        db.add(evento)
        db.commit()
    except IntegrityError:  # otro socio abrió uno al mismo tiempo, o el nombre de la ubicación ya existe
        db.rollback()
        detalle = f"Ya hay un evento abierto o con esa fecha en {tianguis.nombre}"
        raise HTTPException(status_code=409, detail=detalle) from None
    db.refresh(evento)
    return evento


def editar_evento(db: Session, evento_id: int, payload: schemas.EventoCambioIn) -> EventoTianguis:
    evento = obtener_evento(db, evento_id, bloquear=True)
    exigir_abierto(evento)
    if payload.precio is not None:
        evento.precio = payload.precio
    if "nota" in payload.model_fields_set:
        evento.nota = payload.nota
    db.commit()
    db.refresh(evento)
    return evento


def traspasar(db: Session, usuario: Usuario, evento_id: int, payload: schemas.TraspasoIn) -> Traspaso:
    """Pasa pares del Local al evento, por socio. Todo o nada."""
    try:
        evento = obtener_evento(db, evento_id, bloquear=True)  # primero el evento, luego las existencias
        exigir_abierto(evento)
        ids = {r.modelo_id for r in payload.renglones}
        modelos = {m.id: m for m in db.scalars(select(Modelo).where(Modelo.id.in_(ids)))}
        faltantes = sorted(ids - modelos.keys())
        if faltantes:
            raise HTTPException(status_code=404, detail=f"No existe el modelo {faltantes[0]}")
        inactivo = next((m for m in modelos.values() if not m.activo), None)
        if inactivo:
            detalle = f"El modelo {inactivo.marca} {inactivo.nombre} está desactivado"
            raise HTTPException(status_code=422, detail=detalle)

        local = ubicacion_local(db)
        socios = socios_por_clave(db)
        traspaso = Traspaso(evento_id=evento.id, usuario_id=usuario.id,
                            total_pares=sum(r.negro + r.verde for r in payload.renglones))
        db.add(traspaso)
        movimientos = [
            (r, socios[clave], cantidad)
            for r in payload.renglones
            for clave, cantidad in (("NEGRO", r.negro), ("VERDE", r.verde))
            if cantidad
        ]
        # Orden global de bloqueo (modelo, talla, socio)
        for r, socio, cantidad in sorted(movimientos, key=lambda x: (x[0].modelo_id, x[0].talla, x[1].id)):
            try:
                sumar_existencia(db, r.modelo_id, r.talla, socio.id, local.id, -cantidad)
            except ExistenciaNegativa:
                m = modelos[r.modelo_id]
                raise SinExistencia(
                    f"No hay suficientes pares de {m.marca} {m.nombre} talla {texto_talla(r.talla)} "
                    f"de {NOMBRE_SOCIO[socio.clave]} en el Local"
                ) from None
            sumar_existencia(db, r.modelo_id, r.talla, socio.id, evento.ubicacion_id, cantidad)
            traspaso.detalle.append(
                TraspasoDetalle(modelo_id=r.modelo_id, talla=r.talla, socio_id=socio.id, cantidad=cantidad)
            )
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(traspaso)
    return traspaso


def cerrar_evento(db: Session, usuario: Usuario, evento_id: int) -> tuple[EventoTianguis, dict[str, int]]:
    """Regresa al Local cada par que quedó en el evento, con su mismo socio, y deja el evento de solo lectura."""
    try:
        evento = obtener_evento(db, evento_id, bloquear=True)  # una venta en curso termina antes de seguir
        exigir_abierto(evento)
        local = ubicacion_local(db)
        socios = {s.id: s.clave for s in socios_por_clave(db).values()}
        quedan = db.execute(
            select(Existencia.modelo_id, Existencia.talla, Existencia.socio_id, Existencia.cantidad)
            .where(Existencia.ubicacion_id == evento.ubicacion_id, Existencia.cantidad > 0)
            .order_by(Existencia.modelo_id, Existencia.talla, Existencia.socio_id)  # orden global de bloqueo
        ).all()
        regresados = {"NEGRO": 0, "VERDE": 0}
        for modelo_id, talla, socio_id, cantidad in quedan:
            sumar_existencia(db, modelo_id, talla, socio_id, evento.ubicacion_id, -cantidad)
            sumar_existencia(db, modelo_id, talla, socio_id, local.id, cantidad)
            regresados[socios[socio_id]] += cantidad
        evento.estado = EstadoEvento.CERRADO
        evento.cerrado_en = func.now()
        evento.cerrado_por_id = usuario.id
        db.add(Bitacora(usuario_id=usuario.id, accion="CIERRE_EVENTO", detalle={
            "evento_id": evento.id,
            "evento": evento.ubicacion.nombre,
            "regresados": regresados,
        }))
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(evento)
    return evento, regresados
