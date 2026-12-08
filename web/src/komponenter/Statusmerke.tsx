import { Check, CircleDashed, ShieldCheck, X } from "lucide-react";
import type { Funn } from "@/lib/api";

const MERKER: Record<Funn["status"], { tekst: string; Ikon: typeof Check; farge: string }> = {
  uverifisert: { tekst: "Venter på deg", Ikon: CircleDashed, farge: "text-middels" },
  verifisert: { tekst: "Kildekontrollert", Ikon: ShieldCheck, farge: "text-kontroll" },
  godkjent: { tekst: "Godkjent", Ikon: Check, farge: "text-fjord" },
  avvist: { tekst: "Avvist", Ikon: X, farge: "text-dempet" },
};

export function Statusmerke({ status, kompakt = false }: { status: Funn["status"]; kompakt?: boolean }) {
  const { tekst, Ikon, farge } = MERKER[status];
  return (
    <span className={`inline-flex shrink-0 items-center gap-1.5 text-[13px] font-medium ${farge}`} title={tekst}>
      <Ikon className="size-4" aria-hidden />
      <span className={kompakt ? "sr-only" : undefined}>{tekst}</span>
    </span>
  );
}
