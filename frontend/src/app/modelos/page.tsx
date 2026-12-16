"use client";

import React, { useState } from "react";
import { Camera, Plus, Power, Search } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { FotoModelo } from "@/components/FotoModelo";
import { AlertaError, Campo, Cargando, Insignia, Modal, Toast, useConfirmar, Vacio } from "@/components/ui";
import { useAuth } from "@/context/AuthContext";
import { api, conQuery, mensajeError } from "@/lib/api";
import { formatMXN } from "@/lib/format";
import { reducirFoto } from "@/lib/imagen";
import { useApi, useToast } from "@/lib/hooks";
import type { Modelo, ModeloIn } from "@/lib/types";

/** Modal para crear o editar un modelo y su foto. `modelo` null = nuevo. */
function FormModelo({
  modelo,
  onGuardado,
  onAlternarActivo,
}: {
  modelo: Modelo | null;
  onGuardado: (m: Modelo, mensaje: string) => void;
  onAlternarActivo: (m: Modelo) => void;
}) {
  const [form, setForm] = useState<ModeloIn>({
    marca: modelo?.marca ?? "",
    nombre: modelo?.nombre ?? "",
    precio_local: modelo ? String(Number(modelo.precio_local)) : "",
  });
  const [foto, setFoto] = useState<File | null>(null);
  const [vistaPrevia, setVistaPrevia] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [guardando, setGuardando] = useState(false);
  // Si el modelo nuevo ya se creó pero la foto falló, el reintento edita ese modelo en vez de crearlo otra vez
  const [creado, setCreado] = useState<Modelo | null>(null);
  const existente = modelo ?? creado;

  const cambiar = (campo: keyof ModeloIn) => (e: React.ChangeEvent<HTMLInputElement>) =>
    setForm({ ...form, [campo]: e.target.value });

  const elegirFoto = (e: React.ChangeEvent<HTMLInputElement>) => {
    const archivo = e.target.files?.[0] ?? null;
    if (vistaPrevia) URL.revokeObjectURL(vistaPrevia);
    setFoto(archivo);
    setVistaPrevia(archivo ? URL.createObjectURL(archivo) : null);
  };

  const guardar = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setGuardando(true);
    let guardado: Modelo | null = null;
    try {
      guardado = existente
        ? await api.put<Modelo>(`/modelos/${existente.id}`, form)
        : await api.post<Modelo>("/modelos", form);
      if (!modelo) setCreado(guardado);
      if (foto) guardado = await api.subir<Modelo>(`/modelos/${guardado.id}/foto`, "archivo", await reducirFoto(foto));
      onGuardado(guardado, modelo ? "Modelo actualizado" : `${guardado.marca} ${guardado.nombre} quedó en el catálogo`);
    } catch (err) {
      // Si el modelo se guardó pero la foto falló, se avisa sin perder lo guardado
      setError(
        guardado && foto
          ? `El modelo se guardó, pero la foto no: ${mensajeError(err)}`
          : mensajeError(err, "No se pudo guardar el modelo")
      );
    } finally {
      setGuardando(false);
    }
  };

  const tieneFoto = Boolean(vistaPrevia || modelo?.foto_url);

  return (
    <form onSubmit={guardar} className="space-y-4">
      <label className="group relative block cursor-pointer overflow-hidden rounded-2xl">
        {vistaPrevia ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img src={vistaPrevia} alt="Foto nueva" className="aspect-[4/3] w-full bg-brand-raised object-cover" />
        ) : (
          <FotoModelo
            modelo={{ marca: form.marca || "?", nombre: form.nombre, foto_url: modelo?.foto_url ?? null }}
            className="aspect-[4/3] w-full"
          />
        )}
        <span className="absolute right-3 bottom-3 inline-flex items-center gap-1.5 rounded-full bg-black/70 px-3 py-1.5 text-xs font-bold text-white transition group-hover:bg-black/85">
          <Camera className="h-3.5 w-3.5" />
          {tieneFoto ? "Cambiar foto" : "Agregar foto"}
        </span>
        <input type="file" accept="image/*" capture="environment" onChange={elegirFoto} className="sr-only" />
      </label>

      <Campo etiqueta="Marca">
        <input required maxLength={60} value={form.marca} onChange={cambiar("marca")} className="campo" placeholder="Nike" />
      </Campo>
      <Campo etiqueta="Modelo y color">
        <input
          required
          maxLength={100}
          value={form.nombre}
          onChange={cambiar("nombre")}
          className="campo"
          placeholder="Cushlon Blanco/Cremita"
        />
      </Campo>
      <Campo etiqueta="Precio en el Local" ayuda="El precio de tianguis es uno solo para todos y se configura aparte.">
        <input
          required
          type="number"
          inputMode="decimal"
          min="0.01"
          step="0.01"
          value={form.precio_local}
          onChange={cambiar("precio_local")}
          className="campo cifra"
          placeholder="1299"
        />
      </Campo>

      <AlertaError mensaje={error} />
      <button type="submit" disabled={guardando} className="btn btn-primario w-full">
        {guardando ? "Guardando…" : existente ? "Guardar cambios" : "Crear modelo"}
      </button>
      {modelo && (
        <button
          type="button"
          onClick={() => onAlternarActivo(modelo)}
          className={`btn w-full ${modelo.activo ? "btn-peligro" : "btn-neutro"}`}
        >
          <Power className="h-4 w-4" />
          {modelo.activo ? "Desactivar modelo" : "Reactivar modelo"}
        </button>
      )}
    </form>
  );
}

export default function ModelosPage() {
  const { esSocio } = useAuth();
  const [busqueda, setBusqueda] = useState("");
  const [verDesactivados, setVerDesactivados] = useState(false);
  const modelos = useApi<Modelo[]>(
    esSocio ? conQuery("/modelos", { activos: !verDesactivados, q: busqueda.trim() }) : null
  );
  const { toast, mostrar, cerrar } = useToast();
  const { confirmar, dialogo } = useConfirmar();
  // undefined = cerrado, null = nuevo, Modelo = editar
  const [editando, setEditando] = useState<Modelo | null | undefined>(undefined);

  const alternarActivo = async (m: Modelo) => {
    if (m.activo) {
      const ok = await confirmar({
        titulo: `¿Desactivar ${m.marca} ${m.nombre}?`,
        texto: "Dejará de aparecer para vender y en las entradas. Su historial se conserva y puedes reactivarlo.",
        confirmar: "Desactivar",
        peligro: true,
      });
      if (!ok) return;
    }
    try {
      await api.post(`/modelos/${m.id}/${m.activo ? "desactivar" : "activar"}`);
      mostrar(m.activo ? "Modelo desactivado" : "Modelo activo de nuevo");
      setEditando(undefined);
      modelos.recargar();
    } catch (err) {
      mostrar(mensajeError(err), "error");
    }
  };

  const lista = modelos.datos ?? [];

  return (
    <AppShell
      title="Modelos"
      subtitle="Catálogo de tenis con foto y precio"
      acciones={
        <button type="button" onClick={() => setEditando(null)} className="btn btn-primario" aria-label="Nuevo modelo">
          <Plus className="h-4 w-4" />
          <span className="hidden sm:inline">Nuevo modelo</span>
        </button>
      }
    >
      <div className="mb-4 flex flex-col gap-3 sm:flex-row sm:items-center">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-brand-muted" />
          <input
            type="search"
            value={busqueda}
            onChange={(e) => setBusqueda(e.target.value)}
            placeholder="Buscar marca o modelo"
            aria-label="Buscar modelo"
            className="campo pl-10"
          />
        </div>
        <label className="flex cursor-pointer items-center gap-2 text-sm font-semibold text-brand-muted select-none">
          <input
            type="checkbox"
            checked={verDesactivados}
            onChange={(e) => setVerDesactivados(e.target.checked)}
            className="h-4 w-4 accent-brand-primary"
          />
          Mostrar desactivados
        </label>
      </div>

      <AlertaError mensaje={modelos.error} className="mb-4" />
      {modelos.cargando && !modelos.datos ? (
        <Cargando filas={4} />
      ) : lista.length > 0 ? (
        <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
          {lista.map((m) => (
            <li key={m.id}>
              <button
                type="button"
                onClick={() => setEditando(m)}
                className={`tarjeta block w-full overflow-hidden text-left transition hover:border-brand-primary/60 ${
                  m.activo ? "" : "opacity-55"
                }`}
              >
                <FotoModelo modelo={m} className="aspect-square w-full" />
                <div className="p-3">
                  <p className="text-xs font-semibold tracking-wide text-brand-muted uppercase">{m.marca}</p>
                  <p className="mt-0.5 line-clamp-2 leading-snug font-bold break-words">{m.nombre}</p>
                  <div className="mt-2 flex flex-wrap items-center gap-1.5">
                    <span className="cifra font-bold text-brand-primary">{formatMXN(m.precio_local)}</span>
                    {!m.activo && <Insignia tono="apagado">Desactivado</Insignia>}
                  </div>
                </div>
              </button>
            </li>
          ))}
        </ul>
      ) : busqueda.trim() ? (
        <Vacio titulo="Sin resultados" texto={`Ningún modelo coincide con “${busqueda.trim()}”.`} />
      ) : (
        <Vacio
          titulo={verDesactivados ? "Aún no hay modelos" : "Sin modelos activos"}
          texto={
            verDesactivados
              ? "Da de alta cada modelo por color con su foto y precio. Después registras la mercancía en Entradas."
              : "Da de alta un modelo nuevo, o marca “Mostrar desactivados” para ver los que diste de baja."
          }
          accion={
            <button type="button" onClick={() => setEditando(null)} className="btn btn-primario">
              <Plus className="h-4 w-4" />
              Nuevo modelo
            </button>
          }
        />
      )}

      <Modal
        abierto={editando !== undefined}
        onCerrar={() => setEditando(undefined)}
        titulo={editando ? "Editar modelo" : "Nuevo modelo"}
      >
        {editando !== undefined && (
          <FormModelo
            key={editando?.id ?? "nuevo"}
            modelo={editando}
            onGuardado={(_, mensaje) => {
              setEditando(undefined);
              mostrar(mensaje);
              modelos.recargar();
            }}
            onAlternarActivo={alternarActivo}
          />
        )}
      </Modal>

      {dialogo}
      <Toast toast={toast} onCerrar={cerrar} />
    </AppShell>
  );
}
