"use client";

import React, { useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Ellipsis, LogOut } from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import { iniciales, nombreRol } from "@/lib/format";
import { esRutaActiva, inicioSegunRol, rutasVisibles, type RutaNav } from "@/lib/rutas";
import { Marca, Sello } from "./Marca";
import { Modal } from "./ui";

/** Menú lateral de escritorio, en marino. La pestaña activa se funde con la página. */
function MenuLateral() {
  const pathname = usePathname();
  const { user, esSocio, logout } = useAuth();

  return (
    <aside className="fixed inset-y-0 left-0 z-40 hidden w-64 flex-col bg-brand-dark md:flex">
      {/* Resplandor azul, muy tenue */}
      <div
        aria-hidden
        className="pointer-events-none absolute inset-x-0 top-0 h-64 bg-[radial-gradient(120%_70%_at_20%_0%,rgba(31,95,214,0.45),transparent_70%)]"
      />
      <Link href={inicioSegunRol(esSocio)} className="relative mx-5 mt-7 mb-8 block w-fit">
        <Marca className="text-xl" claro />
      </Link>

      <nav aria-label="Principal" className="relative flex flex-1 flex-col gap-1 overflow-y-auto py-4 pl-3">
        {rutasVisibles(esSocio).map((ruta) => {
          const Icon = ruta.icon;
          const activo = esRutaActiva(ruta.href, pathname);
          return (
            <Link
              key={ruta.href}
              href={ruta.href}
              aria-current={activo ? "page" : undefined}
              className={`group relative flex items-center gap-3 py-3 pl-4 text-[15px] transition-colors ${
                activo
                  ? "rounded-l-2xl bg-brand-bg pr-4 font-bold text-brand-dark"
                  : "mr-3 rounded-2xl pr-3 font-medium text-white/75 hover:bg-white/[0.08] hover:text-white"
              }`}
            >
              {activo && (
                <>
                  <span
                    aria-hidden
                    className="absolute -top-4 right-0 h-4 w-4 bg-[radial-gradient(circle_at_0_0,transparent_1rem,var(--brand-bg)_1rem)]"
                  />
                  <span
                    aria-hidden
                    className="absolute right-0 -bottom-4 h-4 w-4 bg-[radial-gradient(circle_at_0_100%,transparent_1rem,var(--brand-bg)_1rem)]"
                  />
                </>
              )}
              <Icon className={`h-5 w-5 shrink-0 ${activo ? "text-brand-primary" : "text-white/60 group-hover:text-white"}`} />
              <span className="flex-1 truncate">{ruta.label}</span>
            </Link>
          );
        })}
      </nav>

      <div className="relative m-3 flex items-center gap-3 rounded-2xl bg-white/[0.08] p-3">
        <span className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-brand-accent font-display font-extrabold text-brand-dark">
          {iniciales(user?.nombre)}
        </span>
        <div className="min-w-0 flex-1">
          <p className="truncate text-sm font-semibold text-white">{user?.nombre ?? "…"}</p>
          <p className="text-xs text-white/65">{user ? nombreRol(user) : ""}</p>
        </div>
        <button
          type="button"
          onClick={logout}
          title="Cerrar sesión"
          aria-label="Cerrar sesión"
          className="rounded-xl p-2 text-white/70 transition hover:bg-white/10 hover:text-white"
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
        className={`grid h-8 w-12 place-items-center rounded-full transition ${
          activo ? "bg-brand-dark text-white" : "text-brand-muted"
        }`}
      >
        <Icon className="h-[18px] w-[18px]" />
      </span>
      <span className={`max-w-full truncate text-[11px] leading-none ${activo ? "font-bold text-brand-dark" : "font-medium text-brand-muted"}`}>
        {texto}
      </span>
    </>
  );
}

/** Quién entró y cerrar sesión. En celular vive en una ventana, para no tocarlo por error. */
function Cuenta() {
  const { user, logout } = useAuth();
  return (
    <div className="mt-4 flex items-center gap-3 border-t border-brand-border pt-4">
      <span className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-brand-accent font-display font-extrabold text-brand-dark">
        {iniciales(user?.nombre)}
      </span>
      <div className="min-w-0 flex-1">
        <p className="truncate font-semibold">{user?.nombre}</p>
        <p className="truncate text-xs text-brand-muted">
          {user && nombreRol(user)}
          {user?.ubicacion && ` · ${user.ubicacion.nombre}`}
        </p>
      </div>
      <button type="button" onClick={logout} className="btn btn-neutro btn-chico !min-h-11">
        <LogOut className="h-4 w-4" /> Salir
      </button>
    </div>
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
      <Modal abierto={masAbierto} onCerrar={() => setMasAbierto(false)} titulo="Más">
        <nav aria-label="Más secciones" className="grid grid-cols-3 gap-2">
          {enMas.map((ruta) => {
            const Icon = ruta.icon;
            const activo = esRutaActiva(ruta.href, pathname);
            return (
              <Link
                key={ruta.href}
                href={ruta.href}
                onClick={() => setMasAbierto(false)}
                aria-current={activo ? "page" : undefined}
                className={`flex min-h-24 flex-col items-center justify-center gap-2 rounded-2xl text-sm font-semibold active:scale-[0.98] ${
                  activo ? "bg-brand-dark text-white" : "bg-brand-bg text-brand-dark"
                }`}
              >
                <Icon className={`h-6 w-6 ${activo ? "text-brand-accent" : "text-brand-primary"}`} />
                {ruta.labelCorto}
              </Link>
            );
          })}
        </nav>
        <Cuenta />
      </Modal>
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
  subtitleMovil,
  acciones,
  children,
}: {
  title: string;
  subtitle?: React.ReactNode; // solo escritorio
  subtitleMovil?: React.ReactNode; // solo celular: nada más si dice algo que no se ve en la página
  acciones?: React.ReactNode;
  children: React.ReactNode;
}) {
  const { user, esSocio } = useAuth();
  const [cuentaAbierta, setCuentaAbierta] = useState(false);

  // Mientras se lee la sesión (o se redirige a /login) no se pinta nada
  if (!user) return <div className="min-h-screen bg-brand-bg" />;

  return (
    <div className="min-h-screen bg-brand-bg">
      <MenuLateral />

      <div className="flex min-h-screen flex-col pb-28 md:pb-10 md:pl-64">
        <header className="sticky top-0 z-30 border-b border-brand-border/60 bg-brand-bg/90 backdrop-blur-md md:border-none">
          <div className="mx-auto flex max-w-6xl items-center gap-3 px-4 py-2.5 max-md:min-h-16 md:px-8 md:pt-8 md:pb-5">
            <Link href={inicioSegunRol(esSocio)} aria-label="Inicio" className="shrink-0 md:hidden">
              <Sello />
            </Link>
            <div className="min-w-0 flex-1">
              <h1 className="truncate font-display text-xl leading-tight font-extrabold tracking-tight text-brand-dark md:text-[2rem]">{title}</h1>
              {subtitle && <p className="mt-0.5 truncate text-sm text-brand-muted max-md:hidden">{subtitle}</p>}
              {subtitleMovil && <p className="truncate text-xs text-brand-muted md:hidden">{subtitleMovil}</p>}
            </div>
            <div className="flex shrink-0 items-center gap-2">
              {acciones}
              {/* El socio tiene su cuenta en "Más"; el vendedor no tiene ese botón */}
              {!esSocio && (
                <button
                  type="button"
                  onClick={() => setCuentaAbierta(true)}
                  aria-label="Mi cuenta"
                  className="grid h-10 w-10 place-items-center rounded-full bg-brand-dark font-display text-sm font-extrabold text-white md:hidden"
                >
                  {iniciales(user.nombre)}
                </button>
              )}
            </div>
          </div>
        </header>

        <main className="mx-auto w-full max-w-6xl flex-1 px-4 pt-4 max-md:pt-3 md:px-8">{children}</main>
      </div>

      <BarraInferior />
      <Modal abierto={cuentaAbierta} onCerrar={() => setCuentaAbierta(false)} titulo="Mi cuenta">
        <Cuenta />
      </Modal>
    </div>
  );
}
