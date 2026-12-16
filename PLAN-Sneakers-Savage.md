# Plan: Sistema Sneakers Savage (web app sencilla)

## Contexto
Hoy el negocio funciona con libreta + grupo de WhatsApp + Excel. La trabajadora anota cada venta (fecha, modelo por color, talla, precio, método de pago), la manda al grupo, y después tú y tu novia cotejan a mano de quién era cada par (verde = ella, negro = tú), aplican la regla de "igualar" o el volado, y en otro Excel sacan ventas por socio para repartir los gastos fijos semanales en proporción.

Problemas: doble captura, cotejo manual, discusiones posibles sobre a quién le tocó un par, y ahora se suma vender en tianguis (cajas de 25 pares que salen de la bodega un día o dos y lo que sobra regresa).

**Objetivo:** una app web en el celular (PWA) donde:
- La trabajadora o el vendedor de tianguis registra una venta en menos de 30 segundos.
- El sistema decide solo de quién era el par, con tus reglas, y deja constancia (volado incluido).
- El inventario verde/negro se actualiza solo.
- Cada semana sale el reparto de gastos sin hacer cuentas.

Usuarios: trabajadora del local, vendedores de tianguis, tú y tu novia (administradores). La carpeta del proyecto `C:\Saul\Snakers Savage` está vacía, así que se empieza de cero.

---

## 1. Reglas del negocio que el sistema va a aplicar

**Dueños:** dos socios. Saúl = Negro, Novia = Verde. Cada par del inventario pertenece a uno.

**Asignación de una venta (modelo + talla):**
1. Si solo uno de los dos tiene existencia → es de ese.
2. Si los dos tienen y uno tiene más → es del que tiene más ("igualar": 3 vs 2 → se vende el de ella y quedan 2 y 2).
3. Si tienen lo mismo (1-1, 2-2…) → **volado digital**: el sistema lo tira al registrar la venta y guarda el resultado, la hora y quién lo registró. Nadie lo puede cambiar después; solo un administrador puede "corregir venta" y queda en el historial.

**Duda a decidir (default propuesto):** el conteo para igualar se hace con la existencia **del lugar donde se vendió** (local, bodega o tianguis). Así una caja que sale a tianguis se reparte igual que en el local. La otra opción es contar todo el inventario junto.

**Reparto de gastos semanal (lunes a domingo):**
`% de Saúl = ventas de Saúl / ventas totales`; cada quien aporta ese % de los gastos fijos de la semana. Las ventas se suman por precio de venta, como hoy.

---

## 2. Pantallas (pocas y grandes, pensadas para celular)

### Para vendedores (trabajadora y tianguis)
1. **Registrar venta**: buscar modelo (con foto y nombre por color, ej. "Nike Cushlon Blanco/Cremita") → tocar talla (solo aparecen las que hay en su punto de venta) → precio (ya sugerido, editable) → Efectivo / Tarjeta / Transferencia → Guardar. La fecha y hora se ponen solas.
2. **Mis ventas de hoy + corte de caja**: lista del día y totales por método de pago, para cuadrar el efectivo al cerrar.
- Los vendedores **no ven de quién es cada par** ni los números de los socios. Solo registran.

### Para socios (tú y tu novia)
3. **Feed en vivo**: cada venta aparece al momento con su asignación (Verde/Negro y el motivo: "único dueño", "igualar" o "volado ganado por…"). Esto reemplaza el grupo de WhatsApp. Opcional: botón para compartir el resumen a WhatsApp.
4. **Inventario**: tabla tipo tu Excel con modelos en filas y tallas 2.5–8 en columnas; arriba Negro, abajo Verde, con filtro por ubicación (Local / Bodega / Tianguis).
5. **Recibir compra**: capturas la compra (modelo, tallas, cantidades, costo por par, proveedor, tipo: variedad o caja de 25). Después viene la **repartición**: por cada talla, cuántos se queda Verde y cuántos Negro, con un contador que no te deja terminar si no cuadra con el total.
6. **Traspasos / Salida a tianguis**: "Mandar caja a tianguis X el sábado". Se mueven los pares de Bodega a un **evento de tianguis**. Al cerrar el evento, lo que sobró regresa a Bodega con un toque, y sale el corte del evento: pares vendidos, ingresos por método de pago y por socio.
7. **Semana**: ventas de cada socio, %, gastos fijos de la semana (capturados ahí mismo, ej. renta, sueldo, luz) y cuánto le toca aportar a cada uno. Se puede exportar a Excel.
8. **Usuarios y puntos de venta**: dar de alta a la trabajadora y a los vendedores de tianguis con un PIN, y asignarle a cada uno su punto de venta.

### Correcciones
- Cancelar o corregir una venta solo lo pueden hacer los socios; regresa el par al inventario de su dueño y queda registrado quién lo hizo y por qué.

---

## 3. Datos (tablas)
- `socios` (Verde, Negro)
- `modelos`: marca, nombre por color, foto, precio sugerido
- `ubicaciones`: Local, Bodega, eventos de tianguis (nombre, fecha, estado abierto/cerrado)
- `existencias`: modelo, talla, socio, ubicación, cantidad (la tabla verde/negro)
- `compras` y `compra_detalle`: lo que llegó, el costo y cómo se repartió
- `ventas`: fecha y hora, modelo, talla, precio, método de pago, ubicación, vendedor, **socio asignado**, **motivo** (único / igualar / volado), datos del volado, estado (activa / cancelada)
- `traspasos`: movimientos entre ubicaciones
- `gastos`: semana, concepto, monto
- `usuarios`: nombre, rol (socio / vendedor), PIN, ubicación asignada
- `bitacora`: cada corrección o cancelación

La venta, la asignación y el descuento del inventario se guardan **en una sola operación de la base de datos** (función en Postgres), para que dos ventas al mismo tiempo no descuadren el conteo.

---

## 4. Tecnología (simple y barata)
- **Next.js + Tailwind**, instalable en el celular como PWA (ícono en la pantalla de inicio).
- **Supabase** (plan gratuito): base de datos Postgres, inicio de sesión y tiempo real para el feed.
- **Modo sin señal para tianguis**: la venta se guarda en el celular y se sube sola cuando regresa la señal. Como el inventario de un evento solo lo vende ese puesto, la asignación se calcula bien al sincronizar. Si al sincronizar ya no hay existencia, la venta queda marcada "por revisar" para los socios.
- Despliegue en **Vercel** (gratis). Costo inicial: $0, más un dominio opcional.

---

## 5. Fases

**Fase 1, local funcionando (MVP):**
- Modelos, inventario verde/negro y alta de compras con repartición.
- Registrar venta con asignación automática y volado, feed en vivo y corte de caja diario.
- Reparto semanal de gastos.
- **Importar tu Excel actual** de inventario (CSV) para no capturar todo a mano.

**Fase 2, tianguis:**
- Eventos de tianguis, traspasos Bodega→Tianguis→Bodega, modo sin señal y corte por evento.
- Reporte de qué tianguis y qué modelos venden mejor.

**Fase 3, extras:**
- Envíos (dirección, guía, estado: pendiente / enviado / entregado).
- Utilidad real por socio (precio de venta − costo).
- Alertas de tallas agotadas.
- Resumen automático diario a WhatsApp.

---

## 6. Cómo arrancar en la práctica
1. Una semana en paralelo: la libreta y la app al mismo tiempo, comparando al cierre de cada día.
2. Si cuadra, se deja la libreta. El grupo de WhatsApp queda solo para avisos.
3. Para el primer tianguis: probar con una sola caja y un solo vendedor.

---

## 7. Verificación
- **Pruebas automáticas de la regla de asignación**: 3-2 → Verde; 0-2 → Negro; 2-2 → volado guardado; 0-0 → bloquea la venta; venta cancelada → regresa al dueño correcto.
- **Prueba de dos ventas simultáneas** del mismo modelo y talla: el inventario no queda en negativo.
- **Prueba del reparto semanal** con números conocidos (ej. Verde vende $6,000 y Negro $4,000 con $2,000 de gastos → Verde paga $1,200 y Negro $800).
- **Prueba en el celular**: registrar una venta en modo avión y verificar que se sube al reconectar.
- **Recorrido completo**: alta de una caja de 25 → repartición 13/12 → salida a tianguis → 20 ventas → cierre → regresan 5 a Bodega → el reporte semanal cuadra.
