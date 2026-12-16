"""Libro de Excel con el resumen por socio, las ventas par por par y los cortes de caja."""
from datetime import date
from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from ..models import Corte, EstadoVenta, TasaTarjeta, Venta, VentaRenglon
from ..tallas import texto_talla
from .inventario import ids_de_ubicacion
from .reportes import limites_dia, resumen_socios

PESOS = '"$"#,##0.00'
FECHA_HORA = "dd/mm/yyyy hh:mm"
FECHA = "dd/mm/yyyy"
NEGRITA = Font(bold=True)

# Mismos nombres que muestra el frontend (lib/format.ts)
NOMBRE_SOCIO = {"NEGRO": "Negro", "VERDE": "Verde"}
NOMBRE_METODO = {"EFECTIVO": "Efectivo", "TARJETA": "Tarjeta", "TRANSFERENCIA": "Transferencia"}
NOMBRE_MOTIVO = {"UNICO": "Único", "ALTERNA": "Alterna", "INICIO_MAS": "Inicio por más", "VOLADO": "Volado"}
NOMBRE_ESTADO = {EstadoVenta.ACTIVA: "Activa", EstadoVenta.CANCELADA: "Cancelada"}


def _encabezado(hoja, fila: int, titulos: list[str]) -> None:
    for col, titulo in enumerate(titulos, 1):
        celda = hoja.cell(row=fila, column=col, value=titulo)
        celda.font = NEGRITA


def _anchos(hoja, anchos: list[int]) -> None:
    for col, ancho in enumerate(anchos, 1):
        hoja.column_dimensions[get_column_letter(col)].width = ancho


def _formato(hoja, columnas: list[int], formato: str, desde_fila: int) -> None:
    for col in columnas:
        for fila in range(desde_fila, hoja.max_row + 1):
            hoja.cell(row=fila, column=col).number_format = formato


def _hoja_resumen(hoja, db: Session, desde: date, hasta: date, ubicacion_id: int | None) -> None:
    resumen = resumen_socios(db, desde, hasta, ubicacion_id)
    hoja.append([f"Período: {desde:%d/%m/%Y} a {hasta:%d/%m/%Y}"])
    hoja["A1"].font = NEGRITA
    hoja.append(["Solo ventas activas (las canceladas no cuentan)."])
    hoja.append([])
    _encabezado(hoja, 4, ["Socio", "Pares", "Bruto", "Comisión", "Neto"])
    for s in resumen["socios"]:
        hoja.append([NOMBRE_SOCIO.get(s["clave"], s["nombre"]), s["pares"], s["bruto"], s["comision"], s["neto"]])
    total = [sum(s[k] for s in resumen["socios"]) for k in ("pares", "bruto", "comision", "neto")]
    hoja.append(["Total", *total])
    for celda in hoja[hoja.max_row]:
        celda.font = NEGRITA
    _formato(hoja, [3, 4, 5], PESOS, 5)
    _anchos(hoja, [14, 10, 16, 16, 16])


def _hoja_ventas(hoja, db: Session, desde: date, hasta: date, ubicacion_id: int | None) -> None:
    _encabezado(hoja, 1, [
        "Fecha", "Ticket", "Vendedor", "Ubicación", "Método", "Modalidad", "Modelo", "Talla", "Socio", "Motivo",
        "Precio de lista", "Precio", "Comisión", "Neto", "Estado",
    ])
    inicio, _ = limites_dia(desde)
    _, fin = limites_dia(hasta)
    modalidades = {t.clave: t.nombre for t in db.query(TasaTarjeta).all()}
    consulta = (
        db.query(VentaRenglon)
        .join(Venta, Venta.id == VentaRenglon.venta_id)
        .options(
            selectinload(VentaRenglon.venta).selectinload(Venta.usuario),
            selectinload(VentaRenglon.venta).selectinload(Venta.ubicacion),
            selectinload(VentaRenglon.modelo),
            selectinload(VentaRenglon.socio),
        )
        .filter(Venta.fecha >= inicio, Venta.fecha < fin)
    )
    if ubicacion_id is not None:
        consulta = consulta.filter(Venta.ubicacion_id.in_(ids_de_ubicacion(db, ubicacion_id)))
    for r in consulta.order_by(Venta.fecha, Venta.id, VentaRenglon.id).all():
        v = r.venta
        hoja.append([
            v.fecha, v.id, v.usuario.nombre, v.ubicacion.nombre, NOMBRE_METODO[v.metodo_pago.value],
            modalidades.get(v.modalidad_tarjeta, "") if v.modalidad_tarjeta else "",
            f"{r.modelo.marca} {r.modelo.nombre}", texto_talla(r.talla), NOMBRE_SOCIO[r.socio.clave],
            NOMBRE_MOTIVO[r.motivo.value], r.precio_lista, r.precio, r.comision, r.neto, NOMBRE_ESTADO[v.estado],
        ])
    _formato(hoja, [1], FECHA_HORA, 2)
    _formato(hoja, [11, 12, 13, 14], PESOS, 2)
    hoja.freeze_panes = "A2"
    _anchos(hoja, [17, 8, 20, 16, 14, 10, 32, 7, 8, 15, 14, 12, 12, 12, 11])


def _hoja_cortes(hoja, db: Session, desde: date, hasta: date, ubicacion_id: int | None) -> None:
    _encabezado(hoja, 1, [
        "Fecha", "Vendedor", "Ubicación", "Efectivo esperado", "Efectivo contado", "Diferencia", "Nota",
    ])
    consulta = (
        db.query(Corte)
        .options(selectinload(Corte.usuario), selectinload(Corte.ubicacion))
        .filter(Corte.fecha >= desde, Corte.fecha <= hasta)
    )
    if ubicacion_id is not None:
        ids = ids_de_ubicacion(db, ubicacion_id)
        vendio_ahi = (
            select(Venta.id)
            .where(
                Venta.usuario_id == Corte.usuario_id,
                Venta.ubicacion_id.in_(ids),
                func.date(Venta.fecha) == Corte.fecha,
            )
            .exists()
        )
        # El cierre es de la persona: sale si cerró ahí o si ese día vendió ahí
        consulta = consulta.filter(or_(Corte.ubicacion_id.in_(ids), vendio_ahi))
    for k in consulta.order_by(Corte.fecha, Corte.id).all():
        hoja.append([
            k.fecha, k.usuario.nombre, k.ubicacion.nombre, k.efectivo_esperado, k.efectivo_contado, k.diferencia,
            k.nota or "",
        ])
    _formato(hoja, [1], FECHA, 2)
    _formato(hoja, [4, 5, 6], PESOS, 2)
    hoja.freeze_panes = "A2"
    _anchos(hoja, [12, 20, 16, 18, 18, 14, 40])


def _solo_texto(libro: Workbook) -> None:
    """openpyxl guarda como fórmula cualquier texto que empiece con "=". Notas, nombres y modelos los escribe
    la gente (un vendedor puede escribir la nota del cierre), así que todo texto se fuerza a texto."""
    for hoja in libro.worksheets:
        for fila in hoja.iter_rows():
            for celda in fila:
                if isinstance(celda.value, str):
                    celda.data_type = "s"


def libro_reporte(db: Session, desde: date, hasta: date, ubicacion_id: int | None = None) -> bytes:
    """El rango se valida en resumen_socios (desde ≤ hasta, máximo 366 días)."""
    libro = Workbook()
    _hoja_resumen(libro.active, db, desde, hasta, ubicacion_id)
    libro.active.title = "Resumen"
    _hoja_ventas(libro.create_sheet("Ventas"), db, desde, hasta, ubicacion_id)
    _hoja_cortes(libro.create_sheet("Cortes"), db, desde, hasta, ubicacion_id)
    _solo_texto(libro)
    salida = BytesIO()
    libro.save(salida)
    return salida.getvalue()
