"use client";

/** Captura de mercancía nueva por modelo, talla y socio: la usan Entradas y el armado de un evento de tianguis. */
import React from "react";
import { ChevronLeft, ChevronRight, Minus, Plus, Trash2 } from "lucide-react";
import { FotoModelo } from "@/components/FotoModelo";
import { TALLAS } from "@/lib/constants";
import type { Modelo, RenglonTraspaso } from "@/lib/types";

const MAXIMO_POR_TALLA = 500;

/** Reparto de una talla. El total siempre es negro + verde, así una fila nunca queda sin cuadrar. */
export interface Reparto {
  negro: number;
  verde: number;
}

export interface ModeloConPares {
  modelo: Modelo;
  tallas: Record<string, Reparto>;
}

export const VACIO: Reparto = { negro: 0, verde: 0 };

/** Un par más: va al socio que lleva menos en esa talla (a Negro si empatan). */
function sumarPar(r: Reparto): Reparto {
  return r.negro <= r.verde ? { ...r, negro: r.negro + 1 } : { ...r, verde: r.verde + 1 };
}

/** Un par menos: sale del socio que lleva más (de Verde si empatan, para deshacer a sumarPar). */
function quitarPar(r: Reparto): Reparto {
  if (r.negro + r.verde === 0) return r;
  return r.negro > r.verde ? { ...r, negro: r.negro - 1 } : { ...r, verde: r.verde - 1 };
}

function conTotal(r: Reparto, total: number): Reparto {
  let actual = r;
  const meta = Math.max(0, Math.min(MAXIMO_POR_TALLA, total));
  while (actual.negro + actual.verde < meta) actual = sumarPar(actual);
  while (actual.negro + actual.verde > meta) actual = quitarPar(actual);
  return actual;
}

export function sumar(tallas: Record<string, Reparto>) {
  return Object.values(tallas).reduce((a, r) => ({ negro: a.negro + r.negro, verde: a.verde + r.verde }), VACIO);
}

function BotonRedondo({
  onClick,
  etiqueta,
  disabled,
  children,
}: {
  onClick: () => void;
  etiqueta: string;
  disabled?: boolean;
  children: React.ReactNode;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled}
      aria-label={etiqueta}
      title={etiqueta}
      className="grid h-11 w-11 shrink-0 place-items-center rounded-full bg-brand-raised text-brand-text transition hover:bg-brand-border active:scale-95 disabled:opacity-30"
    >
      {children}
    </button>
  );
}

function FilaTalla({ talla, reparto, onCambiar }: { talla: string; reparto: Reparto; onCambiar: (r: Reparto) => void }) {
  const total = reparto.negro + reparto.verde;
  return (
    <li className="border-b border-brand-border py-2 last:border-b-0">
      <div className="flex items-center gap-2">
        <span className="w-12 font-display text-lg">{talla}</span>
        <div className="ml-auto flex items-center gap-1.5">
          <BotonRedondo onClick={() => onCambiar(quitarPar(reparto))} etiqueta={`Un par menos de talla ${talla}`} disabled={total === 0}>
            <Minus className="h-4 w-4" />
          </BotonRedondo>
          <input
            type="number"
            inputMode="numeric"
            min={0}
            max={MAXIMO_POR_TALLA}
            value={total === 0 ? "" : total}
            placeholder="0"
            onChange={(e) => onCambiar(conTotal(reparto, Number(e.target.value) || 0))}
            aria-label={`Pares de talla ${talla}`}
            className="cifra h-11 w-14 rounded-xl border border-brand-border bg-brand-bg text-center text-lg font-bold outline-none focus:border-brand-primary"
          />
          <BotonRedondo onClick={() => onCambiar(conTotal(reparto, total + 1))} etiqueta={`Un par más de talla ${talla}`}>
            <Plus className="h-4 w-4" />
          </BotonRedondo>
        </div>
      </div>

      {total > 0 && (
        <div className="mt-2 flex items-center gap-1.5">
          <span className="w-20 text-sm">
            <span className="font-bold">Negro</span> <span className="cifra font-bold">{reparto.negro}</span>
          </span>
          <BotonRedondo
            onClick={() => onCambiar({ negro: reparto.negro + 1, verde: reparto.verde - 1 })}
            etiqueta={`Pasar un par de talla ${talla} a Negro`}
            disabled={reparto.verde === 0}
          >
            <ChevronLeft className="h-5 w-5" />
          </BotonRedondo>
          <div className="flex h-2.5 flex-1 overflow-hidden rounded-full ring-1 ring-brand-border" aria-hidden>
            <div className="bg-socio-negro" style={{ width: `${(reparto.negro / total) * 100}%` }} />
            <div className="bg-socio-verde" style={{ width: `${(reparto.verde / total) * 100}%` }} />
          </div>
          <BotonRedondo
            onClick={() => onCambiar({ negro: reparto.negro - 1, verde: reparto.verde + 1 })}
            etiqueta={`Pasar un par de talla ${talla} a Verde`}
            disabled={reparto.negro === 0}
          >
            <ChevronRight className="h-5 w-5" />
          </BotonRedondo>
          <span className="w-20 text-right text-sm">
            <span className="cifra font-bold">{reparto.verde}</span> <span className="font-bold text-socio-verde">Verde</span>
          </span>
        </div>
      )}
    </li>
  );
}

export function TarjetaModelo({
  item,
  onCambiar,
  onQuitar,
}: {
  item: ModeloConPares;
  onCambiar: (talla: string, r: Reparto) => void;
  onQuitar: () => void;
}) {
  const s = sumar(item.tallas);
  return (
    <section className="tarjeta p-4">
      <div className="flex items-center gap-3">
        <FotoModelo modelo={item.modelo} className="h-14 w-14 shrink-0 rounded-xl" />
        <div className="min-w-0 flex-1">
          <p className="text-xs font-medium text-brand-muted">{item.modelo.marca}</p>
          <p className="truncate font-bold">{item.modelo.nombre}</p>
          <p className="cifra text-xs text-brand-muted">
            {s.negro + s.verde} pares · Negro {s.negro} · Verde {s.verde}
          </p>
        </div>
        <button
          type="button"
          onClick={onQuitar}
          aria-label={`Quitar ${item.modelo.nombre} de la lista`}
          title="Quitar de la lista"
          className="grid h-11 w-11 place-items-center rounded-full text-brand-muted transition hover:bg-peligro-suave hover:text-peligro"
        >
          <Trash2 className="h-4 w-4" />
        </button>
      </div>
      <ul className="mt-3">
        {TALLAS.map((t) => (
          <FilaTalla key={t} talla={t} reparto={item.tallas[t] ?? VACIO} onCambiar={(r) => onCambiar(t, r)} />
        ))}
      </ul>
    </section>
  );
}

/** Suma de todos los modelos capturados. */
export function sumarTodo(items: ModeloConPares[]): Reparto {
  return items.reduce((a, it) => {
    const s = sumar(it.tallas);
    return { negro: a.negro + s.negro, verde: a.verde + s.verde };
  }, VACIO);
}

/** Un renglón por modelo y talla con pares, como los pide la API. */
export function renglonesDe(items: ModeloConPares[]): RenglonTraspaso[] {
  return items.flatMap((it) =>
    Object.entries(it.tallas)
      .filter(([, r]) => r.negro + r.verde > 0)
      .map(([talla, r]) => ({ modelo_id: it.modelo.id, talla, negro: r.negro, verde: r.verde }))
  );
}

/** Cambia el reparto de una talla de un modelo. */
export function conTalla(items: ModeloConPares[], modeloId: number, talla: string, r: Reparto): ModeloConPares[] {
  return items.map((it) => (it.modelo.id === modeloId ? { ...it, tallas: { ...it.tallas, [talla]: r } } : it));
}
