"use client";

import { useCallback, useEffect, useState, useSyncExternalStore } from "react";
import { api, mensajeError } from "./api";

// ---------------------------------------------------------------------------
// useHoy: fecha local "YYYY-MM-DD" del navegador. En el servidor (prerender) es null,
// así la hidratación no choca y no hace falta setState dentro de un efecto.
// ---------------------------------------------------------------------------
function hoyISO(): string {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

function suscribirReloj(alCambiar: () => void) {
  const id = window.setInterval(alCambiar, 60_000); // detecta el cambio de día
  return () => window.clearInterval(id);
}

export function useHoy(): string | null {
  return useSyncExternalStore(suscribirReloj, hoyISO, () => null);
}

// ---------------------------------------------------------------------------
// useApi: GET declarativo. Recarga cuando cambia la URL o al llamar recargar().
// Mientras recarga conserva los datos anteriores. url = null → no consulta.
// ---------------------------------------------------------------------------
interface EstadoApi<T> {
  clave: string;
  datos?: T;
  error: string | null;
}

export function useApi<T>(url: string | null) {
  const [recarga, setRecarga] = useState(0);
  const [estado, setEstado] = useState<EstadoApi<T> | null>(null);
  const clave = url === null ? null : `${url}#${recarga}`;

  useEffect(() => {
    if (url === null) return;
    let vigente = true;
    const claveSolicitud = `${url}#${recarga}`;
    api.get<T>(url).then(
      (datos) => {
        if (vigente) setEstado({ clave: claveSolicitud, datos, error: null });
      },
      (err) => {
        if (vigente) setEstado((prev) => ({ clave: claveSolicitud, datos: prev?.datos, error: mensajeError(err) }));
      }
    );
    return () => {
      vigente = false;
    };
  }, [url, recarga]);

  const recargar = useCallback(() => setRecarga((n) => n + 1), []);

  return {
    datos: estado?.datos,
    error: estado?.clave === clave ? estado.error : null,
    cargando: clave !== null && estado?.clave !== clave,
    recargar,
  };
}

// ---------------------------------------------------------------------------
// useToast: mensaje temporal de éxito/error.
// ---------------------------------------------------------------------------
export interface ToastData {
  texto: string;
  tipo: "exito" | "error";
}

export function useToast(duracionMs = 4500) {
  const [toast, setToast] = useState<ToastData | null>(null);

  useEffect(() => {
    if (!toast) return;
    const id = window.setTimeout(() => setToast(null), duracionMs);
    return () => window.clearTimeout(id);
  }, [toast, duracionMs]);

  const mostrar = useCallback((texto: string, tipo: ToastData["tipo"] = "exito") => setToast({ texto, tipo }), []);
  const cerrar = useCallback(() => setToast(null), []);
  return { toast, mostrar, cerrar };
}
