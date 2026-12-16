import type { LucideIcon } from "lucide-react";
import { Boxes, Calculator, Footprints, Home, PackagePlus, Receipt, Settings, ShoppingBag, Users } from "lucide-react";

export interface RutaNav {
  href: string;
  label: string; // escritorio
  labelCorto: string; // barra inferior móvil
  icon: LucideIcon;
  soloSocio?: boolean;
  fueraDeBarra?: boolean; // solo en el menú de escritorio, no en la barra inferior del celular
}

/** Única lista de rutas: la usan la navegación de escritorio, la móvil y las guardas de AuthContext. */
export const RUTAS: RutaNav[] = [
  { href: "/", label: "Resumen", labelCorto: "Inicio", icon: Home, soloSocio: true },
  { href: "/vender", label: "Vender", labelCorto: "Vender", icon: ShoppingBag },
  { href: "/corte", label: "Corte de caja", labelCorto: "Corte", icon: Calculator },
  { href: "/ventas", label: "Ventas", labelCorto: "Ventas", icon: Receipt, soloSocio: true },
  { href: "/inventario", label: "Inventario", labelCorto: "Inventario", icon: Boxes, soloSocio: true },
  { href: "/entradas", label: "Entradas", labelCorto: "Entradas", icon: PackagePlus, soloSocio: true },
  { href: "/modelos", label: "Modelos", labelCorto: "Modelos", icon: Footprints, soloSocio: true },
  { href: "/usuarios", label: "Usuarios", labelCorto: "Usuarios", icon: Users, soloSocio: true },
  { href: "/ajustes", label: "Ajustes", labelCorto: "Ajustes", icon: Settings, soloSocio: true, fueraDeBarra: true },
];

export const RUTAS_SOLO_SOCIO = RUTAS.filter((r) => r.soloSocio).map((r) => r.href);
export const rutasVisibles = (esSocio: boolean) => RUTAS.filter((r) => esSocio || !r.soloSocio);
export const inicioSegunRol = (esSocio: boolean) => (esSocio ? "/" : "/vender");
