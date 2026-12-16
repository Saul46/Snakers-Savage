FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /code

RUN apt-get update && apt-get install -y gcc libpq-dev && rm -rf /var/lib/apt/lists/*

COPY ./requirements.txt ./requirements-dev.txt /code/
RUN pip install --no-cache-dir --upgrade -r /code/requirements.txt

# Dependencias de desarrollo (pytest, ruff): solo cuando docker-compose.override.yml pasa INSTALL_DEV=true
ARG INSTALL_DEV=false
RUN if [ "$INSTALL_DEV" = "true" ]; then pip install --no-cache-dir -r /code/requirements-dev.txt; fi

# Usuario sin privilegios para ejecutar la API
RUN useradd --create-home --uid 1000 tenis && mkdir -p /data/fotos && chown tenis:tenis /data/fotos
COPY --chown=tenis:tenis ./alembic.ini ./pyproject.toml /code/
COPY --chown=tenis:tenis ./app /code/app
USER tenis

# Producción: sin --reload. Un solo worker porque el limitador de intentos de login
# vive en memoria y las migraciones/semillas de arranque no deben correr en paralelo.
# --proxy-headers + --forwarded-allow-ips: toma la IP real del cliente del encabezado X-Forwarded-For
# que pone Caddy (lo usa el limitador de login). Es seguro porque la API no se publica fuera de Docker.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1",      "--proxy-headers", "--forwarded-allow-ips", "*"]
