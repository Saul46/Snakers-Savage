"use client";

import { useState } from "react";
import type { FiltroSocio } from "@/components/TablaInventario";
import { Segmentado } from "@/components/ui";
import { useAuth } from "@/context/AuthContext";
import { NOMBRE_SOCIO } from "@/lib/format";
import type { ClaveSocio } from "@/lib/types";

/**
 * De quién se ven los datos. Cada socio empieza en lo suyo; quien no es de ningún socio (`admin`) empieza en los dos.
 * `orden` pone primero al socio que entró.
 */
export function useDueno() {
  const { user } = useAuth();
  const [elegida, setVista] = useState<FiltroSocio | null>(null);
  const propio: ClaveSocio | null = user?.socio?.clave ?? null;
  const orden: ClaveSocio[] = propio === "VERDE" ? ["VERDE", "NEGRO"] : ["NEGRO", "VERDE"];
  const vista: FiltroSocio = elegida ?? propio ?? "AMBOS";
  return { propio, orden, vista, setVista };
}

/** "Lo mío · Verde · Los dos" (o "Los dos · Negro · Verde" para quien no es de ningún socio). */
export function FiltroDueno({
  propio,
  orden,
  vista,
  setVista,
  className,
}: ReturnType<typeof useDueno> & { className?: string }) {
  const socios = orden.map((c) => ({ valor: c as FiltroSocio, texto: c === propio ? "Lo mío" : NOMBRE_SOCIO[c], socio: c }));
  const ambos = { valor: "AMBOS" as FiltroSocio, texto: "Los dos" };
  return (
    <Segmentado
      etiqueta="De quién"
      valor={vista}
      onCambiar={setVista}
      opciones={propio ? [...socios, ambos] : [ambos, ...socios]}
      className={className}
    />
  );
}
