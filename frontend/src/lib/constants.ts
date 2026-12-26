// Constantes del negocio. Mantener en sincronía con backend/app/tallas.py.

/** Tallas mexicanas que maneja la tienda, como las escribe la API ("4", "4.5"). */
export const TALLAS = ["2", "2.5", "3", "3.5", "4", "4.5", "5", "5.5", "6", "6.5", "7", "7.5", "8", "8.5", "9"] as const;
export type Talla = (typeof TALLAS)[number];

export const etiquetaTalla = (t: string) => `Talla ${t}`;
