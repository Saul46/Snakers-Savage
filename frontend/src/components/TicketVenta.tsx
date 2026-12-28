"use client";

import { ArrowLeftRight, Ban, ChevronDown } from "lucide-react";
import type { ParCambiable } from "@/components/CambioPar";
import { FotoModelo } from "@/components/FotoModelo";
import type { FiltroSocio } from "@/components/TablaInventario";
import { Insignia, InsigniaSocio } from "@/components/ui";
import { centavos } from "@/lib/cobro";
import { etiquetaTalla } from "@/lib/constants";
import { NOMBRE_METODO, NOMBRE_MODALIDAD, NOMBRE_MOTIVO, NOMBRE_SOCIO, formatFechaHora, formatHora, formatMXN } from "@/lib/format";
import type { ClaveSocio, Venta } from "@/lib/types";

/**
 * Un ticket del feed de ventas (solo socios): una línea que se abre para ver cada par, su dueño, comisión y neto.
 * Con `vista` de un socio, la línea habla de sus pares y de su parte del total; al abrirla están todos.
 */
export function TicketVenta({
  venta,
  vista = "AMBOS",
  nueva = false,
  onCancelar,
  onCambiar,
}: {
  venta: Venta;
  vista?: FiltroSocio;
  nueva?: boolean;
  onCancelar: (v: Venta) => void;
  onCambiar?: (p: ParCambiable) => void;
}) {
  const cancelada = venta.estado === "CANCELADA";
  const pago =
    venta.metodo_pago === "TARJETA" && venta.modalidad_tarjeta
      ? `Tarjeta · ${NOMBRE_MODALIDAD[venta.modalidad_tarjeta]}`
      : NOMBRE_METODO[venta.metodo_pago];

  const suyos = vista === "AMBOS" ? venta.renglones : venta.renglones.filter((r) => r.socio.clave === vista);
  const ajenos = venta.renglones.filter((r) => !suyos.includes(r));
  const compartido = ajenos.length > 0;
  const importe = compartido ? suyos.reduce((s, r) => s + centavos(r.precio), 0) / 100 : venta.total;
  const primero = suyos[0];
  const otros = suyos.length - 1;
  // Viendo lo de un socio, su nombre sobra: solo se avisa si el ticket también trae pares del otro
  const socios =
    vista === "AMBOS"
      ? (["NEGRO", "VERDE"] as ClaveSocio[]).filter((c) => venta.renglones.some((r) => r.socio.clave === c))
      : [];
  const conOtro = compartido && <Insignia>Con {NOMBRE_SOCIO[ajenos[0].socio.clave]}</Insignia>;

  return (
    <article
      className={`tarjeta transition ${cancelada ? "opacity-60" : ""} ${nueva ? "ring-2 ring-brand-accent" : ""}`}
      aria-label={`Venta ${venta.id}`}
    >
      <details className="group">
        <summary className="flex cursor-pointer list-none items-center gap-3 rounded-2xl p-3.5 sm:p-4 [&::-webkit-details-marker]:hidden">
          {primero && <FotoModelo modelo={primero.modelo} className="h-12 w-12 shrink-0 rounded-xl" />}
          <span className="min-w-0 flex-1">
            <span className="line-clamp-2 leading-snug font-bold text-brand-dark max-md:line-clamp-1">
              {primero ? `${primero.modelo.marca} ${primero.modelo.nombre}` : `Venta ${venta.id}`}
              {otros > 0 && ` y ${otros} más`}
            </span>
            {/* Celular: talla, hora y dueño en un renglón; lo demás, al abrirla */}
            <span className="mt-1 flex items-center gap-2 md:hidden">
              <span className="cifra flex min-w-0 flex-1 flex-wrap items-center gap-x-1.5 gap-y-1 text-xs text-brand-muted">
                {primero && (
                  <span className="whitespace-nowrap">
                    {otros === 0 ? etiquetaTalla(primero.talla) : `${suyos.length} pares`} ·
                  </span>
                )}
                <span className="whitespace-nowrap">{formatHora(venta.fecha)}</span>
                {socios.map((c) => (
                  <InsigniaSocio key={c} clave={c} />
                ))}
                {conOtro}
                {venta.total_promocion && <Insignia tono="aviso">Promoción</Insignia>}
                {cancelada && <Insignia tono="peligro">Cancelada</Insignia>}
              </span>
              <span className={`cifra shrink-0 font-display text-base font-extrabold text-brand-dark ${cancelada ? "line-through" : ""}`}>
                {formatMXN(importe)}
              </span>
            </span>
            <span className="mt-0.5 block text-xs text-brand-muted max-md:hidden">
              {formatFechaHora(venta.fecha)} · {venta.usuario.nombre} · {venta.ubicacion.nombre}
            </span>
            <span className="mt-1.5 flex flex-wrap items-center gap-1.5 max-md:hidden">
              {socios.map((c) => (
                <InsigniaSocio key={c} clave={c} />
              ))}
              {conOtro}
              <Insignia>{pago}</Insignia>
              {venta.total_promocion && <Insignia tono="aviso">Promoción</Insignia>}
              {cancelada && <Insignia tono="peligro">Cancelada</Insignia>}
            </span>
          </span>
          <span className={`cifra shrink-0 font-display text-lg max-md:hidden font-extrabold text-brand-dark ${cancelada ? "line-through" : ""}`}>
            {formatMXN(importe)}
          </span>
          <ChevronDown className="h-4 w-4 max-md:hidden shrink-0 text-brand-muted transition group-open:rotate-180" />
        </summary>

        <div className="border-t border-brand-border/70 px-4 pb-4">
          <p className="pt-3 text-xs text-brand-muted md:hidden">
            {pago} · {venta.ubicacion.nombre} · {venta.usuario.nombre}
          </p>
          {compartido && (
            <p className="cifra pt-3 text-xs text-brand-muted">Total del ticket: {formatMXN(venta.total)}</p>
          )}
          <ul className="divide-y divide-brand-border">
            {[...suyos, ...ajenos].map((r) => (
              <li key={r.id} className="flex items-center gap-3 py-3">
                <FotoModelo modelo={r.modelo} className="h-10 w-10 shrink-0 rounded-lg max-md:hidden" />
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-bold max-md:whitespace-normal">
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
              <button type="button" className="btn btn-peligro btn-chico" onClick={() => onCancelar(venta)}>
                <Ban className="h-4 w-4" /> Cancelar
              </button>
            </div>
          )}
        </div>
      </details>
    </article>
  );
}
