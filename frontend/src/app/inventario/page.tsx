"use client";

import React, { useState } from "react";
import { History, Minus, Plus } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { FotoModelo } from "@/components/FotoModelo";
import { FiltroDueno, useDueno } from "@/components/FiltroDueno";
import { type CeldaElegida, TablaInventario } from "@/components/TablaInventario";
import { AlertaError, Buscador, Campo, Cargando, InsigniaSocio, Modal, TituloSeccion, Toast, Vacio } from "@/components/ui";
import { useAuth } from "@/context/AuthContext";
import { api, conQuery, mensajeError } from "@/lib/api";
import { formatFechaHora } from "@/lib/format";
import { useApi, useToast } from "@/lib/hooks";
import type { AjusteIn, Bitacora, ClaveSocio, FilaInventario, Ubicacion } from "@/lib/types";

const TODAS = "todas";

function FormAjuste({
  celda,
  ubicacion,
  onListo,
}: {
  celda: CeldaElegida;
  ubicacion: Ubicacion;
  onListo: (antes: number, despues: number) => void;
}) {
  const [nueva, setNueva] = useState(celda.cantidad);
  const [motivo, setMotivo] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [guardando, setGuardando] = useState(false);

  const guardar = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    const datos: AjusteIn = {
      modelo_id: celda.modelo.id,
      talla: celda.talla,
      socio_clave: celda.socio,
      ubicacion_id: ubicacion.id,
      cantidad_nueva: nueva,
      motivo,
    };
    setGuardando(true);
    try {
      const r = await api.post<{ antes: number; despues: number }>("/inventario/ajustes", datos);
      onListo(r.antes, r.despues);
    } catch (err) {
      setError(mensajeError(err, "No se pudo ajustar la existencia"));
    } finally {
      setGuardando(false);
    }
  };

  return (
    <form onSubmit={guardar} className="space-y-4">
      <div className="flex items-center gap-3">
        <FotoModelo modelo={celda.modelo} className="h-14 w-14 shrink-0 rounded-xl" />
        <div className="min-w-0">
          <p className="truncate font-bold">
            {celda.modelo.marca} {celda.modelo.nombre}
          </p>
          <div className="mt-1 flex flex-wrap items-center gap-1.5 text-sm text-brand-muted">
            <span className="font-bold text-brand-text">Talla {celda.talla}</span>
            <InsigniaSocio clave={celda.socio} />
            <span>{ubicacion.nombre}</span>
          </div>
        </div>
      </div>

      <div className="flex items-center justify-between rounded-2xl bg-brand-bg p-3">
        <div>
          <p className="text-xs text-brand-muted">Ahora hay</p>
          <p className="cifra text-2xl font-bold">{celda.cantidad}</p>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setNueva((n) => Math.max(0, n - 1))}
            disabled={nueva === 0}
            aria-label="Uno menos"
            className="grid h-11 w-11 place-items-center rounded-full bg-brand-raised disabled:opacity-30"
          >
            <Minus className="h-4 w-4" />
          </button>
          <input
            type="number"
            inputMode="numeric"
            min={0}
            value={nueva}
            onChange={(e) => setNueva(Math.max(0, Math.floor(Number(e.target.value) || 0)))}
            aria-label="Cantidad nueva"
            className="cifra h-11 w-16 rounded-xl border border-brand-border bg-brand-surface text-center text-xl font-bold outline-none focus:border-brand-primary"
          />
          <button
            type="button"
            onClick={() => setNueva((n) => n + 1)}
            aria-label="Uno más"
            className="grid h-11 w-11 place-items-center rounded-full bg-brand-raised"
          >
            <Plus className="h-4 w-4" />
          </button>
        </div>
      </div>

      <Campo etiqueta="Motivo" ayuda="Queda anotado en la bitácora con tu nombre.">
        <input
          required
          minLength={3}
          maxLength={200}
          value={motivo}
          onChange={(e) => setMotivo(e.target.value)}
          className="campo"
          placeholder="Par dañado, conteo físico, error de captura…"
        />
      </Campo>

      <AlertaError mensaje={error} />
      <button type="submit" disabled={guardando || nueva === celda.cantidad} className="btn btn-primario w-full">
        {guardando ? "Guardando…" : `Dejar en ${nueva}`}
      </button>
    </form>
  );
}

function UltimosAjustes({ ajustes }: { ajustes: Bitacora[] }) {
  if (ajustes.length === 0) {
    return <p className="text-sm text-brand-muted">Todavía no hay ajustes.</p>;
  }
  return (
    <ul className="grid grid-cols-1 gap-2 lg:grid-cols-2">
      {ajustes.map((b) => (
        <li key={b.id} className="tarjeta p-3.5 text-sm">
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="font-bold">{String(b.detalle.modelo)}</span>
            <span className="text-brand-muted">· Talla {String(b.detalle.talla)}</span>
            <InsigniaSocio clave={b.detalle.socio as ClaveSocio} />
            <span className="cifra font-bold">
              {String(b.detalle.antes)} → {String(b.detalle.despues)}
            </span>
          </div>
          <p className="mt-1">{String(b.detalle.motivo)}</p>
          <p className="mt-1 text-xs text-brand-muted">
            {formatFechaHora(b.fecha)} · {b.usuario.nombre} · {String(b.detalle.ubicacion)}
          </p>
        </li>
      ))}
    </ul>
  );
}

export default function InventarioPage() {
  const { esSocio } = useAuth();
  const ubicaciones = useApi<Ubicacion[]>(esSocio ? "/ubicaciones" : null);
  // null = aún no elige: se usa el Local
  const [ubicacionElegida, setUbicacionElegida] = useState<string | null>(null);
  const dueno = useDueno();
  const { propio, vista: socio } = dueno;
  const [busqueda, setBusqueda] = useState("");
  const [incluirSinExistencia, setIncluirSinExistencia] = useState(false);
  const [celda, setCelda] = useState<CeldaElegida | null>(null);
  const { toast, mostrar, cerrar } = useToast();

  const local = ubicaciones.datos?.find((u) => u.tipo === "LOCAL");
  const ubicacionId = ubicacionElegida ?? (local ? String(local.id) : null);
  const ubicacion = ubicaciones.datos?.find((u) => String(u.id) === ubicacionId) ?? null;

  const inventario = useApi<FilaInventario[]>(
    esSocio && ubicacionId !== null
      ? conQuery("/inventario", {
          ubicacion_id: ubicacionId === TODAS ? null : ubicacionId,
          socio: socio === "AMBOS" ? null : socio,
          q: busqueda.trim(),
          solo_con_existencia: !incluirSinExistencia,
        })
      : null
  );
  const ajustes = useApi<Bitacora[]>(esSocio ? "/bitacora?accion=AJUSTE_INVENTARIO&limite=20" : null);

  const filas = inventario.datos ?? [];
  const totalNegro = filas.reduce((a, f) => a + f.total_negro, 0);
  const totalVerde = filas.reduce((a, f) => a + f.total_verde, 0);

  // En celular va junto a los filtros; en escritorio, a un lado del buscador
  const casillaSinExistencia = (className: string) => (
    <label
      className={`flex cursor-pointer items-center gap-2 text-sm font-semibold text-brand-muted select-none ${className}`}
    >
      <input
        type="checkbox"
        checked={incluirSinExistencia}
        onChange={(e) => setIncluirSinExistencia(e.target.checked)}
        className="h-4 w-4 accent-brand-primary"
      />
      Incluir modelos sin existencia
    </label>
  );

  return (
    <AppShell title="Inventario" subtitle="Cuántos pares tiene cada socio, por talla">
      <div className="mb-4 grid gap-3">
        <div className="fila-filtros flex flex-wrap items-center gap-3">
          <FiltroDueno {...dueno} />
          <select
            value={ubicacionId ?? ""}
            onChange={(e) => setUbicacionElegida(e.target.value)}
            aria-label="Ubicación"
            className="campo !w-auto min-w-40 flex-1 sm:flex-none"
          >
            {(ubicaciones.datos ?? []).map((u) => (
              <option key={u.id} value={u.id}>
                {u.nombre}
              </option>
            ))}
            <option value={TODAS}>Todas las ubicaciones</option>
          </select>
          {casillaSinExistencia("md:hidden")}
        </div>
        <div className="flex flex-col gap-3 max-md:order-first sm:flex-row sm:items-center">
          <Buscador
            valor={busqueda}
            onCambiar={setBusqueda}
            placeholder="Buscar marca o modelo"
            etiqueta="Buscar en el inventario"
            className="flex-1"
          />
          {casillaSinExistencia("max-md:hidden")}
        </div>
      </div>

      <AlertaError mensaje={inventario.error ?? ubicaciones.error} className="mb-4" />

      {inventario.cargando && !inventario.datos ? (
        <Cargando filas={3} />
      ) : filas.length > 0 ? (
        <>
          <div className="mb-3 flex flex-wrap items-center gap-2 text-sm">
            <span className="cifra mr-1 font-display text-2xl font-extrabold text-brand-dark">{totalNegro + totalVerde} pares{socio !== "AMBOS" && socio === propio ? " tuyos" : ""}</span>
            {(socio === "AMBOS" || (socio === "NEGRO" && propio !== "NEGRO")) && (
              <span className="flex items-center gap-1.5">
                <InsigniaSocio clave="NEGRO" /> <span className="cifra font-bold">{totalNegro}</span>
              </span>
            )}
            {(socio === "AMBOS" || (socio === "VERDE" && propio !== "VERDE")) && (
              <span className="flex items-center gap-1.5">
                <InsigniaSocio clave="VERDE" /> <span className="cifra font-bold">{totalVerde}</span>
              </span>
            )}
          </div>
          <TablaInventario
            filas={filas}
            socio={socio}
            onAjustar={ubicacion?.tipo === "LOCAL" ? setCelda : undefined}
          />
          <p className="mt-2 text-xs text-brand-muted">
            {ubicacion?.tipo === "LOCAL"
              ? (
                  <span className="max-md:hidden">Toca un número para corregir la existencia.</span>
                )
              : ubicacion
                ? "Incluye lo que hay en sus eventos abiertos. Las correcciones se hacen en el Local."
                : "Elige el Local para poder corregir existencias."}
          </p>
        </>
      ) : (
        <Vacio
          titulo={socio !== "AMBOS" && socio === propio ? "No tienes pares aquí" : "Sin pares aquí"}
          texto={
            busqueda.trim()
              ? `Ningún modelo con existencia coincide con “${busqueda.trim()}”.`
              : "Registra mercancía en Entradas para verla en el inventario."
          }
        />
      )}

      <TituloSeccion icono={History} className="mt-10 mb-3">
        Últimos ajustes
      </TituloSeccion>
      <AlertaError mensaje={ajustes.error} className="mb-3" />
      {ajustes.cargando && !ajustes.datos ? <Cargando filas={2} /> : <UltimosAjustes ajustes={ajustes.datos ?? []} />}

      <Modal abierto={celda !== null} onCerrar={() => setCelda(null)} titulo="Ajustar existencia">
        {celda && ubicacion && (
          <FormAjuste
            key={`${celda.modelo.id}-${celda.talla}-${celda.socio}`}
            celda={celda}
            ubicacion={ubicacion}
            onListo={(antes, despues) => {
              setCelda(null);
              mostrar(`Existencia ajustada de ${antes} a ${despues}`);
              inventario.recargar();
              ajustes.recargar();
            }}
          />
        )}
      </Modal>

      <Toast toast={toast} onCerrar={cerrar} />
    </AppShell>
  );
}
