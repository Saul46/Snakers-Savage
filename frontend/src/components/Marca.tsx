/** Marca provisional (texto) hasta que exista el logo oficial. */
export function Marca({ className = "" }: { className?: string }) {
  return (
    <span className={`font-display uppercase leading-none tracking-wide ${className}`}>
      Snakers <span className="text-brand-primary">Savage</span>
    </span>
  );
}
