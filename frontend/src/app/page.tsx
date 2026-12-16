"use client";

import { AppShell } from "@/components/AppShell";
import { InsigniaSocio } from "@/components/ui";
import { useAuth } from "@/context/AuthContext";

/** Inicio del socio. El dashboard real (ventas, comisiones, neto) llega en la Fase 3. */
export default function InicioPage() {
  const { user } = useAuth();

  return (
    <AppShell title="Resumen" subtitle="Panel de los socios">
      <div className="tarjeta p-6">
        <p className="text-2xl font-bold">Hola, {user?.nombre}</p>
        <div className="mt-3 flex items-center gap-2 text-sm text-brand-muted">
          {user?.socio ? (
            <>
              Tus pares son los de <InsigniaSocio clave={user.socio.clave} />
            </>
          ) : (
            "Esta cuenta es de administración y no pertenece a ningún socio."
          )}
        </div>
        <p className="mt-6 text-sm text-brand-muted">
          Aquí verás tus ventas, las comisiones de tarjeta y tu neto cuando estén listas las siguientes fases.
        </p>
      </div>
    </AppShell>
  );
}
