import type { LucideIcon } from "lucide-react";
import {
  Boxes,
  Calculator,
  Footprints,
  Home,
  PackagePlus,
  PackageSearch,
  Receipt,
  Settings,
  ShoppingBag,
  Tent,
  Users,
} from "lucide-react";

export interface RutaNav {
  href: string;
  label: string; // escritorio
  labelCorto: string; // barra inferior móvil
  icon: LucideIcon;
  soloSocio?: boolean;
  soloVendedor?: boolean; // el socio tiene Inventario, con más detalle
  masMenu?: boolean; // en el celular del socio va dentro del botón "Más" y no en la barra
}

/** Única lista de rutas: la usan la navegación de escritorio, la móvil y las guardas de AuthContext. */
export const RUTAS: RutaNav[] = [
  { href: "/", label: "Resumen", labelCorto: "Inicio", icon: Home, soloSocio: true },
  { href: "/vender", label: "Vender", labelCorto: "Vender", icon: ShoppingBag },
  { href: "/existencias", label: "Existencias", labelCorto: "Existencias", icon: PackageSearch, soloVendedor: true },
  { href: "/ventas", label: "Ventas", labelCorto: "Ventas", icon: Receipt, soloSocio: true },
  { href: "/inventario", label: "Inventario", labelCorto: "Inventario", icon: Boxes, soloSocio: true },
  { href: "/tianguis", label: "Tianguis", labelCorto: "Tianguis", icon: Tent, soloSocio: true },
  { href: "/corte", label: "Corte de caja", labelCorto: "Corte", icon: Calculator, masMenu: true },
  { href: "/entradas", label: "Entradas", labelCorto: "Entradas", icon: PackagePlus, soloSocio: true, masMenu: true },
  { href: "/modelos", label: "Modelos", labelCorto: "Modelos", icon: Footprints, soloSocio: true, masMenu: true },
  { href: "/usuarios", label: "Usuarios", labelCorto: "Usuarios", icon: Users, soloSocio: true, masMenu: true },
  { href: "/ajustes", label: "Ajustes", labelCorto: "Ajustes", icon: Settings, soloSocio: true, masMenu: true },
];

export const RUTAS_SOLO_SOCIO = RUTAS.filter((r) => r.soloSocio).map((r) => r.href);
export const rutasVisibles = (esSocio: boolean) =>
  RUTAS.filter((r) => (esSocio ? !r.soloVendedor : !r.soloSocio));
/** La ruta activa para una dirección: la exacta o la que la contiene (/tianguis/3 → /tianguis). */
export const esRutaActiva = (href: string, pathname: string) =>
  href === "/" ? pathname === "/" : pathname === href || pathname.startsWith(`${href}/`);
export const inicioSegunRol = (esSocio: boolean) => (esSocio ? "/" : "/vender");
