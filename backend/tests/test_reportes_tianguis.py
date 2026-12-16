from decimal import Decimal

from tests.test_eventos import EVENTOS, VENTAS, _evento_armado, _par, _traspasar, _vendedor_de


def test_corte_vendedor_tianguis_una_fila(client, admin_headers, crear_modelo, existencias, crear_tianguis,
                                          crear_evento):
    m, tid, ev = _evento_armado(client, admin_headers, crear_modelo, existencias, crear_tianguis, crear_evento)
    h = _vendedor_de(client, admin_headers, tid)
    client.post(VENTAS, headers=h, json=_par(m["id"]))
    cierre = client.post("/api/v1/cortes", headers=h, json={"efectivo_contado": "500"})
    assert cierre.status_code == 200, cierre.text
    hoy = client.get("/api/v1/cortes/hoy", headers=h).json()
    assert hoy["cierre"]["diferencia"] == "0.00" and hoy["vendido_despues_del_cierre"] == "0.00"
    dia = client.get(f"/api/v1/cortes/dia?fecha={hoy['fecha']}", headers=admin_headers).json()
    filas = dia["por_vendedor"]
    assert len(filas) == 1
    f = filas[0]
    assert f["usuario"]["nombre"] == "Vendedor Tianguis"
    assert f["cierre"]["efectivo_contado"] == "500.00" and f["vendido_despues_del_cierre"] == "0.00"
    assert {u["nombre"] for u in f["ubicaciones"]} == {ev["ubicacion"]["nombre"], "Tianguis Ecatepec"}


def test_filtro_tianguis_incluye_eventos(client, admin_headers, crear_modelo, existencias, crear_tianguis,
                                         crear_evento, ubicacion_local):
    m, tid, ev = _evento_armado(client, admin_headers, crear_modelo, existencias, crear_tianguis, crear_evento,
                                local=(6, 3), llevar=(5, 3))
    h = _vendedor_de(client, admin_headers, tid)
    client.post(VENTAS, headers=h, json=_par(m["id"]))
    client.post(VENTAS, headers=admin_headers, json=_par(m["id"]))  # una en el Local
    hoy = client.get("/api/v1/cortes/hoy", headers=h).json()["fecha"]
    dia = client.get(f"/api/v1/cortes/dia?fecha={hoy}&ubicacion_id={tid}", headers=admin_headers).json()
    assert dia["totales"]["total"] == "500.00"
    socios = client.get(f"/api/v1/reportes/socios?periodo=dia&ubicacion_id={tid}", headers=admin_headers).json()
    assert sum(Decimal(s["bruto"]) for s in socios["socios"]) == Decimal("500.00")
    feed = client.get(f"{VENTAS}?ubicacion_id={tid}", headers=admin_headers).json()
    assert len(feed) == 1
    inv = client.get(f"/api/v1/inventario?ubicacion_id={tid}", headers=admin_headers).json()
    assert inv[0]["total_negro"] + inv[0]["total_verde"] == 7
    local = client.get(f"/api/v1/inventario?ubicacion_id={ubicacion_local}&solo_con_existencia=false",
                       headers=admin_headers).json()
    assert local[0]["total_negro"] + local[0]["total_verde"] == 0


def test_resumen_evento_cuadra(client, admin_headers, crear_modelo, existencias, crear_tianguis, crear_evento):
    m, tid, ev = _evento_armado(client, admin_headers, crear_modelo, existencias, crear_tianguis, crear_evento,
                                local=(6, 4), llevar=(5, 3))
    _traspasar(client, admin_headers, ev["id"], [{"modelo_id": m["id"], "talla": "4", "negro": 1, "verde": 1}])
    h = _vendedor_de(client, admin_headers, tid)
    for _ in range(3):
        client.post(VENTAS, headers=h, json=_par(m["id"]))
    client.post(VENTAS, headers=h, json={**_par(m["id"]), "metodo_pago": "TARJETA", "modalidad_tarjeta": "regular"})
    cancelada = client.post(VENTAS, headers=h, json=_par(m["id"])).json()
    client.post(f"{VENTAS}/{cancelada['id']}/cancelar", headers=admin_headers, json={"motivo": "error"})

    r = client.get(f"{EVENTOS}/{ev['id']}/resumen", headers=admin_headers).json()
    s = r["por_socio"]
    assert s["NEGRO"]["llevados"] == 6 and s["VERDE"]["llevados"] == 4
    assert s["NEGRO"]["vendidos"] + s["VERDE"]["vendidos"] == 4
    for x in s.values():
        assert x["llevados"] == x["vendidos"] + x["regresados"] + x["en_evento"]
        assert x["regresados"] == 0
        assert Decimal(x["neto"]) == Decimal(x["bruto"]) - Decimal(x["comision"])
    assert r["tickets"] == 4 and r["total"] == "2000.00"
    assert r["por_metodo"]["TARJETA"]["total"] == "500.00" and r["por_metodo"]["EFECTIVO"]["tickets"] == 3
    assert sum(Decimal(x["comision"]) for x in s.values()) == Decimal("18.56")  # (3 % de 500 + $1) × 1.16

    cierre = client.post(f"{EVENTOS}/{ev['id']}/cerrar", headers=admin_headers).json()
    r2 = client.get(f"{EVENTOS}/{ev['id']}/resumen", headers=admin_headers).json()
    for clave, x in r2["por_socio"].items():
        assert x["en_evento"] == 0 and x["regresados"] == cierre["regresados"][clave]
        assert x["llevados"] == x["vendidos"] + x["regresados"]


def test_reporte_tianguis(client, admin_headers, crear_modelo, existencias, crear_tianguis, crear_evento):
    a = crear_modelo(marca="Nike", nombre="Dunk Panda")
    b = crear_modelo(marca="Adidas", nombre="Samba")
    existencias(a["id"], {"4": (4, 4)})
    existencias(b["id"], {"4": (4, 4)})
    t1, t2 = crear_tianguis("Tianguis Ecatepec"), crear_tianguis("Tianguis Neza")
    e1, e2 = crear_evento(t1, precio="500"), crear_evento(t2, precio="400")
    for ev, modelo, n in ((e1, a, 3), (e1, b, 1), (e2, b, 1)):
        par = {"modelo_id": modelo["id"], "talla": "4", "negro": 2, "verde": 2}
        assert _traspasar(client, admin_headers, ev["id"], [par]).status_code == 200
        for _ in range(n):
            venta = client.post(VENTAS, headers=admin_headers, json=_par(modelo["id"], evento_id=ev["id"]))
            assert venta.status_code == 200
    client.post(VENTAS, headers=admin_headers, json=_par(a["id"]))  # Local: no cuenta
    hoy = client.get("/api/v1/cortes/hoy", headers=admin_headers).json()["fecha"]
    r = client.get(f"/api/v1/reportes/tianguis?desde={hoy}&hasta={hoy}", headers=admin_headers)
    assert r.status_code == 200, r.text
    d = r.json()
    assert [(t["nombre"], t["eventos"], t["pares"], t["bruto"]) for t in d["tianguis"]] == [
        ("Tianguis Ecatepec", 1, 4, "2000.00"), ("Tianguis Neza", 1, 1, "400.00")]
    assert [(x["modelo"]["nombre"], x["pares"], x["bruto"]) for x in d["modelos"]] == [
        ("Dunk Panda", 3, "1500.00"), ("Samba", 2, "900.00")]
    assert client.get("/api/v1/reportes/tianguis?desde=2026-12-20&hasta=2026-12-01",
                      headers=admin_headers).status_code == 422


def test_reportes_tianguis_vendedor_403(client, vendedor_headers):
    assert client.get(f"{EVENTOS}/1/resumen", headers=vendedor_headers).status_code == 403
    assert client.get("/api/v1/reportes/tianguis?desde=2026-12-01&hasta=2026-12-20",
                      headers=vendedor_headers).status_code == 403


def test_corte_filtrado_socio_que_vendio_en_evento(client, admin_headers, crear_modelo, existencias, crear_tianguis,
                                                   crear_evento, ubicacion_local):
    """El socio vende en el Local y en un evento y cierra su caja: cada filtro muestra su cierre, sin faltantes."""
    m, tid, ev = _evento_armado(client, admin_headers, crear_modelo, existencias, crear_tianguis, crear_evento,
                                local=(6, 3), llevar=(5, 3))
    client.post(VENTAS, headers=admin_headers, json=_par(m["id"]))  # $1,299 en el Local
    client.post(VENTAS, headers=admin_headers, json=_par(m["id"], evento_id=ev["id"]))  # $500 en el evento
    cierre = client.post("/api/v1/cortes", headers=admin_headers, json={"efectivo_contado": "1799"})
    assert cierre.status_code == 200 and cierre.json()["diferencia"] == "0.00"
    fecha = cierre.json()["fecha"]
    for lugar, efectivo in ((ubicacion_local, "1299.00"), (tid, "500.00")):
        dia = client.get(f"/api/v1/cortes/dia?fecha={fecha}&ubicacion_id={lugar}", headers=admin_headers).json()
        assert len(dia["por_vendedor"]) == 1, lugar
        f = dia["por_vendedor"][0]
        assert f["por_metodo"]["EFECTIVO"]["total"] == efectivo
        assert f["cierre"] is not None and f["cierre"]["efectivo_contado"] == "1799.00"
        assert f["vendido_despues_del_cierre"] == "0.00"
    libro = client.get(f"/api/v1/reportes/excel?desde={fecha}&hasta={fecha}&ubicacion_id={tid}",
                       headers=admin_headers)
    from io import BytesIO

    from openpyxl import load_workbook
    hoja = load_workbook(BytesIO(libro.content))["Cortes"]
    assert hoja.max_row == 2  # encabezado + el cierre del socio


def test_ajuste_no_se_permite_en_tianguis_ni_en_evento_cerrado(client, admin_headers, crear_modelo, existencias,
                                                               crear_tianguis, crear_evento):
    m, tid, ev = _evento_armado(client, admin_headers, crear_modelo, existencias, crear_tianguis, crear_evento)

    def ajustar(ubicacion_id, cantidad):
        return client.post("/api/v1/inventario/ajustes", headers=admin_headers, json={
            "modelo_id": m["id"], "talla": "4", "socio_clave": "NEGRO", "ubicacion_id": ubicacion_id,
            "cantidad_nueva": cantidad, "motivo": "conteo"})

    assert ajustar(tid, 3).status_code == 422
    abierto = ajustar(ev["ubicacion"]["id"], 4)  # en un evento abierto sí se corrige
    assert abierto.status_code == 200 and abierto.json() == {"antes": 5, "despues": 4}
    client.post(f"{EVENTOS}/{ev['id']}/cerrar", headers=admin_headers)
    r = ajustar(ev["ubicacion"]["id"], 2)
    assert r.status_code == 409 and r.json()["detail"] == "El evento ya está cerrado"


def test_ajuste_en_evento_bloquea_primero_el_evento(client, admin_headers, crear_modelo, existencias, crear_tianguis,
                                                    crear_evento, monkeypatch):
    """Un ajuste en un evento toma el bloqueo del evento (como venta, traspaso y cierre): no se cruza con el cierre."""
    from app.services import tianguis

    m, tid, ev = _evento_armado(client, admin_headers, crear_modelo, existencias, crear_tianguis, crear_evento)
    llamadas = []
    original = tianguis.obtener_evento

    def espia(db, evento_id, bloquear=False):
        llamadas.append((evento_id, bloquear))
        return original(db, evento_id, bloquear)

    monkeypatch.setattr(tianguis, "obtener_evento", espia)
    client.post("/api/v1/inventario/ajustes", headers=admin_headers, json={
        "modelo_id": m["id"], "talla": "4", "socio_clave": "NEGRO", "ubicacion_id": ev["ubicacion"]["id"],
        "cantidad_nueva": 4, "motivo": "conteo"})
    assert (ev["id"], True) in llamadas
