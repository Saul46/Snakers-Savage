"""Cambios de pares: el cliente regresa un par vendido y se lleva otro (otra talla u otro modelo)."""
from decimal import Decimal

from tests.conftest import VENDEDOR_PASSWORD, login
from tests.test_eventos import PROHIBIDAS, _celda, _evento_armado, _llaves, _vendedor_de

VENTAS = "/api/v1/ventas"


def _vender(client, headers, modelo_id, talla="4", **extra):
    cuerpo = {"metodo_pago": "EFECTIVO", "renglones": [{"modelo_id": modelo_id, "talla": talla}], **extra}
    r = client.post(VENTAS, headers=headers, json=cuerpo)
    assert r.status_code == 200, r.text
    return r.json()


def _renglon_id(client, admin_headers, venta_id):
    return client.get(f"{VENTAS}/{venta_id}", headers=admin_headers).json()["renglones"][0]["id"]


def _cambiar(client, headers, venta_id, renglon_id, modelo_id, talla, **extra):
    cuerpo = {"modelo_id": modelo_id, "talla": talla, "motivo": "no le quedó", **extra}
    return client.post(f"{VENTAS}/{venta_id}/renglones/{renglon_id}/cambio", headers=headers, json=cuerpo)


def _socios_hoy(client, admin_headers):
    datos = client.get("/api/v1/reportes/socios?periodo=dia", headers=admin_headers).json()["socios"]
    return {s["clave"]: (s["pares"], s["bruto"]) for s in datos}


def test_cambio_de_talla_regresa_el_par_y_saca_el_nuevo(client, admin_headers, crear_modelo, existencias,
                                                        ubicacion_local):
    m = crear_modelo(precio_local="1299.00")
    existencias(m["id"], {"4": (1, 0), "5": (1, 0)})
    v = _vender(client, admin_headers, m["id"], "4")
    r = _cambiar(client, admin_headers, v["id"], v["renglones"][0]["id"], m["id"], "5")
    assert r.status_code == 200, r.text
    assert r.json()["diferencia"] == "0.00" and r.json()["venta_diferencia_id"] is None

    assert _celda(client, admin_headers, ubicacion_local, m["id"], "4") == {"NEGRO": 1, "VERDE": 0}
    assert _celda(client, admin_headers, ubicacion_local, m["id"], "5") == {"NEGRO": 0, "VERDE": 0}
    venta = client.get(f"{VENTAS}/{v['id']}", headers=admin_headers).json()
    renglon = venta["renglones"][0]
    assert (renglon["talla"], renglon["socio"]["clave"], renglon["precio"]) == ("5", "NEGRO", "1299.00")
    assert renglon["cambiado"] is True and venta["total"] == "1299.00"

    b = client.get("/api/v1/bitacora?accion=CAMBIO_PAR", headers=admin_headers).json()
    assert b[0]["detalle"]["sale"]["talla"] == "4" and b[0]["detalle"]["entra"]["talla"] == "5"
    assert b[0]["detalle"]["motivo"] == "no le quedó"


def test_cambio_a_un_par_del_otro_socio_le_pasa_el_dinero(client, admin_headers, crear_modelo, existencias):
    m = crear_modelo(precio_local="1299.00")
    existencias(m["id"], {"4": (1, 0), "5": (0, 1)})
    v = _vender(client, admin_headers, m["id"], "4")
    assert _socios_hoy(client, admin_headers)["NEGRO"] == (1, "1299.00")
    assert _cambiar(client, admin_headers, v["id"], v["renglones"][0]["id"], m["id"], "5").status_code == 200
    hoy = _socios_hoy(client, admin_headers)
    assert hoy["NEGRO"] == (0, "0.00") and hoy["VERDE"] == (1, "1299.00")


def test_modelo_mas_caro_cobra_la_diferencia(client, admin_headers, crear_modelo, existencias, ubicacion_local):
    barato = crear_modelo(marca="Adidas", nombre="Campus", precio_local="1000.00")
    caro = crear_modelo(marca="Nike", nombre="Dunk", precio_local="1500.00")
    existencias(barato["id"], {"4": (1, 0)})
    existencias(caro["id"], {"4": (0, 1)})
    v = _vender(client, admin_headers, barato["id"])
    rid = v["renglones"][0]["id"]

    sin_pago = _cambiar(client, admin_headers, v["id"], rid, caro["id"], "4")
    assert sin_pago.status_code == 422
    assert sin_pago.json()["detail"] == "Elige cómo se paga la diferencia de $500.00"
    assert _celda(client, admin_headers, ubicacion_local, barato["id"], "4") == {"NEGRO": 0, "VERDE": 0}

    r = _cambiar(client, admin_headers, v["id"], rid, caro["id"], "4", metodo_pago="EFECTIVO")
    assert r.status_code == 200, r.text
    assert r.json()["diferencia"] == "500.00"
    dif = client.get(f"{VENTAS}/{r.json()['venta_diferencia_id']}", headers=admin_headers).json()
    assert dif["total"] == "500.00" and dif["renglones"][0]["diferencia_cambio"] is True

    assert _socios_hoy(client, admin_headers) == {"NEGRO": (0, "0.00"), "VERDE": (1, "1500.00")}
    caja = client.get("/api/v1/cortes/hoy", headers=admin_headers).json()
    assert caja["pares"] == 1 and caja["efectivo_esperado"] == "1500.00"


def test_diferencia_con_tarjeta_lleva_comision(client, admin_headers, crear_modelo, existencias):
    barato = crear_modelo(marca="Adidas", nombre="Campus", precio_local="1000.00")
    caro = crear_modelo(marca="Nike", nombre="Dunk", precio_local="1500.00")
    existencias(barato["id"], {"4": (1, 0)})
    existencias(caro["id"], {"4": (1, 0)})
    v = _vender(client, admin_headers, barato["id"])
    r = _cambiar(client, admin_headers, v["id"], v["renglones"][0]["id"], caro["id"], "4",
                 metodo_pago="TARJETA", modalidad_tarjeta="regular")
    assert r.status_code == 200, r.text
    dif = client.get(f"{VENTAS}/{r.json()['venta_diferencia_id']}", headers=admin_headers).json()
    assert Decimal(dif["comision_total"]) > 0 and dif["metodo_pago"] == "TARJETA"


def test_modelo_mas_barato_no_devuelve_dinero(client, admin_headers, crear_modelo, existencias):
    caro = crear_modelo(marca="Nike", nombre="Dunk", precio_local="1500.00")
    barato = crear_modelo(marca="Adidas", nombre="Campus", precio_local="1000.00")
    existencias(caro["id"], {"4": (1, 0)})
    existencias(barato["id"], {"4": (1, 0)})
    v = _vender(client, admin_headers, caro["id"])
    r = _cambiar(client, admin_headers, v["id"], v["renglones"][0]["id"], barato["id"], "4")
    assert r.status_code == 200 and r.json()["diferencia"] == "0.00"
    assert client.get(f"{VENTAS}/{v['id']}", headers=admin_headers).json()["renglones"][0]["precio"] == "1500.00"


def test_sin_existencia_del_par_nuevo_409_y_no_mueve_nada(client, admin_headers, crear_modelo, existencias,
                                                          ubicacion_local):
    m = crear_modelo()
    existencias(m["id"], {"4": (1, 0)})
    v = _vender(client, admin_headers, m["id"])
    r = _cambiar(client, admin_headers, v["id"], v["renglones"][0]["id"], m["id"], "5")
    assert r.status_code == 409
    assert _celda(client, admin_headers, ubicacion_local, m["id"], "4") == {"NEGRO": 0, "VERDE": 0}
    assert client.get(f"{VENTAS}/{v['id']}", headers=admin_headers).json()["renglones"][0]["talla"] == "4"


def test_cancelar_la_venta_cancela_su_diferencia_y_regresa_el_par_nuevo(client, admin_headers, crear_modelo,
                                                                         existencias, ubicacion_local):
    barato = crear_modelo(marca="Adidas", nombre="Campus", precio_local="1000.00")
    caro = crear_modelo(marca="Nike", nombre="Dunk", precio_local="1500.00")
    existencias(barato["id"], {"4": (1, 0)})
    existencias(caro["id"], {"4": (0, 1)})
    v = _vender(client, admin_headers, barato["id"])
    r = _cambiar(client, admin_headers, v["id"], v["renglones"][0]["id"], caro["id"], "4", metodo_pago="EFECTIVO")
    dif_id = r.json()["venta_diferencia_id"]

    sola = client.post(f"{VENTAS}/{dif_id}/cancelar", headers=admin_headers, json={"motivo": "error"})
    assert sola.status_code == 409
    assert sola.json()["detail"] == "Es la diferencia de un cambio: cancela la venta original"

    cancelada = client.post(f"{VENTAS}/{v['id']}/cancelar", headers=admin_headers, json={"motivo": "devolución"})
    assert cancelada.status_code == 200
    assert client.get(f"{VENTAS}/{dif_id}", headers=admin_headers).json()["estado"] == "CANCELADA"
    assert _celda(client, admin_headers, ubicacion_local, barato["id"], "4") == {"NEGRO": 1, "VERDE": 0}
    assert _celda(client, admin_headers, ubicacion_local, caro["id"], "4") == {"NEGRO": 0, "VERDE": 1}
    assert _socios_hoy(client, admin_headers) == {"NEGRO": (0, "0.00"), "VERDE": (0, "0.00")}


def test_no_se_cambia_una_venta_cancelada_ni_una_diferencia(client, admin_headers, crear_modelo, existencias):
    barato = crear_modelo(marca="Adidas", nombre="Campus", precio_local="1000.00")
    caro = crear_modelo(marca="Nike", nombre="Dunk", precio_local="1500.00")
    existencias(barato["id"], {"4": (2, 0)})
    existencias(caro["id"], {"4": (2, 0)})
    v = _vender(client, admin_headers, barato["id"])
    r = _cambiar(client, admin_headers, v["id"], v["renglones"][0]["id"], caro["id"], "4", metodo_pago="EFECTIVO")
    dif = client.get(f"{VENTAS}/{r.json()['venta_diferencia_id']}", headers=admin_headers).json()
    r2 = _cambiar(client, admin_headers, dif["id"], dif["renglones"][0]["id"], barato["id"], "4")
    assert r2.status_code == 422 and r2.json()["detail"] == "Ese renglón es la diferencia de un cambio"

    otra = _vender(client, admin_headers, barato["id"])
    client.post(f"{VENTAS}/{otra['id']}/cancelar", headers=admin_headers, json={"motivo": "error"})
    r3 = _cambiar(client, admin_headers, otra["id"], otra["renglones"][0]["id"], caro["id"], "4")
    assert r3.status_code == 409 and r3.json()["detail"] == "La venta está cancelada"
    r4 = _cambiar(client, admin_headers, v["id"], 999999, caro["id"], "4")
    assert r4.status_code == 404


def test_vendedor_hace_cambios_sin_ver_socios(client, admin_headers, crear_modelo, existencias, crear_vendedor):
    m = crear_modelo(marca="Nike", nombre="Dunk Panda")
    otro = crear_modelo(marca="Adidas", nombre="Samba")
    existencias(m["id"], {"4": (1, 0), "5": (0, 1)})
    existencias(otro["id"], {"4": (1, 0)})
    crear_vendedor()
    h = login(client, "vendedor_test", VENDEDOR_PASSWORD)
    v = _vender(client, h, m["id"], "4")
    _vender(client, h, otro["id"], "4")

    lista = client.get(f"{VENTAS}/cambiables?q=panda", headers=h)
    assert lista.status_code == 200
    assert [x["id"] for x in lista.json()] == [v["id"]]
    assert not _llaves(lista.json()) & PROHIBIDAS
    rid = lista.json()[0]["renglones"][0]["id"]

    r = _cambiar(client, h, v["id"], rid, m["id"], "5")
    assert r.status_code == 200, r.text
    assert not _llaves(r.json()) & PROHIBIDAS


def test_vendedor_de_tianguis_no_cambia_ventas_de_otro_lugar(client, admin_headers, crear_modelo, existencias,
                                                             crear_tianguis, crear_evento):
    m, tid, ev = _evento_armado(client, admin_headers, crear_modelo, existencias, crear_tianguis, crear_evento,
                                local=(6, 3), llevar=(5, 3))
    del_local = _vender(client, admin_headers, m["id"])  # el socio vende en el Local
    h = _vendedor_de(client, admin_headers, tid)
    assert del_local["id"] not in [x["id"] for x in client.get(f"{VENTAS}/cambiables", headers=h).json()]
    r = _cambiar(client, h, del_local["id"], del_local["renglones"][0]["id"], m["id"], "4")
    assert r.status_code == 403 and r.json()["detail"] == "Esa venta no es de tu lugar"


def test_cambio_en_el_tianguis_usa_el_inventario_del_evento(client, admin_headers, crear_modelo, existencias,
                                                           crear_tianguis, crear_evento):
    m, tid, ev = _evento_armado(client, admin_headers, crear_modelo, existencias, crear_tianguis, crear_evento,
                                local=(5, 3), llevar=(5, 3))
    h = _vendedor_de(client, admin_headers, tid)
    v = _vender(client, h, m["id"])
    lugar = ev["ubicacion"]["id"]
    antes = _celda(client, admin_headers, lugar, m["id"], "4")
    rid = client.get(f"{VENTAS}/cambiables", headers=h).json()[0]["renglones"][0]["id"]
    r = _cambiar(client, h, v["id"], rid, m["id"], "4")  # mismo modelo y talla: un par con defecto
    assert r.status_code == 200, r.text
    assert sum(_celda(client, admin_headers, lugar, m["id"], "4").values()) == sum(antes.values())


def test_cambio_de_talla_en_promocion_no_cobra_diferencia(client, admin_headers, crear_modelo, existencias):
    """La diferencia compara precios de lista: el descuento de la promoción se conserva."""
    m = crear_modelo(precio_local="1299.00")
    existencias(m["id"], {"4": (2, 0), "5": (1, 0)})
    r = client.post(VENTAS, headers=admin_headers, json={
        "metodo_pago": "EFECTIVO", "total_promocion": "1000.00",
        "renglones": [{"modelo_id": m["id"], "talla": "4"}, {"modelo_id": m["id"], "talla": "4"}],
    })
    v = r.json()
    cambio = _cambiar(client, admin_headers, v["id"], v["renglones"][0]["id"], m["id"], "5")
    assert cambio.status_code == 200, cambio.text
    assert cambio.json()["diferencia"] == "0.00"


# --- El resumen del evento cuenta los pares que de verdad salieron del evento -------------------------------------

def _resumen(client, admin_headers, evento_id):
    return client.get(f"/api/v1/eventos/{evento_id}/resumen", headers=admin_headers).json()["por_socio"]


def _cuadra(por_socio):
    for clave, s in por_socio.items():
        entra = s["llevados"] + s["entraron_por_cambio"]
        sale = s["vendidos"] + s["salieron_por_cambio"] + s["regresados"] + s["en_evento"]
        assert entra == sale, (clave, s)


def test_venta_de_tianguis_cambiada_en_el_local_no_descuadra_el_evento(
    client, admin_headers, crear_modelo, existencias, crear_tianguis, crear_evento
):
    m, tid, ev = _evento_armado(client, admin_headers, crear_modelo, existencias, crear_tianguis, crear_evento,
                                local=(0, 1), llevar=(0, 1))
    otro = crear_modelo(marca="Adidas", nombre="Samba", precio_local="400.00")
    existencias(otro["id"], {"4": (1, 0)})
    h = _vendedor_de(client, admin_headers, tid)
    v = _vender(client, h, m["id"])  # el par de Verde sale del evento
    rid = _renglon_id(client, admin_headers, v["id"])
    r = _cambiar(client, admin_headers, v["id"], rid, otro["id"], "4")  # el cliente vuelve al Local
    assert r.status_code == 200, r.text

    por_socio = _resumen(client, admin_headers, ev["id"])
    _cuadra(por_socio)
    assert (por_socio["VERDE"]["vendidos"], por_socio["NEGRO"]["vendidos"]) == (1, 0)
    assert por_socio["NEGRO"]["entraron_por_cambio"] == por_socio["NEGRO"]["salieron_por_cambio"] == 0
    # El dinero sí es de quien vendió el par que se llevó el cliente
    assert (por_socio["NEGRO"]["bruto"], por_socio["VERDE"]["bruto"]) == ("500.00", "0.00")

    hoy = client.get("/api/v1/cortes/hoy", headers=admin_headers).json()["fecha"]
    rep = client.get(f"/api/v1/reportes/tianguis?desde={hoy}&hasta={hoy}", headers=admin_headers).json()
    assert [x["modelo"]["id"] for x in rep["modelos"]] == [m["id"]]  # el modelo que salió del tianguis
    assert rep["tianguis"][0]["pares"] == 1


def test_venta_del_local_cambiada_en_el_evento_entra_y_sale_del_evento(
    client, admin_headers, crear_modelo, existencias, crear_tianguis, crear_evento
):
    m, tid, ev = _evento_armado(client, admin_headers, crear_modelo, existencias, crear_tianguis, crear_evento,
                                local=(1, 1), llevar=(0, 1))
    v = _vender(client, admin_headers, m["id"])  # en el Local: el par de Negro
    r = _cambiar(client, admin_headers, v["id"], v["renglones"][0]["id"], m["id"], "4", evento_id=ev["id"])
    assert r.status_code == 200, r.text

    por_socio = _resumen(client, admin_headers, ev["id"])
    _cuadra(por_socio)
    assert por_socio["NEGRO"]["entraron_por_cambio"] == 1 and por_socio["NEGRO"]["en_evento"] == 1
    assert por_socio["VERDE"]["salieron_por_cambio"] == 1 and por_socio["VERDE"]["en_evento"] == 0
    assert por_socio["NEGRO"]["vendidos"] == por_socio["VERDE"]["vendidos"] == 0


def test_cambio_dentro_del_mismo_evento_cuadra(client, admin_headers, crear_modelo, existencias, crear_tianguis,
                                              crear_evento):
    m, tid, ev = _evento_armado(client, admin_headers, crear_modelo, existencias, crear_tianguis, crear_evento,
                                local=(2, 1), llevar=(2, 1))
    h = _vendedor_de(client, admin_headers, tid)
    v = _vender(client, h, m["id"])  # empieza el que tiene más: Negro
    rid = client.get(f"{VENTAS}/cambiables", headers=h).json()[0]["renglones"][0]["id"]
    assert _cambiar(client, h, v["id"], rid, m["id"], "4").status_code == 200  # alterna: sale el de Verde

    por_socio = _resumen(client, admin_headers, ev["id"])
    _cuadra(por_socio)
    assert por_socio["NEGRO"]["vendidos"] == 1 and por_socio["NEGRO"]["entraron_por_cambio"] == 1
    assert por_socio["VERDE"]["salieron_por_cambio"] == 1

    cerrado = client.post(f"/api/v1/eventos/{ev['id']}/cerrar", headers=admin_headers)
    assert cerrado.status_code == 200, cerrado.text
    _cuadra(_resumen(client, admin_headers, ev["id"]))


def test_cambiables_filtra_por_fecha(client, admin_headers, crear_modelo, existencias, db):
    from datetime import datetime, timedelta

    from sqlalchemy import text

    m = crear_modelo()
    existencias(m["id"], {"4": (3, 0)})
    vieja = _vender(client, admin_headers, m["id"])
    antier = _vender(client, admin_headers, m["id"])
    hoy_v = _vender(client, admin_headers, m["id"])
    hoy = datetime.fromisoformat(client.get("/api/v1/cortes/hoy", headers=admin_headers).json()["fecha"])
    for venta, dias in ((vieja, 45), (antier, 2)):
        db.execute(text("UPDATE ventas SET fecha = :f WHERE id = :i"),
                   {"f": hoy - timedelta(days=dias) + timedelta(hours=12), "i": venta["id"]})
    db.commit()

    def ids(params=""):
        r = client.get(f"{VENTAS}/cambiables{params}", headers=admin_headers)
        assert r.status_code == 200, r.text
        return [v["id"] for v in r.json()]

    assert ids() == [hoy_v["id"], antier["id"]]  # sin fecha: los últimos 30 días
    assert ids(f"?fecha={(hoy - timedelta(days=2)).date()}") == [antier["id"]]
    assert ids(f"?fecha={(hoy - timedelta(days=45)).date()}") == [vieja["id"]]  # con fecha, cualquier día
    assert ids(f"?fecha={(hoy - timedelta(days=1)).date()}") == []
    futura = client.get(f"{VENTAS}/cambiables?fecha={(hoy + timedelta(days=1)).date()}", headers=admin_headers)
    assert futura.status_code == 422 and futura.json()["detail"] == "La fecha no puede ser futura"
