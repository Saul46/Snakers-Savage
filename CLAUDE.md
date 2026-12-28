# Snakers Savage POS — Memoria del proyecto

Fuente única de contexto para hacer cambios. Si cambias la arquitectura, un contrato de la API o una regla de negocio, **actualiza este archivo en el mismo commit**.

## 1. Qué es

Es el punto de venta de una tienda de tenis en México: moneda MXN e IVA del 16 %. Es una PWA pensada para celular y escritorio. Toda la UI, los mensajes de error (`detail`) y los nombres de dominio van **en español**.

- **Socios:** NEGRO (Saúl) y VERDE. Cada par del inventario pertenece a uno de los dos.
- **Usuarios:** los socios tienen rol ADMIN y ven todo. Los vendedores tienen rol VENDEDOR y solo ven el lugar que tienen asignado: el Local o su tianguis.
- **Reglas de negocio y fases:** `docs/PLAN-DESARROLLO.md`. Es la fuente de verdad del negocio.
- **Planes de implementación:** `docs/superpowers/plans/`.
- **Estado:** la Fase 0 (cimientos) terminó en `TenisV0.1.1`, la Fase 1 (catálogo e inventario) en `TenisV0.2.0`, la Fase 2 (ventas) en `TenisV0.3.0` la Fase 3 (corte y dashboard) en `TenisV0.4.0` y la Fase 4 (tianguis) en `TenisV0.5.0`. Sigue la Fase 5: publicación y arranque.

El dueño es el mismo cliente de **Koala Dreams POS** (`C:\Saul\KoalaDreams`), pero son negocios y sistemas distintos: no compartas BD, usuarios ni código en tiempo de ejecución. Koala sirve de referencia: **léelo, no lo modifiques**, y copia lo que haga falta.

## 2. Stack y estructura

```
docker-compose.yml           Producción en el servidor compartido: db + backend + frontend (+ respaldos, perfil "produccion").
                             Volumen fotos_data montado en /data/fotos del backend (fotos de modelos).
                             Sin `ports:`. Backend y frontend van en la red externa "proxy" con alias tenis-backend:8000 y tenis-frontend:3000.
docker-compose.override.yml  Desarrollo (se aplica solo con `docker compose up`): API en 127.0.0.1:8001 con --reload y código montado,
                             BD en 127.0.0.1:5434. El frontend queda apagado (se corre con npm run dev en :3001). La red "proxy" es local.
.env / .env.example          Credenciales (.env NO se versiona)
scripts/verificar.ps1        ruff + alembic check + pytest (en el contenedor) + tsc + eslint + next build
.claude/launch.json          Configuración "frontend" (npm run dev en :3001) para la vista previa
docs/                        PLAN-DESARROLLO.md (negocio y fases), superpowers/plans/ (planes por fase)
backend/                     Python 3.11, FastAPI 0.111, SQLAlchemy 2.0, Pydantic 2.7, PyJWT, bcrypt, Alembic 1.13, Pillow, openpyxl
  Dockerfile                 Usuario no root `tenis`, 1 worker, --proxy-headers --forwarded-allow-ips "*". ARG INSTALL_DEV=true → pytest/ruff
  app/config.py              settings (DATABASE_URL, JWT_SECRET_KEY ≥ 32, ADMIN_INITIAL_PASSWORD, FRONTEND_ORIGINS, MEDIA_DIR=/data/fotos). Sin las dos primeras no arranca
  app/tallas.py              TALLAS (2 a 9, de medio en medio), validar_talla(), texto_talla(). Única fuente de tallas en el backend
  app/database.py            engine, SessionLocal, Base, get_db()
  app/models.py              Todos los modelos y enums
  app/schemas.py             Todos los schemas Pydantic (validaciones con PydanticCustomError en español)
  app/security.py            bcrypt, JWT, get_current_user, require_admin, limitador de login en memoria
  app/seeds.py               sembrar(db): socios NEGRO/VERDE, ubicación "Local", tasas de tarjeta y parámetros de cobro si faltan,
                             admin si no hay usuarios. Idempotente
  app/migraciones.py         upgrade head al arrancar
  app/main.py                lifespan (migraciones → semillas), CORS, 422 en español, headers de seguridad, routers
  app/services/fotos.py      guardar_foto (Pillow → WebP de 800 px máx., nombre uuid), ruta_foto, borrar_foto
  app/services/inventario.py sumar_existencia (ÚNICA forma de mover existencias), registrar_entrada, ajustar_existencia, tabla_inventario,
                             ids_de_ubicacion (un tianguis + las ubicaciones de sus eventos: lo usan TODOS los filtros por ubicación)
  app/services/tianguis.py   crear_tianguis, cambiar_activa, crear_evento, editar_evento, evento_abierto, obtener_evento (bloquear=True → FOR UPDATE),
                             exigir_abierto, traspasar (mercancía nueva → evento, sin tocar el Local),
                             cerrar_evento (lo que sobra → Local)
  app/services/comisiones.py calcular_comision, repartir_proporcional, repartir_igual, cargar_tasas (puras salvo la última)
  app/services/asignacion.py asignar_par: la regla "uno y uno" (PLAN-DESARROLLO §2.1), con SELECT … FOR UPDATE
  app/services/ventas.py     registrar_venta, cancelar_venta (también cancela las diferencias de sus cambios), disponibles,
                             ubicacion_de_venta, modelos_disponibles
  app/services/cambios.py    cambiar_par (el cliente regresa un par y se lleva otro), ventas_cambiables
  app/texto.py               sin_acentos (búsquedas sin acentos ni mayúsculas)
  app/services/reportes.py   hoy (current_date de la BD), limites_dia, corte_del_dia, mi_corte, cerrar_caja, rango_periodo, resumen_socios,
                             resumen_evento, reporte_tianguis
  app/services/excel.py      libro_reporte → bytes (.xlsx con hojas Resumen, Ventas y Cortes)
  app/routers/               salud.py, auth.py (login, me, change-password), usuarios.py (admin de usuarios), catalogos.py,
                             modelos.py (/modelos y /fotos), entradas.py, inventario.py (/inventario, /inventario/ajustes, /bitacora),
                             cobro.py (/config), ventas.py, cortes.py, reportes.py (/reportes/socios, /tianguis y /excel), eventos.py
  app/migrations/versions/   0001_base, 0002_token_version, 0003_catalogo_inventario, 0004_ventas, 0005_cortes, 0006_tianguis,
                             0007_traspasos, 0008_cambios
  tests/                     pytest contra tenis_pos_test (se recrea en cada corrida; conftest.py)
frontend/                    Next.js 16.5.0 (App Router), React 19.3, Tailwind v4, TypeScript, lucide-react
  AGENTS.md                  ¡Next 16 tiene cambios incompatibles! Lee node_modules/next/dist/docs/ antes de usar APIs de Next
  Dockerfile                 Multi-etapa, output standalone, usuario no root `tenis`
  src/app/                   layout.tsx, globals.css, manifest.ts, icon.png, apple-icon.png, page.tsx (/), login/, vender/, usuarios/,
                             modelos/, entradas/, inventario/, ventas/, corte/, ajustes/, tianguis/ y tianguis/[id]/
  src/lib/                   api.ts (único fetch; api.subir para multipart, api.descargar para archivos), session.ts, hooks.ts (useApi, useToast, useHoy), types.ts,
                             rutas.ts (RUTAS), format.ts (formatMXN, formatFechaHora, NOMBRE_*), constants.ts (TALLAS, igual que app/tallas.py),
                             cobro.ts (estimarComision, la misma fórmula del backend), fechas.ts (períodos del dashboard)
  src/context/AuthContext.tsx  Sesión (useSyncExternalStore sobre localStorage), guardas de ruta y revalidación con /auth/me
  src/components/            AppShell (menú lateral + barra inferior), ui.tsx (Modal, Toast, AlertaError, Campo, Vacio, Cargando,
                             Insignia, InsigniaSocio, Segmentado, Chips, Buscador, TituloSeccion, Heroe, BarraAccion, useConfirmar),
                             Marca (Sello "SS" y nombre, provisional), Dibujos (Suela, CajaVacia), SelectorPago (forma de pago con íconos),
                             FotoModelo (foto o iniciales de la marca), FiltroDueno (de quién se ven los datos), CapturaPares (modelo × talla × socio, para Entradas y para armar un evento), BuscadorModelo (catálogo, o `ruta="/ventas/modelos"` en Vender), TicketVenta (un ticket del feed),
                             TablaInventario (modelos × tallas, Negro arriba y Verde abajo; en celular, tarjetas con solo las tallas que hay),
                             CambioPar (FormCambio y VentasParaCambio: el cambio de un par, para Vender y Ventas)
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

Enums: `RolUsuario` ADMIN|VENDEDOR · `TipoUbicacion` LOCAL|TIANGUIS|EVENTO · `EstadoEvento` ABIERTO|CERRADO · `MetodoPago` EFECTIVO|TARJETA|TRANSFERENCIA · `MotivoAsignacion` UNICO|ALTERNA|INICIO_MAS|VOLADO|CAMBIO (renglón que solo cobra la diferencia de un cambio: no es un par) · `EstadoVenta` ACTIVA|CANCELADA.

| Tabla | Campos | Notas |
|---|---|---|
| `socios` | clave (NEGRO/VERDE, única), nombre | Sembrados al arrancar |
| `ubicaciones` | nombre (único), tipo, activa | **Lugares fijos**: el Local (sembrado) y cada tianguis. Además, cada evento crea una ubicación tipo EVENTO ("<tianguis> dd/mm/aaaa") donde vive su inventario; `GET /ubicaciones` no las lista. El Local no se desactiva; un tianguis con evento abierto tampoco (409) |
| `eventos_tianguis` | tianguis_id, ubicacion_id (única), fecha, precio > 0, estado, nota, creado_en/por, cerrado_en/por | Único por (tianguis, fecha) y **un solo ABIERTO por tianguis** (índice parcial). El precio del evento es el `precio_lista` de sus ventas |
| `traspasos` / `traspaso_detalle` | evento, fecha, usuario, total_pares / modelo, talla, socio, cantidad > 0 | Mercancía **nueva** que entra directo al evento, todo o nada. **No se descuenta del Local** ni se revisa su existencia (el nombre "traspaso" es histórico); al Local solo entra lo que sobra, al cerrar |
| `usuarios` | username (único, minúsculas, sin espacios), nombre (≥ 2 letras sin contar espacios), password_hash (bcrypt), rol, socio_id, ubicacion_id, activo, token_version, creado_en | CHECK: VENDEDOR tiene ubicación y no tiene socio; ADMIN no tiene ubicación (su socio es opcional: `admin` no tiene). Nunca se borran: se desactivan |
| `modelos` | marca, nombre (modelo y color), precio_local Numeric(10,2) > 0, foto (nombre del archivo), activo, creado_en | Único por (marca, nombre); el duplicado se busca sin mayúsculas → 409. Nunca se borran: se desactivan. `foto_url` = `/api/v1/fotos/<archivo>` |
| `existencias` | modelo_id, talla Numeric(3,1), socio_id, ubicacion_id, cantidad | Única por (modelo, talla, socio, ubicación); CHECK `cantidad >= 0`. **Solo se mueve con `sumar_existencia`**: upsert si suma, UPDATE si resta; si quedaría negativa lanza `ExistenciaNegativa`. **Orden de bloqueo global (modelo, talla, socio)**: ventas, cancelaciones, entradas, traspasos y cierres mueven filas en ese orden para no trabarse entre sí. Lo que toca un evento (venta, cancelación, traspaso, cierre) bloquea **primero la fila del evento** y luego las existencias |
| `entradas` / `entrada_detalle` | fecha, usuario, ubicación (siempre el Local), nota, total_pares / modelo, talla, socio, cantidad > 0 | Todo o nada: modelo inexistente → 404, desactivado → 422, y no se guarda ningún renglón |
| `bitacora` | fecha, usuario, accion, detalle JSONB | `AJUSTE_INVENTARIO` con modelo, talla, socio, ubicación, antes, después y motivo. `CANCELACION_VENTA` con venta_id, total, motivo y pares (modelo, talla, socio). `CIERRE_CAJA` con corte_id, fecha, ubicación, esperado, contado y diferencia. `CAMBIO_PAR` con cambio_id, venta_id, ubicación, sale y entra (modelo, talla, socio), diferencia, venta_diferencia_id y motivo. `CIERRE_EVENTO` con evento_id, evento y regresados {NEGRO, VERDE} (el resumen del evento lee de aquí lo regresado) |
| `tasas_tarjeta` / `parametros_cobro` | clave, nombre, orden, tasa_msi Numeric(6,4) / clave, valor Numeric(6,4) | Sembradas: regular 0, msi3 0.0457, msi6 0.0757, msi9 0.1107; comision_base_pct 0.03, cargo_fijo 1.00, iva_comision 0.16. Se cambian con `PUT /config/...` |
| `ventas` | fecha, usuario, ubicación, metodo_pago, modalidad_tarjeta (FK a tasas), total, total_promocion, comision_total, estado, cancelada_en/por, motivo_cancelacion | CHECK: TARJETA ⇔ hay modalidad. Nunca se borran: se cancelan completas |
| `venta_renglones` | venta, modelo, talla, socio, motivo, precio_lista, precio > 0, comision, neto | Un renglón por par. Guarda el dinero tal como quedó al vender |
| `cambios` | fecha, usuario, ubicación (donde se cambió), venta, renglón, sale_modelo/talla/socio, entra_modelo/talla/socio, diferencia, venta_diferencia (null si no hubo), motivo | El renglón original pasa a ser el par nuevo (su precio no cambia). La diferencia es una venta aparte con un renglón CAMBIO. **Los conteos de pares excluyen los renglones CAMBIO** (`_cuenta_pares` en reportes.py); el bruto sí los suma |
| `cortes` | fecha (Date), usuario, ubicación (la asignada; ADMIN → Local), creado_en, efectivo_esperado, efectivo_contado, diferencia, totales JSONB, nota | Único por (usuario, fecha): cada quien cierra su caja una vez al día (409 si repite). Esperado = efectivo de sus ventas activas de hoy; diferencia = contado − esperado |

Tallas: 2 a 9 de medio en medio (15), sin dama/caballero. Viven en `app/tallas.py` y `frontend/src/lib/constants.ts`; en JSON viajan como texto ("4", "4.5").

Dinero: `Numeric(10,2)` ↔ `Decimal`, nunca float. En JSON viaja como texto; el frontend usa `formatMXN()`.

Fechas: las ventas se guardan en hora local de Ciudad de México (la BD usa `America/Mexico_City`). Un día es `[fecha 00:00, fecha+1 00:00)` y "hoy" sale de `current_date` de la BD, nunca del reloj de Python. La semana va de lunes a domingo. Los reportes cuentan solo ventas ACTIVAS; el corte muestra las canceladas aparte y, si una venta en efectivo se cancela después del cierre, "vendido después del cierre" queda negativo.

Ventas: `registrar_venta` hace todo en una transacción. Ordena los renglones por (modelo, talla) para que dos tickets tomen los bloqueos en el mismo orden; por cada par llama a `asignar_par` (bloquea las existencias de esa talla con `FOR UPDATE` en orden de socio y usa `populate_existing`), descuenta 1 con `sumar_existencia` y hace flush para que el siguiente par vea la alternancia. Si un par no tiene existencia → `SinExistencia` (409 que nombra el par) y no se guarda nada. Con promoción, el total se reparte igual (`repartir_igual`); con tarjeta, la comisión del ticket se reparte según el precio de cada renglón (`repartir_proporcional`). Los centavos sobrantes van al último renglón. Dónde se vende lo decide `ubicacion_de_venta`: el ADMIN en el Local o en el evento abierto que mande (`evento_id`); el vendedor del Local en el Local; el de tianguis en el evento abierto de su tianguis (sin evento → 409 "No hay un tianguis abierto en …"). En un evento el precio de lista es el del evento y la alternancia empieza desde cero. Cancelar una venta de un evento cerrado regresa el par al Local.

Cambios (PLAN-DESARROLLO §2.7): `cambiar_par` bloquea la venta, luego el evento del lugar del cambio y luego las existencias en orden (modelo, talla): regresa el par a su dueño en el lugar del cambio y saca el nuevo con `asignar_par`. El renglón se reescribe con el par nuevo y conserva su dinero. Si el precio de lista del par nuevo (el del lugar del cambio) es mayor que el `precio_lista` del renglón, crea una venta de diferencia con un renglón CAMBIO que no mueve inventario; si cuesta menos, no devuelve nada.

Fotos: se suben a `/data/fotos` (volumen `fotos_data`; respaldarlo en la Fase 5 junto con la BD). Solo JPG, PNG o WebP, de hasta 5 MB (más → 413) y 60 megapíxeles (más → 422); se guardan como WebP de 800 px máx. Reemplazar la foto borra la anterior. El frontend las reduce a 1600 px en JPEG antes de subirlas (`lib/imagen.ts`), porque las cámaras de 48-50 MP pasan de 5 MB. `subir_foto` es `def` (threadpool) para no congelar al único worker.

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
| GET `/ubicaciones` | usuario | Lugares fijos (sin las ubicaciones de eventos) |
| POST `/ubicaciones` · PUT `/ubicaciones/{id}` · POST `/ubicaciones/{id}/desactivar` · `/activar` | admin | Alta y renombre de tianguis `{nombre}` (nombre repetido → 409) |
| GET/POST `/eventos?tianguis_id=&estado=` · GET/PUT `/eventos/{id}` | admin | `{tianguis_id, fecha, precio, nota?}` / `{precio?, nota?}`. Abiertos primero. Otro abierto en ese tianguis o misma fecha → 409 |
| POST/GET `/eventos/{id}/traspasos` · GET `/eventos/{id}/inventario` | admin | Agrega pares nuevos al evento (no salen del Local): `{renglones: [{modelo_id, talla, negro, verde}]}` (1 a 200; 0 + 0 o repetido → 422). Evento cerrado → 409 |
| POST `/eventos/{id}/cerrar` · GET `/eventos/{id}/resumen` | admin | `{evento, regresados}` / `{evento, por_socio: {llevados, vendidos, regresados, en_evento, entraron_por_cambio, salieron_por_cambio, bruto, comision, neto}, tickets, por_metodo, total}`. `vendidos` usa el par como se vendió (el `sale_*` del primer cambio del renglón); el dinero, el dueño actual. llevados + entraron = vendidos + salieron + regresados + en_evento |
| GET `/socios` | admin | NEGRO y VERDE |
| GET `/modelos?activos=true&q=` · GET `/modelos/{id}` | admin | Catálogo completo. `q` busca en marca y nombre sin acentos ni mayúsculas (`app/texto.py` `sin_acentos`). El vendedor nunca lo ve |
| POST `/modelos` · PUT `/modelos/{id}` · POST `/modelos/{id}/activar` · `/desactivar` | admin | `{marca, nombre, precio_local}`. Duplicado → 409 |
| POST `/modelos/{id}/foto` | admin | Multipart, campo `archivo`. No imagen → 422; más de 5 MB → 413 |
| GET `/fotos/{archivo}` | público | WebP con caché de un año (`immutable`) |
| POST `/entradas` · GET `/entradas?limite=` · GET `/entradas/{id}` | admin | `{nota?, renglones: [{modelo_id, talla, total, negro, verde}]}`. Si negro + verde ≠ total, o si se repite un modelo y talla → 422 |
| GET `/inventario?ubicacion_id=&socio=&q=&solo_con_existencia=true` | admin | Una fila por modelo: `{modelo, celdas: {"2": {NEGRO, VERDE}, …las 15}, total_negro, total_verde}`. Sin ubicación suma todas |
| POST `/inventario/ajustes` | admin | `{modelo_id, talla, socio_clave, ubicacion_id, cantidad_nueva ≥ 0, motivo ≥ 3}` → `{antes, despues}`. Igual a la actual → 400. En un tianguis → 422; en un evento cerrado → 409 (en uno abierto bloquea primero el evento). Queda en la bitácora |
| GET `/bitacora?accion=&limite=` | admin | Más recientes primero |
| GET `/config/cobro` · PUT `/config/tasas/{clave}` · PUT `/config/parametros/{clave}` | admin | `{parametros, tasas}` / `{tasa_msi}` (0 ≤ x < 1) / `{valor}` (0 ≤ x < 100). Clave inexistente → 404 |
| POST `/ventas` | usuario | `{evento_id? (solo socio), metodo_pago, modalidad_tarjeta?, total_promocion?, renglones: [{modelo_id, talla, precio?}]}` (1 a 50). El ADMIN recibe `VentaOut`; el VENDEDOR, `VentaVendedorOut` (sin socio, motivo, comisión ni neto). Sin existencia → 409; modelo desactivado → 422 |
| GET `/ventas/disponibles?modelo_id=&evento_id=` | usuario | `{"2": n, …las 15}` en el lugar del usuario, sumando a los dos socios |
| GET `/ventas/modelos?q=&evento_id=` | usuario | El buscador de Vender: modelos activos con al menos un par en el lugar donde vende quien llama (el del tianguis, solo lo del evento). Sin evento abierto → 409 |
| GET `/ventas/existencias?q=&talla=&evento_id=` | usuario | `{lugar, modelos: [{modelo, precio, tallas: {las 15}, total}]}`: lo que hay donde vende quien llama, sumando a los dos socios (nunca dice de quién es). `talla` deja los modelos con al menos un par de esa talla; talla inexistente → 422. Tianguis sin evento abierto → 409 |
| GET `/ventas/lugar?evento_id=` | usuario | `{ubicacion, evento: {id, nombre, precio} \| null}`: dónde vende quien llama (sin socios) |
| GET `/ventas?despues_de=&ubicacion_id=&limite=50` · GET `/ventas/{id}` | admin | Feed, más recientes primero. Con `despues_de`, solo las de id mayor (la pantalla consulta cada 3 s) |
| GET `/ventas/cambiables?q=&fecha=` | usuario | Ventas activas que se pueden cambiar (el vendedor, solo las de su lugar, sin socios): sin `fecha`, las de los últimos 30 días; con `fecha`, las de ese día, aunque sea más vieja (futura → 422). Busca por modelo |
| POST `/ventas/{id}/renglones/{renglon_id}/cambio` | usuario | `{modelo_id, talla, motivo ≥ 3, evento_id? (solo socio), metodo_pago?, modalidad_tarjeta?}` → `{id, diferencia, venta_diferencia_id}`. Si el nuevo cuesta más y no hay método → 422 "Elige cómo se paga la diferencia de $…". Venta cancelada → 409; renglón de diferencia → 422; vendedor con venta de otro lugar → 403; sin existencia → 409 sin mover nada |
| POST `/ventas/{id}/cancelar` | admin | `{motivo ≥ 3}`. Regresa cada par a su dueño (el que se llevó el cliente, si hubo cambio), cancela las diferencias de sus cambios y lo anota en la bitácora. Ya cancelada → 409; una diferencia sola → 409 |
| GET `/cortes/hoy` · POST `/cortes` | usuario | Mi caja de hoy (`CorteMioOut`, sin comisión: también es la vista del vendedor) / cerrarla con `{efectivo_contado ≥ 0, nota?}` → `CorteOut`. Segundo cierre del día → 409 |
| GET `/cortes/dia?fecha=&ubicacion_id=&usuario_id=` · GET `/cortes?desde=&hasta=&usuario_id=` | admin | Una fila por usuario (`ubicaciones`: donde vendió y la de su cierre). Con filtro de lugar, las ventas son las de ese lugar, pero el cierre y "vendido después del cierre" son de toda su caja del día con totales por método, comisión, canceladas y su cierre, más los totales / los cierres registrados |
| GET `/reportes/socios?periodo=dia\|semana\|mes&fecha=&ubicacion_id=` | admin | Pares, bruto, comisión y neto de NEGRO y VERDE, más `por_dia` con todos los días del período (sin `fecha`, hoy) |
| GET `/reportes/tianguis?desde=&hasta=` | admin | `{tianguis: [{id, nombre, eventos, pares, bruto}], modelos: [10 que más pares venden en eventos]}`. Máximo 366 días |
| GET `/reportes/excel?desde=&hasta=&ubicacion_id=` | admin | `.xlsx` (máximo 366 días; si no, 422). El dinero va como número con formato de pesos |

Errores: `HTTPException` con `detail` en español. `ExistenciaNegativa` (y su hija `SinExistencia`) se convierte en 409 en `main.py`. Los 422 también traen `detail` como **texto**. Si agregas un `PydanticCustomError`, registra su tipo en `_TIPOS_PROPIOS` (`main.py`) para que su mensaje llegue tal cual; si no, se verá "no es válido".

## 6. Reglas de seguridad

- Al VENDEDOR **nunca** se le envía de qué socio es un par, ni costos ni comisiones: se ocultan **en el servidor** con schemas aparte (`VentaVendedorOut`), y `test_vendedor_no_recibe_socio_ni_comision` revisa todas las llaves de la respuesta.
- El limitador de login vive en memoria: un solo worker de uvicorn.
- CORS por `FRONTEND_ORIGINS`. En producción, mismo dominio.
- Swagger queda fuera de `/api`, así que el proxy no lo publica.

## 7. Frontend: convenciones

- Todas las páginas son `"use client"`, una por módulo, envueltas en `<AppShell title subtitle subtitleMovil acciones>` (`subtitle` solo se ve en escritorio y `subtitleMovil` solo en celular). Lo compartido vive en `src/lib/` y `src/components/`: no redefinas tipos, fetch ni modales en una página.
- `api.get/post/put/del<T>(ruta)` con la ruta sin `/api/v1`. Ante un 401 (salvo en el login) borra la sesión y AuthProvider redirige a `/login`. En los `catch` usa `mensajeError(err, "...")`.
- `useApi<T>(ruta | null)` → `{datos, error, cargando, recargar}`. Con `null` no hace la petición.
- Sesión: `localStorage` `tenis_token` / `tenis_user`, evento `tenis:sesion`. `useAuth()` → `{user, token, esSocio, initialized, login, logout}`. AuthProvider revalida con `/auth/me` al cargar y al volver a la pestaña.
- Rutas: **agrégalas solo en `RUTAS`** (`lib/rutas.ts`), con `soloSocio` si corresponde. Inicio: socio → `/`, vendedor → `/vender`. Un vendedor que entra a una ruta `soloSocio` termina en `/vender`. Para todos: `/vender` y `/corte` (mi caja de hoy; el socio además ve los cortes de cualquier día). Solo para vendedores (`soloVendedor`): `/existencias` (qué tallas quedan de cada modelo en su lugar, con filtro por talla; el socio usa Inventario). Solo para socios: `/` Resumen (dashboard por socio con día/semana/mes y exportar a Excel), `/ajustes` (tasas de tarjeta; también con un enlace desde el Resumen), `/tianguis` (eventos, lugares y reporte) y `/tianguis/[id]` (armar, inventario, resumen y cierre del evento), y `/ventas` (con filtro de lugar) (feed en vivo: cada 3 s pide `despues_de` = último id − 20 y reemplaza por id, porque una venta lenta puede guardarse después de otra con id mayor; así también se ven las cancelaciones recientes. Recarga todo al volver a la pestaña), `/inventario` (solo se corrige en el Local), `/entradas`, `/modelos` y `/usuarios`. Las rutas anidadas cuentan como su padre (`esRutaActiva`). Barra inferior móvil: el socio ve las rutas sin `masMenu` (Inicio, Vender, Ventas, Inventario, Tianguis) y un botón **Más** con las demás; el vendedor ve todas las suyas. Con `cacheComponents`, `AuthProvider` va dentro de un `<Suspense>` en el layout raíz para que las rutas dinámicas (`/tianguis/[id]`) prerendericen.
- Lint: la regla `react-hooks/set-state-in-effect` no permite `setState` síncrono dentro de un `useEffect`. Usa estado derivado, `useSyncExternalStore` o setState dentro de `.then`.
- Gráficas: carga la skill `dataviz` antes de dibujar una. Las barras usan `grafica-negro` (#3F55A6, tinta índigo) y `grafica-verde` (#1F9D5C), validadas sobre blanco: el negro puro se lee como gris en una gráfica.
- Estilo, provisional hasta tener logo y colores oficiales: **tema claro de alto contraste** (se lee al sol en el tianguis) con los patrones de Koala e identidad propia (`docs/superpowers/specs/2026-12-27-rediseno-visual-design.md`). Fondo `brand-bg` `#EEF2F7`, tarjetas `brand-surface` blancas, texto `brand-text` `#151A22`, secundario `brand-muted` `#525D6E`. **Marino** `brand-dark` `#14264B`: menú lateral (la pestaña activa se funde con la página), títulos, `<Heroe>` y `<BarraAccion>`. **Azul** `brand-primary` `#1F5FD6` (hover `#1A4FB5`, suave `#E7EEFC`): botones y selección. **Naranja** `brand-accent` `#FF8A1F`: acento, siempre con texto marino encima, nunca blanco (`brand-accent-suave` con `brand-accent-texto` para avisos). Ni verde ni negro como marca: son los colores de los socios; errores con `peligro` / `peligro-suave`. Colores de socio: `socio-negro` (tinta) y `socio-verde`, siempre con el nombre escrito (`<InsigniaSocio clave>`). Fuentes: Archivo (`font-sans`, base 15 px) y Nunito (`font-display`, 800) para títulos y cifras grandes, **sin mayúsculas forzadas**. Clases: `campo`, `etiqueta`, `btn` + `btn-primario|btn-acento|btn-suave|btn-neutro|btn-peligro|btn-peligro-fuerte|btn-chico`, `tarjeta`, `titulo-seccion`, `cifra`. No uses colores sueltos (`text-black`, `red-300`, `white/10`): usa los tokens. En Vender, cada talla es una "etiqueta de caja": número grande, pares que quedan y un contador naranja con lo que ya va en el ticket. Confirmaciones con `useConfirmar()`, nunca `window.confirm`. `<Heroe>` va una vez por página con la cifra principal, y dentro de él o de `<BarraAccion>` el botón es `btn-acento`. Vender usa `contents` en celular para que la barra de cobro siga a la vista desde el buscador; en escritorio el ticket va a la derecha. Los tickets de Ventas son `<details>`: una línea que se abre.
- **Celular y escritorio son diseños distintos** (corte en `md`, 768 px, donde aparece el menú lateral). El de escritorio le gusta al dueño: lo del celular se cambia solo con clases `max-md:` / `md:hidden` o en el bloque `width < 48rem` de `globals.css`, sin mover el escritorio. En celular: campos de 16 px (si no, el iPhone hace zoom), filtros en una fila que se desliza (`fila-filtros`), tarjetas sin borde, títulos de sección sin ícono y Ventas agrupadas por día. En Vender solo salen las tallas que hay, y el ticket, el pago y la barra aparecen con el primer par. Cerrar sesión va en **Más** (socio) o en las iniciales del encabezado (vendedor).
- **Cada socio ve primero lo suyo.** `useDueno()` y `<FiltroDueno>` (`components/FiltroDueno.tsx`) dan el filtro "Lo mío · el otro socio · Los dos" de Resumen, Ventas, Inventario e inventario del evento. Empieza en el socio de la sesión (`user.socio`); quien no es de ningún socio (`admin`) empieza en "Los dos". Lo propio va en grande y lo general en chico y al final ("En general" en el Resumen). Es solo orden de la vista, no un permiso: los dos socios ven todo. En Ventas, un ticket compartido sale en lo de cada uno con su parte del total y la insignia "Con Negro/Verde"; al abrirlo están todos los pares. El Excel siempre lleva a los dos.
- Fotos: `<FotoModelo modelo className>` usa `<img>` con `API_BASE` delante (las fotos ya vienen reducidas; no uses next/image).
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
- Comisiones de tarjeta: `comisiones-tarjeta.md` tiene la regla y los casos de prueba (`test_comisiones.py`). Las tasas viven en `tasas_tarjeta` y `parametros_cobro` y se editan en `/ajustes`. La estimación del frontend (`lib/cobro.ts`) debe seguir la misma fórmula que `services/comisiones.py`.
