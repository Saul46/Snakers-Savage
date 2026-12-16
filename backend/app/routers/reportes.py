"""Reportes para los socios: resumen por socio y exportación a Excel."""
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from .. import schemas
from ..database import get_db
from ..models import Usuario
from ..security import require_admin
from ..services import reportes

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
