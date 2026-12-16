from sqlalchemy import text

EVENTOS = "/api/v1/eventos"


def _celda(client, headers, ubicacion_id, modelo_id, talla):
    filas = client.get(f"/api/v1/inventario?ubicacion_id={ubicacion_id}&solo_con_existencia=false",
                       headers=headers).json()
    fila = next(f for f in filas if f["modelo"]["id"] == modelo_id)
    return fila["celdas"][talla]


def _traspasar(client, headers, evento_id, renglones):
    return client.post(f"{EVENTOS}/{evento_id}/traspasos", headers=headers, json={"renglones": renglones})


def test_traspaso_mueve_por_socio(client, admin_headers, crear_modelo, existencias, crear_tianguis, crear_evento,
                                  ubicacion_local):
    m = crear_modelo()
    existencias(m["id"], {"4": (5, 4)})
    ev = crear_evento(crear_tianguis())
    r = _traspasar(client, admin_headers, ev["id"], [{"modelo_id": m["id"], "talla": "4", "negro": 3, "verde": 2}])
    assert r.status_code == 200, r.text
    t = r.json()
    assert t["total_pares"] == 5 and t["evento_id"] == ev["id"]
    assert {(d["socio"]["clave"], d["cantidad"]) for d in t["detalle"]} == {("NEGRO", 3), ("VERDE", 2)}
    assert _celda(client, admin_headers, ubicacion_local, m["id"], "4") == {"NEGRO": 2, "VERDE": 2}
    assert _celda(client, admin_headers, ev["ubicacion"]["id"], m["id"], "4") == {"NEGRO": 3, "VERDE": 2}
    assert client.get(f"{EVENTOS}/{ev['id']}", headers=admin_headers).json()["pares_en_evento"] == 5


def test_traspaso_que_no_alcanza_no_mueve_nada(client, admin_headers, crear_modelo, existencias, crear_tianguis,
                                               crear_evento, ubicacion_local):
    m = crear_modelo(marca="Adidas", nombre="Campus Gris")
    existencias(m["id"], {"4": (5, 1), "5": (2, 2)})
    ev = crear_evento(crear_tianguis())
    r = _traspasar(client, admin_headers, ev["id"], [
        {"modelo_id": m["id"], "talla": "4", "negro": 2, "verde": 0},
        {"modelo_id": m["id"], "talla": "5", "negro": 0, "verde": 3},
    ])
    assert r.status_code == 409
    assert r.json()["detail"] == "No hay suficientes pares de Adidas Campus Gris talla 5 de Verde en el Local"
    assert _celda(client, admin_headers, ubicacion_local, m["id"], "4") == {"NEGRO": 5, "VERDE": 1}
    assert client.get(f"{EVENTOS}/{ev['id']}", headers=admin_headers).json()["pares_en_evento"] == 0
    assert client.get(f"{EVENTOS}/{ev['id']}/traspasos", headers=admin_headers).json() == []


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
