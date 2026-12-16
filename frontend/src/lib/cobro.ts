import type { ConfigCobro, ModalidadTarjeta } from "./types";

/** "1299.50" → 129950. El dinero se opera en centavos enteros para no arrastrar errores de float. */
export const centavos = (s: string) => Math.round(Number(s) * 100);

/**
 * Comisión de tarjeta de un cobro, en centavos: (base % + cargo fijo) + MSI, más IVA sobre las dos.
 * Es la misma regla que el backend (services/comisiones.py): aquí solo se usa para mostrar una estimación.
 */
export function estimarComision(totalCentavos: number, modalidad: ModalidadTarjeta, cobro: ConfigCobro): number {
  const p = cobro.parametros;
  const msi = Number(cobro.tasas.find((t) => t.clave === modalidad)?.tasa_msi ?? 0);
  const base = Math.round(totalCentavos * Number(p.comision_base_pct) + Number(p.cargo_fijo) * 100);
  const extra = Math.round(totalCentavos * msi);
  return base + extra + Math.round((base + extra) * Number(p.iva_comision));
}
