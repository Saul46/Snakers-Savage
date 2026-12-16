# Fase 2: Ventas. Plan de implementación

> **Para agentes:** SUB-SKILL REQUERIDA: usa superpowers:subagent-driven-development o superpowers:executing-plans para implementar este plan tarea por tarea. Los pasos usan casillas (`- [ ]`) para el seguimiento.

**Meta:** Vendedores y socios registran ventas desde el celular. El sistema decide solo de qué socio es cada par con la regla "uno y uno", descuenta su inventario, calcula la comisión de tarjeta y se la carga al dueño del par. Los socios ven las ventas en vivo y pueden cancelarlas.

**Arquitectura:**
- El backend agrega:
  - Tablas `ventas` y `venta_renglones`, más dos de configuración de cobro.
  - Tres servicios: `comisiones.py` (cálculo y repartos, puro), `asignacion.py` (la regla 2.1 con bloqueos) y `ventas.py` (registrar y cancelar en una sola transacción).
- Al vendedor se le responde con un schema que no tiene socio ni comisión.
- El frontend llena `/vender` y agrega `/ventas` (feed para socios), que consulta cada 3 s.

**Stack:** El de las fases 0 y 1 (ver `CLAUDE.md`). No hay dependencias nuevas.

**Spec:** `docs/PLAN-DESARROLLO.md` (§2.1 asignación, §2.2 precios y promociones, §2.3 comisión, §3 concurrencia, §4 Fase 2), `comisiones-tarjeta.md` (regla y casos de prueba) y `CLAUDE.md` (convenciones vigentes).

**Rama:** `fase-2-ventas`, que sale de `fase-1-catalogo-inventario`. Los PR #1 y #2 todavía no tienen merge; cuando lo tengan, esta rama se rebasa sobre `main`.

## Decisiones (el dueño puede corregirlas)

1. **Un solo método de pago por ticket:** efectivo, tarjeta (regular, 3, 6 o 9 MSI) o transferencia. Si un cliente paga mixto, se registran dos tickets.
2. **Se cancela el ticket completo**, nunca un par suelto. Así la promoción y la comisión del resto no se recalculan.
3. **Los socios también venden.** Un ADMIN vende desde el Local; la venta queda a su nombre.
4. **En la Fase 2 solo se vende en el Local.** Un vendedor de tianguis recibe 409 "Las ventas de tianguis se habilitan con los eventos de tianguis (Fase 4)". El precio global de tianguis llega en la Fase 4.
5. **Feed en vivo por consulta periódica cada 3 s** (`GET /ventas?despues_de=<id>`), no SSE. El plan lo admite como respaldo y así se evita mantener conexiones abiertas en el único worker y pelear con el Caddy compartido. Cumple el "menos de 5 s".
6. **Un ticket con varios pares del mismo modelo y talla** los asigna uno por uno, y cada par aplica la regla viendo los anteriores del mismo ticket: con 1 y 1, sale uno de cada socio.
7. **El precio editable** es por renglón y mayor que 0. Si el vendedor no lo toca, se usa `precio_local`.
8. **Las tasas de tarjeta y los parámetros** (3 %, $1.00, IVA 16 %) viven en tablas sembradas y se cambian con `PUT` de socio. La pantalla para editarlos queda para la Fase 3 (configuración).
9. **Transferencia y efectivo** no tienen comisión.

## Restricciones globales

- Todo en español: UI, `detail` de los errores y nombres de dominio. Los 422 llevan `detail` como texto; cada `PydanticCustomError` nuevo se registra en `_TIPOS_PROPIOS`.
- Dinero en `Numeric(10,2)` ↔ `Decimal`, nunca float; las tasas en `Numeric(6,4)`. Se redondea **half-up a centavos en cada parte**, como en `comisiones-tarjeta.md`. En JSON el dinero viaja como texto.
- **Al VENDEDOR nunca se le envía el socio de un par, ni la comisión, ni el neto**, en ninguna respuesta. Se oculta en el servidor con schemas separados.
- La existencia solo se mueve con `sumar_existencia`. La venta, la asignación, el descuento y la comisión van en **una sola transacción**, con `SELECT … FOR UPDATE` sobre las existencias de (modelo, talla, ubicación), en orden de `socio_id`. Los renglones se procesan en orden (modelo_id, talla) para que dos tickets no se bloqueen en círculo.
- Las ventas nunca se borran: se cancelan (estado `CANCELADA`, con quién, cuándo y motivo). La cancelación queda en la bitácora.
- El volado usa `secrets` y se guarda como motivo `VOLADO` en el renglón, junto con el socio que salió. La hora y quién lo registró son los de la venta. Ningún endpoint lo modifica.
- Migración `0004_ventas`. Python solo dentro del contenedor. Antes de usar APIs de Next, lee `frontend/node_modules/next/dist/docs/`.
- Commits `TenisV0.2.x` por tarea; la fase cierra en `TenisV0.3.0`.

## Foco de revisión

1. **Dos ventas simultáneas del último par** (dos celulares a la vez): una se registra y la otra recibe 409 en español. La existencia nunca queda negativa ni sale un 500.
2. **Un ticket con un par de un modelo y talla que nadie tiene**, junto con otros pares válidos: 409 y **ningún** renglón se guarda ni se descuenta.
3. **Una promoción con centavos que no se dividen** (por ejemplo $1,000 entre 3 pares): los precios de los renglones suman exacto el total, y la comisión repartida suma exacto la comisión del ticket.
4. **Cancelar un ticket** regresa cada par a su dueño y en su ubicación. La siguiente venta alterna ignorando la cancelada. Cancelar dos veces da 409.
5. **El vendedor** no recibe `socio`, `comision` ni `neto` en ninguna llave de ninguna respuesta (venta registrada, disponibilidad), ni puede ver el feed ni cancelar (403).

---

## Estructura de archivos

```
backend/app/
  models.py                 + MetodoPago, MotivoAsignacion, EstadoVenta, TasaTarjeta, ParametroCobro, Venta, VentaRenglon
  schemas.py                + schemas de cobro, venta (socio y vendedor) y cancelación
  seeds.py                  + tasas (regular, msi3, msi6, msi9) y parámetros (comision_base_pct, cargo_fijo, iva_comision)
  services/comisiones.py    TasasCobro, calcular_comision(), repartir_proporcional(), repartir_igual()
  services/asignacion.py    asignar_par()
  services/ventas.py        registrar_venta(), cancelar_venta(), disponibles()
  services/inventario.py    sumar_existencia: solo traduce el CHECK de no negativos
  tallas.py                 validar_talla: rechaza NaN e infinitos
  routers/ventas.py         /ventas, /ventas/disponibles, /ventas/{id}, /ventas/{id}/cancelar
  routers/cobro.py          /config/cobro, /config/tasas/{clave}, /config/parametros/{clave}
  main.py                   + manejador de ExistenciaNegativa → 409
  migrations/versions/0004_ventas.py
backend/tests/
  test_comisiones.py  test_asignacion.py  test_ventas.py  test_cancelacion.py
frontend/src/
  lib/types.ts              + Venta, VentaVendedor, Disponibles, MetodoPago
  lib/rutas.ts              + /ventas (Receipt, soloSocio)
  app/vender/page.tsx       pantalla de venta
  app/ventas/page.tsx       feed en vivo y cancelación
  components/TicketVenta.tsx  tarjeta de un ticket en el feed (socios)
.gitattributes              * text=auto eol=lf
```

---

### Task 1: Preparación (pendientes de la Fase 1 que tocan ventas)

**Archivos:**
- Modificar: `services/inventario.py`, `main.py`, `tallas.py`, `routers/modelos.py`, `.gitattributes`
- Pruebas: `tests/test_inventario.py`, `tests/test_entradas.py`, `tests/test_modelos.py`

**Interfaces:**
- Produce: `sumar_existencia` lanza `ExistenciaNegativa` **solo** si la violación es `ck_existencia_no_negativa`; cualquier otro `IntegrityError` se propaga. El manejador global convierte `ExistenciaNegativa` en 409 `{"detail": "Ya no hay existencia suficiente de ese par"}`.

- [ ] **Paso 1:** Pruebas que fallan:
  - `test_sumar_existencia_fk_invalida_no_es_negativa`: `sumar_existencia(db, 9999, Decimal("4"), socio, local, 1)` lanza `IntegrityError`, no `ExistenciaNegativa`.
  - `test_existencia_negativa_es_409`: una ruta de prueba registrada en el test (o un `TestClient` sobre una mini app que monte el manejador) que lanza `ExistenciaNegativa` responde 409 con `detail` en español.
  - `test_talla_snan_422`: una entrada con talla `"sNaN"` o `"NaN"` da 422, no 500.
  - `test_foto_commit_fallido_no_deja_archivo`: con `db.commit` parchado para fallar, la carpeta `MEDIA_DIR` queda igual que antes.
- [ ] **Paso 2:** Corre `docker compose exec -T backend pytest`. Esperado: fallan las cuatro.
- [ ] **Paso 3:** Implementa:
  - Revisar `e.orig.diag.constraint_name` en `sumar_existencia`.
  - `@app.exception_handler(ExistenciaNegativa)`.
  - `if not t.is_finite()` en `validar_talla`.
  - `try/except` con `borrar_foto(nuevo)` y `rollback` en `subir_foto`.
- [ ] **Paso 4:** `.gitattributes` con `* text=auto eol=lf` (sin tocar las reglas de `*.sh`/Caddyfile) y `git add --renormalize .`.
- [ ] **Paso 5:** Corre pytest y ruff. Esperado: todo pasa. Commit `TenisV0.2.2 preparación para ventas`.

### Task 2: Configuración de cobro y cálculo de comisiones

**Archivos:**
- Crear: `services/comisiones.py`, `routers/cobro.py`, `tests/test_comisiones.py`
- Modificar: `models.py`, `schemas.py`, `seeds.py`, `main.py`; migración `0004_ventas` (se regenera en cada tarea de esta fase)

**Interfaces:**
- Produce:
  - Tablas:
    - `TasaTarjeta(clave: str PK en {"regular","msi3","msi6","msi9"}, nombre: str, tasa_msi: Numeric(6,4))`
    - `ParametroCobro(clave: str PK, valor: Numeric(6,4))`
    - Semillas idempotentes: tasas 0 / 0.0457 / 0.0757 / 0.1107, con nombres "Contado", "3 MSI", "6 MSI" y "9 MSI"; parámetros `comision_base_pct=0.03`, `cargo_fijo=1.00` e `iva_comision=0.16`. Si ya existen, no se pisan.
  - `TasasCobro` (dataclass congelada: `base_pct`, `cargo_fijo`, `iva`, `msi: dict[str, Decimal]`) y `cargar_tasas(db) -> TasasCobro`.
  - `calcular_comision(importe: Decimal, modalidad: str, tasas: TasasCobro) -> Comision`, donde `Comision` tiene `comision_base`, `comision_msi`, `iva`, `total` y `neto`, tal como la implementación de referencia de `comisiones-tarjeta.md`.
  - `repartir_proporcional(total: Decimal, pesos: list[Decimal]) -> list[Decimal]`: cada parte es `q(total*peso/suma)`, y la última es `total - suma(anteriores)`. Con suma de pesos 0, todo va a la última.
  - `repartir_igual(total: Decimal, n: int) -> list[Decimal]`: igual, con pesos 1.
  - `GET /config/cobro` (socio): `{parametros: {...}, tasas: [{clave, nombre, tasa_msi}]}`. `PUT /config/tasas/{clave}` con `{tasa_msi}` (0 ≤ x < 1) y `PUT /config/parametros/{clave}` con `{valor}` (0 ≤ x < 100). Clave inexistente → 404. Vendedor → 403.

- [ ] **Paso 1:** Pruebas que fallan en `test_comisiones.py`:
  - `test_tabla_de_comisiones` parametrizada con la tabla de casos de `comisiones-tarjeta.md` (importe 1000.00 → regular 31.00/0.00/4.96/35.96/964.04, msi3 31.00/45.70/12.27/88.97/911.03, msi6 31.00/75.70/17.07/123.77/876.23 y msi9 31.00/110.70/22.67/164.37/835.63).
  - `test_repartir_igual_centavos`: `repartir_igual(Decimal("1000.00"), 3) == [333.33, 333.33, 333.34]`.
  - `test_repartir_proporcional_suma_exacta`: los pesos `[1299, 899, 1599]` sobre `35.96` suman exacto `35.96`.
  - `test_config_cobro_semillas_y_put`: GET devuelve las 4 tasas; un PUT a `msi3` con `0.0500` cambia el cálculo; un vendedor recibe 403.
- [ ] **Paso 2:** Corre pytest. Esperado: falla por los imports y las tablas.
- [ ] **Paso 3:** Implementa modelos, semillas, servicio y router. Genera la migración `0004_ventas` y revísala.
- [ ] **Paso 4:** pytest, ruff y `alembic check`. Esperado: todo pasa y "No new upgrade operations detected". Commit `TenisV0.2.3 comisiones y configuración de cobro`.

### Task 3: Asignación "uno y uno"

**Archivos:**
- Crear: `services/asignacion.py`, `tests/test_asignacion.py`
- Modificar: `models.py`, `schemas.py` y la migración (se agregan las tablas de venta, que la asignación consulta)

**Interfaces:**
- Produce:
  - Enums:
    - `MetodoPago`: EFECTIVO, TARJETA, TRANSFERENCIA.
    - `MotivoAsignacion`: UNICO, ALTERNA, INICIO_MAS, VOLADO.
    - `EstadoVenta`: ACTIVA, CANCELADA.
  - Tabla `Venta`: id, fecha, usuario_id, ubicacion_id, metodo_pago, modalidad_tarjeta (`clave` o null), total, total_promocion (null si no hubo promoción), comision_total, estado, cancelada_en, cancelada_por_id, motivo_cancelacion.
  - Tabla `VentaRenglon`: id, venta_id, modelo_id, talla Numeric(3,1), socio_id, motivo, precio_lista, precio, comision y neto (todos Numeric(10,2)).
    - CHECK `precio > 0`, y que el método TARJETA tenga modalidad.
    - Índice en (modelo_id, talla, venta_id).
  - `asignar_par(db, modelo_id: int, talla: Decimal, ubicacion_id: int, tirar_volado: Callable[[], str] = volado_seguro) -> tuple[Socio, MotivoAsignacion]`:
    1. Bloquea con `FOR UPDATE` las existencias de esa terna, ordenadas por `socio_id`.
    2. Aplica §2.1. La "última venta activa" es el renglón más reciente de una venta `ACTIVA` con el mismo modelo, talla y ubicación, contando los renglones ya agregados (flush) en la transacción en curso.
    3. Si nadie tiene, lanza `SinExistencia` (subclase de `ExistenciaNegativa`, mensaje "No hay existencia de {marca} {nombre} talla {t}").
    - No descuenta: eso lo hace `registrar_venta`.
  - `volado_seguro() -> str` devuelve "NEGRO" o "VERDE" con `secrets.choice`.

- [ ] **Paso 1:** Pruebas que fallan en `test_asignacion.py`. Arma las existencias con `sumar_existencia` y las ventas previas con un helper que inserta `Venta`/`VentaRenglon` directo; el volado se inyecta:
  - `test_solo_un_socio_tiene` → (VERDE, UNICO) aunque la última venta fuera VERDE.
  - `test_alterna_contra_la_ultima_venta` → última NEGRO y los dos tienen → (VERDE, ALTERNA).
  - `test_alternancia_ignora_canceladas` → última activa VERDE, una cancelada NEGRO posterior → (NEGRO, ALTERNA).
  - `test_inicio_por_el_que_tiene_mas` → NEGRO 3 y VERDE 1, sin ventas → (NEGRO, INICIO_MAS).
  - `test_volado_en_empate` → 2 y 2 sin ventas, `tirar_volado=lambda: "VERDE"` → (VERDE, VOLADO).
  - `test_nadie_tiene_lanza_sin_existencia`.
  - `test_otra_ubicacion_no_cuenta` → la venta previa en otra ubicación no afecta la alternancia.
- [ ] **Paso 2:** Corre pytest. Esperado: fallan.
- [ ] **Paso 3:** Implementa los modelos, regenera `0004_ventas` (los enums nuevos se borran a mano en `downgrade`) e implementa `asignar_par`.
- [ ] **Paso 4:** pytest, ruff y `alembic check`. Commit `TenisV0.2.4 asignación uno y uno`.

### Task 4: Registrar venta

**Archivos:**
- Crear: `services/ventas.py`, `routers/ventas.py`, `tests/test_ventas.py`
- Modificar: `schemas.py`, `main.py`, `tests/conftest.py` (fixture `existencias(modelo, {talla: (negro, verde)})` sobre el Local)

**Interfaces:**
- Consume: `asignar_par`, `sumar_existencia`, `cargar_tasas`, `calcular_comision`, `repartir_proporcional` y `repartir_igual`.
- Produce:
  - `VentaIn`:
    - `metodo_pago`.
    - `modalidad_tarjeta?`: obligatoria si es TARJETA; si no es TARJETA, debe ir vacía → 422.
    - `total_promocion?` > 0.
    - `renglones: [{modelo_id, talla, precio?}]`, de 1 a 50 renglones, con `precio > 0` si viene.
  - `registrar_venta(db, usuario, payload) -> Venta`:
    1. Determina la ubicación: la del vendedor o el Local si es ADMIN. Si es un tianguis → 409 (decisión 4).
    2. Valida los modelos: inexistente → 404, desactivado → 422.
    3. Ordena por (modelo_id, talla) y, por cada par, llama a `asignar_par`, descuenta 1 con `sumar_existencia` y agrega el renglón con flush.
    4. Precios: `precio_lista` es el que mandó el vendedor o `precio_local`. Sin promoción, `precio = precio_lista`; con promoción, `precio = repartir_igual(total_promocion, n)`.
    5. `total = suma(precio)`. Si es TARJETA: `comision_total = calcular_comision(total, modalidad).total` repartida con `repartir_proporcional` sobre los precios; si no, 0. En cada renglón, `neto = precio - comision`.
    6. Hace commit; ante cualquier error, rollback.
  - Rutas:
    - `POST /ventas` (usuario): un ADMIN recibe `VentaOut` (con socio, motivo, comisión y neto por renglón); un VENDEDOR recibe `VentaVendedorOut` = `{id, fecha, metodo_pago, modalidad_tarjeta, total, renglones: [{modelo, talla, precio}]}`.
    - `GET /ventas/disponibles?modelo_id=` (usuario): `{"2.5": n, …}` con las 12 tallas, sumando los dos socios en la ubicación del usuario (o el Local si es ADMIN). Sin socio.

- [ ] **Paso 1:** Pruebas que fallan en `test_ventas.py`:
  - `test_venta_efectivo_descuenta_y_asigna`: el inventario baja 1, el renglón tiene socio y motivo, y la comisión es 0.
  - `test_venta_tarjeta_regular_1000`: un par a $1000 con tarjeta regular → comisión 35.96 y neto 964.04.
  - `test_promocion_3_por_1000`: tres pares → precios 333.33, 333.33 y 333.34, total 1000.00. Con tarjeta, las comisiones de los renglones suman la `comision_total`.
  - `test_dos_pares_misma_talla_uno_y_uno`: con NEGRO 1 y VERDE 1, un ticket con 2 pares de esa talla → uno de cada socio.
  - `test_par_sin_existencia_409_y_nada_se_guarda`: ticket con un par válido y uno sin existencia → 409, no hay ventas y el inventario no cambió.
  - `test_dos_ventas_simultaneas_del_ultimo_par`: dos hilos con su propio `TestClient`/sesión venden el único par → un 200 y un 409, la existencia queda en 0 y nunca hay 500.
  - `test_vendedor_no_recibe_socio_ni_comision`: recorre de forma recursiva las llaves del JSON de `POST /ventas` y de `GET /ventas/disponibles` → no aparecen `socio`, `comision`, `comision_total`, `neto` ni `motivo`.
  - `test_vendedor_tianguis_409`, `test_tarjeta_sin_modalidad_422`, `test_efectivo_con_modalidad_422`, `test_precio_cero_422` y `test_modelo_desactivado_422`.
  - `test_admin_vende_en_el_local`.
- [ ] **Paso 2:** Corre pytest. Esperado: fallan.
- [ ] **Paso 3:** Implementa schemas, servicio y router. Registra los tipos nuevos de `PydanticCustomError`.
- [ ] **Paso 4:** pytest, ruff y `alembic check`. Commit `TenisV0.2.5 registrar venta`.

### Task 5: Feed y cancelación

**Archivos:**
- Modificar: `services/ventas.py`, `routers/ventas.py`, `schemas.py`
- Crear: `tests/test_cancelacion.py`

**Interfaces:**
- Produce:
  - `GET /ventas?despues_de=&limite=50&ubicacion_id=` (socio): `list[VentaOut]`, las más recientes primero. Cada una con usuario (id y nombre), ubicación, estado y renglones con modelo, talla, socio, motivo, precio, comisión y neto. Con `despues_de`, solo las de id mayor.
  - `GET /ventas/{id}` (socio).
  - `cancelar_venta(db, usuario, venta_id, motivo) -> Venta`:
    1. Bloquea la venta. Si ya está cancelada → 409 "La venta ya estaba cancelada".
    2. Por cada renglón, regresa +1 a `(modelo, talla, socio, ubicación de la venta)`.
    3. Marca `CANCELADA` con quién, cuándo y el motivo (≥ 3 caracteres).
    4. Escribe en la bitácora `CANCELACION_VENTA` con venta_id, total, motivo y los pares (modelo, talla y socio).
    5. Hace commit.
  - `POST /ventas/{id}/cancelar` (socio) con `{motivo}` → `VentaOut`.

- [ ] **Paso 1:** Pruebas que fallan:
  - `test_cancelar_regresa_al_dueno`: el par vendido de VERDE regresa a VERDE en el Local.
  - `test_cancelar_dos_veces_409`.
  - `test_despues_de_cancelar_la_alternancia_la_ignora`: ventas NEGRO y luego VERDE; se cancela la de VERDE; la siguiente con los dos con existencia → VERDE (alterna contra NEGRO).
  - `test_cancelacion_en_bitacora`.
  - `test_feed_despues_de`: con 3 ventas, `despues_de=<id de la 1>` devuelve las 2 más nuevas.
  - `test_vendedor_no_ve_feed_ni_cancela_403`.
  - `test_cancelar_sin_motivo_422`.
- [ ] **Paso 2:** Corre pytest. Esperado: fallan.
- [ ] **Paso 3:** Implementa.
- [ ] **Paso 4:** pytest y ruff. Commit `TenisV0.2.6 feed y cancelación de ventas`.

### Task 6: Pantalla de venta (`/vender`)

**Archivos:**
- Modificar: `app/vender/page.tsx` y `lib/types.ts`

**Interfaces:**
- Consume: `BuscadorModelo`, `FotoModelo`, `Segmentado`, `GET /ventas/disponibles`, `POST /ventas` y `GET /config/cobro` (solo socio, para mostrar la comisión estimada; el vendedor no la ve).

- [ ] **Paso 1:** Construye la pantalla, pensada para usarse con una mano en el celular:
  1. `BuscadorModelo` arriba. Al elegir un modelo se ven su foto y su precio, y un botón por cada talla (mínimo 44 px) con la cantidad disponible. Las tallas en 0 se ven deshabilitadas.
  2. Tocar una talla agrega un par al ticket. Si el ticket ya tiene tantos pares de esa talla como hay disponibles, el botón se deshabilita.
  3. Ticket: cada renglón con foto chica, modelo, talla, precio editable (`inputMode="decimal"`) y botón quitar.
  4. Método de pago con `Segmentado` (Efectivo · Tarjeta · Transferencia). Si es Tarjeta, un segundo `Segmentado` con Contado · 3 MSI · 6 MSI · 9 MSI.
  5. Interruptor "Precio de promoción" que muestra un campo con el total del ticket.
  6. Barra fija abajo: "N pares · Total $X" y el botón **Cobrar**, deshabilitado con el ticket vacío o un precio inválido.
  7. Al cobrar: Toast "Venta registrada · $X". El ticket se limpia y las disponibilidades se recargan. Si sale 409 (alguien vendió ese par), se muestra el `detail` y se recarga la disponibilidad, sin perder el ticket.
  8. El vendedor no ve socios en ningún lado. El socio ve debajo del total la comisión estimada (solo informativa; la real la calcula el servidor).
- [ ] **Paso 2:** Verificación:
  - `tsc`, `eslint` y `build` sin avisos.
  - En el navegador en celular, como `vende_local`: vender 2 pares en efectivo y ver que la disponibilidad baja.
  - Como socio: una venta con tarjeta 3 MSI.
  - Una promoción de 3 pares por $1,000.
- [ ] **Paso 3:** Commit `TenisV0.2.7 pantalla de venta`.

### Task 7: Feed de ventas para socios (`/ventas`)

**Archivos:**
- Crear: `app/ventas/page.tsx` y `components/TicketVenta.tsx`
- Modificar: `lib/rutas.ts` (`/ventas`, "Ventas", ícono `Receipt`, `soloSocio`, después de Vender) y `lib/types.ts`

- [ ] **Paso 1:** Construye la página:
  - **Arriba:** resumen del día de lo que llevan cargado: pares, bruto, comisión y neto por socio. Se calcula en el cliente con las ventas activas de hoy del feed; el dashboard formal llega en la Fase 3.
  - **Lista de tickets** con `TicketVenta`: hora, vendedor, ubicación, método (y modalidad), total y, por renglón, foto, modelo, talla, `InsigniaSocio`, motivo en texto ("Único", "Alterna", "Inicio por más", "Volado"), precio, comisión y neto. Los cancelados se ven atenuados con su motivo.
  - **Consulta cada 3 s** con `despues_de` = el id mayor conocido; las nuevas se agregan arriba con una animación breve. Si la pestaña está oculta (`document.visibilityState`), se pausa. Respeta la regla de lint `set-state-in-effect`: el setState va dentro del `.then`.
  - **Cancelar:** botón en el ticket que abre un Modal con el motivo obligatorio y una confirmación. Al terminar, Toast "Venta cancelada; los pares regresaron a su dueño".
- [ ] **Paso 2:** Verificación:
  - `tsc`, `eslint` y `build` sin avisos.
  - En el navegador, con **dos pestañas**: el vendedor (en celular) vende en una y el socio ve la venta en la otra en menos de 5 s.
  - Cancelar esa venta y comprobar en `/inventario` que el par regresó a su dueño.
- [ ] **Paso 3:** Commit `TenisV0.2.8 feed de ventas`.

### Task 8: Cierre de la fase

- [ ] **Paso 1:** Actualiza `CLAUDE.md`:
  - Tablas y enums nuevos, la regla de asignación con su bloqueo y orden, y dónde viven las tasas.
  - Endpoints nuevos y los schemas socio/vendedor.
  - El feed por consulta cada 3 s.
  - `/ventas` en las rutas.
  - Las decisiones de este plan.
- [ ] **Paso 2:** En `docs/PLAN-DESARROLLO.md`:
  - Marca la Fase 2 como terminada.
  - Pasa las decisiones 1 a 5 a §2.
  - Cambia "SSE" por "consulta cada 3 s" en §3.
- [ ] **Paso 3:** Corre `powershell -ExecutionPolicy Bypass -File scripts\verificar.ps1`. Esperado: "Todo en verde."
- [ ] **Paso 4:** Commit `TenisV0.3.0 Fase 2: ventas`.
