"""Utilidades de texto compartidas."""
import unicodedata


def sin_acentos(texto: str) -> str:
    """Minúsculas y sin acentos, para buscar ("Café" encuentra "cafe")."""
    return "".join(c for c in unicodedata.normalize("NFD", texto.lower()) if unicodedata.category(c) != "Mn")
