"use client";

import Link from "next/link";
import { useState } from "react";
import { ChevronLeft, ChevronRight, Download, Settings } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { AlertaError, Cargando, InsigniaSocio, Segmentado, Toast } from "@/components/ui";
import { useAuth } from "@/context/AuthContext";
import { api, conQuery, mensajeError } from "@/lib/api";
import { etiquetaDia, etiquetaPeriodo, moverPeriodo } from "@/lib/fechas";
import { NOMBRE_SOCIO, formatMXN } from "@/lib/format";
import { useApi, useHoy, useToast } from "@/lib/hooks";
import type { CifrasSocio, ClaveSocio, Periodo, ResumenSocios, Ubicacion } from "@/lib/types";

const PERIODOS: { valor: Periodo; texto: string }[] = [
  { valor: "dia", texto: "Día" },
  { valor: "semana", texto: "Semana" },
  { valor: "mes", texto: "Mes" },
];
const COLOR_BARRA: Record<ClaveSocio, string> = { NEGRO: "bg-grafica-negro", VERDE: "bg-grafica-verde" };

function TarjetaSocio({ clave, cifras }: { clave: ClaveSocio; cifras: CifrasSocio }) {
  return (
    <div className="tarjeta p-4">
      <div className="flex items-center justify-between">
        <InsigniaSocio clave={clave} />
        <span className="cifra text-sm text-brand-muted">
          {cifras.pares} {cifras.pares === 1 ? "par" : "pares"}
        </span>
      </div>
      <p className="etiqueta mt-3 mb-0">Neto</p>
      <p className="cifra text-3xl font-bold">{formatMXN(cifras.neto)}</p>
      <dl className="cifra mt-3 grid grid-cols-2 gap-2 text-sm">
        <div>
          <dt className="text-xs text-brand-muted">Bruto</dt>
          <dd>{formatMXN(cifras.bruto)}</dd>
        </div>
        <div>
          <dt className="text-xs text-brand-muted">Comisión de tarjeta</dt>
          <dd>{formatMXN(cifras.comision)}</dd>
        </div>
      </dl>
    </div>
  );
}

/** Neto de cada socio por día: barras horizontales con la cifra al lado (la cifra hace de tabla). */
function DesglosePorDia({ resumen, orden, soloConVentas }: { resumen: ResumenSocios; orden: ClaveSocio[]; soloConVentas: boolean }) {
  const dias = soloConVentas
    ? resumen.por_dia.filter((d) => orden.some((c) => d.socios[c].pares > 0))
    : resumen.por_dia;
  const maximo = Math.max(1, ...resumen.por_dia.flatMap((d) => orden.map((c) => Number(d.socios[c].neto))));

  return (
    <section className="tarjeta p-4" aria-label="Neto por día">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="font-display text-lg uppercase">Neto por día</h2>
        <ul className="flex gap-4 text-xs text-brand-muted" aria-label="Leyenda">
          {orden.map((c) => (
            <li key={c} className="flex items-center gap-1.5">
              <span className={`h-2.5 w-2.5 rounded-sm ${COLOR_BARRA[c]}`} aria-hidden />
              {NOMBRE_SOCIO[c]}
            </li>
          ))}
        </ul>
      </div>
      {dias.length === 0 ? (
        <p className="mt-3 text-sm text-brand-muted">Sin ventas en este período.</p>
      ) : (
        <ol className="mt-3 space-y-3">
          {dias.map((d) => (
            <li key={d.fecha} className="grid grid-cols-[3.5rem_1fr] items-center gap-3">
              <span className="text-xs font-semibold text-brand-muted capitalize">{etiquetaDia(d.fecha)}</span>
              <div className="space-y-0.5">
                {orden.map((c) => {
                  const s = d.socios[c];
                  const ancho = Math.max(0, (Number(s.neto) / maximo) * 100);
                  return (
                    <div
                      key={c}
                      className="group flex items-center gap-2"
                      title={`${NOMBRE_SOCIO[c]} · ${etiquetaDia(d.fecha)}: ${s.pares} pares · bruto ${formatMXN(s.bruto)} · comisión ${formatMXN(s.comision)} · neto ${formatMXN(s.neto)}`}
                    >
                      <div className="h-3 flex-1">
                        <div
                          className={`h-full rounded-r ${COLOR_BARRA[c]} transition-[width] group-hover:brightness-125`}
                          style={{ width: `${ancho}%`, minWidth: s.pares > 0 ? 2 : 0 }}
                        />
                      </div>
                      <span className="cifra w-24 shrink-0 text-right text-xs">
                        {s.pares > 0 ? formatMXN(s.neto) : "—"}
                      </span>
                    </div>
                  );
                })}
              </div>
            </li>
          ))}
        </ol>
      )}
      {soloConVentas && <p className="mt-3 text-xs text-brand-muted">Los días sin ventas no se muestran.</p>}
    </section>
  );
}

/** Dashboard de los socios: cuánto lleva cada uno en el día, la semana (lunes a domingo) o el mes. */
export default function InicioPage() {
  const { user } = useAuth();
  const hoy = useHoy();
  const { toast, mostrar, cerrar } = useToast();
  const [periodo, setPeriodo] = useState<Periodo>("semana");
  const [fechaElegida, setFecha] = useState<string | null>(null);
  const [ubicacionId, setUbicacionId] = useState("");
  const [descargando, setDescargando] = useState(false);
  const fecha = fechaElegida ?? hoy;

  const ubicaciones = useApi<Ubicacion[]>("/ubicaciones");
  const resumen = useApi<ResumenSocios>(
    fecha ? conQuery("/reportes/socios", { periodo, fecha, ubicacion_id: ubicacionId }) : null
  );
  const datos = resumen.datos;
  const propio = user?.socio?.clave;
  const orden: ClaveSocio[] = propio === "VERDE" ? ["VERDE", "NEGRO"] : ["NEGRO", "VERDE"];
  const esActual = !!(datos && hoy && datos.desde <= hoy && hoy <= datos.hasta);

  async function exportar() {
    if (!datos) return;
    setDescargando(true);
    try {
      await api.descargar(
        conQuery("/reportes/excel", { desde: datos.desde, hasta: datos.hasta, ubicacion_id: ubicacionId }),
        `snakers-savage-${datos.desde}-a-${datos.hasta}.xlsx`
      );
    } catch (err) {
      mostrar(mensajeError(err, "No se pudo exportar"), "error");
    } finally {
      setDescargando(false);
    }
  }

  return (
    <AppShell
      title="Resumen"
      subtitle={user?.nombre ? `Hola, ${user.nombre}` : "Panel de los socios"}
      acciones={
        <Link href="/ajustes" className="btn btn-neutro btn-chico" aria-label="Tasas de tarjeta">
          <Settings className="h-4 w-4" /> <span className="hidden sm:inline">Tasas de tarjeta</span>
        </Link>
      }
    >
      <Toast toast={toast} onCerrar={cerrar} />
      <div className="mx-auto max-w-3xl space-y-4">
        <section className="tarjeta space-y-3 p-3">
          <div className="flex flex-wrap items-center gap-2">
            <Segmentado
              valor={periodo}
              opciones={PERIODOS}
              onCambiar={(p) => {
                setPeriodo(p);
                setFecha(null);
              }}
              etiqueta="Período"
            />
            <select
              value={ubicacionId}
              onChange={(e) => setUbicacionId(e.target.value)}
              className="campo w-auto flex-1"
              aria-label="Ubicación"
            >
              <option value="">Todas las ubicaciones</option>
              {(ubicaciones.datos ?? []).map((u) => (
                <option key={u.id} value={u.id}>
                  {u.nombre}
                </option>
              ))}
            </select>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              className="btn btn-neutro btn-chico"
              onClick={() => fecha && setFecha(moverPeriodo(datos?.desde ?? fecha, periodo, -1))}
              aria-label="Período anterior"
            >
              <ChevronLeft className="h-4 w-4" />
            </button>
            <p className="flex-1 text-center font-bold">
              {datos ? etiquetaPeriodo(periodo, datos.desde, datos.hasta, hoy) : "…"}
            </p>
            <button
              type="button"
              className="btn btn-neutro btn-chico"
              onClick={() => fecha && setFecha(moverPeriodo(datos?.desde ?? fecha, periodo, 1))}
              disabled={esActual}
              aria-label="Período siguiente"
            >
              <ChevronRight className="h-4 w-4" />
            </button>
          </div>
        </section>

        <AlertaError mensaje={resumen.error} />
        {!datos ? (
          <Cargando filas={2} />
        ) : (
          <>
            <div className="grid gap-3 sm:grid-cols-2">
              {orden.map((c) => {
                const s = datos.socios.find((x) => x.clave === c);
                return s ? <TarjetaSocio key={c} clave={c} cifras={s} /> : null;
              })}
            </div>
            {periodo !== "dia" && <DesglosePorDia resumen={datos} orden={orden} soloConVentas={periodo === "mes"} />}
            <button type="button" className="btn btn-neutro w-full" onClick={exportar} disabled={descargando}>
              <Download className="h-4 w-4" /> {descargando ? "Preparando…" : "Exportar a Excel"}
            </button>
          </>
        )}
      </div>
    </AppShell>
  );
}
