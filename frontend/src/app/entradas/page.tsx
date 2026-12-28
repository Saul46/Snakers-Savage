"use client";

import React, { useState } from "react";
import { History, PackagePlus } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { BuscadorModelo } from "@/components/BuscadorModelo";
import { conTalla, renglonesDe, sumarTodo, TarjetaModelo, VACIO, type ModeloConPares } from "@/components/CapturaPares";
import { AlertaError, BarraAccion, Campo, Cargando, Modal, TituloSeccion, Toast, Vacio } from "@/components/ui";
import { useAuth } from "@/context/AuthContext";
import { api, mensajeError } from "@/lib/api";
import { TALLAS } from "@/lib/constants";
import { formatFechaHora } from "@/lib/format";
import { useApi, useToast } from "@/lib/hooks";
import type { Entrada, RenglonEntrada } from "@/lib/types";

function NuevaEntrada({ onGuardada }: { onGuardada: (e: Entrada) => void }) {
  const [items, setItems] = useState<ModeloConPares[]>([]);
  const [nota, setNota] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [guardando, setGuardando] = useState(false);

  const totales = sumarTodo(items);
  const total = totales.negro + totales.verde;

  const guardar = async () => {
    setError(null);
    const renglones: RenglonEntrada[] = renglonesDe(items).map((r) => ({ ...r, total: r.negro + r.verde }));
    setGuardando(true);
    try {
      const entrada = await api.post<Entrada>("/entradas", { nota: nota.trim() || null, renglones });
      setItems([]);
      setNota("");
      onGuardada(entrada);
    } catch (err) {
      setError(mensajeError(err, "No se pudo guardar la entrada"));
    } finally {
      setGuardando(false);
    }
  };

  return (
    <div className="space-y-4">
      <BuscadorModelo
        excluir={items.map((it) => it.modelo.id)}
        onElegir={(m) => setItems((prev) => [...prev, { modelo: m, tallas: {} }])}
      />

      {items.length === 0 ? (
        <Vacio
          titulo="Agrega lo que llegó"
          texto="Busca cada modelo, pon cuántos pares llegaron por talla y cómo se reparten entre Negro y Verde. Todo entra al Local."
        />
      ) : (
        items.map((it) => (
          <TarjetaModelo
            key={it.modelo.id}
            item={it}
            onCambiar={(t, r) => setItems((prev) => conTalla(prev, it.modelo.id, t, r))}
            onQuitar={() => setItems((prev) => prev.filter((x) => x.modelo.id !== it.modelo.id))}
          />
        ))
      )}

      {items.length > 0 && (
        <>
          <Campo etiqueta="Nota (opcional)">
            <input
              maxLength={200}
              value={nota}
              onChange={(e) => setNota(e.target.value)}
              className="campo"
              placeholder="Proveedor, caja, lo que sirva para ubicarla"
            />
          </Campo>
          <AlertaError mensaje={error} />
          <BarraAccion
            principal={`${total} ${total === 1 ? "par" : "pares"}`}
            secundario={`Negro ${totales.negro} · Verde ${totales.verde}`}
          >
            <button type="button" onClick={guardar} disabled={total === 0 || guardando} className="btn btn-acento !min-h-12 !px-6">
              {guardando ? "Guardando…" : "Guardar"}
            </button>
          </BarraAccion>
        </>
      )}
    </div>
  );
}

function resumenEntrada(e: Entrada) {
  const negro = e.detalle.filter((d) => d.socio.clave === "NEGRO").reduce((a, d) => a + d.cantidad, 0);
  return { negro, verde: e.total_pares - negro };
}

function DetalleEntrada({ entrada }: { entrada: Entrada }) {
  // Agrupa por modelo y talla: { modeloId: { modelo, tallas: { "4": {negro, verde} } } }
  const porModelo = new Map<number, ModeloConPares>();
  for (const d of entrada.detalle) {
    const item = porModelo.get(d.modelo.id) ?? { modelo: d.modelo, tallas: {} };
    const r = item.tallas[d.talla] ?? VACIO;
    item.tallas[d.talla] = d.socio.clave === "NEGRO" ? { ...r, negro: r.negro + d.cantidad } : { ...r, verde: r.verde + d.cantidad };
    porModelo.set(d.modelo.id, item);
  }
  const { negro, verde } = resumenEntrada(entrada);

  return (
    <div className="space-y-4">
      <p className="text-sm text-brand-muted">
        {formatFechaHora(entrada.fecha)} · {entrada.usuario.nombre} · {entrada.ubicacion.nombre}
      </p>
      {entrada.nota && <p className="rounded-xl bg-brand-bg p-3 text-sm">{entrada.nota}</p>}
      <p className="cifra font-bold">
        {entrada.total_pares} pares · Negro {negro} · Verde {verde}
      </p>
      {[...porModelo.values()].map((it) => (
        <div key={it.modelo.id}>
          <p className="mb-1 font-bold">
            {it.modelo.marca} {it.modelo.nombre}
          </p>
          <table className="cifra w-full text-sm">
            <thead className="text-left text-xs text-brand-muted">
              <tr>
                <th className="py-1 font-semibold">Talla</th>
                <th className="py-1 text-right font-semibold">Negro</th>
                <th className="py-1 text-right font-semibold">Verde</th>
              </tr>
            </thead>
            <tbody>
              {TALLAS.filter((t) => it.tallas[t]).map((t) => (
                <tr key={t} className="border-t border-brand-border">
                  <td className="py-1.5">{t}</td>
                  <td className="py-1.5 text-right">{it.tallas[t].negro}</td>
                  <td className="py-1.5 text-right">{it.tallas[t].verde}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ))}
    </div>
  );
}

export default function EntradasPage() {
  const { esSocio } = useAuth();
  const historial = useApi<Entrada[]>(esSocio ? "/entradas" : null);
  const { toast, mostrar, cerrar } = useToast();
  const [viendo, setViendo] = useState<Entrada | null>(null);

  return (
    <AppShell title="Entradas" subtitle="Mercancía que llega al Local y de quién es">
      <TituloSeccion icono={PackagePlus} className="mb-3">
        Nueva entrada
      </TituloSeccion>
      <NuevaEntrada
        onGuardada={(e) => {
          mostrar(`Entrada de ${e.total_pares} pares guardada`);
          historial.recargar();
        }}
      />

      <TituloSeccion icono={History} className="mt-10 mb-3">
        Historial
      </TituloSeccion>
      <AlertaError mensaje={historial.error} className="mb-4" />
      {historial.cargando && !historial.datos ? (
        <Cargando filas={2} />
      ) : historial.datos && historial.datos.length > 0 ? (
        <ul className="grid gap-2.5">
          {historial.datos.map((e) => {
            const { negro, verde } = resumenEntrada(e);
            return (
              <li key={e.id}>
                <button
                  type="button"
                  onClick={() => setViendo(e)}
                  className="tarjeta flex w-full flex-col gap-1 p-4 text-left transition hover:border-brand-primary/60"
                >
                  <span className="cifra font-display font-extrabold text-brand-dark">
                    {e.total_pares} pares · Negro {negro} · Verde {verde}
                  </span>
                  <span className="text-sm text-brand-muted">
                    {formatFechaHora(e.fecha)} · {e.usuario.nombre}
                    {e.nota ? ` · ${e.nota}` : ""}
                  </span>
                </button>
              </li>
            );
          })}
        </ul>
      ) : (
        <Vacio titulo="Sin entradas todavía" texto="Aquí verás cada mercancía registrada." />
      )}

      <Modal abierto={viendo !== null} onCerrar={() => setViendo(null)} titulo="Detalle de la entrada" ancho="max-w-lg">
        {viendo && <DetalleEntrada entrada={viendo} />}
      </Modal>

      <Toast toast={toast} onCerrar={cerrar} />
    </AppShell>
  );
}
