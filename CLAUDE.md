# Snakers Savage POS — Memoria del proyecto

Fuente única de contexto para hacer cambios. Si cambias la arquitectura, un contrato de la API o una regla de negocio, **actualiza este archivo en el mismo commit**.

## 1. Qué es

Es el punto de venta de una tienda de tenis en México: moneda MXN e IVA del 16 %. Es una PWA pensada para celular y escritorio. Toda la UI, los mensajes de error (`detail`) y los nombres de dominio van **en español**.

- **Socios:** NEGRO (Saúl) y VERDE. Cada par del inventario pertenece a uno de los dos.
- **Usuarios:** los socios tienen rol ADMIN y ven todo. Los vendedores tienen rol VENDEDOR y solo ven el lugar que tienen asignado: el Local o su tianguis.
- **Reglas de negocio y fases:** `docs/PLAN-DESARROLLO.md`. Es la fuente de verdad del negocio.
- **Planes de implementación:** `docs/superpowers/plans/`.
- **Estado:** la Fase 0 (cimientos) está terminada en `TenisV0.1.0`. Sigue la Fase 1: catálogo e inventario.

El dueño es el mismo cliente de **Koala Dreams POS** (`C:\Saul\KoalaDreams`), pero son negocios y sistemas distintos: no compartas BD, usuarios ni código en tiempo de ejecución. Koala sirve de referencia: **léelo, no lo modifiques**, y copia lo que haga falta.

## 2. Stack y estructura

```
docker-compose.yml           Producción en el servidor compartido: db + backend + frontend (+ respaldos, perfil "produccion").
                             Sin `ports:`. Backend y frontend van en la red externa "proxy" con alias tenis-backend:8000 y tenis-frontend:3000.
docker-compose.override.yml  Desarrollo (se aplica solo con `docker compose up`): API en 127.0.0.1:8001 con --reload y código montado,
                             BD en 127.0.0.1:5434. El frontend queda apagado (se corre con npm run dev en :3001). La red "proxy" es local.
.env / .env.example          Credenciales (.env NO se versiona)
scripts/verificar.ps1        ruff + alembic check + pytest (en el contenedor) + tsc + eslint + next build
.claude/launch.json          Configuración "frontend" (npm run dev en :3001) para la vista previa
docs/                        PLAN-DESARROLLO.md (negocio y fases), superpowers/plans/ (planes por fase)
backend/                     Python 3.11, FastAPI 0.111, SQLAlchemy 2.0, Pydantic 2.7, PyJWT, bcrypt, Alembic 1.13
  Dockerfile                 Usuario no root `tenis`, 1 worker, --proxy-headers --forwarded-allow-ips "*". ARG INSTALL_DEV=true → pytest/ruff
  app/config.py              settings (DATABASE_URL, JWT_SECRET_KEY ≥ 32, ADMIN_INITIAL_PASSWORD, FRONTEND_ORIGINS). Sin las dos primeras no arranca
  app/database.py            engine, SessionLocal, Base, get_db()
  app/models.py              Todos los modelos y enums
  app/schemas.py             Todos los schemas Pydantic (validaciones con PydanticCustomError en español)
  app/security.py            bcrypt, JWT, get_current_user, require_admin, limitador de login en memoria
  app/seeds.py               sembrar(db): socios NEGRO/VERDE, ubicación "Local", admin si no hay usuarios. Idempotente
  app/migraciones.py         upgrade head al arrancar
  app/main.py                lifespan (migraciones → semillas), CORS, 422 en español, headers de seguridad, routers
  app/routers/               salud.py, auth.py (login, me, change-password), usuarios.py (admin de usuarios), catalogos.py
  app/migrations/versions/   0001_base, 0002_token_version
  tests/                     pytest contra tenis_pos_test (se recrea en cada corrida; conftest.py)
frontend/                    Next.js 16.5.0 (App Router), React 19.3, Tailwind v4, TypeScript, lucide-react
  AGENTS.md                  ¡Next 16 tiene cambios incompatibles! Lee node_modules/next/dist/docs/ antes de usar APIs de Next
  Dockerfile                 Multi-etapa, output standalone, usuario no root `tenis`
  src/app/                   layout.tsx, globals.css, manifest.ts, icon.png, apple-icon.png, page.tsx (/), login/, vender/, usuarios/
  src/lib/                   api.ts (único fetch), session.ts, hooks.ts (useApi, useToast, useHoy), types.ts, rutas.ts (RUTAS), format.ts
  src/context/AuthContext.tsx  Sesión (useSyncExternalStore sobre localStorage), guardas de ruta y revalidación con /auth/me
  src/components/            AppShell (menú lateral + barra inferior), ui.tsx (Modal, Toast, AlertaError, Campo, Vacio, Cargando,
                             Insignia, InsigniaSocio, useConfirmar), Marca (logo provisional en texto)
```

## 3. Cómo correrlo

- Copia `.env.example` como `.env` y llénalo. `POSTGRES_PASSWORD` lleva solo letras y números, y `JWT_SECRET_KEY` al menos 32 caracteres.
- Backend: `docker compose up -d --build` → API en `http://localhost:8001` y Swagger en `/docs`.
- Frontend: `cd frontend && npm install && npm run dev` → `http://localhost:3001`. Por defecto `NEXT_PUBLIC_API_URL` apunta a `http://localhost:8001`; vacía, usa el mismo dominio, que es lo que lleva la imagen Docker.
- Puertos de esta PC: Koala usa 8000, 5433 y 3000; el PostgreSQL de Windows usa 5432. Tenis usa **8001, 5434 y 3001**.
- Usuario inicial: `admin`, con la contraseña de `ADMIN_INITIAL_PASSWORD`. Si está vacía se genera una aleatoria y aparece en `docker compose logs backend`.
- Verificación completa, con los contenedores arriba: `powershell -ExecutionPolicy Bypass -File scripts\verificar.ps1`.
  - Tests: `docker compose exec backend pytest`.
  - Lint: `docker compose exec backend ruff check app tests`.
  - El host tiene Python 3.15, donde psycopg2-binary no instala: **todo lo de Python se corre dentro del contenedor**.
- Migraciones:
  1. Edita `models.py`.
  2. Corre `docker compose exec backend alembic revision --autogenerate -m "x" --rev-id 000N_nombre`.
  3. **Revisa el archivo.** En `downgrade` los enums se borran a mano. Un valor nuevo en un enum de Postgres necesita `ALTER TYPE ... ADD VALUE` a mano.
  4. Reinicia la API y corre `alembic check`. Debe decir "No new upgrade operations detected".

## 4. Modelo de datos

Enums: `RolUsuario` ADMIN|VENDEDOR · `TipoUbicacion` LOCAL|TIANGUIS.

| Tabla | Campos | Notas |
|---|---|---|
| `socios` | clave (NEGRO/VERDE, única), nombre | Sembrados al arrancar |
| `ubicaciones` | nombre (único), tipo, activa | **Lugares fijos**: el Local (sembrado) y cada tianguis. Los eventos semanales de tianguis (con su inventario) serán otra tabla, `eventos_tianguis`, en la Fase 4 |
| `usuarios` | username (único, minúsculas, sin espacios), nombre (≥ 2 letras sin contar espacios), password_hash (bcrypt), rol, socio_id, ubicacion_id, activo, token_version, creado_en | CHECK: VENDEDOR tiene ubicación y no tiene socio; ADMIN no tiene ubicación (su socio es opcional: `admin` no tiene). Nunca se borran: se desactivan |

Dinero (desde la Fase 1): `Numeric(10,2)` ↔ `Decimal`, nunca float.

## 5. API (`/api/v1`)

Auth: `Authorization: Bearer <JWT>` (HS256, 12 h, payload `sub`=id, `username`, `rol`, `ver`). Sin token, con un token inválido, con un usuario inactivo o con un `ver` distinto de `usuarios.token_version` → 401. `cerrar_sesiones(user)` (security.py) sube la versión: se usa al restablecer o cambiar la contraseña y al desactivar, así que reactivar a alguien no revive sus tokens viejos.

| Método y ruta | Permiso | Qué hace |
|---|---|---|
| GET `/health` | público | `{"status":"ok"}`, o 503 si la BD no responde |
| POST `/auth/login` | público | `{username, password}` → `{access_token, token_type, user}`. 5 fallos por IP y usuario en 15 min → 429 |
| GET `/auth/me` | usuario | `UsuarioOut` = `{id, username, nombre, rol, activo, socio\|null, ubicacion\|null}` |
| POST `/auth/change-password` | usuario | `{password_actual, password_nueva ≥ 6}` → `{detail, access_token}`: cierra las otras sesiones y devuelve un token nuevo para esta. Si la actual es errónea, 400 (no 401) |
| GET/POST `/auth/users` | admin | Listar (activos primero) / crear `{username, nombre, password, rol, socio_clave?, ubicacion_id?}`. Username duplicado → 409; ubicación inexistente → 404 |
| DELETE `/auth/users/{id}` · POST `/auth/users/{id}/activate` | admin | Desactivar / reactivar. No se puede desactivar a uno mismo ni al último ADMIN activo (400) |
| PUT `/auth/users/{id}/password` | admin | `{password_nueva}` |
| GET `/ubicaciones` | usuario | Lugares de venta |
| GET `/socios` | admin | NEGRO y VERDE |

Errores: `HTTPException` con `detail` en español. Los 422 también traen `detail` como **texto**. Si agregas un `PydanticCustomError`, registra su tipo en `_TIPOS_PROPIOS` (`main.py`) para que su mensaje llegue tal cual; si no, se verá "no es válido".

## 6. Reglas de seguridad

- Al VENDEDOR **nunca** se le envía de qué socio es un par, ni costos ni comisiones: se ocultan **en el servidor**.
- El limitador de login vive en memoria: un solo worker de uvicorn.
- CORS por `FRONTEND_ORIGINS`. En producción, mismo dominio.
- Swagger queda fuera de `/api`, así que el proxy no lo publica.

## 7. Frontend: convenciones

- Todas las páginas son `"use client"`, una por módulo, envueltas en `<AppShell title subtitle acciones>`. Lo compartido vive en `src/lib/` y `src/components/`: no redefinas tipos, fetch ni modales en una página.
- `api.get/post/put/del<T>(ruta)` con la ruta sin `/api/v1`. Ante un 401 (salvo en el login) borra la sesión y AuthProvider redirige a `/login`. En los `catch` usa `mensajeError(err, "...")`.
- `useApi<T>(ruta | null)` → `{datos, error, cargando, recargar}`. Con `null` no hace la petición.
- Sesión: `localStorage` `tenis_token` / `tenis_user`, evento `tenis:sesion`. `useAuth()` → `{user, token, esSocio, initialized, login, logout}`. AuthProvider revalida con `/auth/me` al cargar y al volver a la pestaña.
- Rutas: **agrégalas solo en `RUTAS`** (`lib/rutas.ts`), con `soloSocio` si corresponde. Inicio: socio → `/`, vendedor → `/vender`. Un vendedor que entra a una ruta `soloSocio` termina en `/vender`.
- Lint: la regla `react-hooks/set-state-in-effect` no permite `setState` síncrono dentro de un `useEffect`. Usa estado derivado, `useSyncExternalStore` o setState dentro de `.then`.
- Estilo, provisional hasta tener logo y colores oficiales: tema oscuro, fondo `brand-bg` `#0E0F0E`, superficie `brand-surface`, primario verde `#2FBF71`, texto `brand-text`, secundario `brand-muted`. Colores de socio: `socio-negro` y `socio-verde` (`<InsigniaSocio clave>`). Fuentes: Archivo (`font-sans`) y Anton (`font-display`, títulos en mayúsculas). Clases: `campo`, `etiqueta`, `btn` + `btn-primario|btn-neutro|btn-peligro|btn-chico`, `tarjeta`, `cifra`. Confirmaciones con `useConfirmar()`, nunca `window.confirm`.
- Alias de import: `@/*` → `src/*`.

## 8. Despliegue (servidor compartido con Koala)

Es obligatorio y viene del documento original del cliente. Se completa en la Fase 5:

- Proxy Caddy compartido en `~/proxy`. Ya está escrito en `C:\Saul\KoalaDreams\deploy\proxy-compartido\` y documentado en `C:\Saul\KoalaDreams\PUBLICAR.md` §11.
- Dominio: **tenis-pos.duckdns.org**. `/api/*` va a `tenis-backend:8000` y todo lo demás a `tenis-frontend:3000`.
- Sin `ports:` en producción. La BD nunca entra a la red `proxy`. Contenedores `tenis_db`, `tenis_api`, `tenis_web` y `tenis_respaldos`.
- Memoria: la app en marcha debe quedar por debajo de ~500 MB y el build por debajo de ~2 GB. Los dos proyectos se actualizan uno a la vez.
- `TZ=America/Mexico_City` en todos los contenedores.
- Pendiente para la Fase 5: `deploy/respaldar.sh`, `deploy/actualizar.sh` (respaldo, git pull, up -d --build y espera a `/health`) y `PUBLICAR.md`.
- Si cambian puertos, alias o rutas, avisa al usuario: hay que ajustar el bloque de tenis en `~/proxy/Caddyfile` y en el `Caddyfile` del proxy compartido de Koala.

## 9. Forma de trabajo

- Commits solo cuando el usuario lo pida, con versionado `TenisV0.x.y`. Cada fase cierra en una versión menor.
- Mantén `ruff`, `tsc`, `eslint` y `next build` sin errores ni avisos.
- Comisiones de tarjeta (Fase 2): `comisiones-tarjeta.md` tiene la regla y los casos de prueba. Las tasas van en una tabla configurable.
