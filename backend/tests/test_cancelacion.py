from decimal import Decimal

from sqlalchemy import text

URL = "/api/v1/ventas"


def _par(modelo_id, talla="4"):
    return {"metodo_pago": "EFECTIVO", "renglones": [{"modelo_id": modelo_id, "talla": talla}]}


def _cantidad(db, modelo_id, clave, talla="4") -> int:
    n = db.execute(text(
        "SELECT coalesce(sum(e.cantidad), 0) FROM existencias e JOIN socios s ON s.id = e.socio_id "
        "WHERE e.modelo_id = :m AND e.talla = :t AND s.clave = :c"
    ), {"m": modelo_id, "t": Decimal(talla), "c": clave}).scalar()
    db.commit()
    return n


def test_cancelar_regresa_al_dueno(client, admin_headers, crear_modelo, existencias, db):
    m = crear_modelo()
    existencias(m["id"], {"4": (0, 1)})
    v = client.post(URL, headers=admin_headers, json=_par(m["id"])).json()
    assert _cantidad(db, m["id"], "VERDE") == 0
    r = client.post(f"{URL}/{v['id']}/cancelar", headers=admin_headers, json={"motivo": "El cliente se arrepintió"})
    assert r.status_code == 200, r.text
    c = r.json()
    assert c["estado"] == "CANCELADA" and c["motivo_cancelacion"] == "El cliente se arrepintió"
    assert c["cancelada_por"]["nombre"] == "Administrador" and c["cancelada_en"]
    assert _cantidad(db, m["id"], "VERDE") == 1 and _cantidad(db, m["id"], "NEGRO") == 0


def test_cancelar_dos_veces_409(client, admin_headers, crear_modelo, existencias):
    m = crear_modelo()
    existencias(m["id"], {"4": (1, 0)})
    v = client.post(URL, headers=admin_headers, json=_par(m["id"])).json()
    assert client.post(f"{URL}/{v['id']}/cancelar", headers=admin_headers, json={"motivo": "error"}).status_code == 200
    r = client.post(f"{URL}/{v['id']}/cancelar", headers=admin_headers, json={"motivo": "error"})
    assert r.status_code == 409 and r.json()["detail"] == "La venta ya estaba cancelada"


def test_cancelar_inexistente_404(client, admin_headers):
    assert client.post(f"{URL}/999/cancelar", headers=admin_headers, json={"motivo": "error"}).status_code == 404


def test_despues_de_cancelar_la_alternancia_la_ignora(client, admin_headers, crear_modelo, existencias):
    m = crear_modelo()
    existencias(m["id"], {"4": (3, 2)})
    v1 = client.post(URL, headers=admin_headers, json=_par(m["id"])).json()
    assert v1["renglones"][0]["socio"]["clave"] == "NEGRO"  # inicio por el que tiene más
    v2 = client.post(URL, headers=admin_headers, json=_par(m["id"])).json()
    assert v2["renglones"][0]["socio"]["clave"] == "VERDE"
    client.post(f"{URL}/{v2['id']}/cancelar", headers=admin_headers, json={"motivo": "error de captura"})
    v3 = client.post(URL, headers=admin_headers, json=_par(m["id"])).json()
    assert v3["renglones"][0]["socio"]["clave"] == "VERDE"
    assert v3["renglones"][0]["motivo"] == "ALTERNA"


def test_cancelacion_en_bitacora(client, admin_headers, crear_modelo, existencias):
    m = crear_modelo()
    existencias(m["id"], {"4": (1, 0)})
    v = client.post(URL, headers=admin_headers, json=_par(m["id"])).json()
    client.post(f"{URL}/{v['id']}/cancelar", headers=admin_headers, json={"motivo": "Pago rechazado"})
    b = client.get("/api/v1/bitacora?accion=CANCELACION_VENTA", headers=admin_headers).json()
    assert len(b) == 1
    d = b[0]["detalle"]
    assert d["venta_id"] == v["id"] and d["motivo"] == "Pago rechazado" and d["total"] == v["total"]
    assert d["pares"] == [{"modelo": f"{m['marca']} {m['nombre']}", "talla": "4", "socio": "NEGRO"}]


def test_feed_despues_de(client, admin_headers, crear_modelo, existencias):
    m = crear_modelo()
    existencias(m["id"], {"4": (5, 5)})
    ids = [client.post(URL, headers=admin_headers, json=_par(m["id"])).json()["id"] for _ in range(3)]
    todas = client.get(URL, headers=admin_headers).json()
    assert [v["id"] for v in todas] == ids[::-1]
    nuevas = client.get(f"{URL}?despues_de={ids[0]}", headers=admin_headers).json()
    assert [v["id"] for v in nuevas] == ids[:0:-1]
    assert client.get(f"{URL}/{ids[1]}", headers=admin_headers).json()["id"] == ids[1]
    assert client.get(f"{URL}/999", headers=admin_headers).status_code == 404


def test_vendedor_no_ve_feed_ni_cancela_403(client, admin_headers, vendedor_headers, crear_modelo, existencias):
    m = crear_modelo()
    existencias(m["id"], {"4": (1, 0)})
    v = client.post(URL, headers=vendedor_headers, json=_par(m["id"])).json()
    assert client.get(URL, headers=vendedor_headers).status_code == 403
    assert client.get(f"{URL}/{v['id']}", headers=vendedor_headers).status_code == 403
    r = client.post(f"{URL}/{v['id']}/cancelar", headers=vendedor_headers, json={"motivo": "error"})
    assert r.status_code == 403


def test_cancelar_sin_motivo_422(client, admin_headers, crear_modelo, existencias):
    m = crear_modelo()
    existencias(m["id"], {"4": (1, 0)})
    v = client.post(URL, headers=admin_headers, json=_par(m["id"])).json()
    for cuerpo in ({}, {"motivo": "  "}, {"motivo": "ab"}):
        r = client.post(f"{URL}/{v['id']}/cancelar", headers=admin_headers, json=cuerpo)
        assert r.status_code == 422, cuerpo
