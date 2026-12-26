"use client";

import { FotoModelo } from "@/components/FotoModelo";
import { TALLAS } from "@/lib/constants";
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
  const clase = `cifra grid h-7 w-9 place-items-center rounded-md text-sm font-bold ${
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

/** Modelos en filas, tallas en columnas; en cada celda Negro arriba y Verde abajo. */
export function TablaInventario({
  filas,
  socio,
  onAjustar,
}: {
  filas: FilaInventario[];
  socio: FiltroSocio;
  onAjustar?: (c: CeldaElegida) => void;
}) {
  const socios: ClaveSocio[] = socio === "AMBOS" ? ["NEGRO", "VERDE"] : [socio];
  return (
    <div className="tarjeta overflow-x-auto">
      <table className="w-max min-w-full border-separate border-spacing-0 text-sm">
        <thead>
          <tr className="text-xs text-brand-muted">
            <th className="sticky left-0 z-10 bg-brand-surface px-3 py-2.5 text-left font-semibold">Modelo</th>
            {TALLAS.map((t) => (
              <th key={t} className="px-1 py-2.5 text-center font-display text-sm text-brand-text">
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
  );
}
