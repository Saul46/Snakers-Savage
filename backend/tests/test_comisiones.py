from decimal import Decimal

import pytest

from app.services.comisiones import TasasCobro, calcular_comision, repartir_igual, repartir_proporcional

D = Decimal
TASAS = TasasCobro(
    base_pct=D("0.03"),
    cargo_fijo=D("1.00"),
    iva=D("0.16"),
    msi={"regular": D("0"), "msi3": D("0.0457"), "msi6": D("0.0757"), "msi9": D("0.1107")},
)


@pytest.mark.parametrize(
    "modalidad,base,msi,iva,total,neto",
    [
        ("regular", "31.00", "0.00", "4.96", "35.96", "964.04"),
        ("msi3", "31.00", "45.70", "12.27", "88.97", "911.03"),
        ("msi6", "31.00", "75.70", "17.07", "123.77", "876.23"),
        ("msi9", "31.00", "110.70", "22.67", "164.37", "835.63"),
    ],
)
def test_tabla_de_comisiones(modalidad, base, msi, iva, total, neto):
    c = calcular_comision(D("1000.00"), modalidad, TASAS)
    assert (c.comision_base, c.comision_msi, c.iva, c.total, c.neto) == (D(base), D(msi), D(iva), D(total), D(neto))


def test_modalidad_desconocida():
    with pytest.raises(KeyError):
        calcular_comision(D("100"), "msi12", TASAS)


def test_repartir_igual_centavos():
    assert repartir_igual(D("1000.00"), 3) == [D("333.33"), D("333.33"), D("333.34")]


def test_repartir_proporcional_suma_exacta():
    partes = repartir_proporcional(D("35.96"), [D("1299"), D("899"), D("1599")])
    assert sum(partes) == D("35.96")
    assert all(p.as_tuple().exponent == -2 for p in partes)
    assert partes[0] == D("12.30")  # 35.96 * 1299 / 3797 = 12.3027 → 12.30


def test_repartir_proporcional_pesos_cero():
    assert repartir_proporcional(D("5.00"), [D("0"), D("0")]) == [D("0.00"), D("5.00")]


URL = "/api/v1/config"


def test_config_cobro_semillas(client, admin_headers):
    r = client.get(f"{URL}/cobro", headers=admin_headers)
    assert r.status_code == 200, r.text
    datos = r.json()
    assert datos["parametros"] == {"comision_base_pct": "0.0300", "cargo_fijo": "1.0000", "iva_comision": "0.1600"}
    assert [(t["clave"], t["nombre"], t["tasa_msi"]) for t in datos["tasas"]] == [
        ("regular", "Contado", "0.0000"),
        ("msi3", "3 MSI", "0.0457"),
        ("msi6", "6 MSI", "0.0757"),
        ("msi9", "9 MSI", "0.1107"),
    ]


def test_put_tasa_cambia_el_calculo(client, admin_headers, db):
    from app.services.comisiones import cargar_tasas

    r = client.put(f"{URL}/tasas/msi3", headers=admin_headers, json={"tasa_msi": "0.0500"})
    assert r.status_code == 200, r.text
    assert calcular_comision(D("1000.00"), "msi3", cargar_tasas(db)).comision_msi == D("50.00")
    db.commit()


def test_put_parametro(client, admin_headers):
    r = client.put(f"{URL}/parametros/cargo_fijo", headers=admin_headers, json={"valor": "1.50"})
    assert r.status_code == 200
    assert client.get(f"{URL}/cobro", headers=admin_headers).json()["parametros"]["cargo_fijo"] == "1.5000"


def test_put_valores_invalidos(client, admin_headers):
    assert client.put(f"{URL}/tasas/msi3", headers=admin_headers, json={"tasa_msi": "1"}).status_code == 422
    assert client.put(f"{URL}/tasas/msi3", headers=admin_headers, json={"tasa_msi": "-0.01"}).status_code == 422
    assert client.put(f"{URL}/tasas/msi12", headers=admin_headers, json={"tasa_msi": "0.01"}).status_code == 404
    assert client.put(f"{URL}/parametros/otro", headers=admin_headers, json={"valor": "1"}).status_code == 404


def test_vendedor_no_ve_ni_cambia_config(client, vendedor_headers):
    assert client.get(f"{URL}/cobro", headers=vendedor_headers).status_code == 403
    assert client.put(f"{URL}/tasas/msi3", headers=vendedor_headers, json={"tasa_msi": "0.05"}).status_code == 403


def test_parametros_por_clave(client, admin_headers):
    r = client.put(f"{URL}/parametros/comision_base_pct", headers=admin_headers, json={"valor": "3"})
    assert r.status_code == 422
    r = client.put(f"{URL}/parametros/iva_comision", headers=admin_headers, json={"valor": "1"})
    assert r.status_code == 422 and "menor a 1" in r.json()["detail"]
    assert client.put(f"{URL}/parametros/cargo_fijo", headers=admin_headers, json={"valor": "5"}).status_code == 200
