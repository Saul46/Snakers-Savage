"use client";

import { MapPin } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { useAuth } from "@/context/AuthContext";

/** Punto de venta. La pantalla para registrar ventas llega en la Fase 2. */
export default function VenderPage() {
  const { user } = useAuth();
  const lugar = user?.ubicacion?.nombre ?? "Todas las ubicaciones";

  return (
    <AppShell title="Vender" subtitle={`Punto de venta: ${lugar}`}>
      <div className="tarjeta p-6">
        <p className="flex items-center gap-2 text-lg font-bold">
          <MapPin className="h-5 w-5 text-brand-primary" />
          {lugar}
        </p>
        <p className="mt-3 text-sm text-brand-muted">Aquí vas a registrar cada venta. Esta pantalla está en construcción.</p>
      </div>
    </AppShell>
  );
}
