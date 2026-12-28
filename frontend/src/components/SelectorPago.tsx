"use client";

import { ArrowLeftRight, Banknote, CreditCard, type LucideIcon } from "lucide-react";
import { Segmentado } from "@/components/ui";
import { NOMBRE_METODO, NOMBRE_MODALIDAD } from "@/lib/format";
import type { MetodoPago, ModalidadTarjeta } from "@/lib/types";

export const METODOS: MetodoPago[] = ["EFECTIVO", "TARJETA", "TRANSFERENCIA"];
export const ICONO_METODO: Record<MetodoPago, LucideIcon> = {
  EFECTIVO: Banknote,
  TARJETA: CreditCard,
  TRANSFERENCIA: ArrowLeftRight,
};
const MODALIDADES = (Object.keys(NOMBRE_MODALIDAD) as ModalidadTarjeta[]).map((m) => ({
  valor: m,
  texto: NOMBRE_MODALIDAD[m],
}));

/** Forma de pago con botones grandes; con tarjeta, también la modalidad. */
export function SelectorPago({
  metodo,
  modalidad,
  onMetodo,
  onModalidad,
  etiqueta,
}: {
  metodo: MetodoPago;
  modalidad: ModalidadTarjeta;
  onMetodo: (m: MetodoPago) => void;
  onModalidad: (m: ModalidadTarjeta) => void;
  etiqueta: string;
}) {
  return (
    <div className="space-y-3">
      <div className="grid grid-cols-3 gap-2" role="radiogroup" aria-label={etiqueta}>
        {METODOS.map((m) => {
          const Icono = ICONO_METODO[m];
          const elegido = metodo === m;
          return (
            <button
              key={m}
              type="button"
              role="radio"
              aria-checked={elegido}
              onClick={() => onMetodo(m)}
              className={`flex min-h-20 flex-col items-center justify-center gap-1.5 rounded-2xl border-2 px-1 text-[13px] font-bold transition active:scale-[0.98] ${
                elegido
                  ? "border-brand-primary bg-brand-primary-suave text-brand-primary"
                  : "border-brand-border bg-brand-surface text-brand-text hover:border-brand-primary/50"
              }`}
            >
              <Icono className="h-6 w-6" />
              {NOMBRE_METODO[m]}
            </button>
          );
        })}
      </div>
      {metodo === "TARJETA" && (
        <Segmentado
          valor={modalidad}
          opciones={MODALIDADES}
          onCambiar={onModalidad}
          etiqueta="Modalidad de tarjeta"
          className="w-full"
        />
      )}
    </div>
  );
}
