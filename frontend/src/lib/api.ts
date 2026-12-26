// Cliente HTTP único para la API. Agrega el token, traduce errores y cierra la sesión ante un 401.
import { borrarSesion, getToken } from "./session";

// Producción (Docker + Caddy): NEXT_PUBLIC_API_URL="" → misma URL del sitio. Desarrollo: sin definir → :8001.
export const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8001";
const PREFIJO = "/api/v1";

export class ApiError extends Error {
  constructor(message: string, public status: number) {
    super(message);
    this.name = "ApiError";
  }
}

export type ValorQuery = string | number | boolean | null | undefined;

/** Construye "/ruta?a=1&b=2" omitiendo valores vacíos. */
export function conQuery(ruta: string, query?: Record<string, ValorQuery>): string {
  const params = new URLSearchParams();
  for (const [clave, valor] of Object.entries(query ?? {})) {
    if (valor !== null && valor !== undefined && valor !== "") params.set(clave, String(valor));
  }
  const qs = params.toString();
  return qs ? `${ruta}?${qs}` : ruta;
}

async function solicitar<T>(metodo: string, ruta: string, cuerpo?: unknown): Promise<T> {
  const headers = new Headers();
  const token = getToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  const esFormulario = cuerpo instanceof FormData;
  if (cuerpo !== undefined && !esFormulario) headers.set("Content-Type", "application/json");

  let res: Response;
  try {
    res = await fetch(`${API_BASE}${PREFIJO}${ruta}`, {
      method: metodo,
      headers,
      body: cuerpo === undefined ? undefined : esFormulario ? cuerpo : JSON.stringify(cuerpo),
    });
  } catch {
    throw new ApiError("No se pudo conectar con el servidor.", 0);
  }

  const datos: unknown = await res.json().catch(() => null);

  if (!res.ok) {
    if (res.status === 401 && !ruta.startsWith("/auth/login")) {
      borrarSesion(); // AuthProvider redirige a /login
    }
    const detalle = (datos as { detail?: unknown } | null)?.detail;
    const mensaje = typeof detalle === "string" ? detalle : `Error ${res.status} del servidor.`;
    throw new ApiError(mensaje, res.status);
  }
  return datos as T;
}

export const api = {
  get: <T>(ruta: string) => solicitar<T>("GET", ruta),
  post: <T>(ruta: string, cuerpo?: unknown) => solicitar<T>("POST", ruta, cuerpo ?? {}),
  put: <T>(ruta: string, cuerpo: unknown) => solicitar<T>("PUT", ruta, cuerpo),
  del: <T>(ruta: string) => solicitar<T>("DELETE", ruta),
  /** POST multipart con un solo archivo en `campo`. */
  subir: <T>(ruta: string, campo: string, archivo: File) => {
    const form = new FormData();
    form.append(campo, archivo);
    return solicitar<T>("POST", ruta, form);
  },
  descargar,
};

/** GET de un archivo (p. ej. el Excel): lo baja con el token y lo guarda con `nombre`. */
async function descargar(ruta: string, nombre: string): Promise<void> {
  const headers = new Headers();
  const token = getToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  let res: Response;
  try {
    res = await fetch(`${API_BASE}${PREFIJO}${ruta}`, { headers });
  } catch {
    throw new ApiError("No se pudo conectar con el servidor.", 0);
  }
  if (!res.ok) {
    if (res.status === 401) borrarSesion();
    const datos = (await res.json().catch(() => null)) as { detail?: unknown } | null;
    throw new ApiError(typeof datos?.detail === "string" ? datos.detail : `Error ${res.status} del servidor.`, res.status);
  }
  const url = URL.createObjectURL(await res.blob());
  const enlace = document.createElement("a");
  enlace.href = url;
  enlace.download = nombre;
  document.body.appendChild(enlace);
  enlace.click();
  enlace.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

/** Mensaje legible para mostrar en la UI a partir de cualquier error. */
export function mensajeError(err: unknown, porDefecto = "Ocurrió un error inesperado."): string {
  if (err instanceof Error && err.message) return err.message;
  return porDefecto;
}
