import type { ClaveSocio, MetodoPago, ModalidadTarjeta, MotivoAsignacion, Rol } from "./types";

export const NOMBRE_SOCIO: Record<ClaveSocio, string> = { NEGRO: "Negro", VERDE: "Verde" };
export const NOMBRE_ROL: Record<Rol, string> = { ADMIN: "Socio", VENDEDOR: "Vendedor" };

export function iniciales(nombre?: string): string {
  if (!nombre) return "S";
  const partes = nombre.trim().split(/\s+/);
  return ((partes[0]?.[0] ?? "") + (partes[1]?.[0] ?? "")).toUpperCase() || "S";
}

const MXN = new Intl.NumberFormat("es-MX", { style: "currency", currency: "MXN" });

/** "$1,299.00". Acepta el Decimal de la API (texto) o un número. */
export function formatMXN(v: number | string): string {
  return MXN.format(Number(v));
}

const FECHA_HORA = new Intl.DateTimeFormat("es-MX", { dateStyle: "medium", timeStyle: "short" });

/** "15 dic 2026, 10:30". La API manda la hora local del servidor sin zona. */
export function formatFechaHora(iso: string): string {
  return FECHA_HORA.format(new Date(iso));
}

export const NOMBRE_METODO: Record<MetodoPago, string> = {
  EFECTIVO: "Efectivo",
  TARJETA: "Tarjeta",
  TRANSFERENCIA: "Transferencia",
};
export const NOMBRE_MODALIDAD: Record<ModalidadTarjeta, string> = {
  regular: "Contado",
  msi3: "3 MSI",
  msi6: "6 MSI",
  msi9: "9 MSI",
};
export const NOMBRE_MOTIVO: Record<MotivoAsignacion, string> = {
  UNICO: "Único",
  ALTERNA: "Alterna",
  INICIO_MAS: "Inicio por más",
  VOLADO: "Volado",
  CAMBIO: "Diferencia de un cambio",
};
