from tests.conftest import ADMIN_PASSWORD, VENDEDOR_PASSWORD, login

URL = "/api/v1/auth/users"


def _nuevo(**cambios) -> dict:
    datos = {"username": "ana", "nombre": "Ana", "password": "ana-1234", "rol": "VENDEDOR"}
    datos.update(cambios)
    return datos


def test_crear_vendedor_local(client, admin_headers, ubicacion_local):
    r = client.post(URL, headers=admin_headers, json=_nuevo(username=" Ana ", ubicacion_id=ubicacion_local))
    assert r.status_code == 200, r.text
    assert r.json()["username"] == "ana"
    assert r.json()["ubicacion"]["nombre"] == "Local"
    assert r.json()["socio"] is None


def test_username_duplicado_409(client, admin_headers, ubicacion_local):
    primero = client.post(URL, headers=admin_headers, json=_nuevo(username="Ana ", ubicacion_id=ubicacion_local))
    assert primero.status_code == 200
    r = client.post(URL, headers=admin_headers, json=_nuevo(username="ana", ubicacion_id=ubicacion_local))
    assert r.status_code == 409
    assert isinstance(r.json()["detail"], str)


def test_username_invalido_422(client, admin_headers, ubicacion_local):
    r = client.post(URL, headers=admin_headers, json=_nuevo(username="ñu!", ubicacion_id=ubicacion_local))
    assert r.status_code == 422


def test_password_corta_422(client, admin_headers, ubicacion_local):
    r = client.post(URL, headers=admin_headers, json=_nuevo(password="123", ubicacion_id=ubicacion_local))
    assert r.status_code == 422


def test_vendedor_sin_ubicacion_422(client, admin_headers):
    r = client.post(URL, headers=admin_headers, json=_nuevo())
    assert r.status_code == 422
    assert "ubicación" in r.json()["detail"]


def test_vendedor_ubicacion_inexistente_404(client, admin_headers):
    r = client.post(URL, headers=admin_headers, json=_nuevo(ubicacion_id=9999))
    assert r.status_code == 404
    assert isinstance(r.json()["detail"], str)


def test_admin_con_socio(client, admin_headers):
    r = client.post(URL, headers=admin_headers, json=_nuevo(username="verde", rol="ADMIN", socio_clave="VERDE"))
    assert r.status_code == 200, r.text
    assert r.json()["socio"]["clave"] == "VERDE"
    assert r.json()["ubicacion"] is None


def test_admin_con_ubicacion_422(client, admin_headers, ubicacion_local):
    r = client.post(URL, headers=admin_headers,
                    json=_nuevo(username="x_admin", rol="ADMIN", ubicacion_id=ubicacion_local))
    assert r.status_code == 422


def test_vendedor_no_administra_usuarios(client, vendedor_headers):
    assert client.get(URL, headers=vendedor_headers).status_code == 403
    assert client.post(URL, headers=vendedor_headers, json=_nuevo()).status_code == 403


def test_listar_activos_primero(client, admin_headers, crear_vendedor):
    vid = crear_vendedor("zeta")
    crear_vendedor("beta")
    client.delete(f"{URL}/{vid}", headers=admin_headers)
    lista = client.get(URL, headers=admin_headers).json()
    assert lista[-1]["username"] == "zeta" and lista[-1]["activo"] is False


def test_desactivado_pierde_token(client, admin_headers, vendedor_headers, vendedor_id):
    assert client.delete(f"{URL}/{vendedor_id}", headers=admin_headers).status_code == 200
    assert client.get("/api/v1/auth/me", headers=vendedor_headers).status_code == 401
    r = client.post("/api/v1/auth/login", json={"username": "vendedor_test", "password": VENDEDOR_PASSWORD})
    assert r.status_code == 401


def test_no_desactivarse_a_si_mismo_400(client, admin_headers):
    me = client.get("/api/v1/auth/me", headers=admin_headers).json()
    assert client.delete(f"{URL}/{me['id']}", headers=admin_headers).status_code == 400


def test_no_desactivar_ultimo_admin_400(client, admin_headers):
    r = client.post(URL, headers=admin_headers, json=_nuevo(username="negro", rol="ADMIN", socio_clave="NEGRO"))
    negro = login(client, "negro", "ana-1234")
    admin_id = client.get("/api/v1/auth/me", headers=admin_headers).json()["id"]
    # negro desactiva al admin: quedan 1 admin activo (negro)
    assert client.delete(f"{URL}/{admin_id}", headers=negro).status_code == 200
    # negro no puede desactivarse a sí mismo (es el último admin)
    assert client.delete(f"{URL}/{r.json()['id']}", headers=negro).status_code == 400


def test_reactivar_y_restablecer_password(client, admin_headers, vendedor_id):
    client.delete(f"{URL}/{vendedor_id}", headers=admin_headers)
    assert client.post(f"{URL}/{vendedor_id}/activate", headers=admin_headers).status_code == 200
    r = client.put(f"{URL}/{vendedor_id}/password", headers=admin_headers, json={"password_nueva": "otra-5678"})
    assert r.status_code == 200
    login(client, "vendedor_test", "otra-5678")


def test_usuario_inexistente_404(client, admin_headers):
    assert client.delete(f"{URL}/9999", headers=admin_headers).status_code == 404


def test_ubicaciones_para_cualquier_usuario(client, vendedor_headers):
    r = client.get("/api/v1/ubicaciones", headers=vendedor_headers)
    assert r.status_code == 200
    assert [u["nombre"] for u in r.json()] == ["Local"]


def test_socios_solo_admin(client, admin_headers, vendedor_headers):
    assert {s["clave"] for s in client.get("/api/v1/socios", headers=admin_headers).json()} == {"NEGRO", "VERDE"}
    assert client.get("/api/v1/socios", headers=vendedor_headers).status_code == 403


def test_admin_conserva_password(client):
    login(client, "admin", ADMIN_PASSWORD)


def test_restablecer_password_cierra_sesiones_viejas(client, admin_headers, vendedor_headers, vendedor_id):
    client.put(f"{URL}/{vendedor_id}/password", headers=admin_headers, json={"password_nueva": "otra-5678"})
    assert client.get("/api/v1/auth/me", headers=vendedor_headers).status_code == 401


def test_reactivar_no_revive_tokens_viejos(client, admin_headers, vendedor_headers, vendedor_id):
    client.delete(f"{URL}/{vendedor_id}", headers=admin_headers)
    client.post(f"{URL}/{vendedor_id}/activate", headers=admin_headers)
    assert client.get("/api/v1/auth/me", headers=vendedor_headers).status_code == 401
    login(client, "vendedor_test", VENDEDOR_PASSWORD)


def test_nombre_solo_espacios_422(client, admin_headers, ubicacion_local):
    r = client.post(URL, headers=admin_headers, json=_nuevo(nombre="   ", ubicacion_id=ubicacion_local))
    assert r.status_code == 422
    assert "nombre" in r.json()["detail"]
