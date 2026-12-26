"use client";

import { useEffect, useRef, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { FormCambio, type ParCambiable } from "@/components/CambioPar";
import { TicketVenta } from "@/components/TicketVenta";
import { AlertaError, Campo, Cargando, InsigniaSocio, Modal, Toast, Vacio } from "@/components/ui";
import { ApiError, api, mensajeError } from "@/lib/api";
import { formatMXN } from "@/lib/format";
import { useApi, useHoy, useToast } from "@/lib/hooks";
import type { ClaveSocio, Ubicacion, Venta } from "@/lib/types";

const CADA_MS = 3000;
const CARGA_INICIAL = 200;
/**
 * Cada consulta vuelve a pedir las últimas ventas además de las nuevas. El id se asigna al empezar a guardar,
 * así que una venta lenta puede terminar después de otra con id mayor: sin este traslape el feed la saltaría.
 */
const TRASLAPE_IDS = 20;

/** Junta las ventas recibidas con las que ya había: las recibidas reemplazan a las de su mismo id. */
function juntar(prev: Venta[], recibidas: Venta[]): Venta[] {
  const porId = new Map(prev.map((v) => [v.id, v]));
  for (const v of recibidas) porId.set(v.id, v);
  return [...porId.values()].sort((a, b) => b.id - a.id);
}

interface Totales {
  pares: number;
  bruto: number;
  comision: number;
  neto: number;
}

/** Lo de hoy por socio, con las ventas activas que ya tiene el feed. El corte formal llega en la Fase 3. */
function resumenDelDia(ventas: Venta[], hoy: string): Record<ClaveSocio, Totales> {
  const vacio = (): Totales => ({ pares: 0, bruto: 0, comision: 0, neto: 0 });
  const res: Record<ClaveSocio, Totales> = { NEGRO: vacio(), VERDE: vacio() };
  for (const v of ventas) {
    if (v.estado !== "ACTIVA" || v.fecha.slice(0, 10) !== hoy) continue;
    for (const r of v.renglones) {
      const t = res[r.socio.clave];
      t.pares += 1;
      t.bruto += Math.round(Number(r.precio) * 100);
      t.comision += Math.round(Number(r.comision) * 100);
      t.neto += Math.round(Number(r.neto) * 100);
    }
  }
  return res;
}

export default function VentasPage() {
  const hoy = useHoy();
  const { toast, mostrar, cerrar } = useToast();
  const [ventas, setVentas] = useState<Venta[] | null>(null);
  const [nuevas, setNuevas] = useState<Set<number>>(new Set());
  const [error, setError] = useState<string | null>(null);
  const [cancelando, setCancelando] = useState<Venta | null>(null);
  const [cambiando, setCambiando] = useState<ParCambiable | null>(null);
  const [motivo, setMotivo] = useState("");
  const [enviando, setEnviando] = useState(false);
  const [errorCancelar, setErrorCancelar] = useState<string | null>(null);
  const ultimoId = useRef(0);
  const idsConocidos = useRef<Set<number>>(new Set());
  // "" = todas. Un tianguis incluye las ventas de todos sus eventos (lo resuelve el servidor)
  const [ubicacionId, setUbicacionId] = useState("");
  const ubicaciones = useApi<Ubicacion[]>("/ubicaciones");
  const filtro = ubicacionId ? `&ubicacion_id=${ubicacionId}` : "";

  // Carga completa al abrir y al volver a la pestaña; mientras está visible, cada 3 s pide solo las nuevas.
  useEffect(() => {
    let vigente = true;

    const cargarTodo = () =>
      api.get<Venta[]>(`/ventas?limite=${CARGA_INICIAL}${filtro}`).then(
        (datos) => {
          if (!vigente) return;
          ultimoId.current = datos[0]?.id ?? 0;
          idsConocidos.current = new Set(datos.map((v) => v.id));
          setVentas(datos);
          setError(null);
        },
        (err) => vigente && setError(mensajeError(err, "No se pudieron cargar las ventas"))
      );

    const pedirNuevas = () => {
      if (document.visibilityState !== "visible") return;
      const desde = Math.max(0, ultimoId.current - TRASLAPE_IDS);
      api.get<Venta[]>(`/ventas?despues_de=${desde}&limite=${CARGA_INICIAL}${filtro}`).then(
        (datos) => {
          if (!vigente) return;
          setError(null);
          if (datos.length === 0) return;
          ultimoId.current = Math.max(ultimoId.current, datos[0].id);
          const llegaron = datos.map((v) => v.id).filter((id) => !idsConocidos.current.has(id));
          for (const id of llegaron) idsConocidos.current.add(id);
          if (llegaron.length > 0) setNuevas(new Set(llegaron));
          setVentas((prev) => juntar(prev ?? [], datos));
        },
        () => vigente && setError("Sin conexión: reintentando…")
      );
    };

    const alVolver = () => {
      if (document.visibilityState === "visible") cargarTodo();
    };

    cargarTodo();
    const id = window.setInterval(pedirNuevas, CADA_MS);
    document.addEventListener("visibilitychange", alVolver);
    return () => {
      vigente = false;
      window.clearInterval(id);
      document.removeEventListener("visibilitychange", alVolver);
    };
  }, [filtro]);

  function cambiarUbicacion(valor: string) {
    setUbicacionId(valor);
    setVentas(null);
    setNuevas(new Set());
  }

  async function cambioHecho(par: ParCambiable, diferencia: string) {
    setCambiando(null);
    mostrar(Number(diferencia) > 0 ? `Cambio hecho · cobra ${formatMXN(diferencia)} de diferencia` : "Cambio hecho");
    try {
      const v = await api.get<Venta>(`/ventas/${par.ventaId}`);
      setVentas((prev) => (prev ?? []).map((x) => (x.id === v.id ? v : x)));
    } catch {
      // El feed la trae al volver a la pestaña
    }
  }

  function abrirCancelar(v: Venta) {
    setCancelando(v);
    setMotivo("");
    setErrorCancelar(null);
  }

  async function confirmarCancelacion() {
    if (!cancelando) return;
    setEnviando(true);
    setErrorCancelar(null);
    try {
      const v = await api.post<Venta>(`/ventas/${cancelando.id}/cancelar`, { motivo });
      setVentas((prev) => (prev ?? []).map((x) => (x.id === v.id ? v : x)));
      setCancelando(null);
      mostrar("Venta cancelada; los pares regresaron a su dueño");
    } catch (err) {
      setErrorCancelar(mensajeError(err, "No se pudo cancelar la venta"));
      // 409: el otro socio ya la canceló. Se trae como quedó para que la tarjeta no siga viéndose activa.
      if (err instanceof ApiError && err.status === 409) {
        const id = cancelando.id;
        api.get<Venta>(`/ventas/${id}`).then(
          (v) => setVentas((prev) => (prev ?? []).map((x) => (x.id === v.id ? v : x))),
          () => undefined
        );
      }
    } finally {
      setEnviando(false);
    }
  }

  const resumen = ventas && hoy ? resumenDelDia(ventas, hoy) : null;

  return (
    <AppShell title="Ventas" subtitle="En vivo: se actualiza cada 3 segundos">
      <Toast toast={toast} onCerrar={cerrar} />
      <div className="mx-auto max-w-3xl space-y-4">
        <select
          value={ubicacionId}
          onChange={(e) => cambiarUbicacion(e.target.value)}
          aria-label="Lugar"
          className="campo w-auto min-w-48"
        >
          <option value="">Todos los lugares</option>
          {(ubicaciones.datos ?? []).map((u) => (
            <option key={u.id} value={u.id}>
              {u.nombre}
            </option>
          ))}
        </select>
        {resumen && (
          <section className="grid grid-cols-2 gap-3" aria-label="Resumen de hoy">
            {(["NEGRO", "VERDE"] as ClaveSocio[]).map((clave) => {
              const t = resumen[clave];
              return (
                <div key={clave} className="tarjeta p-3">
                  <div className="flex items-center justify-between">
                    <InsigniaSocio clave={clave} />
                    <span className="cifra text-xs text-brand-muted">
                      {t.pares} {t.pares === 1 ? "par" : "pares"} hoy
                    </span>
                  </div>
                  <p className="cifra mt-2 text-xl font-bold">{formatMXN(t.neto / 100)}</p>
                  <p className="cifra text-xs text-brand-muted">
                    Bruto {formatMXN(t.bruto / 100)} · Comisión {formatMXN(t.comision / 100)}
                  </p>
                </div>
              );
            })}
          </section>
        )}

        <AlertaError mensaje={error} />

        {ventas === null ? (
          <Cargando filas={3} />
        ) : ventas.length === 0 ? (
          <Vacio titulo="Todavía no hay ventas" texto="Aquí aparece cada venta segundos después de registrarse." />
        ) : (
          ventas.map((v) => (
            <TicketVenta
              key={v.id}
              venta={v}
              nueva={nuevas.has(v.id)}
              onCancelar={abrirCancelar}
              onCambiar={setCambiando}
            />
          ))
        )}
      </div>

      <Modal abierto={cambiando !== null} onCerrar={() => setCambiando(null)} titulo="Cambiar un par en el Local" ancho="max-w-lg">
        {cambiando && (
          <FormCambio par={cambiando} eventoId={null} onHecho={(r) => cambioHecho(cambiando, r.diferencia)} />
        )}
      </Modal>

      <Modal abierto={cancelando !== null} onCerrar={() => setCancelando(null)} titulo="Cancelar venta">
        {cancelando && (
          <div className="space-y-4">
            <p className="text-sm text-brand-muted">
              Venta de {formatMXN(cancelando.total)} ({cancelando.renglones.length}{" "}
              {cancelando.renglones.length === 1 ? "par" : "pares"}). Se cancela el ticket completo y cada par regresa a
              su dueño. No se puede deshacer.
            </p>
            <Campo etiqueta="Motivo">
              <input
                value={motivo}
                onChange={(e) => setMotivo(e.target.value)}
                placeholder="Ej. el cliente se arrepintió"
                className="campo"
                maxLength={200}
                autoFocus
              />
            </Campo>
            <AlertaError mensaje={errorCancelar} />
            <div className="flex gap-2.5">
              <button type="button" className="btn btn-neutro flex-1" onClick={() => setCancelando(null)}>
                Volver
              </button>
              <button
                type="button"
                className="btn btn-peligro-fuerte flex-1"
                disabled={motivo.trim().length < 3 || enviando}
                onClick={confirmarCancelacion}
              >
                {enviando ? "Cancelando…" : "Cancelar venta"}
              </button>
            </div>
          </div>
        )}
      </Modal>
    </AppShell>
  );
}
