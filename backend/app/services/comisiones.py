"""Comisión de tarjeta y repartos de dinero. Funciones puras salvo cargar_tasas. Regla: comisiones-tarjeta.md."""
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy.orm import Session

from ..models import ParametroCobro, TasaTarjeta

CENTAVO = Decimal("0.01")


def q(x: Decimal) -> Decimal:
    """Redondeo half-up a centavos."""
    return Decimal(x).quantize(CENTAVO, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class TasasCobro:
    base_pct: Decimal
    cargo_fijo: Decimal
    iva: Decimal
    msi: dict[str, Decimal]


@dataclass(frozen=True)
class Comision:
    comision_base: Decimal  # ya incluye el cargo fijo
    comision_msi: Decimal
    iva: Decimal
    total: Decimal
    neto: Decimal


def cargar_tasas(db: Session) -> TasasCobro:
    p = {x.clave: x.valor for x in db.query(ParametroCobro).all()}
    return TasasCobro(
        base_pct=p["comision_base_pct"],
        cargo_fijo=p["cargo_fijo"],
        iva=p["iva_comision"],
        msi={t.clave: t.tasa_msi for t in db.query(TasaTarjeta).all()},
    )


def calcular_comision(importe: Decimal, modalidad: str, tasas: TasasCobro) -> Comision:
    """Comisión de un cobro con tarjeta. KeyError si la modalidad no existe."""
    importe = Decimal(importe)
    comision_base = q(importe * tasas.base_pct + tasas.cargo_fijo)
    comision_msi = q(importe * tasas.msi[modalidad])
    iva = q((comision_base + comision_msi) * tasas.iva)
    total = comision_base + comision_msi + iva
    return Comision(comision_base, comision_msi, iva, total, importe - total)


def repartir_proporcional(total: Decimal, pesos: list[Decimal]) -> list[Decimal]:
    """Reparte `total` según los pesos; los centavos que sobran del redondeo van a la última parte."""
    total = q(total)
    suma = sum(pesos, Decimal(0))
    if suma == 0:
        return [q(Decimal(0))] * (len(pesos) - 1) + [total]
    partes = [q(total * Decimal(p) / suma) for p in pesos[:-1]]
    return partes + [total - sum(partes, Decimal(0))]


def repartir_igual(total: Decimal, n: int) -> list[Decimal]:
    return repartir_proporcional(total, [Decimal(1)] * n)
