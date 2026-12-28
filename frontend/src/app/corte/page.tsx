"use client";

import { useState } from "react";
import { Banknote, CalendarDays } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { ICONO_METODO, METODOS } from "@/components/SelectorPago";
import { AlertaError, Campo, Cargando, Heroe, Insignia, TituloSeccion, Toast, useConfirmar, Vacio } from "@/components/ui";
import { useAuth } from "@/context/AuthContext";
import { api, conQuery, mensajeError } from "@/lib/api";
import { NOMBRE_METODO, formatFechaHora, formatMXN } from "@/lib/format";
import { useApi, useHoy, useToast } from "@/lib/hooks";
import type { Cierre, CorteDia, CorteMio, MetodoPago, TotalMetodo, Ubicacion, Usuario } from "@/lib/types";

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

/** `plano`: dentro de otra tarjeta; en celular va sin su propio marco. */
function Metodos({ por_metodo, plano = false }: { por_metodo: Record<MetodoPago, TotalMetodo>; plano?: boolean }) {
  return (
    <ul
      className={`divide-y divide-brand-border/70 rounded-2xl border border-brand-border/70 bg-brand-surface px-4 ${
        plano ? "max-md:rounded-none max-md:border-0 max-md:px-0" : "max-md:border-transparent"
      }`}
    >
      {METODOS.map((m) => {
        const Icono = ICONO_METODO[m];
        return (
          <li key={m} className="flex items-center gap-3 py-3 max-md:py-2.5">
            <span className="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-brand-primary-suave text-brand-primary">
              <Icono className="h-[18px] w-[18px]" />
            </span>
            <span className="min-w-0 flex-1 text-sm">
              <span className="block font-semibold">{NOMBRE_METODO[m]}</span>
              <span className="cifra block text-xs text-brand-muted">
                {por_metodo[m].tickets} {por_metodo[m].tickets === 1 ? "ticket" : "tickets"}
              </span>
            </span>
            <span className="cifra font-display text-lg font-extrabold text-brand-dark">{formatMXN(por_metodo[m].total)}</span>
          </li>
        );
      })}
    </ul>
  );
}

function ResumenCierre({ cierre, despues }: { cierre: Cierre; despues: string }) {
  return (
    <div className="space-y-3 rounded-2xl border border-brand-border bg-brand-surface p-4">
      <div className="flex items-center justify-between gap-2">
        <p className="font-display font-extrabold text-brand-dark">Caja cerrada</p>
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
    <section className="space-y-4" aria-label="Mi caja de hoy">
      <Toast toast={toast} onCerrar={cerrar} />
      {dialogo}
      <AlertaError mensaje={corte.error} />
      {!datos ? (
        <Cargando filas={2} />
      ) : (
        <>
          <Heroe
            icono={Banknote}
            etiqueta={datos.cierre ? "Efectivo esperado hoy" : "Efectivo que debe haber en tu caja"}
            valor={formatMXN(datos.efectivo_esperado)}
          >
            <span>
              {datos.tickets} {datos.tickets === 1 ? "ticket" : "tickets"} · {datos.pares} {datos.pares === 1 ? "par" : "pares"}
            </span>
            <span>
              Total <strong className="text-white">{formatMXN(datos.total)}</strong>
            </span>
          </Heroe>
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
              className="tarjeta space-y-4 p-4 sm:p-5"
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
    <section
      className="tarjeta space-y-4 p-4 sm:p-5 max-md:mt-4 max-md:space-y-3 max-md:border-0 max-md:bg-transparent max-md:p-0 max-md:shadow-none"
      aria-label="Cortes del día"
    >
      <TituloSeccion icono={CalendarDays}>Cortes del día</TituloSeccion>
      <div className="fila-filtros grid gap-2 sm:grid-cols-3 lg:grid-cols-2 lg:[&>input]:col-span-2">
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
              <li key={f.usuario.id} className="space-y-3 rounded-2xl bg-brand-bg p-4 max-md:space-y-1.5 max-md:bg-brand-surface">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <p className="font-bold">{f.usuario.nombre}</p>
                    <p className="text-xs text-brand-muted">{f.ubicaciones.map((u) => u.nombre).join(" · ")}</p>
                  </div>
                  {f.cierre ? <Diferencia valor={f.cierre.diferencia} /> : <Insignia tono="apagado">Sin cerrar</Insignia>}
                </div>
                <Metodos por_metodo={f.por_metodo} plano />
                <p className="cifra text-sm text-brand-muted">
                  Total {formatMXN(f.total)} · comisión {formatMXN(f.comision)}
                  {f.canceladas.tickets > 0 && ` · ${f.canceladas.tickets} cancelada(s) por ${formatMXN(f.canceladas.total)}`}
                </p>
                {f.cierre && <ResumenCierre cierre={f.cierre} despues={f.vendido_despues_del_cierre} />}
              </li>
            ))}
          </ul>
          <div className="cifra flex flex-wrap justify-between gap-2 border-t border-brand-border pt-3 text-sm font-bold">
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
      <div className={esSocio ? "grid grid-cols-1 items-start gap-4 lg:grid-cols-2 lg:gap-6" : "max-w-2xl"}>
        <MiCaja />
        {esSocio && <CortesDelDia />}
      </div>
    </AppShell>
  );
}
