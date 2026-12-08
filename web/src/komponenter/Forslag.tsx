"use client";

import { diffWords } from "diff";
import { Check, Copy } from "lucide-react";
import { useMemo, useState } from "react";
import { toast } from "sonner";

/** Forslag til ny tekst, som ren tekst eller som endringer mot klausulen (som sporede endringer i Word). */
export function Forslag({ forslag, original }: { forslag: string; original: string | null }) {
  const endringer = useMemo(() => (original ? diffWords(original, forslag) : null), [original, forslag]);
  // Er det meste skrevet om, er ren tekst lettere å lese enn endringene. Valg (agenten).
  const andelEndret = useMemo(() => {
    if (!endringer) return 1;
    const endret = endringer.filter((d) => d.added || d.removed).reduce((n, d) => n + d.value.length, 0);
    const alt = endringer.reduce((n, d) => n + d.value.length, 0);
    return alt ? endret / alt : 1;
  }, [endringer]);
  const [visning, setVisning] = useState<"endringer" | "ny">(endringer && andelEndret < 0.6 ? "endringer" : "ny");
  const [kopiert, setKopiert] = useState(false);

  async function kopier() {
    try {
      await navigator.clipboard.writeText(forslag);
      setKopiert(true);
      toast("Ny tekst er kopiert");
      setTimeout(() => setKopiert(false), 1600);
    } catch {
      toast.error("Kunne ikke kopiere. Marker teksten og kopier den selv.");
    }
  }

  return (
    <section>
      <div className="mb-3 flex items-center justify-between gap-3">
        <h3 className="text-[14px] font-semibold">Forslag til ny tekst</h3>
        <div className="flex items-center gap-1">
          {endringer && (
            <div role="group" aria-label="Visning" className="flex rounded-full bg-papir-2 p-0.5 text-[13px]">
              {(["ny", "endringer"] as const).map((v) => (
                <button
                  key={v}
                  type="button"
                  aria-pressed={visning === v}
                  onClick={() => setVisning(v)}
                  className={`rounded-full px-3 py-1 font-medium transition-colors ${
                    visning === v ? "bg-white text-blekk shadow-sm" : "text-grafitt hover:text-blekk"
                  }`}
                >
                  {v === "ny" ? "Ny tekst" : "Endringer"}
                </button>
              ))}
            </div>
          )}
          <button
            type="button"
            onClick={kopier}
            className="inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[13px] font-medium text-fjord hover:bg-fjord-lys"
          >
            {kopiert ? <Check className="size-3.5" aria-hidden /> : <Copy className="size-3.5" aria-hidden />}
            Kopier
          </button>
        </div>
      </div>
      <div className="rounded-xl border border-linje bg-white px-4 py-3.5">
        {visning === "endringer" && endringer ? (
          <p className="lesetekst diff whitespace-pre-line text-[15px]">
            {endringer.map((d, i) =>
              d.added ? <ins key={i}>{d.value}</ins> : d.removed ? <del key={i}>{d.value}</del> : <span key={i}>{d.value}</span>,
            )}
          </p>
        ) : (
          <p className="lesetekst whitespace-pre-line text-[15px]">{forslag}</p>
        )}
      </div>
    </section>
  );
}
