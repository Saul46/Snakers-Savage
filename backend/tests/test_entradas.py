from sqlalchemy import text

from tests.conftest import renglones_caja_25

URL = "/api/v1/entradas"


def _existencias(db, modelo_id) -> dict:
    """{(talla_str, clave_socio): cantidad} en el Local."""
    filas = db.execute(text(
        "SELECT e.talla, s.clave, e.cantidad FROM existencias e JOIN socios s ON s.id = e.socio_id "
        "JOIN ubicaciones u ON u.id = e.ubicacion_id WHERE u.tipo = 'LOCAL' AND e.modelo_id = :m"
    ), {"m": modelo_id}).all()
    db.commit()
    return {(format(t.normalize(), "f"), c): n for t, c, n in filas}


def _contar_entradas(db) -> int:
    n = db.execute(text("SELECT count(*) FROM entradas")).scalar()
    db.commit()
    return n


def _renglon(modelo_id, talla="5", total=1, negro=1, verde=0) -> dict:
    return {"modelo_id": modelo_id, "talla": talla, "total": total, "negro": negro, "verde": verde}


def test_caja_25_repartida_13_12(client, admin_headers, crear_modelo, db):
    m = crear_modelo()
    r = client.post(URL, headers=admin_headers, json={"nota": "Caja de 25", "renglones": renglones_caja_25(m["id"])})
    assert r.status_code == 200, r.text
    assert r.json()["total_pares"] == 25 and r.json()["ubicacion"]["nombre"] == "Local"
    assert r.json()["nota"] == "Caja de 25"
    ex = _existencias(db, m["id"])
    assert sum(v for (t, s), v in ex.items() if s == "NEGRO") == 13
    assert sum(v for (t, s), v in ex.items() if s == "VERDE") == 12
    assert ex[("5.5", "VERDE")] == 3
    assert len(r.json()["detalle"]) == 10


def test_segunda_entrada_suma(client, admin_headers, crear_modelo, db):
    m = crear_modelo()
    client.post(URL, headers=admin_headers, json={"renglones": [_renglon(m["id"], total=1, negro=1)]})
    client.post(URL, headers=admin_headers, json={"renglones": [_renglon(m["id"], total=2, negro=2)]})
    assert _existencias(db, m["id"])[("5", "NEGRO")] == 3


def test_reparto_no_cuadra_422_y_no_guarda(client, admin_headers, crear_modelo, db):
    m = crear_modelo()
    r = client.post(URL, headers=admin_headers, json={"renglones": [_renglon(m["id"], total=5, negro=3, verde=1)]})
    assert r.status_code == 422
    assert "talla 5" in r.json()["detail"]
    assert _existencias(db, m["id"]) == {} and _contar_entradas(db) == 0


def test_talla_invalida_422(client, admin_headers, crear_modelo):
    m = crear_modelo()
    for talla in ("9.5", "2.25", "1.5", "10", "abc"):
        r = client.post(URL, headers=admin_headers, json={"renglones": [_renglon(m["id"], talla=talla)]})
        assert r.status_code == 422, talla
        assert "talla" in r.json()["detail"]
    for talla in ("2", "8.5", "9"):  # los extremos del rango (2 a 9) sí son válidos
        r = client.post(URL, headers=admin_headers, json={"renglones": [_renglon(m["id"], talla=talla)]})
        assert r.status_code == 200, (talla, r.text)


def test_renglon_repetido_422(client, admin_headers, crear_modelo, db):
    m = crear_modelo()
    repetidos = [_renglon(m["id"], talla="5"), _renglon(m["id"], talla="5.0")]
    r = client.post(URL, headers=admin_headers, json={"renglones": repetidos})
    assert r.status_code == 422
    assert _contar_entradas(db) == 0


def test_modelo_inexistente_404_y_no_guarda(client, admin_headers, crear_modelo, db):
    m = crear_modelo()
    r = client.post(URL, headers=admin_headers, json={"renglones": [_renglon(m["id"]), _renglon(9999)]})
    assert r.status_code == 404
    assert _existencias(db, m["id"]) == {} and _contar_entradas(db) == 0


def test_modelo_desactivado_422(client, admin_headers, crear_modelo, db):
    m = crear_modelo()
    client.post(f"/api/v1/modelos/{m['id']}/desactivar", headers=admin_headers)
    r = client.post(URL, headers=admin_headers, json={"renglones": [_renglon(m["id"])]})
    assert r.status_code == 422
    assert _contar_entradas(db) == 0


def test_entrada_vacia_422(client, admin_headers):
    assert client.post(URL, headers=admin_headers, json={"renglones": []}).status_code == 422


def test_cantidades_negativas_422(client, admin_headers, crear_modelo):
    m = crear_modelo()
    r = client.post(URL, headers=admin_headers, json={"renglones": [_renglon(m["id"], total=1, negro=2, verde=-1)]})
    assert r.status_code == 422


def test_talla_con_cero_de_un_socio(client, admin_headers, crear_modelo):
    m = crear_modelo()
    r = client.post(URL, headers=admin_headers, json={"renglones": [_renglon(m["id"], total=2, negro=2, verde=0)]})
    det = r.json()["detalle"]
    assert len(det) == 1 and det[0]["socio"]["clave"] == "NEGRO" and det[0]["cantidad"] == 2
    assert det[0]["talla"] == "5"


def test_vendedor_no_registra_entradas_403(client, vendedor_headers, crear_modelo):
    m = crear_modelo()
    assert client.post(URL, headers=vendedor_headers, json={"renglones": [_renglon(m["id"])]}).status_code == 403
    assert client.get(URL, headers=vendedor_headers).status_code == 403


def test_listar_entradas_recientes_primero(client, admin_headers, crear_modelo):
    m = crear_modelo()
    client.post(URL, headers=admin_headers, json={"nota": "primera", "renglones": [_renglon(m["id"])]})
    client.post(URL, headers=admin_headers, json={"nota": "segunda", "renglones": [_renglon(m["id"])]})
    lista = client.get(URL, headers=admin_headers).json()
    assert [e["nota"] for e in lista] == ["segunda", "primera"]
    assert lista[0]["usuario"]["nombre"] == "Administrador"
    unica = client.get(f"{URL}/{lista[1]['id']}", headers=admin_headers).json()
    assert unica["nota"] == "primera"
    assert client.get(f"{URL}/9999", headers=admin_headers).status_code == 404


def test_talla_no_numerica_finita_422(client, admin_headers, crear_modelo):
    m = crear_modelo()
    for talla in ("sNaN", "NaN", "Infinity"):
        r = client.post(URL, headers=admin_headers, json={"renglones": [_renglon(m["id"], talla=talla)]})
        assert r.status_code == 422, talla
