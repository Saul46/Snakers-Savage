// Sesión guardada en localStorage, expuesta como "store externo" para useSyncExternalStore.
import type { AuthUser } from "./types";

const TOKEN_KEY = "tenis_token";
const USER_KEY = "tenis_user";
const EVENTO_SESION = "tenis:sesion";

export interface Sesion {
  token: string;
  user: AuthUser;
}

const enNavegador = () => typeof window !== "undefined";

export function getToken(): string | null {
  return enNavegador() ? localStorage.getItem(TOKEN_KEY) : null;
}

function notificar() {
  window.dispatchEvent(new Event(EVENTO_SESION));
}

export function guardarSesion(token: string, user: AuthUser) {
  localStorage.setItem(TOKEN_KEY, token);
  localStorage.setItem(USER_KEY, JSON.stringify(user));
  notificar();
}

export function borrarSesion() {
  if (!enNavegador()) return;
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
  notificar();
}

/** Se suscribe a cambios de sesión en esta pestaña (evento propio) y en otras (evento storage). */
export function suscribirSesion(alCambiar: () => void) {
  window.addEventListener(EVENTO_SESION, alCambiar);
  window.addEventListener("storage", alCambiar);
  return () => {
    window.removeEventListener(EVENTO_SESION, alCambiar);
    window.removeEventListener("storage", alCambiar);
  };
}

/** Instantánea como texto (estable mientras no cambie la sesión). */
export function leerSesionCruda(): string {
  return `${localStorage.getItem(TOKEN_KEY) ?? ""}\n${localStorage.getItem(USER_KEY) ?? ""}`;
}

export function parsearSesion(cruda: string | null): Sesion | null {
  if (!cruda) return null;
  const separador = cruda.indexOf("\n");
  const token = cruda.slice(0, separador);
  const userJson = cruda.slice(separador + 1);
  if (!token || !userJson) return null;
  try {
    return { token, user: JSON.parse(userJson) as AuthUser };
  } catch {
    return null;
  }
}
