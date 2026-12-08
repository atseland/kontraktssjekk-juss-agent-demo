import Link from "next/link";

/** Ordmerket. Nøytralt: appen er et verktøy, ikke et byråprodukt. */
export function Merke({ kompakt = false }: { kompakt?: boolean }) {
  return (
    <Link href="/" className="group inline-flex items-center gap-2.5 text-blekk" aria-label="Kontraktssjekk, til forsiden">
      <svg viewBox="0 0 32 32" className="size-7 shrink-0" aria-hidden>
        <rect width="32" height="32" rx="7" className="fill-blekk transition-colors group-hover:fill-fjord" />
        <path d="M10 8h9l5 5v11H10z" fill="none" stroke="#fcfcfa" strokeWidth="2" strokeLinejoin="round" />
        <path d="M13.5 18.5l2.5 2.5 4.5-5" fill="none" stroke="#7fc8a3" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
      {!kompakt && <span className="text-[17px] font-semibold tracking-[-0.01em]">Kontraktssjekk</span>}
    </Link>
  );
}
