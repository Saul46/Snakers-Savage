/** Sello naranja con "SS". Provisional hasta que exista el logo oficial. */
export function Sello({ className = "" }: { className?: string }) {
  return (
    <span
      aria-hidden
      className={`grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-brand-accent font-display text-base leading-none font-black text-brand-dark ${className}`}
    >
      SS
    </span>
  );
}

/** Sello y nombre. `claro` es para fondos marinos. */
export function Marca({ className = "", claro = false }: { className?: string; claro?: boolean }) {
  return (
    <span className={`inline-flex items-center gap-2.5 font-display leading-none font-extrabold tracking-tight ${className}`}>
      <Sello className="!h-[2em] !w-[2em] !rounded-[0.6em] !text-[0.9em]" />
      <span className={claro ? "text-white" : "text-brand-dark"}>Snakers Savage</span>
    </span>
  );
}
