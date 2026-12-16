import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .config import settings
from .database import SessionLocal
from .migraciones import aplicar_migraciones
from .routers import (
    auth,
    catalogos,
    cobro,
    cortes,
    entradas,
    eventos,
    inventario,
    modelos,
    reportes,
    salud,
    usuarios,
    ventas,
)
from .seeds import sembrar
from .services.inventario import ExistenciaNegativa


@asynccontextmanager
async def lifespan(app: FastAPI):
    os.makedirs(settings.media_dir, exist_ok=True)
    aplicar_migraciones()
    db = SessionLocal()
    try:
        sembrar(db)
    finally:
        db.close()
    yield


app = FastAPI(title="Snakers Savage POS API", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.frontend_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

_MENSAJES_VALIDACION = {
    "missing": "es obligatorio",
    "greater_than": "debe ser mayor a {gt}",
    "greater_than_equal": "debe ser mayor o igual a {ge}",
    "less_than": "debe ser menor a {lt}",
    "less_than_equal": "debe ser menor o igual a {le}",
    "string_too_short": "debe tener al menos {min_length} caracteres",
    "string_too_long": "debe tener como máximo {max_length} caracteres",
    "string_pattern_mismatch": "no tiene un formato válido",
    "too_short": "debe tener al menos {min_length} elemento(s)",
    "too_long": "debe tener como máximo {max_length} elemento(s)",
    "enum": "no es una opción válida",
    "literal_error": "no es una opción válida",
    "int_parsing": "debe ser un número entero",
    "string_type": "debe ser texto",
    "decimal_parsing": "debe ser un número",
    "date_parsing": "debe ser una fecha (AAAA-MM-DD)",
    "date_from_datetime_parsing": "debe ser una fecha (AAAA-MM-DD)",
    "decimal_max_digits": "tiene demasiados dígitos",
    "decimal_max_places": "admite como máximo {decimal_places} decimales",
}

# Errores propios (PydanticCustomError en schemas.py): su mensaje ya está en español
_TIPOS_PROPIOS = {
    "username_invalido",
    "nombre_corto",
    "texto_vacio",
    "talla_invalida",
    "reparto_no_cuadra",
    "renglon_repetido",
    "renglon_vacio",
    "motivo_corto",
    "vendedor_sin_ubicacion",
    "vendedor_con_socio",
    "admin_con_ubicacion",
    "modalidad_requerida",
    "modalidad_sin_tarjeta",
    "promocion_insuficiente",
}


@app.exception_handler(ExistenciaNegativa)
async def existencia_negativa(_: Request, exc: ExistenciaNegativa):
    # SinExistencia trae un mensaje que nombra el par; las demás usan el genérico
    detalle = str(exc) if type(exc) is not ExistenciaNegativa else "Ya no hay existencia suficiente de ese par"
    return JSONResponse(status_code=409, content={"detail": detalle})


@app.exception_handler(RequestValidationError)
async def errores_validacion_en_espanol(request: Request, exc: RequestValidationError):
    """Devuelve `detail` como texto en español (el frontend muestra data.detail tal cual)."""
    mensajes = []
    for err in exc.errors():
        campo = ".".join(str(p) for p in err.get("loc", []) if p not in ("body", "query", "path"))
        plantilla = _MENSAJES_VALIDACION.get(err.get("type", ""))
        try:
            if plantilla:
                texto = plantilla.format(**err.get("ctx", {}))
            elif err.get("type", "") in _TIPOS_PROPIOS:
                texto = err.get("msg", "no es válido")
            else:
                texto = "no es válido"
        except (KeyError, IndexError):
            texto = "no es válido"
        mensajes.append(f"'{campo}' {texto}" if campo else texto)
    return JSONResponse(status_code=422, content={"detail": "Datos inválidos: " + "; ".join(mensajes)})


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


app.include_router(salud.router)
app.include_router(auth.router)
app.include_router(usuarios.router)
app.include_router(catalogos.router)
app.include_router(modelos.router)
app.include_router(modelos.router_fotos)
app.include_router(entradas.router)
app.include_router(cobro.router)
app.include_router(ventas.router)
app.include_router(cortes.router)
app.include_router(reportes.router)
app.include_router(eventos.router)
app.include_router(inventario.router)
app.include_router(inventario.router_bitacora)
