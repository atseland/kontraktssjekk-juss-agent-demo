"use client";

import { AlertTriangle } from "lucide-react";
import { motion, useReducedMotion } from "motion/react";
import { memo, type ReactNode, useEffect, useMemo, useRef } from "react";
import type { Funn, Klausul, Kontrakt } from "@/lib/api";
import { ALVORLIGHET, type Fase, begrepNavn, erUferdig, erVurdert } from "@/lib/juss";

type Props = {
  kontrakt: Kontrakt | null;
  funn: Funn[];
  valgt: Funn | null;
  onVelg: (f: Funn) => void;
  fase: Fase;
  feil: string | null;
};

export function Dokument({ kontrakt, funn, valgt, onVelg, fase, feil }: Props) {
  const rulle = useRef<HTMLDivElement>(null);

  const perKlausul = useMemo(() => {
    const m = new Map<string, Funn[]>();
    for (const f of funn) {
      if (!f.klausul_id) continue;
      m.set(f.klausul_id, [...(m.get(f.klausul_id) ?? []), f]);
    }
    return m;
  }, [funn]);
  const mangler = funn.filter((f) => f.type === "mangel");

  // Vis klausulen til det valgte funnet.
  useEffect(() => {
    if (!valgt?.klausul_id || !rulle.current) return;
    const el = rulle.current.querySelector<HTMLElement>(`[data-klausul="${CSS.escape(valgt.klausul_id)}"]`);
    el?.scrollIntoView({ behavior: "smooth", block: "center" });
  }, [valgt?.klausul_id]);

  const klausuler = kontrakt?.klausuler ?? [];
  const [forste, ...resten] = klausuler;
  const tittel = forste?.nummer === "0" ? forste : null;
  const kropp = tittel ? resten : klausuler;

  return (
    <section aria-label="Kontrakten" className="relative hidden min-h-0 flex-col overflow-hidden lg:flex">
      {fase === "analyserer" && kontrakt && <Skann />}
      <div ref={rulle} className="tynn-rull min-h-0 flex-1 overflow-y-auto px-6 py-10 xl:px-12">
        <article className="relative mx-auto max-w-[720px] overflow-hidden rounded-[10px] border border-linje bg-papir px-8 pb-16 pt-12 shadow-[0_24px_48px_-36px_rgba(22,32,42,0.45)] sm:px-14">
          {feil ? (
            <Stoppet feil={feil} />
          ) : !kontrakt ? (
            <Leser />
          ) : (
            <>
              {tittel && <Tittel klausul={tittel} />}
              <div className="lesetekst text-blekk">
                {kropp.map((k) => (
                  <KlausulBlokk
                    key={k.id}
                    klausul={k}
                    funn={perKlausul.get(k.id)}
                    valgtId={valgt?.klausul_id === k.id ? valgt.id : null}
                    onVelg={onVelg}
                  />
                ))}
              </div>
              {mangler.length > 0 && <Mangler funn={mangler} valgt={valgt} onVelg={onVelg} />}
            </>
          )}
        </article>
      </div>
    </section>
  );
}

function Tittel({ klausul }: { klausul: Klausul }) {
  const [hoved, ...under] = klausul.tekst.split("\n").filter(Boolean);
  return (
    <header className="mb-10 border-b border-linje-2 pb-8">
      <h1 className="font-serif text-[1.75rem] leading-tight tracking-[-0.01em]">{hoved}</h1>
      {under.map((l) => (
        <p key={l} className="mt-2 text-[14px] text-grafitt">
          {l}
        </p>
      ))}
    </header>
  );
}

const erHovedpunkt = (k: Klausul) => !k.nummer.includes(".");

/** Klausulteksten uten nummeret først, delt i avsnitt og enkle tabeller (linjer med « | »). */
function deler(k: Klausul) {
  const linjer = k.tekst.split("\n").filter((l) => l.trim());
  if (linjer[0]?.startsWith(k.nummer + " ")) linjer[0] = linjer[0].slice(k.nummer.length + 1);
  const ut: ({ type: "p"; tekst: string } | { type: "tabell"; rader: string[][] })[] = [];
  for (const l of linjer) {
    if (l.includes(" | ")) {
      const celler = l.split(" | ").map((c) => c.trim());
      const siste = ut.at(-1);
      if (siste?.type === "tabell") siste.rader.push(celler);
      else ut.push({ type: "tabell", rader: [celler] });
    } else ut.push({ type: "p", tekst: l });
  }
  return ut;
}

const KlausulBlokk = memo(function KlausulBlokk({ klausul, funn, valgtId, onVelg }: {
  klausul: Klausul;
  funn?: Funn[];
  valgtId: string | null;
  onVelg: (f: Funn) => void;
}) {
  const alle = deler(klausul);
  let innhold = alle;
  let overskrift: ReactNode = null;
  if (erHovedpunkt(klausul)) {
    const forste = alle[0];
    overskrift = (
      <h2 data-klausul={klausul.id} className="mb-3 mt-9 flex gap-4 font-sans text-[15px] font-semibold tracking-[-0.005em]">
        <span className="w-9 shrink-0 text-dempet">{klausul.nummer}</span>
        <span>{klausul.overskrift ?? (forste?.type === "p" ? forste.tekst : "")}</span>
      </h2>
    );
    // Tekst under overskriften (f.eks. «12 Underskrifter» med avsnitt) vises som en vanlig blokk uten nummer.
    innhold = alle.slice(1);
    if (!innhold.length) {
      if (!funn?.length) return overskrift;
      overskrift = null; // bare en overskrift, men med funn: vis den som en vanlig, merket klausul
      innhold = alle;
    }
  }
  const nummer = overskrift ? "" : klausul.nummer;
  const hoved = funn?.slice().sort((a, b) => ALVORLIGHET[a.alvorlighet].rang - ALVORLIGHET[b.alvorlighet].rang)[0];
  const merket = !!hoved;
  const valgt = !!valgtId;
  const farge = hoved ? markFarge(hoved) : null;
  const velg = () => onVelg(funn!.find((f) => f.id === valgtId) ?? hoved!);

  const tekst = (
    <div className="min-w-0 flex-1">
      {innhold.map((d, i) =>
        d.type === "p" ? (
          <p key={i} className={i > 0 ? "mt-2" : undefined}>
            {d.tekst}
          </p>
        ) : (
          <Tabell key={i} rader={d.rader} />
        ),
      )}
    </div>
  );

  if (!merket) {
    return (
      <>
        {overskrift}
        <div data-klausul={klausul.id} className="relative -mx-3 mb-3 flex gap-4 rounded-md px-3 py-1">
          <span className="w-9 shrink-0 pt-[3px] font-sans text-[13px] text-dempet">{nummer}</span>
          {tekst}
        </div>
      </>
    );
  }

  return (
    <>
      {overskrift}
      <motion.div
        role="button"
        tabIndex={0}
        data-klausul={klausul.id}
        onClick={velg}
        onKeyDown={(e) => {
          if (e.key === "Enter" || e.key === " ") {
            e.preventDefault();
            velg();
          }
        }}
        aria-pressed={valgt}
        aria-label={`Punkt ${klausul.nummer}: ${begrepNavn(hoved!.begrep)}`}
        className={`relative -mx-3 mb-3 flex w-[calc(100%+1.5rem)] cursor-pointer gap-4 rounded-md px-3 py-1 text-left transition-colors ${
          valgt ? "bg-fjord-lys/70" : "hover:bg-papir-2"
        }`}
      >
        <motion.span
          aria-hidden
          className="absolute -left-[9px] top-1 bottom-1 w-[3px] origin-top rounded-full"
          style={{ background: farge!.farge, opacity: farge!.dempet ? 0.45 : 1 }}
          initial={{ scaleY: 0 }}
          animate={{ scaleY: 1 }}
          transition={{ type: "spring", stiffness: 120, damping: 18 }}
        />
        <span className="w-9 shrink-0 pt-[3px] font-sans text-[13px] font-semibold" style={{ color: farge!.farge }}>
          {nummer}
        </span>
        {tekst}
      </motion.div>
    </>
  );
});

function markFarge(f: Funn): { farge: string; dempet: boolean } {
  if (f.status === "avvist") return { farge: "var(--dempet)", dempet: true };
  const dempet = erUferdig(f) || (f.vurdering === "KAN_IKKE_AVGJORES" && !erVurdert(f));
  return { farge: `var(--${f.alvorlighet})`, dempet };
}

function Tabell({ rader }: { rader: string[][] }) {
  const [hode, ...kropp] = rader;
  return (
    <div className="my-3 overflow-x-auto">
      <table className="w-full border-collapse font-sans text-[13px] leading-snug">
        <thead>
          <tr>
            {hode.map((c, i) => (
              <th key={i} className="border-b border-linje py-1.5 pr-4 text-left font-medium text-grafitt">
                {c}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {kropp.map((r, i) => (
            <tr key={i}>
              {r.map((c, j) => (
                <td key={j} className="border-b border-linje-2 py-1.5 pr-4 align-top">
                  {c}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Mangler({ funn, valgt, onVelg }: { funn: Funn[]; valgt: Funn | null; onVelg: (f: Funn) => void }) {
  return (
    <section className="mt-12 border-t border-dashed border-linje pt-8 font-sans">
      <h2 className="mb-3 text-[15px] font-semibold">Ikke regulert i kontrakten</h2>
      <ul className="flex flex-col gap-2">
        {funn.map((f) => (
          <li key={f.id}>
            <button
              type="button"
              onClick={() => onVelg(f)}
              className={`w-full rounded-md border border-dashed px-4 py-3 text-left text-[14px] transition-colors ${
                valgt?.id === f.id ? "border-fjord bg-fjord-lys/60" : "border-linje hover:bg-papir-2"
              }`}
            >
              <span className="font-medium">{begrepNavn(f.begrep)}</span>
              <span className="text-grafitt"> mangler</span>
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}

function Leser() {
  return (
    <div aria-busy className="flex flex-col gap-3">
      <p className="mb-6 font-sans text-[14px] text-grafitt">Leser kontrakten og deler den i klausuler …</p>
      {[70, 92, 84, 96, 60, 0, 88, 94, 72].map((b, i) =>
        b === 0 ? (
          <div key={i} className="h-4" />
        ) : (
          <motion.div
            key={i}
            className="h-2.5 rounded-full bg-linje-2"
            style={{ width: `${b}%` }}
            animate={{ opacity: [0.5, 1, 0.5] }}
            transition={{ duration: 1.6, repeat: Infinity, delay: i * 0.08 }}
          />
        ),
      )}
    </div>
  );
}

function Stoppet({ feil }: { feil: string }) {
  return (
    <div className="font-sans">
      <AlertTriangle className="mb-3 size-5 text-hoy" aria-hidden />
      <h2 className="text-[17px] font-semibold">Gjennomgangen stoppet</h2>
      <p className="mt-2 max-w-[60ch] text-[15px] text-grafitt">{feil}</p>
      <p className="mt-4 text-[15px] text-grafitt">Last opp kontrakten på nytt fra forsiden for å prøve igjen.</p>
    </div>
  );
}

/** Et svakt lysbånd som går nedover arket mens klausulene gjennomgås. */
function Skann() {
  // MotionConfig demper bare transform og layout; dette er en animasjon av «top», så vi sjekker selv.
  if (useReducedMotion()) return null;
  return (
    <motion.div
      aria-hidden
      className="pointer-events-none absolute inset-x-6 z-10 mx-auto h-32 max-w-[720px] xl:inset-x-12"
      style={{ background: "linear-gradient(180deg, transparent, var(--fjord-lys) 70%, transparent)", mixBlendMode: "multiply" }}
      initial={{ top: "-8rem" }}
      animate={{ top: "100%" }}
      transition={{ duration: 3.6, ease: "easeInOut", repeat: Infinity, repeatDelay: 0.8 }}
    />
  );
}
