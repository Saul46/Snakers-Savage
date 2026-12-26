import { Suspense } from "react";
import type { Metadata, Viewport } from "next";
import { Archivo, Bricolage_Grotesque } from "next/font/google";
import "./globals.css";
import { AuthProvider } from "@/context/AuthContext";

const archivo = Archivo({ subsets: ["latin"], display: "swap", variable: "--font-archivo" });
const bricolage = Bricolage_Grotesque({ subsets: ["latin"], display: "swap", variable: "--font-bricolage" });

export const viewport: Viewport = {
  themeColor: "#EEF2F7",
  width: "device-width",
  initialScale: 1,
  maximumScale: 1,
  userScalable: false,
  viewportFit: "cover",
};

export const metadata: Metadata = {
  title: "Snakers Savage",
  description: "Punto de venta de Snakers Savage",
  appleWebApp: {
    capable: true,
    statusBarStyle: "default",
    title: "Savage",
  },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="es" className={`${archivo.variable} ${bricolage.variable}`}>
      <body className="antialiased font-sans selection:bg-brand-primary selection:text-white">
        {/* AuthProvider lee la ruta (usePathname). Con cacheComponents, en una ruta dinámica como /tianguis/[id]
            ese dato no existe al prerenderizar: el Suspense deja un fondo vacío y la página llega al cargar. */}
        <Suspense fallback={<div className="min-h-screen bg-brand-bg" />}>
          <AuthProvider>{children}</AuthProvider>
        </Suspense>
      </body>
    </html>
  );
}
