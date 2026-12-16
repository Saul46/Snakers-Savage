import type { MetadataRoute } from "next";

export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "Snakers Savage",
    short_name: "Savage",
    description: "Punto de venta de Snakers Savage",
    start_url: "/",
    display: "standalone",
    background_color: "#0E0F0E",
    theme_color: "#0E0F0E",
    lang: "es-MX",
    icons: [
      { src: "/icono-192.png", sizes: "192x192", type: "image/png" },
      { src: "/icono-512.png", sizes: "512x512", type: "image/png" },
    ],
  };
}
