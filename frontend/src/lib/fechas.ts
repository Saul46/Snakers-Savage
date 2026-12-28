import type { Periodo } from "./types";

/** Fechas "YYYY-MM-DD" sin zona: se operan en UTC para que el horario de verano no mueva el día. */
function aFecha(iso: string): Date {
  const [a, m, d] = iso.split("-").map(Number);
  return new Date(Date.UTC(a, m - 1, d));
}

function aIso(f: Date): string {
  return f.toISOString().slice(0, 10);
}

/** El mismo período, uno antes (-1) o uno después (+1). */
export function moverPeriodo(iso: string, periodo: Periodo, paso: -1 | 1): string {
  const f = aFecha(iso);
  if (periodo === "dia") f.setUTCDate(f.getUTCDate() + paso);
  else if (periodo === "semana") f.setUTCDate(f.getUTCDate() + 7 * paso);
  else f.setUTCMonth(f.getUTCMonth() + paso, 1);
  return aIso(f);
}

const DIA = new Intl.DateTimeFormat("es-MX", { weekday: "short", day: "numeric", timeZone: "UTC" });
const DIA_LARGO = new Intl.DateTimeFormat("es-MX", { weekday: "long", day: "numeric", month: "long", timeZone: "UTC" });
const DIA_MES = new Intl.DateTimeFormat("es-MX", { day: "numeric", month: "short", timeZone: "UTC" });
const MES = new Intl.DateTimeFormat("es-MX", { month: "long", year: "numeric", timeZone: "UTC" });

/** "mar 15" */
export const etiquetaDia = (iso: string) => DIA.format(aFecha(iso));

/** "Hoy", "martes 15 de diciembre", "Semana del 14 al 20 dic", "Diciembre de 2026". */
export function etiquetaPeriodo(periodo: Periodo, desde: string, hasta: string, hoy: string | null): string {
  if (periodo === "dia") return desde === hoy ? "Hoy" : DIA_LARGO.format(aFecha(desde));
  if (periodo === "semana") {
    const mismoMes = desde.slice(0, 7) === hasta.slice(0, 7);
    const inicio = mismoMes ? String(aFecha(desde).getUTCDate()) : DIA_MES.format(aFecha(desde));
    return `Semana del ${inicio} al ${DIA_MES.format(aFecha(hasta))}`;
  }
  const texto = MES.format(aFecha(desde));
  return texto.charAt(0).toUpperCase() + texto.slice(1);
}

const FECHA_CORTA = new Intl.DateTimeFormat("es-MX", {
  weekday: "short",
  day: "numeric",
  month: "short",
  year: "numeric",
  timeZone: "UTC",
});

/** "Sáb, 20 dic 2026" (solo la primera letra en mayúscula). */
export function fechaCorta(iso: string): string {
  const texto = FECHA_CORTA.format(aFecha(iso));
  return texto.charAt(0).toUpperCase() + texto.slice(1);
}

/** "Hoy" o "Martes 15 de diciembre". */
export function encabezadoDia(iso: string, hoy: string | null): string {
  if (iso === hoy) return "Hoy";
  const texto = DIA_LARGO.format(aFecha(iso));
  return texto.charAt(0).toUpperCase() + texto.slice(1);
}

/** Primer día del mes de una fecha "YYYY-MM-DD". */
export const inicioDeMes = (iso: string) => `${iso.slice(0, 8)}01`;
