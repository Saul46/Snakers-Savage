"use client";

import React, { useState } from "react";
import { Eye, EyeOff, LogIn } from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import { Suela } from "@/components/Dibujos";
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
    <div className="flex min-h-screen flex-col bg-brand-dark md:flex-row">
      <section className="relative flex flex-col justify-between overflow-hidden px-7 pt-12 pb-20 text-white md:w-[46%] md:p-14">
        <div
          aria-hidden
          className="pointer-events-none absolute inset-0 bg-[radial-gradient(90%_60%_at_15%_0%,rgba(31,95,214,0.55),transparent_70%)]"
        />
        <Suela className="pointer-events-none absolute -top-12 -right-4 h-72 rotate-[24deg] text-brand-accent md:top-[42%] md:right-auto md:left-[58%] md:h-[27rem] md:-translate-x-1/2 md:-translate-y-1/2 md:rotate-[62deg]" />
        <Marca className="relative text-2xl md:text-3xl" claro />
        <div className="relative hidden max-w-[17rem] md:block lg:max-w-xs">
          <p className="font-display text-5xl leading-[1.05] font-extrabold tracking-tight">Cada par, con su dueño.</p>
          <p className="mt-4 text-white/75">Ventas, inventario y cortes del Local y de los tianguis, en un solo lugar.</p>
        </div>
      </section>

      <section className="relative z-10 -mt-8 flex flex-1 items-start justify-center rounded-t-[32px] bg-brand-bg px-5 pt-10 pb-10 md:mt-0 md:items-center md:rounded-t-none md:rounded-l-[40px] md:px-10">
        <div className="w-full max-w-sm">
          <h1 className="font-display text-3xl font-extrabold text-brand-dark">¡Hola de nuevo!</h1>
          <p className="mt-1 text-brand-muted">Entra con el usuario que te dieron los socios.</p>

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
