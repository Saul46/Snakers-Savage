// Tipos que devuelve la API (/api/v1). Mantener en sincronía con backend/app/schemas.py.

export type Rol = "ADMIN" | "VENDEDOR";
export type ClaveSocio = "NEGRO" | "VERDE";
export type TipoUbicacion = "LOCAL" | "TIANGUIS";

export interface Socio {
  id: number;
  clave: ClaveSocio;
  nombre: string;
}

export interface Ubicacion {
  id: number;
  nombre: string;
  tipo: TipoUbicacion;
  activa: boolean;
}

export interface Usuario {
  id: number;
  username: string;
  nombre: string;
  rol: Rol;
  activo: boolean;
  socio: Socio | null;
  ubicacion: Ubicacion | null;
}

/** Usuario de la sesión (lo que devuelve /auth/login y /auth/me). */
export type AuthUser = Usuario;

export interface LoginResponse {
  access_token: string;
  token_type: string;
  user: AuthUser;
}

export interface UsuarioCreate {
  username: string;
  nombre: string;
  password: string;
  rol: Rol;
  socio_clave?: ClaveSocio | null;
  ubicacion_id?: number | null;
}
