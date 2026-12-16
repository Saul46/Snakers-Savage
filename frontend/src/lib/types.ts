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

export interface Modelo {
  id: number;
  marca: string;
  nombre: string;
  precio_local: string; // Decimal como texto
  foto_url: string | null;
  activo: boolean;
}

export interface ModeloIn {
  marca: string;
  nombre: string;
  precio_local: string;
}

export interface RenglonEntrada {
  modelo_id: number;
  talla: string;
  total: number;
  negro: number;
  verde: number;
}

export interface EntradaDetalle {
  modelo: Modelo;
  talla: string;
  socio: { clave: ClaveSocio; nombre: string };
  cantidad: number;
}

export interface Entrada {
  id: number;
  fecha: string;
  usuario: { id: number; nombre: string };
  ubicacion: { id: number; nombre: string };
  nota: string | null;
  total_pares: number;
  detalle: EntradaDetalle[];
}

export type CeldaInventario = Record<ClaveSocio, number>;

export interface FilaInventario {
  modelo: Modelo;
  celdas: Record<string, CeldaInventario>;
  total_negro: number;
  total_verde: number;
}

export interface AjusteIn {
  modelo_id: number;
  talla: string;
  socio_clave: ClaveSocio;
  ubicacion_id: number;
  cantidad_nueva: number;
  motivo: string;
}

export interface Bitacora {
  id: number;
  fecha: string;
  usuario: { id: number; nombre: string };
  accion: string;
  detalle: Record<string, string | number>;
}
