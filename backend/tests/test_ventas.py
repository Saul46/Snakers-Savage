from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from threading import Barrier

from sqlalchemy import text

from app.models import TipoUbicacion, Ubicacion
from tests.conftest import VENDEDOR_PASSWORD, login

URL = "/api/v1/ventas"
PROHIBIDAS = {"socio", "socio_id", "comision", "comision_total", "neto", "motivo"}


def _cantidad(db, modelo_id, talla, clave) -> int:
    n = db.execute(text(
        "SELECT coalesce(sum(e.cantidad), 0) FROM existencias e JOIN socios s ON s.id = e.socio_id "
        "WHERE e.modelo_id = :m AND e.talla = :t AND s.clave = :c"
    ), {"m": modelo_id, "t": Decimal(talla), "c": clave}).scalar()
    db.commit()
    return n


def _contar_ventas(db) -> int:
    n = db.execute(text("SELECT count(*) FROM ventas")).scalar()
    db.commit()
    return n


def _venta(renglones, metodo="EFECTIVO", modalidad=None, promo=None) -> dict:
    return {"metodo_pago": metodo, "modalidad_tarjeta": modalidad, "total_promocion": promo, "renglones": renglones}


def _llaves(obj) -> set[str]:
    if isinstance(obj, dict):
        return set(obj) | set().union(*(_llaves(v) for v in obj.values()))
    if isinstance(obj, list):
        return set().union(*(_llaves(v) for v in obj))
    return set()


def test_venta_efectivo_descuenta_y_asigna(client, admin_headers, crear_modelo, existencias, db):
    m = crear_modelo(precio_local="1299.00")
    existencias(m["id"], {"4": (0, 2)})
    r = client.post(URL, headers=admin_headers, json=_venta([{"modelo_id": m["id"], "talla": "4"}]))
    assert r.status_code == 200, r.text
    v = r.json()
    assert v["total"] == "1299.00" and v["comision_total"] == "0.00" and v["estado"] == "ACTIVA"
    ren = v["renglones"][0]
    assert ren["socio"]["clave"] == "VERDE" and ren["motivo"] == "UNICO"
    assert (ren["precio_lista"], ren["precio"], ren["comision"], ren["neto"]) == ("1299.00",) * 2 + ("0.00", "1299.00")
    assert ren["talla"] == "4" and ren["modelo"]["id"] == m["id"]
    assert v["usuario"]["nombre"] == "Administrador" and v["ubicacion"]["nombre"] == "Local"
    assert _cantidad(db, m["id"], "4", "VERDE") == 1


def test_venta_tarjeta_regular_1000(client, admin_headers, crear_modelo, existencias):
    m = crear_modelo(precio_local="1000.00")
    existencias(m["id"], {"5": (1, 0)})
    r = client.post(URL, headers=admin_headers,
                    json=_venta([{"modelo_id": m["id"], "talla": "5"}], metodo="TARJETA", modalidad="regular"))
    assert r.status_code == 200, r.text
    assert r.json()["comision_total"] == "35.96"
    assert (r.json()["renglones"][0]["comision"], r.json()["renglones"][0]["neto"]) == ("35.96", "964.04")


def test_precio_editado_por_renglon(client, admin_headers, crear_modelo, existencias):
    m = crear_modelo(precio_local="1299.00")
    existencias(m["id"], {"5": (1, 0)})
    r = client.post(URL, headers=admin_headers, json=_venta([{"modelo_id": m["id"], "talla": "5", "precio": "1100"}]))
    ren = r.json()["renglones"][0]
    assert (ren["precio_lista"], ren["precio"]) == ("1100.00", "1100.00")


def test_promocion_3_por_1000(client, admin_headers, crear_modelo, existencias):
    a = crear_modelo(precio_local="1299.00")
    b = crear_modelo(precio_local="899.00")
    existencias(a["id"], {"4": (1, 0), "5": (0, 1)})
    existencias(b["id"], {"6": (1, 0)})
    renglones = [{"modelo_id": a["id"], "talla": "4"}, {"modelo_id": a["id"], "talla": "5"},
                 {"modelo_id": b["id"], "talla": "6"}]
    r = client.post(URL, headers=admin_headers,
                    json=_venta(renglones, metodo="TARJETA", modalidad="msi3", promo="1000"))
    assert r.status_code == 200, r.text
    v = r.json()
    assert v["total"] == "1000.00" and v["total_promocion"] == "1000.00"
    precios = sorted(Decimal(x["precio"]) for x in v["renglones"])
    assert precios == [Decimal("333.33"), Decimal("333.33"), Decimal("333.34")]
    assert v["comision_total"] == "88.97"
    assert sum(Decimal(x["comision"]) for x in v["renglones"]) == Decimal("88.97")
    assert all(Decimal(x["neto"]) == Decimal(x["precio"]) - Decimal(x["comision"]) for x in v["renglones"])
    assert {x["precio_lista"] for x in v["renglones"]} == {"1299.00", "899.00"}


def test_dos_pares_misma_talla_uno_y_uno(client, admin_headers, crear_modelo, existencias, db):
    m = crear_modelo()
    existencias(m["id"], {"4": (1, 1)})
    par = {"modelo_id": m["id"], "talla": "4"}
    r = client.post(URL, headers=admin_headers, json=_venta([par, par], promo=None))
    assert r.status_code == 200, r.text
    assert sorted(x["socio"]["clave"] for x in r.json()["renglones"]) == ["NEGRO", "VERDE"]
    assert _cantidad(db, m["id"], "4", "NEGRO") == 0 and _cantidad(db, m["id"], "4", "VERDE") == 0


def test_volado_queda_registrado(client, admin_headers, crear_modelo, existencias):
    m = crear_modelo()
    existencias(m["id"], {"4": (2, 2)})
    ren = client.post(URL, headers=admin_headers, json=_venta([{"modelo_id": m["id"], "talla": "4"}])).json()
    assert ren["renglones"][0]["motivo"] == "VOLADO"


def test_par_sin_existencia_409_y_nada_se_guarda(client, admin_headers, crear_modelo, existencias, db):
    m = crear_modelo(nombre="Campus Gris")
    existencias(m["id"], {"4": (1, 0)})
    r = client.post(URL, headers=admin_headers,
                    json=_venta([{"modelo_id": m["id"], "talla": "4"}, {"modelo_id": m["id"], "talla": "7"}]))
    assert r.status_code == 409
    assert r.json()["detail"] == "No hay existencia de Nike Campus Gris talla 7"
    assert _contar_ventas(db) == 0 and _cantidad(db, m["id"], "4", "NEGRO") == 1


def test_dos_ventas_simultaneas_del_ultimo_par(client, admin_headers, crear_modelo, existencias, db):
    m = crear_modelo()
    existencias(m["id"], {"4": (1, 0)})
    barrera = Barrier(2)

    def vender(_):
        barrera.wait()
        return client.post(URL, headers=admin_headers, json=_venta([{"modelo_id": m["id"], "talla": "4"}]))

    with ThreadPoolExecutor(2) as pool:
        codigos = sorted(r.status_code for r in pool.map(vender, range(2)))
    assert codigos == [200, 409]
    assert _cantidad(db, m["id"], "4", "NEGRO") == 0 and _contar_ventas(db) == 1


def test_vendedor_no_recibe_socio_ni_comision(client, vendedor_headers, crear_modelo, existencias):
    m = crear_modelo(precio_local="1000.00")
    existencias(m["id"], {"4": (1, 1)})
    r = client.post(URL, headers=vendedor_headers,
                    json=_venta([{"modelo_id": m["id"], "talla": "4"}], metodo="TARJETA", modalidad="msi6"))
    assert r.status_code == 200, r.text
    assert not (_llaves(r.json()) & PROHIBIDAS), _llaves(r.json()) & PROHIBIDAS
    assert r.json()["total"] == "1000.00" and r.json()["renglones"][0]["precio"] == "1000.00"
    d = client.get(f"{URL}/disponibles?modelo_id={m['id']}", headers=vendedor_headers)
    assert d.status_code == 200
    assert not (_llaves(d.json()) & PROHIBIDAS)


def test_disponibles_suma_los_dos_socios(client, vendedor_headers, crear_modelo, existencias):
    m = crear_modelo()
    existencias(m["id"], {"4": (1, 2), "8": (0, 1)})
    d = client.get(f"{URL}/disponibles?modelo_id={m['id']}", headers=vendedor_headers).json()
    assert list(d) == ["2", "2.5", "3", "3.5", "4", "4.5", "5", "5.5", "6", "6.5", "7", "7.5", "8", "8.5", "9"]
    assert d["4"] == 3 and d["8"] == 1 and d["5"] == 0


def test_vendedor_tianguis_sin_evento_409(client, admin_headers, crear_modelo, existencias, db):
    t = Ubicacion(nombre="Tianguis Prueba", tipo=TipoUbicacion.TIANGUIS, activa=True)
    db.add(t)
    db.commit()
    client.post("/api/v1/auth/users", headers=admin_headers, json={
        "username": "vende_tianguis", "nombre": "Vendedor Tianguis", "password": VENDEDOR_PASSWORD,
        "rol": "VENDEDOR", "ubicacion_id": t.id})
    h = login(client, "vende_tianguis", VENDEDOR_PASSWORD)
    m = crear_modelo()
    r = client.post(URL, headers=h, json=_venta([{"modelo_id": m["id"], "talla": "4"}]))
    assert r.status_code == 409
    assert r.json()["detail"] == "No hay un tianguis abierto en Tianguis Prueba"


def test_validaciones_422(client, admin_headers, crear_modelo, existencias):
    m = crear_modelo()
    existencias(m["id"], {"4": (1, 0)})
    par = [{"modelo_id": m["id"], "talla": "4"}]
    casos = [
        _venta(par, metodo="TARJETA"),
        _venta(par, metodo="EFECTIVO", modalidad="regular"),
        _venta(par, metodo="TARJETA", modalidad="msi12"),
        _venta([{"modelo_id": m["id"], "talla": "4", "precio": "0"}]),
        _venta(par, promo="0"),
        _venta([]),
        _venta([{"modelo_id": m["id"], "talla": "9.5"}]),
    ]
    for c in casos:
        r = client.post(URL, headers=admin_headers, json=c)
        assert r.status_code == 422, (c, r.text)
        assert isinstance(r.json()["detail"], str)


def test_modelo_desactivado_422_e_inexistente_404(client, admin_headers, crear_modelo, existencias):
    m = crear_modelo()
    existencias(m["id"], {"4": (1, 0)})
    client.post(f"/api/v1/modelos/{m['id']}/desactivar", headers=admin_headers)
    assert client.post(URL, headers=admin_headers,
                       json=_venta([{"modelo_id": m["id"], "talla": "4"}])).status_code == 422
    assert client.post(URL, headers=admin_headers,
                       json=_venta([{"modelo_id": 9999, "talla": "4"}])).status_code == 404


def test_promocion_menor_a_un_centavo_por_par_422(client, admin_headers, crear_modelo, existencias):
    m = crear_modelo()
    existencias(m["id"], {"4": (3, 0)})
    par = {"modelo_id": m["id"], "talla": "4"}
    r = client.post(URL, headers=admin_headers, json=_venta([par, par, par], promo="0.02"))
    assert r.status_code == 422
    assert "al menos $0.01 por par" in r.json()["detail"]
