from decimal import Decimal

import pytest

from app.models import EstadoVenta, MetodoPago, MotivoAsignacion, Socio, TipoUbicacion, Ubicacion, Venta, VentaRenglon
from app.services.asignacion import SinExistencia, asignar_par
from app.services.inventario import ExistenciaNegativa

T = Decimal("4")


def _socio(db, clave) -> Socio:
    return db.query(Socio).filter_by(clave=clave).one()


def _venta_previa(db, modelo_id, ubicacion_id, clave, estado=EstadoVenta.ACTIVA, talla=T):
    """Inserta una venta ya hecha de un par (sin mover existencias: solo importa para la alternancia)."""
    v = Venta(usuario_id=1, ubicacion_id=ubicacion_id, metodo_pago=MetodoPago.EFECTIVO, total=Decimal("100"),
              comision_total=Decimal("0"), estado=estado)
    v.renglones.append(VentaRenglon(modelo_id=modelo_id, talla=talla, socio_id=_socio(db, clave).id,
                                    motivo=MotivoAsignacion.UNICO, precio_lista=Decimal("100"),
                                    precio=Decimal("100"), comision=Decimal("0"), neto=Decimal("100")))
    db.add(v)
    db.commit()


def _nunca():
    raise AssertionError("no debía tirarse el volado")


def _asignar(db, modelo_id, ubicacion_id, volado=_nunca):
    socio, motivo = asignar_par(db, modelo_id, T, ubicacion_id, tirar_volado=volado)
    db.rollback()
    return socio.clave, motivo


def test_solo_un_socio_tiene(db, crear_modelo, existencias, ubicacion_local):
    m = crear_modelo()
    existencias(m["id"], {"4": (0, 2)})
    _venta_previa(db, m["id"], ubicacion_local, "VERDE")
    assert _asignar(db, m["id"], ubicacion_local) == ("VERDE", MotivoAsignacion.UNICO)


def test_alterna_contra_la_ultima_venta(db, crear_modelo, existencias, ubicacion_local):
    m = crear_modelo()
    existencias(m["id"], {"4": (1, 3)})
    _venta_previa(db, m["id"], ubicacion_local, "VERDE")
    _venta_previa(db, m["id"], ubicacion_local, "NEGRO")
    assert _asignar(db, m["id"], ubicacion_local) == ("VERDE", MotivoAsignacion.ALTERNA)


def test_alternancia_ignora_canceladas(db, crear_modelo, existencias, ubicacion_local):
    m = crear_modelo()
    existencias(m["id"], {"4": (2, 2)})
    _venta_previa(db, m["id"], ubicacion_local, "VERDE")
    _venta_previa(db, m["id"], ubicacion_local, "NEGRO", estado=EstadoVenta.CANCELADA)
    assert _asignar(db, m["id"], ubicacion_local) == ("NEGRO", MotivoAsignacion.ALTERNA)


def test_alternancia_es_por_talla(db, crear_modelo, existencias, ubicacion_local):
    m = crear_modelo()
    existencias(m["id"], {"4": (3, 1)})
    _venta_previa(db, m["id"], ubicacion_local, "NEGRO", talla=Decimal("5"))
    assert _asignar(db, m["id"], ubicacion_local) == ("NEGRO", MotivoAsignacion.INICIO_MAS)


def test_inicio_por_el_que_tiene_mas(db, crear_modelo, existencias, ubicacion_local):
    m = crear_modelo()
    existencias(m["id"], {"4": (1, 3)})
    assert _asignar(db, m["id"], ubicacion_local) == ("VERDE", MotivoAsignacion.INICIO_MAS)


def test_volado_en_empate(db, crear_modelo, existencias, ubicacion_local):
    m = crear_modelo()
    existencias(m["id"], {"4": (2, 2)})
    assert _asignar(db, m["id"], ubicacion_local, volado=lambda: "VERDE") == ("VERDE", MotivoAsignacion.VOLADO)
    assert _asignar(db, m["id"], ubicacion_local, volado=lambda: "NEGRO") == ("NEGRO", MotivoAsignacion.VOLADO)


def test_volado_seguro_da_un_socio():
    from app.services.asignacion import volado_seguro

    assert {volado_seguro() for _ in range(200)} == {"NEGRO", "VERDE"}


def test_nadie_tiene_lanza_sin_existencia(db, crear_modelo, existencias, ubicacion_local):
    m = crear_modelo(nombre="Campus Gris")
    existencias(m["id"], {"5": (1, 1)})
    with pytest.raises(SinExistencia) as info:
        asignar_par(db, m["id"], T, ubicacion_local, tirar_volado=_nunca)
    assert isinstance(info.value, ExistenciaNegativa)
    assert str(info.value) == "No hay existencia de Nike Campus Gris talla 4"
    db.rollback()


def test_otra_ubicacion_no_cuenta(db, crear_modelo, existencias, ubicacion_local):
    m = crear_modelo()
    tianguis = Ubicacion(nombre="Tianguis Prueba", tipo=TipoUbicacion.TIANGUIS, activa=True)
    db.add(tianguis)
    db.commit()
    existencias(m["id"], {"4": (1, 3)})
    existencias(m["id"], {"4": (5, 5)}, ubicacion_id=tianguis.id)
    _venta_previa(db, m["id"], tianguis.id, "NEGRO")
    assert _asignar(db, m["id"], ubicacion_local) == ("VERDE", MotivoAsignacion.INICIO_MAS)
