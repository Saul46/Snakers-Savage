"use client";

import { useState } from "react";
import { Search } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { FotoModelo } from "@/components/FotoModelo";
import { AlertaError, Cargando, Vacio } from "@/components/ui";
import { conQuery } from "@/lib/api";
import { TALLAS } from "@/lib/constants";
import { formatMXN } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import type { ExistenciasLugar } from "@/lib/types";

/** Qué hay para vender donde está el vendedor: modelo por modelo, cuántos pares quedan de cada talla. */
export default function ExistenciasPage() {
  const [q, setQ] = useState("");
  const [talla, setTalla] = useState<string | null>(null);
  const { datos, error, cargando } = useApi<ExistenciasLugar>(
    conQuery("/ventas/existencias", { q: q.trim(), talla })
  );
  const lugar = datos ? (datos.lugar.evento?.nombre ?? datos.lugar.ubicacion.nombre) : null;
  const pares = datos?.modelos.reduce((s, m) => s + m.total, 0) ?? 0;

  return (
    <AppShell title="Existencias" subtitle={lugar ? `En ${lugar}` : undefined}>
      <div className="space-y-3">
        <div className="relative">
          <Search className="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-brand-muted" />
          <input
            type="search"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Buscar modelo"
            aria-label="Buscar modelo"
            className="campo pl-10"
          />
        </div>

        <div className="-mx-1 flex gap-1.5 overflow-x-auto px-1 pb-1" role="radiogroup" aria-label="Filtrar por talla">
          {[null, ...TALLAS].map((t) => {
            const elegida = talla === t;
            return (
              <button
                key={t ?? "todas"}
                type="button"
                role="radio"
                aria-checked={elegida}
                onClick={() => setTalla(t)}
                className={`cifra shrink-0 rounded-full border px-3.5 py-1.5 text-sm font-semibold transition ${
                  elegida
                    ? "border-brand-primary bg-brand-primary text-brand-on-primary"
                    : "border-brand-border bg-brand-surface hover:border-brand-primary"
                }`}
              >
                {t ?? "Todas"}
              </button>
            );
          })}
        </div>

        <AlertaError mensaje={error} />

        {cargando && !datos ? (
          <Cargando filas={3} />
        ) : datos && datos.modelos.length === 0 ? (
          <Vacio
            titulo={talla ? `No hay talla ${talla}` : "No hay pares"}
            texto={
              q.trim()
                ? "Ningún modelo de aquí coincide con la búsqueda. Prueba con otro nombre o quita la talla."
                : talla
                  ? "Aquí no queda ningún par de esa talla."
                  : "Todavía no hay pares en este lugar."
            }
          />
        ) : (
          datos && (
            <>
              <p className="cifra text-sm text-brand-muted">
                {datos.modelos.length} {datos.modelos.length === 1 ? "modelo" : "modelos"} · {pares}{" "}
                {pares === 1 ? "par" : "pares"}
              </p>
              <ul className="space-y-3">
                {datos.modelos.map((m) => (
                  <li key={m.modelo.id} className="tarjeta p-3">
                    <div className="flex items-center gap-3">
                      <FotoModelo modelo={m.modelo} className="h-14 w-14 shrink-0 rounded-lg" />
                      <div className="min-w-0 flex-1">
                        <p className="truncate font-semibold">
                          {m.modelo.marca} {m.modelo.nombre}
                        </p>
                        <p className="cifra text-sm text-brand-muted">
                          {formatMXN(m.precio)} · {m.total} {m.total === 1 ? "par" : "pares"}
                        </p>
                      </div>
                    </div>
                    <dl className="mt-3 grid grid-cols-5 gap-1.5">
                      {TALLAS.map((t) => {
                        const n = m.tallas[t] ?? 0;
                        const buscada = talla === t;
                        return (
                          <div
                            key={t}
                            className={`rounded-md border px-1 py-1 text-center ${
                              buscada
                                ? "border-brand-primary bg-brand-primary-suave"
                                : n > 0
                                  ? "border-brand-border bg-brand-surface"
                                  : "border-dashed border-brand-border bg-brand-raised text-brand-muted/60"
                            }`}
                          >
                            <dt className="cifra text-[11px] text-brand-muted">{t}</dt>
                            <dd className={`cifra text-base leading-tight ${n > 0 ? "font-bold" : ""}`}>{n}</dd>
                          </div>
                        );
                      })}
                    </dl>
                  </li>
                ))}
              </ul>
            </>
          )
        )}
      </div>
    </AppShell>
  );
}
