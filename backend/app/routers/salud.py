from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from ..database import get_db

router = APIRouter(prefix="/api/v1", tags=["Monitoreo"])


@router.get("/health")
def health(db: Session = Depends(get_db)):
    """Público y sin datos sensibles: lo usan el healthcheck de Docker y los monitores externos."""
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        return JSONResponse(status_code=503, content={"status": "error", "detail": "Base de datos no disponible"})
    return {"status": "ok"}
