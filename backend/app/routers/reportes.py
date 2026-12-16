"""Reportes para los socios: resumen por socio y exportación a Excel."""
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from .. import schemas
from ..database import get_db
from ..models import Usuario
from ..security import require_admin
from ..services import reportes
from ..services.excel import libro_reporte

router = APIRouter(prefix="/api/v1/reportes", tags=["Reportes"])


@router.get("/socios", response_model=schemas.ResumenSociosOut)
def por_socio(
    periodo: Literal["dia", "semana", "mes"] = "dia",
    fecha: date | None = None,
    ubicacion_id: int | None = None,
    db: Session = Depends(get_db),
    _: Usuario = Depends(require_admin),
):
    """Día, semana (lunes a domingo) o mes que contiene `fecha` (hoy si no se da)."""
    desde, hasta = reportes.rango_periodo(periodo, fecha or reportes.hoy(db))
    return reportes.resumen_socios(db, desde, hasta, ubicacion_id)


@router.get("/tianguis", response_model=schemas.ReporteTianguisOut)
def por_tianguis(
    desde: date, hasta: date, db: Session = Depends(get_db), _: Usuario = Depends(require_admin)
):
    """Qué tianguis y qué modelos venden más en los eventos del rango (máximo 366 días)."""
    return reportes.reporte_tianguis(db, desde, hasta)


@router.get("/excel")
def excel(
    desde: date,
    hasta: date,
    ubicacion_id: int | None = None,
    db: Session = Depends(get_db),
    _: Usuario = Depends(require_admin),
):
    contenido = libro_reporte(db, desde, hasta, ubicacion_id)
    return Response(
        content=contenido,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="snakers-savage-{desde}-a-{hasta}.xlsx"'},
    )
