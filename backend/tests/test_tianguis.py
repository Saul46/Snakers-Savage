from app.models import TipoUbicacion, Ubicacion
from app.services.tianguis import ids_de_ubicacion

UBIC = "/api/v1/ubicaciones"
EVENTOS = "/api/v1/eventos"


def test_alta_renombre_y_duplicado(client, admin_headers, crear_tianguis):
    tid = crear_tianguis("Tianguis Ecatepec")
    r = client.post(UBIC, headers=admin_headers, json={"nombre": "  tianguis   ECATEPEC "})
    assert r.status_code == 409 and "Ya existe" in r.json()["detail"]
    r = client.put(f"{UBIC}/{tid}", headers=admin_headers, json={"nombre": "Tianguis San Felipe"})
    assert r.status_code == 200 and r.json()["nombre"] == "Tianguis San Felipe"
    assert r.json()["tipo"] == "TIANGUIS"
    r = client.post(UBIC, headers=admin_headers, json={"nombre": "x"})
    assert r.status_code == 422 and isinstance(r.json()["detail"], str)


def test_ubicaciones_no_lista_eventos(client, admin_headers, crear_tianguis, crear_evento):
    tid = crear_tianguis()
    ev = crear_evento(tid)
    nombres = [u["nombre"] for u in client.get(UBIC, headers=admin_headers).json()]
    assert "Tianguis Ecatepec" in nombres and ev["ubicacion"]["nombre"] not in nombres


def test_crear_evento_crea_su_ubicacion(client, admin_headers, crear_tianguis, crear_evento, db):
    tid = crear_tianguis()
    ev = crear_evento(tid, fecha="2026-12-20", precio="450")
    assert ev["estado"] == "ABIERTO" and ev["precio"] == "450.00" and ev["fecha"] == "2026-12-20"
    assert ev["tianguis"] == {"id": tid, "nombre": "Tianguis Ecatepec"}
    assert ev["ubicacion"]["nombre"] == "Tianguis Ecatepec 20/12/2026"
    assert ev["pares_en_evento"] == 0
    u = db.get(Ubicacion, ev["ubicacion"]["id"])
    assert u.tipo == TipoUbicacion.EVENTO
    assert client.get(f"{EVENTOS}/{ev['id']}", headers=admin_headers).json()["id"] == ev["id"]
    lista = client.get(f"{EVENTOS}?tianguis_id={tid}&estado=ABIERTO", headers=admin_headers).json()
    assert [e["id"] for e in lista] == [ev["id"]]


def test_un_evento_abierto_por_tianguis(client, admin_headers, crear_tianguis, crear_evento):
    tid = crear_tianguis()
    crear_evento(tid, fecha="2026-12-20")
    r = client.post(EVENTOS, headers=admin_headers, json={"tianguis_id": tid, "fecha": "2026-12-27", "precio": "500"})
    assert r.status_code == 409 and "Ya hay un evento abierto" in r.json()["detail"]
    otro = crear_tianguis("Tianguis Neza")
    assert client.post(EVENTOS, headers=admin_headers,
                       json={"tianguis_id": otro, "fecha": "2026-12-20", "precio": "500"}).status_code == 200


def test_misma_fecha_409(client, admin_headers, crear_tianguis, crear_evento, db):
    from sqlalchemy import text
    tid = crear_tianguis()
    ev = crear_evento(tid, fecha="2026-12-20")
    db.execute(text("UPDATE eventos_tianguis SET estado = 'CERRADO' WHERE id = :i"), {"i": ev["id"]})
    db.commit()
    r = client.post(EVENTOS, headers=admin_headers, json={"tianguis_id": tid, "fecha": "2026-12-20", "precio": "500"})
    assert r.status_code == 409 and "fecha" in r.json()["detail"]


def test_evento_validaciones(client, admin_headers, crear_tianguis, ubicacion_local):
    assert client.post(EVENTOS, headers=admin_headers,
                       json={"tianguis_id": 999, "fecha": "2026-12-20", "precio": "500"}).status_code == 404
    r = client.post(EVENTOS, headers=admin_headers,
                    json={"tianguis_id": ubicacion_local, "fecha": "2026-12-20", "precio": "500"})
    assert r.status_code == 422
    tid = crear_tianguis()
    client.post(f"{UBIC}/{tid}/desactivar", headers=admin_headers)
    r = client.post(EVENTOS, headers=admin_headers, json={"tianguis_id": tid, "fecha": "2026-12-20", "precio": "500"})
    assert r.status_code == 422 and "desactivado" in r.json()["detail"]
    client.post(f"{UBIC}/{tid}/activar", headers=admin_headers)
    r = client.post(EVENTOS, headers=admin_headers, json={"tianguis_id": tid, "fecha": "2026-12-20", "precio": "0"})
    assert r.status_code == 422


def test_desactivar_con_evento_abierto_409(client, admin_headers, crear_tianguis, crear_evento, ubicacion_local):
    tid = crear_tianguis()
    crear_evento(tid)
    r = client.post(f"{UBIC}/{tid}/desactivar", headers=admin_headers)
    assert r.status_code == 409
    assert client.post(f"{UBIC}/{ubicacion_local}/desactivar", headers=admin_headers).status_code == 400


def test_editar_evento(client, admin_headers, crear_tianguis, crear_evento, db):
    from sqlalchemy import text
    ev = crear_evento(crear_tianguis())
    r = client.put(f"{EVENTOS}/{ev['id']}", headers=admin_headers, json={"precio": "399", "nota": "Lluvia"})
    assert r.status_code == 200 and (r.json()["precio"], r.json()["nota"]) == ("399.00", "Lluvia")
    db.execute(text("UPDATE eventos_tianguis SET estado = 'CERRADO'"))
    db.commit()
    assert client.put(f"{EVENTOS}/{ev['id']}", headers=admin_headers, json={"precio": "300"}).status_code == 409


def test_vendedor_403(client, vendedor_headers):
    assert client.post(UBIC, headers=vendedor_headers, json={"nombre": "Otro"}).status_code == 403
    assert client.post(EVENTOS, headers=vendedor_headers,
                       json={"tianguis_id": 1, "fecha": "2026-12-20", "precio": "500"}).status_code == 403
    assert client.get(EVENTOS, headers=vendedor_headers).status_code == 403


def test_ids_de_ubicacion(client, admin_headers, crear_tianguis, crear_evento, db, ubicacion_local):
    from sqlalchemy import text
    tid = crear_tianguis()
    e1 = crear_evento(tid, fecha="2026-12-13")
    db.execute(text("UPDATE eventos_tianguis SET estado = 'CERRADO'"))
    db.commit()
    e2 = crear_evento(tid, fecha="2026-12-20")
    assert sorted(ids_de_ubicacion(db, tid)) == sorted([tid, e1["ubicacion"]["id"], e2["ubicacion"]["id"]])
    assert ids_de_ubicacion(db, ubicacion_local) == [ubicacion_local]
