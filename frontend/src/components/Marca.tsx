/** Marca provisional (texto) hasta que exista el logo oficial: un sello verde con "SS" y el nombre. */
export function Marca({ className = "", claro = false }: { className?: string; claro?: boolean }) {
  return (
    <span className={`inline-flex items-center gap-2.5 font-display leading-none font-extrabold tracking-tight ${className}`}>
      <span
        aria-hidden
        className="grid h-[1.6em] w-[1.6em] shrink-0 place-items-center rounded-[0.4em] bg-brand-primary text-[0.62em] text-brand-on-primary"
      >
        SS
      </span>
      <span className={claro ? "text-white" : "text-brand-text"}>Snakers Savage</span>
    </span>
  );
}
