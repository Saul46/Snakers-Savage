"use client";

import React, { useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Ellipsis, LogOut } from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import { iniciales, NOMBRE_ROL } from "@/lib/format";
import { esRutaActiva, inicioSegunRol, rutasVisibles, type RutaNav } from "@/lib/rutas";
import { Marca } from "./Marca";

/** Menú lateral de escritorio. */
function MenuLateral() {
  const pathname = usePathname();
  const { user, esSocio, logout } = useAuth();

  return (
    <aside className="fixed inset-y-0 left-0 z-40 hidden w-64 flex-col border-r border-brand-border bg-brand-surface md:flex">
      <Link href={inicioSegunRol(esSocio)} className="mx-6 mt-7 mb-8 block w-fit">
        <Marca className="text-xl" />
      </Link>

      <nav aria-label="Principal" className="flex flex-1 flex-col gap-1 overflow-y-auto px-3">
        {rutasVisibles(esSocio).map((ruta) => {
          const Icon = ruta.icon;
          const activo = esRutaActiva(ruta.href, pathname);
          return (
            <Link
              key={ruta.href}
              href={ruta.href}
              aria-current={activo ? "page" : undefined}
              className={`flex items-center gap-3 rounded-lg px-3.5 py-2.5 text-[15px] transition ${
                activo
                  ? "bg-brand-primary-suave font-semibold text-brand-primary"
                  : "font-medium text-brand-muted hover:bg-brand-raised hover:text-brand-text"
              }`}
            >
              <Icon className="h-5 w-5 shrink-0" />
              <span className="flex-1 truncate">{ruta.label}</span>
            </Link>
          );
        })}
      </nav>

      <div className="m-3 flex items-center gap-3 rounded-2xl bg-brand-raised p-3">
        <span className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-brand-primary font-bold text-brand-on-primary">
          {iniciales(user?.nombre)}
        </span>
        <div className="min-w-0 flex-1">
          <p className="truncate text-sm font-semibold">{user?.nombre ?? "…"}</p>
          <p className="text-xs text-brand-muted">{user ? NOMBRE_ROL[user.rol] : ""}</p>
        </div>
        <button
          type="button"
          onClick={logout}
          title="Cerrar sesión"
          aria-label="Cerrar sesión"
          className="rounded-xl p-2 text-brand-muted transition hover:bg-brand-border hover:text-brand-text"
        >
          <LogOut className="h-4 w-4" />
        </button>
      </div>
    </aside>
  );
}

function BotonBarra({
  icon: Icon,
  texto,
  activo,
}: {
  icon: RutaNav["icon"];
  texto: string;
  activo: boolean;
}) {
  return (
    <>
      <span
        className={`grid h-8 w-10 place-items-center rounded-full transition ${
          activo ? "bg-brand-primary-suave text-brand-primary" : "text-brand-muted"
        }`}
      >
        <Icon className="h-[18px] w-[18px]" />
      </span>
      <span className={`max-w-full truncate text-[11px] leading-none ${activo ? "font-bold text-brand-primary" : "font-medium text-brand-muted"}`}>
        {texto}
      </span>
    </>
  );
}

/** Barra inferior para celular. Al socio le caben 5 rutas; el resto va en "Más". */
function BarraInferior() {
  const pathname = usePathname();
  const { esSocio } = useAuth();
  const [masAbierto, setMasAbierto] = useState(false);
  const todas = rutasVisibles(esSocio);
  const enBarra = esSocio ? todas.filter((r) => !r.masMenu) : todas;
  const enMas = esSocio ? todas.filter((r) => r.masMenu) : [];
  if (todas.length < 2) return null;
  const masActivo = enMas.some((r) => esRutaActiva(r.href, pathname));

  return (
    <>
      {masAbierto && (
        <div className="fixed inset-0 z-40 md:hidden" onClick={() => setMasAbierto(false)}>
          <nav
            aria-label="Más secciones"
            onClick={(e) => e.stopPropagation()}
            className="safe-bottom absolute inset-x-2 bottom-20 rounded-2xl border border-brand-border bg-brand-surface p-2 shadow-2xl"
          >
            {enMas.map((ruta) => {
              const Icon = ruta.icon;
              const activo = esRutaActiva(ruta.href, pathname);
              return (
                <Link
                  key={ruta.href}
                  href={ruta.href}
                  onClick={() => setMasAbierto(false)}
                  aria-current={activo ? "page" : undefined}
                  className={`flex items-center gap-3 rounded-xl px-4 py-3 text-[15px] ${
                    activo ? "bg-brand-primary-suave font-semibold text-brand-primary" : "font-medium"
                  }`}
                >
                  <Icon className="h-5 w-5 shrink-0" />
                  {ruta.label}
                </Link>
              );
            })}
          </nav>
        </div>
      )}
      <nav
        aria-label="Principal"
        className="safe-bottom fixed inset-x-0 bottom-0 z-40 border-t border-brand-border bg-brand-surface/95 px-1.5 pt-1.5 backdrop-blur md:hidden"
      >
        <div className="flex items-stretch justify-around gap-0.5">
          {enBarra.map((ruta) => {
            const activo = esRutaActiva(ruta.href, pathname);
            return (
              <Link
                key={ruta.href}
                href={ruta.href}
                aria-current={activo ? "page" : undefined}
                className="flex min-w-0 flex-1 flex-col items-center gap-1 rounded-xl py-1"
              >
                <BotonBarra icon={ruta.icon} texto={ruta.labelCorto} activo={activo} />
              </Link>
            );
          })}
          {enMas.length > 0 && (
            <button
              type="button"
              onClick={() => setMasAbierto((v) => !v)}
              aria-expanded={masAbierto}
              aria-label="Más secciones"
              className="flex min-w-0 flex-1 flex-col items-center gap-1 rounded-xl py-1"
            >
              <BotonBarra icon={Ellipsis} texto="Más" activo={masActivo || masAbierto} />
            </button>
          )}
        </div>
      </nav>
    </>
  );
}

/** Marco de todas las páginas: menú lateral (escritorio), encabezado, contenido y barra inferior (celular). */
export function AppShell({
  title,
  subtitle,
  acciones,
  children,
}: {
  title: string;
  subtitle?: React.ReactNode;
  acciones?: React.ReactNode;
  children: React.ReactNode;
}) {
  const { user, logout } = useAuth();

  // Mientras se lee la sesión (o se redirige a /login) no se pinta nada
  if (!user) return <div className="min-h-screen bg-brand-bg" />;

  return (
    <div className="min-h-screen bg-brand-bg">
      <MenuLateral />

      <div className="flex min-h-screen flex-col pb-28 md:pb-10 md:pl-64">
        <header className="sticky top-0 z-30 border-b border-brand-border/60 bg-brand-bg/85 backdrop-blur-md md:border-none">
          <div className="mx-auto flex max-w-5xl items-center gap-3 px-4 pt-4 pb-3 md:px-8 md:pt-8 md:pb-5">
            <div className="min-w-0 flex-1">
              <h1 className="truncate font-display text-2xl font-bold tracking-tight md:text-3xl">{title}</h1>
              {subtitle && <p className="mt-0.5 truncate text-sm text-brand-muted">{subtitle}</p>}
            </div>
            <div className="flex shrink-0 items-center gap-2">
              {acciones}
              <button
                type="button"
                onClick={logout}
                title="Cerrar sesión"
                aria-label="Cerrar sesión"
                className="rounded-xl p-2.5 text-brand-muted hover:bg-brand-raised md:hidden"
              >
                <LogOut className="h-4 w-4" />
              </button>
            </div>
          </div>
        </header>

        <main className="mx-auto w-full max-w-5xl flex-1 px-4 pt-4 md:px-8">{children}</main>
      </div>

      <BarraInferior />
    </div>
  );
}
