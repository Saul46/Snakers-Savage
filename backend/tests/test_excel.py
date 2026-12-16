from datetime import datetime
from decimal import Decimal
from io import BytesIO

from openpyxl import load_workbook
from sqlalchemy import text

VENTAS = "/api/v1/ventas"
URL = "/api/v1/reportes/excel"
TIPO = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _fechar(db, venta_id: int, cuando: datetime) -> None:
    db.execute(text("UPDATE ventas SET fecha = :f WHERE id = :i"), {"f": cuando, "i": venta_id})
    db.commit()


def _preparar(client, admin_headers, crear_modelo, existencias, db) -> None:
    """Una venta con tarjeta y promoción (3 pares), una en efectivo cancelada y un cierre de caja."""
    m = crear_modelo(precio_local="1299.00")
    existencias(m["id"], {"4": (1, 0), "5": (0, 1), "6": (1, 1)})
    v1 = client.post(VENTAS, headers=admin_headers, json={
        "metodo_pago": "TARJETA", "modalidad_tarjeta": "msi3", "total_promocion": "1000",
        "renglones": [{"modelo_id": m["id"], "talla": t} for t in ("4", "5", "6")],
    }).json()
    v2 = client.post(VENTAS, headers=admin_headers, json={
        "metodo_pago": "EFECTIVO", "renglones": [{"modelo_id": m["id"], "talla": "6"}],
    }).json()
    client.post(f"{VENTAS}/{v2['id']}/cancelar", headers=admin_headers, json={"motivo": "error"})
    client.post("/api/v1/cortes", headers=admin_headers, json={"efectivo_contado": "0"})
    _fechar(db, v1["id"], datetime(2026, 12, 16, 12, 0))
    _fechar(db, v2["id"], datetime(2026, 12, 16, 13, 0))
    db.execute(text("UPDATE cortes SET fecha = '2026-12-16'"))
    db.commit()


def _libro(client, admin_headers, desde="2026-12-14", hasta="2026-12-20"):
    r = client.get(f"{URL}?desde={desde}&hasta={hasta}", headers=admin_headers)
    assert r.status_code == 200, r.text
    assert r.headers["content-type"] == TIPO
    assert f'filename="snakers-savage-{desde}-a-{hasta}.xlsx"' in r.headers["content-disposition"]
    return load_workbook(BytesIO(r.content))


def test_excel_hojas_y_encabezados(client, admin_headers, crear_modelo, existencias, db):
    _preparar(client, admin_headers, crear_modelo, existencias, db)
    libro = _libro(client, admin_headers)
    assert libro.sheetnames == ["Resumen", "Ventas", "Cortes"]
    ventas = libro["Ventas"]
    assert [c.value for c in ventas[1]] == [
        "Fecha", "Ticket", "Vendedor", "Ubicación", "Método", "Modalidad", "Modelo", "Talla", "Socio", "Motivo",
        "Precio de lista", "Precio", "Comisión", "Neto", "Estado",
    ]
    assert ventas.freeze_panes == "A2"
    assert [c.value for c in libro["Cortes"][1]] == [
        "Fecha", "Vendedor", "Ubicación", "Efectivo esperado", "Efectivo contado", "Diferencia", "Nota",
    ]
    assert libro["Cortes"].max_row == 2


def test_excel_dinero_numerico_y_cuadra(client, admin_headers, crear_modelo, existencias, db):
    _preparar(client, admin_headers, crear_modelo, existencias, db)
    libro = _libro(client, admin_headers)
    filas = list(libro["Ventas"].iter_rows(min_row=2, values_only=True))
    assert len(filas) == 4
    activas = [f for f in filas if f[14] == "Activa"]
    assert all(isinstance(f[11], (int, float, Decimal)) for f in filas)
    assert isinstance(filas[0][0], datetime)
    assert libro["Ventas"]["L2"].number_format == '"$"#,##0.00'
    total_precio = sum(Decimal(str(f[11])) for f in activas)
    total_comision = sum(Decimal(str(f[12])) for f in activas)
    resumen = libro["Resumen"]
    encabezado = next(i for i, r in enumerate(resumen.iter_rows(values_only=True), 1) if r[0] == "Socio")
    socios = list(resumen.iter_rows(min_row=encabezado + 1, max_row=encabezado + 2, values_only=True))
    assert [s[0] for s in socios] == ["Negro", "Verde"]
    assert sum(Decimal(str(s[2])) for s in socios) == total_precio == Decimal("1000.00")
    assert sum(Decimal(str(s[3])) for s in socios) == total_comision == Decimal("88.97")
    assert {f[9] for f in activas} <= {"Único", "Alterna", "Inicio por más", "Volado"}
    assert {f[4] for f in filas} == {"Tarjeta", "Efectivo"}


def test_excel_marca_canceladas(client, admin_headers, crear_modelo, existencias, db):
    _preparar(client, admin_headers, crear_modelo, existencias, db)
    filas = list(_libro(client, admin_headers)["Ventas"].iter_rows(min_row=2, values_only=True))
    assert [f[14] for f in filas].count("Cancelada") == 1


def test_excel_rango_invalido_422(client, admin_headers):
    assert client.get(f"{URL}?desde=2026-12-20&hasta=2026-12-14", headers=admin_headers).status_code == 422
    assert client.get(f"{URL}?desde=2025-01-01&hasta=2026-12-31", headers=admin_headers).status_code == 422


def test_excel_vendedor_403(client, vendedor_headers):
    assert client.get(f"{URL}?desde=2026-12-14&hasta=2026-12-20", headers=vendedor_headers).status_code == 403


def test_excel_texto_que_parece_formula_queda_como_texto(client, admin_headers, crear_modelo, existencias, db):
    """Una nota o un nombre que empieza con = + - @ no debe llegar al Excel como fórmula."""
    m = crear_modelo(marca="=HYPERLINK(\"http://x\")", nombre="+Rojo", precio_local="500.00")
    existencias(m["id"], {"4": (1, 0)})
    v = client.post(VENTAS, headers=admin_headers,
                    json={"metodo_pago": "EFECTIVO", "renglones": [{"modelo_id": m["id"], "talla": "4"}]}).json()
    client.post("/api/v1/cortes", headers=admin_headers, json={"efectivo_contado": "500", "nota": "=1+1"})
    _fechar(db, v["id"], datetime(2026, 12, 16, 12, 0))
    db.execute(text("UPDATE cortes SET fecha = '2026-12-16'"))
    db.commit()
    libro = _libro(client, admin_headers)
    nota = libro["Cortes"]["G2"]
    assert nota.data_type == "s" and nota.value == "=1+1"
    modelo = libro["Ventas"]["G2"]
    assert modelo.data_type == "s" and modelo.value.startswith("=HYPERLINK")
    formulas = [c.coordinate for h in libro for fila in h.iter_rows() for c in fila if c.data_type == "f"]
    assert formulas == []
