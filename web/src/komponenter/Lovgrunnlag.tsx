"use client";

import { useQuery } from "@tanstack/react-query";
import { ExternalLink } from "lucide-react";
import type { ReactNode } from "react";
import { type Funn, hentLedd, type Sitat } from "@/lib/api";
import { leddTekst, tolkLeddId } from "@/lib/juss";

/** Lovsitatene i et funn, gruppert per ledd. Hvert ledd vises i sin helhet med sitatet markert. */
export function Lovgrunnlag({ funn }: { funn: Funn }) {
  const perLedd = new Map<string, Sitat[]>();
  for (const s of funn.sitater ?? []) perLedd.set(s.ledd_id, [...(perLedd.get(s.ledd_id) ?? []), s]);
  if (!perLedd.size) return null;
  // Etter advokatens avgjørelse er kildekontrollens utfall ikke lenger kjent i funnet: nøytral markering.
  const kontroll: Kontroll = funn.status === "verifisert" ? "bekreftet" : funn.status === "uverifisert" ? "ubekreftet" : "ukjent";

  return (
    <section>
      <h3 className="mb-3 text-[14px] font-semibold">Lovgrunnlag</h3>
      <div className="flex flex-col gap-3">
        {[...perLedd].map(([leddId, sitater]) => (
          <LeddKort key={leddId} leddId={leddId} sitater={sitater} kontroll={kontroll} />
        ))}
      </div>
    </section>
  );
}

type Kontroll = "bekreftet" | "ubekreftet" | "ukjent";

function LeddKort({ leddId, sitater, kontroll }: { leddId: string; sitater: Sitat[]; kontroll: Kontroll }) {
  const ledd = useQuery({ queryKey: ["ledd", leddId], queryFn: () => hentLedd(leddId), staleTime: Infinity });
  const h = tolkLeddId(leddId);
  const { deler, ikkeFunnet } = ledd.data ? marker(ledd.data.tekst, sitater, kontroll) : { deler: null, ikkeFunnet: sitater };

  return (
    <article className="overflow-hidden rounded-xl border border-linje bg-white">
      <header className="flex items-start justify-between gap-3 border-b border-linje-2 bg-papir-2/60 px-4 py-3">
        <div className="min-w-0">
          <p className="text-[14px] font-semibold leading-snug">{leddTekst(h)}</p>
          {ledd.data?.paragraf_tittel && (
            <p className="mt-0.5 text-[13px] leading-snug text-grafitt">{ledd.data.paragraf_tittel}</p>
          )}
        </div>
        <a
          href={ledd.data?.url ?? `https://lovdata.no/lov/${h.lovId.replace(/^LOV-/, "")}/§${h.paragraf}`}
          target="_blank"
          rel="noreferrer"
          className="inline-flex shrink-0 items-center gap-1.5 rounded-full px-2 py-1 text-[13px] font-medium text-fjord hover:bg-fjord-lys"
        >
          Lovdata <ExternalLink className="size-3.5" aria-hidden />
        </a>
      </header>
      <div className="px-4 py-3.5">
        {ledd.isPending ? (
          <div className="flex flex-col gap-2" aria-busy>
            {[100, 94, 60].map((b) => (
              <div key={b} className="h-2.5 animate-pulse rounded-full bg-linje-2" style={{ width: `${b}%` }} />
            ))}
          </div>
        ) : deler ? (
          <p className="lesetekst text-[15px] text-blekk">{deler}</p>
        ) : null}
        {ikkeFunnet.length > 0 && (
          <div className={deler ? "mt-3 border-t border-linje-2 pt-3" : undefined}>
            {ikkeFunnet.map((s, i) => (
              <blockquote key={i} className="lesetekst border-l-2 border-linje pl-3 text-[15px] italic text-blekk">
                «{s.tekst}»
              </blockquote>
            ))}
          </div>
        )}
      </div>
    </article>
  );
}

const normaliser = (t: string) => t.replace(/\s+/g, " ");

/** Del leddteksten i biter og marker sitatene. Sitater som ikke står ordrett i teksten, returneres for seg. */
function marker(tekst: string, sitater: Sitat[], kontroll: Kontroll) {
  const t = normaliser(tekst);
  const omrader: [number, number][] = [];
  const ikkeFunnet: Sitat[] = [];
  for (const s of sitater) {
    const q = normaliser(s.tekst).trim().replace(/[.…]+$/, "");
    const i = q ? t.indexOf(q) : -1;
    if (i < 0) ikkeFunnet.push(s);
    else omrader.push([i, i + q.length]);
  }
  omrader.sort((a, b) => a[0] - b[0]);
  const slatt: [number, number][] = [];
  for (const o of omrader) {
    const siste = slatt.at(-1);
    if (siste && o[0] <= siste[1]) siste[1] = Math.max(siste[1], o[1]);
    else slatt.push([...o]);
  }
  const deler: ReactNode[] = [];
  let pos = 0;
  slatt.forEach(([a, b], i) => {
    if (a > pos) deler.push(t.slice(pos, a));
    deler.push(
      <mark key={i} className="sitat" data-status={kontroll}>
        {t.slice(a, b)}
      </mark>,
    );
    pos = b;
  });
  if (pos < t.length) deler.push(t.slice(pos));
  return { deler, ikkeFunnet };
}
