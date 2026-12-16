# Fase 1: Catálogo e inventario. Plan de implementación

> **Para agentes:** SUB-SKILL REQUERIDA: usa superpowers:subagent-driven-development o superpowers:executing-plans para implementar este plan tarea por tarea. Los pasos usan casillas (`- [ ]`) para el seguimiento.

**Meta:** Los socios dan de alta modelos con foto y registran la mercancía que llega, repartida por talla entre Negro y Verde. Ven el inventario como tabla y corrigen existencias con un motivo que queda en la bitácora.

**Arquitectura:** El backend agrega cuatro piezas: modelos, existencias por (modelo, talla, socio, ubicación), entradas con su detalle y una bitácora. Hay un router por recurso y la lógica que mueve existencias vive en `services/inventario.py`. Las fotos se redimensionan con Pillow y se guardan en un volumen de Docker. El frontend agrega tres pantallas solo para socios: Modelos, Entradas e Inventario.

**Stack:** El de la Fase 0 (ver `CLAUDE.md`), más Pillow para las fotos.

**Spec:** `docs/PLAN-DESARROLLO.md` (§2, §3 Datos, §4 Fase 1) y `CLAUDE.md` (convenciones vigentes).

**Rama:** `fase-1-catalogo-inventario`, que sale de `fase-0-cimientos`. El PR #1 todavía no tiene merge; cuando lo tenga, esta rama se rebasa sobre `main`.

## Restricciones globales

- Todo en español: UI, `detail` de los errores y nombres de dominio. Los 422 llevan `detail` como texto; cada `PydanticCustomError` nuevo se registra en `_TIPOS_PROPIOS` de `main.py`.
- **Tallas válidas:** 2.5, 3, 3.5, 4, 4.5, 5, 5.5, 6, 6.5, 7, 7.5 y 8. Se guardan como `Numeric(3,1)`. Viven en una sola constante del backend (`app/tallas.py`, `TALLAS`) y otra del frontend (`lib/constants.ts`, `TALLAS`). No se filtra por dama o caballero.
- Dinero en `Numeric(10,2)` ↔ `Decimal`, nunca float. En JSON viaja como string; el frontend usa `Number()` y `formatMXN()`.
- Existencias nunca negativas: CHECK `cantidad >= 0` en la BD.
- Todo lo de esta fase es **solo para socios** (`require_admin`), salvo `GET /modelos`, `GET /modelos/{id}` y `GET /fotos/{archivo}`. Al vendedor nunca se le envía de qué socio es un par.
- Las entradas siempre llegan al Local (la ubicación de tipo LOCAL). Los traspasos a tianguis llegan en la Fase 4.
- Los modelos no se borran: se desactivan, porque tienen historial.
- Migraciones solo con Alembic. Esta fase agrega `0003_catalogo_inventario`.
- Python solo dentro del contenedor. Antes de usar APIs de Next, lee `frontend/node_modules/next/dist/docs/`.
- Commits `TenisV0.1.x` por tarea; la fase cierra en `TenisV0.2.0`.

## Foco de revisión

1. Una entrada con una talla fuera de la lista (por ejemplo 8.5 o 2.25) se rechaza con 422 y nada se guarda.
2. Si una entrada repite el mismo modelo y talla en dos renglones, se rechaza con 422. Los totales no se suman a escondidas.
3. Si una entrada trae un modelo inexistente o desactivado, se rechaza con 404 o 422 y **ningún** renglón de la entrada se guarda (todo o nada).
4. Un ajuste que dejaría la existencia en negativo da 422. Un vendedor que intenta ver el inventario o ajustar recibe 403.
5. Una foto que no es imagen, que pesa más de 5 MB o que va a un modelo inexistente se rechaza con un error en español, nunca con 500.

---

## Estructura de archivos

```
backend/
  requirements.txt                     + Pillow==10.4.0
  app/config.py                        + media_dir (MEDIA_DIR, por defecto /data/fotos)
  app/tallas.py                        TALLAS y validar_talla()
  app/models.py                        + Modelo, Existencia, Entrada, EntradaDetalle, Bitacora
  app/schemas.py                       + schemas de modelos, entradas, inventario, ajustes y bitácora
  app/services/__init__.py
  app/services/fotos.py                guardar_foto(bytes) -> nombre, borrar_foto(nombre)
  app/services/inventario.py           sumar_existencia(), registrar_entrada(), ajustar_existencia(), tabla_inventario()
  app/routers/modelos.py               /modelos y /fotos
  app/routers/entradas.py              /entradas
  app/routers/inventario.py            /inventario, /inventario/ajustes y /bitacora
  app/migrations/versions/0003_catalogo_inventario.py
  tests/test_modelos.py  test_entradas.py  test_inventario.py
docker-compose.yml                     + volumen fotos_data montado en /data/fotos (backend)
frontend/src/
  lib/constants.ts                     TALLAS, etiquetaTalla()
  lib/format.ts                        + formatMXN()
  lib/types.ts                         + Modelo, Entrada, FilaInventario, Bitacora
  lib/rutas.ts                         + /inventario, /entradas, /modelos (soloSocio)
  components/FotoModelo.tsx            foto del modelo, o un marcador si no tiene
  components/BuscadorModelo.tsx        buscador de modelos activos (lo reusan Entradas y, en la Fase 2, Vender)
  app/modelos/page.tsx  app/entradas/page.tsx  app/inventario/page.tsx
```

---

### Task 1: Modelos y fotos (backend)

**Archivos:**
- Crear: `app/tallas.py`, `app/services/__init__.py`, `app/services/fotos.py`, `app/routers/modelos.py`, `tests/test_modelos.py`
- Modificar: `requirements.txt`, `app/config.py`, `app/models.py`, `app/schemas.py`, `app/main.py`, `docker-compose.yml`, `tests/conftest.py`
- Migración: `0003_catalogo_inventario.py`. Se genera en esta tarea con `modelos` y la Task 2 la **regenera** completa (bórrala y vuelve a autogenerarla con todas las tablas), para que la fase quede en una sola migración.

**Interfaces:**
- Produce:
  - `TALLAS: tuple[Decimal, ...]` y `validar_talla(v) -> Decimal`, que lanza `PydanticCustomError("talla_invalida", "no es una talla válida (de 2.5 a 8, de medio en medio)")`.
  - Modelo `Modelo`: `id`, `marca` (60), `nombre` (100, el nombre por color), `precio_local` `Numeric(10,2)`, `foto: str | None` (nombre de archivo), `activo`, `creado_en`. Lleva `UniqueConstraint(marca, nombre)` y CHECK `precio_local > 0`.
  - `ModeloOut = {id, marca, nombre, precio_local: Decimal, foto_url: str | None, activo}`. `foto_url` = `/api/v1/fotos/{foto}`.
  - `ModeloIn = {marca 1–60, nombre 1–100, precio_local > 0}`, sin espacios sobrantes.
  - `guardar_foto(contenido: bytes) -> str`: valida con Pillow, corrige la orientación EXIF, reduce a un máximo de 800 px por lado, guarda WebP calidad 82 como `<uuid4>.webp` en `settings.media_dir` y devuelve el nombre. `borrar_foto(nombre)` no falla si el archivo ya no existe.
  - Endpoints:
    - `GET /modelos?activos=true&q=` (cualquier usuario): búsqueda sin acentos ni mayúsculas en marca + nombre, orden por marca y nombre.
    - `GET /modelos/{id}` (cualquier usuario).
    - `POST /modelos` y `PUT /modelos/{id}` (admin).
    - `POST /modelos/{id}/desactivar` y `/activar` (admin).
    - `POST /modelos/{id}/foto`, multipart con campo `archivo` (admin). Reemplaza la foto anterior y borra el archivo viejo.
    - `GET /fotos/{archivo}` (público, `Cache-Control: public, max-age=31536000, immutable`). Solo acepta nombres `^[0-9a-f-]{36}\.webp$`; cualquier otro nombre da 404.
- Fixture nueva en `conftest.py`: `crear_modelo(**cambios) -> dict`, que crea por la API con marca "Nike", nombre "Cushlon Blanco/Cremita {n}" y precio "1299.00". `limpiar_datos` trunca `bitacora, entrada_detalle, entradas, existencias, modelos` con `RESTART IDENTITY CASCADE` antes de borrar usuarios.

- [ ] **Paso 1:** Agrega `Pillow==10.4.0` a `requirements.txt`. Agrega `MEDIA_DIR` (por defecto `/data/fotos`) a `config.py`; al arrancar, el lifespan crea la carpeta si no existe. En `docker-compose.yml`, agrega el volumen `fotos_data:/data/fotos` al backend y declara `fotos_data` en `volumes`. En las pruebas, `conftest.py` pone `MEDIA_DIR` en un `tempfile.mkdtemp()` antes de importar la app. Reconstruye: `docker compose up -d --build backend`.
- [ ] **Paso 2:** Escribe las pruebas que fallen en `tests/test_modelos.py`:

```python
def test_crear_modelo(client, admin_headers):
    r = client.post("/api/v1/modelos", headers=admin_headers,
                    json={"marca": " Nike ", "nombre": "Cushlon  Blanco/Cremita", "precio_local": "1299.00"})
    assert r.status_code == 200, r.text
    assert r.json()["marca"] == "Nike" and r.json()["nombre"] == "Cushlon Blanco/Cremita"
    assert r.json()["precio_local"] == "1299.00" and r.json()["foto_url"] is None

def test_modelo_duplicado_409(...)            # misma marca y nombre, aunque cambien mayúsculas → 409
def test_precio_cero_422(...)
def test_vendedor_ve_catalogo_pero_no_edita(client, vendedor_headers, crear_modelo):
    crear_modelo()
    assert client.get("/api/v1/modelos", headers=vendedor_headers).status_code == 200
    assert client.post("/api/v1/modelos", headers=vendedor_headers, json={...}).status_code == 403
def test_buscar_sin_acentos(...)               # nombre "Cushlon Blanco/Cremita", q="cremita" y q="CUSHLON" lo encuentran
def test_desactivado_no_sale_en_activos(...)   # activos=true lo omite; activos=false lo incluye
def test_editar_modelo(...)                    # PUT cambia el precio a "1499.00"
def test_subir_foto_y_servirla(client, admin_headers, crear_modelo):
    m = crear_modelo()
    png = _png(1600, 900)                      # helper con Pillow, en memoria
    r = client.post(f"/api/v1/modelos/{m['id']}/foto", headers=admin_headers, files={"archivo": ("a.png", png, "image/png")})
    assert r.status_code == 200
    url = r.json()["foto_url"]
    img = client.get(url)
    assert img.status_code == 200 and img.headers["content-type"] == "image/webp"
    assert max(Image.open(io.BytesIO(img.content)).size) == 800
def test_reemplazar_foto_borra_la_anterior(...)  # el archivo viejo ya no existe en MEDIA_DIR
def test_foto_no_imagen_422(...)               # bytes b"hola" → 422 con detail str
def test_foto_mayor_5mb_413(...)               # 5 MB + 1 byte → 413 "La foto pesa más de 5 MB"
def test_foto_modelo_inexistente_404(...)
def test_fotos_nombre_raro_404(client):
    assert client.get("/api/v1/fotos/..%2F..%2Fetc%2Fpasswd").status_code == 404
```

- [ ] **Paso 3:** Corre `docker compose exec -T backend pytest tests/test_modelos.py`. Esperado: FAIL (ImportError o 404).
- [ ] **Paso 4:** Implementa `tallas.py`, el modelo, los schemas, `services/fotos.py` y `routers/modelos.py`.
  - La búsqueda compara con `unaccent`-like en Python: normaliza con `unicodedata` y filtra en memoria. Basta para ~100 modelos; deja un comentario.
  - La unicidad sin mayúsculas se valida en el router con `func.lower` antes de insertar. Captura `IntegrityError` y responde 409 por si dos personas guardan a la vez.
  - Genera la migración `0003_catalogo_inventario` y revísala.
- [ ] **Paso 5:** Corre `docker compose exec -T backend pytest`. Esperado: todo PASS. Corre también `ruff check app tests` y `alembic check`.
- [ ] **Paso 6:** Commit: `TenisV0.1.2 modelos y fotos`.

### Task 2: Existencias y entradas de mercancía (backend)

**Archivos:**
- Crear: `app/services/inventario.py`, `app/routers/entradas.py`, `tests/test_entradas.py`
- Modificar: `app/models.py`, `app/schemas.py`, `app/main.py`, la migración `0003` (regenerada)

**Interfaces:**
- Consume: `Modelo`, `Socio`, `Ubicacion`, `validar_talla`, `require_admin`, `crear_modelo`.
- Produce:
  - `Existencia`: `id`, `modelo_id`, `talla Numeric(3,1)`, `socio_id`, `ubicacion_id`, `cantidad int`. Lleva `UniqueConstraint(modelo_id, talla, socio_id, ubicacion_id)` y CHECK `cantidad >= 0`.
  - `Entrada`: `id`, `fecha` (server_default now), `usuario_id`, `ubicacion_id`, `nota` (≤ 200, nullable), `total_pares`.
  - `EntradaDetalle`: `id`, `entrada_id`, `modelo_id`, `talla`, `socio_id`, `cantidad > 0`. Cada renglón de la petición produce 0, 1 o 2 detalles: uno por socio con cantidad > 0.
  - `sumar_existencia(db, modelo_id, talla, socio_id, ubicacion_id, delta: int) -> int`. Hace un upsert con `INSERT ... ON CONFLICT (...) DO UPDATE SET cantidad = existencias.cantidad + :delta RETURNING cantidad`. Si el resultado fuera negativo, el CHECK lo frena y se lanza `ValueError`. Lo reusan la Fase 2 (venta) y la Fase 4 (traspasos).
  - `registrar_entrada(db, usuario, payload: EntradaIn) -> Entrada`: todo en una sola transacción.
  - `EntradaIn = {nota?: str, renglones: list[RenglonEntrada] (1–200)}`.
  - `RenglonEntrada = {modelo_id, talla, total ≥ 1, negro ≥ 0, verde ≥ 0}`. Si `negro + verde != total`, da `PydanticCustomError("reparto_no_cuadra", "en la talla {talla} el reparto Negro + Verde ({suma}) no da el total ({total})")`. Un (modelo_id, talla) repetido da `"renglon_repetido"`.
  - `EntradaOut = {id, fecha, usuario: {id, nombre}, ubicacion: {id, nombre}, nota, total_pares, detalle: [{modelo: ModeloOut, talla, socio: {clave, nombre}, cantidad}]}`.
  - Endpoints (admin): `POST /entradas` → `EntradaOut`; `GET /entradas?limite=30` → `list[EntradaOut]`, la más reciente primero; `GET /entradas/{id}`.

- [ ] **Paso 1:** Escribe las pruebas que fallen en `tests/test_entradas.py`:

```python
def _existencias(db, modelo_id) -> dict:
    """{(talla_str, clave_socio): cantidad} en el Local."""

def test_caja_25_repartida_13_12(client, admin_headers, crear_modelo, db):
    m = crear_modelo()
    renglones = [  # 25 pares en 5 tallas: Negro 13, Verde 12
        {"modelo_id": m["id"], "talla": "4",   "total": 5, "negro": 3, "verde": 2},
        {"modelo_id": m["id"], "talla": "4.5", "total": 5, "negro": 3, "verde": 2},
        {"modelo_id": m["id"], "talla": "5",   "total": 5, "negro": 3, "verde": 2},
        {"modelo_id": m["id"], "talla": "5.5", "total": 5, "negro": 2, "verde": 3},
        {"modelo_id": m["id"], "talla": "6",   "total": 5, "negro": 2, "verde": 3},
    ]
    r = client.post("/api/v1/entradas", headers=admin_headers, json={"nota": "Caja de 25", "renglones": renglones})
    assert r.status_code == 200, r.text
    assert r.json()["total_pares"] == 25 and r.json()["ubicacion"]["nombre"] == "Local"
    ex = _existencias(db, m["id"])
    assert sum(v for (t, s), v in ex.items() if s == "NEGRO") == 13
    assert sum(v for (t, s), v in ex.items() if s == "VERDE") == 12
    assert ex[("5.5", "VERDE")] == 3

def test_segunda_entrada_suma(...)                   # 2 entradas de la talla 5 (negro 1 y luego negro 2) → 3
def test_reparto_no_cuadra_422_y_no_guarda(...)      # total 5, negro 3, verde 1 → 422 con "talla 5"; existencias vacías; 0 entradas
def test_talla_invalida_422(...)                     # "8.5" y "2.25" → 422
def test_renglon_repetido_422(...)
def test_modelo_inexistente_404_y_no_guarda(...)     # renglón 1 válido, renglón 2 modelo 9999 → 404; nada guardado
def test_modelo_desactivado_422(...)
def test_entrada_vacia_422(...)                      # renglones []
def test_talla_con_cero_de_un_socio(...)             # total 2, negro 2, verde 0 → solo 1 detalle (NEGRO 2)
def test_vendedor_no_registra_entradas_403(...)
def test_listar_entradas_recientes_primero(...)
```

- [ ] **Paso 2:** Corre `docker compose exec -T backend pytest tests/test_entradas.py`. Esperado: FAIL.
- [ ] **Paso 3:** Implementa los modelos, `services/inventario.py` (`sumar_existencia`, `registrar_entrada`) y el router. `registrar_entrada` busca el Local por `tipo=LOCAL`, valida que todos los modelos existan y estén activos antes de escribir y hace un solo `commit` al final; si algo falla, `rollback`. Regenera `0003` con todas las tablas de la fase y revísala: enums, CHECKs y la `UniqueConstraint` de existencias.
- [ ] **Paso 4:** Corre `docker compose exec -T backend pytest`, `ruff` y `alembic check`. Esperado: todo en verde.
- [ ] **Paso 5:** Commit: `TenisV0.1.3 entradas de mercancía`.

### Task 3: Tabla de inventario, ajustes y bitácora (backend)

**Archivos:**
- Crear: `app/routers/inventario.py`, `tests/test_inventario.py`
- Modificar: `app/models.py` (`Bitacora`), `app/schemas.py`, `app/services/inventario.py`, `app/main.py`, la migración `0003` (regenerada otra vez)

**Interfaces:**
- Consume: `sumar_existencia`, `Existencia`, `Modelo`.
- Produce:
  - `Bitacora`: `id`, `fecha`, `usuario_id`, `accion String(40)`, `detalle JSONB`. Acción de esta fase: `"AJUSTE_INVENTARIO"`, con detalle `{modelo_id, modelo, talla, socio, ubicacion, antes, despues, motivo}`.
  - `tabla_inventario(db, ubicacion_id: int | None, socio: "NEGRO" | "VERDE" | None, q: str | None, solo_con_existencia: bool) -> list[FilaInventario]`.
  - `FilaInventario = {modelo: ModeloOut, celdas: dict[str, {"NEGRO": int, "VERDE": int}], total_negro, total_verde}`. Las claves de `celdas` son las tallas como texto ("2.5", "3", ...), siempre las 12. Con `socio=NEGRO`, `VERDE` sale en 0 y `total_verde` = 0. Sin `ubicacion_id`, se suman todas las ubicaciones.
  - `ajustar_existencia(db, usuario, payload: AjusteIn) -> AjusteOut`: fija la cantidad y escribe la bitácora en la misma transacción.
  - `AjusteIn = {modelo_id, talla, socio_clave, ubicacion_id, cantidad_nueva ≥ 0, motivo 3–200}`. Si `cantidad_nueva` es igual a la actual, da 400 `"La cantidad nueva es igual a la actual"`.
  - `AjusteOut = {antes, despues}`.
  - Endpoints (admin):
    - `GET /inventario?ubicacion_id=&socio=&q=&solo_con_existencia=true` → `list[FilaInventario]`, orden por marca y nombre.
    - `POST /inventario/ajustes` → `AjusteOut`.
    - `GET /bitacora?accion=&limite=50` → `list[{id, fecha, usuario: {id, nombre}, accion, detalle}]`, lo más reciente primero.

- [ ] **Paso 1:** Escribe las pruebas que fallen:

```python
def test_tabla_inventario_caja_13_12(client, admin_headers, entrada_caja_25):   # fixture: la caja 13/12 de la Task 2
    filas = client.get("/api/v1/inventario", headers=admin_headers).json()
    assert len(filas) == 1
    f = filas[0]
    assert (f["total_negro"], f["total_verde"]) == (13, 12)
    assert list(f["celdas"].keys()) == ["2.5","3","3.5","4","4.5","5","5.5","6","6.5","7","7.5","8"]
    assert f["celdas"]["4"] == {"NEGRO": 3, "VERDE": 2} and f["celdas"]["8"] == {"NEGRO": 0, "VERDE": 0}

def test_filtro_socio_verde(...)               # socio=VERDE → total_negro 0, total_verde 12
def test_filtro_ubicacion_sin_mercancia(...)   # se crea un tianguis "Tianguis Prueba" por BD → ubicacion_id de ese tianguis → []
def test_solo_con_existencia(...)              # modelo sin existencias: no sale por defecto; con solo_con_existencia=false sale en ceros
def test_busqueda_q(...)
def test_ajuste_y_bitacora(client, admin_headers, entrada_caja_25, ubicacion_local):
    r = client.post("/api/v1/inventario/ajustes", headers=admin_headers, json={
        "modelo_id": mid, "talla": "4", "socio_clave": "VERDE", "ubicacion_id": ubicacion_local,
        "cantidad_nueva": 1, "motivo": "Par dañado"})
    assert r.json() == {"antes": 2, "despues": 1}
    b = client.get("/api/v1/bitacora?accion=AJUSTE_INVENTARIO", headers=admin_headers).json()[0]
    assert b["detalle"]["motivo"] == "Par dañado" and b["detalle"]["antes"] == 2 and b["usuario"]["nombre"]

def test_ajuste_crea_existencia_si_no_habia(...)  # talla 7 Negro 0 → 2: antes 0, despues 2
def test_ajuste_negativo_422(...)
def test_ajuste_igual_400(...)
def test_ajuste_sin_motivo_422(...)
def test_vendedor_no_ve_inventario_ni_ajusta_403(...)  # /inventario, /inventario/ajustes y /bitacora → 403
```

- [ ] **Paso 2:** Corre las pruebas. Esperado: FAIL.
- [ ] **Paso 3:** Implementa. En el ajuste, la delta se calcula leyendo la fila con `with_for_update()`, o insertándola en 0 si no existe, y se aplica con `sumar_existencia`. Regenera `0003` y revísala.
- [ ] **Paso 4:** Corre `pytest`, `ruff` y `alembic check`. Esperado: todo en verde.
- [ ] **Paso 5:** Commit: `TenisV0.1.4 inventario, ajustes y bitácora`.

### Task 4: Pantalla de modelos

**Archivos:**
- Crear: `frontend/src/lib/constants.ts`, `components/FotoModelo.tsx`, `app/modelos/page.tsx`
- Modificar: `lib/types.ts`, `lib/format.ts` (`formatMXN`), `lib/rutas.ts`, `lib/api.ts` (`api.subir`)

**Interfaces:**
- Consume: los endpoints de modelos y fotos de la Task 1.
- Produce:
  - `formatMXN(v: number | string) -> "$1,299.00"`, con `Intl.NumberFormat("es-MX", {style: "currency", currency: "MXN"})`.
  - `api.subir<T>(ruta, campo, archivo: File)`: POST multipart con el mismo manejo de errores que `solicitar`.
  - `<FotoModelo modelo className>`: con `foto_url` usa `<img>` (con `API_BASE` delante, `loading="lazy"`, `object-cover`); sin foto muestra un recuadro con las iniciales de la marca.
  - `RUTAS`, en este orden: Inicio, Vender, Inventario (`Boxes`), Entradas (`PackagePlus`), Modelos (`Footprints`), Usuarios. Las cuatro de socio llevan `soloSocio`.

- [ ] **Paso 1:** Construye `/modelos`:
  - Buscador arriba y un interruptor "Mostrar desactivados".
  - Rejilla de tarjetas: foto, marca, nombre, precio e insignia "Desactivado" cuando aplique.
  - Botón "Nuevo modelo" que abre un modal con marca, nombre y precio. Al guardar, se puede elegir la foto en el mismo modal: `<input type="file" accept="image/*" capture="environment">`, que en el celular abre la cámara o la galería.
  - Tocar una tarjeta abre el mismo modal para editar, cambiar la foto o activar/desactivar (con `useConfirmar`).
  - Los errores salen con `AlertaError` y los éxitos con `Toast`.
- [ ] **Paso 2:** Verificación:
  - Corre `npx tsc --noEmit`, `npx eslint` y `npm run build`. Esperado: sin errores ni avisos.
  - Con el navegador en celular: crear "Nike / Cushlon Blanco/Cremita / 1299" con foto, verla en la tarjeta, editar el precio, desactivarlo y verlo con "Mostrar desactivados".
- [ ] **Paso 3:** Commit: `TenisV0.1.5 pantalla de modelos`.

### Task 5: Pantalla de entradas

**Archivos:**
- Crear: `components/BuscadorModelo.tsx`, `app/entradas/page.tsx`

**Interfaces:**
- Consume: `GET /modelos?activos=true&q=`, `POST/GET /entradas`, `TALLAS`, `FotoModelo`.
- Produce: `<BuscadorModelo onElegir={(m: Modelo) => void} excluir?: number[]>`. Es un campo de búsqueda con resultados (foto, marca, nombre y precio) que se filtran mientras escribes; la consulta usa `useApi` con `q`.

- [ ] **Paso 1:** Construye `/entradas`, con dos secciones: "Nueva entrada" e "Historial".
  - **Nueva entrada:**
    1. Se agregan modelos con `BuscadorModelo`.
    2. Cada modelo agregado muestra una tarjeta con las 12 tallas en filas. Cada fila tiene el total, Negro y Verde, con botones − y + grandes (mínimo 44 px de toque).
    3. Al subir el total, el par nuevo se asigna al socio que vaya con menos en esa talla, y a Negro si empatan. Negro y Verde se pueden mover a mano.
    4. Cada fila se marca en rojo mientras `negro + verde != total`.
    5. Abajo, un resumen fijo: "Total N pares · Negro X · Verde Y" y, si algo no cuadra, "Faltan Z por repartir". **Guardar** queda deshabilitado mientras haya filas que no cuadran o el total sea 0.
    6. Hay un campo opcional de nota.
    7. Al guardar: Toast "Entrada de N pares guardada", el formulario se limpia y el historial se recarga.
  - **Historial:** lista de entradas recientes (fecha, quién, total, Negro y Verde). Al tocar una, se abre su detalle en un modal.
- [ ] **Paso 2:** Verificación:
  - Corre `tsc`, `eslint` y `build` sin avisos.
  - En el navegador en celular, captura la caja de 25 repartida 13/12 del Paso 1 de la Task 2. El botón Guardar no se habilita mientras una talla no cuadra. Al guardar, el historial muestra "25 pares · Negro 13 · Verde 12".
- [ ] **Paso 3:** Commit: `TenisV0.1.6 pantalla de entradas`.

### Task 6: Pantalla de inventario

**Archivos:**
- Crear: `app/inventario/page.tsx`

**Interfaces:**
- Consume: `GET /inventario`, `POST /inventario/ajustes`, `GET /ubicaciones`, `GET /bitacora?accion=AJUSTE_INVENTARIO&limite=20`, `InsigniaSocio`, `FotoModelo`.

- [ ] **Paso 1:** Construye `/inventario`:
  - Filtros:
    - Ubicación: "Todas" más cada ubicación de `/ubicaciones`. Por defecto, el Local.
    - Socio: "Ambos", "Negro" o "Verde", con un `Segmentado` sencillo en `ui.tsx` si hace falta.
    - Buscador.
    - Interruptor "Incluir modelos sin existencia".
  - Tabla con scroll horizontal. La primera columna es fija: foto chica, marca y nombre. Luego vienen las 12 tallas y al final el total.
  - En cada celda van dos números apilados: **Negro arriba**, sobre fondo oscuro con borde claro, y **Verde abajo**, sobre fondo verde. Un 0 se ve atenuado.
  - Encima de la tabla, el total de pares por socio.
  - Tocar un número abre el modal "Ajustar existencia" con modelo, talla, socio, ubicación, cantidad actual, cantidad nueva (con − y +) y motivo (obligatorio). Al guardar: Toast "Existencia ajustada de A a B" y la tabla se recarga.
  - Al final de la página, "Últimos ajustes": la lista de la bitácora con fecha, quién, modelo, talla, socio, antes → después y motivo.
- [ ] **Paso 2:** Verificación:
  - Corre `tsc`, `eslint` y `build` sin avisos.
  - En el navegador, en celular y en escritorio, con la caja 13/12 de la Task 5:
    - La tabla muestra Negro 13 y Verde 12.
    - El filtro "Verde" deja solo los números verdes.
    - Ajustar la talla 4 de Verde de 2 a 1 con motivo "Par dañado" cambia la celda y aparece en "Últimos ajustes".
    - Entrando como vendedor, `/inventario` lo regresa a `/vender`.
- [ ] **Paso 3:** Commit: `TenisV0.1.7 pantalla de inventario`.

### Task 7: Cierre de la fase

**Archivos:**
- Modificar: `CLAUDE.md` (§2 estructura, §4 modelo de datos, §5 tabla de la API, §7 rutas y componentes) y `docs/PLAN-DESARROLLO.md` (marcar la Fase 1 como terminada)

- [ ] **Paso 1:** Actualiza `CLAUDE.md`:
  - Las tablas nuevas, los endpoints nuevos y `sumar_existencia` como **la única forma de mover existencias**.
  - Las tallas y dónde viven.
  - El volumen `fotos_data` y `MEDIA_DIR`.
  - `BuscadorModelo` y `FotoModelo`.
- [ ] **Paso 2:** Corre `powershell -ExecutionPolicy Bypass -File scripts\verificar.ps1`. Esperado: "Todo en verde."
- [ ] **Paso 3:** Recorrido completo en el navegador, en celular:
  1. Crear un modelo con foto.
  2. Registrar la entrada de 25 pares repartida 13/12.
  3. Ver la tabla.
  4. Hacer un ajuste.
  5. Verlo en la bitácora.
- [ ] **Paso 4:** Commit: `TenisV0.2.0 Fase 1: catálogo e inventario`.
