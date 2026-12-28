# Snakers Savage POS: plan de desarrollo

Versión 2026-12-15. Sustituye a `PLAN-Sneakers-Savage.md` donde se contradigan. Las respuestas del cliente están en `PREGUNTAS-Propuesta.md` y en la conversación del 2026-12-15.

## 1. Qué es y para qué

Es un punto de venta para celular (PWA) que reemplaza la libreta, el grupo de WhatsApp y el cotejo a mano. La tienda tiene dos socios: **Negro** (Saúl) y **Verde** (la novia). Cada par del inventario pertenece a uno de los dos. Cuando se registra una venta, el sistema decide solo de qué socio era el par y descuenta su inventario. Los socios ven sus ventas en bruto, la comisión de tarjeta y el neto.

**Usuarios**
- **Socios (ADMIN):** lo ven todo.
- **Vendedor de local:** solo ve y vende lo del Local.
- **Vendedor de tianguis:** solo ve y vende lo del tianguis que tiene asignado.

Los vendedores nunca ven de qué socio es un par, ni costos ni comisiones. Esto se oculta desde el servidor.

## 2. Reglas de negocio

### 2.1 Asignación "uno y uno" (reemplaza a "igualar" y al volado)
Al vender un modelo en una talla, el sistema aplica estas reglas dentro de la **misma ubicación** (el Local o un evento de tianguis):
1. Si solo un socio tiene existencia, el par es de ese socio.
2. Si los dos tienen existencia, se **alterna**: el par es del socio contrario al de la última venta activa de ese modelo, talla y ubicación.
3. Si no hay ventas previas, el par es del socio que **tiene más**.
4. Si no hay ventas previas y los dos tienen la misma cantidad, se hace un **volado** al registrar la venta. El sistema guarda el resultado, la hora y quién registró la venta, y nadie lo puede cambiar después.
5. Si nadie tiene existencia, la venta se bloquea.

Cada venta guarda el socio asignado y el motivo: `unico`, `alterna`, `inicio_mas` o `volado`.

Decisiones mías (se pueden corregir):
- La alternancia ve la última venta activa; una venta cancelada no cuenta.
- Llegar mercancía nueva no reinicia la alternancia.
- Cada evento de tianguis es una ubicación nueva, así que su alternancia empieza desde cero (reglas 3 y 4).

### 2.2 Precios y promociones
- En el Local, el precio es el del modelo y el vendedor lo puede editar.
- En los tianguis hay **un solo precio global**, sin importar talla ni modelo. Lo configuran los socios.
- En una promoción como "3 por $X", el total se reparte **por partes iguales entre los pares** del ticket. Por ejemplo, 2 de Verde y 1 de Negro da 66.67 % y 33.33 %. Los centavos sobrantes se asignan al último renglón.

### 2.3 Comisión de tarjeta
- Es la misma regla de Koala: 3 % + $1.00 por transacción. Las MSI suman 4.57 % (3 meses), 7.57 % (6) o 11.07 % (9). El IVA de 16 % se cobra sobre la comisión, nunca sobre el importe. Cada parte se redondea half-up a centavos. Las tasas viven en una tabla configurable. Detalle y casos de prueba: `comisiones-tarjeta.md`.
- La comisión **se le descuenta al dueño del par**. En un ticket con varios pares, la comisión total (con el $1 fijo y el IVA) se reparte en proporción al importe de cada renglón.
- Cada renglón guarda su precio, su comisión y su neto tal como estaban al momento de la venta.
- Con tarjeta, un par muy barato puede quedar con neto negativo, porque el cargo fijo se reparte entre los pares; se permite.

### 2.4 Cobro y cancelación (decididos en la Fase 2; se pueden corregir)
- Un ticket se paga con **un solo método**: efectivo, tarjeta (contado, 3, 6 o 9 MSI) o transferencia. Si el cliente paga una parte de cada forma, se registran dos tickets. Efectivo y transferencia no llevan comisión.
- Se cancela el **ticket completo**, nunca un par suelto. Solo los socios cancelan, con un motivo; cada par regresa a su dueño en el lugar donde se vendió.
- Los socios también venden: desde el Local o, si lo eligen, en un evento de tianguis abierto.
- El vendedor del Local vende en el Local. El de un tianguis vende en el evento abierto de su tianguis; si no hay uno abierto, la API le responde 409 y la pantalla le pide que un socio lo abra.

### 2.5 Corte de caja y reportes (decididos en la Fase 3; se pueden corregir)
- **El corte es por usuario y por día.** El efectivo lo cobra cada quien, así que cada uno cierra su propia caja una vez al día: ve sus ventas de hoy por método de pago, escribe el efectivo que contó y queda guardada la diferencia (contado − esperado). Se puede seguir vendiendo después del cierre; el corte lo muestra aparte.
- **El vendedor solo ve su caja de hoy**, sin socios ni comisiones. Los socios ven los cortes de cualquier día, por ubicación o por vendedor. Desde la Fase 4 el corte tiene **una fila por usuario** con los lugares donde vendió ese día (el vendedor de tianguis vende en el evento y cierra en su tianguis).
- **Dashboard:** los dos socios ven a Negro y Verde lado a lado (pares, bruto, comisión y neto) por día, semana de lunes a domingo o mes, con el neto por día en barras. Las ventas canceladas no cuentan.
- **Excel:** un archivo por rango de fechas (máximo 366 días) con tres hojas: resumen por socio, ventas par por par (canceladas incluidas y marcadas) y cortes. Solo socios.
- **Tasas de tarjeta:** se editan en Ajustes. Un cambio aplica a las ventas nuevas; las anteriores guardan la comisión con la que se cobraron.

### 2.6 Tianguis (decididos en la Fase 4; se pueden corregir)
1. **Precio:** se pone al crear cada evento, prellenado con el del evento anterior de ese tianguis. Cambiarlo no toca los eventos anteriores ni las ventas hechas. En el ticket se puede ajustar el precio y usar promociones, como en el Local.
2. **Un solo evento abierto por tianguis.** Lo que se lleva es **mercancía nueva**: se captura directo en el evento y **no se descuenta del Local** (corregido por el dueño el 27/12/2026). Mientras está abierto se le pueden agregar más pares. No hay regresos a mano: lo que sobra entra al Local al cerrar.
3. **Los socios también venden en tianguis:** en Vender escogen el Local o un evento abierto. El vendedor no escoge.
4. **Cerrar el evento** ingresa al inventario del Local cada par que sobró, con su mismo socio, y deja el evento de solo lectura. Cancelar una venta de un evento ya cerrado regresa el par al Local.
5. **Corte:** una sola fila por persona y por día (ver §2.5).
6. **Barra del celular del socio:** Inicio, Vender, Ventas, Inventario y Tianguis, más un botón **Más** con Corte, Entradas, Modelos, Usuarios y Ajustes. El vendedor ve Vender y Corte.
- Filtrar por un tianguis (dashboard, Excel, feed, cortes e inventario) incluye todos sus eventos.
- La asignación "uno y uno" se lleva por evento: cada evento empieza desde cero.

### 2.7 Cambios de pares (agregados después de la Fase 4)

- **Qué se cambia:** un par vendido, por otra talla u otro modelo (o el mismo, si tenía un defecto). No hay devoluciones de dinero.
- **Quién y dónde:** los socios (desde Ventas o Vender) y el vendedor del lugar (desde Vender, botón **Cambio**). Se buscan por modelo y por fecha: sin fecha salen las de los últimos 30 días, y con fecha las de ese día, aunque sea más vieja. El vendedor solo ve las ventas de su lugar, sin socios ni comisiones.
- **Inventario:** el par que regresa vuelve a su dueño en el lugar donde se hace el cambio; el nuevo sale de ahí con la regla "uno y uno".
- **Dinero:** el renglón pasa a ser el par nuevo y su dinero (precio, comisión y neto, sin cambiar) le cuenta al dueño del par nuevo. El ticket conserva su fecha y su total.
- **Diferencia:** se comparan precios de lista, así que un descuento (promoción o precio cambiado a mano) se conserva. Si la lista del par nuevo (en el lugar del cambio) es mayor que la del par que regresa, la diferencia se cobra en una venta aparte, del día del cambio, que no cuenta como par ni mueve inventario. Si cuesta menos, no se devuelve nada.
- **Cancelar:** cancelar la venta original cancela también sus diferencias y regresa el par que se llevó el cliente. Una diferencia no se cancela sola.
- **Resumen del evento:** los pares vendidos se cuentan con el dueño que tenían al salir del evento, así que un cambio hecho en otro lugar no lo descuadra. Los cambios hechos dentro del evento aparecen como "entraron" (el par que regresa) y "salieron" (el que se lleva). Siempre cuadra: llevados + entraron = vendidos + salieron + regresados + quedan. El dinero es del dueño del par que se llevó el cliente. El reporte de tianguis cuenta el modelo que salió del evento.
- **Registro:** cada cambio queda en la bitácora (`CAMBIO_PAR`) con quién, cuándo, el par que salió, el que entró, la diferencia y el motivo.

### 2.8 Existencias del vendedor

El vendedor tiene la pantalla **Existencias**: cada modelo que hay en su lugar (el Local, o el evento abierto de su tianguis) con su precio y cuántos pares quedan de cada talla, sumando a los dos socios sin decir de quién son. Se busca por modelo y se filtra por talla para contestar rápido "¿tienes el 5?".

### 2.9 Fuera de alcance por ahora
Reparto de gastos semanal, gastos de tianguis, pago a vendedores, devoluciones de dinero, modo sin señal, bodega separada y quién pagó cada compra (se trata como un gasto único).

## 3. Arquitectura

Sigue el `pos-tenis-CLAUDE.md` (se copia como `CLAUDE.md`):
- **Backend:** Python 3.11, FastAPI, SQLAlchemy 2.0, Pydantic 2, Alembic, pytest y ruff.
- **Base de datos:** PostgreSQL 15. Los montos en `Numeric(10,2)`.
- **Frontend:** Next.js 16 (App Router), React, TypeScript y Tailwind, como PWA.
- **Infraestructura:** Docker Compose. Contenedores `tenis_db`, `tenis_api`, `tenis_web` y `tenis_respaldos`. Alias `tenis-backend:8000` y `tenis-frontend:3000` en la red `proxy`.
- **Desarrollo:** API en 8001, BD en 5434 y web en 3001.
- **Producción:** VPS de OVHcloud detrás del Caddy compartido con Koala, en el dominio **tenis-pos.duckdns.org**.
- **Feed en vivo:** la pantalla de ventas consulta cada 3 s solo las ventas nuevas (`GET /ventas?despues_de=<id>`). Se descartó SSE para no mantener conexiones abiertas en el único worker ni pelear con el Caddy compartido.
- **Concurrencia:** la venta, la asignación y el descuento del inventario van en una sola transacción, con `SELECT ... FOR UPDATE` sobre las filas de existencias del modelo, talla y ubicación.

### Datos
- `usuarios`: nombre, usuario, hash bcrypt, rol (ADMIN o VENDEDOR), socio (si es ADMIN), ubicación asignada (si es VENDEDOR) y activo.
- `socios`: Negro y Verde.
- `modelos`: marca, nombre por color, foto, precio de local y activo.
- `ubicaciones`: **lugares fijos**, el Local y cada tianguis (nombre, tipo LOCAL o TIANGUIS, activa). El vendedor de tianguis se asigna a su lugar una sola vez.
- `eventos_tianguis`: la venta semanal de un tianguis (tianguis, fecha, precio, estado abierto o cerrado). Cada evento tiene su propia ubicación de tipo EVENTO, donde vive su inventario.
- `existencias`: modelo, talla, socio, ubicación y cantidad (≥ 0).
- `entradas` y `entrada_detalle`: mercancía que llega y su repartición entre Verde y Negro.
- `traspasos` y `traspaso_detalle`: mercancía nueva que se lleva a un evento, por socio (no sale del Local). Lo que entra al Local al cerrar queda en la bitácora (`CIERRE_EVENTO`).
- `ventas` (ticket) y `venta_renglones`: modelo, talla, socio, motivo, precio, comisión y neto.
- `tasas_tarjeta` y `parametros_cobro`: tasas de tarjeta. El precio de tianguis vive en cada evento.
- `bitacora`: cancelaciones, ajustes y cierres.

## 4. Fases

### Fase 0. Cimientos (terminada en TenisV0.1.1)
- `git init`, `CLAUDE.md`, `.gitattributes`, `.env.example` y docker compose con su override de desarrollo.
- FastAPI con `/api/v1/health`, Alembic, errores en español y CORS por variable de entorno.
- Login con JWT, bcrypt y límite de intentos; roles; usuarios que se desactivan en lugar de borrarse; admin inicial.
- Next 16 PWA: login, una pantalla de inicio por rol y navegación inferior.
- `scripts/verificar.ps1`: ruff, `alembic check`, pytest, tsc, eslint y build.

**Listo cuando:** un socio y un vendedor entran y cada uno ve su propia pantalla de inicio, y verificar.ps1 pasa sin errores.

### Fase 1. Catálogo e inventario (terminada en TenisV0.2.0)
- CRUD de modelos con foto y de usuarios; se asigna socio o ubicación a cada uno.
- Entrada de mercancía: modelo, tallas y cantidades, y la repartición Verde/Negro por talla. No se puede guardar si no cuadra.
- Inventario en tabla: modelos en filas y tallas de 2 a 9 en columnas, Negro arriba y Verde abajo, con filtro por ubicación y por socio.
- Ajuste manual con motivo, registrado en la bitácora.

**Listo cuando:** se captura una entrada de 25 pares repartidos 13/12 y la tabla lo muestra bien.

### Fase 2. Ventas (terminada en TenisV0.3.0)
- Servicio de asignación (§2.1) con pruebas: solo un socio con existencia, alternancia, inicio por el que tiene más, volado registrado en empate, bloqueo, cancelación y dos ventas simultáneas sin negativos.
- Pantalla de venta: buscar el modelo, tocar la talla (solo las que hay en su ubicación), agregar al ticket, elegir el método de pago (efectivo, tarjeta con modalidad o transferencia), escribir un total de promoción opcional y guardar.
- Cálculo de comisión y reparto proporcional (§2.2 y §2.3), con pruebas de la tabla de `comisiones-tarjeta.md`.
- El vendedor no recibe ni el socio ni la comisión.
- Cancelación, solo por socios: devuelve el inventario al dueño y queda en la bitácora.
- Feed en vivo para los socios.

**Listo cuando:** pasan las pruebas de asignación y comisiones, y una venta registrada en un celular aparece en el feed de otro en menos de 5 s.

### Fase 3. Corte y dashboard (terminada en `TenisV0.4.0`)
- Corte de caja del día por ubicación y vendedor, con totales por método de pago.
- Dashboard de cada socio: pares vendidos, bruto, comisión y neto por día, semana o mes. La semana va de lunes a domingo.
- Exportar a Excel.

### Fase 4. Tianguis (terminada en `TenisV0.5.0`)
- Crear el evento (tianguis, fecha y precio). El vendedor se asigna una vez a su tianguis, no a cada evento.
- Armar su inventario con mercancía nueva, escogiendo cuántos de cada socio por modelo y talla. No sale del Local (ver §2.6).
- Venta en el tianguis al precio global y con asignación por evento.
- **Cerrar evento:** con un botón, lo que sobró entra al Local con el mismo socio y el evento queda cerrado (solo lectura).
- Corte por evento y reporte de qué tianguis y qué modelos venden más.

**Listo cuando** se completa este recorrido: llega una caja de 25 repartida 13/12, se arma un tianguis, se hacen 20 ventas, se cierra el evento, entran 5 pares al Local y los números cuadran.

### Fase 5. Publicación y arranque
- Compose de producción, `deploy/respaldar.sh`, `deploy/actualizar.sh` y `PUBLICAR.md`.
- Bloque `tenis-pos.duckdns.org` en el Caddyfile compartido.
- Captura del inventario inicial a mano. No existe un Excel para importar.
- Una semana en paralelo con la libreta. Después, un primer tianguis con una sola caja.

### Fase 6. Después
Envíos, utilidad con el costo de cada par, alertas de tallas agotadas y resumen diario por WhatsApp.

## 5. Verificación global
- pytest de asignación, comisiones, reparto de promociones, permisos por rol y ubicación, y concurrencia.
- Recorrido completo de la Fase 4 en celular, tanto Android como iPhone.

## 6. Versionado
Commits `TenisV0.x.y`, solo cuando el usuario lo pida. Al cerrar cada fase se sube una versión menor.
