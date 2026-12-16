"""El "Listo cuando" de la Fase 4: una caja de 25 pares va al tianguis, se venden 20 y regresan 5."""
from decimal import Decimal

from tests.test_eventos import EVENTOS, VENTAS, _celda, _vendedor_de

TALLAS = {"4": (4, 4), "5": (5, 4), "6": (4, 4)}  # 13 Negro / 12 Verde


def test_recorrido_completo(client, admin_headers, crear_modelo, crear_tianguis, crear_evento, ubicacion_local):
    m = crear_modelo(precio_local="1299.00")
    entrada = client.post("/api/v1/entradas", headers=admin_headers, json={"renglones": [
        {"modelo_id": m["id"], "talla": t, "total": n + v, "negro": n, "verde": v} for t, (n, v) in TALLAS.items()
    ]})
    assert entrada.status_code == 200 and entrada.json()["total_pares"] == 25

    tid = crear_tianguis("Tianguis Ecatepec")
    ev = crear_evento(tid, precio="500.00")
    r = client.post(f"{EVENTOS}/{ev['id']}/traspasos", headers=admin_headers, json={"renglones": [
        {"modelo_id": m["id"], "talla": t, "negro": n, "verde": v} for t, (n, v) in TALLAS.items()
    ]})
    assert r.status_code == 200 and r.json()["total_pares"] == 25
    for t in TALLAS:
        assert _celda(client, admin_headers, ubicacion_local, m["id"], t) == {"NEGRO": 0, "VERDE": 0}

    h = _vendedor_de(client, admin_headers, tid)
    for i in range(20):
        disponibles = client.get(f"{VENTAS}/disponibles?modelo_id={m['id']}", headers=h).json()
        talla = next(t for t in TALLAS if disponibles[t] > 0)
        cuerpo = {"metodo_pago": "EFECTIVO", "renglones": [{"modelo_id": m["id"], "talla": talla}]}
        if i % 4 == 3:
            cuerpo = {**cuerpo, "metodo_pago": "TARJETA", "modalidad_tarjeta": "msi3"}
        venta = client.post(VENTAS, headers=h, json=cuerpo)
        assert venta.status_code == 200, venta.text
        assert venta.json()["total"] == "500.00"

    cierre = client.post(f"{EVENTOS}/{ev['id']}/cerrar", headers=admin_headers)
    assert cierre.status_code == 200
    regresados = cierre.json()["regresados"]
    assert sum(regresados.values()) == 5

    resumen = client.get(f"{EVENTOS}/{ev['id']}/resumen", headers=admin_headers).json()
    s = resumen["por_socio"]
    assert (s["NEGRO"]["llevados"], s["VERDE"]["llevados"]) == (13, 12)
    for clave, x in s.items():
        assert x["llevados"] == x["vendidos"] + x["regresados"]
        assert x["regresados"] == regresados[clave] and x["en_evento"] == 0
    assert s["NEGRO"]["vendidos"] + s["VERDE"]["vendidos"] == 20
    assert resumen["tickets"] == 20 and resumen["total"] == "10000.00"
    assert sum(Decimal(x["bruto"]) for x in s.values()) == Decimal("10000.00")

    # El Local se queda con lo regresado, por socio
    en_local = {"NEGRO": 0, "VERDE": 0}
    for t in TALLAS:
        celda = _celda(client, admin_headers, ubicacion_local, m["id"], t)
        for clave in en_local:
            en_local[clave] += celda[clave]
    assert en_local == regresados

    # Comisión y neto del resumen = suma de los renglones de las ventas del evento
    ventas = client.get(f"{VENTAS}?ubicacion_id={ev['ubicacion']['id']}&limite=200", headers=admin_headers).json()
    assert len(ventas) == 20
    for clave, x in s.items():
        renglones = [r for v in ventas for r in v["renglones"] if r["socio"]["clave"] == clave]
        assert Decimal(x["comision"]) == sum((Decimal(r["comision"]) for r in renglones), Decimal("0"))
        assert Decimal(x["neto"]) == sum((Decimal(r["neto"]) for r in renglones), Decimal("0"))
    assert sum(Decimal(x["comision"]) for x in s.values()) > 0  # hubo ventas con tarjeta

    # El dashboard filtrado por el tianguis da lo mismo que el resumen del evento
    dashboard = client.get(f"/api/v1/reportes/socios?periodo=dia&ubicacion_id={tid}", headers=admin_headers).json()
    for socio in dashboard["socios"]:
        x = s[socio["clave"]]
        assert socio["pares"] == x["vendidos"]
        assert (socio["bruto"], socio["comision"], socio["neto"]) == (x["bruto"], x["comision"], x["neto"])
