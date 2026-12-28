"use client";

import { ChevronDown } from "lucide-react";
import { FotoModelo } from "@/components/FotoModelo";
import { TALLAS } from "@/lib/constants";
import { InsigniaSocio } from "@/components/ui";
import { NOMBRE_SOCIO } from "@/lib/format";
import type { ClaveSocio, FilaInventario, Modelo } from "@/lib/types";

export type FiltroSocio = "AMBOS" | ClaveSocio;
export interface CeldaElegida {
  modelo: Modelo;
  talla: string;
  socio: ClaveSocio;
  cantidad: number;
}

const ESTILO_NUMERO: Record<ClaveSocio, string> = {
  NEGRO: "bg-socio-negro text-white",
  VERDE: "bg-socio-verde text-white",
};

function Numero({
  socio,
  cantidad,
  talla,
  onAjustar,
}: {
  socio: ClaveSocio;
  cantidad: number;
  talla?: string;
  onAjustar?: () => void;
}) {
  const clase = `cifra grid h-7 w-9 place-items-center rounded-lg text-sm font-bold ${
    // En cero solo se ve el número, apagado: los bloques de color quedan para lo que sí hay
    cantidad === 0 ? "bg-brand-raised font-medium text-brand-muted/60" : ESTILO_NUMERO[socio]
  }`;
  if (!onAjustar) return <span className={clase}>{cantidad}</span>;
  return (
    <button
      type="button"
      onClick={onAjustar}
      aria-label={`Ajustar talla ${talla}: ${cantidad} de ${NOMBRE_SOCIO[socio]}`}
      className={`${clase} transition hover:brightness-125 active:scale-95`}
    >
      {cantidad}
    </button>
  );
}

interface PropsTabla {
  filas: FilaInventario[];
  socio: FiltroSocio;
  onAjustar?: (c: CeldaElegida) => void;
}

/** Celular: una tarjeta por modelo con las tallas que hay. Si se puede corregir, al tocarla salen las 15 tallas. */
function TarjetasInventario({ filas, socios, onAjustar }: { filas: FilaInventario[]; socios: ClaveSocio[]; onAjustar?: PropsTabla["onAjustar"] }) {
  return (
    <ul className="grid grid-cols-1 gap-2.5 md:hidden">
      {filas.map((f) => {
        const conPares = TALLAS.filter((t) => socios.some((s) => (f.celdas[t]?.[s] ?? 0) > 0));
        const resumen = (
          <>
            <div className="flex items-center gap-3">
              <FotoModelo modelo={f.modelo} className="h-12 w-12 shrink-0 rounded-xl" />
              <div className="min-w-0 flex-1">
                <p className="line-clamp-2 leading-snug font-bold text-brand-dark">
                  {f.modelo.marca} {f.modelo.nombre}
                </p>
                <p className="mt-1 flex items-center gap-3">
                  {socios.map((s) => (
                    <span key={s} className="flex items-center gap-1.5 text-sm">
                      <InsigniaSocio clave={s} />
                      <span className="cifra font-bold">{s === "NEGRO" ? f.total_negro : f.total_verde}</span>
                    </span>
                  ))}
                </p>
              </div>
              {onAjustar && <ChevronDown className="h-5 w-5 shrink-0 text-brand-muted transition group-open:rotate-180" />}
            </div>
            {conPares.length > 0 ? (
              <ul className={`mt-3 flex flex-wrap gap-1.5 ${onAjustar ? "group-open:hidden" : ""}`}>
                {conPares.map((t) => (
                  <li key={t} className="flex items-center gap-1.5 rounded-xl bg-brand-bg py-1 pr-1 pl-2.5">
                    <span className="cifra font-display font-extrabold text-brand-dark">{t}</span>
                    {socios.map((s) => {
                      const n = f.celdas[t]?.[s] ?? 0;
                      return n > 0 ? (
                        <span
                          key={s}
                          aria-label={`${n} de ${NOMBRE_SOCIO[s]}`}
                          className={`cifra grid h-6 min-w-6 place-items-center rounded-lg px-1.5 text-xs font-bold ${ESTILO_NUMERO[s]}`}
                        >
                          {n}
                        </span>
                      ) : null;
                    })}
                  </li>
                ))}
              </ul>
            ) : (
              <p className="mt-2 text-sm text-brand-muted">Sin pares.</p>
            )}
          </>
        );
        return (
          <li key={f.modelo.id} className="tarjeta">
            {onAjustar ? (
              <details className="group">
                <summary className="cursor-pointer list-none rounded-2xl p-3.5 [&::-webkit-details-marker]:hidden">{resumen}</summary>
                <div className="px-3.5 pb-4">
                  <p className="mb-2 text-xs text-brand-muted">Toca un número para corregirlo.</p>
                  <ul className="grid grid-cols-2 gap-x-4 gap-y-1.5">
                    {TALLAS.map((t) => (
                      <li key={t} className="flex items-center gap-1.5">
                        <span className="cifra flex-1 font-display text-lg font-extrabold text-brand-dark">{t}</span>
                        {socios.map((s) => {
                          const n = f.celdas[t]?.[s] ?? 0;
                          return (
                            <button
                              key={s}
                              type="button"
                              onClick={() => onAjustar({ modelo: f.modelo, talla: t, socio: s, cantidad: n })}
                              aria-label={`Ajustar talla ${t}: ${n} de ${NOMBRE_SOCIO[s]}`}
                              className={`cifra grid h-11 w-11 place-items-center rounded-xl font-bold active:scale-95 ${
                                n === 0 ? "bg-brand-bg font-medium text-brand-muted" : ESTILO_NUMERO[s]
                              }`}
                            >
                              {n}
                            </button>
                          );
                        })}
                      </li>
                    ))}
                  </ul>
                </div>
              </details>
            ) : (
              <div className="p-3.5">{resumen}</div>
            )}
          </li>
        );
      })}
    </ul>
  );
}

/** Modelos en filas, tallas en columnas; en cada celda Negro arriba y Verde abajo. En celular, tarjetas. */
export function TablaInventario({
  filas,
  socio,
  onAjustar,
}: PropsTabla) {
  const socios: ClaveSocio[] = socio === "AMBOS" ? ["NEGRO", "VERDE"] : [socio];
  return (
    <>
      <TarjetasInventario filas={filas} socios={socios} onAjustar={onAjustar} />
      <div className="tarjeta overflow-x-auto max-md:hidden">
        <table className="w-max min-w-full border-separate border-spacing-0 text-sm">
          <thead>
            <tr className="text-xs text-brand-muted">
              <th className="sticky left-0 z-10 bg-brand-surface px-3 py-2.5 text-left font-semibold">Modelo</th>
              {TALLAS.map((t) => (
                <th key={t} className="px-1 py-2.5 text-center font-display text-base font-extrabold text-brand-dark">
                  {t}
                </th>
              ))}
              <th className="px-3 py-2.5 text-center font-semibold">Total</th>
            </tr>
          </thead>
          <tbody>
            {filas.map((f) => (
              <tr key={f.modelo.id}>
                <th
                  scope="row"
                  className="sticky left-0 z-10 border-t border-brand-border bg-brand-surface px-3 py-2 text-left font-normal"
                >
                  <div className="flex w-36 items-center gap-2 sm:w-52">
                    <FotoModelo modelo={f.modelo} className="h-10 w-10 shrink-0 rounded-lg" />
                    <div className="min-w-0">
                      <p className="text-xs font-medium text-brand-muted">{f.modelo.marca}</p>
                      <p className="line-clamp-2 text-xs leading-tight font-bold">{f.modelo.nombre}</p>
                    </div>
                  </div>
                </th>
                {TALLAS.map((t) => (
                  <td key={t} className="border-t border-brand-border px-1 py-2">
                    <div className="flex flex-col items-center gap-1">
                      {socios.map((s) => (
                        <Numero
                          key={s}
                          socio={s}
                          talla={t}
                          cantidad={f.celdas[t]?.[s] ?? 0}
                          onAjustar={
                            onAjustar
                              ? () => onAjustar({ modelo: f.modelo, talla: t, socio: s, cantidad: f.celdas[t]?.[s] ?? 0 })
                              : undefined
                          }
                        />
                      ))}
                    </div>
                  </td>
                ))}
                <td className="border-t border-brand-border px-3 py-2">
                  <div className="flex flex-col items-center gap-1">
                    {socios.map((s) => (
                      <Numero key={s} socio={s} cantidad={s === "NEGRO" ? f.total_negro : f.total_verde} />
                    ))}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
