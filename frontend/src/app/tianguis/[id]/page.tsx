"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { ArrowLeft, Pencil, Tent } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { BuscadorModelo } from "@/components/BuscadorModelo";
import { conTalla, renglonesDe, sumarTodo, TarjetaModelo, type ModeloConPares } from "@/components/CapturaPares";
import { FiltroDueno, useDueno } from "@/components/FiltroDueno";
import { TablaInventario } from "@/components/TablaInventario";
import {
  AlertaError,
  BarraAccion,
  Campo,
  Cargando,
  Heroe,
  Insignia,
  InsigniaSocio,
  Modal,
  Segmentado,
  Toast,
  useConfirmar,
  Vacio,
} from "@/components/ui";
import { api, mensajeError } from "@/lib/api";
import { fechaCorta } from "@/lib/fechas";
import { formatMXN } from "@/lib/format";
import { useApi, useToast } from "@/lib/hooks";
import type {
  CierreEvento,
  ClaveSocio,
  Evento,
  FilaInventario,
  ResumenEvento,
  ResumenEventoSocio,
} from "@/lib/types";

type Pestana = "armar" | "inventario";

function TarjetaSocio({ clave, s, abierto }: { clave: ClaveSocio; s: ResumenEventoSocio; abierto: boolean }) {
  const filas: [string, number][] = [
    ["Llevados", s.llevados],
    ["Vendidos", s.vendidos],
    abierto ? ["En el evento", s.en_evento] : ["Al Local", s.regresados],
  ];
  return (
    <div className="tarjeta p-4 max-md:p-3.5">
      <InsigniaSocio clave={clave} />
      <dl className="cifra mt-3 grid grid-cols-3 gap-2 text-sm max-md:grid-cols-1 max-md:gap-0.5">
        {filas.map(([t, v]) => (
          <div key={t} className="max-md:flex max-md:items-baseline max-md:justify-between">
            <dt className="text-xs text-brand-muted">{t}</dt>
            <dd className="font-display text-2xl font-extrabold text-brand-dark max-md:text-lg max-md:leading-snug">{v}</dd>
          </div>
        ))}
      </dl>
      {(s.entraron_por_cambio > 0 || s.salieron_por_cambio > 0) && (
        <p className="cifra mt-2 text-xs text-brand-muted">
          Cambios en el evento: entraron {s.entraron_por_cambio}, salieron {s.salieron_por_cambio}
        </p>
      )}
      <dl className="cifra mt-3 grid grid-cols-3 gap-2 border-t border-brand-border pt-3 text-sm max-md:mt-2 max-md:grid-cols-1 max-md:gap-0.5 max-md:pt-2 max-md:text-xs max-md:[&>div]:flex max-md:[&>div]:items-baseline max-md:[&>div]:justify-between">
        <div>
          <dt className="text-xs text-brand-muted">Bruto</dt>
          <dd>{formatMXN(s.bruto)}</dd>
        </div>
        <div>
          <dt className="text-xs text-brand-muted">Comisión</dt>
          <dd>{formatMXN(s.comision)}</dd>
        </div>
        <div>
          <dt className="text-xs text-brand-muted">Neto</dt>
          <dd className="font-bold">{formatMXN(s.neto)}</dd>
        </div>
      </dl>
    </div>
  );
}

function FormPrecio({ evento, onListo }: { evento: Evento; onListo: () => void }) {
  const [precio, setPrecio] = useState(Number(evento.precio).toFixed(2));
  const [error, setError] = useState<string | null>(null);
  const [guardando, setGuardando] = useState(false);

  const guardar = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setGuardando(true);
    try {
      await api.put(`/eventos/${evento.id}`, { precio });
      onListo();
    } catch (err) {
      setError(mensajeError(err, "No se pudo cambiar el precio"));
    } finally {
      setGuardando(false);
    }
  };

  return (
    <form onSubmit={guardar} className="space-y-4">
      <Campo etiqueta="Precio por par" ayuda="Las ventas ya hechas conservan su precio.">
        <input
          required
          type="number"
          inputMode="decimal"
          min="0.01"
          step="0.01"
          value={precio}
          onChange={(e) => setPrecio(e.target.value)}
          className="campo cifra"
        />
      </Campo>
      <AlertaError mensaje={error} />
      <button type="submit" disabled={guardando} className="btn btn-primario w-full">
        {guardando ? "Guardando…" : "Guardar precio"}
      </button>
    </form>
  );
}

/** Agregar mercancía nueva al evento. No sale del Local: ahí solo entra lo que sobre al cerrar. */
function Armar({ evento, onListo }: { evento: Evento; onListo: (pares: number) => void }) {
  const [items, setItems] = useState<ModeloConPares[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);

  const totales = sumarTodo(items);
  const total = totales.negro + totales.verde;

  const enviar = async () => {
    setError(null);
    setEnviando(true);
    try {
      await api.post(`/eventos/${evento.id}/traspasos`, { renglones: renglonesDe(items) });
      setItems([]);
      onListo(total);
    } catch (err) {
      setError(mensajeError(err, "No se pudieron agregar los pares"));
    } finally {
      setEnviando(false);
    }
  };

  return (
    <div className="space-y-4">
      <BuscadorModelo
        onElegir={(m) => setItems((prev) => [...prev, { modelo: m, tallas: {} }])}
        excluir={items.map((it) => it.modelo.id)}
        placeholder="Buscar modelo para llevar"
      />
      {items.length === 0 ? (
        <Vacio
          titulo="Agrega lo que llevas"
          texto="Busca cada modelo y pon cuántos pares nuevos llevas por talla, de Negro y de Verde. No se descuentan del Local; al cerrar, lo que sobre entra ahí."
        />
      ) : (
        items.map((it) => (
          <TarjetaModelo
            key={it.modelo.id}
            item={it}
            onCambiar={(t, r) => setItems((prev) => conTalla(prev, it.modelo.id, t, r))}
            onQuitar={() => setItems((prev) => prev.filter((x) => x.modelo.id !== it.modelo.id))}
          />
        ))
      )}
      <AlertaError mensaje={error} />
      {items.length > 0 && (
        <BarraAccion
          principal={`${total} ${total === 1 ? "par" : "pares"}`}
          secundario={`Negro ${totales.negro} · Verde ${totales.verde}`}
        >
          <button type="button" onClick={enviar} disabled={total === 0 || enviando} className="btn btn-acento !min-h-12 !px-6">
            {enviando ? "Agregando…" : "Agregar"}
          </button>
        </BarraAccion>
      )}
    </div>
  );
}

export default function EventoPage() {
  const { id } = useParams<{ id: string }>();
  const resumen = useApi<ResumenEvento>(`/eventos/${id}/resumen`);
  const inventario = useApi<FilaInventario[]>(`/eventos/${id}/inventario`);
  const [pestana, setPestana] = useState<Pestana>("armar");
  const [editandoPrecio, setEditandoPrecio] = useState(false);
  const [cerrando, setCerrando] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const { confirmar, dialogo } = useConfirmar();
  const { toast, mostrar, cerrar } = useToast();

  const dueno = useDueno();
  const { propio, orden, vista: duenoVisto } = dueno;

  const r = resumen.datos;
  const mio = r && propio ? r.por_socio[propio] : null;
  // En el inventario del evento, solo los modelos con pares de quien se está viendo
  const filas = (inventario.datos ?? []).filter(
    (f) => duenoVisto === "AMBOS" || (duenoVisto === "NEGRO" ? f.total_negro : f.total_verde) > 0
  );
  const evento = r?.evento;
  const abierto = evento?.estado === "ABIERTO";
  const vista: Pestana = abierto ? pestana : "inventario";

  const recargar = () => {
    resumen.recargar();
    inventario.recargar();
  };

  const cerrarEvento = async () => {
    if (!r || !evento) return;
    const negro = r.por_socio.NEGRO.en_evento;
    const verde = r.por_socio.VERDE.en_evento;
    const ok = await confirmar({
      titulo: `¿Cerrar ${evento.tianguis.nombre}?`,
      texto: `Entran al inventario del Local ${negro} de Negro y ${verde} de Verde. Después ya no se puede vender ni agregar pares a este evento.`,
      confirmar: "Cerrar evento",
      peligro: true,
    });
    if (!ok) return;
    setError(null);
    setCerrando(true);
    try {
      const c = await api.post<CierreEvento>(`/eventos/${evento.id}/cerrar`);
      mostrar(`Evento cerrado: entraron al Local ${c.regresados.NEGRO} de Negro y ${c.regresados.VERDE} de Verde`);
      recargar();
    } catch (err) {
      setError(mensajeError(err, "No se pudo cerrar el evento"));
    } finally {
      setCerrando(false);
    }
  };

  return (
    <AppShell
      title={evento?.tianguis.nombre ?? "Evento"}
      subtitle={evento ? fechaCorta(evento.fecha) : undefined}
      subtitleMovil={evento ? fechaCorta(evento.fecha) : undefined}
      acciones={
        <Link href="/tianguis" className="btn btn-neutro btn-chico" aria-label="Volver a tianguis">
          <ArrowLeft className="h-4 w-4" /> <span className="hidden sm:inline">Tianguis</span>
        </Link>
      }
    >
      <AlertaError mensaje={resumen.error ?? error} className="mb-4" />
      {resumen.cargando && !r ? (
        <Cargando filas={3} />
      ) : r && evento ? (
        <>
          <div className="mb-4">
            <Heroe
              icono={Tent}
              etiqueta={
                <>
                  {mio ? "Tu neto en el evento" : "Vendido en el evento"}
                  <Insignia tono={abierto ? "aviso" : "apagado"}>{abierto ? "Abierto" : "Cerrado"}</Insignia>
                </>
              }
              valor={formatMXN(mio ? mio.neto : r.total)}
              accion={
                abierto && (
                  <button type="button" onClick={() => setEditandoPrecio(true)} className="btn btn-acento">
                    <Pencil className="h-4 w-4" /> Cambiar precio
                  </button>
                )
              }
            >
              {mio && (
                <span>
                  Vendiste <strong className="text-white">{mio.vendidos}</strong> {mio.vendidos === 1 ? "par" : "pares"}
                </span>
              )}
              <span>
                <strong className="text-white">{formatMXN(evento.precio)}</strong> por par
              </span>
              <span>
                {mio && `Entre los dos ${formatMXN(r.total)} · `}
                {r.tickets} {r.tickets === 1 ? "venta" : "ventas"}
              </span>
              {evento.nota && <span className="w-full">{evento.nota}</span>}
            </Heroe>
          </div>

          <div className="grid gap-3 max-md:grid-cols-2 max-md:gap-2.5 sm:grid-cols-2">
            {orden.map((c) => (
              <TarjetaSocio key={c} clave={c} s={r.por_socio[c]} abierto={abierto} />
            ))}
          </div>
          <p className="mt-2 mb-6 text-xs text-brand-muted">
            Los pares cuentan lo que salió del evento. Si un cliente cambió su par, el dinero es de quien vendió el
            par que se llevó.
          </p>

          {abierto && (
            <div className="mb-4">
              <Segmentado
                etiqueta="Vista"
                valor={vista}
                onCambiar={setPestana}
                opciones={[
                  { valor: "armar", texto: "Armar" },
                  { valor: "inventario", texto: `En el evento (${evento.pares_en_evento})` },
                ]}
              />
            </div>
          )}

          {vista === "armar" ? (
            <Armar
              evento={evento}
              onListo={(n) => {
                mostrar(`${n} ${n === 1 ? "par agregado" : "pares agregados"} al evento`);
                recargar();
              }}
            />
          ) : (
            <>
              <FiltroDueno {...dueno} className="mb-3" />
              <AlertaError mensaje={inventario.error} className="mb-3" />
              {inventario.cargando && !inventario.datos ? (
                <Cargando filas={2} />
              ) : (inventario.datos ?? []).length === 0 ? (
                <Vacio
                  titulo={abierto ? "El evento está vacío" : "Sin pares en el evento"}
                  texto={abierto ? "Agrega en Armar los pares que llevas." : "Lo que sobró ya entró al Local."}
                />
              ) : filas.length === 0 ? (
                <Vacio
                  titulo={duenoVisto === propio ? "No tienes pares en el evento" : "Sin pares de este socio"}
                  texto="En Los dos está todo lo que hay en el evento."
                />
              ) : (
                <TablaInventario filas={filas} socio={duenoVisto} />
              )}
            </>
          )}

          {abierto && (
            <div className="mt-10 border-t border-brand-border pt-6">
              <button type="button" onClick={cerrarEvento} disabled={cerrando} className="btn btn-peligro w-full sm:w-auto">
                {cerrando ? "Cerrando…" : "Cerrar evento y pasar lo que sobró al Local"}
              </button>
            </div>
          )}

          <Modal abierto={editandoPrecio} onCerrar={() => setEditandoPrecio(false)} titulo="Precio del evento">
            {editandoPrecio && (
              <FormPrecio
                evento={evento}
                onListo={() => {
                  setEditandoPrecio(false);
                  mostrar("Precio guardado");
                  recargar();
                }}
              />
            )}
          </Modal>
        </>
      ) : null}
      {dialogo}
      <Toast toast={toast} onCerrar={cerrar} />
    </AppShell>
  );
}
