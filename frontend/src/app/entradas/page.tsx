"use client";

import React, { useState } from "react";
import { ChevronLeft, ChevronRight, Minus, Plus, Trash2 } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { BuscadorModelo } from "@/components/BuscadorModelo";
import { FotoModelo } from "@/components/FotoModelo";
import { AlertaError, Campo, Cargando, Modal, Toast, Vacio } from "@/components/ui";
import { useAuth } from "@/context/AuthContext";
import { api, mensajeError } from "@/lib/api";
import { TALLAS } from "@/lib/constants";
import { formatFechaHora } from "@/lib/format";
import { useApi, useToast } from "@/lib/hooks";
import type { Entrada, Modelo, RenglonEntrada } from "@/lib/types";

const MAXIMO_POR_TALLA = 500;

/** Reparto de una talla. El total siempre es negro + verde, así una fila nunca queda sin cuadrar. */
interface Reparto {
  negro: number;
  verde: number;
}

interface ModeloEnEntrada {
  modelo: Modelo;
  tallas: Record<string, Reparto>;
}

const VACIO: Reparto = { negro: 0, verde: 0 };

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

function sumar(tallas: Record<string, Reparto>) {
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
          <div className="flex h-2.5 flex-1 overflow-hidden rounded-full ring-1 ring-white/20" aria-hidden>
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

function TarjetaModelo({
  item,
  onCambiar,
  onQuitar,
}: {
  item: ModeloEnEntrada;
  onCambiar: (talla: string, r: Reparto) => void;
  onQuitar: () => void;
}) {
  const s = sumar(item.tallas);
  return (
    <section className="tarjeta p-4">
      <div className="flex items-center gap-3">
        <FotoModelo modelo={item.modelo} className="h-14 w-14 shrink-0 rounded-xl" />
        <div className="min-w-0 flex-1">
          <p className="text-xs font-semibold text-brand-muted uppercase">{item.modelo.marca}</p>
          <p className="truncate font-bold">{item.modelo.nombre}</p>
          <p className="cifra text-xs text-brand-muted">
            {s.negro + s.verde} pares · Negro {s.negro} · Verde {s.verde}
          </p>
        </div>
        <button
          type="button"
          onClick={onQuitar}
          aria-label={`Quitar ${item.modelo.nombre} de la entrada`}
          title="Quitar de la entrada"
          className="grid h-11 w-11 place-items-center rounded-full text-brand-muted transition hover:bg-red-500/10 hover:text-red-300"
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

function NuevaEntrada({ onGuardada }: { onGuardada: (e: Entrada) => void }) {
  const [items, setItems] = useState<ModeloEnEntrada[]>([]);
  const [nota, setNota] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [guardando, setGuardando] = useState(false);

  const totales = items.reduce(
    (a, it) => {
      const s = sumar(it.tallas);
      return { negro: a.negro + s.negro, verde: a.verde + s.verde };
    },
    VACIO
  );
  const total = totales.negro + totales.verde;

  const cambiarTalla = (modeloId: number, talla: string, r: Reparto) =>
    setItems((prev) =>
      prev.map((it) => (it.modelo.id === modeloId ? { ...it, tallas: { ...it.tallas, [talla]: r } } : it))
    );

  const guardar = async () => {
    setError(null);
    const renglones: RenglonEntrada[] = items.flatMap((it) =>
      Object.entries(it.tallas)
        .filter(([, r]) => r.negro + r.verde > 0)
        .map(([talla, r]) => ({ modelo_id: it.modelo.id, talla, total: r.negro + r.verde, negro: r.negro, verde: r.verde }))
    );
    setGuardando(true);
    try {
      const entrada = await api.post<Entrada>("/entradas", { nota: nota.trim() || null, renglones });
      setItems([]);
      setNota("");
      onGuardada(entrada);
    } catch (err) {
      setError(mensajeError(err, "No se pudo guardar la entrada"));
    } finally {
      setGuardando(false);
    }
  };

  return (
    <div className="space-y-4">
      <BuscadorModelo
        excluir={items.map((it) => it.modelo.id)}
        onElegir={(m) => setItems((prev) => [...prev, { modelo: m, tallas: {} }])}
      />

      {items.length === 0 ? (
        <Vacio
          titulo="Agrega lo que llegó"
          texto="Busca cada modelo, pon cuántos pares llegaron por talla y cómo se reparten entre Negro y Verde. Todo entra al Local."
        />
      ) : (
        items.map((it) => (
          <TarjetaModelo
            key={it.modelo.id}
            item={it}
            onCambiar={(t, r) => cambiarTalla(it.modelo.id, t, r)}
            onQuitar={() => setItems((prev) => prev.filter((x) => x.modelo.id !== it.modelo.id))}
          />
        ))
      )}

      {items.length > 0 && (
        <>
          <Campo etiqueta="Nota (opcional)">
            <input
              maxLength={200}
              value={nota}
              onChange={(e) => setNota(e.target.value)}
              className="campo"
              placeholder="Proveedor, caja, lo que sirva para ubicarla"
            />
          </Campo>
          <AlertaError mensaje={error} />
          <div className="sticky bottom-24 z-30 flex items-center gap-3 rounded-2xl border border-brand-border bg-brand-surface/95 p-3 shadow-2xl backdrop-blur md:bottom-4">
            <p className="min-w-0 flex-1 text-sm leading-tight">
              <span className="cifra block text-base font-bold">Total {total} pares</span>
              <span className="cifra text-brand-muted">
                Negro {totales.negro} · Verde {totales.verde}
              </span>
            </p>
            <button type="button" onClick={guardar} disabled={total === 0 || guardando} className="btn btn-primario">
              {guardando ? "Guardando…" : "Guardar"}
            </button>
          </div>
        </>
      )}
    </div>
  );
}

function resumenEntrada(e: Entrada) {
  const negro = e.detalle.filter((d) => d.socio.clave === "NEGRO").reduce((a, d) => a + d.cantidad, 0);
  return { negro, verde: e.total_pares - negro };
}

function DetalleEntrada({ entrada }: { entrada: Entrada }) {
  // Agrupa por modelo y talla: { modeloId: { modelo, tallas: { "4": {negro, verde} } } }
  const porModelo = new Map<number, ModeloEnEntrada>();
  for (const d of entrada.detalle) {
    const item = porModelo.get(d.modelo.id) ?? { modelo: d.modelo, tallas: {} };
    const r = item.tallas[d.talla] ?? VACIO;
    item.tallas[d.talla] = d.socio.clave === "NEGRO" ? { ...r, negro: r.negro + d.cantidad } : { ...r, verde: r.verde + d.cantidad };
    porModelo.set(d.modelo.id, item);
  }
  const { negro, verde } = resumenEntrada(entrada);

  return (
    <div className="space-y-4">
      <p className="text-sm text-brand-muted">
        {formatFechaHora(entrada.fecha)} · {entrada.usuario.nombre} · {entrada.ubicacion.nombre}
      </p>
      {entrada.nota && <p className="rounded-xl bg-brand-bg p-3 text-sm">{entrada.nota}</p>}
      <p className="cifra font-bold">
        {entrada.total_pares} pares · Negro {negro} · Verde {verde}
      </p>
      {[...porModelo.values()].map((it) => (
        <div key={it.modelo.id}>
          <p className="mb-1 font-bold">
            {it.modelo.marca} {it.modelo.nombre}
          </p>
          <table className="cifra w-full text-sm">
            <thead className="text-left text-xs text-brand-muted">
              <tr>
                <th className="py-1 font-semibold">Talla</th>
                <th className="py-1 text-right font-semibold">Negro</th>
                <th className="py-1 text-right font-semibold">Verde</th>
              </tr>
            </thead>
            <tbody>
              {TALLAS.filter((t) => it.tallas[t]).map((t) => (
                <tr key={t} className="border-t border-brand-border">
                  <td className="py-1.5">{t}</td>
                  <td className="py-1.5 text-right">{it.tallas[t].negro}</td>
                  <td className="py-1.5 text-right">{it.tallas[t].verde}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ))}
    </div>
  );
}

export default function EntradasPage() {
  const { esSocio } = useAuth();
  const historial = useApi<Entrada[]>(esSocio ? "/entradas" : null);
  const { toast, mostrar, cerrar } = useToast();
  const [viendo, setViendo] = useState<Entrada | null>(null);

  return (
    <AppShell title="Entradas" subtitle="Mercancía que llega al Local y de quién es">
      <h2 className="mb-3 font-display text-xl tracking-wide uppercase">Nueva entrada</h2>
      <NuevaEntrada
        onGuardada={(e) => {
          mostrar(`Entrada de ${e.total_pares} pares guardada`);
          historial.recargar();
        }}
      />

      <h2 className="mt-10 mb-3 font-display text-xl tracking-wide uppercase">Historial</h2>
      <AlertaError mensaje={historial.error} className="mb-4" />
      {historial.cargando && !historial.datos ? (
        <Cargando filas={2} />
      ) : historial.datos && historial.datos.length > 0 ? (
        <ul className="grid gap-2.5">
          {historial.datos.map((e) => {
            const { negro, verde } = resumenEntrada(e);
            return (
              <li key={e.id}>
                <button
                  type="button"
                  onClick={() => setViendo(e)}
                  className="tarjeta flex w-full flex-col gap-1 p-4 text-left transition hover:border-brand-primary/60"
                >
                  <span className="cifra font-bold">
                    {e.total_pares} pares · Negro {negro} · Verde {verde}
                  </span>
                  <span className="text-sm text-brand-muted">
                    {formatFechaHora(e.fecha)} · {e.usuario.nombre}
                    {e.nota ? ` · ${e.nota}` : ""}
                  </span>
                </button>
              </li>
            );
          })}
        </ul>
      ) : (
        <Vacio titulo="Sin entradas todavía" texto="Aquí verás cada mercancía registrada." />
      )}

      <Modal abierto={viendo !== null} onCerrar={() => setViendo(null)} titulo="Detalle de la entrada" ancho="max-w-lg">
        {viendo && <DetalleEntrada entrada={viendo} />}
      </Modal>

      <Toast toast={toast} onCerrar={cerrar} />
    </AppShell>
  );
}
