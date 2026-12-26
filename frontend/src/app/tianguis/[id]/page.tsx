"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { ArrowLeft, Pencil, X } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { BuscadorModelo } from "@/components/BuscadorModelo";
import { FotoModelo } from "@/components/FotoModelo";
import { TablaInventario } from "@/components/TablaInventario";
import {
  AlertaError,
  Campo,
  Cargando,
  Insignia,
  InsigniaSocio,
  Modal,
  Segmentado,
  Toast,
  useConfirmar,
  Vacio,
} from "@/components/ui";
import { api, mensajeError } from "@/lib/api";
import { TALLAS } from "@/lib/constants";
import { fechaCorta } from "@/lib/fechas";
import { formatMXN, NOMBRE_SOCIO } from "@/lib/format";
import { useApi, useToast } from "@/lib/hooks";
import type {
  CierreEvento,
  ClaveSocio,
  Evento,
  FilaInventario,
  Modelo,
  RenglonTraspaso,
  ResumenEvento,
  ResumenEventoSocio,
  Ubicacion,
} from "@/lib/types";

type Pestana = "armar" | "inventario";
const SOCIOS: ClaveSocio[] = ["NEGRO", "VERDE"];
type Captura = Record<string, { NEGRO: number; VERDE: number }>; // llave "modelo|talla"

const llave = (modeloId: number, talla: string) => `${modeloId}|${talla}`;

function TarjetaSocio({ clave, s, abierto }: { clave: ClaveSocio; s: ResumenEventoSocio; abierto: boolean }) {
  const filas: [string, number][] = [
    ["Llevados", s.llevados],
    ["Vendidos", s.vendidos],
    abierto ? ["En el evento", s.en_evento] : ["Regresados", s.regresados],
  ];
  return (
    <div className="tarjeta p-4">
      <InsigniaSocio clave={clave} />
      <dl className="cifra mt-3 grid grid-cols-3 gap-2 text-sm">
        {filas.map(([t, v]) => (
          <div key={t}>
            <dt className="text-xs text-brand-muted">{t}</dt>
            <dd className="text-lg font-bold">{v}</dd>
          </div>
        ))}
      </dl>
      {(s.entraron_por_cambio > 0 || s.salieron_por_cambio > 0) && (
        <p className="cifra mt-2 text-xs text-brand-muted">
          Cambios en el evento: entraron {s.entraron_por_cambio}, salieron {s.salieron_por_cambio}
        </p>
      )}
      <dl className="cifra mt-3 grid grid-cols-3 gap-2 border-t border-brand-border pt-3 text-sm">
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

function Cantidad({
  valor,
  maximo,
  onCambiar,
  etiqueta,
}: {
  valor: number;
  maximo: number;
  onCambiar: (n: number) => void;
  etiqueta: string;
}) {
  return (
    <input
      type="number"
      inputMode="numeric"
      min={0}
      max={maximo}
      value={valor === 0 ? "" : valor}
      placeholder="0"
      disabled={maximo === 0}
      onChange={(e) => onCambiar(Math.min(maximo, Math.max(0, Math.floor(Number(e.target.value) || 0))))}
      aria-label={etiqueta}
      className="cifra h-10 w-14 rounded-xl border border-brand-border bg-brand-bg text-center font-bold outline-none focus:border-brand-primary disabled:opacity-30"
    />
  );
}

/** Pasar pares del Local al evento: varios modelos en un solo traspaso. */
function Armar({ evento, onListo }: { evento: Evento; onListo: (pares: number) => void }) {
  const ubicaciones = useApi<Ubicacion[]>("/ubicaciones");
  const local = ubicaciones.datos?.find((u) => u.tipo === "LOCAL");
  const inventarioLocal = useApi<FilaInventario[]>(local ? `/inventario?ubicacion_id=${local.id}` : null);
  const [modelos, setModelos] = useState<Modelo[]>([]);
  const [captura, setCaptura] = useState<Captura>({});
  const [error, setError] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);

  const enLocal = (modeloId: number) => inventarioLocal.datos?.find((f) => f.modelo.id === modeloId);
  const renglones: RenglonTraspaso[] = Object.entries(captura)
    .map(([k, v]) => {
      const [modelo, talla] = k.split("|");
      return { modelo_id: Number(modelo), talla, negro: v.NEGRO, verde: v.VERDE };
    })
    .filter((r) => r.negro + r.verde > 0);
  const total = renglones.reduce((a, r) => a + r.negro + r.verde, 0);

  const poner = (modeloId: number, talla: string, socio: ClaveSocio, n: number) =>
    setCaptura((c) => {
      const actual = c[llave(modeloId, talla)] ?? { NEGRO: 0, VERDE: 0 };
      return { ...c, [llave(modeloId, talla)]: { ...actual, [socio]: n } };
    });

  const quitar = (modeloId: number) => {
    setModelos((ms) => ms.filter((m) => m.id !== modeloId));
    setCaptura((c) => Object.fromEntries(Object.entries(c).filter(([k]) => !k.startsWith(`${modeloId}|`))));
  };

  const enviar = async () => {
    setError(null);
    setEnviando(true);
    try {
      await api.post(`/eventos/${evento.id}/traspasos`, { renglones });
      setModelos([]);
      setCaptura({});
      inventarioLocal.recargar();
      onListo(total);
    } catch (err) {
      setError(mensajeError(err, "No se pudieron pasar los pares"));
    } finally {
      setEnviando(false);
    }
  };

  return (
    <div className="space-y-4">
      <BuscadorModelo
        onElegir={(m) => setModelos((ms) => [...ms, m])}
        excluir={modelos.map((m) => m.id)}
        placeholder="Buscar modelo para llevar"
      />
      <AlertaError mensaje={inventarioLocal.error ?? ubicaciones.error} />
      {modelos.length === 0 ? (
        <Vacio titulo="Elige qué llevar" texto="Busca un modelo y anota cuántos pares de Negro y de Verde pasan, por talla." />
      ) : (
        <ul className="grid gap-3">
          {modelos.map((m) => {
            const fila = enLocal(m.id);
            const tallas = TALLAS.filter((t) => (fila?.celdas[t]?.NEGRO ?? 0) + (fila?.celdas[t]?.VERDE ?? 0) > 0);
            return (
              <li key={m.id} className="tarjeta p-3.5">
                <div className="flex items-center gap-3">
                  <FotoModelo modelo={m} className="h-12 w-12 shrink-0 rounded-xl" />
                  <div className="min-w-0 flex-1">
                    <p className="text-xs font-medium text-brand-muted">{m.marca}</p>
                    <p className="truncate font-bold">{m.nombre}</p>
                  </div>
                  <button
                    type="button"
                    onClick={() => quitar(m.id)}
                    aria-label={`Quitar ${m.marca} ${m.nombre}`}
                    className="rounded-xl p-2 text-brand-muted hover:bg-brand-raised hover:text-brand-text"
                  >
                    <X className="h-4 w-4" />
                  </button>
                </div>
                {inventarioLocal.cargando && !inventarioLocal.datos ? (
                  <Cargando filas={1} />
                ) : tallas.length === 0 ? (
                  <p className="mt-3 text-sm text-brand-muted">No hay pares de este modelo en el Local.</p>
                ) : (
                  <table className="mt-3 w-full text-sm">
                    <thead>
                      <tr className="text-xs text-brand-muted">
                        <th className="py-1 text-left font-semibold">Talla</th>
                        {SOCIOS.map((s) => (
                          <th key={s} className="py-1 text-center font-semibold">
                            <InsigniaSocio clave={s} />
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {tallas.map((t) => (
                        <tr key={t} className="border-t border-brand-border">
                          <th scope="row" className="py-2 text-left font-display text-base">
                            {t}
                          </th>
                          {SOCIOS.map((s) => {
                            const hay = fila?.celdas[t]?.[s] ?? 0;
                            return (
                              <td key={s} className="py-2">
                                <div className="flex items-center justify-center gap-2">
                                  <Cantidad
                                    valor={captura[llave(m.id, t)]?.[s] ?? 0}
                                    maximo={hay}
                                    onCambiar={(n) => poner(m.id, t, s, n)}
                                    etiqueta={`Talla ${t} de ${NOMBRE_SOCIO[s]}`}
                                  />
                                  <span className="cifra w-10 text-xs text-brand-muted">de {hay}</span>
                                </div>
                              </td>
                            );
                          })}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}
              </li>
            );
          })}
        </ul>
      )}
      <AlertaError mensaje={error} />
      <button type="button" onClick={enviar} disabled={total === 0 || enviando} className="btn btn-primario w-full">
        {enviando
          ? "Pasando…"
          : total === 0
            ? "Pasar pares al evento"
            : `Pasar ${total} ${total === 1 ? "par" : "pares"} al evento`}
      </button>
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

  const r = resumen.datos;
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
      texto: `Regresan al Local ${negro} de Negro y ${verde} de Verde. Después ya no se puede vender ni pasar pares a este evento.`,
      confirmar: "Cerrar evento",
      peligro: true,
    });
    if (!ok) return;
    setError(null);
    setCerrando(true);
    try {
      const c = await api.post<CierreEvento>(`/eventos/${evento.id}/cerrar`);
      mostrar(`Evento cerrado: regresaron ${c.regresados.NEGRO} de Negro y ${c.regresados.VERDE} de Verde`);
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
          <div className="tarjeta mb-4 flex flex-wrap items-center gap-3 p-4">
            <Insignia tono={abierto ? "exito" : "apagado"}>{abierto ? "Abierto" : "Cerrado"}</Insignia>
            <span className="cifra font-bold">{formatMXN(evento.precio)} por par</span>
            {abierto && (
              <button
                type="button"
                onClick={() => setEditandoPrecio(true)}
                aria-label="Cambiar precio"
                className="rounded-xl p-2 text-brand-muted hover:bg-brand-raised hover:text-brand-text"
              >
                <Pencil className="h-4 w-4" />
              </button>
            )}
            <span className="cifra ml-auto text-sm text-brand-muted">
              {r.tickets} {r.tickets === 1 ? "venta" : "ventas"} · {formatMXN(r.total)}
            </span>
            {evento.nota && <p className="w-full text-sm text-brand-muted">{evento.nota}</p>}
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            {SOCIOS.map((c) => (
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
                mostrar(`${n} ${n === 1 ? "par pasó" : "pares pasaron"} al evento`);
                recargar();
              }}
            />
          ) : (
            <>
              <AlertaError mensaje={inventario.error} className="mb-3" />
              {inventario.cargando && !inventario.datos ? (
                <Cargando filas={2} />
              ) : (inventario.datos ?? []).length === 0 ? (
                <Vacio
                  titulo={abierto ? "El evento está vacío" : "Sin pares en el evento"}
                  texto={abierto ? "Pasa pares desde el Local en Armar." : "Lo que sobró ya regresó al Local."}
                />
              ) : (
                <TablaInventario filas={inventario.datos ?? []} socio="AMBOS" />
              )}
            </>
          )}

          {abierto && (
            <div className="mt-10 border-t border-brand-border pt-6">
              <button type="button" onClick={cerrarEvento} disabled={cerrando} className="btn btn-peligro w-full sm:w-auto">
                {cerrando ? "Cerrando…" : "Cerrar evento y regresar lo que sobró"}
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
