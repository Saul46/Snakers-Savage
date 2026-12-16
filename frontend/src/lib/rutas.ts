import type { LucideIcon } from "lucide-react";
import { Home, ShoppingBag, Users } from "lucide-react";

export interface RutaNav {
  href: string;
  label: string; // escritorio
  labelCorto: string; // barra inferior móvil
  icon: LucideIcon;
  soloSocio?: boolean;
}

/** Única lista de rutas: la usan la navegación de escritorio, la móvil y las guardas de AuthContext. */
export const RUTAS: RutaNav[] = [
  { href: "/", label: "Resumen", labelCorto: "Inicio", icon: Home, soloSocio: true },
  { href: "/vender", label: "Vender", labelCorto: "Vender", icon: ShoppingBag },
  { href: "/usuarios", label: "Usuarios", labelCorto: "Usuarios", icon: Users, soloSocio: true },
];

export const RUTAS_SOLO_SOCIO = RUTAS.filter((r) => r.soloSocio).map((r) => r.href);
export const rutasVisibles = (esSocio: boolean) => RUTAS.filter((r) => esSocio || !r.soloSocio);
export const inicioSegunRol = (esSocio: boolean) => (esSocio ? "/" : "/vender");
