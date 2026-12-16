"use client";

import { useState } from "react";
import { AppShell } from "@/components/AppShell";
import { AlertaError, Campo, Cargando, Insignia, Toast, useConfirmar, Vacio } from "@/components/ui";
import { useAuth } from "@/context/AuthContext";
import { api, conQuery, mensajeError } from "@/lib/api";
import { NOMBRE_METODO, formatFechaHora, formatMXN } from "@/lib/format";
import { useApi, useHoy, useToast } from "@/lib/hooks";
import type { Cierre, CorteDia, CorteMio, MetodoPago, TotalMetodo, Ubicacion, Usuario } from "@/lib/types";

const METODOS: MetodoPago[] = ["EFECTIVO", "TARJETA", "TRANSFERENCIA"];
const DINERO = /^\d{1,8}(\.\d{1,2})?$/;

/** Diferencia en pesos con su tono: 0 cuadra; otra cifra es faltante (−) o sobrante (+). */
function Diferencia({ valor }: { valor: string }) {
  const n = Number(valor);
  if (n === 0) return <Insignia tono="exito">Cuadra</Insignia>;
  return (
    <Insignia tono="peligro">
      {n < 0 ? "Faltan" : "Sobran"} {formatMXN(Math.abs(n))}
    </Insignia>
  );
}

function Metodos({ por_metodo }: { por_metodo: Record<MetodoPago, TotalMetodo> }) {
  return (
    <div className="grid gap-2 sm:grid-cols-3">
      {METODOS.map((m) => (
        <div key={m} className="flex items-baseline justify-between gap-2 rounded-xl bg-brand-raised px-3 py-2 sm:block sm:py-3">
          <p className="text-sm text-brand-muted sm:text-xs">
            {NOMBRE_METODO[m]}
            <span className="cifra sm:hidden">
              {" "}· {por_metodo[m].tickets} {por_metodo[m].tickets === 1 ? "ticket" : "tickets"}
            </span>
          </p>
          <p className="cifra font-bold sm:mt-1">{formatMXN(por_metodo[m].total)}</p>
          <p className="cifra hidden text-xs text-brand-muted sm:block">
            {por_metodo[m].tickets} {por_metodo[m].tickets === 1 ? "ticket" : "tickets"}
          </p>
        </div>
      ))}
    </div>
  );
}

function ResumenCierre({ cierre, despues }: { cierre: Cierre; despues: string }) {
  return (
    <div className="space-y-2 rounded-xl border border-white/10 p-3">
      <div className="flex items-center justify-between gap-2">
        <p className="text-sm font-bold">Caja cerrada</p>
        <span className="text-xs text-brand-muted">{formatFechaHora(cierre.creado_en)}</span>
      </div>
      <dl className="cifra grid grid-cols-3 gap-2 text-sm">
        <div>
          <dt className="text-xs text-brand-muted">Esperado</dt>
          <dd>{formatMXN(cierre.efectivo_esperado)}</dd>
        </div>
        <div>
          <dt className="text-xs text-brand-muted">Contado</dt>
          <dd>{formatMXN(cierre.efectivo_contado)}</dd>
        </div>
        <div>
          <dt className="text-xs text-brand-muted">Diferencia</dt>
          <dd>
            <Diferencia valor={cierre.diferencia} />
          </dd>
        </div>
      </dl>
      {cierre.nota && <p className="text-sm text-brand-muted">Nota: {cierre.nota}</p>}
      {Number(despues) !== 0 && (
        <p className="text-sm">
          {Number(despues) > 0 ? "Vendido en efectivo después del cierre: " : "Cancelado en efectivo después del cierre: "}
          <span className="cifra font-bold">{formatMXN(Math.abs(Number(despues)))}</span>
        </p>
      )}
    </div>
  );
}

function MiCaja() {
  const corte = useApi<CorteMio>("/cortes/hoy");
  const { confirmar, dialogo } = useConfirmar();
  const { toast, mostrar, cerrar } = useToast();
  const [contado, setContado] = useState("");
  const [nota, setNota] = useState("");
  const [guardando, setGuardando] = useState(false);
  const datos = corte.datos;
  const contadoOk = DINERO.test(contado.trim());

  async function cerrarCaja() {
    if (!datos || !contadoOk) return;
    const diferencia = Number(contado) - Number(datos.efectivo_esperado);
    const texto =
      diferencia === 0
        ? "El efectivo cuadra con lo vendido."
        : `${diferencia < 0 ? "Faltan" : "Sobran"} ${formatMXN(Math.abs(diferencia))} contra lo esperado (${formatMXN(datos.efectivo_esperado)}).`;
    const ok = await confirmar({ titulo: "¿Cerrar la caja de hoy?", texto: `${texto} Solo se cierra una vez al día.`, confirmar: "Cerrar caja" });
    if (!ok) return;
    setGuardando(true);
    try {
      await api.post("/cortes", { efectivo_contado: contado.trim(), nota: nota.trim() || null });
      mostrar("Caja cerrada");
      setContado("");
      setNota("");
    } catch (err) {
      mostrar(mensajeError(err, "No se pudo cerrar la caja"), "error");
    } finally {
      setGuardando(false);
      corte.recargar();
    }
  }

  return (
    <section className="tarjeta space-y-4 p-4" aria-label="Mi caja de hoy">
      <Toast toast={toast} onCerrar={cerrar} />
      {dialogo}
      <h2 className="font-display text-xl uppercase">Mi caja de hoy</h2>
      <AlertaError mensaje={corte.error} />
      {!datos ? (
        <Cargando filas={2} />
      ) : (
        <>
          <div className="flex items-end justify-between gap-3">
            <div>
              <p className="etiqueta mb-0">Efectivo esperado</p>
              <p className="cifra text-3xl font-bold">{formatMXN(datos.efectivo_esperado)}</p>
            </div>
            <p className="cifra text-right text-sm text-brand-muted">
              {datos.tickets} {datos.tickets === 1 ? "ticket" : "tickets"} · {datos.pares} {datos.pares === 1 ? "par" : "pares"}
              <br />
              Total {formatMXN(datos.total)}
            </p>
          </div>
          <Metodos por_metodo={datos.por_metodo} />
          {datos.canceladas.tickets > 0 && (
            <p className="text-xs text-brand-muted">
              Canceladas (no cuentan): {datos.canceladas.tickets} por {formatMXN(datos.canceladas.total)}
            </p>
          )}
          {datos.cierre ? (
            <ResumenCierre cierre={datos.cierre} despues={datos.vendido_despues_del_cierre} />
          ) : (
            <form
              className="space-y-3"
              onSubmit={(e) => {
                e.preventDefault();
                void cerrarCaja();
              }}
            >
              <Campo etiqueta="Efectivo contado" ayuda="Lo que hay en la caja, sin el fondo de cambio.">
                <input
                  className="campo cifra"
                  inputMode="decimal"
                  placeholder="0.00"
                  value={contado}
                  onChange={(e) => setContado(e.target.value)}
                  aria-invalid={contado !== "" && !contadoOk}
                />
              </Campo>
              <Campo etiqueta="Nota (opcional)">
                <input className="campo" maxLength={200} value={nota} onChange={(e) => setNota(e.target.value)} />
              </Campo>
              <button type="submit" className="btn btn-primario w-full" disabled={!contadoOk || guardando}>
                {guardando ? "Cerrando…" : "Cerrar caja"}
              </button>
            </form>
          )}
        </>
      )}
    </section>
  );
}

function CortesDelDia() {
  const hoy = useHoy();
  const [fechaElegida, setFecha] = useState<string | null>(null);
  const [ubicacionId, setUbicacionId] = useState("");
  const [usuarioId, setUsuarioId] = useState("");
  const fecha = fechaElegida ?? hoy;
  const ubicaciones = useApi<Ubicacion[]>("/ubicaciones");
  const usuarios = useApi<Usuario[]>("/auth/users");
  const dia = useApi<CorteDia>(
    fecha ? conQuery("/cortes/dia", { fecha, ubicacion_id: ubicacionId, usuario_id: usuarioId }) : null
  );
  const datos = dia.datos;

  return (
    <section className="tarjeta space-y-4 p-4" aria-label="Cortes del día">
      <h2 className="font-display text-xl uppercase">Cortes del día</h2>
      <div className="grid gap-2 sm:grid-cols-3">
        <input
          type="date"
          className="campo"
          value={fecha ?? ""}
          max={hoy ?? undefined}
          onChange={(e) => setFecha(e.target.value || null)}
          aria-label="Fecha"
        />
        <select className="campo" value={ubicacionId} onChange={(e) => setUbicacionId(e.target.value)} aria-label="Ubicación">
          <option value="">Todas las ubicaciones</option>
          {(ubicaciones.datos ?? []).map((u) => (
            <option key={u.id} value={u.id}>
              {u.nombre}
            </option>
          ))}
        </select>
        <select className="campo" value={usuarioId} onChange={(e) => setUsuarioId(e.target.value)} aria-label="Vendedor">
          <option value="">Todos los vendedores</option>
          {(usuarios.datos ?? []).map((u) => (
            <option key={u.id} value={u.id}>
              {u.nombre}
            </option>
          ))}
        </select>
      </div>
      <AlertaError mensaje={dia.error} />
      {!datos ? (
        <Cargando filas={2} />
      ) : datos.por_vendedor.length === 0 ? (
        <Vacio titulo="Sin ventas ni cierres" texto="No hay movimientos con estos filtros." />
      ) : (
        <>
          <ul className="space-y-3">
            {datos.por_vendedor.map((f) => (
              <li key={f.usuario.id} className="space-y-3 rounded-xl border border-white/10 p-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <p className="font-bold">{f.usuario.nombre}</p>
                    <p className="text-xs text-brand-muted">{f.ubicaciones.map((u) => u.nombre).join(" · ")}</p>
                  </div>
                  {f.cierre ? <Diferencia valor={f.cierre.diferencia} /> : <Insignia tono="apagado">Sin cerrar</Insignia>}
                </div>
                <Metodos por_metodo={f.por_metodo} />
                <p className="cifra text-sm text-brand-muted">
                  Total {formatMXN(f.total)} · comisión {formatMXN(f.comision)}
                  {f.canceladas.tickets > 0 && ` · ${f.canceladas.tickets} cancelada(s) por ${formatMXN(f.canceladas.total)}`}
                </p>
                {f.cierre && <ResumenCierre cierre={f.cierre} despues={f.vendido_despues_del_cierre} />}
              </li>
            ))}
          </ul>
          <div className="cifra flex flex-wrap justify-between gap-2 border-t border-white/10 pt-3 text-sm font-bold">
            <span>
              {datos.totales.tickets} {datos.totales.tickets === 1 ? "ticket" : "tickets"} · {datos.totales.pares}{" "}
              {datos.totales.pares === 1 ? "par" : "pares"}
            </span>
            <span>
              Total {formatMXN(datos.totales.total)} · comisión {formatMXN(datos.totales.comision)}
            </span>
          </div>
        </>
      )}
    </section>
  );
}

/** Corte de caja: cada quien cierra la suya; los socios además ven los cortes de cualquier día. */
export default function CortePage() {
  const { esSocio } = useAuth();
  return (
    <AppShell title="Corte" subtitle="Cierre de caja">
      <div className="mx-auto max-w-3xl space-y-4">
        <MiCaja />
        {esSocio && <CortesDelDia />}
      </div>
    </AppShell>
  );
}
