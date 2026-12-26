// Tipos que devuelve la API (/api/v1). Mantener en sincronía con backend/app/schemas.py.

export type Rol = "ADMIN" | "VENDEDOR";
export type ClaveSocio = "NEGRO" | "VERDE";
export type TipoUbicacion = "LOCAL" | "TIANGUIS" | "EVENTO";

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

// --- Ventas ---------------------------------------------------------------------------------------------------------
export type MetodoPago = "EFECTIVO" | "TARJETA" | "TRANSFERENCIA";
export type ModalidadTarjeta = "regular" | "msi3" | "msi6" | "msi9";
export type MotivoAsignacion = "UNICO" | "ALTERNA" | "INICIO_MAS" | "VOLADO" | "CAMBIO";
export type EstadoVenta = "ACTIVA" | "CANCELADA";

/** Pares disponibles por talla ("4", "4.5"…) en el lugar del usuario, ya sumados los dos socios. */
export type Disponibles = Record<string, number>;

export interface VentaIn {
  evento_id?: number | null; // solo el socio elige; al vendedor el servidor le pone el de su tianguis
  metodo_pago: MetodoPago;
  modalidad_tarjeta: ModalidadTarjeta | null;
  total_promocion: string | null;
  renglones: { modelo_id: number; talla: string; precio: string | null }[];
}

/** Lo que recibe el vendedor: sin socio, comisión ni neto. */
export interface VentaVendedor {
  id: number;
  fecha: string;
  metodo_pago: MetodoPago;
  modalidad_tarjeta: ModalidadTarjeta | null;
  total: string;
  renglones: RenglonVendedor[];
}

/** Un par de un ticket tal como lo ve el vendedor (sin socio ni comisión). */
export interface RenglonVendedor {
  id: number;
  modelo: Modelo;
  talla: string;
  precio_lista: string;
  precio: string;
  cambiado: boolean;
  diferencia_cambio: boolean;
}

/** Lo que tienen en común la venta del socio y la del vendedor: basta para buscar el par que se cambia. */
export interface VentaCambiable {
  id: number;
  fecha: string;
  total: string;
  ubicacion?: { id: number; nombre: string };
  renglones: RenglonVendedor[];
}

export interface CambioIn {
  modelo_id: number;
  talla: string;
  motivo: string;
  evento_id?: number;
  metodo_pago?: MetodoPago;
  modalidad_tarjeta?: ModalidadTarjeta;
}

export interface CambioOut {
  id: number;
  diferencia: string;
  venta_diferencia_id: number | null;
}

export interface RenglonVenta {
  id: number;
  modelo: Modelo;
  talla: string;
  socio: Pick<Socio, "clave" | "nombre">;
  motivo: MotivoAsignacion;
  precio_lista: string;
  precio: string;
  comision: string;
  neto: string;
  cambiado: boolean;
  diferencia_cambio: boolean;
}

/** Lo que recibe un socio. */
export interface Venta {
  id: number;
  fecha: string;
  usuario: { id: number; nombre: string };
  ubicacion: { id: number; nombre: string };
  metodo_pago: MetodoPago;
  modalidad_tarjeta: ModalidadTarjeta | null;
  total: string;
  total_promocion: string | null;
  comision_total: string;
  estado: EstadoVenta;
  cancelada_en: string | null;
  cancelada_por: { id: number; nombre: string } | null;
  motivo_cancelacion: string | null;
  renglones: RenglonVenta[];
}

export interface ConfigCobro {
  parametros: Record<string, string>;
  tasas: { clave: ModalidadTarjeta; nombre: string; tasa_msi: string }[];
}

// --- Reportes y corte -------------------------------------------------------------------------------------------
export type Periodo = "dia" | "semana" | "mes";

export interface CifrasSocio {
  pares: number;
  bruto: string;
  comision: string;
  neto: string;
}

export interface ResumenSocios {
  desde: string;
  hasta: string;
  socios: (CifrasSocio & { clave: ClaveSocio; nombre: string })[];
  por_dia: { fecha: string; socios: Record<ClaveSocio, CifrasSocio> }[];
}

export interface TotalMetodo {
  tickets: number;
  pares: number;
  total: string;
}

export interface Cierre {
  id: number;
  fecha: string;
  usuario: { id: number; nombre: string };
  ubicacion: { id: number; nombre: string };
  creado_en: string;
  efectivo_esperado: string;
  efectivo_contado: string;
  diferencia: string;
  nota: string | null;
}

/** Mi caja de hoy (también la vista del vendedor: sin comisión). */
export interface CorteMio {
  fecha: string;
  tickets: number;
  pares: number;
  por_metodo: Record<MetodoPago, TotalMetodo>;
  total: string;
  efectivo_esperado: string;
  canceladas: { tickets: number; total: string };
  cierre: Cierre | null;
  vendido_despues_del_cierre: string;
}

export interface FilaCorte {
  usuario: { id: number; nombre: string };
  /** Donde vendió ese día, más la de su cierre. */
  ubicaciones: { id: number; nombre: string }[];
  tickets: number;
  pares: number;
  por_metodo: Record<MetodoPago, TotalMetodo>;
  total: string;
  comision: string;
  canceladas: { tickets: number; total: string };
  cierre: Cierre | null;
  vendido_despues_del_cierre: string;
}

export interface CorteDia {
  fecha: string;
  por_vendedor: FilaCorte[];
  totales: Omit<FilaCorte, "usuario" | "ubicaciones" | "cierre" | "vendido_despues_del_cierre">;
}

// --- Tianguis (Fase 4) --------------------------------------------------------------------------------------------

export type EstadoEvento = "ABIERTO" | "CERRADO";

export interface LugarCorto {
  id: number;
  nombre: string;
}

export interface Evento {
  id: number;
  tianguis: LugarCorto;
  ubicacion: LugarCorto;
  fecha: string; // AAAA-MM-DD
  precio: string;
  estado: EstadoEvento;
  nota: string | null;
  creado_en: string;
  cerrado_en: string | null;
  pares_en_evento: number;
}

export interface RenglonTraspaso {
  modelo_id: number;
  talla: string;
  negro: number;
  verde: number;
}

export interface Traspaso {
  id: number;
  evento_id: number;
  fecha: string;
  usuario: { id: number; nombre: string };
  total_pares: number;
  detalle: { modelo: Modelo; talla: string; socio: { clave: ClaveSocio }; cantidad: number }[];
}

export interface ResumenEventoSocio {
  llevados: number;
  vendidos: number;
  regresados: number;
  en_evento: number;
  entraron_por_cambio: number;
  salieron_por_cambio: number;
  bruto: string;
  comision: string;
  neto: string;
}

export interface ResumenEvento {
  evento: Evento;
  por_socio: Record<ClaveSocio, ResumenEventoSocio>;
  tickets: number;
  por_metodo: Record<MetodoPago, TotalMetodo>;
  total: string;
}

export interface CierreEvento {
  evento: Evento;
  regresados: Record<ClaveSocio, number>;
}

export interface ReporteTianguis {
  desde: string;
  hasta: string;
  tianguis: { id: number; nombre: string; eventos: number; pares: number; bruto: string }[];
  modelos: { modelo: Modelo; pares: number; bruto: string }[];
}

/** Dónde vende quien llama. Sin socios: también lo ve el vendedor. */
export interface LugarVenta {
  ubicacion: LugarCorto;
  evento: { id: number; nombre: string; precio: string } | null;
}

/** Pares de un modelo donde se vende, sumando a los dos socios (también lo ve el vendedor). */
export interface ExistenciaModelo {
  modelo: Modelo;
  precio: string;
  tallas: Record<string, number>;
  total: number;
}

export interface ExistenciasLugar {
  lugar: LugarVenta;
  modelos: ExistenciaModelo[];
}
