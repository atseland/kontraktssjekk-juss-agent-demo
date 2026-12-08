"use client";

import { ChevronDown, Scale } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useState } from "react";
import type { Funn } from "@/lib/api";
import {
  ALVORLIGHET,
  type Fase,
  antallTekst,
  begrepNavn,
  byggerPaBuofl,
  erOmfang,
  erUferdig,
  grupper,
  klausulNummer,
  sorterFunn,
  vurderingNavn,
} from "@/lib/juss";
import { Statusmerke } from "./Statusmerke";

export function Funnliste({ fase, funn, onVelg, laster }: {
  fase: Fase;
  funn: Funn[];
  onVelg: (f: Funn) => void;
  laster: boolean;
}) {
  const omfang = funn.find(erOmfang);
  const uferdige = funn.filter(erUferdig).sort(sorterFunn);
  const g = grupper(funn);
  const vanlige = g.flatMap((x) => x.funn).filter((f) => f.status !== "avvist");
  const jobber = fase === "leser" || fase === "analyserer";

  return (
    <div className="tynn-rull flex min-h-0 flex-1 flex-col overflow-y-auto">
      <div className="sticky top-0 z-10 border-b border-linje-2 bg-papir/95 px-6 pb-4 pt-6 backdrop-blur">
        <h2 className="text-[20px] font-semibold tracking-[-0.01em]">Funn</h2>
        <Telling funn={vanlige} jobber={jobber} />
      </div>

      <div className="flex flex-col gap-7 px-4 pb-10 pt-5 sm:px-6">
        {omfang && <Omfangsvarsel funn={omfang} onVelg={onVelg} />}

        {g.map((gruppe) => (
          <section key={gruppe.id} aria-labelledby={`gruppe-${gruppe.id}`}>
            <div className="mb-2 flex items-baseline justify-between px-2">
              <h3 id={`gruppe-${gruppe.id}`} className="text-[14px] font-semibold">
                {gruppe.tittel}
              </h3>
              <span className="text-[13px] tabular-nums text-dempet">{gruppe.funn.length}</span>
            </div>
            {gruppe.id === "venter" && (
              <p className="mb-2 px-2 text-[13px] leading-snug text-grafitt">
                Kildekontrollen kunne ikke bekrefte disse. Godkjenn eller avvis dem før Word-fila kan lastes ned.
              </p>
            )}
            <ul className="flex flex-col">
              <AnimatePresence initial={false}>
                {gruppe.funn.map((f) => (
                  <motion.li
                    key={f.id}
                    layout="position"
                    initial={{ opacity: 0, y: -6 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0 }}
                    transition={{ duration: 0.25 }}
                  >
                    <FunnRad funn={f} betinget={!!omfang && byggerPaBuofl(f)} onVelg={onVelg} />
                  </motion.li>
                ))}
              </AnimatePresence>
            </ul>
          </section>
        ))}

        {uferdige.length > 0 && <Uferdige funn={uferdige} onVelg={onVelg} />}

        {!laster && funn.length === 0 && <Tom jobber={jobber} fase={fase} />}
      </div>
    </div>
  );
}

function Telling({ funn, jobber }: { funn: Funn[]; jobber: boolean }) {
  const per = (a: Funn["alvorlighet"]) => funn.filter((f) => f.alvorlighet === a && f.vurdering !== "KAN_IKKE_AVGJORES").length;
  const deler = (["hoy", "middels", "lav"] as const).map((a) => ({ a, n: per(a) })).filter((x) => x.n > 0);
  if (!deler.length) {
    return <p className="mt-1 text-[14px] text-grafitt">{jobber ? "Funnene dukker opp etter hvert." : "Ingen funn å vise."}</p>;
  }
  return (
    <p className="mt-1.5 flex flex-wrap items-center gap-x-4 gap-y-1 text-[14px] text-grafitt">
      {deler.map(({ a, n }) => (
        <span key={a} className="inline-flex items-center gap-1.5">
          <span className="size-2 rounded-full" style={{ background: `var(--${a})` }} aria-hidden />
          {n} {ALVORLIGHET[a].navn.toLowerCase()}
        </span>
      ))}
      {jobber && <span className="text-dempet">flere kan komme</span>}
    </p>
  );
}

export function FunnRad({ funn, betinget, onVelg }: { funn: Funn; betinget: boolean; onVelg: (f: Funn) => void }) {
  const nr = klausulNummer(funn);
  const avvist = funn.status === "avvist";
  return (
    <button
      type="button"
      onClick={() => onVelg(funn)}
      className="group relative flex w-full items-start gap-3 rounded-lg px-2 py-2.5 text-left transition-colors hover:bg-papir-2"
    >
      <span
        aria-hidden
        className="mt-[5px] h-[30px] w-[3px] shrink-0 rounded-full"
        style={{ background: avvist ? "var(--linje)" : `var(--${funn.alvorlighet})` }}
      />
      <span className="min-w-0 flex-1">
        <span className={`block text-[15px] font-medium leading-snug ${avvist ? "text-dempet line-through decoration-1" : ""}`}>
          {begrepNavn(funn.begrep)}
        </span>
        <span className="mt-0.5 flex flex-wrap items-center gap-x-2 text-[13px] text-grafitt">
          <span>{nr ? `Punkt ${nr}` : "Hele kontrakten"}</span>
          <span className="text-dempet">{vurderingNavn(funn)}</span>
          {betinget && <span className="text-middels">forutsetter buofl</span>}
        </span>
      </span>
      <Statusmerke status={funn.status} kompakt />
    </button>
  );
}

function Omfangsvarsel({ funn, onVelg }: { funn: Funn; onVelg: (f: Funn) => void }) {
  const avgjort = funn.status === "godkjent" || funn.status === "avvist";
  return (
    <motion.button
      type="button"
      onClick={() => onVelg(funn)}
      initial={{ opacity: 0, y: -4 }}
      animate={{ opacity: 1, y: 0 }}
      className="flex w-full gap-3.5 rounded-xl border border-middels/35 bg-middels-lys/60 p-4 text-left transition-colors hover:bg-middels-lys"
    >
      <Scale className="mt-0.5 size-5 shrink-0 text-middels" aria-hidden />
      <span className="min-w-0">
        <span className="block text-[15px] font-semibold leading-snug">
          Kontrakten kan være utenfor bustadoppføringslova
        </span>
        <span className="mt-1 block text-[14px] leading-snug text-grafitt">
          Funn som bygger på buofl, gjelder bare hvis loven gjelder. De er merket «forutsetter buofl».
        </span>
        <span className="mt-2.5 inline-flex items-center gap-2 text-[13px] font-medium text-fjord">
          {avgjort ? <Statusmerke status={funn.status} /> : "Ta stilling til virkeområdet"}
        </span>
      </span>
    </motion.button>
  );
}

function Uferdige({ funn, onVelg }: { funn: Funn[]; onVelg: (f: Funn) => void }) {
  const [apen, setApen] = useState(false);
  const venter = funn.filter((f) => f.status === "uverifisert").length;
  return (
    <section className="rounded-xl border border-dashed border-linje px-3 py-3">
      <button
        type="button"
        onClick={() => setApen((x) => !x)}
        aria-expanded={apen}
        className="flex w-full items-start gap-3 px-1 text-left"
      >
        <span className="min-w-0 flex-1">
          <span className="block text-[14px] font-semibold">
            {antallTekst(funn.length, "klausul ble", "klausuler ble")} ikke ferdig vurdert
          </span>
          <span className="mt-0.5 block text-[13px] leading-snug text-grafitt">
            Kjøringens kostnadsramme var brukt opp. Les klausulene selv.
            {venter > 0 && ` ${venter} venter på deg.`}
          </span>
        </span>
        <ChevronDown className={`mt-0.5 size-4 shrink-0 text-dempet transition-transform ${apen ? "rotate-180" : ""}`} aria-hidden />
      </button>
      <AnimatePresence initial={false}>
        {apen && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            className="overflow-hidden"
          >
            <ul className="pt-2">
              {funn.map((f) => (
                <li key={f.id}>
                  <FunnRad funn={f} betinget={false} onVelg={onVelg} />
                </li>
              ))}
            </ul>
          </motion.div>
        )}
      </AnimatePresence>
    </section>
  );
}

function Tom({ jobber, fase }: { jobber: boolean; fase: Fase }) {
  if (fase === "feilet") return null;
  return (
    <div className="px-2 py-10 text-center">
      {jobber ? (
        <>
          <div className="mx-auto mb-4 flex w-24 flex-col gap-1.5" aria-hidden>
            {[0, 1, 2].map((i) => (
              <motion.div
                key={i}
                className="h-1.5 rounded-full bg-linje"
                animate={{ opacity: [0.35, 1, 0.35] }}
                transition={{ duration: 1.4, repeat: Infinity, delay: i * 0.18 }}
              />
            ))}
          </div>
          <p className="text-[15px] text-grafitt">Klausulene gjennomgås. Funnene vises her med en gang de er klare.</p>
        </>
      ) : (
        <>
          <p className="text-[16px] font-medium">Ingen funn</p>
          <p className="mx-auto mt-1 max-w-[36ch] text-[14px] text-grafitt">
            Klausulene som ble gjennomgått, er i samsvar med loven og playbooken.
          </p>
        </>
      )}
    </div>
  );
}
