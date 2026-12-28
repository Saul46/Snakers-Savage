"use client";

import { useState } from "react";
import { ArrowLeftRight, Footprints, MapPin, Receipt, Trash2, Wallet, X } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { BuscadorModelo } from "@/components/BuscadorModelo";
import { FormCambio, VentasParaCambio, type ParCambiable } from "@/components/CambioPar";
import { FotoModelo } from "@/components/FotoModelo";
import { SelectorPago } from "@/components/SelectorPago";
import { AlertaError, BarraAccion, Campo, Cargando, Modal, TituloSeccion, Toast, Vacio } from "@/components/ui";
import { useAuth } from "@/context/AuthContext";
import { ApiError, api, conQuery, mensajeError } from "@/lib/api";
import { centavos, estimarComision } from "@/lib/cobro";
import { TALLAS, etiquetaTalla } from "@/lib/constants";
import { fechaCorta } from "@/lib/fechas";
import { formatMXN } from "@/lib/format";
import { useApi, useToast } from "@/lib/hooks";
import type {
  ConfigCobro,
  Disponibles,
  Evento,
  LugarVenta,
  MetodoPago,
  ModalidadTarjeta,
  Modelo,
  VentaIn,
  VentaVendedor,
} from "@/lib/types";

/** Un par del ticket. La clave solo sirve para que React distinga dos pares iguales. */
interface Par {
  clave: number;
  modelo: Modelo;
  talla: string;
  precio: string;
}

let siguienteClave = 1;

const DINERO = /^\d{1,8}(\.\d{1,2})?$/;
const precioValido = (s: string) => DINERO.test(s.trim()) && Number(s) > 0;

export default function VenderPage() {
  const { user, esSocio } = useAuth();
  const { toast, mostrar, cerrar } = useToast();
  // Cambio de un par: "lista" = eligiendo la venta; un par = eligiendo qué se lleva el cliente
  const [cambio, setCambio] = useState<"lista" | ParCambiable | null>(null);
  const [modelo, setModelo] = useState<Modelo | null>(null);
  const [ticket, setTicket] = useState<Par[]>([]);
  const [metodo, setMetodo] = useState<MetodoPago>("EFECTIVO");
  const [modalidad, setModalidad] = useState<ModalidadTarjeta>("regular");
  const [conPromo, setConPromo] = useState(false);
  const [promo, setPromo] = useState("");
  const [enviando, setEnviando] = useState(false);
  const [error, setError] = useState<string | null>(null);
  // Solo el socio elige: "" = el Local; si no, el id de un evento abierto
  const [eventoElegido, setEventoElegido] = useState("");

  const eventoId = esSocio && eventoElegido ? Number(eventoElegido) : null;
  const abiertos = useApi<Evento[]>(esSocio ? "/eventos?estado=ABIERTO" : null);
  const lugarVenta = useApi<LugarVenta>(user ? conQuery("/ventas/lugar", { evento_id: eventoId }) : null);
  const lugarDatos = lugarVenta.datos;
  const lugar = lugarDatos ? (lugarDatos.evento?.nombre ?? lugarDatos.ubicacion.nombre) : "";
  const precioBase = (m: Modelo) => lugarDatos?.evento?.precio ?? m.precio_local;
  const disponibles = useApi<Disponibles>(
    modelo && lugarDatos ? conQuery("/ventas/disponibles", { modelo_id: modelo.id, evento_id: eventoId }) : null
  );
  const cobro = useApi<ConfigCobro>(esSocio ? "/config/cobro" : null);

  const enTicket = (talla: string) => ticket.filter((p) => p.modelo.id === modelo?.id && p.talla === talla).length;
  // Con promoción los precios por par no se usan (y sus campos se bloquean): no deben frenar el cobro
  const preciosOk = conPromo || ticket.every((p) => precioValido(p.precio));
  const promoOk = !conPromo || precioValido(promo);
  const totalCentavos = conPromo
    ? precioValido(promo) ? centavos(promo) : 0
    : ticket.reduce((s, p) => s + (precioValido(p.precio) ? centavos(p.precio) : 0), 0);
  const comision =
    esSocio && metodo === "TARJETA" && cobro.datos && totalCentavos > 0
      ? estimarComision(totalCentavos, modalidad, cobro.datos)
      : null;
  const puedeCobrar = ticket.length > 0 && preciosOk && promoOk && !enviando;

  function agregar(talla: string) {
    if (!modelo) return;
    setTicket((t) => [...t, { clave: siguienteClave++, modelo, talla, precio: Number(precioBase(modelo)).toFixed(2) }]);
    setError(null);
  }

  function cambiarPrecio(clave: number, precio: string) {
    setTicket((t) => t.map((p) => (p.clave === clave ? { ...p, precio } : p)));
  }

  async function cobrar() {
    if (!puedeCobrar) return;
    setEnviando(true);
    setError(null);
    const cuerpo: VentaIn = {
      evento_id: eventoId,
      metodo_pago: metodo,
      modalidad_tarjeta: metodo === "TARJETA" ? modalidad : null,
      total_promocion: conPromo ? promo.trim() : null,
      renglones: ticket.map((p) => ({
        modelo_id: p.modelo.id,
        talla: p.talla,
        precio: precioValido(p.precio) ? p.precio.trim() : null,
      })),
    };
    try {
      const venta = await api.post<VentaVendedor>("/ventas", cuerpo);
      mostrar(`Venta registrada · ${formatMXN(venta.total)}`);
      setTicket([]);
      setConPromo(false);
      setPromo("");
      disponibles.recargar();
    } catch (err) {
      // 409: alguien vendió ese par mientras tanto. El ticket se queda para corregirlo.
      setError(mensajeError(err, "No se pudo registrar la venta"));
      if (err instanceof ApiError && err.status === 409) disponibles.recargar();
    } finally {
      setEnviando(false);
    }
  }

  function cambiarLugar(valor: string) {
    // Otro lugar tiene otros pares y otro precio: el ticket empieza de nuevo
    setEventoElegido(valor);
    setTicket([]);
    setModelo(null);
    setError(null);
  }

  const eligeLugar = esSocio && (abiertos.datos ?? []).length > 0;
  const agotadas = TALLAS.filter((t) => (disponibles.datos?.[t] ?? 0) <= 0);
  const sinTicket = ticket.length === 0;
  const subtitulo = lugar ? `Vendiendo en: ${lugar}` : "";

  // El vendedor de tianguis sin evento abierto (409) no tiene dónde vender
  if (!esSocio && lugarVenta.error && !lugarDatos) {
    return (
      <AppShell title="Vender" subtitle={user?.ubicacion?.nombre} subtitleMovil={user?.ubicacion?.nombre}>
        <Vacio titulo={lugarVenta.error} texto="Pide a un socio que abra el evento de hoy." />
      </AppShell>
    );
  }

  const botonCambio = (
    <button type="button" className="btn btn-suave btn-chico" onClick={() => setCambio("lista")}>
      <ArrowLeftRight className="h-4 w-4" /> Cambio
    </button>
  );

  return (
    <AppShell title="Vender" subtitle={subtitulo} subtitleMovil={eligeLugar ? undefined : subtitulo} acciones={botonCambio}>
      <Toast toast={toast} onCerrar={cerrar} />
      <Modal
        abierto={cambio !== null}
        onCerrar={() => setCambio(null)}
        titulo={cambio === "lista" ? "¿Qué par regresa el cliente?" : `Cambio en ${lugar}`}
        ancho="max-w-lg"
      >
        {cambio === "lista" && <VentasParaCambio onElegir={setCambio} />}
        {cambio !== null && cambio !== "lista" && (
          <FormCambio
            par={cambio}
            eventoId={eventoId}
            onHecho={(r) => {
              setCambio(null);
              disponibles.recargar();
              mostrar(Number(r.diferencia) > 0 ? `Cambio hecho · cobra ${formatMXN(r.diferencia)} de diferencia` : "Cambio hecho");
            }}
          />
        )}
      </Modal>
      {/* En celular todo va en una columna (los `contents` dejan que la barra de cobro siga a la vista desde el buscador);
          en escritorio, el ticket y el cobro van a la derecha. */}
      <div className="flex flex-col gap-4 pb-4 lg:grid lg:grid-cols-[minmax(0,1fr)_24rem] lg:items-start lg:gap-6">
        <div className="contents lg:block lg:space-y-4">
        {eligeLugar && (
          <Campo etiqueta="Lugar de venta" className="max-md:[&>.etiqueta]:sr-only">
            <select value={eventoElegido} onChange={(e) => cambiarLugar(e.target.value)} className="campo">
              <option value="">Local</option>
              {(abiertos.datos ?? []).map((ev) => (
                <option key={ev.id} value={ev.id}>
                  {ev.tianguis.nombre} · {fechaCorta(ev.fecha)} · {formatMXN(ev.precio)}
                </option>
              ))}
            </select>
          </Campo>
        )}
        <AlertaError mensaje={lugarVenta.error} />
          <section className="tarjeta space-y-4 p-4 sm:p-5">
            <TituloSeccion icono={Footprints} className="max-md:hidden">¿Qué se lleva?</TituloSeccion>
            <BuscadorModelo
              onElegir={setModelo}
              placeholder="Buscar modelo para vender"
              ruta="/ventas/modelos"
              parametros={{ evento_id: eventoId }}
              precio={precioBase}
              sinResultados={`No hay pares en ${lugar} que coincidan con`}
            />
            {modelo && (
              <div>
                <div className="flex items-center gap-3">
                  <FotoModelo modelo={modelo} className="h-16 w-16 shrink-0 rounded-xl" />
                  <div className="min-w-0 flex-1">
                    <p className="truncate font-display text-lg font-extrabold text-brand-dark">
                      {modelo.marca} {modelo.nombre}
                    </p>
                    <p className="cifra font-bold text-brand-primary">{formatMXN(precioBase(modelo))}</p>
                  </div>
                  <button type="button" className="btn btn-neutro btn-chico" onClick={() => setModelo(null)} aria-label="Quitar modelo">
                    <X className="h-4 w-4" />
                  </button>
                </div>
                <p className="etiqueta mt-4">Toca la talla para agregar un par</p>
                {disponibles.cargando && !disponibles.datos ? (
                  <Cargando filas={1} />
                ) : (
                  <div className="grid grid-cols-5 gap-1.5 max-md:grid-cols-4 max-md:gap-2 sm:gap-2">
                    {TALLAS.map((t) => {
                      const llevas = enTicket(t);
                      const quedan = Math.max((disponibles.datos?.[t] ?? 0) - llevas, 0);
                      return (
                        // Cada talla es como la etiqueta de una caja: el número grande y debajo cuántos pares quedan
                        <button
                          key={t}
                          type="button"
                          disabled={quedan <= 0}
                          onClick={() => agregar(t)}
                          aria-label={`${etiquetaTalla(t)}: ${quedan} disponibles${llevas ? `, ${llevas} en el ticket` : ""}`}
                          className={`relative flex min-h-[4.25rem] flex-col items-start justify-between rounded-xl border-2 px-1.5 pt-1.5 pb-2 active:scale-[0.97] text-left transition ${
                            llevas
                              ? "border-brand-primary bg-brand-primary-suave"
                              : "border-brand-border bg-brand-surface enabled:hover:border-brand-primary"
                          } disabled:border-dashed disabled:bg-brand-raised max-md:min-h-16 max-md:px-2.5 ${
                            quedan || llevas ? "" : "max-md:hidden"
                          }`}
                        >
                          <span className={`cifra font-display text-2xl leading-none font-extrabold ${quedan ? "" : "text-brand-muted/60"}`}>
                            {t}
                          </span>
                          <span className={`cifra text-[11px] whitespace-nowrap ${quedan ? "text-brand-muted" : "text-brand-muted/70"}`}>
                            {quedan ? `${quedan} ${quedan === 1 ? "par" : "pares"}` : "Agotada"}
                          </span>
                          {llevas > 0 && (
                            <span className="cifra absolute top-1 right-1 grid h-5 min-w-5 place-items-center rounded-full bg-brand-accent px-1.5 text-[11px] font-bold text-brand-dark">
                              {llevas}
                            </span>
                          )}
                        </button>
                      );
                    })}
                  </div>
                )}
                {disponibles.datos && agotadas.length > 0 && (
                  <p className="cifra mt-3 text-xs text-brand-muted md:hidden">
                    {agotadas.length === TALLAS.length ? "No queda ninguna talla aquí." : `Agotadas: ${agotadas.join(", ")}`}
                  </p>
                )}
                <AlertaError mensaje={disponibles.error} className="mt-2" />
              </div>
            )}
          </section>
          {!modelo && sinTicket && (
            <div className="md:hidden">
              <Vacio titulo="¿Qué se lleva?" texto="Busca el modelo y toca la talla. El ticket y el cobro aparecen aquí." />
            </div>
          )}
        </div>
        <div className="contents lg:block lg:space-y-4">
          <section className={`tarjeta p-4 sm:p-5 ${sinTicket ? "max-md:hidden" : ""}`}>
            <TituloSeccion icono={Receipt}>Ticket</TituloSeccion>
            {ticket.length === 0 ? (
              <p className="mt-3 rounded-xl bg-brand-bg p-3.5 text-sm text-brand-muted">Busca un modelo y toca una talla para agregarlo.</p>
            ) : (
              <ul className="mt-3 divide-y divide-brand-border">
                {ticket.map((p) => (
                  <li key={p.clave} className="flex items-center gap-3 py-2">
                    <FotoModelo modelo={p.modelo} className="h-11 w-11 shrink-0 rounded-lg max-md:hidden" />
                    <div className="min-w-0 flex-1">
                      <p className="line-clamp-2 text-sm leading-tight font-bold">
                        {p.modelo.marca} {p.modelo.nombre}
                      </p>
                      <p className="text-xs text-brand-muted">{etiquetaTalla(p.talla)}</p>
                    </div>
                    <input
                      inputMode="decimal"
                      value={p.precio}
                      onChange={(e) => cambiarPrecio(p.clave, e.target.value)}
                      aria-label={`Precio de ${p.modelo.nombre}, ${etiquetaTalla(p.talla)}`}
                      aria-invalid={!precioValido(p.precio)}
                      disabled={conPromo}
                      className={`campo cifra !w-24 text-right sm:!w-28 ${precioValido(p.precio) ? "" : "border-peligro"}`}
                    />
                    <button
                      type="button"
                      className="btn btn-neutro btn-chico"
                      onClick={() => setTicket((t) => t.filter((x) => x.clave !== p.clave))}
                      aria-label={`Quitar ${p.modelo.nombre}, ${etiquetaTalla(p.talla)}`}
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section className={`tarjeta space-y-4 p-4 sm:p-5 ${sinTicket ? "max-md:hidden" : ""}`}>
            <TituloSeccion icono={Wallet}>¿Cómo paga?</TituloSeccion>
            <SelectorPago
              metodo={metodo}
              modalidad={modalidad}
              onMetodo={setMetodo}
              onModalidad={setModalidad}
              etiqueta="Forma de pago"
            />
            <label className="flex items-center gap-3 text-sm font-bold">
              <input
                type="checkbox"
                checked={conPromo}
                onChange={(e) => setConPromo(e.target.checked)}
                className="h-5 w-5 accent-brand-primary"
              />
              Precio de promoción
            </label>
            {conPromo && (
              <Campo etiqueta="Total del ticket" ayuda="Se reparte por partes iguales entre los pares.">
                <input
                  inputMode="decimal"
                  value={promo}
                  onChange={(e) => setPromo(e.target.value)}
                  placeholder="1000"
                  aria-invalid={!promoOk}
                  className="campo cifra"
                />
              </Campo>
            )}
          </section>

          <AlertaError mensaje={error} />

          <BarraAccion
            className={sinTicket ? "max-md:hidden" : ""}
            principal={formatMXN(totalCentavos / 100)}
            secundario={
              <>
                {ticket.length} {ticket.length === 1 ? "par" : "pares"}
                {comision !== null ? (
                  ` · comisión estimada ${formatMXN(comision / 100)}`
                ) : (
                  <span className="ml-2 inline-flex items-center gap-1">
                    <MapPin className="h-3 w-3" /> {lugar}
                  </span>
                )}
              </>
            }
          >
            <button type="button" className="btn btn-acento !min-h-12 !px-6" disabled={!puedeCobrar} onClick={cobrar}>
              {enviando ? "Cobrando…" : "Cobrar"}
            </button>
          </BarraAccion>
        </div>
      </div>
    </AppShell>
  );
}
