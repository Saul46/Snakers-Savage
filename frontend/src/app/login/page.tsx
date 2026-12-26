"use client";

import React, { useState } from "react";
import { Eye, EyeOff, LogIn } from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import { Marca } from "@/components/Marca";
import { AlertaError } from "@/components/ui";
import { api, mensajeError } from "@/lib/api";
import type { LoginResponse } from "@/lib/types";

export default function LoginPage() {
  const { login } = useAuth();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [verPassword, setVerPassword] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [cargando, setCargando] = useState(false);

  const entrar = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setCargando(true);
    try {
      const data = await api.post<LoginResponse>("/auth/login", { username, password });
      login(data.access_token, data.user);
    } catch (err) {
      setError(mensajeError(err, "Usuario o contraseña incorrectos"));
    } finally {
      setCargando(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col md:flex-row">
      <section className="relative flex flex-col justify-between overflow-hidden px-7 pt-12 pb-10 md:w-[46%] md:bg-brand-text md:p-14">
        <span className="md:hidden">
          <Marca className="text-2xl" />
        </span>
        <span className="hidden md:block">
          <Marca className="text-3xl" claro />
        </span>
        <div className="hidden md:block">
          <p className="max-w-sm font-display text-5xl leading-[1.05] font-bold tracking-tight text-white">Cada par, con su dueño.</p>
          <p className="mt-4 max-w-sm text-white/70">Ventas, inventario y cortes del Local y de los tianguis, en un solo lugar.</p>
        </div>
      </section>

      <section className="flex flex-1 items-start justify-center px-5 pb-10 md:items-center md:px-10">
        <div className="w-full max-w-sm">
          <h1 className="text-3xl font-bold">Entrar</h1>
          <p className="mt-1 text-brand-muted">Usa el usuario que te dieron los socios.</p>

          <form onSubmit={entrar} className="mt-8 space-y-4">
            <label className="block">
              <span className="etiqueta">Usuario</span>
              <input
                type="text"
                required
                autoFocus
                autoComplete="username"
                autoCapitalize="none"
                placeholder="tu usuario"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                className="campo !py-3"
              />
            </label>

            <label className="block">
              <span className="etiqueta">Contraseña</span>
              <span className="relative block">
                <input
                  type={verPassword ? "text" : "password"}
                  required
                  autoComplete="current-password"
                  placeholder="••••••••"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="campo !py-3 !pr-12"
                />
                <button
                  type="button"
                  onClick={() => setVerPassword(!verPassword)}
                  aria-label={verPassword ? "Ocultar contraseña" : "Mostrar contraseña"}
                  className="absolute top-1/2 right-2 -translate-y-1/2 rounded-lg p-2 text-brand-muted hover:text-brand-primary"
                >
                  {verPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </span>
            </label>

            <AlertaError mensaje={error} />

            <button type="submit" disabled={cargando} className="btn btn-primario w-full !py-3.5 text-base">
              <LogIn className="h-5 w-5" />
              {cargando ? "Entrando…" : "Entrar"}
            </button>
          </form>

          <p className="mt-8 text-center text-xs text-brand-muted">
            ¿Olvidaste tu contraseña? Pide a un socio que la restablezca.
          </p>
        </div>
      </section>
    </div>
  );
}
