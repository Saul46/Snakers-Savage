"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import { AlertTriangle, CheckCircle2, type LucideIcon, Search, X } from "lucide-react";
import { CajaVacia } from "@/components/Dibujos";
import type { ToastData } from "@/lib/hooks";
import type { ClaveSocio } from "@/lib/types";
import { NOMBRE_SOCIO } from "@/lib/format";

/** Ventana modal. En celular sube desde abajo; en escritorio queda centrada. Cierra con Escape o clic en el fondo. */
export function Modal({
  abierto,
  onCerrar,
  titulo,
  children,
  ancho = "max-w-md",
}: {
  abierto: boolean;
  onCerrar: () => void;
  titulo: string;
  children: React.ReactNode;
  ancho?: string;
}) {
  const caja = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (abierto && !caja.current?.contains(document.activeElement)) caja.current?.focus();
  }, [abierto]);

  if (!abierto) return null;
  return (
    <div
      className="fixed inset-0 z-50 flex animate-aparecer items-end justify-center overflow-y-auto bg-brand-dark/50 backdrop-blur-[3px] sm:items-center sm:p-4"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) onCerrar();
      }}
      onKeyDown={(e) => {
        if (e.key === "Escape") onCerrar();
      }}
      role="dialog"
      aria-modal="true"
      aria-label={titulo}
    >
      <div
        ref={caja}
        tabIndex={-1}
        className={`w-full ${ancho} animate-subir rounded-t-[28px] bg-brand-surface p-5 pb-8 shadow-[0_24px_60px_-20px_rgba(20,38,75,0.55)] outline-none sm:my-auto sm:rounded-[28px] sm:p-7 max-sm:max-h-[92dvh] max-sm:overflow-y-auto max-sm:overscroll-contain max-sm:pt-0`}
      >
        {/* En celular el título se queda a la vista aunque el contenido se deslice */}
        <div className="mb-5 max-sm:sticky max-sm:top-0 max-sm:z-10 max-sm:-mx-5 max-sm:mb-3 max-sm:bg-brand-surface max-sm:px-5 max-sm:pt-3 max-sm:pb-2">
          <div className="mx-auto mb-3 h-1.5 w-10 rounded-full bg-brand-border sm:hidden" aria-hidden />
          <div className="flex items-start justify-between gap-4">
            <h3 className="font-display text-xl leading-snug font-extrabold text-brand-dark">{titulo}</h3>
            <button
              type="button"
              onClick={onCerrar}
              title="Cerrar"
              aria-label="Cerrar"
              className="-mr-1 rounded-full p-2 text-brand-muted transition hover:bg-brand-raised hover:text-brand-text"
            >
              <X className="h-5 w-5" />
            </button>
          </div>
        </div>
        {children}
      </div>
    </div>
  );
}

/** Aviso flotante temporal (ver useToast en lib/hooks). */
export function Toast({ toast, onCerrar }: { toast: ToastData | null; onCerrar: () => void }) {
  if (!toast) return null;
  const exito = toast.tipo === "exito";
  return (
    <div className="fixed bottom-44 left-1/2 z-[60] w-[calc(100%-2rem)] max-w-md -translate-x-1/2 md:bottom-28 md:left-[calc(50%+8rem)]">
      <div
        role="status"
        className={`flex animate-subir items-center gap-3 rounded-2xl p-3.5 pl-4 text-sm font-semibold shadow-2xl ${
          exito ? "bg-brand-primary text-white" : "bg-peligro text-white"
        }`}
      >
        {exito ? <CheckCircle2 className="h-5 w-5 shrink-0" /> : <AlertTriangle className="h-5 w-5 shrink-0" />}
        <span className="flex-1">{toast.texto}</span>
        <button type="button" onClick={onCerrar} aria-label="Cerrar aviso" className="rounded-lg p-1 hover:bg-white/15">
          <X className="h-4 w-4" />
        </button>
      </div>
    </div>
  );
}

/** Mensaje de error en línea. */
export function AlertaError({ mensaje, className = "" }: { mensaje: string | null | undefined; className?: string }) {
  if (!mensaje) return null;
  return (
    <div role="alert" className={`flex items-start gap-2.5 rounded-xl border border-peligro/25 bg-peligro-suave p-3.5 text-sm text-peligro ${className}`}>
      <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
      <span>{mensaje}</span>
    </div>
  );
}

/** Campo con etiqueta. */
export function Campo({
  etiqueta,
  ayuda,
  children,
  className = "",
}: {
  etiqueta: string;
  ayuda?: string;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <label className={`block ${className}`}>
      <span className="etiqueta">{etiqueta}</span>
      {children}
      {ayuda && <span className="mt-1 block text-xs text-brand-muted">{ayuda}</span>}
    </label>
  );
}

export function Vacio({ titulo, texto, accion }: { titulo: string; texto?: string; accion?: React.ReactNode }) {
  return (
    <div className="flex flex-col items-center rounded-3xl border border-dashed border-brand-border bg-brand-surface/60 px-6 py-10 text-center max-md:border-none max-md:py-7">
      <CajaVacia className="mb-4 h-20 w-auto max-md:mb-3 max-md:h-14" />
      <p className="font-display text-lg font-extrabold text-brand-dark">{titulo}</p>
      {texto && <p className="mt-1 max-w-sm text-sm text-brand-muted">{texto}</p>}
      {accion && <div className="mt-5">{accion}</div>}
    </div>
  );
}

/** Marcadores de carga con forma de tarjeta. */
export function Cargando({ filas = 3 }: { filas?: number }) {
  return (
    <div className="grid gap-3" aria-busy="true" aria-label="Cargando">
      {Array.from({ length: filas }, (_, i) => (
        <div key={i} className="h-20 animate-pulse rounded-2xl bg-brand-border/45" />
      ))}
    </div>
  );
}

type TonoInsignia = "neutro" | "exito" | "aviso" | "apagado" | "peligro";

const ESTILO_INSIGNIA: Record<TonoInsignia, string> = {
  neutro: "bg-brand-bg text-brand-text",
  exito: "bg-brand-primary-suave text-brand-primary",
  aviso: "bg-brand-accent-suave text-brand-accent-texto",
  apagado: "bg-brand-bg text-brand-muted",
  peligro: "bg-peligro-suave text-peligro",
};

export function Insignia({ tono = "neutro", children }: { tono?: TonoInsignia; children: React.ReactNode }) {
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-semibold whitespace-nowrap ${ESTILO_INSIGNIA[tono]}`}
    >
      {children}
    </span>
  );
}

/** Etiqueta con el color del socio: Negro (tinta) o Verde, siempre con el nombre escrito. */
export function InsigniaSocio({ clave }: { clave: ClaveSocio }) {
  const estilo =
    clave === "NEGRO" ? "bg-socio-negro text-white" : "bg-socio-verde text-white";
  return (
    <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-bold ${estilo}`}>
      {NOMBRE_SOCIO[clave]}
    </span>
  );
}

interface OpcionesConfirmar {
  titulo: string;
  texto?: string;
  confirmar: string;
  peligro?: boolean;
}

/**
 * Confirmación con el estilo de la app, en lugar de window.confirm.
 * `const { confirmar, dialogo } = useConfirmar();` → `if (await confirmar({...})) ...` y renderiza `{dialogo}`.
 */
export function useConfirmar() {
  const [pendiente, setPendiente] = useState<(OpcionesConfirmar & { resolver: (ok: boolean) => void }) | null>(null);

  const confirmar = useCallback(
    (op: OpcionesConfirmar) => new Promise<boolean>((resolver) => setPendiente({ ...op, resolver })),
    []
  );

  const cerrar = (ok: boolean) => {
    pendiente?.resolver(ok);
    setPendiente(null);
  };

  const dialogo = (
    <Modal abierto={pendiente !== null} onCerrar={() => cerrar(false)} titulo={pendiente?.titulo ?? ""} ancho="max-w-sm">
      {pendiente?.texto && <p className="text-sm text-brand-muted">{pendiente.texto}</p>}
      <div className="mt-6 flex gap-2.5">
        <button type="button" onClick={() => cerrar(false)} className="btn btn-neutro flex-1">
          Volver
        </button>
        <button
          type="button"
          onClick={() => cerrar(true)}
          className={`btn flex-1 ${pendiente?.peligro ? "btn-peligro-fuerte" : "btn-primario"}`}
        >
          {pendiente?.confirmar}
        </button>
      </div>
    </Modal>
  );

  return { confirmar, dialogo };
}

/** Selector de una opción entre pocas (pestañas en píldora). */
export function Segmentado<T extends string>({
  valor,
  opciones,
  onCambiar,
  etiqueta,
  className = "",
}: {
  valor: T;
  opciones: { valor: T; texto: string; socio?: ClaveSocio }[]; // con `socio` lleva un punto de su color
  onCambiar: (v: T) => void;
  etiqueta: string;
  className?: string;
}) {
  return (
    <div
      className={`inline-flex max-w-full gap-1 overflow-x-auto rounded-2xl bg-brand-border/60 p-1 ${className}`}
      role="radiogroup" aria-label={etiqueta}
    >
      {opciones.map((op) => (
        <button
          key={op.valor}
          type="button"
          role="radio"
          aria-checked={valor === op.valor}
          onClick={() => onCambiar(op.valor)}
          className={`min-h-10 flex-1 rounded-xl px-3.5 py-1.5 text-sm font-semibold whitespace-nowrap transition ${
            valor === op.valor
              ? "bg-brand-surface text-brand-dark shadow-[0_2px_8px_-2px_rgba(20,38,75,0.35)]"
              : "text-brand-muted hover:text-brand-text"
          }`}
        >
          {op.socio && (
            <span
              aria-hidden
              className={`mr-1.5 inline-block h-2.5 w-2.5 rounded-full ${op.socio === "NEGRO" ? "bg-socio-negro" : "bg-socio-verde"}`}
            />
          )}
          {op.texto}
        </button>
      ))}
    </div>
  );
}

/** Filtros en píldora que se deslizan de lado cuando no caben. */
export function Chips<T extends string | null>({
  valor,
  opciones,
  onCambiar,
  etiqueta,
}: {
  valor: T;
  opciones: { valor: T; texto: string }[];
  onCambiar: (v: T) => void;
  etiqueta: string;
}) {
  return (
    <div className="-mx-1 flex gap-1.5 overflow-x-auto px-1 pb-1" role="radiogroup" aria-label={etiqueta}>
      {opciones.map((op) => (
        <button
          key={op.valor ?? "todas"}
          type="button"
          role="radio"
          aria-checked={valor === op.valor}
          onClick={() => onCambiar(op.valor)}
          className={`cifra min-h-10 shrink-0 rounded-full border px-4 text-sm font-semibold transition ${
            valor === op.valor
              ? "border-brand-primary bg-brand-primary text-brand-on-primary"
              : "border-brand-border bg-brand-surface hover:border-brand-primary"
          }`}
        >
          {op.texto}
        </button>
      ))}
    </div>
  );
}

/** Campo de búsqueda con lupa. */
export function Buscador({
  valor,
  onCambiar,
  placeholder,
  etiqueta = placeholder,
  className = "",
}: {
  valor: string;
  onCambiar: (v: string) => void;
  placeholder: string;
  etiqueta?: string;
  className?: string;
}) {
  return (
    <div className={`relative ${className}`}>
      <Search className="pointer-events-none absolute top-1/2 left-4 h-[18px] w-[18px] -translate-y-1/2 text-brand-primary" />
      <input
        type="search"
        value={valor}
        onChange={(e) => onCambiar(e.target.value)}
        placeholder={placeholder}
        aria-label={etiqueta}
        className="campo !rounded-2xl !py-3 !pl-11"
      />
    </div>
  );
}

/** Título de una sección con su ícono; `extra` va a la derecha. */
export function TituloSeccion({
  icono: Icono,
  children,
  extra,
  className = "",
}: {
  icono: LucideIcon;
  children: React.ReactNode;
  extra?: React.ReactNode;
  className?: string;
}) {
  return (
    <div className={`flex flex-wrap items-center justify-between gap-2 ${className}`}>
      <h2 className="titulo-seccion flex items-center gap-2.5">
        <span className="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-brand-primary-suave text-brand-primary max-md:hidden">
          <Icono className="h-[18px] w-[18px]" />
        </span>
        {children}
      </h2>
      {extra}
    </div>
  );
}

/** Bloque marino con la cifra principal de la pantalla. Uno por página. */
export function Heroe({
  icono: Icono,
  etiqueta,
  valor,
  children,
  accion,
}: {
  icono: LucideIcon;
  etiqueta: React.ReactNode;
  valor: React.ReactNode;
  children?: React.ReactNode;
  accion?: React.ReactNode;
}) {
  return (
    <section className="relative overflow-hidden rounded-[28px] bg-brand-dark p-6 text-white sm:p-8 max-md:rounded-3xl max-md:p-5">
      <div aria-hidden className="pointer-events-none absolute -top-24 -right-10 h-64 w-64 rounded-full bg-brand-primary/50 blur-3xl" />
      <div className="relative flex flex-col gap-6 max-md:gap-4 lg:flex-row lg:items-end lg:justify-between">
        <div className="min-w-0">
          <div className="flex items-center gap-2 text-white/80">
            <Icono className="h-5 w-5 shrink-0 text-brand-accent" />
            {etiqueta}
          </div>
          <p className="cifra mt-2 font-display text-[2.5rem] leading-none font-extrabold tracking-tight sm:text-6xl">{valor}</p>
          {children && <div className="cifra mt-4 flex flex-wrap gap-x-6 gap-y-1 text-sm text-white/75 max-md:mt-3 max-md:gap-x-4">{children}</div>}
        </div>
        {accion}
      </div>
    </section>
  );
}

/** Barra marina que se queda abajo con el total y la acción principal. */
export function BarraAccion({
  principal,
  secundario,
  children,
  className = "",
}: {
  principal: React.ReactNode;
  secundario?: React.ReactNode;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <div
      className={`sticky bottom-[calc(4.75rem+env(safe-area-inset-bottom))] z-30 flex items-center gap-3 rounded-2xl bg-brand-dark p-3 pl-4 text-white shadow-[0_16px_40px_-12px_rgba(20,38,75,0.65)] md:bottom-4 ${className}`}
    >
      <div className="min-w-0 flex-1 leading-tight">
        <p className="cifra truncate font-display text-2xl font-extrabold">{principal}</p>
        {secundario && <div className="cifra mt-0.5 text-xs text-white/75">{secundario}</div>}
      </div>
      {children}
    </div>
  );
}
