"use client";

import { useState } from "react";
import { Search } from "lucide-react";
import { FotoModelo } from "@/components/FotoModelo";
import { conQuery, type ValorQuery } from "@/lib/api";
import { formatMXN } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import type { Modelo } from "@/lib/types";

const MAX_RESULTADOS = 8;

/**
 * Busca modelos mientras escribes. Al elegir uno, limpia la búsqueda.
 * Por omisión busca en todo el catálogo activo (solo socios). Vender pasa `ruta="/ventas/modelos"` para ver
 * únicamente los modelos con pares en el lugar de venta, y `precio` para mostrar el precio de ese lugar.
 */
export function BuscadorModelo({
  onElegir,
  excluir = [],
  placeholder = "Buscar modelo para agregar",
  ruta = "/modelos",
  parametros,
  precio = (m) => m.precio_local,
  sinResultados = "Ningún modelo activo coincide con",
}: {
  onElegir: (m: Modelo) => void;
  excluir?: number[];
  placeholder?: string;
  ruta?: string;
  parametros?: Record<string, ValorQuery>;
  precio?: (m: Modelo) => string | number;
  sinResultados?: string;
}) {
  const [q, setQ] = useState("");
  const texto = q.trim();
  const query = ruta === "/modelos" ? { activos: true, q: texto, ...parametros } : { q: texto, ...parametros };
  const resultados = useApi<Modelo[]>(texto ? conQuery(ruta, query) : null);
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
        <ul className="mt-2 overflow-hidden rounded-lg border border-brand-border bg-brand-surface shadow-sm">
          {resultados.cargando && !resultados.datos ? (
            <li className="p-3 text-sm text-brand-muted">Buscando…</li>
          ) : lista.length === 0 ? (
            <li className="p-3 text-sm text-brand-muted">
              {resultados.error ?? `${sinResultados} “${texto}”.`}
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
                    <span className="block text-xs font-medium text-brand-muted">{m.marca}</span>
                    <span className="block truncate font-bold">{m.nombre}</span>
                  </span>
                  <span className="cifra text-sm font-bold text-brand-primary">{formatMXN(precio(m))}</span>
                </button>
              </li>
            ))
          )}
        </ul>
      )}
    </div>
  );
}
