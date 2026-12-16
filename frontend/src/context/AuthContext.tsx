"use client";

import React, { createContext, useContext, useEffect, useMemo, useSyncExternalStore } from "react";
import { usePathname, useRouter } from "next/navigation";
import { api } from "@/lib/api";
import { borrarSesion, guardarSesion, leerSesionCruda, parsearSesion, suscribirSesion } from "@/lib/session";
import { inicioSegunRol, RUTAS_SOLO_SOCIO } from "@/lib/rutas";
import type { AuthUser } from "@/lib/types";

interface AuthContextType {
  user: AuthUser | null;
  token: string | null;
  /** true si el usuario es socio (rol ADMIN) */
  esSocio: boolean;
  /** false durante el prerender/hidratación, true cuando ya se leyó localStorage */
  initialized: boolean;
  login: (token: string, userData: AuthUser) => void;
  logout: () => void;
}

const AuthContext = createContext<AuthContextType>({
  user: null,
  token: null,
  esSocio: false,
  initialized: false,
  login: () => {},
  logout: () => {},
});

export const AuthProvider = ({ children }: { children: React.ReactNode }) => {
  const router = useRouter();
  const pathname = usePathname();

  // La sesión vive en localStorage; useSyncExternalStore la lee sin setState en efectos
  // y devuelve null en el servidor para que la hidratación coincida.
  const cruda = useSyncExternalStore(suscribirSesion, leerSesionCruda, () => null);
  const initialized = cruda !== null;
  const sesion = useMemo(() => parsearSesion(cruda), [cruda]);
  const user = sesion?.user ?? null;
  const token = sesion?.token ?? null;
  const esSocio = user?.rol === "ADMIN";

  useEffect(() => {
    if (!initialized) return;
    if (!user && pathname !== "/login") {
      router.replace("/login");
    } else if (user && pathname === "/login") {
      router.replace(inicioSegunRol(esSocio));
    } else if (user && !esSocio && RUTAS_SOLO_SOCIO.includes(pathname)) {
      router.replace("/vender");
    }
  }, [user, esSocio, pathname, initialized, router]);

  // Revalida la sesión con el servidor al cargar y al volver a la pestaña: si el usuario fue desactivado,
  // /auth/me responde 401 y api.ts borra la sesión (→ /login). Si cambió su ubicación o socio, se actualiza.
  useEffect(() => {
    if (!token) return;
    let vigente = true;
    const revalidar = () => {
      api.get<AuthUser>("/auth/me").then(
        (fresco) => {
          if (vigente && JSON.stringify(fresco) !== JSON.stringify(user)) guardarSesion(token, fresco);
        },
        () => {} // 401 ya cerró la sesión; otros errores (sin red) no deben sacar al usuario
      );
    };
    revalidar();
    const alVolver = () => {
      if (document.visibilityState === "visible") revalidar();
    };
    document.addEventListener("visibilitychange", alVolver);
    return () => {
      vigente = false;
      document.removeEventListener("visibilitychange", alVolver);
    };
    // `user` se omite a propósito: revalidar solo cuando cambia el token, no cada vez que se actualiza el usuario
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token]);

  const value = useMemo<AuthContextType>(
    () => ({
      user,
      token,
      esSocio,
      initialized,
      login: (jwtToken, userData) => {
        guardarSesion(jwtToken, userData);
        router.replace(inicioSegunRol(userData.rol === "ADMIN"));
      },
      logout: () => {
        borrarSesion();
        router.replace("/login");
      },
    }),
    [user, token, esSocio, initialized, router]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
};

export const useAuth = () => useContext(AuthContext);
