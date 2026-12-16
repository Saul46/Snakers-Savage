from datetime import date, datetime
from decimal import Decimal

import pytest
from sqlalchemy import text

from app.services.reportes import rango_periodo

VENTAS = "/api/v1/ventas"
URL = "/api/v1/reportes/socios"


@pytest.mark.parametrize("periodo,fecha,esperado", [
    ("dia", date(2026, 12, 20), (date(2026, 12, 20), date(2026, 12, 20))),
    ("semana", date(2026, 12, 20), (date(2026, 12, 14), date(2026, 12, 20))),  # domingo
    ("semana", date(2026, 12, 14), (date(2026, 12, 14), date(2026, 12, 20))),  # lunes
    ("semana", date(2026, 12, 31), (date(2026, 12, 28), date(2027, 1, 3))),    # cruza el año
    ("mes", date(2026, 2, 10), (date(2026, 2, 1), date(2026, 2, 28))),
    ("mes", date(2028, 2, 10), (date(2028, 2, 1), date(2028, 2, 29))),
    ("mes", date(2026, 12, 31), (date(2026, 12, 1), date(2026, 12, 31))),
])
def test_rango_periodo(periodo, fecha, esperado):
    assert rango_periodo(periodo, fecha) == esperado


def _fechar(db, venta_id: int, cuando: datetime) -> None:
    db.execute(text("UPDATE ventas SET fecha = :f WHERE id = :i"), {"f": cuando, "i": venta_id})
    db.commit()


def _socios(resp) -> dict:
    return {s["clave"]: s for s in resp["socios"]}


def test_resumen_por_socio_con_promocion_y_tarjeta(client, admin_headers, crear_modelo, existencias, db):
    a = crear_modelo(precio_local="1299.00")
    existencias(a["id"], {"4": (1, 0), "5": (0, 1), "6": (0, 1)})
    renglones = [{"modelo_id": a["id"], "talla": t} for t in ("4", "5", "6")]
    v = client.post(VENTAS, headers=admin_headers, json={
        "metodo_pago": "TARJETA", "modalidad_tarjeta": "msi3", "total_promocion": "1000", "renglones": renglones,
    }).json()
    _fechar(db, v["id"], datetime(2026, 12, 16, 12, 0))
    r = client.get(f"{URL}?periodo=semana&fecha=2026-12-16", headers=admin_headers)
    assert r.status_code == 200, r.text
    d = r.json()
    assert (d["desde"], d["hasta"]) == ("2026-12-14", "2026-12-20")
    s = _socios(d)
    assert s["NEGRO"]["pares"] == 1 and s["VERDE"]["pares"] == 2
    assert Decimal(s["NEGRO"]["bruto"]) + Decimal(s["VERDE"]["bruto"]) == Decimal("1000.00")
    assert Decimal(s["NEGRO"]["comision"]) + Decimal(s["VERDE"]["comision"]) == Decimal("88.97")
    for x in s.values():
        assert Decimal(x["neto"]) == Decimal(x["bruto"]) - Decimal(x["comision"])
    assert s["NEGRO"]["nombre"] and s["VERDE"]["nombre"]


def test_resumen_excluye_canceladas_y_otros_dias(client, admin_headers, crear_modelo, existencias, db):
    m = crear_modelo(precio_local="500.00")
    existencias(m["id"], {"4": (5, 0)})
    par = {"metodo_pago": "EFECTIVO", "renglones": [{"modelo_id": m["id"], "talla": "4"}]}
    ids = [client.post(VENTAS, headers=admin_headers, json=par).json()["id"] for _ in range(3)]
    client.post(f"{VENTAS}/{ids[1]}/cancelar", headers=admin_headers, json={"motivo": "error"})
    _fechar(db, ids[0], datetime(2026, 12, 20, 23, 59, 59))
    _fechar(db, ids[1], datetime(2026, 12, 20, 10, 0))
    _fechar(db, ids[2], datetime(2026, 12, 21, 0, 0))
    s = _socios(client.get(f"{URL}?periodo=semana&fecha=2026-12-20", headers=admin_headers).json())
    assert (s["NEGRO"]["pares"], s["NEGRO"]["bruto"]) == (1, "500.00")
    assert (s["VERDE"]["pares"], s["VERDE"]["bruto"], s["VERDE"]["neto"]) == (0, "0.00", "0.00")


def test_por_dia_incluye_dias_sin_ventas(client, admin_headers, crear_modelo, existencias, db):
    m = crear_modelo(precio_local="500.00")
    existencias(m["id"], {"4": (0, 1)})
    v = client.post(VENTAS, headers=admin_headers,
                    json={"metodo_pago": "EFECTIVO", "renglones": [{"modelo_id": m["id"], "talla": "4"}]}).json()
    _fechar(db, v["id"], datetime(2026, 12, 16, 9, 0))
    d = client.get(f"{URL}?periodo=semana&fecha=2026-12-16", headers=admin_headers).json()
    assert [x["fecha"] for x in d["por_dia"]] == [f"2026-12-{n}" for n in range(14, 21)]
    martes = d["por_dia"][2]["socios"]
    assert martes["VERDE"]["bruto"] == "500.00" and martes["NEGRO"]["bruto"] == "0.00"
    assert d["por_dia"][0]["socios"]["VERDE"]["pares"] == 0


def test_filtro_por_ubicacion(client, admin_headers, crear_modelo, existencias, ubicacion_local):
    m = crear_modelo(precio_local="500.00")
    existencias(m["id"], {"4": (1, 0)})
    client.post(VENTAS, headers=admin_headers,
                json={"metodo_pago": "EFECTIVO", "renglones": [{"modelo_id": m["id"], "talla": "4"}]})
    hoy = client.get(f"{URL}?periodo=dia", headers=admin_headers).json()
    assert _socios(hoy)["NEGRO"]["pares"] == 1
    otra = client.get(f"{URL}?periodo=dia&ubicacion_id=999", headers=admin_headers).json()
    assert _socios(otra)["NEGRO"]["pares"] == 0
    local = client.get(f"{URL}?periodo=dia&ubicacion_id={ubicacion_local}", headers=admin_headers).json()
    assert _socios(local)["NEGRO"]["pares"] == 1


def test_periodo_invalido_422(client, admin_headers):
    r = client.get(f"{URL}?periodo=anio", headers=admin_headers)
    assert r.status_code == 422 and isinstance(r.json()["detail"], str)


def test_resumen_vendedor_403(client, vendedor_headers):
    assert client.get(f"{URL}?periodo=dia", headers=vendedor_headers).status_code == 403
