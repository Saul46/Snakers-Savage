# Fase 0: Cimientos. Plan de implementación

> **Para agentes:** SUB-SKILL REQUERIDA: usa superpowers:subagent-driven-development o superpowers:executing-plans para implementar este plan tarea por tarea. Los pasos usan casillas (`- [ ]`) para el seguimiento.

**Meta:** El proyecto arranca con Docker. Un socio y un vendedor inician sesión, y cada uno llega a su pantalla de inicio. `verificar.ps1` queda en verde.

**Arquitectura:** Es una copia adaptada de la Fase 0 de Koala Dreams (`C:\Saul\KoalaDreams`): FastAPI + Postgres + Alembic en el backend y Next 16 PWA en el frontend, todo en Docker Compose con nombres `tenis_*`. Koala sirve de referencia y se copia código de ahí; **Koala no se modifica**.

**Stack:** Python 3.11, FastAPI 0.111, SQLAlchemy 2.0, Pydantic 2.7, PyJWT, bcrypt, Alembic 1.13, pytest, ruff · Next.js 16.5.0, React 19.3, Tailwind v4, TypeScript, lucide-react · PostgreSQL 15.

**Spec:** `docs/PLAN-DESARROLLO.md` (§3 Arquitectura, §4 Fase 0) y `pos-tenis-CLAUDE.md` (§2 a §4 y §6).

## Restricciones globales

- Toda la UI, los mensajes de error (`detail`) y los nombres de dominio van en español.
- Contenedores `tenis_db`, `tenis_api`, `tenis_web` y `tenis_respaldos`. Alias `tenis-backend` (8000) y `tenis-frontend` (3000) en la red externa `proxy`. La BD nunca entra a la red `proxy`.
- En desarrollo: API `127.0.0.1:8001`, Postgres `127.0.0.1:5434`, frontend `3001`. Sin `ports:` en `docker-compose.yml`.
- BD `tenis_pos`; la BD de pruebas es `tenis_pos_test`, se recrea en cada corrida y su nombre debe terminar en `_test`.
- El backend no arranca sin `DATABASE_URL` ni `JWT_SECRET_KEY` (≥ 32 caracteres).
- JWT HS256 con 12 h de vigencia y payload `sub`=id, `username`, `rol`. bcrypt para las contraseñas.
- Login: 5 fallos por IP y usuario en 15 min → 429.
- Los usuarios no se borran, se desactivan, y su token deja de servir.
- `TZ=America/Mexico_City` en todos los contenedores. uvicorn con 1 worker, `--proxy-headers --forwarded-allow-ips "*"`.
- Dinero en `Numeric(10,2)` ↔ `Decimal`. No se usa en esta fase, pero es la regla.
- Migraciones solo con Alembic, nunca `create_all`.
- Python solo dentro del contenedor (en el host, psycopg2-binary no instala).
- Antes de usar APIs de Next, lee `frontend/node_modules/next/dist/docs/`.
- Commits `TenisV0.x.y`, solo cuando el usuario lo pida. Esta fase cierra en `TenisV0.1.0`.

## Decisión de modelo tomada en este plan

`ubicaciones` guarda los **lugares fijos**: el Local y cada tianguis (por ejemplo "Tianguis Ecatepec"). El vendedor de tianguis se asigna a su lugar una sola vez. Los **eventos semanales** de cada tianguis se crean en la Fase 4 como una tabla aparte (`eventos_tianguis`), con su propio inventario. Así no hay que reasignar al vendedor cada semana. Esta decisión se agrega a `docs/PLAN-DESARROLLO.md` §3 en la Tarea 7.

## Foco de revisión

1. Un usuario desactivado con un token todavía vigente recibe 401 en cualquier ruta.
2. Con 5 fallos, el sexto intento da 429 aunque la contraseña sea correcta.
3. El username se guarda en minúsculas y sin espacios. `"Ana "` y `"ana"` chocan con un 409.
4. Un VENDEDOR sin ubicación, o con una ubicación que no existe, se rechaza con 422 o 404 en español, nunca con un 500.
5. Un socio no puede desactivarse a sí mismo ni desactivar al último ADMIN activo (400).

---

## Estructura de archivos

```
.gitignore  .gitattributes  .env.example  CLAUDE.md
docker-compose.yml  docker-compose.override.yml
scripts/verificar.ps1
backend/
  Dockerfile  requirements.txt  requirements-dev.txt  pyproject.toml  alembic.ini
  app/__init__.py  database.py  config.py  main.py  migraciones.py  models.py  schemas.py  security.py
  app/routers/__init__.py  salud.py  auth.py  usuarios.py  catalogos.py
  app/migrations/env.py  script.py.mako  versions/0001_base.py
  tests/__init__.py  conftest.py  test_salud.py  test_auth.py  test_usuarios.py
frontend/
  (copiados de Koala y adaptados) package.json  next.config.ts  tsconfig.json  eslint.config.mjs  Dockerfile  AGENTS.md
  public/manifest.webmanifest  public/icono-192.png  public/icono-512.png
  src/app/layout.tsx  globals.css  page.tsx  login/page.tsx  vender/page.tsx  usuarios/page.tsx
  src/lib/api.ts  session.ts  types.ts  rutas.ts  hooks.ts
  src/context/AuthContext.tsx
  src/components/AppShell.tsx  ui.tsx
```

---

### Tarea 1: Infraestructura y `/health`

**Archivos:**
- Crear: `.gitignore`, `.gitattributes`, `.env.example`, `CLAUDE.md`, `docker-compose.yml`, `docker-compose.override.yml`
- Crear: `backend/Dockerfile`, `requirements.txt`, `requirements-dev.txt`, `pyproject.toml`, `alembic.ini`
- Crear: `backend/app/{__init__,database,config,main,migraciones}.py`, `app/routers/salud.py`, `app/migrations/env.py`, `script.py.mako`
- Prueba: `backend/tests/conftest.py`, `backend/tests/test_salud.py`

**Interfaces:**
- Produce: `app.database.Base`, `SessionLocal`, `get_db()`; `app.config.settings` con `database_url`, `jwt_secret_key`, `admin_initial_password: str | None` y `frontend_origins: list[str]`; `app.main.app`; el fixture `client` de pytest (sesión).

- [ ] **Paso 1:** Ejecuta `git init` y crea los archivos de la raíz:
  - `.gitignore`: `__pycache__/`, `*.pyc`, `.env`, `.venv/`, `node_modules/`, `.next/`, `respaldos/`.
  - `.gitattributes`: `*.sh text eol=lf`.
  - `.env.example`: `POSTGRES_USER=admin`, `POSTGRES_PASSWORD=`, `POSTGRES_DB=tenis_pos`, `JWT_SECRET_KEY=`, `ADMIN_INITIAL_PASSWORD=`, `FRONTEND_ORIGINS=http://localhost:3001`.
  - `CLAUDE.md`: copia de `pos-tenis-CLAUDE.md`.
- [ ] **Paso 2:** Crea `docker-compose.yml` con el esqueleto de `pos-tenis-CLAUDE.md` §3, sin cambios. El servicio `respaldos` lleva `profiles: ["produccion"]` en esta fase; su script llega en la Fase 5. Crea `docker-compose.override.yml` siguiendo el patrón del override de Koala:
  - `db`: `127.0.0.1:5434:5432`.
  - `backend`: `INSTALL_DEV: "true"`, `--reload`, `127.0.0.1:8001:8000`, `./backend:/code`, `FRONTEND_ORIGINS` y `ADMIN_INITIAL_PASSWORD` desde el `.env`.
  - `frontend`: `profiles: ["produccion"]`.
  - `networks.proxy` redeclarada como `external: false`.
- [ ] **Paso 3:** Copia de Koala `backend/Dockerfile` (cambia el usuario `koala` por `tenis`), `requirements*.txt`, `pyproject.toml`, `alembic.ini`, `app/database.py`, `app/migraciones.py` y `app/migrations/env.py` + `script.py.mako`. En `migraciones.py`, quita el `stamp 0001_base` de BD anteriores a Alembic: aquí todas nacen con Alembic.
- [ ] **Paso 4:** Escribe `app/config.py`. Lee las variables de entorno al importarse y lanza `RuntimeError("Falta JWT_SECRET_KEY (mínimo 32 caracteres)")` o `RuntimeError("Falta DATABASE_URL")` si faltan.
- [ ] **Paso 5:** Escribe una prueba que falle en `tests/test_salud.py`:

```python
def test_health_ok(client):
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}

def test_validacion_422_en_espanol(client):
    res = client.post("/api/v1/auth/login", json={})
    assert res.status_code == 422
    assert isinstance(res.json()["detail"], str)
```

  Copia `tests/conftest.py` de Koala hasta el fixture `db`. Cambia el `TRUNCATE` de `limpiar_datos` por un `pass` por ahora; la Tarea 2 lo completa.
- [ ] **Paso 6:** Corre `docker compose up -d --build` y luego `docker compose exec backend pytest tests/test_salud.py -v`. Esperado: FAIL (404 en `/api/v1/health`).
- [ ] **Paso 7:** Implementa `app/main.py` copiando el de Koala: lifespan, CORS, el handler de 422 en español y los headers de seguridad. Implementa `routers/salud.py` con `GET /api/v1/health`, que hace `SELECT 1` y responde 503 `{"detail": "Base de datos no disponible"}` si falla. El lifespan llama `aplicar_migraciones()` y, cuando existan, las semillas. Para que el segundo test tenga una ruta, agrega en `routers/auth.py` un `POST /api/v1/auth/login` provisional con un body `LoginRequest`; se termina en la Tarea 3.
- [ ] **Paso 8:** Corre las pruebas. Esperado: 2 PASS. Corre también `docker compose exec backend ruff check app tests` y verifica que no haya errores.
- [ ] **Paso 9:** Commit: `TenisV0.0.1 infraestructura y health`.

### Tarea 2: Esquema inicial (socios, ubicaciones, usuarios)

**Archivos:**
- Crear: `backend/app/models.py`, `app/migrations/versions/0001_base.py`, `app/seeds.py`
- Modificar: `app/main.py` (llama las semillas), `tests/conftest.py`
- Prueba: `backend/tests/test_esquema.py`

**Interfaces:**
- Produce:
  - Enums: `RolUsuario(str, Enum)` ADMIN|VENDEDOR y `TipoUbicacion(str, Enum)` LOCAL|TIANGUIS.
  - Modelo `Socio`: `id`, `nombre`, `clave`. La clave es `NEGRO` o `VERDE`, única.
  - Modelo `Ubicacion`: `id`, `nombre` único, `tipo`, `activa: bool`.
  - Modelo `Usuario`: `id`, `username` único, `nombre`, `password_hash`, `rol`, `socio_id: int | None`, `ubicacion_id: int | None`, `activo`, `creado_en`.
  - `seeds.sembrar(db)`: idempotente. Crea los socios Negro (`clave="NEGRO"`, nombre "Saúl") y Verde (`clave="VERDE"`, nombre "Verde"), la ubicación "Local" (LOCAL) y, solo si `usuarios` está vacía, `admin` (ADMIN, sin socio).

- [ ] **Paso 1:** Escribe las pruebas que fallen:

```python
def test_semillas(db):
    assert {s.clave for s in db.query(Socio).all()} == {"NEGRO", "VERDE"}
    local = db.query(Ubicacion).filter_by(tipo=TipoUbicacion.LOCAL).all()
    assert [u.nombre for u in local] == ["Local"]
    assert db.query(Usuario).filter_by(username="admin", rol=RolUsuario.ADMIN).count() == 1

def test_semillas_idempotentes(db):
    sembrar(db); sembrar(db)
    assert db.query(Socio).count() == 2 and db.query(Ubicacion).count() == 1
```

- [ ] **Paso 2:** Corre `docker compose exec backend pytest tests/test_esquema.py -v`. Esperado: FAIL (ImportError).
- [ ] **Paso 3:** Implementa `models.py` y `seeds.py`. Si no hay `ADMIN_INITIAL_PASSWORD`, la contraseña del admin se genera con `secrets.token_urlsafe(12)` y se imprime en el log una sola vez. Los CHECK constraints de la tabla:
  - `rol='VENDEDOR'` → `ubicacion_id IS NOT NULL AND socio_id IS NULL`
  - `rol='ADMIN'` → `ubicacion_id IS NULL`
- [ ] **Paso 4:** Corre `alembic revision --autogenerate -m base`, renombra el archivo a `0001_base.py` con `revision="0001_base"` y revísalo: los enums deben crearse y, en `downgrade`, borrarse a mano. Después del upgrade, `alembic check` debe decir "No new upgrade operations detected".
- [ ] **Paso 5:** Corre las pruebas. Esperado: PASS.
- [ ] **Paso 6:** Commit: `TenisV0.0.2 esquema base`.

### Tarea 3: Seguridad y login

**Archivos:**
- Crear: `backend/app/security.py`, `app/schemas.py`
- Modificar: `app/routers/auth.py`
- Prueba: `backend/tests/test_auth.py`; en `conftest.py`, la función `login()` y los fixtures `admin_headers`, `crear_vendedor` y `vendedor_headers`

**Interfaces:**
- Consume: `Usuario`, `RolUsuario`, `get_db`.
- Produce:
  - `hash_password(str) -> str`, `verify_password(str, str) -> bool`, `create_access_token(user_id: int, username: str, rol: str) -> str`.
  - `get_current_user` (dependencia que devuelve el `Usuario` activo) y `require_admin`.
  - `security._intentos_fallidos`, que el `conftest` limpia en cada prueba.
  - `POST /api/v1/auth/login {username, password}` → `{access_token, token_type: "bearer", user: UsuarioOut}`.
  - `GET /api/v1/auth/me` → `UsuarioOut`.
  - `POST /api/v1/auth/change-password {password_actual, password_nueva}`: con la contraseña actual errónea devuelve 400.
  - `UsuarioOut = {id, username, nombre, rol, activo, socio: {id, clave, nombre} | None, ubicacion: {id, nombre, tipo} | None}`.

- [ ] **Paso 1:** Copia `security.py` y la parte de login y change-password de `routers/auth.py` de Koala. Adáptalos a `Usuario` y `password_hash`.
- [ ] **Paso 2:** Escribe las pruebas que fallen en `test_auth.py`:

```python
def test_login_admin(client):
    res = client.post("/api/v1/auth/login", json={"username": "admin", "password": ADMIN_PASSWORD})
    assert res.status_code == 200 and res.json()["user"]["rol"] == "ADMIN"

def test_login_mal_401_en_espanol(client):
    res = client.post("/api/v1/auth/login", json={"username": "admin", "password": "x"})
    assert res.status_code == 401 and res.json()["detail"] == "Usuario o contraseña incorrectos"

def test_sexto_intento_429_aunque_sea_correcta(client):
    for _ in range(5):
        client.post("/api/v1/auth/login", json={"username": "admin", "password": "x"})
    res = client.post("/api/v1/auth/login", json={"username": "admin", "password": ADMIN_PASSWORD})
    assert res.status_code == 429

def test_me_sin_token_401(client):
    assert client.get("/api/v1/auth/me").status_code == 401

def test_me_vendedor_trae_ubicacion(client, vendedor_headers):
    me = client.get("/api/v1/auth/me", headers=vendedor_headers).json()
    assert me["rol"] == "VENDEDOR" and me["ubicacion"]["nombre"] == "Local" and me["socio"] is None

def test_cambiar_password_actual_erronea_400(client, vendedor_headers):
    res = client.post("/api/v1/auth/change-password", headers=vendedor_headers,
                      json={"password_actual": "mal", "password_nueva": "nueva-1234"})
    assert res.status_code == 400
```

  `crear_vendedor` y `vendedor_headers` dependen de `POST /auth/users`, que se crea en la Tarea 4. Mientras tanto, `crear_vendedor` inserta directamente con `SessionLocal` y `hash_password`; en la Tarea 4 pasa a usar la API.
- [ ] **Paso 3:** Corre `docker compose exec backend pytest tests/test_auth.py -v`. Esperado: FAIL.
- [ ] **Paso 4:** Implementa lo necesario. El token de un usuario que no existe o está inactivo da 401 `"Sesión no válida"`.
- [ ] **Paso 5:** Corre las pruebas. Esperado: PASS. Corre también ruff.
- [ ] **Paso 6:** Commit: `TenisV0.0.3 login y seguridad`.

### Tarea 4: Administración de usuarios y catálogos

**Archivos:**
- Crear: `backend/app/routers/usuarios.py`, `app/routers/catalogos.py`
- Prueba: `backend/tests/test_usuarios.py`

**Interfaces:**
- Consume: `require_admin`, `UsuarioOut`.
- Produce (todo con `require_admin`, salvo donde se indica otra cosa):
  - `GET /api/v1/auth/users` → `list[UsuarioOut]`, activos primero.
  - `POST /api/v1/auth/users {username, nombre, password, rol, socio_clave?: "NEGRO"|"VERDE", ubicacion_id?: int}` → `UsuarioOut`.
  - `DELETE /api/v1/auth/users/{id}` (desactivar) y `POST /api/v1/auth/users/{id}/activate`.
  - `PUT /api/v1/auth/users/{id}/password {password_nueva}`.
  - `GET /api/v1/ubicaciones` → `list[{id, nombre, tipo, activa}]`, para cualquier usuario.
  - `GET /api/v1/socios` → `list[{id, clave, nombre}]`, solo admin.
  - Validaciones: password de 6 caracteres o más; username de 3 a 30 caracteres `[a-z0-9_.]` después de normalizar (minúsculas y sin espacios).

- [ ] **Paso 1:** Escribe las pruebas que fallen:

```python
def test_crear_vendedor_local(client, admin_headers, ubicacion_local):
    r = client.post("/api/v1/auth/users", headers=admin_headers, json={
        "username": " Ana ", "nombre": "Ana", "password": "ana-1234", "rol": "VENDEDOR", "ubicacion_id": ubicacion_local})
    assert r.status_code == 200 and r.json()["username"] == "ana"

def test_username_duplicado_409(...):           # "Ana " y luego "ana" → 409
def test_vendedor_sin_ubicacion_422(...):       # detail es str en español
def test_vendedor_ubicacion_inexistente_404(...):
def test_admin_con_socio(...):                  # rol ADMIN, socio_clave "VERDE" → socio.clave == "VERDE"
def test_vendedor_no_administra_usuarios(client, vendedor_headers):
    assert client.get("/api/v1/auth/users", headers=vendedor_headers).status_code == 403
def test_desactivado_pierde_token(client, admin_headers, vendedor_headers, vendedor_id):
    client.delete(f"/api/v1/auth/users/{vendedor_id}", headers=admin_headers)
    assert client.get("/api/v1/auth/me", headers=vendedor_headers).status_code == 401
def test_no_desactivarse_a_si_mismo_400(...):
def test_no_desactivar_ultimo_admin_400(...):
def test_reactivar_y_restablecer_password(...): # login con la nueva contraseña → 200
```

  Los fixtures `ubicacion_local` (id de "Local") y `vendedor_id` van en `conftest.py`. `limpiar_datos` borra los usuarios que no sean `admin` y reactiva a `admin`.
- [ ] **Paso 2:** Corre `docker compose exec backend pytest tests/test_usuarios.py -v`. Esperado: FAIL.
- [ ] **Paso 3:** Implementa los routers. `crear_vendedor` en `conftest.py` pasa a usar la API.
- [ ] **Paso 4:** Corre `docker compose exec backend pytest -v` (todas las pruebas) y ruff. Esperado: todo en verde.
- [ ] **Paso 5:** Commit: `TenisV0.0.4 administración de usuarios`.

### Tarea 5: Frontend base, login y una pantalla de inicio por rol

**Archivos:**
- Crear: `frontend/` (copia de la configuración de Koala), `src/lib/{api,session,types,rutas,hooks}.ts`, `src/context/AuthContext.tsx`, `src/components/{AppShell,ui}.tsx`, `src/app/{layout,globals.css,page,login/page,vender/page}.tsx`, `public/manifest.webmanifest`, `public/icono-192.png`, `public/icono-512.png`

**Interfaces:**
- Consume: `/auth/login`, `/auth/me`, `UsuarioOut`.
- Produce:
  - `api.get/post/put/del<T>(ruta)`, `ApiError`, `mensajeError(err, porDefecto)`. Es el único archivo que llama a `fetch`.
  - `API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8001"`.
  - `useAuth() → {user, token, esSocio, initialized, login, logout}`.
  - `RUTAS: {href, label, icon, soloSocio}[]`.
  - `<AppShell title>`.
  - Claves de `localStorage`: `tenis_token`, `tenis_user`. Evento: `tenis:sesion`.

- [ ] **Paso 1:** Copia de Koala `package.json` (cambia el nombre a `snakers-savage` y el script `dev` a `next dev -p 3001`), `next.config.ts`, `tsconfig.json`, `eslint.config.mjs`, `Dockerfile` y `AGENTS.md`. Corre `npm install` y lee `node_modules/next/dist/docs/` (routing, layouts y metadata) antes de escribir páginas.
- [ ] **Paso 2:** Adapta `lib/api.ts`, `lib/session.ts`, `lib/hooks.ts` y `context/AuthContext.tsx` de Koala con las claves `tenis_*`. Las guardas de ruta:
  - Sin sesión → `/login`.
  - Un socio en `/login` → `/`.
  - Un VENDEDOR en `/login` o en cualquier ruta `soloSocio` → `/vender`.
- [ ] **Paso 3:** Crea las páginas:
  - `/login`: usuario y contraseña. Los errores se muestran con `detail`.
  - `/` (socio): "Hola, {nombre}" y el socio con su color (Negro o Verde). Es un marcador de lugar hasta la Fase 3.
  - `/vender` (vendedor y socio): "Punto de venta: {ubicacion.nombre}". Es un marcador de lugar hasta la Fase 2.
  - `AppShell` con navegación inferior en celular y menú lateral en escritorio, alimentados por `RUTAS`.
- [ ] **Paso 4:** Marca: nombre "Snakers Savage". Paleta (decisión de diseño, se puede corregir): fondo casi negro `#0E0F0E`, superficie `#1A1C1A`, primario verde `#2FBF71`, texto `#F2F2F2`. Los colores de los socios son `socio-negro` `#111` con borde claro y `socio-verde` `#2FBF71`. El manifiesto PWA lleva `name` "Snakers Savage", `short_name` "Savage", `display` "standalone" y `theme_color` `#0E0F0E`. Los íconos son provisionales, con las letras "SS", hasta que haya logo.
- [ ] **Paso 5:** Verificación. Corre `npx tsc --noEmit`, `npx eslint` y `npm run build`: los tres sin errores ni avisos. Después corre `npm run dev` y comprueba a mano:
  - `admin` entra y llega a `/`.
  - El vendedor de la Tarea 4 entra y llega a `/vender`, donde ve "Local".
  - Si el vendedor escribe `/usuarios` en la barra, termina en `/vender`.
- [ ] **Paso 6:** Commit: `TenisV0.0.5 frontend base`.

### Tarea 6: Pantalla de usuarios

**Archivos:**
- Crear: `frontend/src/app/usuarios/page.tsx`
- Modificar: `src/lib/rutas.ts` (agrega `/usuarios`, `soloSocio: true`) y `src/lib/types.ts`

**Interfaces:**
- Consume: los endpoints de la Tarea 4.

- [ ] **Paso 1:** Construye la pantalla:
  - Lista de usuarios con rol, socio o ubicación, y una insignia de activo o inactivo.
  - Formulario "Nuevo usuario". Si el rol es Socio, aparece el selector Negro/Verde. Si es Vendedor, aparece el selector de ubicación, que sale de `/ubicaciones`.
  - Acciones de desactivar o reactivar y de restablecer contraseña, con confirmación por modal (sin `window.confirm`).
- [ ] **Paso 2:** Verificación. Pasan `tsc`, `eslint` y `build`. Prueba a mano:
  - Crear la cuenta de socio Verde y la de vendedor del Local, e iniciar sesión con cada una.
  - Desactivar al vendedor: su sesión abierta vuelve a `/login` en la siguiente petición.
- [ ] **Paso 3:** Commit: `TenisV0.0.6 pantalla de usuarios`.

### Tarea 7: Verificación y documentación

**Archivos:**
- Crear: `scripts/verificar.ps1`
- Modificar: `CLAUDE.md` y `docs/PLAN-DESARROLLO.md` §3

- [ ] **Paso 1:** Copia `verificar.ps1` de Koala y agrégale el paso `Frontend: build` (`npm run build`).
- [ ] **Paso 2:** Reescribe `CLAUDE.md` con la arquitectura real, siguiendo el formato de `C:\Saul\KoalaDreams\CLAUDE.md` §1 a §3, §5 y §7: estructura, cómo correrlo con los puertos 8001/5434/3001, modelo de datos, tabla de la API y convenciones del frontend. En `PLAN-DESARROLLO.md` §3, cambia `ubicaciones` por lugares fijos y agrega `eventos_tianguis` (la decisión de arriba).
- [ ] **Paso 3:** Corre `powershell -ExecutionPolicy Bypass -File scripts\verificar.ps1`. Esperado: "Todo en verde."
- [ ] **Paso 4:** Commit: `TenisV0.1.0 Fase 0: cimientos`.
