# Comisiones por cobro con tarjeta

Documento de contexto para implementar el cálculo de comisiones en pagos con tarjeta.

## Resumen de la regla

Se aplica una **comisión base de 3% + $1.00 MXN por transacción** en todas las modalidades de tarjeta:

- Pago regular (contado)
- 3 MSI (meses sin intereses)
- 6 MSI
- 9 MSI

Las modalidades MSI suman una **comisión adicional porcentual** sobre el importe cobrado.

El **IVA del 16%** se calcula sobre la **suma de todas las comisiones**, incluido el cargo fijo de $1.00. El IVA no se aplica sobre el importe cobrado al cliente, solo sobre las comisiones.

## Parámetros

| Concepto | Valor |
|---|---|
| Comisión base (porcentaje) | `0.03` |
| Cargo fijo por transacción | `1.00` |
| IVA sobre comisiones | `0.16` |

Tasa adicional por modalidad MSI:

| Modalidad | Clave sugerida | Comisión adicional MSI |
|---|---|---|
| Regular | `regular` | `0.0000` (0%) |
| 3 MSI | `msi3` | `0.0457` (4.57%) |
| 6 MSI | `msi6` | `0.0757` (7.57%) |
| 9 MSI | `msi9` | `0.1107` (11.07%) |

## Tarifas efectivas por modalidad

| Concepto | Regular | 3 MSI | 6 MSI | 9 MSI |
|---|---|---|---|---|
| Comisión base | 3% | 3% | 3% | 3% |
| Cargo fijo | $1.00 | $1.00 | $1.00 | $1.00 |
| Comisión adicional MSI | 0% | 4.57% | 7.57% | 11.07% |
| Subtotal porcentual sin IVA | 3% | 7.57% | 10.57% | 14.07% |
| IVA sobre comisiones | 16% | 16% | 16% | 16% |
| **Tasa porcentual con IVA** | **3.48%** | **8.7812%** | **12.2612%** | **16.3212%** |
| **Cargo fijo con IVA** | **$1.16** | **$1.16** | **$1.16** | **$1.16** |

La tasa con IVA es `subtotal porcentual × 1.16`. El cargo fijo con IVA es `1.00 × 1.16 = 1.16`.

## Lógica de cálculo

```
comision_base = importe * 0.03 + 1
comision_msi  = importe * tasa_msi          # 0, 0.0457, 0.0757 o 0.1107
iva           = (comision_base + comision_msi) * 0.16
total_descontado = comision_base + comision_msi + iva
importe_neto  = importe - total_descontado
```

Notas:

- `comision_base` ya incluye el cargo fijo de $1.00.
- El IVA se redondea a 2 decimales (el redondeo observado en el ejemplo es el normal, half-up).
- Todos los montos monetarios se presentan con 2 decimales.
- Se recomienda calcular con `Decimal` (Python) o enteros en centavos / una librería decimal (JS) para evitar errores de punto flotante.

## Ejemplo: cobro de $1,000.00

| Concepto | Regular | 3 MSI | 6 MSI | 9 MSI |
|---|---|---|---|---|
| Comisión base + cargo fijo | $31.00 | $31.00 | $31.00 | $31.00 |
| Comisión adicional MSI | $0.00 | $45.70 | $75.70 | $110.70 |
| IVA de las comisiones | $4.96 | $12.27 | $17.07 | $22.67 |
| **Total descontado** | **$35.96** | **$88.97** | **$123.77** | **$164.37** |
| **Importe neto recibido** | **$964.04** | **$911.03** | **$876.23** | **$835.63** |

Desglose del IVA para verificar:

- Regular: (31.00 + 0.00) × 0.16 = 4.96
- 3 MSI: (31.00 + 45.70) × 0.16 = 12.272 → 12.27
- 6 MSI: (31.00 + 75.70) × 0.16 = 17.072 → 17.07
- 9 MSI: (31.00 + 110.70) × 0.16 = 22.672 → 22.67

## Implementación de referencia (Python)

```python
from decimal import Decimal, ROUND_HALF_UP

COMISION_BASE_PCT = Decimal("0.03")
CARGO_FIJO = Decimal("1.00")
IVA = Decimal("0.16")

TASAS_MSI = {
    "regular": Decimal("0"),
    "msi3": Decimal("0.0457"),
    "msi6": Decimal("0.0757"),
    "msi9": Decimal("0.1107"),
}

def q(x: Decimal) -> Decimal:
    return x.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

def calcular_comision(importe, modalidad="regular"):
    importe = Decimal(str(importe))
    comision_base = q(importe * COMISION_BASE_PCT + CARGO_FIJO)
    comision_msi = q(importe * TASAS_MSI[modalidad])
    iva = q((comision_base + comision_msi) * IVA)
    total = comision_base + comision_msi + iva
    return {
        "comision_base": comision_base,
        "comision_msi": comision_msi,
        "iva": iva,
        "total_descontado": total,
        "importe_neto": importe - total,
    }
```

## Casos de prueba

Con importe `1000.00`:

| Modalidad | comision_base | comision_msi | iva | total_descontado | importe_neto |
|---|---|---|---|---|---|
| `regular` | 31.00 | 0.00 | 4.96 | 35.96 | 964.04 |
| `msi3` | 31.00 | 45.70 | 12.27 | 88.97 | 911.03 |
| `msi6` | 31.00 | 75.70 | 17.07 | 123.77 | 876.23 |
| `msi9` | 31.00 | 110.70 | 22.67 | 164.37 | 835.63 |

## Puntos a tener en cuenta al implementar

- Las tasas MSI y el cargo fijo deben ir en configuración o constantes, no repartidos por el código.
- El IVA se calcula sobre comisiones (base + fijo + MSI), nunca sobre el importe cobrado.
- La comisión base incluye el cargo fijo, así que no se debe sumar el $1.00 por separado una segunda vez.
- Si se necesita calcular al revés (qué cobrar para recibir un neto deseado), despejar `importe` de: `neto = importe − [(importe × (0.03 + tasa_msi) + 1) × 1.16]`, es decir `importe = (neto + 1.16) / (1 − (0.03 + tasa_msi) × 1.16)`. Validar el resultado con la función directa, porque el redondeo puede dar diferencias de un centavo.
