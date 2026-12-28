"use client";

import Link from "next/link";
import { useState } from "react";
import { CalendarDays, ChevronLeft, ChevronRight, Download, Footprints, Settings, Wallet } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { FiltroDueno, useDueno } from "@/components/FiltroDueno";
import type { FiltroSocio } from "@/components/TablaInventario";
import { AlertaError, Cargando, Heroe, InsigniaSocio, Segmentado, TituloSeccion, Toast } from "@/components/ui";
import { useAuth } from "@/context/AuthContext";
import { api, conQuery, mensajeError } from "@/lib/api";
import { centavos } from "@/lib/cobro";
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
    <div className="tarjeta p-5 max-md:p-3.5">
      <div className="flex items-center gap-2.5">
        <span className={`grid h-9 w-9 place-items-center rounded-xl text-white max-md:hidden ${clave === "NEGRO" ? "bg-socio-negro" : "bg-socio-verde"}`}>
          <Footprints className="h-[18px] w-[18px]" aria-hidden />
        </span>
        <InsigniaSocio clave={clave} />
        <span className="cifra ml-auto text-sm text-brand-muted">
          {cifras.pares} {cifras.pares === 1 ? "par" : "pares"}
        </span>
      </div>
      <p className="mt-4 text-sm font-medium text-brand-muted max-md:mt-3 max-md:text-xs">Neto</p>
      <p className="cifra font-display text-3xl font-extrabold text-brand-dark max-md:text-xl">{formatMXN(cifras.neto)}</p>
      <dl className="cifra mt-3 grid grid-cols-2 gap-2 text-sm max-md:mt-2 max-md:grid-cols-1 max-md:gap-0.5 max-md:text-xs">
        <div className="max-md:flex max-md:justify-between">
          <dt className="text-xs text-brand-muted">Bruto</dt>
          <dd>{formatMXN(cifras.bruto)}</dd>
        </div>
        <div className="max-md:flex max-md:justify-between">
          <dt className="text-xs text-brand-muted">
            Comisión<span className="max-md:hidden"> de tarjeta</span>
          </dt>
          <dd>{formatMXN(cifras.comision)}</dd>
        </div>
      </dl>
    </div>
  );
}

/** Neto de cada socio por día: barras horizontales con la cifra al lado (la cifra hace de tabla). */
function DesglosePorDia({
  titulo,
  resumen,
  orden,
  soloConVentas,
}: {
  titulo: string;
  resumen: ResumenSocios;
  orden: ClaveSocio[]; // los socios que se dibujan
  soloConVentas: boolean;
}) {
  const conVentas = (d: ResumenSocios["por_dia"][number]) => orden.some((c) => d.socios[c].pares > 0);
  const dias = soloConVentas
    ? resumen.por_dia.filter(conVentas)
    : resumen.por_dia;
  const algunoSinVentas = resumen.por_dia.some((d) => !conVentas(d));
  const maximo = Math.max(1, ...resumen.por_dia.flatMap((d) => orden.map((c) => Number(d.socios[c].neto))));

  return (
    <section className="tarjeta p-5 max-md:p-4" aria-label={titulo}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <TituloSeccion icono={CalendarDays}>{titulo}</TituloSeccion>
        {orden.length > 1 && (
          <ul className="flex gap-4 text-xs text-brand-muted" aria-label="Leyenda">
            {orden.map((c) => (
              <li key={c} className="flex items-center gap-1.5">
                <span className={`h-2.5 w-2.5 rounded-sm ${COLOR_BARRA[c]}`} aria-hidden />
                {NOMBRE_SOCIO[c]}
              </li>
            ))}
          </ul>
        )}
      </div>
      {dias.length === 0 ? (
        <p className="mt-3 text-sm text-brand-muted">Sin ventas en este período.</p>
      ) : (
        <ol className="mt-3 space-y-3">
          {dias.map((d) => (
            <li
              key={d.fecha}
              className={`grid grid-cols-[3.5rem_1fr] items-center gap-3 ${conVentas(d) ? "" : "max-md:hidden"}`}
            >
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
      {(soloConVentas || algunoSinVentas) && dias.length > 0 && (
        <p className={`mt-3 text-xs text-brand-muted ${soloConVentas ? "" : "md:hidden"}`}>Los días sin ventas no se muestran.</p>
      )}
    </section>
  );
}

/** Lo que no se está viendo, en chico y al final: al tocarlo pasa a ser lo principal. */
function EnGeneral({
  datos,
  vista,
  propio,
  orden,
  onVer,
  extra,
}: {
  datos: ResumenSocios;
  vista: FiltroSocio;
  propio: ClaveSocio | null;
  orden: ClaveSocio[];
  onVer: (v: FiltroSocio) => void;
  extra: React.ReactNode;
}) {
  const otros: FiltroSocio[] = [...orden.filter((c) => c !== vista), "AMBOS"];
  return (
    <section aria-label="En general" className="pt-2">
      <div className="mb-2 flex min-h-9 items-center justify-between gap-2">
        <h2 className="text-sm font-semibold text-brand-muted">En general</h2>
        {extra}
      </div>
      <div className="grid grid-cols-2 gap-2.5 sm:gap-3">
        {otros.map((v) => {
          const filas = datos.socios.filter((x) => v === "AMBOS" || x.clave === v);
          const pares = filas.reduce((s, x) => s + x.pares, 0);
          return (
            <button
              key={v}
              type="button"
              onClick={() => onVer(v)}
              className="flex items-center gap-2 rounded-2xl border border-brand-border/70 bg-brand-surface/60 p-3.5 text-left transition hover:border-brand-primary/60 hover:bg-brand-surface"
            >
              <span className="min-w-0 flex-1">
                <span className="text-xs font-semibold text-brand-muted">
                  {v === "AMBOS" ? "Los dos" : v === propio ? "Lo mío" : NOMBRE_SOCIO[v]}
                </span>
                <span className="cifra block font-display text-lg font-extrabold text-brand-dark">
                  {formatMXN(filas.reduce((s, x) => s + centavos(x.neto), 0) / 100)}
                </span>
                <span className="cifra block text-xs text-brand-muted">
                  {pares} {pares === 1 ? "par" : "pares"}
                </span>
              </span>
              <ChevronRight className="h-4 w-4 shrink-0 text-brand-muted" />
            </button>
          );
        })}
      </div>
    </section>
  );
}

/** Dashboard de los socios: cuánto lleva cada uno en el día, la semana (lunes a domingo) o el mes. Abre en lo de quien entró. */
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
  const dueno = useDueno();
  const { propio, orden, vista } = dueno;
  const mostrados = vista === "AMBOS" ? orden : [vista];
  const cifras = (datos?.socios ?? []).filter((x) => mostrados.includes(x.clave));
  const esActual = !!(datos && hoy && datos.desde <= hoy && hoy <= datos.hasta);

  const sumar = (campo: "bruto" | "comision" | "neto") =>
    cifras.reduce((s, x) => s + centavos(x[campo]), 0);
  const paresTotales = cifras.reduce((s, x) => s + x.pares, 0);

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

  function ver(v: FiltroSocio) {
    dueno.setVista(v);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  const botonExcel = (className: string) => (
    <button type="button" className={`btn max-md:hidden ${className}`} onClick={exportar} disabled={!datos || descargando}>
      <Download className="h-5 w-5" /> {descargando ? "Preparando…" : "Exportar a Excel"}
    </button>
  );

  return (
    <AppShell
      title={user?.nombre ? `Hola, ${user.nombre.split(" ")[0]}` : "Resumen"}
      subtitle={vista !== "AMBOS" && vista === propio ? "Así va lo tuyo" : "Así va el negocio"}
      acciones={
        <>
          <Link href="/ajustes" className="btn btn-neutro btn-chico max-md:hidden" aria-label="Tasas de tarjeta">
            <Settings className="h-4 w-4" /> <span className="hidden sm:inline">Tasas de tarjeta</span>
          </Link>
          {/* En celular las tasas están en "Más" y Excel es un ícono */}
          <button
            type="button"
            onClick={exportar}
            disabled={!datos || descargando}
            aria-label="Exportar a Excel"
            title="Exportar a Excel"
            className="btn btn-neutro !px-3 md:hidden"
          >
            <Download className={`h-5 w-5 ${descargando ? "animate-pulse" : ""}`} />
          </button>
        </>
      }
    >
      <Toast toast={toast} onCerrar={cerrar} />
      <div className="space-y-4">
        <FiltroDueno {...dueno} className="max-md:flex max-md:w-full" />
        <section className="flex flex-col gap-3 lg:flex-row lg:items-center">
          <div className="fila-filtros flex flex-1 flex-wrap items-center gap-2">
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
              className="campo !w-auto min-w-0 flex-1 lg:max-w-64"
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
            <p className="min-w-44 flex-1 text-center font-display font-extrabold text-brand-dark">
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
            <Heroe
              icono={Wallet}
              etiqueta={vista === "AMBOS" ? "Neto entre los dos" : vista === propio ? "Tu neto" : `Neto de ${NOMBRE_SOCIO[vista]}`}
              valor={formatMXN(sumar("neto") / 100)}
              accion={vista === "AMBOS" && botonExcel("btn-acento !px-6 !py-3.5")}
            >
              <span>
                <strong className="text-white">{paresTotales}</strong> {paresTotales === 1 ? "par vendido" : "pares vendidos"}
              </span>
              <span>
                Bruto <strong className="text-white">{formatMXN(sumar("bruto") / 100)}</strong>
              </span>
              <span>
                Comisión de tarjeta <strong className="text-white">{formatMXN(sumar("comision") / 100)}</strong>
              </span>
            </Heroe>
            {vista === "AMBOS" && (
              <div className="grid gap-3 max-md:grid-cols-2 max-md:gap-2.5 sm:grid-cols-2">
                {orden.map((c) => {
                  const s = datos.socios.find((x) => x.clave === c);
                  return s ? <TarjetaSocio key={c} clave={c} cifras={s} /> : null;
                })}
              </div>
            )}
            {periodo !== "dia" && (
              <DesglosePorDia
                titulo={vista !== "AMBOS" && vista === propio ? "Tu neto por día" : "Neto por día"}
                resumen={datos}
                orden={mostrados}
                soloConVentas={periodo === "mes"}
              />
            )}
            {vista !== "AMBOS" && (
              <EnGeneral
                datos={datos}
                vista={vista}
                propio={propio}
                orden={orden}
                onVer={ver}
                extra={botonExcel("btn-neutro btn-chico")}
              />
            )}
          </>
        )}
      </div>
    </AppShell>
  );
}
