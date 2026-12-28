"use client";

import { useState } from "react";
import { AppShell } from "@/components/AppShell";
import { FotoModelo } from "@/components/FotoModelo";
import { AlertaError, Buscador, Cargando, Chips, Vacio } from "@/components/ui";
import { conQuery } from "@/lib/api";
import { TALLAS } from "@/lib/constants";
import { formatMXN } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import type { ExistenciasLugar } from "@/lib/types";

const OPCIONES_TALLA: { valor: string | null; texto: string }[] = [
  { valor: null, texto: "Todas" },
  ...TALLAS.map((t) => ({ valor: t, texto: t })),
];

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
    <AppShell title="Existencias" subtitle={lugar ? `En ${lugar}` : undefined} subtitleMovil={lugar ? `En ${lugar}` : undefined}>
      <div className="space-y-3">
        <Buscador valor={q} onCambiar={setQ} placeholder="Buscar modelo" />
        <Chips valor={talla} opciones={OPCIONES_TALLA} onCambiar={setTalla} etiqueta="Filtrar por talla" />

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
              <ul className="grid grid-cols-1 items-start gap-3 lg:grid-cols-2">
                {datos.modelos.map((m) => (
                  <li key={m.modelo.id} className="tarjeta p-4">
                    <div className="flex items-center gap-3">
                      <FotoModelo modelo={m.modelo} className="h-14 w-14 shrink-0 rounded-lg" />
                      <div className="min-w-0 flex-1">
                        <p className="truncate font-display text-base font-extrabold text-brand-dark">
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
                            className={`rounded-xl border px-1 py-1.5 text-center ${n > 0 || buscada ? "" : "max-md:hidden"} ${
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
