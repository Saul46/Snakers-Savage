import type { Metadata, Viewport } from "next";
import { Anton, Archivo } from "next/font/google";
import "./globals.css";
import { AuthProvider } from "@/context/AuthContext";

const archivo = Archivo({ subsets: ["latin"], display: "swap", variable: "--font-archivo" });
const anton = Anton({ subsets: ["latin"], weight: "400", display: "swap", variable: "--font-anton" });

export const viewport: Viewport = {
  themeColor: "#0E0F0E",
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
    statusBarStyle: "black-translucent",
    title: "Savage",
  },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="es" className={`${archivo.variable} ${anton.variable}`}>
      <body className="antialiased font-sans selection:bg-brand-primary selection:text-black">
        <AuthProvider>{children}</AuthProvider>
      </body>
    </html>
  );
}
