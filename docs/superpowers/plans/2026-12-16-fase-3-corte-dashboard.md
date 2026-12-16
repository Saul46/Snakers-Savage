# Fase 3: Corte y dashboard. Plan de implementación

> **Para agentes:** SUB-SKILL REQUERIDA: usa superpowers:subagent-driven-development o superpowers:executing-plans para implementar este plan tarea por tarea. Los pasos usan casillas (`- [ ]`) para el seguimiento.

**Meta:** Cada vendedor hace el corte de su caja al final del día. Los socios ven cuánto vendió cada uno de ellos (pares, bruto, comisión y neto) por día, semana o mes, y lo exportan a Excel.

**Arquitectura:**
- El backend agrega:
  - La tabla `cortes`: el cierre de caja de un vendedor en un día, con el efectivo contado.
  - Un servicio `reportes.py` con consultas que suman en SQL, con `Decimal`.
  - Un servicio `excel.py` (openpyxl).
  - Dos routers: `cortes.py` y `reportes.py`.
- El frontend:
  - Convierte `/` en el dashboard de los socios.
  - Agrega `/corte` para todos.
  - Agrega `/ajustes`, solo para socios, para editar las tasas de tarjeta. Aparece en el menú de escritorio, no en la barra inferior del celular.

**Stack:** El de las fases anteriores, más `openpyxl` en el backend.

**Spec:** `docs/PLAN-DESARROLLO.md` (§1 usuarios, §2 reglas, §4 Fase 3), `comisiones-tarjeta.md` y `CLAUDE.md`.

**Rama:** `fase-3-corte-dashboard`, que sale de `fase-2-ventas`. Los PR #1 a #3 siguen sin merge.

## Decisiones (el dueño puede corregirlas)

1. **El corte es por vendedor y por día.** El efectivo lo cobra cada quien, así que cada usuario cierra su propia caja. Ve sus ventas de hoy separadas por método de pago, escribe cuánto efectivo contó y el sistema guarda lo esperado, lo contado y la diferencia. Cada usuario cierra una sola vez por día: un segundo cierre da 409. Después del cierre se puede seguir vendiendo, y el corte muestra aparte "vendido después del cierre".
2. **El vendedor solo ve su corte de hoy**, sin socio ni comisiones. Los socios ven el corte de cualquier día, filtrado por ubicación o por vendedor, con los cierres registrados y sus diferencias.
3. **Dashboard:**
   - Los dos socios ven a Negro y a Verde lado a lado, porque los ADMIN "lo ven todo".
   - Período de día, semana (de lunes a domingo) o mes, con flechas para ir al anterior y al siguiente.
   - Cuatro cifras por socio (pares, bruto, comisión, neto) y un desglose por día con barras.
   - Las ventas canceladas no cuentan. El filtro de ubicación es opcional.
4. **Excel:**
   - Un archivo `.xlsx` por rango de fechas (máximo 366 días), con tres hojas: "Resumen" (por socio), "Ventas" (un renglón por par, canceladas incluidas y marcadas) y "Cortes".
   - El dinero va como número con formato de pesos, no como texto.
   - Solo socios.
5. **Pantalla de tasas de tarjeta** (prometida en la Fase 2): `/ajustes`. Para no saturar la barra del celular (ya tiene 7 rutas), no va en ella; se llega desde un enlace en el dashboard.
6. **Pendientes menores de la Fase 2** que afectan a esta fase se cierran en la Task 1. El neto negativo en pares muy baratos con tarjeta queda como regla de negocio: se permite y se documenta.

## Restricciones globales

- Todo en español. Los 422 llevan `detail` como texto; cada `PydanticCustomError` nuevo se registra en `_TIPOS_PROPIOS`.
- Dinero en `Decimal` de punta a punta. Se suma en SQL con `func.sum` sobre `Numeric`, y nunca con float. En JSON viaja como texto.
- Las fechas de venta se guardan en hora local de Ciudad de México (comprobado: `show timezone` → `America/Mexico_City`). Un día es `[fecha 00:00, fecha+1 00:00)`.
- **Al VENDEDOR nunca se le envía socio, comisión ni neto.** Su corte usa un schema aparte.
- Migración `0005_cortes`. Python solo dentro del contenedor. Antes de usar APIs de Next, lee `frontend/node_modules/next/dist/docs/`. Antes de dibujar las barras del dashboard, carga la skill `dataviz`.
- Commits `TenisV0.3.x` por tarea; la fase cierra en `TenisV0.4.0`.

## Foco de revisión

1. **Bordes de fecha:** una venta a las 23:59:59 cuenta en ese día y una a las 00:00:00 en el siguiente. La semana del domingo 20 de diciembre de 2026 va del lunes 14 al domingo 20.
2. **Canceladas:** no suman en el dashboard ni en el corte. Si una venta en efectivo se cancela después del cierre, el corte lo muestra como diferencia, no lo esconde.
3. **El vendedor** no recibe `socio`, `comision`, `neto` ni cortes de otros (recorrido recursivo de llaves y 403 en los endpoints de socio).
4. **Sumas exactas:** la suma de los renglones de un socio cuadra con el total de los tickets al centavo, también con promociones y comisiones repartidas.
5. **El Excel** se abre, sus celdas de dinero son numéricas y la suma de la hoja "Ventas" (activas) es igual al bruto de "Resumen".

---

## Estructura de archivos

```
backend/
  requirements.txt            + openpyxl==3.1.5
  app/models.py               + Corte
  app/schemas.py              + schemas de corte, dashboard y validaciones de cobro
  app/services/reportes.py    rango_periodo(), resumen_socios(), corte_del_dia()
  app/services/excel.py       libro_reporte() -> bytes
  app/routers/cortes.py       /cortes/hoy, /cortes/dia, /cortes (POST, GET)
  app/routers/reportes.py     /reportes/socios, /reportes/excel
  app/migrations/versions/0005_cortes.py
  tests/test_cortes.py  tests/test_reportes.py  tests/test_excel.py
frontend/src/
  lib/api.ts                  + api.descargar(ruta, nombre)
  lib/rutas.ts                + /corte (todos), /ajustes (socio, fueraDeBarra)
  lib/types.ts                + Corte, CorteDia, ResumenSocios
  app/page.tsx                dashboard de socios
  app/corte/page.tsx          corte de caja
  app/ajustes/page.tsx        tasas de tarjeta y parámetros de cobro
  components/AppShell.tsx     la barra inferior omite rutas fueraDeBarra
```

---

### Task 1: Preparación (pendientes de la Fase 2)

**Archivos:** `schemas.py`, `services/ventas.py`, `app/vender/page.tsx`, `app/ventas/page.tsx`. Pruebas en `tests/test_ventas.py`, `tests/test_cancelacion.py` y `tests/test_comisiones.py`.

- [ ] **Paso 1:** Escribe las pruebas que fallan:
  - `test_promocion_menor_a_un_centavo_por_par_422`: `total_promocion="0.02"` con 3 pares → 422 con `detail` "el total de promoción debe dar al menos $0.01 por par" (el chequeo va en el `model_validator` de `VentaIn`, tipo `promocion_insuficiente`).
  - `test_parametros_por_clave`: PUT `comision_base_pct` con `3` → 422 y PUT `iva_comision` con `1` → 422 (los dos deben ser < 1); PUT `cargo_fijo` con `5` → 200 (< 100). El chequeo va en el router, porque depende de la clave; 422 con un `detail` en español.
  - `test_cancelada_en_usa_la_hora_de_la_bd`: `cancelada_en` ≥ `fecha` de la venta, con el mismo reloj (`func.now()`).
- [ ] **Paso 2:** Corre pytest. Esperado: fallan las tres.
- [ ] **Paso 3:** Implementa. En `cancelar_venta`, `venta.cancelada_en = func.now()` y refresca antes de armar la bitácora.
- [ ] **Paso 4:** Frontend:
  - En `/vender`, con la promoción activa no se validan los precios por renglón: `preciosOk` solo aplica sin promoción.
  - En `/ventas`, si cancelar da 409, se recarga esa venta con `GET /ventas/{id}` y se reemplaza en la lista.
  - Verifica con `tsc` y `eslint`.
- [ ] **Paso 5:** En `PLAN-DESARROLLO.md` §2.3, agrega: "Con tarjeta, un par muy barato puede quedar con neto negativo, porque el cargo fijo se reparte entre los pares; se permite".
- [ ] **Paso 6:** Corre pytest y ruff. Commit `TenisV0.3.2 pendientes de la Fase 2`.

### Task 2: Corte de caja (backend)

**Archivos:**
- Crear: `services/reportes.py` (`corte_del_dia`), `routers/cortes.py` y `tests/test_cortes.py`.
- Modificar: `models.py`, `schemas.py` y `main.py`. Crear la migración `0005_cortes`.

**Interfaces:**
- Produce:
  - `Corte(id, fecha: Date, usuario_id, ubicacion_id, creado_en, efectivo_esperado, efectivo_contado, diferencia: Numeric(10,2), totales: JSONB, nota: String(200) | None)`, con `UniqueConstraint("usuario_id", "fecha", name="uq_corte_usuario_dia")`. `totales` guarda la foto del momento: `{metodo: {tickets, pares, total}}`.
  - `corte_del_dia(db, fecha: date, ubicacion_id: int | None, usuario_id: int | None) -> dict` con:
    - `fecha`;
    - `por_vendedor`: `[{usuario {id, nombre}, ubicacion {id, nombre}, tickets, pares, por_metodo {EFECTIVO, TARJETA, TRANSFERENCIA: {tickets, pares, total}}, total, comision, canceladas {tickets, total}, cierre: CorteOut | None, vendido_despues_del_cierre}]`;
    - `totales`: la suma de lo anterior.
  - Las cantidades se cuentan sobre ventas `ACTIVA`. `canceladas` es aparte.
  - `vendido_despues_del_cierre` = efectivo esperado actual − `cierre.efectivo_esperado`. Puede ser negativo si se canceló algo después del cierre.
  - Rutas:
    - `GET /cortes/hoy` (usuario): el corte del usuario que llama, de hoy. Un VENDEDOR recibe `CorteVendedorOut`, sin `comision`.
    - `GET /cortes/dia?fecha=&ubicacion_id=&usuario_id=` (socio): `fecha` es obligatoria.
    - `POST /cortes` (usuario) con `{efectivo_contado ≥ 0, nota?}`: cierra el corte de hoy de quien llama. Guarda el esperado (el efectivo de sus ventas activas de hoy), lo contado y la diferencia (contado − esperado), y lo anota en la bitácora como `CIERRE_CAJA`. Si ya cerró hoy → 409 "Ya cerraste la caja de hoy".
    - `GET /cortes?desde=&hasta=&usuario_id=` (socio): los cierres registrados.

- [ ] **Paso 1:** Escribe las pruebas que fallan en `test_cortes.py`. Las ventas se crean por la API; para ponerles fecha, usa un helper que actualice `ventas.fecha` con SQL directo.
  - `test_corte_hoy_por_metodo`: efectivo 1499, tarjeta msi3 1000 y transferencia 899 → los tres totales, 3 tickets y el total 3398.00.
  - `test_canceladas_no_suman`: una venta cancelada solo aparece en `canceladas`.
  - `test_borde_de_medianoche`: una venta a las 23:59:59 del día 15 y otra a las 00:00:00 del 16 → cada una cae en su día.
  - `test_cerrar_caja`: con esperado 1499 y contado 1450 → diferencia −49.00, la bitácora tiene `CIERRE_CAJA` y un segundo cierre da 409.
  - `test_vendido_despues_del_cierre`: se cierra, se vende otra en efectivo por 899 → `vendido_despues_del_cierre` = 899.00.
  - `test_cancelar_despues_del_cierre`: se cierra y luego se cancela la venta → `vendido_despues_del_cierre` = −1499.00.
  - `test_vendedor_ve_solo_su_corte`: recorrido recursivo sin `socio`, `comision` ni `neto`. Además, `GET /cortes/dia` y `GET /cortes` dan 403.
  - `test_filtros_por_ubicacion_y_vendedor`.
- [ ] **Paso 2:** Corre pytest. Esperado: fallan.
- [ ] **Paso 3:** Implementa. Genera `0005_cortes` y revísala.
- [ ] **Paso 4:** Corre pytest, ruff y `alembic check`. Commit `TenisV0.3.3 corte de caja`.

### Task 3: Resumen por socio (backend)

**Archivos:** `services/reportes.py` (`rango_periodo` y `resumen_socios`), `routers/reportes.py` y `tests/test_reportes.py`.

**Interfaces:**
- Produce:
  - `rango_periodo(periodo: Literal["dia","semana","mes"], fecha: date) -> tuple[date, date]`: devuelve `(desde, hasta)` con `hasta` inclusivo. La semana va de lunes a domingo; el mes, del día 1 al último.
  - `resumen_socios(db, desde: date, hasta: date, ubicacion_id: int | None) -> dict`:
    - `{desde, hasta, socios: [{clave, nombre, pares, bruto, comision, neto}], por_dia: [{fecha, socios: {NEGRO: {...}, VERDE: {...}}}]}`;
    - incluye todos los días del rango, aunque no tengan ventas (en ceros);
    - agrupa con `func.date(Venta.fecha)` sobre los renglones de ventas `ACTIVA`.
  - `GET /reportes/socios?periodo=semana&fecha=2026-12-20&ubicacion_id=` (socio). Un rango de más de 366 días → 422.

- [ ] **Paso 1:** Escribe las pruebas que fallan:
  - `test_rango_periodo`, parametrizada:
    - día 2026-12-20 → (12-20, 12-20);
    - semana del domingo 2026-12-20 → (12-14, 12-20);
    - semana del lunes 2026-12-14 → (12-14, 12-20);
    - mes de 2026-02-10 → (02-01, 02-28);
    - mes de 2028-02-10 → (02-01, 02-29).
  - `test_resumen_por_socio_con_promocion_y_tarjeta`:
    - con la venta de la Fase 2 (3 pares, msi3, promo $1,000), se suma por socio;
    - bruto NEGRO + VERDE = 1000.00 y comisión NEGRO + VERDE = 88.97;
    - el neto de cada socio = su bruto − su comisión.
  - `test_resumen_excluye_canceladas`.
  - `test_por_dia_incluye_dias_sin_ventas`: una semana devuelve 7 días.
  - `test_vendedor_403`.
- [ ] **Paso 2:** Corre pytest. Esperado: fallan.
- [ ] **Paso 3:** Implementa.
- [ ] **Paso 4:** Corre pytest y ruff. Commit `TenisV0.3.4 resumen por socio`.

### Task 4: Exportar a Excel (backend)

**Archivos:** `requirements.txt` (`openpyxl==3.1.5`), `services/excel.py`, `routers/reportes.py` y `tests/test_excel.py`.

**Interfaces:**
- Produce:
  - `libro_reporte(db, desde: date, hasta: date, ubicacion_id: int | None) -> bytes`, con tres hojas:
    - **"Resumen"**: el período en la fila 1, luego una tabla con encabezados `Socio | Pares | Bruto | Comisión | Neto`.
    - **"Ventas"**: `Fecha | Ticket | Vendedor | Ubicación | Método | Modalidad | Modelo | Talla | Socio | Motivo | Precio de lista | Precio | Comisión | Neto | Estado`, con nombres en español (`NOMBRE_MOTIVO` y demás, igual que el frontend).
    - **"Cortes"**: `Fecha | Vendedor | Ubicación | Efectivo esperado | Efectivo contado | Diferencia | Nota`.
  - Formato:
    - El dinero va como número con formato `"$"#,##0.00`; la fecha, como fecha.
    - Encabezados en negrita, primera fila congelada y anchos de columna razonables.
  - `GET /reportes/excel?desde=&hasta=&ubicacion_id=` (socio):
    - responde `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet` con `Content-Disposition: attachment; filename="snakers-savage-<desde>-a-<hasta>.xlsx"`;
    - `desde > hasta` o un rango de más de 366 días → 422.

- [ ] **Paso 1:** Escribe las pruebas que fallan, abriendo la respuesta con `openpyxl.load_workbook(BytesIO(r.content))`:
  - `test_excel_hojas_y_encabezados`.
  - `test_excel_dinero_numerico_y_cuadra`: las celdas de precio son `Decimal` o `float`, no texto, y la suma de "Precio" de las filas activas es igual al bruto total de "Resumen".
  - `test_excel_marca_canceladas`.
  - `test_excel_rango_invalido_422`.
  - `test_excel_vendedor_403`.
- [ ] **Paso 2:** Reconstruye la imagen del backend (`docker compose up -d --build backend`) y corre pytest. Esperado: fallan.
- [ ] **Paso 3:** Implementa.
- [ ] **Paso 4:** Corre pytest y ruff. Commit `TenisV0.3.5 exportar a Excel`.

### Task 5: Dashboard de socios (`/`)

**Archivos:** `app/page.tsx`, `lib/types.ts` y `lib/api.ts` (con `api.descargar(ruta, nombreArchivo)`: hace fetch con el token, lo convierte en blob y lo descarga con un `<a download>` temporal).

- [ ] **Paso 1:** Carga la skill `dataviz` antes de dibujar las barras.
- [ ] **Paso 2:** Construye la pantalla:
  - **Arriba:** un `Segmentado` (Día · Semana · Mes), flechas de anterior y siguiente, la etiqueta del rango ("Semana del 14 al 20 de dic") y un selector de ubicación (Todas o cada una).
  - **Una tarjeta por socio** con `InsigniaSocio`: el neto grande y debajo pares, bruto y comisión. La tarjeta del socio de la cuenta va primero.
  - **Desglose por día** en semana y mes: barras horizontales del neto de cada socio por día, con los colores `socio-negro` y `socio-verde` y la cifra al lado.
  - **Botón "Exportar a Excel"**: descarga el rango que se está viendo.
  - **Enlace "Tasas de tarjeta"** a `/ajustes`.
- [ ] **Paso 3:** Verifica:
  - `tsc`, `eslint` y `build` sin avisos.
  - En el navegador, en celular y escritorio: las cifras de la semana cuadran con el feed de `/ventas`.
  - El Excel se descarga y se abre con `openpyxl` en el contenedor.
- [ ] **Paso 4:** Commit `TenisV0.3.6 dashboard de socios`.

### Task 6: Corte de caja (`/corte`)

**Archivos:** `app/corte/page.tsx`, `lib/rutas.ts` (`/corte`, "Corte", ícono `Calculator`, para todos) y `lib/types.ts`.

- [ ] **Paso 1:** Construye la pantalla. Hay dos vistas, según el rol:
  - **Vendedor o socio, "Mi caja de hoy":**
    - Tickets y pares, una tarjeta por método de pago con su total, y el efectivo esperado grande.
    - Si no ha cerrado: un campo "Efectivo contado" (`inputMode="decimal"`), una nota opcional y el botón **Cerrar caja**, que pide confirmación con `useConfirmar` mostrando la diferencia.
    - Si ya cerró: lo esperado, lo contado y la diferencia (verde si es 0, roja si no), más "vendido después del cierre" si no es 0.
  - **Solo socios, "Cortes del día":**
    - Una fecha (por defecto hoy) y los filtros de ubicación y vendedor.
    - Una fila por vendedor con sus totales por método, comisión, canceladas y su cierre (o "Sin cerrar").
- [ ] **Paso 2:** Agrega la ruta. Con esto, el vendedor tiene 2 rutas en la barra inferior.
- [ ] **Paso 3:** Verifica:
  - `tsc`, `eslint` y `build`.
  - En el navegador, como `vende_local` en celular: ver el corte, cerrar con una diferencia y ver el 409 si se intenta otra vez.
  - Como socio: ver ese cierre en "Cortes del día".
- [ ] **Paso 4:** Commit `TenisV0.3.7 pantalla de corte`.

### Task 7: Tasas de tarjeta (`/ajustes`)

**Archivos:** `app/ajustes/page.tsx`, `lib/rutas.ts` (`fueraDeBarra?: boolean` en `RutaNav`; `/ajustes`, "Ajustes", ícono `Settings`, `soloSocio`, `fueraDeBarra`) y `components/AppShell.tsx` (la barra inferior filtra `fueraDeBarra`).

- [ ] **Paso 1:** Construye la pantalla:
  - Una tabla con las 4 modalidades: el nombre y la tasa de MSI en porcentaje (se muestra 4.57 y se manda 0.0457).
  - Los 3 parámetros: comisión base en %, cargo fijo en $ e IVA de la comisión en %.
  - Cada fila se edita en línea y se guarda por separado, con Toast.
  - Un ejemplo vivo debajo: "Un cobro de $1,000 a 3 MSI paga $88.97 de comisión", calculado con los valores actuales con la misma fórmula de `/vender`. Para no duplicarla, se mueve a `lib/cobro.ts` y la usan las dos pantallas.
- [ ] **Paso 2:** Verifica:
  - `tsc`, `eslint` y `build`.
  - En el navegador: cambiar 3 MSI a 5 % → el ejemplo cambia y una venta nueva cobra con la tasa nueva. Después se regresa a 4.57 %.
- [ ] **Paso 3:** Commit `TenisV0.3.8 pantalla de tasas`.

### Task 8: Cierre de la fase

- [ ] **Paso 1:** Actualiza `CLAUDE.md`:
  - La tabla `cortes`, los endpoints nuevos, `openpyxl` y `api.descargar`.
  - Las rutas `/corte` y `/ajustes`, y `fueraDeBarra`.
  - El estado: "Sigue la Fase 4: tianguis".
- [ ] **Paso 2:** En `docs/PLAN-DESARROLLO.md`:
  - Marca la Fase 3 como terminada.
  - Pasa las decisiones 1 a 5 a §2 (un nuevo §2.5 "Corte de caja y reportes").
- [ ] **Paso 3:** Corre `powershell -ExecutionPolicy Bypass -File scripts\verificar.ps1`. Esperado: "Todo en verde."
- [ ] **Paso 4:** Commit `TenisV0.4.0 Fase 3: corte y dashboard`.
