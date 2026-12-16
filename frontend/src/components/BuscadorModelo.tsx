"use client";

import { useState } from "react";
import { Search } from "lucide-react";
import { FotoModelo } from "@/components/FotoModelo";
import { conQuery } from "@/lib/api";
import { formatMXN } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import type { Modelo } from "@/lib/types";

const MAX_RESULTADOS = 8;

/** Busca entre los modelos activos mientras escribes. Al elegir uno, limpia la búsqueda. */
export function BuscadorModelo({
  onElegir,
  excluir = [],
  placeholder = "Buscar modelo para agregar",
}: {
  onElegir: (m: Modelo) => void;
  excluir?: number[];
  placeholder?: string;
}) {
  const [q, setQ] = useState("");
  const texto = q.trim();
  const resultados = useApi<Modelo[]>(texto ? conQuery("/modelos", { activos: true, q: texto }) : null);
  const lista = (resultados.datos ?? []).filter((m) => !excluir.includes(m.id)).slice(0, MAX_RESULTADOS);

  return (
    <div>
      <div className="relative">
        <Search className="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-brand-muted" />
        <input
          type="search"
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder={placeholder}
          aria-label={placeholder}
          className="campo pl-10"
        />
      </div>
      {texto && (
        <ul className="mt-2 overflow-hidden rounded-2xl border border-brand-border bg-brand-surface">
          {resultados.cargando && !resultados.datos ? (
            <li className="p-3 text-sm text-brand-muted">Buscando…</li>
          ) : lista.length === 0 ? (
            <li className="p-3 text-sm text-brand-muted">
              {resultados.error ?? `Ningún modelo activo coincide con “${texto}”.`}
            </li>
          ) : (
            lista.map((m) => (
              <li key={m.id} className="border-b border-brand-border last:border-b-0">
                <button
                  type="button"
                  onClick={() => {
                    onElegir(m);
                    setQ("");
                  }}
                  className="flex w-full items-center gap-3 p-2.5 text-left transition hover:bg-brand-raised"
                >
                  <FotoModelo modelo={m} className="h-12 w-12 shrink-0 rounded-xl" />
                  <span className="min-w-0 flex-1">
                    <span className="block text-xs font-semibold text-brand-muted uppercase">{m.marca}</span>
                    <span className="block truncate font-bold">{m.nombre}</span>
                  </span>
                  <span className="cifra text-sm font-bold text-brand-primary">{formatMXN(m.precio_local)}</span>
                </button>
              </li>
            ))
          )}
        </ul>
      )}
    </div>
  );
}
