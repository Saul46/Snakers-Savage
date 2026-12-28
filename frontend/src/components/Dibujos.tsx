/** Suela de un tenis vista desde abajo: decoración de la pantalla de entrada. Toma el color del texto. */
export function Suela({ className = "" }: { className?: string }) {
  const contorno =
    "M60 6C92 6 108 36 108 78c0 34-14 54-16 86-2 30 8 48 8 78 0 34-16 52-40 52s-40-18-40-52c0-30 10-48 8-78C26 132 12 112 12 78 12 36 28 6 60 6Z";
  const zigzag = (y: number) => `M0 ${y}l12-9 12 9 12-9 12 9 12-9 12 9 12-9 12 9 12-9 12 9`;
  return (
    <svg viewBox="0 0 120 300" className={className} fill="none" stroke="currentColor" aria-hidden>
      <clipPath id="suela-contorno">
        <path d={contorno} />
      </clipPath>
      <g clipPath="url(#suela-contorno)" strokeWidth="5" strokeLinejoin="round">
        {[32, 48, 118, 134, 150, 218, 234, 250, 266, 282].map((y) => (
          <path key={y} d={zigzag(y)} />
        ))}
      </g>
      <circle cx="60" cy="80" r="21" strokeWidth="5" />
      <circle cx="60" cy="80" r="9" strokeWidth="5" />
      <path d={contorno} strokeWidth="6" />
    </svg>
  );
}

/** Caja de tenis abierta y vacía, para los estados sin datos. */
export function CajaVacia({ className = "" }: { className?: string }) {
  return (
    <svg viewBox="0 0 120 80" className={className} aria-hidden>
      <path d="M22 36h76v32a5 5 0 0 1-5 5H27a5 5 0 0 1-5-5Z" fill="var(--brand-primary-suave)" stroke="var(--brand-dark)" strokeWidth="2.5" />
      <path d="M22 36h76v8H22Z" fill="var(--brand-dark)" />
      <rect x="14" y="13" width="92" height="14" rx="4" transform="rotate(-6 60 20)" fill="var(--brand-accent)" stroke="var(--brand-dark)" strokeWidth="2.5" />
      <rect x="68" y="51" width="21" height="14" rx="2" fill="#fff" stroke="var(--brand-dark)" strokeWidth="2" />
      <path d="M72 56h13M72 60.500h8" stroke="var(--brand-dark)" strokeWidth="2" strokeLinecap="round" />
    </svg>
  );
}
