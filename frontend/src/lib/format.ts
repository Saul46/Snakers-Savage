import type { ClaveSocio, Rol } from "./types";

export const NOMBRE_SOCIO: Record<ClaveSocio, string> = { NEGRO: "Negro", VERDE: "Verde" };
export const NOMBRE_ROL: Record<Rol, string> = { ADMIN: "Socio", VENDEDOR: "Vendedor" };

export function iniciales(nombre?: string): string {
  if (!nombre) return "S";
  const partes = nombre.trim().split(/\s+/);
  return ((partes[0]?.[0] ?? "") + (partes[1]?.[0] ?? "")).toUpperCase() || "S";
}
