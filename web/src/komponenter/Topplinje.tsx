"use client";

import { Check, Download, LoaderCircle } from "lucide-react";
import { motion } from "motion/react";
import { useEffect, useState } from "react";
import { DEMO, docxUrl, type Funn, type Kjoring, type Kontrakt } from "@/lib/api";
import { antallTekst, erUferdig, fase as finnFase, venterPaAdvokat } from "@/lib/juss";
import { Merke } from "./Merke";

export function Topplinje({ id, kjoring, kontrakt, funn }: {
  id: string;
  kjoring?: Kjoring;
  kontrakt: Kontrakt | null;
  funn: Funn[];
}) {
  const fase = finnFase(kjoring);
  const venter = funn.filter(venterPaAdvokat).length;
  const klar = fase === "ferdig";

  return (
    <header className="flex h-[60px] shrink-0 items-center gap-4 border-b border-linje bg-papir px-4 sm:px-5">
      <Merke kompakt />
      <div className="h-6 w-px bg-linje" aria-hidden />
      <div className="min-w-0 flex-1">
        <p className="truncate text-[15px] font-medium leading-tight" title={kontrakt?.filnavn}>
          {kontrakt?.filnavn ?? "Ny kontrakt"}
        </p>
        <Status kjoring={kjoring} venter={venter} uferdige={funn.filter(erUferdig).length} />
      </div>

      <a
        href={klar ? docxUrl(id) : undefined}
        aria-disabled={!klar}
        title={klar ? (DEMO ? "Eksempelfil fra den innspilte kjøringen, med vurderingene derfra" : "Kontrakten med funnene som kommentarer") : "Blir klar når alle funn som venter på deg, er vurdert"}
        className={`inline-flex shrink-0 items-center gap-2 rounded-full px-4 py-2 text-[14px] font-medium transition-colors ${
          klar ? "bg-blekk text-papir hover:bg-fjord" : "pointer-events-none border border-linje text-dempet"
        }`}
      >
        <Download className="size-4" aria-hidden />
        <span className="hidden sm:inline">{DEMO ? "Last ned eksempelfil" : "Last ned Word-fil"}</span>
        <span className="sm:hidden">Word</span>
      </a>
    </header>
  );
}

function Status({ kjoring, venter, uferdige }: { kjoring?: Kjoring; venter: number; uferdige: number }) {
  const fase = finnFase(kjoring);
  const sek = useMedgatt(kjoring?.startet, fase === "leser" || fase === "analyserer");
  const tid = `${Math.floor(sek / 60)}:${String(sek % 60).padStart(2, "0")}`;
  const linje = "flex items-center gap-2 text-[13px] leading-tight";

  if ((fase === "leser" || fase === "analyserer") && sek > HENGER_ETTER_SEK) {
    return (
      <p className={`${linje} text-middels`}>
        <span className="size-1.5 rounded-full bg-middels" aria-hidden />
        <span className="sm:hidden">Kan ha stoppet</span>
        <span className="hidden sm:inline">
          Startet for {Math.floor(sek / 60) > 120 ? `${Math.floor(sek / 3600)} timer` : `${Math.floor(sek / 60)} minutter`} siden. Gjennomgangen kan ha stoppet
        </span>
      </p>
    );
  }
  if (fase === "leser") {
    return (
      <p className={`${linje} text-grafitt`}>
        <LoaderCircle className="size-3.5 animate-spin" aria-hidden /> Leser kontrakten
      </p>
    );
  }
  if (fase === "analyserer" && kjoring && kjoring.fremdrift.klausuler === 0) {
    return (
      <p className={`${linje} text-grafitt`}>
        <LoaderCircle className="size-3.5 animate-spin" aria-hidden /> Leser kontrakten
      </p>
    );
  }
  if (fase === "analyserer" && kjoring) {
    const { klausuler, ferdige } = kjoring.fremdrift;
    const andel = klausuler ? ferdige / klausuler : 0;
    return (
      <div className={`${linje} text-grafitt`}>
        <span>
          Gjennomgår klausul {ferdige} av {klausuler}
        </span>
        <span className="relative hidden h-1 w-28 overflow-hidden rounded-full bg-linje-2 sm:block" aria-hidden>
          <motion.span
            className="absolute inset-y-0 left-0 rounded-full bg-fjord"
            animate={{ width: `${Math.max(4, andel * 100)}%` }}
            transition={{ type: "spring", stiffness: 80, damping: 20 }}
          />
        </span>
        <span className="hidden text-dempet md:inline">{tid} · {DEMO ? "avspilling av en ekte kjøring" : "vanligvis 2–4 min"}</span>
      </div>
    );
  }
  if (fase === "venter") {
    if (venter === 0 && uferdige === 0) {
      return (
        <p className={`${linje} text-grafitt`}>
          <LoaderCircle className="size-3.5 animate-spin" aria-hidden /> Alt er vurdert. Lager Word-fila
        </p>
      );
    }
    return (
      <p className={`${linje} text-middels`}>
        <span className="size-1.5 rounded-full bg-middels" aria-hidden />
        {antallTekst(venter, "funn venter", "funn venter")} på din vurdering
      </p>
    );
  }
  if (fase === "ferdig") {
    return (
      <p className={`${linje} text-kontroll`}>
        <Check className="size-3.5" aria-hidden /> Ferdig gjennomgått
      </p>
    );
  }
  return <p className={`${linje} text-hoy`}>Gjennomgangen stoppet</p>;
}

function useMedgatt(startet: string | undefined, aktiv: boolean) {
  const [na, setNa] = useState(() => Date.now());
  useEffect(() => {
    if (!aktiv) return;
    const t = setInterval(() => setNa(Date.now()), 1000);
    return () => clearInterval(t);
  }, [aktiv]);
  if (!startet) return 0;
  return Math.max(0, Math.round((na - new Date(startet).getTime()) / 1000));
}

/** En vanlig gjennomgang tar 2–4 min. API-et gir ikke tidspunkt for siste fremdrift, så etter 20 min fra start sier vi fra i stedet for å telle videre. */
const HENGER_ETTER_SEK = 20 * 60;
