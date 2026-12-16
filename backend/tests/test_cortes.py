from datetime import date, datetime, timedelta

from sqlalchemy import text

VENTAS = "/api/v1/ventas"
URL = "/api/v1/cortes"
PROHIBIDAS = {"socio", "socio_id", "comision", "comision_total", "neto", "motivo"}


def _llaves(obj) -> set[str]:
    if isinstance(obj, dict):
        return set(obj) | set().union(*(_llaves(v) for v in obj.values()))
    if isinstance(obj, list):
        return set().union(*(_llaves(v) for v in obj))
    return set()


def _hoy(db) -> date:
    d = db.execute(text("SELECT current_date")).scalar()
    db.commit()
    return d


def _vender(client, headers, modelo_id, talla="4", metodo="EFECTIVO", modalidad=None, precio=None) -> dict:
    r = client.post(VENTAS, headers=headers, json={
        "metodo_pago": metodo, "modalidad_tarjeta": modalidad,
        "renglones": [{"modelo_id": modelo_id, "talla": talla, "precio": precio}],
    })
    assert r.status_code == 200, r.text
    return r.json()


def _fechar(db, venta_id: int, cuando: datetime) -> None:
    db.execute(text("UPDATE ventas SET fecha = :f WHERE id = :i"), {"f": cuando, "i": venta_id})
    db.commit()


def test_corte_hoy_por_metodo(client, admin_headers, crear_modelo, existencias):
    m = crear_modelo(precio_local="1499.00")
    existencias(m["id"], {"4": (5, 5)})
    _vender(client, admin_headers, m["id"])
    _vender(client, admin_headers, m["id"], metodo="TARJETA", modalidad="msi3", precio="1000")
    _vender(client, admin_headers, m["id"], metodo="TRANSFERENCIA", precio="899")
    c = client.get(f"{URL}/hoy", headers=admin_headers).json()
    assert c["tickets"] == 3 and c["pares"] == 3 and c["total"] == "3398.00"
    pm = c["por_metodo"]
    assert (pm["EFECTIVO"]["total"], pm["TARJETA"]["total"], pm["TRANSFERENCIA"]["total"]) == (
        "1499.00", "1000.00", "899.00")
    assert c["efectivo_esperado"] == "1499.00" and c["cierre"] is None


def test_canceladas_no_suman(client, admin_headers, crear_modelo, existencias):
    m = crear_modelo(precio_local="1499.00")
    existencias(m["id"], {"4": (5, 5)})
    _vender(client, admin_headers, m["id"])
    v = _vender(client, admin_headers, m["id"], precio="899")
    client.post(f"{VENTAS}/{v['id']}/cancelar", headers=admin_headers, json={"motivo": "error"})
    c = client.get(f"{URL}/hoy", headers=admin_headers).json()
    assert c["tickets"] == 1 and c["total"] == "1499.00"
    assert c["canceladas"] == {"tickets": 1, "total": "899.00"}


def test_borde_de_medianoche(client, admin_headers, crear_modelo, existencias, db):
    m = crear_modelo(precio_local="100.00")
    existencias(m["id"], {"4": (5, 0)})
    a = _vender(client, admin_headers, m["id"])
    b = _vender(client, admin_headers, m["id"], precio="200")
    _fechar(db, a["id"], datetime(2026, 12, 15, 23, 59, 59))
    _fechar(db, b["id"], datetime(2026, 12, 16, 0, 0, 0))
    d15 = client.get(f"{URL}/dia?fecha=2026-12-15", headers=admin_headers).json()
    d16 = client.get(f"{URL}/dia?fecha=2026-12-16", headers=admin_headers).json()
    assert d15["totales"]["total"] == "100.00" and d16["totales"]["total"] == "200.00"


def test_cerrar_caja(client, admin_headers, crear_modelo, existencias):
    m = crear_modelo(precio_local="1499.00")
    existencias(m["id"], {"4": (5, 0)})
    _vender(client, admin_headers, m["id"])
    r = client.post(URL, headers=admin_headers, json={"efectivo_contado": "1450", "nota": "faltó cambio"})
    assert r.status_code == 200, r.text
    k = r.json()
    assert (k["efectivo_esperado"], k["efectivo_contado"], k["diferencia"]) == ("1499.00", "1450.00", "-49.00")
    assert k["nota"] == "faltó cambio" and k["ubicacion"]["nombre"] == "Local"
    b = client.get("/api/v1/bitacora?accion=CIERRE_CAJA", headers=admin_headers).json()
    assert len(b) == 1 and b[0]["detalle"]["diferencia"] == "-49.00"
    otra = client.post(URL, headers=admin_headers, json={"efectivo_contado": "1499"})
    assert otra.status_code == 409 and otra.json()["detail"] == "Ya cerraste la caja de hoy"
    assert client.get(f"{URL}/hoy", headers=admin_headers).json()["cierre"]["id"] == k["id"]


def test_cerrar_sin_ventas(client, admin_headers):
    k = client.post(URL, headers=admin_headers, json={"efectivo_contado": "0"}).json()
    assert (k["efectivo_esperado"], k["diferencia"]) == ("0.00", "0.00")


def test_contado_negativo_422(client, admin_headers):
    assert client.post(URL, headers=admin_headers, json={"efectivo_contado": "-1"}).status_code == 422


def test_vendido_despues_del_cierre(client, admin_headers, crear_modelo, existencias):
    m = crear_modelo(precio_local="1499.00")
    existencias(m["id"], {"4": (5, 0)})
    _vender(client, admin_headers, m["id"])
    client.post(URL, headers=admin_headers, json={"efectivo_contado": "1499"})
    _vender(client, admin_headers, m["id"], precio="899")
    _vender(client, admin_headers, m["id"], metodo="TRANSFERENCIA", precio="500")
    c = client.get(f"{URL}/hoy", headers=admin_headers).json()
    assert c["vendido_despues_del_cierre"] == "899.00" and c["efectivo_esperado"] == "2398.00"


def test_cancelar_despues_del_cierre(client, admin_headers, crear_modelo, existencias):
    m = crear_modelo(precio_local="1499.00")
    existencias(m["id"], {"4": (5, 0)})
    v = _vender(client, admin_headers, m["id"])
    client.post(URL, headers=admin_headers, json={"efectivo_contado": "1499"})
    client.post(f"{VENTAS}/{v['id']}/cancelar", headers=admin_headers, json={"motivo": "devolvió"})
    assert client.get(f"{URL}/hoy", headers=admin_headers).json()["vendido_despues_del_cierre"] == "-1499.00"


def test_vendedor_ve_solo_su_corte(client, admin_headers, vendedor_headers, crear_modelo, existencias, db):
    m = crear_modelo(precio_local="1000.00")
    existencias(m["id"], {"4": (5, 5)})
    _vender(client, admin_headers, m["id"], precio="700")
    _vender(client, vendedor_headers, m["id"], metodo="TARJETA", modalidad="regular")
    c = client.get(f"{URL}/hoy", headers=vendedor_headers).json()
    assert c["tickets"] == 1 and c["total"] == "1000.00" and c["efectivo_esperado"] == "0.00"
    assert not (_llaves(c) & PROHIBIDAS), _llaves(c) & PROHIBIDAS
    k = client.post(URL, headers=vendedor_headers, json={"efectivo_contado": "0"}).json()
    assert not (_llaves(k) & PROHIBIDAS)
    hoy = _hoy(db)
    assert client.get(f"{URL}/dia?fecha={hoy}", headers=vendedor_headers).status_code == 403
    assert client.get(URL, headers=vendedor_headers).status_code == 403


def test_corte_del_dia_para_socios(client, admin_headers, vendedor_headers, vendedor_id, crear_modelo,
                                   existencias, db):
    m = crear_modelo(precio_local="1000.00")
    existencias(m["id"], {"4": (5, 5)})
    _vender(client, admin_headers, m["id"], precio="700")
    _vender(client, vendedor_headers, m["id"], metodo="TARJETA", modalidad="regular")
    client.post(URL, headers=vendedor_headers, json={"efectivo_contado": "0"})
    hoy = _hoy(db)
    d = client.get(f"{URL}/dia?fecha={hoy}", headers=admin_headers).json()
    assert d["fecha"] == str(hoy)
    filas = {f["usuario"]["id"]: f for f in d["por_vendedor"]}
    assert set(filas) == {1, vendedor_id}
    assert filas[vendedor_id]["comision"] == "35.96" and filas[vendedor_id]["cierre"] is not None
    assert filas[1]["cierre"] is None
    assert d["totales"]["total"] == "1700.00" and d["totales"]["comision"] == "35.96"
    solo = client.get(f"{URL}/dia?fecha={hoy}&usuario_id={vendedor_id}", headers=admin_headers).json()
    assert [f["usuario"]["id"] for f in solo["por_vendedor"]] == [vendedor_id]
    otra_ub = client.get(f"{URL}/dia?fecha={hoy}&ubicacion_id=999", headers=admin_headers).json()
    assert otra_ub["por_vendedor"] == [] and otra_ub["totales"]["total"] == "0.00"
    cierres = client.get(f"{URL}?desde={hoy - timedelta(days=1)}&hasta={hoy}", headers=admin_headers).json()
    assert [k["usuario"]["id"] for k in cierres] == [vendedor_id]
