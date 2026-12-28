import { API_BASE } from "@/lib/api";
import type { Modelo } from "@/lib/types";

/** Foto del modelo; si no tiene, un recuadro con las iniciales de la marca. */
export function FotoModelo({ modelo, className = "" }: { modelo: Pick<Modelo, "marca" | "nombre" | "foto_url">; className?: string }) {
  if (modelo.foto_url) {
    return (
      // Las fotos ya llegan reducidas a 800 px en WebP desde la API: next/image no aporta nada aquí.
      // eslint-disable-next-line @next/next/no-img-element
      <img
        src={`${API_BASE}${modelo.foto_url}`}
        alt={`${modelo.marca} ${modelo.nombre}`}
        loading="lazy"
        className={`bg-brand-raised object-cover ${className}`}
      />
    );
  }
  return (
    <div
      aria-hidden
      className={`grid place-items-center bg-brand-primary-suave font-display text-xl font-extrabold text-brand-primary uppercase ${className}`}
    >
      {modelo.marca.slice(0, 2)}
    </div>
  );
}
