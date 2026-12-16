"""Tallas mexicanas que maneja la tienda (sin distinguir dama o caballero). Única fuente en el backend."""
from decimal import Decimal, InvalidOperation

from pydantic_core import PydanticCustomError

TALLAS: tuple[Decimal, ...] = tuple(Decimal(x) / 2 for x in range(5, 17))  # 2.5, 3, ..., 8


def texto_talla(t: Decimal) -> str:
    """'4' para 4.0 y '4.5' para 4.5: la forma en que se escribe la talla en la UI y en las claves JSON."""
    t = Decimal(t)
    return str(t.quantize(Decimal(1))) if t == t.to_integral_value() else str(t.quantize(Decimal("0.1")))


def validar_talla(v) -> Decimal:
    try:
        t = Decimal(str(v))
    except (InvalidOperation, ValueError):
        raise PydanticCustomError("talla_invalida", "no es una talla válida (de 2.5 a 8, de medio en medio)") from None
    if not t.is_finite() or t not in TALLAS:
        raise PydanticCustomError("talla_invalida", "no es una talla válida (de 2.5 a 8, de medio en medio)")
    return t.quantize(Decimal("0.1"))
