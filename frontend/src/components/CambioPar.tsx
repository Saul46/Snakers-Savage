"use client";

import { useState } from "react";
import { ArrowLeftRight, Search, X } from "lucide-react";
import { BuscadorModelo } from "@/components/BuscadorModelo";
import { FotoModelo } from "@/components/FotoModelo";
import { AlertaError, Campo, Cargando, Insignia, Segmentado, Vacio } from "@/components/ui";
import { api, conQuery, mensajeError } from "@/lib/api";
import { TALLAS, etiquetaTalla } from "@/lib/constants";
import { NOMBRE_METODO, NOMBRE_MODALIDAD, formatFechaHora, formatMXN } from "@/lib/format";
import { useApi, useHoy } from "@/lib/hooks";
import type {
  CambioIn,
  CambioOut,
  LugarVenta,
  MetodoPago,
  ModalidadTarjeta,
  Modelo,
  VentaCambiable,
} from "@/lib/types";

/** El par de un ticket que el cliente regresa. */
export interface ParCambiable {
  ventaId: number;
  renglonId: number;
  modelo: Modelo;
  talla: string;
  precio: string;
  /** Precio de lista con el que se vendió: contra este se calcula la diferencia. */
  precioLista: string;
}

const METODOS = (Object.keys(NOMBRE_METODO) as MetodoPago[]).map((m) => ({ valor: m, texto: NOMBRE_METODO[m] }));
const MODALIDADES = (Object.keys(NOMBRE_MODALIDAD) as ModalidadTarjeta[]).map((m) => ({
  valor: m,
  texto: NOMBRE_MODALIDAD[m],
}));

const centavos = (x: string | number) => Math.round(Number(x) * 100);

/**
 * Cambiar un par: el cliente regresa `par` y se lleva otra talla u otro modelo del lugar donde se hace el cambio.
 * Si el nuevo cuesta más, se cobra la diferencia; si cuesta menos, no se devuelve dinero. Nunca muestra socios.
 */
export function FormCambio({
  par,
  eventoId,
  onHecho,
}: {
  par: ParCambiable;
  eventoId: number | null;
  onHecho: (r: CambioOut) => void;
}) {
  const [modelo, setModelo] = useState<Modelo>(par.modelo);
  const [talla, setTalla] = useState<string | null>(null);
  const [motivo, setMotivo] = useState("");
  const [metodo, setMetodo] = useState<MetodoPago>("EFECTIVO");
  const [modalidad, setModalidad] = useState<ModalidadTarjeta>("regular");
  const [enviando, setEnviando] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const lugar = useApi<LugarVenta>(conQuery("/ventas/lugar", { evento_id: eventoId }));
  const disponibles = useApi<Record<string, number>>(
    lugar.datos ? conQuery("/ventas/disponibles", { modelo_id: modelo.id, evento_id: eventoId }) : null
  );
  const precioNuevo = lugar.datos ? (lugar.datos.evento?.precio ?? modelo.precio_local) : null;
  const diferencia = precioNuevo === null ? 0 : Math.max(centavos(precioNuevo) - centavos(par.precioLista), 0);
  const puede = talla !== null && motivo.trim().length >= 3 && !enviando && precioNuevo !== null;

  const elegirModelo = (m: Modelo) => {
    setModelo(m);
    setTalla(null);
  };

  const confirmar = async () => {
    if (!puede || talla === null) return;
    setEnviando(true);
    setError(null);
    const cuerpo: CambioIn = { modelo_id: modelo.id, talla, motivo: motivo.trim() };
    if (eventoId !== null) cuerpo.evento_id = eventoId;
    if (diferencia > 0) {
      cuerpo.metodo_pago = metodo;
      if (metodo === "TARJETA") cuerpo.modalidad_tarjeta = modalidad;
    }
    try {
      onHecho(await api.post<CambioOut>(`/ventas/${par.ventaId}/renglones/${par.renglonId}/cambio`, cuerpo));
    } catch (err) {
      setError(mensajeError(err, "No se pudo hacer el cambio"));
      disponibles.recargar();
    } finally {
      setEnviando(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-3 rounded-lg bg-brand-raised p-3">
        <FotoModelo modelo={par.modelo} className="h-12 w-12 shrink-0 rounded-lg" />
        <div className="min-w-0 flex-1 text-sm">
          <p className="text-xs text-brand-muted">Regresa</p>
          <p className="truncate font-semibold">
            {par.modelo.marca} {par.modelo.nombre}
          </p>
          <p className="cifra text-brand-muted">
            {etiquetaTalla(par.talla)} · {formatMXN(par.precio)}
          </p>
        </div>
      </div>

      <div>
        <p className="etiqueta">Se lleva</p>
        <div className="flex items-center gap-3">
          <FotoModelo modelo={modelo} className="h-12 w-12 shrink-0 rounded-lg" />
          <p className="min-w-0 flex-1 truncate text-sm font-semibold">
            {modelo.marca} {modelo.nombre}
            {precioNuevo !== null && <span className="cifra block font-normal text-brand-muted">{formatMXN(precioNuevo)}</span>}
          </p>
        </div>
        <div className="mt-3">
          <BuscadorModelo
            onElegir={elegirModelo}
            placeholder="Otro modelo"
            ruta="/ventas/modelos"
            parametros={{ evento_id: eventoId }}
            precio={(m) => lugar.datos?.evento?.precio ?? m.precio_local}
            sinResultados="No hay pares aquí que coincidan con"
          />
        </div>
      </div>

      <div>
        <p className="etiqueta">Talla</p>
        {disponibles.cargando && !disponibles.datos ? (
          <Cargando filas={1} />
        ) : (
          <div className="grid grid-cols-5 gap-1.5" role="radiogroup" aria-label="Talla nueva">
            {TALLAS.map((t) => {
              const quedan = disponibles.datos?.[t] ?? 0;
              const elegida = talla === t;
              return (
                <button
                  key={t}
                  type="button"
                  role="radio"
                  aria-checked={elegida}
                  disabled={quedan <= 0}
                  onClick={() => setTalla(t)}
                  aria-label={`${etiquetaTalla(t)}: ${quedan === 1 ? "1 disponible" : `${quedan} disponibles`}`}
                  className={`rounded-lg border px-1.5 py-1.5 text-left transition ${
                    elegida
                      ? "border-brand-primary bg-brand-primary-suave"
                      : "border-brand-border bg-brand-surface enabled:hover:border-brand-primary"
                  } disabled:border-dashed disabled:bg-brand-raised disabled:text-brand-muted/60`}
                >
                  <span className="cifra block font-display text-lg leading-tight font-bold">{t}</span>
                  <span className="cifra block text-[11px] whitespace-nowrap text-brand-muted">{quedan ? `${quedan} disp.` : "Agotada"}</span>
                </button>
              );
            })}
          </div>
        )}
        <AlertaError mensaje={disponibles.error ?? lugar.error} className="mt-2" />
      </div>

      {diferencia > 0 ? (
        <div className="space-y-3 rounded-lg border border-brand-border p-3">
          <p className="text-sm">
            El par nuevo cuesta más: cobra <span className="cifra font-bold">{formatMXN(diferencia / 100)}</span> de
            diferencia.
          </p>
          <Segmentado valor={metodo} opciones={METODOS} onCambiar={setMetodo} etiqueta="Cómo se paga la diferencia" />
          {metodo === "TARJETA" && (
            <Segmentado valor={modalidad} opciones={MODALIDADES} onCambiar={setModalidad} etiqueta="Modalidad de tarjeta" />
          )}
        </div>
      ) : (
        precioNuevo !== null &&
        centavos(precioNuevo) < centavos(par.precioLista) && (
          <p className="text-sm text-brand-muted">El par nuevo cuesta menos: no se devuelve dinero.</p>
        )
      )}

      <Campo etiqueta="Motivo" ayuda="Por ejemplo: le quedó chico, tenía un defecto.">
        <input value={motivo} onChange={(e) => setMotivo(e.target.value)} maxLength={200} className="campo" />
      </Campo>

      <AlertaError mensaje={error} />

      <button type="button" className="btn btn-primario w-full" disabled={!puede} onClick={confirmar}>
        <ArrowLeftRight className="h-4 w-4" />
        {enviando ? "Cambiando…" : diferencia > 0 ? `Hacer el cambio y cobrar ${formatMXN(diferencia / 100)}` : "Hacer el cambio"}
      </button>
    </div>
  );
}

/**
 * Ventas para elegir el par que regresa el cliente (el vendedor solo ve las de su lugar): las de los últimos 30 días,
 * o las del día que se elija.
 */
export function VentasParaCambio({ onElegir }: { onElegir: (p: ParCambiable) => void }) {
  const hoy = useHoy();
  const [q, setQ] = useState("");
  const [fecha, setFecha] = useState("");
  const ventas = useApi<VentaCambiable[]>(conQuery("/ventas/cambiables", { q: q.trim(), fecha: fecha || null }));

  return (
    <div className="space-y-3">
      <div className="grid gap-2 sm:grid-cols-[1fr_auto]">
        <div className="relative">
          <Search className="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-brand-muted" />
          <input
            type="search"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Buscar por modelo"
            aria-label="Buscar la venta por modelo"
            className="campo pl-10"
          />
        </div>
        <div className="flex gap-2">
          <input
            type="date"
            value={fecha}
            max={hoy ?? undefined}
            onChange={(e) => setFecha(e.target.value)}
            aria-label="Fecha de la venta"
            className="campo min-w-0 flex-1"
          />
          {fecha && (
            <button
              type="button"
              className="btn btn-neutro btn-chico"
              onClick={() => setFecha("")}
              aria-label="Quitar la fecha"
              title="Quitar la fecha"
            >
              <X className="h-4 w-4" />
            </button>
          )}
        </div>
      </div>
      <AlertaError mensaje={ventas.error} />
      {ventas.cargando && !ventas.datos ? (
        <Cargando filas={2} />
      ) : (ventas.datos ?? []).length === 0 ? (
        <Vacio
          titulo="Sin ventas para cambiar"
          texto={
            fecha
              ? "No hay ventas de ese día que coincidan. Prueba con otra fecha o quítala."
              : "Aquí salen las ventas de los últimos 30 días. Para una más vieja, elige su fecha."
          }
        />
      ) : (
        <ul className="max-h-[55vh] space-y-2 overflow-y-auto">
          {(ventas.datos ?? []).map((v) => (
            <li key={v.id} className="rounded-lg border border-brand-border p-3">
              <p className="cifra text-xs text-brand-muted">
                {formatFechaHora(v.fecha)}
                {v.ubicacion && ` · ${v.ubicacion.nombre}`} · {formatMXN(v.total)}
              </p>
              <ul className="mt-2 space-y-2">
                {v.renglones
                  .filter((r) => !r.diferencia_cambio)
                  .map((r) => (
                    <li key={r.id} className="flex items-center gap-3">
                      <FotoModelo modelo={r.modelo} className="h-10 w-10 shrink-0 rounded-lg" />
                      <div className="min-w-0 flex-1 text-sm">
                        <p className="truncate font-semibold">
                          {r.modelo.marca} {r.modelo.nombre}
                        </p>
                        <p className="cifra flex items-center gap-1.5 text-xs text-brand-muted">
                          {etiquetaTalla(r.talla)} · {formatMXN(r.precio)}
                          {r.cambiado && <Insignia>Ya se cambió</Insignia>}
                        </p>
                      </div>
                      <button
                        type="button"
                        className="btn btn-neutro btn-chico"
                        onClick={() =>
                          onElegir({
                            ventaId: v.id,
                            renglonId: r.id,
                            modelo: r.modelo,
                            talla: r.talla,
                            precio: r.precio,
                            precioLista: r.precio_lista,
                          })
                        }
                      >
                        Cambiar
                      </button>
                    </li>
                  ))}
              </ul>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
