# Fase 4: Tianguis. Plan de implementación

> **Para agentes:** SUB-SKILL REQUERIDA: usa superpowers:subagent-driven-development o superpowers:executing-plans para implementar este plan tarea por tarea. Los pasos usan casillas (`- [ ]`) para el seguimiento.

**Meta:** Los socios dan de alta sus tianguis, arman cada evento semanal pasando pares del Local, el vendedor del tianguis vende ahí con el precio del evento y la regla "uno y uno" del evento, y al cerrar el evento lo que sobró regresa al Local con su mismo dueño.

**Arquitectura:**
- **Cada evento es una ubicación propia** (PLAN-DESARROLLO §2.1 ya lo decidía: "cada evento de tianguis es una ubicación nueva"). Al crear un evento se crea una fila en `ubicaciones` con el tipo nuevo `EVENTO`, ligada a la tabla `eventos_tianguis`. Así `existencias`, `asignar_par`, `sumar_existencia`, `disponibles` y la cancelación siguen funcionando sin cambios, porque todo ya va por `ubicacion_id`, y la alternancia de cada evento empieza desde cero.
- Las ubicaciones `EVENTO` no aparecen en `GET /ubicaciones`. Cuando un filtro pide un tianguis (lugar fijo), se expande a ese lugar más todos sus eventos (`ids_de_ubicacion`).
- El vendedor sigue asignado al **lugar** del tianguis (como en la Fase 0) y vende en el evento **abierto** de ese lugar. Solo puede haber un evento abierto por tianguis.
- Pasar pares del Local al evento es un **traspaso** (tablas `traspasos` y `traspaso_detalle`, como las entradas). Cerrar el evento regresa todo al Local y lo deja de solo lectura.

**Stack:** El de las fases anteriores. Sin dependencias nuevas.

**Spec:** `docs/PLAN-DESARROLLO.md` (§1 usuarios, §2.1 asignación, §2.2 precios, §4 Fase 4), `CLAUDE.md`.

**Rama:** `fase-4-tianguis`, que sale de `fase-3-corte-dashboard`. Los PR #1 a #4 siguen sin merge.

## Decisiones (el dueño puede corregirlas)

1. **Precio por evento.** Al crear el evento se escribe el precio único de ese tianguis (prellenado con el del último evento). Todos los modelos y tallas se venden a ese precio. Cambiar el precio de un evento no cambia los anteriores. El vendedor lo puede editar en el ticket y usar promociones, igual que en el Local.
2. **Un evento abierto por tianguis.** Mientras está abierto se le pueden pasar más pares cuantas veces haga falta. No hay traspasos de regreso a mano: todo regresa al cerrar.
3. **Los socios también pueden vender en un evento abierto.** En `/vender` eligen "Local" o uno de los eventos abiertos. El vendedor no elige: vende en el evento abierto de su tianguis, y si no hay uno ve "No hay tianguis abierto".
4. **Cerrar es definitivo.** Regresa al Local cada par que quedó, con el mismo socio; queda en la bitácora (`CIERRE_EVENTO`) y el evento ya no acepta ventas ni traspasos. Si después se cancela una venta de un evento cerrado, el par regresa al **Local**.
5. **Corte por usuario.** El corte de caja de la Fase 3 agrupaba por (usuario, lugar); con eventos, un vendedor vende en el evento y cierra su caja en su tianguis, y salía una fila fantasma. Ahora es una fila por usuario (esto cierra dos pendientes de la Fase 3).
6. **Barra del celular.** Con "Tianguis" el socio tendría 9 opciones. La barra del socio queda con 5 (Inicio, Vender, Ventas, Inventario, Tianguis) y un botón **Más** que abre el resto (Corte, Entradas, Modelos, Usuarios, Ajustes). El vendedor sigue viendo sus 2 (Vender y Corte).

## Restricciones globales

- Todo en español. Los 422 llevan `detail` como texto; cada `PydanticCustomError` nuevo se registra en `_TIPOS_PROPIOS`.
- Dinero en `Decimal`; en JSON viaja como texto.
- **Existencias solo con `sumar_existencia`**, en el orden global de bloqueo (modelo, talla, socio). Además, ventas, traspasos y cierre de un evento bloquean primero la fila del evento (`SELECT … FOR UPDATE`), siempre antes que las existencias.
- **Al VENDEDOR nunca se le envía socio, comisión ni neto**, tampoco del inventario del evento: él solo ve `disponibles` (suma de los dos socios).
- Migraciones `0006_tianguis` y `0007_traspasos`. El valor `EVENTO` del enum `tipo_ubicacion` se agrega a mano con `ALTER TYPE … ADD VALUE` (CLAUDE.md §3); en `downgrade` no se puede quitar un valor de un enum de Postgres: se deja documentado.
- Python solo en el contenedor. Antes de usar APIs de Next, lee `frontend/node_modules/next/dist/docs/`. Antes de dibujar una gráfica, carga la skill `dataviz`.
- Commits `TenisV0.4.x` por tarea; la fase cierra en `TenisV0.5.0`.

## Foco de revisión

1. **Cierre contra venta al mismo tiempo:** si el socio cierra el evento mientras el vendedor cobra, o la venta entra antes y el par no regresa, o el cierre entra antes y la venta recibe 409. Nunca un par vendido y regresado a la vez.
2. **Cancelar después del cierre:** el par regresa al Local, no a un evento cerrado donde nadie puede venderlo.
3. **Vendedor sin evento abierto** o con su tianguis desactivado: 409 claro en `/ventas`, `/ventas/disponibles` y `/ventas/lugar`, sin error 500.
4. **Traspaso que no alcanza:** si el Local no tiene los pares pedidos de un socio, 409 que nombra el par y no se mueve nada.
5. **Los números cuadran** en el recorrido completo: llevados = vendidos + regresados, por socio y en total, y el bruto del evento es la suma de sus ventas activas.

---

## Estructura de archivos

```
backend/
  app/models.py               + TipoUbicacion.EVENTO, EventoTianguis, EstadoEvento, Traspaso, TraspasoDetalle
  app/schemas.py              + ubicaciones (alta), eventos, traspasos, lugar de venta, resumen de evento, reporte de tianguis
  app/services/tianguis.py    crear_tianguis, crear_evento, evento_abierto, traspasar, cerrar_evento, resumen_evento, ids_de_ubicacion
  app/services/ventas.py      ubicacion_de_venta(db, usuario, evento_id) con eventos; precio del evento; cancelar a Local si está cerrado
  app/services/reportes.py    corte por usuario; filtros con ids_de_ubicacion; reporte_tianguis
  app/routers/catalogos.py    + POST/PUT /ubicaciones, /activar, /desactivar
  app/routers/eventos.py      /eventos…
  app/migrations/versions/0006_tianguis.py
  tests/test_tianguis.py  tests/test_eventos.py  tests/test_recorrido_tianguis.py
frontend/src/
  lib/rutas.ts                + /tianguis; masMenu en RutaNav
  components/AppShell.tsx     barra del socio: 5 + "Más"
  app/tianguis/page.tsx       lugares, eventos y reporte
  app/tianguis/[id]/page.tsx  detalle del evento: inventario, armar, resumen, cerrar
  app/vender/page.tsx         lugar de venta y precio del evento
```

---

### Task 1: Lugares de tianguis y eventos (backend)

**Archivos:** `models.py`, `schemas.py`, `services/tianguis.py`, `routers/catalogos.py`, `routers/eventos.py`, `main.py`, migración `0006_tianguis`, `tests/test_tianguis.py`, `conftest.py` (truncar las tablas nuevas y borrar las ubicaciones que no son el Local).

**Interfaces:**
- Produce:
  - `TipoUbicacion.EVENTO`. `EstadoEvento` ABIERTO|CERRADO.
  - `EventoTianguis(id, tianguis_id → ubicaciones (TIANGUIS), ubicacion_id → ubicaciones (EVENTO, única), fecha: Date, precio: Numeric(10,2) > 0, estado, nota: String(200) | None, creado_en, creado_por_id, cerrado_en | None, cerrado_por_id | None)`. Únicos: `(tianguis_id, fecha)`, y un índice parcial único en `tianguis_id` donde `estado = 'ABIERTO'`.
  - La ubicación del evento se llama `"<tianguis> <dd/mm/aaaa>"`.
  - `ids_de_ubicacion(db, ubicacion_id) -> list[int]`: el id mismo y, si es un tianguis, los de todas sus ubicaciones de evento.
  - `evento_abierto(db, tianguis_id, bloquear: bool = False) -> EventoTianguis | None`.
  - Rutas (socio salvo que se diga):
    - `GET /ubicaciones` (usuario): ya no lista las de tipo `EVENTO`.
    - `POST /ubicaciones {nombre}` → crea un TIANGUIS (duplicado sin mayúsculas → 409). `PUT /ubicaciones/{id} {nombre}`. `POST /ubicaciones/{id}/desactivar` (409 si tiene evento abierto; el Local no se desactiva → 400) y `/activar`.
    - `POST /eventos {tianguis_id, fecha, precio, nota?}`: tianguis inexistente → 404; inactivo o que no es TIANGUIS → 422; ya hay uno abierto → 409 "Ya hay un evento abierto en …"; misma fecha → 409.
    - `GET /eventos?tianguis_id=&estado=&limite=50` (más recientes primero) y `GET /eventos/{id}`. `EventoOut = {id, tianguis {id, nombre}, ubicacion {id, nombre}, fecha, precio, estado, nota, creado_en, cerrado_en, pares_en_evento}`.
    - `PUT /eventos/{id} {precio?, nota?}`: solo abierto (cerrado → 409).

- [ ] **Paso 1:** Pruebas que fallan en `test_tianguis.py`: alta, renombre y duplicado de tianguis; `GET /ubicaciones` sin eventos; crear evento (crea su ubicación EVENTO); segundo abierto → 409; misma fecha → 409; tianguis desactivado → 422; desactivar con evento abierto → 409; vendedor → 403 en todo lo de socio; `ids_de_ubicacion` de un tianguis con 2 eventos.
- [ ] **Paso 2:** Corre pytest. Esperado: fallan.
- [ ] **Paso 3:** Implementa. Genera `0006_tianguis`, agrega a mano el `ALTER TYPE tipo_ubicacion ADD VALUE 'EVENTO'` (fuera de la transacción: `op.get_context().autocommit_block()`) y revisa el archivo.
- [ ] **Paso 4:** pytest, ruff y `alembic check`. Commit `TenisV0.4.2 tianguis y eventos`.

### Task 2: Armar el evento con traspasos (backend)

**Archivos:** `models.py`, `schemas.py`, `services/tianguis.py`, `routers/eventos.py`, migración `0007_traspasos`, `tests/test_eventos.py`.

**Interfaces:**
- Consume: `sumar_existencia`, `ExistenciaNegativa`/`SinExistencia`, `ubicacion_local`, `tabla_inventario(db, ubicacion_id, …)`.
- Produce:
  - `Traspaso(id, evento_id, fecha, usuario_id, total_pares)` y `TraspasoDetalle(traspaso_id, modelo_id, talla, socio_id, cantidad > 0)`.
  - `traspasar(db, usuario, evento, renglones) -> Traspaso`: bloquea el evento, exige ABIERTO, y por cada (modelo, talla, socio) en el orden global resta del Local y suma al evento. Si al Local no le alcanza → `SinExistencia` (409) con el mensaje "No hay suficientes pares de <marca nombre> talla <t> de <Negro|Verde> en el Local" y no se guarda nada.
  - `POST /eventos/{id}/traspasos {renglones: [{modelo_id, talla, negro ≥ 0, verde ≥ 0}]}` (1 a 200 renglones; un renglón en 0 y 0, o un modelo y talla repetido → 422) → `TraspasoOut`.
  - `GET /eventos/{id}/traspasos` y `GET /eventos/{id}/inventario?q=` (la misma forma que `GET /inventario`, con la ubicación del evento).

- [ ] **Paso 1:** Pruebas que fallan en `test_eventos.py`: un traspaso mueve 3 de Negro y 2 de Verde (el Local baja y el evento sube por socio); no alcanza → 409 con el nombre del par y nada se mueve; evento cerrado → 409; renglones inválidos → 422; dos traspasos seguidos se suman; `GET /eventos/{id}/inventario` cuadra.
- [ ] **Paso 2:** Corre pytest. Esperado: fallan.
- [ ] **Paso 3:** Implementa.
- [ ] **Paso 4:** pytest, ruff y `alembic check`. Commit `TenisV0.4.3 traspasos al evento`.

### Task 3: Vender en el evento y cerrarlo (backend)

**Archivos:** `services/ventas.py`, `services/tianguis.py`, `routers/ventas.py`, `routers/eventos.py`, `schemas.py`, `tests/test_eventos.py`, `tests/test_ventas.py`, `tests/test_cancelacion.py`.

**Interfaces:**
- Produce:
  - `VentaIn.evento_id: int | None` (solo lo usa un socio; si un vendedor lo manda, se ignora).
  - `ubicacion_de_venta(db, usuario, evento_id=None, bloquear=False) -> tuple[Ubicacion, EventoTianguis | None]`:
    - Socio sin `evento_id` → Local. Socio con `evento_id` → ese evento si está abierto; cerrado → 409 "El evento ya está cerrado"; inexistente → 404.
    - Vendedor del Local → Local. Vendedor de tianguis → el evento abierto de su tianguis; si no hay → 409 "No hay un tianguis abierto en <nombre>".
  - En un evento, `precio_lista` por omisión es `evento.precio` (no `precio_local`).
  - `GET /ventas/lugar?evento_id=` (usuario) → `{ubicacion {id, nombre}, evento: {id, nombre, precio} | null}`; mismos 409. `GET /ventas/disponibles` acepta `evento_id` (solo socio).
  - `cerrar_evento(db, usuario, evento) -> dict`: bloquea el evento, exige ABIERTO, regresa al Local cada existencia > 0 del evento en el orden global, pone CERRADO, `cerrado_en = func.now()`, `cerrado_por`, y escribe `CIERRE_EVENTO` en la bitácora con `{evento_id, regresados: {NEGRO: n, VERDE: n}}`. `POST /eventos/{id}/cerrar` → `{evento, regresados}`; ya cerrado → 409.
  - `cancelar_venta`: si la venta es de un evento CERRADO, el par regresa al Local.

- [ ] **Paso 1:** Pruebas que fallan:
  - `test_vendedor_tianguis_vende_en_su_evento`: precio del evento por omisión, `venta.ubicacion` es la del evento y la respuesta no trae socio.
  - `test_alternancia_por_evento`: el primer par del evento usa "inicio por más" o volado aunque en el Local ya haya alternancia.
  - `test_vendedor_sin_evento_abierto_409` (en `/ventas`, `/ventas/disponibles` y `/ventas/lugar`).
  - `test_socio_vende_en_evento` y `test_socio_evento_cerrado_409`.
  - `test_cerrar_evento_regresa_al_local`: 5 de Negro y 3 de Verde, se venden 2 → regresan los que quedan a cada socio; segundo cierre → 409; venta o traspaso después → 409.
  - `test_cancelar_venta_de_evento_cerrado_regresa_al_local`.
  - `test_cierre_bloquea_el_evento_antes_que_existencias`: con dos sesiones, una venta que tiene bloqueado el evento hace esperar al cierre (mismo estilo que `test_cancelar_bloquea_en_el_orden_global`).
- [ ] **Paso 2:** Corre pytest. Esperado: fallan.
- [ ] **Paso 3:** Implementa.
- [ ] **Paso 4:** pytest y ruff. Commit `TenisV0.4.4 ventas y cierre de evento`.

### Task 4: Corte por usuario y reportes de tianguis (backend)

**Archivos:** `services/reportes.py`, `services/excel.py`, `services/inventario.py` (`tabla_inventario`), `routers/reportes.py`, `routers/eventos.py`, `schemas.py`, `tests/test_cortes.py`, `tests/test_reportes.py`, `tests/test_eventos.py`.

**Interfaces:**
- Produce:
  - `corte_del_dia`: una fila por **usuario**. `FilaCorte.ubicacion` pasa a ser `ubicaciones: list[{id, nombre}]` (donde vendió ese día, más la del cierre). `vendido_despues_del_cierre` se calcula con todo su efectivo del día.
  - Todos los filtros `ubicacion_id` (corte, resumen por socio, Excel, inventario, feed de ventas) usan `ids_de_ubicacion`: pedir un tianguis incluye sus eventos.
  - `resumen_evento(db, evento) -> dict` y `GET /eventos/{id}/resumen` → `{evento, por_socio: {NEGRO, VERDE: {llevados, vendidos, regresados, en_evento, bruto, comision, neto}}, tickets, por_metodo, total}`. Llevados = suma de traspasos; regresados = lo del cierre.
  - `GET /reportes/tianguis?desde=&hasta=` → `{tianguis: [{id, nombre, eventos, pares, bruto}], modelos: [{modelo {id, marca, nombre}, pares, bruto}] (los 10 que más pares venden en eventos)}`. Máximo 366 días.

- [ ] **Paso 1:** Pruebas que fallan:
  - `test_corte_vendedor_tianguis_una_fila`: vende en el evento, cierra su caja → una sola fila, sin "cancelado después del cierre" falso.
  - `test_filtro_tianguis_incluye_eventos` (corte, resumen por socio, inventario).
  - `test_resumen_evento_cuadra`: llevados = vendidos + regresados (+ en_evento si sigue abierto), por socio.
  - `test_reporte_tianguis`: dos tianguis, los pares y el bruto de cada uno, y el orden de los modelos.
  - Vendedor → 403 en `/eventos/{id}/resumen` y `/reportes/tianguis`.
- [ ] **Paso 2:** Corre pytest. Esperado: fallan.
- [ ] **Paso 3:** Implementa. Ajusta `lib/types.ts` (`FilaCorte.ubicaciones`) y `app/corte/page.tsx` para que el build no se rompa.
- [ ] **Paso 4:** pytest, ruff, `tsc`. Commit `TenisV0.4.5 corte por usuario y reportes de tianguis`.

### Task 5: Pantallas de tianguis (`/tianguis` y `/tianguis/[id]`) y barra "Más"

**Archivos:** `app/tianguis/page.tsx`, `app/tianguis/[id]/page.tsx`, `lib/rutas.ts`, `components/AppShell.tsx`, `lib/types.ts`.

- [ ] **Paso 1:** `/tianguis` (solo socio, ícono `Tent`): tres secciones con `Segmentado`:
  - **Eventos:** abiertos primero, cada uno con su fecha, precio y pares en el evento; botón "Nuevo evento" (tianguis, fecha por omisión hoy, precio prellenado con el del último evento de ese tianguis).
  - **Lugares:** alta, renombre, activar y desactivar tianguis.
  - **Reporte:** rango (mes actual por omisión), tabla por tianguis y los 10 modelos que más se venden, con barras siguiendo la skill `dataviz` (un solo color, cifra al lado).
- [ ] **Paso 2:** `/tianguis/[id]` (lee primero en `node_modules/next/dist/docs/` cómo se leen los parámetros dinámicos en Next 16):
  - Encabezado con estado, precio (editable si está abierto) y resumen por socio (llevados, vendidos, regresados, bruto, comisión, neto).
  - **Armar:** buscar modelo (`BuscadorModelo`), ver lo que hay en el Local por talla y socio, y capturar cuántos de Negro y de Verde pasan por talla; se pueden juntar varios modelos y mandarlos en un traspaso.
  - **Inventario del evento** en la tabla de tallas (la misma presentación que `/inventario`).
  - **Cerrar evento** con `useConfirmar` que dice cuántos pares regresan de cada socio.
- [ ] **Paso 3:** Barra del celular (decisión 6): `RutaNav.masMenu?: boolean` en Corte, Entradas, Modelos, Usuarios y Ajustes (se quita `fueraDeBarra`). Para el socio, la barra muestra las rutas sin `masMenu` y un botón **Más** que abre un menú con las demás; para el vendedor se muestran todas las suyas. El menú de escritorio lista todas.
- [ ] **Paso 4:** `tsc`, `eslint`, `build`. En el navegador (celular): crear un tianguis y un evento, armarlo con dos modelos, ver el inventario y el botón Más.
- [ ] **Paso 5:** Commit `TenisV0.4.6 pantallas de tianguis`.

### Task 6: Vender en tianguis (`/vender`) y lugares en los filtros

**Archivos:** `app/vender/page.tsx`, `app/usuarios/page.tsx`, `app/page.tsx`, `app/ventas/page.tsx`, `app/inventario/page.tsx`, `lib/types.ts`.

- [ ] **Paso 1:** `/vender`:
  - Pide `GET /ventas/lugar` y muestra "Vendiendo en: <lugar>". El precio por omisión de cada par es el del evento cuando hay evento.
  - El socio tiene un selector de lugar (Local o cada evento abierto) que manda `evento_id` en `/ventas`, `/ventas/disponibles` y `/ventas/lugar`.
  - El vendedor de tianguis sin evento abierto ve `Vacio` "No hay un tianguis abierto" en lugar del aviso de la Fase 2.
- [ ] **Paso 2:** El formulario de usuarios ya lista los tianguis activos como lugar del vendedor; el dashboard, el feed y el inventario filtran por tianguis (el servidor ya incluye sus eventos).
- [ ] **Paso 3:** `tsc`, `eslint`, `build`. En el navegador, como vendedor de tianguis en celular: vender 2 pares al precio del evento; como socio: verlos en el feed y en el resumen del evento.
- [ ] **Paso 4:** Commit `TenisV0.4.7 vender en tianguis`.

### Task 7: Recorrido completo y cierre de la fase

- [ ] **Paso 1:** `tests/test_recorrido_tianguis.py::test_recorrido_completo` (el "Listo cuando" de la Fase 4): una entrada de 25 pares repartida 13 Negro / 12 Verde en varias tallas → se crea el tianguis y su evento a $500 → se pasan los 25 → un vendedor del tianguis hace 20 ventas de un par (mezcla de efectivo y tarjeta) → se cierra el evento → regresan 5 al Local. Comprueba, por socio y en total: llevados = vendidos + regresados; el Local queda con lo regresado; el bruto del evento = $10,000.00 (20 × $500); comisión y neto del resumen = suma de los renglones; y el resumen por socio del dashboard filtrado por ese tianguis da lo mismo.
- [ ] **Paso 2:** Actualiza `CLAUDE.md` (modelo de datos, endpoints, `ids_de_ubicacion`, orden de bloqueo con el evento, rutas y barra "Más", estado "Sigue la Fase 5: publicación") y `docs/PLAN-DESARROLLO.md` (Fase 4 terminada; decisiones 1 a 6 en un §2.6 "Tianguis" (el actual §2.6 pasa a §2.7); §2.4 ya no dice que el tianguis da 409).
- [ ] **Paso 3:** `powershell -ExecutionPolicy Bypass -File scripts\verificar.ps1`. Esperado: "Todo en verde."
- [ ] **Paso 4:** Commit `TenisV0.5.0 Fase 4: tianguis`.
