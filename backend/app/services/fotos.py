"""Fotos de modelos: se validan con Pillow, se reducen a 800 px por lado y se guardan como WebP en MEDIA_DIR."""
import io
import os
import re
import uuid
import warnings

from PIL import Image, ImageOps, UnidentifiedImageError

from ..config import settings

LADO_MAXIMO = 800
CALIDAD_WEBP = 82
PESO_MAXIMO = 5 * 1024 * 1024
NOMBRE_VALIDO = re.compile(r"^[0-9a-f-]{36}\.webp$")


class FotoInvalida(ValueError):
    pass


FORMATOS = ["JPEG", "PNG", "WEBP"]
# Tope de píxeles antes de decodificar: una foto de celular de 50 MP pasa; una "bomba" que pesa
# poco pero ocupa cientos de MB en memoria, no (la app debe vivir en ~500 MB).
PIXELES_MAXIMOS = 60_000_000
# Al decodificar un JPEG se pide de una vez un tamaño cercano al final: ahorra memoria y tiempo.
LADO_BORRADOR = LADO_MAXIMO * 2
DEMASIADO_GRANDE = "La foto es demasiado grande (máximo 60 megapíxeles)"


def guardar_foto(contenido: bytes) -> str:
    """Valida, reduce y guarda la foto. Hace trabajo pesado de CPU: llámala fuera del event loop."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            img = Image.open(io.BytesIO(contenido), formats=FORMATOS)
            if img.width * img.height <= PIXELES_MAXIMOS:
                if img.format == "JPEG":
                    img.draft("RGB", (LADO_BORRADOR, LADO_BORRADOR))
                img.load()
    except (Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise FotoInvalida(DEMASIADO_GRANDE) from None
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError):
        raise FotoInvalida("El archivo no es una imagen válida (usa JPG, PNG o WebP)") from None
    if img.width * img.height > PIXELES_MAXIMOS:
        raise FotoInvalida(DEMASIADO_GRANDE)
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
