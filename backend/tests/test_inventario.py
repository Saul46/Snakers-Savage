from app.models import TipoUbicacion, Ubicacion

URL = "/api/v1/inventario"
AJUSTES = "/api/v1/inventario/ajustes"
TALLAS = ["2", "2.5", "3", "3.5", "4", "4.5", "5", "5.5", "6", "6.5", "7", "7.5", "8", "8.5", "9"]


def _ajuste(modelo_id, ubicacion_id, talla="4", socio="VERDE", cantidad=1, motivo="Par dañado") -> dict:
    return {"modelo_id": modelo_id, "talla": talla, "socio_clave": socio, "ubicacion_id": ubicacion_id,
            "cantidad_nueva": cantidad, "motivo": motivo}


def test_tabla_inventario_caja_13_12(client, admin_headers, entrada_caja_25):
    filas = client.get(URL, headers=admin_headers).json()
    assert len(filas) == 1
    f = filas[0]
    assert (f["total_negro"], f["total_verde"]) == (13, 12)
    assert list(f["celdas"].keys()) == TALLAS
    assert f["celdas"]["4"] == {"NEGRO": 3, "VERDE": 2}
    assert f["celdas"]["8"] == {"NEGRO": 0, "VERDE": 0}
    assert f["modelo"]["id"] == entrada_caja_25["id"]


def test_filtro_socio_verde(client, admin_headers, entrada_caja_25):
    f = client.get(f"{URL}?socio=VERDE", headers=admin_headers).json()[0]
    assert (f["total_negro"], f["total_verde"]) == (0, 12)
    assert f["celdas"]["4"] == {"NEGRO": 0, "VERDE": 2}


def test_filtro_socio_invalido_422(client, admin_headers):
    assert client.get(f"{URL}?socio=AZUL", headers=admin_headers).status_code == 422


def test_filtro_ubicacion(client, admin_headers, entrada_caja_25, ubicacion_local, db):
    tianguis = Ubicacion(nombre="Tianguis Prueba", tipo=TipoUbicacion.TIANGUIS, activa=True)
    db.add(tianguis)
    db.commit()
    assert client.get(f"{URL}?ubicacion_id={tianguis.id}", headers=admin_headers).json() == []
    assert len(client.get(f"{URL}?ubicacion_id={ubicacion_local}", headers=admin_headers).json()) == 1


def test_solo_con_existencia(client, admin_headers, entrada_caja_25, crear_modelo):
    vacio = crear_modelo(marca="Adidas", nombre="Campus Gris")
    assert len(client.get(URL, headers=admin_headers).json()) == 1
    filas = client.get(f"{URL}?solo_con_existencia=false", headers=admin_headers).json()
    assert [f["modelo"]["marca"] for f in filas] == ["Adidas", "Nike"]
    sin = next(f for f in filas if f["modelo"]["id"] == vacio["id"])
    assert (sin["total_negro"], sin["total_verde"]) == (0, 0)


def test_busqueda_q(client, admin_headers, entrada_caja_25):
    assert len(client.get(f"{URL}?q=cushlon", headers=admin_headers).json()) == 1
    assert client.get(f"{URL}?q=jordan", headers=admin_headers).json() == []


def test_ajuste_y_bitacora(client, admin_headers, entrada_caja_25, ubicacion_local):
    r = client.post(AJUSTES, headers=admin_headers, json=_ajuste(entrada_caja_25["id"], ubicacion_local))
    assert r.status_code == 200, r.text
    assert r.json() == {"antes": 2, "despues": 1}
    f = client.get(URL, headers=admin_headers).json()[0]
    assert f["celdas"]["4"] == {"NEGRO": 3, "VERDE": 1} and f["total_verde"] == 11
    b = client.get("/api/v1/bitacora?accion=AJUSTE_INVENTARIO", headers=admin_headers).json()[0]
    assert b["accion"] == "AJUSTE_INVENTARIO"
    assert b["detalle"]["motivo"] == "Par dañado"
    assert (b["detalle"]["antes"], b["detalle"]["despues"]) == (2, 1)
    assert b["detalle"]["talla"] == "4" and b["detalle"]["socio"] == "VERDE"
    assert b["usuario"]["nombre"] == "Administrador"


def test_ajuste_crea_existencia_si_no_habia(client, admin_headers, entrada_caja_25, ubicacion_local):
    r = client.post(AJUSTES, headers=admin_headers,
                    json=_ajuste(entrada_caja_25["id"], ubicacion_local, talla="7", socio="NEGRO", cantidad=2))
    assert r.json() == {"antes": 0, "despues": 2}


def test_ajuste_negativo_422(client, admin_headers, entrada_caja_25, ubicacion_local):
    r = client.post(AJUSTES, headers=admin_headers, json=_ajuste(entrada_caja_25["id"], ubicacion_local, cantidad=-1))
    assert r.status_code == 422


def test_ajuste_igual_400(client, admin_headers, entrada_caja_25, ubicacion_local):
    r = client.post(AJUSTES, headers=admin_headers, json=_ajuste(entrada_caja_25["id"], ubicacion_local, cantidad=2))
    assert r.status_code == 400
    assert r.json()["detail"] == "La cantidad nueva es igual a la actual"


def test_ajuste_sin_motivo_422(client, admin_headers, entrada_caja_25, ubicacion_local):
    r = client.post(AJUSTES, headers=admin_headers, json=_ajuste(entrada_caja_25["id"], ubicacion_local, motivo="  "))
    assert r.status_code == 422


def test_ajuste_modelo_o_ubicacion_inexistente_404(client, admin_headers, entrada_caja_25, ubicacion_local):
    assert client.post(AJUSTES, headers=admin_headers, json=_ajuste(9999, ubicacion_local)).status_code == 404
    assert client.post(AJUSTES, headers=admin_headers, json=_ajuste(entrada_caja_25["id"], 9999)).status_code == 404


def test_vendedor_no_ve_inventario_ni_ajusta_403(client, vendedor_headers, entrada_caja_25, ubicacion_local):
    assert client.get(URL, headers=vendedor_headers).status_code == 403
    assert client.post(AJUSTES, headers=vendedor_headers,
                       json=_ajuste(entrada_caja_25["id"], ubicacion_local)).status_code == 403
    assert client.get("/api/v1/bitacora", headers=vendedor_headers).status_code == 403


def test_sumar_existencia_resta_y_no_baja_de_cero(db, entrada_caja_25, ubicacion_local):
    from decimal import Decimal

    import pytest

    from app.models import Socio
    from app.services.inventario import ExistenciaNegativa, sumar_existencia

    verde = db.query(Socio).filter_by(clave="VERDE").one().id
    assert sumar_existencia(db, entrada_caja_25["id"], Decimal("4"), verde, ubicacion_local, -2) == 0
    with pytest.raises(ExistenciaNegativa):
        sumar_existencia(db, entrada_caja_25["id"], Decimal("4"), verde, ubicacion_local, -1)
    with pytest.raises(ExistenciaNegativa):
        sumar_existencia(db, entrada_caja_25["id"], Decimal("8"), verde, ubicacion_local, -1)
    db.rollback()


def test_sumar_existencia_fk_invalida_no_es_negativa(db, ubicacion_local):
    from decimal import Decimal

    import pytest
    from sqlalchemy.exc import IntegrityError

    from app.models import Socio
    from app.services.inventario import ExistenciaNegativa, sumar_existencia

    negro = db.query(Socio).filter_by(clave="NEGRO").one().id
    with pytest.raises(IntegrityError) as info:
        sumar_existencia(db, 9999, Decimal("4"), negro, ubicacion_local, 1)
    assert not isinstance(info.value, ExistenciaNegativa)
    db.rollback()


def test_existencia_negativa_es_409(client):
    from app.main import app
    from app.services.inventario import ExistenciaNegativa

    ruta = "/api/v1/_prueba_existencia_negativa"

    def _falla():
        raise ExistenciaNegativa("La existencia no puede quedar en negativo")

    app.add_api_route(ruta, _falla)
    try:
        r = client.get(ruta)
    finally:
        app.router.routes = [x for x in app.router.routes if getattr(x, "path", None) != ruta]
    assert r.status_code == 409
    assert r.json()["detail"] == "Ya no hay existencia suficiente de ese par"
