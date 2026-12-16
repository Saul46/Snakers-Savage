# POS tienda de tenis — instrucciones para Claude Code

> Copia este archivo a la raíz del proyecto de tenis con el nombre `CLAUDE.md`. Claude Code lo lee al abrir la carpeta.
> Origen: `C:\Saul\KoalaDreams\deploy\pos-tenis-CLAUDE.md` (escrito el 2026-12-12). Cuando el proyecto avance, actualiza este
> archivo con su arquitectura real, como hace `C:\Saul\KoalaDreams\CLAUDE.md`.

## 1. Contexto

- Sistema de punto de venta para una **tienda de tenis** en México (moneda MXN, IVA 16 %). Toda la UI, los mensajes de error y los nombres de dominio van **en español**.
- El dueño es el **mismo cliente** de *Koala Dreams POS* (colchonería), proyecto hermano en `C:\Saul\KoalaDreams`. Son **negocios y sistemas distintos**: no compartas base de datos, usuarios ni código en tiempo de ejecución.
- Los dos sistemas se publicarán en **el mismo servidor** (OVHcloud VPS, 4 GB de RAM) detrás de **un proxy Caddy compartido**. Las reglas de la §3 son **obligatorias** para que este proyecto quepa ahí.
- Los requisitos del negocio (qué vende, cómo cobra, qué reportes quiere) se le preguntan al usuario. **No los inventes**: lo de la §5 son sugerencias para confirmar.

## 2. Stack recomendado

Usa el **mismo stack que Koala Dreams**. Así el mantenimiento, el despliegue y lo aprendido sirven para los dos:

- Backend: Python 3.11, FastAPI, SQLAlchemy 2.0, Pydantic 2, Alembic (migraciones, nunca `create_all`), PyJWT, bcrypt, pytest, ruff.
- Base de datos: PostgreSQL 15. Dinero en `Numeric(10,2)` ↔ `Decimal`; jamás `float` para dinero.
- Frontend: Next.js (App Router) + React + TypeScript + Tailwind, como PWA usable en celular y escritorio. **Antes de usar APIs de Next, lee `node_modules/next/dist/docs/`**: la versión 16 tiene cambios incompatibles.
- Todo en Docker Compose.

Para ver cómo resolvió algo Koala Dreams (estructura, seguridad, tests, recibos, comisiones), **lee** `C:\Saul\KoalaDreams` (sobre todo su `CLAUDE.md`). Úsalo como referencia, **no lo modifiques** desde este proyecto, y copia el código que haga falta en lugar de importarlo de allá.

## 3. Despliegue en el servidor compartido (obligatorio)

Arquitectura en el servidor:

```
Internet ──► proxy compartido (~/proxy, Caddy, puertos 80/443)
               ├── pos.koaladreams.mx      ──► koala-frontend / koala-backend   (~/koala)
               └── pos.<dominio-tenis>     ──► tenis-frontend / tenis-backend   (~/tenis)
             red externa de Docker "proxy": solo frontends y APIs; cada base de datos queda en la red privada de su proyecto
```

El proxy ya está escrito en `C:\Saul\KoalaDreams\deploy\proxy-compartido\` (y documentado en `C:\Saul\KoalaDreams\PUBLICAR.md` §11). Su `Caddyfile` ya tiene un bloque para tenis que espera **exactamente** esto:

| Requisito | Valor |
|---|---|
| Alias del frontend en la red `proxy` | `tenis-frontend`, puerto **3000** |
| Alias de la API en la red `proxy` | `tenis-backend`, puerto **8000** |
| Rutas | La API responde bajo **`/api/...`** (p. ej. `/api/v1/...`); todo lo demás es el frontend |
| URL de la API en el frontend | **Mismo dominio** (rutas relativas `/api/v1/...`; con Next: `NEXT_PUBLIC_API_URL=""` en el build) |
| Health check | `GET /api/v1/health` → `{"status":"ok"}` (503 si la BD no responde) |

Reglas:

1. **Sin proxy propio y sin publicar puertos** en producción: nada de `ports:` en el compose de producción (ni 80/443 ni 3000/8000/5432). Solo el proxy compartido publica puertos.
2. **Nombres únicos**: `container_name` con prefijo **`tenis_`** (`tenis_db`, `tenis_api`, `tenis_web`, `tenis_respaldos`). Koala usa `colchoneria_*` y `proxy_caddy`: no los repitas.
3. **La base de datos nunca se une a la red `proxy`.**
4. Swagger (`/docs`, `/openapi.json`) no debe quedar público: como el proxy solo envía `/api/*`, deja la documentación fuera de `/api` (el default de FastAPI ya lo está).
5. El backend corre **detrás de un proxy**: uvicorn con `--proxy-headers --forwarded-allow-ips "*"`. El proxy manda la IP real del cliente en `X-Forwarded-For` (sirve para limitar intentos de login).
6. **Memoria**: la app en marcha debe quedar por debajo de ~500 MB y el build no debe pasar de ~2 GB. Un worker de uvicorn basta. Los dos proyectos se actualizan **uno a la vez**.
7. El `.env` no se versiona; versiona un `.env.example`. El backend **no arranca** sin `JWT_SECRET_KEY` (≥ 32 caracteres) ni `DATABASE_URL`.
8. Zona horaria `TZ=America/Mexico_City` en todos los contenedores.

Esqueleto de `docker-compose.yml` de producción (ajusta lo que haga falta, pero respeta alias, nombres y redes):

```yaml
services:
  db:
    image: postgres:15-alpine
    container_name: tenis_db
    restart: always
    environment:
      POSTGRES_USER: ${POSTGRES_USER:-admin}
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:?Define POSTGRES_PASSWORD en .env}
      POSTGRES_DB: ${POSTGRES_DB:-tenis_pos}
      TZ: America/Mexico_City
    volumes:
      - postgres_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U $${POSTGRES_USER} -d $${POSTGRES_DB}"]
      interval: 5s
      retries: 5

  backend:
    build: ./backend
    container_name: tenis_api
    restart: always
    environment:
      DATABASE_URL: postgresql://${POSTGRES_USER:-admin}:${POSTGRES_PASSWORD}@db:5432/${POSTGRES_DB:-tenis_pos}
      JWT_SECRET_KEY: ${JWT_SECRET_KEY:?Define JWT_SECRET_KEY en .env}
      TZ: America/Mexico_City
    depends_on:
      db:
        condition: service_healthy
    networks:
      default:
      proxy:
        aliases: [tenis-backend]

  frontend:
    build:
      context: ./frontend
      args:
        NEXT_PUBLIC_API_URL: ""
    container_name: tenis_web
    restart: always
    environment:
      TZ: America/Mexico_City
    networks:
      default:
      proxy:
        aliases: [tenis-frontend]

  respaldos:
    image: postgres:15-alpine
    container_name: tenis_respaldos
    # mismo patrón que C:\Saul\KoalaDreams\deploy\respaldar.sh: pg_dump diario a ./respaldos con rotación

volumes:
  postgres_data:

networks:
  proxy:
    external: true   # la crea el proxy compartido (~/proxy); arráncalo primero
```

Para desarrollo usa un `docker-compose.override.yml` que publique la API y la BD **solo en localhost** y en puertos que no choquen con Koala Dreams, que en esta PC usa **8000** (API), **5433** (Postgres) y **3000** (frontend). Sugerencia para tenis: API **8001**, Postgres **5434**, frontend **3001**. El puerto 5432 lo ocupa un PostgreSQL instalado en Windows. En desarrollo la red `proxy` no existe: declárala en el override como red normal (no `external`), o crea una vacía con `docker network create proxy`.

Incluye también:
- `deploy/respaldar.sh` y `deploy/actualizar.sh` como los de Koala Dreams, con los nombres `tenis_*`. `actualizar.sh` hace un respaldo previo, `git pull`, `docker compose up -d --build` y espera a `/health`.
- Un `PUBLICAR.md` breve que remita a `PUBLICAR.md` §11 de Koala Dreams para el proxy compartido.
- `.gitattributes` con `*.sh text eol=lf` (los scripts corren en Linux).

**Al terminar el despliegue**, si cambiaste puertos, alias o rutas, avisa al usuario: hay que ajustar el bloque de tenis en `~/proxy/Caddyfile` del servidor y en `C:\Saul\KoalaDreams\deploy\proxy-compartido\Caddyfile`.

## 4. Seguridad mínima (lo que Koala Dreams ya resolvió)

- Login con JWT (HS256, expiración ~12 h) y contraseñas con bcrypt. Roles **ADMIN** y **VENDEDOR**.
- Límite de intentos de login: 5 fallos por IP y usuario en 15 min → 429.
- Los usuarios **no se borran**: se desactivan, y su token deja de servir.
- Al VENDEDOR **no** se le envían costos, márgenes ni comisiones: se enmascaran **en el servidor**, no solo en la UI.
- Usuario `admin` inicial solo si la tabla está vacía, con contraseña de `ADMIN_INITIAL_PASSWORD` o aleatoria mostrada en los logs. Nunca contraseñas por defecto en el código.
- CORS restringido por variable de entorno; en producción, mismo dominio.
- Errores con `detail` en español, también los 422 de validación.

## 5. Negocio: sugerencias a confirmar con el usuario

Una tienda de tenis difiere de la colchonería sobre todo en el inventario:

- **Variantes**: un modelo (marca, nombre, género, precio) tiene variantes por **talla** (MX/US, con medios números) y a veces **color**. El stock y el SKU o código de barras van **por variante**. Considera la lectura de códigos de barras con lector USB, que funciona como teclado.
- Alertas de stock bajo por variante (p. ej. "quedan 2 pares talla 26").
- Posibles necesidades a preguntar: apartados con anticipo (Koala Dreams los tiene), cambios de talla y devoluciones, descuentos por temporada o liquidación, ventas por catálogo o redes, y corte de caja.
- **Comisiones de tarjeta**: si el dueño usa la misma terminal que en la colchonería, aplica la misma regla. Comisión base 3 % + $1.00 por transacción; adicional MSI de 4.57 % (3 MSI), 7.57 % (6 MSI) y 11.07 % (9 MSI); IVA 16 % sobre la suma de las comisiones (nunca sobre el importe). Cada parte se redondea a centavos con half-up. Detalle y casos de prueba: `C:\Saul\KoalaDreams\comisiones-tarjeta.md`. **Confírmalo con el usuario.** Las tasas van en una tabla configurable, no fijas en el código.
- Precios y costos congelados en cada renglón de la venta (histórico); utilidad bruta y neta (después de comisiones) por venta.

## 6. Calidad y forma de trabajo

- Tests de backend con pytest contra una BD `<bd>_test` que se recrea en cada corrida (nunca la real), dentro del contenedor. El host tiene Python 3.15, donde `psycopg2-binary` no instala.
- Lint en verde: `ruff` en el backend; `tsc --noEmit`, `eslint` y `next build` sin errores ni avisos en el frontend.
- Migraciones: edita los modelos → `alembic revision --autogenerate` → **revisa el archivo** (en enums de Postgres un valor nuevo requiere `ALTER TYPE ... ADD VALUE` a mano) → `alembic check` limpio.
- Un script `scripts/verificar.ps1` que corra todo lo anterior.
- Commits solo cuando el usuario lo pida. Versionado sugerido: `TenisV0.x.y`.
- Mantén este `CLAUDE.md` al día: cuando cambie la arquitectura, un contrato de la API o una regla de negocio, actualízalo en el mismo commit.
