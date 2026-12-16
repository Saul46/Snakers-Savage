from tests.conftest import ADMIN_PASSWORD


def test_login_admin(client):
    res = client.post("/api/v1/auth/login", json={"username": "admin", "password": ADMIN_PASSWORD})
    assert res.status_code == 200
    assert res.json()["user"]["rol"] == "ADMIN"
    assert res.json()["token_type"] == "bearer"


def test_login_acepta_mayusculas_y_espacios(client):
    res = client.post("/api/v1/auth/login", json={"username": " Admin ", "password": ADMIN_PASSWORD})
    assert res.status_code == 200


def test_login_mal_401_en_espanol(client):
    res = client.post("/api/v1/auth/login", json={"username": "admin", "password": "x"})
    assert res.status_code == 401
    assert res.json()["detail"] == "Usuario o contraseña incorrectos"


def test_sexto_intento_429_aunque_sea_correcta(client):
    for _ in range(5):
        client.post("/api/v1/auth/login", json={"username": "admin", "password": "x"})
    res = client.post("/api/v1/auth/login", json={"username": "admin", "password": ADMIN_PASSWORD})
    assert res.status_code == 429


def test_me_sin_token_401(client):
    assert client.get("/api/v1/auth/me").status_code == 401


def test_me_token_falso_401(client):
    res = client.get("/api/v1/auth/me", headers={"Authorization": "Bearer abc.def.ghi"})
    assert res.status_code == 401


def test_me_admin(client, admin_headers):
    me = client.get("/api/v1/auth/me", headers=admin_headers).json()
    assert me["username"] == "admin" and me["ubicacion"] is None


def test_me_vendedor_trae_ubicacion(client, vendedor_headers):
    me = client.get("/api/v1/auth/me", headers=vendedor_headers).json()
    assert me["rol"] == "VENDEDOR"
    assert me["ubicacion"]["nombre"] == "Local"
    assert me["socio"] is None


def test_cambiar_password_actual_erronea_400(client, vendedor_headers):
    res = client.post("/api/v1/auth/change-password", headers=vendedor_headers,
                      json={"password_actual": "mal", "password_nueva": "nueva-1234"})
    assert res.status_code == 400


def test_cambiar_password_ok(client, crear_vendedor):
    crear_vendedor("cambia_pw")
    from tests.conftest import VENDEDOR_PASSWORD, login
    headers = login(client, "cambia_pw", VENDEDOR_PASSWORD)
    res = client.post("/api/v1/auth/change-password", headers=headers,
                      json={"password_actual": VENDEDOR_PASSWORD, "password_nueva": "nueva-1234"})
    assert res.status_code == 200
    login(client, "cambia_pw", "nueva-1234")


def test_cambiar_password_cierra_otras_sesiones_y_da_token_nuevo(client, crear_vendedor):
    from tests.conftest import VENDEDOR_PASSWORD, login
    crear_vendedor("dos_sesiones")
    celular = login(client, "dos_sesiones", VENDEDOR_PASSWORD)
    compu = login(client, "dos_sesiones", VENDEDOR_PASSWORD)
    res = client.post("/api/v1/auth/change-password", headers=compu,
                      json={"password_actual": VENDEDOR_PASSWORD, "password_nueva": "nueva-1234"})
    assert res.status_code == 200
    assert client.get("/api/v1/auth/me", headers=celular).status_code == 401
    nuevo = {"Authorization": f"Bearer {res.json()['access_token']}"}
    assert client.get("/api/v1/auth/me", headers=nuevo).status_code == 200
