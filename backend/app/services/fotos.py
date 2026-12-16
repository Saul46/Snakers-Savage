"""Fotos de modelos: se validan con Pillow, se reducen a 800 px por lado y se guardan como WebP en MEDIA_DIR."""
import io
import os
import re
import uuid

from PIL import Image, ImageOps, UnidentifiedImageError

from ..config import settings

LADO_MAXIMO = 800
CALIDAD_WEBP = 82
PESO_MAXIMO = 5 * 1024 * 1024
NOMBRE_VALIDO = re.compile(r"^[0-9a-f-]{36}\.webp$")


class FotoInvalida(ValueError):
    pass


def guardar_foto(contenido: bytes) -> str:
    try:
        img = Image.open(io.BytesIO(contenido))
        img.load()
    except (UnidentifiedImageError, OSError, ValueError):
        raise FotoInvalida("El archivo no es una imagen válida (usa JPG, PNG o WebP)") from None
    img = ImageOps.exif_transpose(img)
    if img.mode not in ("RGB", "RGBA"):
        img = img.convert("RGB")
    img.thumbnail((LADO_MAXIMO, LADO_MAXIMO))
    nombre = f"{uuid.uuid4()}.webp"
    img.save(os.path.join(settings.media_dir, nombre), format="WEBP", quality=CALIDAD_WEBP)
    return nombre


def ruta_foto(nombre: str) -> str | None:
    """Ruta en disco de una foto existente, o None si el nombre no es válido o el archivo no existe."""
    if not NOMBRE_VALIDO.match(nombre):
        return None
    ruta = os.path.join(settings.media_dir, nombre)
    return ruta if os.path.isfile(ruta) else None


def borrar_foto(nombre: str | None) -> None:
    if not nombre or not NOMBRE_VALIDO.match(nombre):
        return
    try:
        os.remove(os.path.join(settings.media_dir, nombre))
    except FileNotFoundError:
        pass
