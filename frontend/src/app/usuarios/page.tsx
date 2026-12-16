"use client";

import React, { useState } from "react";
import { KeyRound, MapPin, Plus, UserCheck, UserX } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { AlertaError, Campo, Cargando, Insignia, InsigniaSocio, Modal, Toast, useConfirmar, Vacio } from "@/components/ui";
import { useAuth } from "@/context/AuthContext";
import { api, mensajeError } from "@/lib/api";
import { NOMBRE_ROL } from "@/lib/format";
import { useApi, useToast } from "@/lib/hooks";
import type { ClaveSocio, Rol, Ubicacion, Usuario, UsuarioCreate } from "@/lib/types";

const FORM_VACIO = { username: "", nombre: "", password: "", rol: "VENDEDOR" as Rol, socio: "NEGRO" as ClaveSocio, ubicacion: "" };

function FormNuevoUsuario({
  ubicaciones,
  onCreado,
}: {
  ubicaciones: Ubicacion[];
  onCreado: (u: Usuario) => void;
}) {
  const [form, setForm] = useState(FORM_VACIO);
  const [error, setError] = useState<string | null>(null);
  const [guardando, setGuardando] = useState(false);
  const cambiar = (campo: keyof typeof FORM_VACIO) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
    setForm({ ...form, [campo]: e.target.value });

  const guardar = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    const datos: UsuarioCreate = {
      username: form.username,
      nombre: form.nombre,
      password: form.password,
      rol: form.rol,
      socio_clave: form.rol === "ADMIN" ? form.socio : null,
      ubicacion_id: form.rol === "VENDEDOR" && form.ubicacion ? Number(form.ubicacion) : null,
    };
    setGuardando(true);
    try {
      onCreado(await api.post<Usuario>("/auth/users", datos));
      setForm(FORM_VACIO);
    } catch (err) {
      setError(mensajeError(err, "No se pudo crear el usuario"));
    } finally {
      setGuardando(false);
    }
  };

  return (
    <form onSubmit={guardar} className="space-y-4">
      <div className="grid grid-cols-2 gap-2 rounded-xl bg-brand-bg p-1" role="radiogroup" aria-label="Tipo de usuario">
        {(["VENDEDOR", "ADMIN"] as Rol[]).map((rol) => (
          <button
            key={rol}
            type="button"
            role="radio"
            aria-checked={form.rol === rol}
            onClick={() => setForm({ ...form, rol })}
            className={`rounded-lg py-2 text-sm font-bold transition ${
              form.rol === rol ? "bg-brand-primary text-black" : "text-brand-muted hover:text-brand-text"
            }`}
          >
            {NOMBRE_ROL[rol]}
          </button>
        ))}
      </div>

      <Campo etiqueta="Nombre">
        <input required minLength={2} value={form.nombre} onChange={cambiar("nombre")} className="campo" placeholder="Ana López" />
      </Campo>
      <Campo etiqueta="Usuario" ayuda="Minúsculas, números, punto o guion bajo. De 3 a 30 caracteres.">
        <input
          required
          autoCapitalize="none"
          value={form.username}
          onChange={cambiar("username")}
          className="campo"
          placeholder="ana"
        />
      </Campo>
      <Campo etiqueta="Contraseña" ayuda="Mínimo 6 caracteres.">
        <input required minLength={6} type="text" value={form.password} onChange={cambiar("password")} className="campo" />
      </Campo>

      {form.rol === "ADMIN" ? (
        <Campo etiqueta="Socio">
          <select value={form.socio} onChange={cambiar("socio")} className="campo">
            <option value="NEGRO">Negro</option>
            <option value="VERDE">Verde</option>
          </select>
        </Campo>
      ) : (
        <Campo etiqueta="Lugar de venta">
          <select required value={form.ubicacion} onChange={cambiar("ubicacion")} className="campo">
            <option value="" disabled>
              Elige dónde vende
            </option>
            {ubicaciones
              .filter((u) => u.activa)
              .map((u) => (
                <option key={u.id} value={u.id}>
                  {u.nombre}
                </option>
              ))}
          </select>
        </Campo>
      )}

      <AlertaError mensaje={error} />
      <button type="submit" disabled={guardando} className="btn btn-primario w-full">
        {guardando ? "Guardando…" : "Crear usuario"}
      </button>
    </form>
  );
}

function FormPassword({ usuario, onListo }: { usuario: Usuario; onListo: () => void }) {
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [guardando, setGuardando] = useState(false);

  const guardar = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setGuardando(true);
    try {
      await api.put(`/auth/users/${usuario.id}/password`, { password_nueva: password });
      onListo();
    } catch (err) {
      setError(mensajeError(err, "No se pudo cambiar la contraseña"));
    } finally {
      setGuardando(false);
    }
  };

  return (
    <form onSubmit={guardar} className="space-y-4">
      <Campo etiqueta={`Nueva contraseña para ${usuario.nombre}`} ayuda="Mínimo 6 caracteres. Compártela en persona.">
        <input required minLength={6} type="text" value={password} onChange={(e) => setPassword(e.target.value)} className="campo" />
      </Campo>
      <AlertaError mensaje={error} />
      <button type="submit" disabled={guardando} className="btn btn-primario w-full">
        {guardando ? "Guardando…" : "Guardar contraseña"}
      </button>
    </form>
  );
}

export default function UsuariosPage() {
  const { user, esSocio } = useAuth();
  const usuarios = useApi<Usuario[]>(esSocio ? "/auth/users" : null);
  const ubicaciones = useApi<Ubicacion[]>(esSocio ? "/ubicaciones" : null);
  const { toast, mostrar, cerrar } = useToast();
  const { confirmar, dialogo } = useConfirmar();
  const [creando, setCreando] = useState(false);
  const [cambiandoPassword, setCambiandoPassword] = useState<Usuario | null>(null);

  const alternarActivo = async (u: Usuario) => {
    if (u.activo) {
      const ok = await confirmar({
        titulo: `¿Desactivar a ${u.nombre}?`,
        texto: "Ya no podrá entrar y su sesión abierta se cerrará. Puedes reactivarlo cuando quieras.",
        confirmar: "Desactivar",
        peligro: true,
      });
      if (!ok) return;
    }
    try {
      if (u.activo) await api.del(`/auth/users/${u.id}`);
      else await api.post(`/auth/users/${u.id}/activate`);
      mostrar(u.activo ? `${u.nombre} quedó desactivado` : `${u.nombre} está activo de nuevo`);
      usuarios.recargar();
    } catch (err) {
      mostrar(mensajeError(err), "error");
    }
  };

  return (
    <AppShell
      title="Usuarios"
      subtitle="Quién puede entrar y dónde vende"
      acciones={
        <button type="button" onClick={() => setCreando(true)} className="btn btn-primario" aria-label="Nuevo usuario">
          <Plus className="h-4 w-4" />
          <span className="hidden sm:inline">Nuevo usuario</span>
        </button>
      }
    >
      <AlertaError mensaje={usuarios.error} className="mb-4" />
      {usuarios.cargando && !usuarios.datos ? (
        <Cargando />
      ) : usuarios.datos && usuarios.datos.length > 0 ? (
        <ul className="grid gap-3">
          {usuarios.datos.map((u) => (
            <li key={u.id} className={`tarjeta flex flex-col gap-3 p-4 sm:flex-row sm:items-center ${u.activo ? "" : "opacity-55"}`}>
              <div className="min-w-0 flex-1">
                <p className="font-bold break-words">
                  {u.nombre} <span className="font-normal text-brand-muted">@{u.username}</span>
                </p>
                <div className="mt-1.5 flex flex-wrap items-center gap-1.5">
                  <Insignia>{NOMBRE_ROL[u.rol]}</Insignia>
                  {u.socio && <InsigniaSocio clave={u.socio.clave} />}
                  {u.ubicacion && (
                    <Insignia>
                      <MapPin className="h-3 w-3" />
                      {u.ubicacion.nombre}
                    </Insignia>
                  )}
                  <Insignia tono={u.activo ? "exito" : "apagado"}>{u.activo ? "Activo" : "Inactivo"}</Insignia>
                </div>
              </div>
              <div className="flex gap-2 sm:shrink-0">
                <button type="button" onClick={() => setCambiandoPassword(u)} className="btn btn-neutro btn-chico flex-1 sm:flex-none">
                  <KeyRound className="h-3.5 w-3.5" />
                  Contraseña
                </button>
                {u.id !== user?.id && (
                  <button
                    type="button"
                    onClick={() => alternarActivo(u)}
                    className={`btn btn-chico flex-1 sm:flex-none ${u.activo ? "btn-peligro" : "btn-neutro"}`}
                  >
                    {u.activo ? <UserX className="h-3.5 w-3.5" /> : <UserCheck className="h-3.5 w-3.5" />}
                    {u.activo ? "Desactivar" : "Reactivar"}
                  </button>
                )}
              </div>
            </li>
          ))}
        </ul>
      ) : (
        <Vacio titulo="Sin usuarios" texto="Crea el primero con el botón Nuevo usuario." />
      )}

      <Modal abierto={creando} onCerrar={() => setCreando(false)} titulo="Nuevo usuario">
        <FormNuevoUsuario
          ubicaciones={ubicaciones.datos ?? []}
          onCreado={(u) => {
            setCreando(false);
            mostrar(`${u.nombre} ya puede entrar como @${u.username}`);
            usuarios.recargar();
          }}
        />
      </Modal>

      <Modal abierto={cambiandoPassword !== null} onCerrar={() => setCambiandoPassword(null)} titulo="Restablecer contraseña">
        {cambiandoPassword && (
          <FormPassword
            usuario={cambiandoPassword}
            onListo={() => {
              mostrar(`Contraseña de ${cambiandoPassword.nombre} actualizada`);
              setCambiandoPassword(null);
            }}
          />
        )}
      </Modal>

      {dialogo}
      <Toast toast={toast} onCerrar={cerrar} />
    </AppShell>
  );
}
