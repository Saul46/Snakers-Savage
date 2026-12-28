"use client";

import { useState } from "react";
import { Calculator, CalendarClock, CreditCard } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { AlertaError, Cargando, TituloSeccion, Toast } from "@/components/ui";
import { api, mensajeError } from "@/lib/api";
import { estimarComision } from "@/lib/cobro";
import { formatMXN } from "@/lib/format";
import { useApi, useToast } from "@/lib/hooks";
import type { ConfigCobro } from "@/lib/types";

type Unidad = "%" | "$";

/** Fracción guardada ("0.0457") → lo que se escribe ("4.57"), y de regreso. Pesos van tal cual. */
const aPantalla = (valor: string, unidad: Unidad) =>
  unidad === "%" ? String(Number((Number(valor) * 100).toFixed(2))) : String(Number(Number(valor).toFixed(2)));
const aServidor = (texto: string, unidad: Unidad) =>
  unidad === "%" ? (Number(texto) / 100).toFixed(4) : Number(texto).toFixed(2);
const VALOR = /^\d{1,2}(\.\d{1,2})?$/;

const PARAMETROS: { clave: string; nombre: string; unidad: Unidad; ayuda: string }[] = [
  { clave: "comision_base_pct", nombre: "Comisión base", unidad: "%", ayuda: "Se cobra en todo pago con tarjeta" },
  { clave: "cargo_fijo", nombre: "Cargo fijo por cobro", unidad: "$", ayuda: "Una vez por ticket" },
  { clave: "iva_comision", nombre: "IVA de la comisión", unidad: "%", ayuda: "Sobre la comisión, no sobre la venta" },
];

function Fila({
  nombre,
  ayuda,
  valor,
  unidad,
  ruta,
  campo,
  onGuardado,
}: {
  nombre: string;
  ayuda?: string;
  valor: string;
  unidad: Unidad;
  ruta: string;
  campo: "tasa_msi" | "valor";
  onGuardado: (mensaje: string, tipo?: "exito" | "error") => void;
}) {
  const original = aPantalla(valor, unidad);
  const [texto, setTexto] = useState(original);
  const [guardando, setGuardando] = useState(false);
  const valido = VALOR.test(texto.trim());
  const cambio = valido && Number(texto) !== Number(original);

  async function guardar() {
    setGuardando(true);
    try {
      await api.put(ruta, { [campo]: aServidor(texto.trim(), unidad) });
      onGuardado(`${nombre}: ${unidad === "$" ? formatMXN(texto) : `${texto} %`}`);
    } catch (err) {
      onGuardado(mensajeError(err, "No se pudo guardar"), "error");
    } finally {
      setGuardando(false);
    }
  }

  return (
    <li className="flex flex-wrap items-center gap-3 py-3">
      <div className="min-w-0 flex-1">
        <p className="font-semibold">{nombre}</p>
        {ayuda && <p className="text-xs text-brand-muted">{ayuda}</p>}
      </div>
      <div className="flex items-center gap-2">
        {unidad === "$" && <span className="text-brand-muted">$</span>}
        <input
          className="campo cifra !w-24 text-right"
          inputMode="decimal"
          value={texto}
          onChange={(e) => setTexto(e.target.value)}
          aria-label={nombre}
          aria-invalid={!valido}
        />
        {unidad === "%" && <span className="text-brand-muted">%</span>}
        <button type="button" className="btn btn-primario btn-chico" disabled={!cambio || guardando} onClick={guardar}>
          {guardando ? "…" : "Guardar"}
        </button>
      </div>
    </li>
  );
}

const EJEMPLO_CENTAVOS = 100000;

/** Tasas de tarjeta y parámetros de cobro: con ellos se calcula la comisión que se descuenta a cada socio. */
export default function AjustesPage() {
  const cobro = useApi<ConfigCobro>("/config/cobro");
  const { toast, mostrar, cerrar } = useToast();
  const datos = cobro.datos;
  // La llave cambia con los valores guardados: cada fila vuelve a tomar el valor del servidor al recargar
  const version = datos ? JSON.stringify(datos) : "";

  function alGuardar(mensaje: string, tipo: "exito" | "error" = "exito") {
    mostrar(mensaje, tipo);
    if (tipo === "exito") cobro.recargar();
  }

  return (
    <AppShell title="Ajustes" subtitle="Tasas de tarjeta">
      <Toast toast={toast} onCerrar={cerrar} />
      <div className="grid grid-cols-1 items-start gap-4 lg:grid-cols-2">
        <AlertaError mensaje={cobro.error} />
        {!datos ? (
          <Cargando filas={3} />
        ) : (
          <>
            <section className="tarjeta p-4 sm:p-5">
              <TituloSeccion icono={CalendarClock}>Meses sin intereses</TituloSeccion>
              <p className="mt-2 text-sm text-brand-muted">Tasa extra según la modalidad. Contado no lleva tasa extra.</p>
              <ul className="divide-y divide-brand-border">
                {datos.tasas.map((t) => (
                  <Fila
                    key={`${t.clave}-${version}`}
                    nombre={t.nombre}
                    valor={t.tasa_msi}
                    unidad="%"
                    ruta={`/config/tasas/${t.clave}`}
                    campo="tasa_msi"
                    onGuardado={alGuardar}
                  />
                ))}
              </ul>
            </section>
            <section className="tarjeta p-4 sm:p-5">
              <TituloSeccion icono={CreditCard}>Cobro con tarjeta</TituloSeccion>
              <ul className="divide-y divide-brand-border">
                {PARAMETROS.map((p) => (
                  <Fila
                    key={`${p.clave}-${version}`}
                    nombre={p.nombre}
                    ayuda={p.ayuda}
                    valor={datos.parametros[p.clave] ?? "0"}
                    unidad={p.unidad}
                    ruta={`/config/parametros/${p.clave}`}
                    campo="valor"
                    onGuardado={alGuardar}
                  />
                ))}
              </ul>
            </section>
            <section className="tarjeta p-4 sm:p-5" aria-label="Ejemplos">
              <TituloSeccion icono={Calculator}>Así queda un cobro de $1,000</TituloSeccion>
              <ul className="cifra mt-4 space-y-2 text-sm">
                {datos.tasas.map((t) => (
                  <li key={t.clave} className="flex justify-between gap-2">
                    <span>{t.nombre}</span>
                    <span>
                      comisión {formatMXN(estimarComision(EJEMPLO_CENTAVOS, t.clave, datos) / 100)}
                    </span>
                  </li>
                ))}
              </ul>
              <p className="mt-2 text-xs text-brand-muted">
                Se descuenta al dueño de cada par. Los cambios aplican a las ventas nuevas; las anteriores conservan su comisión.
              </p>
            </section>
          </>
        )}
      </div>
    </AppShell>
  );
}
