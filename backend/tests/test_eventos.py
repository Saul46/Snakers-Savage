from sqlalchemy import text

EVENTOS = "/api/v1/eventos"


def _celda(client, headers, ubicacion_id, modelo_id, talla):
    filas = client.get(f"/api/v1/inventario?ubicacion_id={ubicacion_id}&solo_con_existencia=false",
                       headers=headers).json()
    fila = next(f for f in filas if f["modelo"]["id"] == modelo_id)
    return fila["celdas"][talla]


def _traspasar(client, headers, evento_id, renglones):
    return client.post(f"{EVENTOS}/{evento_id}/traspasos", headers=headers, json={"renglones": renglones})


def test_agregar_pares_al_evento_no_toca_el_local(client, admin_headers, crear_modelo, existencias, crear_tianguis,
                                                  crear_evento, ubicacion_local):
    """Lo que va al evento es mercancía nueva: entra al evento y el Local se queda como estaba."""
    m = crear_modelo()
    existencias(m["id"], {"4": (5, 4)})
    ev = crear_evento(crear_tianguis())
    r = _traspasar(client, admin_headers, ev["id"], [{"modelo_id": m["id"], "talla": "4", "negro": 3, "verde": 2}])
    assert r.status_code == 200, r.text
    t = r.json()
    assert t["total_pares"] == 5 and t["evento_id"] == ev["id"]
    assert {(d["socio"]["clave"], d["cantidad"]) for d in t["detalle"]} == {("NEGRO", 3), ("VERDE", 2)}
    assert _celda(client, admin_headers, ubicacion_local, m["id"], "4") == {"NEGRO": 5, "VERDE": 4}
    assert _celda(client, admin_headers, ev["ubicacion"]["id"], m["id"], "4") == {"NEGRO": 3, "VERDE": 2}
    assert client.get(f"{EVENTOS}/{ev['id']}", headers=admin_headers).json()["pares_en_evento"] == 5


def test_agregar_pares_que_no_hay_en_el_local(client, admin_headers, crear_modelo, crear_tianguis, crear_evento,
                                              ubicacion_local):
    """Un modelo que nunca ha estado en el Local se puede llevar; lo que sobra entra al Local al cerrar."""
    m = crear_modelo()
    ev = crear_evento(crear_tianguis())
    r = _traspasar(client, admin_headers, ev["id"], [{"modelo_id": m["id"], "talla": "7", "negro": 2, "verde": 1}])
    assert r.status_code == 200, r.text
    assert _celda(client, admin_headers, ubicacion_local, m["id"], "7") == {"NEGRO": 0, "VERDE": 0}
    cierre = client.post(f"{EVENTOS}/{ev['id']}/cerrar", headers=admin_headers)
    assert cierre.json()["regresados"] == {"NEGRO": 2, "VERDE": 1}
    assert _celda(client, admin_headers, ubicacion_local, m["id"], "7") == {"NEGRO": 2, "VERDE": 1}


def test_agregar_pares_es_todo_o_nada(client, admin_headers, crear_modelo, crear_tianguis, crear_evento):
    m = crear_modelo()
    apagado = crear_modelo(marca="Vans", nombre="Old Skool")
    client.post(f"/api/v1/modelos/{apagado['id']}/desactivar", headers=admin_headers)
    ev = crear_evento(crear_tianguis())
    bueno = {"modelo_id": m["id"], "talla": "4", "negro": 2, "verde": 0}
    for malo, codigo in ((apagado["id"], 422), (99999, 404)):
        r = _traspasar(client, admin_headers, ev["id"], [bueno, {**bueno, "modelo_id": malo}])
        assert r.status_code == codigo, r.text
    assert client.get(f"{EVENTOS}/{ev['id']}/traspasos", headers=admin_headers).json() == []
    assert client.get(f"{EVENTOS}/{ev['id']}", headers=admin_headers).json()["pares_en_evento"] == 0


def test_traspaso_a_evento_cerrado_409(client, admin_headers, crear_modelo, existencias, crear_tianguis,
                                       crear_evento, db):
    m = crear_modelo()
    existencias(m["id"], {"4": (5, 0)})
    ev = crear_evento(crear_tianguis())
    db.execute(text("UPDATE eventos_tianguis SET estado = 'CERRADO'"))
    db.commit()
    r = _traspasar(client, admin_headers, ev["id"], [{"modelo_id": m["id"], "talla": "4", "negro": 1, "verde": 0}])
    assert r.status_code == 409 and r.json()["detail"] == "El evento ya está cerrado"


def test_traspaso_renglones_invalidos(client, admin_headers, crear_modelo, crear_tianguis, crear_evento):
    m = crear_modelo()
    ev = crear_evento(crear_tianguis())
    cero = _traspasar(client, admin_headers, ev["id"], [{"modelo_id": m["id"], "talla": "4", "negro": 0, "verde": 0}])
    assert cero.status_code == 422 and isinstance(cero.json()["detail"], str)
    rep = _traspasar(client, admin_headers, ev["id"], [
        {"modelo_id": m["id"], "talla": "4", "negro": 1, "verde": 0},
        {"modelo_id": m["id"], "talla": "4", "negro": 0, "verde": 1},
    ])
    assert rep.status_code == 422
    assert _traspasar(client, admin_headers, ev["id"], []).status_code == 422
    assert _traspasar(client, admin_headers, 999, [{"modelo_id": m["id"], "talla": "4", "negro": 1,
                                                     "verde": 0}]).status_code == 404


def test_dos_traspasos_se_suman_e_inventario_del_evento(client, admin_headers, crear_modelo, existencias,
                                                       crear_tianguis, crear_evento):
    m = crear_modelo()
    existencias(m["id"], {"4": (5, 5), "6": (1, 1)})
    ev = crear_evento(crear_tianguis())
    _traspasar(client, admin_headers, ev["id"], [{"modelo_id": m["id"], "talla": "4", "negro": 1, "verde": 1}])
    _traspasar(client, admin_headers, ev["id"], [
        {"modelo_id": m["id"], "talla": "4", "negro": 2, "verde": 0},
        {"modelo_id": m["id"], "talla": "6", "negro": 0, "verde": 1},
    ])
    inv = client.get(f"{EVENTOS}/{ev['id']}/inventario", headers=admin_headers).json()
    assert len(inv) == 1
    assert inv[0]["celdas"]["4"] == {"NEGRO": 3, "VERDE": 1} and inv[0]["celdas"]["6"] == {"NEGRO": 0, "VERDE": 1}
    assert (inv[0]["total_negro"], inv[0]["total_verde"]) == (3, 2)
    lista = client.get(f"{EVENTOS}/{ev['id']}/traspasos", headers=admin_headers).json()
    assert [t["total_pares"] for t in lista] == [3, 2]


def test_traspasos_vendedor_403(client, vendedor_headers):
    assert client.post(f"{EVENTOS}/1/traspasos", headers=vendedor_headers, json={"renglones": []}).status_code == 403
    assert client.get(f"{EVENTOS}/1/inventario", headers=vendedor_headers).status_code == 403


# --- Vender en el evento y cerrarlo ------------------------------------------------------------------------------

from concurrent.futures import ThreadPoolExecutor  # noqa: E402
from threading import Barrier  # noqa: E402

from tests.conftest import VENDEDOR_PASSWORD, login  # noqa: E402

VENTAS = "/api/v1/ventas"
PROHIBIDAS = {"socio", "comision", "comision_total", "neto", "motivo"}


def _llaves(obj) -> set[str]:
    if isinstance(obj, dict):
        return set(obj) | set().union(*(_llaves(v) for v in obj.values()))
    if isinstance(obj, list):
        return set().union(*(_llaves(v) for v in obj)) if obj else set()
    return set()


def _vendedor_de(client, admin_headers, tianguis_id, username="vende_tianguis"):
    r = client.post("/api/v1/auth/users", headers=admin_headers, json={
        "username": username, "nombre": "Vendedor Tianguis", "password": VENDEDOR_PASSWORD,
        "rol": "VENDEDOR", "ubicacion_id": tianguis_id})
    assert r.status_code == 200, r.text
    return login(client, username, VENDEDOR_PASSWORD)


def _evento_armado(client, admin_headers, crear_modelo, existencias, crear_tianguis, crear_evento,
                   local=(0, 0), llevar=(5, 3), precio="500.00", nombre="Tianguis Ecatepec"):
    m = crear_modelo(precio_local="1299.00")
    existencias(m["id"], {"4": local})
    tid = crear_tianguis(nombre)
    ev = crear_evento(tid, precio=precio)
    r = _traspasar(client, admin_headers, ev["id"],
                   [{"modelo_id": m["id"], "talla": "4", "negro": llevar[0], "verde": llevar[1]}])
    assert r.status_code == 200, r.text
    return m, tid, ev


def _par(modelo_id, **extra):
    return {"metodo_pago": "EFECTIVO", "renglones": [{"modelo_id": modelo_id, "talla": "4"}], **extra}


def test_vendedor_tianguis_vende_en_su_evento(client, admin_headers, crear_modelo, existencias, crear_tianguis,
                                             crear_evento, db):
    m, tid, ev = _evento_armado(client, admin_headers, crear_modelo, existencias, crear_tianguis, crear_evento)
    h = _vendedor_de(client, admin_headers, tid)
    lugar = client.get(f"{VENTAS}/lugar", headers=h).json()
    assert lugar == {"ubicacion": ev["ubicacion"],
                     "evento": {"id": ev["id"], "nombre": ev["ubicacion"]["nombre"], "precio": "500.00"}}
    assert client.get(f"{VENTAS}/disponibles?modelo_id={m['id']}", headers=h).json()["4"] == 8
    r = client.post(VENTAS, headers=h, json=_par(m["id"]))
    assert r.status_code == 200, r.text
    assert r.json()["total"] == "500.00" and r.json()["renglones"][0]["precio"] == "500.00"
    assert not (_llaves(r.json()) & PROHIBIDAS)
    venta = client.get(f"{VENTAS}/{r.json()['id']}", headers=admin_headers).json()
    assert venta["ubicacion"]["id"] == ev["ubicacion"]["id"]
    assert venta["renglones"][0]["precio_lista"] == "500.00"
    assert client.get(f"{VENTAS}/disponibles?modelo_id={m['id']}", headers=h).json()["4"] == 7


def test_alternancia_por_evento(client, admin_headers, crear_modelo, existencias, crear_tianguis, crear_evento):
    """En el Local ya alterna; el primer par del evento empieza desde cero: el que tiene más (Negro 5 > Verde 3)."""
    m, tid, ev = _evento_armado(client, admin_headers, crear_modelo, existencias, crear_tianguis, crear_evento,
                                local=(1, 3), llevar=(5, 3))
    local = client.post(VENTAS, headers=admin_headers, json=_par(m["id"])).json()  # en el Local: 1 y 3 → Verde
    assert local["renglones"][0]["motivo"] == "INICIO_MAS"
    h = _vendedor_de(client, admin_headers, tid)
    client.post(VENTAS, headers=h, json=_par(m["id"]))
    renglon = client.get(f"{VENTAS}?ubicacion_id={ev['ubicacion']['id']}", headers=admin_headers).json()[0]
    assert (renglon["renglones"][0]["socio"]["clave"], renglon["renglones"][0]["motivo"]) == ("NEGRO", "INICIO_MAS")


def test_vendedor_sin_evento_abierto_409(client, admin_headers, crear_tianguis, crear_modelo):
    tid = crear_tianguis("Tianguis Neza")
    h = _vendedor_de(client, admin_headers, tid)
    m = crear_modelo()
    esperado = "No hay un tianguis abierto en Tianguis Neza"
    for r in (client.post(VENTAS, headers=h, json=_par(m["id"])),
              client.get(f"{VENTAS}/disponibles?modelo_id={m['id']}", headers=h),
              client.get(f"{VENTAS}/lugar", headers=h)):
        assert r.status_code == 409 and r.json()["detail"] == esperado


def test_socio_vende_en_evento(client, admin_headers, crear_modelo, existencias, crear_tianguis, crear_evento):
    m, tid, ev = _evento_armado(client, admin_headers, crear_modelo, existencias, crear_tianguis, crear_evento,
                                local=(1, 0), llevar=(5, 3))
    lugar = client.get(f"{VENTAS}/lugar?evento_id={ev['id']}", headers=admin_headers).json()
    assert lugar["evento"]["id"] == ev["id"]
    assert client.get(f"{VENTAS}/lugar", headers=admin_headers).json()["evento"] is None
    assert client.get(f"{VENTAS}/disponibles?modelo_id={m['id']}&evento_id={ev['id']}",
                      headers=admin_headers).json()["4"] == 8
    r = client.post(VENTAS, headers=admin_headers, json=_par(m["id"], evento_id=ev["id"]))
    assert r.status_code == 200 and r.json()["ubicacion"]["id"] == ev["ubicacion"]["id"]
    assert r.json()["total"] == "500.00"
    sin = client.post(VENTAS, headers=admin_headers, json=_par(m["id"])).json()
    assert sin["ubicacion"]["nombre"] == "Local" and sin["total"] == "1299.00"
    assert client.post(VENTAS, headers=admin_headers, json=_par(m["id"], evento_id=999)).status_code == 404


def test_vendedor_no_puede_elegir_otro_evento(client, admin_headers, crear_modelo, existencias, crear_tianguis,
                                             crear_evento, vendedor_headers):
    m, tid, ev = _evento_armado(client, admin_headers, crear_modelo, existencias, crear_tianguis, crear_evento,
                                local=(1, 0), llevar=(5, 3))
    r = client.post(VENTAS, headers=vendedor_headers, json=_par(m["id"], evento_id=ev["id"]))
    assert r.status_code == 200
    venta = client.get(f"{VENTAS}/{r.json()['id']}", headers=admin_headers).json()
    assert venta["ubicacion"]["nombre"] == "Local"  # el vendedor del Local vende en el Local


def test_cerrar_evento_regresa_al_local(client, admin_headers, crear_modelo, existencias, crear_tianguis,
                                        crear_evento, ubicacion_local, db):
    m, tid, ev = _evento_armado(client, admin_headers, crear_modelo, existencias, crear_tianguis, crear_evento,
                                local=(2, 1), llevar=(5, 3))
    h = _vendedor_de(client, admin_headers, tid)
    v1 = client.post(VENTAS, headers=h, json=_par(m["id"])).json()
    client.post(VENTAS, headers=h, json=_par(m["id"]))
    vendidos = client.get(f"{VENTAS}?ubicacion_id={ev['ubicacion']['id']}", headers=admin_headers).json()
    por_socio = {"NEGRO": 0, "VERDE": 0}
    for v in vendidos:
        por_socio[v["renglones"][0]["socio"]["clave"]] += 1
    r = client.post(f"{EVENTOS}/{ev['id']}/cerrar", headers=admin_headers)
    assert r.status_code == 200, r.text
    regresados = r.json()["regresados"]
    assert regresados == {"NEGRO": 5 - por_socio["NEGRO"], "VERDE": 3 - por_socio["VERDE"]}
    assert r.json()["evento"]["estado"] == "CERRADO" and r.json()["evento"]["cerrado_en"]
    assert r.json()["evento"]["pares_en_evento"] == 0
    assert _celda(client, admin_headers, ubicacion_local, m["id"], "4") == {
        "NEGRO": 2 + regresados["NEGRO"], "VERDE": 1 + regresados["VERDE"]}
    bit = client.get("/api/v1/bitacora?accion=CIERRE_EVENTO", headers=admin_headers).json()
    assert bit[0]["detalle"]["evento_id"] == ev["id"] and bit[0]["detalle"]["regresados"] == regresados
    assert client.post(f"{EVENTOS}/{ev['id']}/cerrar", headers=admin_headers).status_code == 409
    assert client.post(VENTAS, headers=h, json=_par(m["id"])).status_code == 409
    assert client.post(VENTAS, headers=admin_headers, json=_par(m["id"], evento_id=ev["id"])).status_code == 409
    assert _traspasar(client, admin_headers, ev["id"],
                      [{"modelo_id": m["id"], "talla": "4", "negro": 1, "verde": 0}]).status_code == 409
    # Cancelar una venta del evento cerrado: el par regresa al Local, no al evento
    socio = next(v for v in vendidos if v["id"] == v1["id"])["renglones"][0]["socio"]["clave"]
    c = client.post(f"{VENTAS}/{v1['id']}/cancelar", headers=admin_headers, json={"motivo": "devolución"})
    assert c.status_code == 200
    despues = _celda(client, admin_headers, ubicacion_local, m["id"], "4")
    assert despues[socio] == {"NEGRO": 2, "VERDE": 1}[socio] + regresados[socio] + 1
    assert client.get(f"{EVENTOS}/{ev['id']}", headers=admin_headers).json()["pares_en_evento"] == 0


def test_cancelar_en_evento_abierto_regresa_al_evento(client, admin_headers, crear_modelo, existencias,
                                                     crear_tianguis, crear_evento):
    m, tid, ev = _evento_armado(client, admin_headers, crear_modelo, existencias, crear_tianguis, crear_evento)
    v = client.post(VENTAS, headers=admin_headers, json=_par(m["id"], evento_id=ev["id"])).json()
    client.post(f"{VENTAS}/{v['id']}/cancelar", headers=admin_headers, json={"motivo": "error"})
    assert client.get(f"{EVENTOS}/{ev['id']}", headers=admin_headers).json()["pares_en_evento"] == 8


def _a_la_vez(client, headers, barrera, metodo, ruta, cuerpo):
    barrera.wait()
    return client.request(metodo, ruta, headers=headers, json=cuerpo)


def test_cierre_y_venta_al_mismo_tiempo_cuadran(client, admin_headers, crear_modelo, existencias, crear_tianguis,
                                               crear_evento, ubicacion_local):
    """Si la venta entra primero, el par no regresa; si el cierre entra primero, la venta da 409. Nunca los dos."""
    for vuelta in range(3):
        m, tid, ev = _evento_armado(client, admin_headers, crear_modelo, existencias, crear_tianguis, crear_evento,
                                    local=(0, 0), llevar=(2, 2), nombre=f"Tianguis {vuelta}")
        barrera = Barrier(2)
        venta = ("POST", VENTAS, _par(m["id"], evento_id=ev["id"]))
        cierre = ("POST", f"{EVENTOS}/{ev['id']}/cerrar", None)
        with ThreadPoolExecutor(2) as pool:
            fv = pool.submit(_a_la_vez, client, admin_headers, barrera, *venta)
            fc = pool.submit(_a_la_vez, client, admin_headers, barrera, *cierre)
            rv, rc = fv.result(), fc.result()
        assert rc.status_code == 200, rc.text
        regresados = sum(rc.json()["regresados"].values())
        en_local = sum(_celda(client, admin_headers, ubicacion_local, m["id"], "4").values())
        if rv.status_code == 200:
            assert regresados == 3 and en_local == 3
        else:
            assert rv.status_code == 409 and regresados == 4 and en_local == 4


def test_cerrar_vendedor_403(client, vendedor_headers):
    assert client.post(f"{EVENTOS}/1/cerrar", headers=vendedor_headers).status_code == 403


MODELOS_VENTA = f"{VENTAS}/modelos"


def _nombres(r):
    assert r.status_code == 200, r.text
    return [m["nombre"] for m in r.json()]


def test_buscador_de_vender_solo_muestra_modelos_del_lugar(client, admin_headers, crear_modelo, existencias,
                                                           crear_tianguis, crear_evento, crear_vendedor):
    llevado, tid, ev = _evento_armado(client, admin_headers, crear_modelo, existencias, crear_tianguis, crear_evento,
                                      local=(0, 0), llevar=(5, 3))  # solo está en el evento
    solo_local = crear_modelo(marca="Adidas", nombre="Campus Gris")
    existencias(solo_local["id"], {"5": (1, 0)})
    sin_pares = crear_modelo(marca="Puma", nombre="Suede Negro")
    apagado = crear_modelo(marca="Vans", nombre="Old Skool")
    existencias(apagado["id"], {"5": (2, 0)})
    client.post(f"/api/v1/modelos/{apagado['id']}/desactivar", headers=admin_headers)

    h_tianguis = _vendedor_de(client, admin_headers, tid)
    assert _nombres(client.get(MODELOS_VENTA, headers=h_tianguis)) == [llevado["nombre"]]
    assert _nombres(client.get(f"{MODELOS_VENTA}?q=campus", headers=h_tianguis)) == []

    crear_vendedor()  # vendedor_test, del Local
    h_local = login(client, "vendedor_test", VENDEDOR_PASSWORD)
    assert _nombres(client.get(MODELOS_VENTA, headers=h_local)) == ["Campus Gris"]
    assert _nombres(client.get(f"{MODELOS_VENTA}?q=CAMPÚS", headers=h_local)) == ["Campus Gris"]

    # El socio ve lo del lugar que elige
    assert _nombres(client.get(MODELOS_VENTA, headers=admin_headers)) == ["Campus Gris"]
    assert _nombres(client.get(f"{MODELOS_VENTA}?evento_id={ev['id']}", headers=admin_headers)) == [llevado["nombre"]]
    assert sin_pares["nombre"] not in _nombres(client.get(MODELOS_VENTA, headers=admin_headers))

    # El vendedor no recibe socios ni costos en esta lista
    assert not _llaves(client.get(MODELOS_VENTA, headers=h_tianguis).json()) & PROHIBIDAS


def test_buscador_de_vender_sin_evento_abierto_409(client, admin_headers, crear_tianguis):
    tid = crear_tianguis("Tianguis Neza")
    h = _vendedor_de(client, admin_headers, tid)
    r = client.get(MODELOS_VENTA, headers=h)
    assert r.status_code == 409 and r.json()["detail"] == "No hay un tianguis abierto en Tianguis Neza"


EXISTENCIAS = "/api/v1/ventas/existencias"


def test_vendedor_ve_las_existencias_de_su_lugar_sin_socios(client, admin_headers, crear_modelo, existencias,
                                                           crear_tianguis, crear_evento, crear_vendedor):
    m, tid, ev = _evento_armado(client, admin_headers, crear_modelo, existencias, crear_tianguis, crear_evento,
                                local=(3, 2), llevar=(2, 1))
    otro = crear_modelo(marca="Adidas", nombre="Samba", precio_local="900.00")
    existencias(otro["id"], {"5": (1, 1)})  # solo en el Local

    h = _vendedor_de(client, admin_headers, tid)
    r = client.get(EXISTENCIAS, headers=h)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["lugar"]["evento"]["id"] == ev["id"]
    assert [x["modelo"]["id"] for x in d["modelos"]] == [m["id"]]
    fila = d["modelos"][0]
    assert fila["precio"] == "500.00" and fila["total"] == 3 and fila["tallas"]["4"] == 3 and fila["tallas"]["5"] == 0
    assert len(fila["tallas"]) == 15
    assert not _llaves(d) & (PROHIBIDAS | {"NEGRO", "VERDE"})

    crear_vendedor()
    local = client.get(EXISTENCIAS, headers=login(client, "vendedor_test", VENDEDOR_PASSWORD)).json()
    totales = {x["modelo"]["id"]: (x["total"], x["precio"]) for x in local["modelos"]}
    assert totales == {m["id"]: (5, "1299.00"), otro["id"]: (2, "900.00")}


def test_existencias_filtra_por_modelo_y_talla(client, admin_headers, crear_modelo, existencias):
    a = crear_modelo(marca="Nike", nombre="Dunk Panda")
    b = crear_modelo(marca="Adidas", nombre="Samba")
    existencias(a["id"], {"4": (1, 0)})
    existencias(b["id"], {"5": (0, 2)})

    def ids(params):
        r = client.get(f"{EXISTENCIAS}{params}", headers=admin_headers)
        assert r.status_code == 200, r.text
        return [x["modelo"]["id"] for x in r.json()["modelos"]]

    assert ids("") == [b["id"], a["id"]]  # por marca
    assert ids("?q=panda") == [a["id"]]
    assert ids("?talla=5") == [b["id"]]
    assert ids("?talla=7") == []
    assert client.get(f"{EXISTENCIAS}?talla=9.5", headers=admin_headers).status_code == 422


def test_existencias_de_tianguis_sin_evento_abierto_409(client, admin_headers, crear_tianguis):
    h = _vendedor_de(client, admin_headers, crear_tianguis("Tianguis Chalco"))
    assert client.get(EXISTENCIAS, headers=h).status_code == 409
