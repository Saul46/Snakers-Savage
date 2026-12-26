"use client";

import { ArrowLeftRight, Ban } from "lucide-react";
import type { ParCambiable } from "@/components/CambioPar";
import { FotoModelo } from "@/components/FotoModelo";
import { Insignia, InsigniaSocio } from "@/components/ui";
import { etiquetaTalla } from "@/lib/constants";
import { NOMBRE_METODO, NOMBRE_MODALIDAD, NOMBRE_MOTIVO, formatFechaHora, formatMXN } from "@/lib/format";
import type { Venta } from "@/lib/types";

/** Un ticket del feed de ventas (solo socios): de quién es cada par, por qué, y su comisión y neto. */
export function TicketVenta({
  venta,
  nueva = false,
  onCancelar,
  onCambiar,
}: {
  venta: Venta;
  nueva?: boolean;
  onCancelar: (v: Venta) => void;
  onCambiar?: (p: ParCambiable) => void;
}) {
  const cancelada = venta.estado === "CANCELADA";
  const pago =
    venta.metodo_pago === "TARJETA" && venta.modalidad_tarjeta
      ? `Tarjeta · ${NOMBRE_MODALIDAD[venta.modalidad_tarjeta]}`
      : NOMBRE_METODO[venta.metodo_pago];

  return (
    <article
      className={`tarjeta p-4 transition ${cancelada ? "opacity-55" : ""} ${nueva ? "ring-2 ring-brand-primary" : ""}`}
      aria-label={`Venta ${venta.id}`}
    >
      <header className="flex flex-wrap items-start gap-x-3 gap-y-1">
        <div className="min-w-0 flex-1">
          <p className="cifra text-lg font-bold">{formatMXN(venta.total)}</p>
          <p className="text-xs text-brand-muted">
            {formatFechaHora(venta.fecha)} · {venta.usuario.nombre} · {venta.ubicacion.nombre}
          </p>
        </div>
        <div className="flex items-center gap-2">
          {venta.total_promocion && <Insignia>Promoción</Insignia>}
          <Insignia>{pago}</Insignia>
          {cancelada && <Insignia tono="peligro">Cancelada</Insignia>}
        </div>
      </header>

      <ul className="mt-3 divide-y divide-brand-border">
        {venta.renglones.map((r) => (
          <li key={r.id} className="flex items-center gap-3 py-2">
            <FotoModelo modelo={r.modelo} className="h-10 w-10 shrink-0 rounded-lg" />
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-bold">
                {r.modelo.marca} {r.modelo.nombre}
              </p>
              <p className="flex flex-wrap items-center gap-1.5 text-xs text-brand-muted">
                {etiquetaTalla(r.talla)} <InsigniaSocio clave={r.socio.clave} /> {NOMBRE_MOTIVO[r.motivo]}
                {r.cambiado && <Insignia>Cambiado</Insignia>}
              </p>
            </div>
            {!cancelada && !r.diferencia_cambio && onCambiar && (
              <button
                type="button"
                className="btn btn-neutro btn-chico"
                aria-label={`Cambiar ${r.modelo.nombre}, ${etiquetaTalla(r.talla)}`}
                title="Cambiar este par"
                onClick={() =>
                  onCambiar({
                    ventaId: venta.id,
                    renglonId: r.id,
                    modelo: r.modelo,
                    talla: r.talla,
                    precio: r.precio,
                    precioLista: r.precio_lista,
                  })
                }
              >
                <ArrowLeftRight className="h-4 w-4" />
              </button>
            )}
            <div className="cifra text-right text-xs leading-tight">
              <p className="text-sm font-bold">{formatMXN(r.precio)}</p>
              {Number(r.comision) > 0 && <p className="text-brand-muted">− {formatMXN(r.comision)}</p>}
              {Number(r.comision) > 0 && <p>Neto {formatMXN(r.neto)}</p>}
            </div>
          </li>
        ))}
      </ul>

      {cancelada ? (
        <p className="mt-2 text-xs text-brand-muted">
          Cancelada por {venta.cancelada_por?.nombre}
          {venta.cancelada_en && ` el ${formatFechaHora(venta.cancelada_en)}`}: {venta.motivo_cancelacion}
        </p>
      ) : (
        <div className="mt-2 flex items-center justify-between gap-3">
          <p className="cifra text-xs text-brand-muted">
            {Number(venta.comision_total) > 0 && `Comisión ${formatMXN(venta.comision_total)}`}
          </p>
          <button type="button" className="btn btn-neutro btn-chico" onClick={() => onCancelar(venta)}>
            <Ban className="h-4 w-4" /> Cancelar
          </button>
        </div>
      )}
    </article>
  );
}
