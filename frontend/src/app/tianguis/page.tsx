"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ChevronRight, Footprints, MapPin, Pencil, Plus, Tent } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { FotoModelo } from "@/components/FotoModelo";
import {
  AlertaError,
  Campo,
  Cargando,
  Insignia,
  Modal,
  Segmentado,
  TituloSeccion,
  Toast,
  useConfirmar,
  Vacio,
} from "@/components/ui";
import { api, conQuery, mensajeError } from "@/lib/api";
import { fechaCorta, inicioDeMes } from "@/lib/fechas";
import { formatMXN } from "@/lib/format";
import { useApi, useHoy, useToast } from "@/lib/hooks";
import type { Evento, ReporteTianguis, Ubicacion } from "@/lib/types";

type Seccion = "eventos" | "lugares" | "reporte";

const SECCIONES: { valor: Seccion; texto: string }[] = [
  { valor: "eventos", texto: "Eventos" },
  { valor: "lugares", texto: "Lugares" },
  { valor: "reporte", texto: "Reporte" },
];

// ---------------------------------------------------------------------------------------------------------------
// Eventos
// ---------------------------------------------------------------------------------------------------------------

function FormEvento({
  tianguis,
  eventos,
  hoy,
  onCreado,
}: {
  tianguis: Ubicacion[];
  eventos: Evento[];
  hoy: string;
  onCreado: (e: Evento) => void;
}) {
  const [tianguisId, setTianguisId] = useState(String(tianguis[0]?.id ?? ""));
  const [fecha, setFecha] = useState(hoy);
  // null = todavía no lo cambia: se usa el del último evento de ese tianguis
  const [precio, setPrecio] = useState<string | null>(null);
  const [nota, setNota] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [guardando, setGuardando] = useState(false);

  const anterior = eventos
    .filter((e) => String(e.tianguis.id) === tianguisId)
    .sort((a, b) => b.fecha.localeCompare(a.fecha))[0];
  const precioMostrado = precio ?? (anterior ? Number(anterior.precio).toFixed(2) : "");

  const guardar = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setGuardando(true);
    try {
      const creado = await api.post<Evento>("/eventos", {
        tianguis_id: Number(tianguisId),
        fecha,
        precio: precioMostrado,
        nota: nota.trim() || null,
      });
      onCreado(creado);
    } catch (err) {
      setError(mensajeError(err, "No se pudo crear el evento"));
    } finally {
      setGuardando(false);
    }
  };

  return (
    <form onSubmit={guardar} className="space-y-4">
      <Campo etiqueta="Tianguis">
        <select
          required
          value={tianguisId}
          onChange={(e) => {
            setTianguisId(e.target.value);
            setPrecio(null);
          }}
          className="campo"
        >
          {tianguis.map((t) => (
            <option key={t.id} value={t.id}>
              {t.nombre}
            </option>
          ))}
        </select>
      </Campo>
      <div className="grid grid-cols-2 gap-3">
        <Campo etiqueta="Fecha">
          <input required type="date" value={fecha} onChange={(e) => setFecha(e.target.value)} className="campo" />
        </Campo>
        <Campo etiqueta="Precio por par" ayuda={anterior ? "El del evento anterior." : undefined}>
          <input
            required
            type="number"
            inputMode="decimal"
            min="0.01"
            step="0.01"
            value={precioMostrado}
            onChange={(e) => setPrecio(e.target.value)}
            className="campo cifra"
            placeholder="500.00"
          />
        </Campo>
      </div>
      <Campo etiqueta="Nota (opcional)">
        <input value={nota} maxLength={200} onChange={(e) => setNota(e.target.value)} className="campo" />
      </Campo>
      <AlertaError mensaje={error} />
      <button type="submit" disabled={guardando} className="btn btn-primario w-full">
        {guardando ? "Creando…" : "Crear evento"}
      </button>
    </form>
  );
}

function TarjetaEvento({ evento }: { evento: Evento }) {
  const abierto = evento.estado === "ABIERTO";
  return (
    <li>
      <Link
        href={`/tianguis/${evento.id}`}
        className="tarjeta flex items-center gap-3 p-4 transition hover:border-brand-primary/50"
      >
        <span
          aria-hidden
          className={`grid h-12 w-12 shrink-0 place-items-center rounded-2xl ${
            abierto ? "bg-brand-accent text-brand-dark" : "bg-brand-bg text-brand-muted"
          }`}
        >
          <Tent className="h-6 w-6" />
        </span>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <p className="truncate font-display text-lg font-extrabold text-brand-dark">{evento.tianguis.nombre}</p>
            <Insignia tono={abierto ? "exito" : "apagado"}>{abierto ? "Abierto" : "Cerrado"}</Insignia>
          </div>
          <p className="mt-1 text-sm text-brand-muted">{fechaCorta(evento.fecha)}</p>
          <p className="cifra mt-1 text-sm">
            {formatMXN(evento.precio)} por par
            {abierto && (
              <span className="text-brand-muted">
                {" "}
                · {evento.pares_en_evento} {evento.pares_en_evento === 1 ? "par" : "pares"} en el evento
              </span>
            )}
          </p>
        </div>
        <ChevronRight className="h-5 w-5 shrink-0 text-brand-muted" />
      </Link>
    </li>
  );
}

function SeccionEventos({ tianguis }: { tianguis: Ubicacion[] }) {
  const router = useRouter();
  const hoy = useHoy();
  const eventos = useApi<Evento[]>("/eventos?limite=100");
  const [creando, setCreando] = useState(false);
  const activos = tianguis.filter((t) => t.activa);
  const lista = eventos.datos ?? [];

  return (
    <>
      <div className="mb-4 flex justify-end">
        <button
          type="button"
          onClick={() => setCreando(true)}
          disabled={activos.length === 0 || !hoy}
          className="btn btn-primario"
        >
          <Plus className="h-4 w-4" /> Nuevo evento
        </button>
      </div>
      <AlertaError mensaje={eventos.error} className="mb-4" />
      {eventos.cargando && !eventos.datos ? (
        <Cargando filas={3} />
      ) : lista.length === 0 ? (
        <Vacio
          titulo="Sin eventos"
          texto={
            activos.length === 0
              ? "Primero da de alta un tianguis en Lugares."
              : "Crea el evento de esta semana y agrégale los pares que llevas."
          }
        />
      ) : (
        <ul className="grid gap-3">
          {lista.map((e) => (
            <TarjetaEvento key={e.id} evento={e} />
          ))}
        </ul>
      )}

      <Modal abierto={creando} onCerrar={() => setCreando(false)} titulo="Nuevo evento">
        {creando && hoy && (
          <FormEvento
            tianguis={activos}
            eventos={lista}
            hoy={hoy}
            onCreado={(e) => router.push(`/tianguis/${e.id}`)}
          />
        )}
      </Modal>
    </>
  );
}

// ---------------------------------------------------------------------------------------------------------------
// Lugares
// ---------------------------------------------------------------------------------------------------------------

function FormNombre({
  inicial,
  boton,
  onGuardar,
}: {
  inicial: string;
  boton: string;
  onGuardar: (nombre: string) => Promise<void>;
}) {
  const [nombre, setNombre] = useState(inicial);
  const [error, setError] = useState<string | null>(null);
  const [guardando, setGuardando] = useState(false);

  const guardar = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setGuardando(true);
    try {
      await onGuardar(nombre);
    } catch (err) {
      setError(mensajeError(err, "No se pudo guardar"));
    } finally {
      setGuardando(false);
    }
  };

  return (
    <form onSubmit={guardar} className="space-y-4">
      <Campo etiqueta="Nombre" ayuda="Por ejemplo: Tianguis Ecatepec">
        <input
          required
          minLength={2}
          maxLength={60}
          value={nombre}
          onChange={(e) => setNombre(e.target.value)}
          className="campo"
        />
      </Campo>
      <AlertaError mensaje={error} />
      <button type="submit" disabled={guardando} className="btn btn-primario w-full">
        {guardando ? "Guardando…" : boton}
      </button>
    </form>
  );
}

function SeccionLugares({
  tianguis,
  onCambio,
}: {
  tianguis: Ubicacion[];
  onCambio: (mensaje: string) => void;
}) {
  const [editando, setEditando] = useState<Ubicacion | "nuevo" | null>(null);
  const [error, setError] = useState<string | null>(null);
  const { confirmar, dialogo } = useConfirmar();

  const cambiarActivo = async (t: Ubicacion) => {
    setError(null);
    if (
      t.activa &&
      !(await confirmar({
        titulo: `¿Desactivar ${t.nombre}?`,
        texto: "Ya no se podrán crear eventos ahí ni asignarle vendedores. Su historial se conserva.",
        confirmar: "Desactivar",
        peligro: true,
      }))
    ) {
      return;
    }
    try {
      await api.post(`/ubicaciones/${t.id}/${t.activa ? "desactivar" : "activar"}`);
      onCambio(t.activa ? `${t.nombre} desactivado` : `${t.nombre} activado`);
    } catch (err) {
      setError(mensajeError(err, "No se pudo cambiar el tianguis"));
    }
  };

  return (
    <>
      <div className="mb-4 flex justify-end">
        <button type="button" onClick={() => setEditando("nuevo")} className="btn btn-primario">
          <Plus className="h-4 w-4" /> Nuevo tianguis
        </button>
      </div>
      <AlertaError mensaje={error} className="mb-4" />
      {tianguis.length === 0 ? (
        <Vacio titulo="Sin tianguis" texto="Da de alta cada tianguis una vez; luego crea un evento cada semana." />
      ) : (
        <ul className="grid gap-2">
          {tianguis.map((t) => (
            <li key={t.id} className="tarjeta flex items-center gap-3 p-3.5">
              <span
                aria-hidden
                className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-brand-primary-suave text-brand-primary"
              >
                <MapPin className="h-5 w-5" />
              </span>
              <div className="min-w-0 flex-1">
                <p className={`truncate font-bold ${t.activa ? "" : "text-brand-muted"}`}>{t.nombre}</p>
                {!t.activa && <Insignia tono="apagado">Desactivado</Insignia>}
              </div>
              <button
                type="button"
                onClick={() => setEditando(t)}
                aria-label={`Renombrar ${t.nombre}`}
                className="rounded-xl p-2.5 text-brand-muted hover:bg-brand-raised hover:text-brand-text"
              >
                <Pencil className="h-4 w-4" />
              </button>
              <button type="button" onClick={() => cambiarActivo(t)} className="btn btn-neutro btn-chico">
                {t.activa ? "Desactivar" : "Activar"}
              </button>
            </li>
          ))}
        </ul>
      )}

      <Modal
        abierto={editando !== null}
        onCerrar={() => setEditando(null)}
        titulo={editando === "nuevo" ? "Nuevo tianguis" : "Renombrar tianguis"}
      >
        {editando !== null && (
          <FormNombre
            key={editando === "nuevo" ? "nuevo" : editando.id}
            inicial={editando === "nuevo" ? "" : editando.nombre}
            boton={editando === "nuevo" ? "Dar de alta" : "Guardar"}
            onGuardar={async (nombre) => {
              if (editando === "nuevo") await api.post("/ubicaciones", { nombre });
              else await api.put(`/ubicaciones/${editando.id}`, { nombre });
              setEditando(null);
              onCambio(editando === "nuevo" ? "Tianguis dado de alta" : "Nombre guardado");
            }}
          />
        )}
      </Modal>
      {dialogo}
    </>
  );
}

// ---------------------------------------------------------------------------------------------------------------
// Reporte
// ---------------------------------------------------------------------------------------------------------------

/** Una barra por renglón, un solo color; la cifra al lado hace de tabla. */
function Barras({ filas }: { filas: { clave: string; titulo: React.ReactNode; pares: number; bruto: string }[] }) {
  const maximo = Math.max(1, ...filas.map((f) => f.pares));
  return (
    <ol className="space-y-3">
      {filas.map((f) => (
        <li key={f.clave} title={`${f.pares} ${f.pares === 1 ? "par" : "pares"} · ${formatMXN(f.bruto)}`}>
          <div className="mb-1 flex items-baseline justify-between gap-3 text-sm">
            <span className="min-w-0 truncate">{f.titulo}</span>
            <span className="cifra shrink-0 text-brand-muted">{formatMXN(f.bruto)}</span>
          </div>
          <div className="flex items-center gap-2">
            <div className="h-3 flex-1">
              <div
                className="h-full rounded-r bg-brand-primary"
                style={{ width: `${(f.pares / maximo) * 100}%`, minWidth: 2 }}
              />
            </div>
            <span className="cifra w-16 shrink-0 text-right text-xs font-bold">
              {f.pares} {f.pares === 1 ? "par" : "pares"}
            </span>
          </div>
        </li>
      ))}
    </ol>
  );
}

function SeccionReporte() {
  const hoy = useHoy();
  const [desdeElegido, setDesde] = useState<string | null>(null);
  const [hastaElegido, setHasta] = useState<string | null>(null);
  const desde = desdeElegido ?? (hoy ? inicioDeMes(hoy) : null);
  const hasta = hastaElegido ?? hoy;
  const reporte = useApi<ReporteTianguis>(desde && hasta ? conQuery("/reportes/tianguis", { desde, hasta }) : null);
  const d = reporte.datos;

  return (
    <>
      <div className="mb-4 grid grid-cols-2 gap-3 sm:max-w-md">
        <Campo etiqueta="Desde">
          <input type="date" value={desde ?? ""} onChange={(e) => setDesde(e.target.value)} className="campo" />
        </Campo>
        <Campo etiqueta="Hasta">
          <input type="date" value={hasta ?? ""} onChange={(e) => setHasta(e.target.value)} className="campo" />
        </Campo>
      </div>
      <AlertaError mensaje={reporte.error} className="mb-4" />
      {reporte.cargando && !d ? (
        <Cargando filas={2} />
      ) : !d || d.tianguis.length === 0 ? (
        <Vacio titulo="Sin ventas en tianguis" texto="No hubo ventas en eventos de tianguis en estas fechas." />
      ) : (
        <div className="grid gap-4 lg:grid-cols-2">
          <section className="tarjeta p-4" aria-label="Por tianguis">
            <TituloSeccion icono={Tent} className="mb-4">
              Por tianguis
            </TituloSeccion>
            <Barras
              filas={d.tianguis.map((t) => ({
                clave: String(t.id),
                titulo: (
                  <>
                    <span className="font-bold">{t.nombre}</span>
                    <span className="text-brand-muted">
                      {" "}
                      · {t.eventos} {t.eventos === 1 ? "evento" : "eventos"}
                    </span>
                  </>
                ),
                pares: t.pares,
                bruto: t.bruto,
              }))}
            />
          </section>
          <section className="tarjeta p-4" aria-label="Modelos que más se venden">
            <TituloSeccion icono={Footprints} className="mb-4">
              Modelos que más se venden
            </TituloSeccion>
            <Barras
              filas={d.modelos.map((m) => ({
                clave: String(m.modelo.id),
                titulo: (
                  <span className="inline-flex items-center gap-2">
                    <FotoModelo modelo={m.modelo} className="h-7 w-7 shrink-0 rounded-md" />
                    <span className="truncate">
                      <span className="text-brand-muted">{m.modelo.marca}</span>{" "}
                      <span className="font-bold">{m.modelo.nombre}</span>
                    </span>
                  </span>
                ),
                pares: m.pares,
                bruto: m.bruto,
              }))}
            />
          </section>
        </div>
      )}
      <p className="mt-3 text-xs text-brand-muted">Cuenta las ventas activas de los eventos, por la fecha de venta.</p>
    </>
  );
}

export default function TianguisPage() {
  const [seccion, setSeccion] = useState<Seccion>("eventos");
  const ubicaciones = useApi<Ubicacion[]>("/ubicaciones");
  const { toast, mostrar, cerrar } = useToast();
  const tianguis = (ubicaciones.datos ?? []).filter((u) => u.tipo === "TIANGUIS");

  return (
    <AppShell title="Tianguis" subtitle="Eventos de cada semana, lugares y qué se vende más">
      <div className="mb-5">
        <Segmentado etiqueta="Sección" valor={seccion} onCambiar={setSeccion} opciones={SECCIONES} />
      </div>
      <AlertaError mensaje={ubicaciones.error} className="mb-4" />
      {seccion === "eventos" &&
        (ubicaciones.cargando && !ubicaciones.datos ? <Cargando filas={3} /> : <SeccionEventos tianguis={tianguis} />)}
      {seccion === "lugares" &&
        (ubicaciones.cargando && !ubicaciones.datos ? (
          <Cargando filas={3} />
        ) : (
          <SeccionLugares
            tianguis={tianguis}
            onCambio={(m) => {
              mostrar(m);
              ubicaciones.recargar();
            }}
          />
        ))}
      {seccion === "reporte" && <SeccionReporte />}
      <Toast toast={toast} onCerrar={cerrar} />
    </AppShell>
  );
}
