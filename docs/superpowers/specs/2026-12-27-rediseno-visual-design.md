# Rediseño visual: patrones de Koala con identidad propia

**Para qué:** que el sistema sea tan amigable como el de Koala Dreams, sin que los dos negocios se confundan.
**No cambia:** funciones, permisos, cálculos, rutas ni API. Koala solo se lee.
**Límites:** fondo claro y texto oscuro (se lee al sol); ni verde ni negro como marca, porque identifican a los socios.

## Caminos
1. **Patrones de Koala con colores propios (elegido el 27/12/2026, con acento naranja).**
2. Solo colores y letra: más rápido, pero Resumen y Vender seguirían planos.
3. Copiar Koala: los dos negocios se confundirían.

## Diseño
- Colores: marino `#14264B` (menú, bloque principal, barras de acción), azul `#1F5FD6` (botones), naranja `#FF8A1F` (acento, siempre con texto marino).
- Letra: Nunito en títulos y cifras; Archivo en el texto.
- Menú marino con la pestaña activa fundida con la página; en celular, píldora marina.
- Entrada: panel marino con una suela y formulario en hoja redondeada.
- Resumen: saludo y neto total en grande; debajo, Negro y Verde.
- Vender: formas de pago con ícono, barra de cobro marina, ticket a la derecha en escritorio.
- Ventas: una línea por ticket, que se abre al tocarla y muestra de qué socio es sin abrirla.

## Plan
- [x] Base: `globals.css`, `layout.tsx`, `Marca`, `AppShell`, `ui.tsx` (Heroe, BarraAccion, TituloSeccion, Buscador, Chips), `SelectorPago`, `Dibujos`
- [x] `login` y Resumen
- [x] Vender, `TicketVenta` y Ventas
- [x] Existencias, Inventario, Modelos, Entradas, Corte, Tianguis, Usuarios y Ajustes
- [x] Revisión a 375 px y en escritorio, `tsc`, `eslint`, `next build` y `CLAUDE.md`

## Ajuste para celular (27/12/2026)

El dueño aprobó rehacer las vistas de teléfono sin tocar las de computadora. En el teléfono se veía la versión de escritorio apilada: filtros de media pantalla, tablas de lado y textos cortados.

- **Inventario:** tarjeta por modelo con solo las tallas que hay; al tocarla salen las 15 para corregir.
- **Vender:** primero las tallas disponibles; las agotadas, en una línea. Ticket, pago y barra aparecen con el primer par.
- **Ventas:** dos renglones por venta, agrupadas por día. Forma de pago, lugar y vendedor se ven al abrirla.
- **Resumen:** Negro y Verde lado a lado, Excel como ícono y solo los días con ventas.
- **Corte, Modelos y evento de tianguis:** filtros en una fila, listas compactas y sin tarjetas dentro de tarjetas.
- **General:** encabezado bajo, "Más" como ventana con íconos y la cuenta, campos de 16 px y ventanas que suben desde abajo.

## Vistas dirigidas a cada socio (27/12/2026)

El dueño pidió que cada socio vea primero lo que es suyo y que lo general quede en segundo plano, en teléfono y computadora.

- Filtro único "Lo mío · el otro socio · Los dos", con el punto del color de cada socio. Abre en lo de quien entró.
- **Resumen:** "Tu neto" y "Tu neto por día"; abajo, en chico, el otro socio y los dos. Al tocarlos pasan a ser la vista principal.
- **Ventas:** neto de hoy propio y solo sus tickets. Si un ticket es de los dos, sale su parte y "Con Negro/Verde".
- **Inventario y evento de tianguis:** solo sus pares; en el evento, su neto y su tarjeta van primero.
- `admin` no es de ningún socio: sigue viendo a los dos, como antes.
