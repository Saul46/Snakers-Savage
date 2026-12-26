"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import { AlertTriangle, CheckCircle2, X } from "lucide-react";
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
      className="fixed inset-0 z-50 flex animate-aparecer items-end justify-center overflow-y-auto bg-[#151A22]/45 backdrop-blur-[2px] sm:items-center sm:p-4"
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
        className={`w-full ${ancho} animate-subir rounded-t-[28px] border border-brand-border bg-brand-surface p-5 pb-8 outline-none sm:my-auto sm:rounded-[28px] sm:p-7`}
      >
        <div className="mx-auto mb-4 h-1.5 w-10 rounded-full bg-brand-border sm:hidden" aria-hidden />
        <div className="mb-5 flex items-start justify-between gap-4">
          <h3 className="text-xl font-bold leading-snug">{titulo}</h3>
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
    <div className="fixed bottom-24 left-1/2 z-[60] w-[calc(100%-2rem)] max-w-md -translate-x-1/2 md:bottom-8 md:left-[calc(50%+8rem)]">
      <div
        role="status"
        className={`flex animate-subir items-center gap-3 rounded-2xl p-3.5 pl-4 text-sm font-semibold shadow-2xl ${
          exito ? "bg-brand-primary text-brand-on-primary" : "bg-peligro text-white"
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
    <div role="alert" className={`flex items-start gap-2.5 rounded-lg border border-peligro/25 bg-peligro-suave p-3.5 text-sm text-peligro ${className}`}>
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
    <div className="flex flex-col items-center rounded-3xl border border-dashed border-brand-border px-6 py-12 text-center">
      <p className="text-lg font-bold">{titulo}</p>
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
        <div key={i} className="h-20 animate-pulse rounded-xl bg-brand-border/45" />
      ))}
    </div>
  );
}

type TonoInsignia = "neutro" | "exito" | "apagado" | "peligro";

const ESTILO_INSIGNIA: Record<TonoInsignia, string> = {
  neutro: "bg-brand-raised text-brand-text",
  exito: "bg-brand-primary-suave text-brand-primary",
  apagado: "bg-brand-raised text-brand-muted",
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
}: {
  valor: T;
  opciones: { valor: T; texto: string }[];
  onCambiar: (v: T) => void;
  etiqueta: string;
}) {
  return (
    <div className="inline-flex gap-1 rounded-lg border border-brand-border bg-brand-raised p-1" role="radiogroup" aria-label={etiqueta}>
      {opciones.map((op) => (
        <button
          key={op.valor}
          type="button"
          role="radio"
          aria-checked={valor === op.valor}
          onClick={() => onCambiar(op.valor)}
          className={`min-h-9 rounded-md px-3 py-1.5 text-sm font-semibold transition ${
            valor === op.valor
              ? "bg-brand-surface text-brand-text shadow-sm ring-1 ring-brand-border"
              : "text-brand-muted hover:text-brand-text"
          }`}
        >
          {op.texto}
        </button>
      ))}
    </div>
  );
}
