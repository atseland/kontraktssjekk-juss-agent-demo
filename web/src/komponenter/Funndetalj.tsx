"use client";

import { ArrowLeft, ChevronDown, ChevronUp, ShieldAlert, ShieldCheck, UserCheck } from "lucide-react";
import type { Funn, Kontrakt } from "@/lib/api";
import {
  ALVORLIGHET,
  AVGJORT_AV,
  begrepNavn,
  byggerPaBuofl,
  erOmfang,
  klausulNummer,
  vurderingNavn,
} from "@/lib/juss";
import { Forslag } from "./Forslag";
import { Lovgrunnlag } from "./Lovgrunnlag";
import { Vurdering } from "./Vurdering";

type Props = {
  kjoringId: string;
  funn: Funn;
  alle: Funn[];
  rekkefolge: Funn[];
  indeks: number;
  kontrakt: Kontrakt | null;
  /** Kjøringen er avsluttet og Word-fila skrevet; vurderingene kan ikke endres lenger. */
  laast: boolean;
  onVelg: (f: Funn | null) => void;
};

export function Funndetalj({ kjoringId, funn, alle, rekkefolge, indeks, kontrakt, laast, onVelg }: Props) {
  const klausul = kontrakt?.klausuler?.find((k) => k.id === funn.klausul_id) ?? null;
  const omfang = alle.find(erOmfang);
  const betinget = !!omfang && !erOmfang(funn) && byggerPaBuofl(funn);
  const nr = klausulNummer(funn);

  return (
    <>
      <nav className="flex h-12 shrink-0 items-center justify-between border-b border-linje-2 px-3">
        <button
          type="button"
          onClick={() => onVelg(null)}
          className="inline-flex items-center gap-1.5 rounded-full px-2.5 py-1.5 text-[14px] font-medium text-grafitt hover:bg-papir-2 hover:text-blekk"
        >
          <ArrowLeft className="size-4" aria-hidden /> Alle funn
        </button>
        <div className="flex items-center gap-1 text-[13px] text-dempet">
          <span className="mr-1">
            {indeks + 1} av {rekkefolge.length}
          </span>
          <BlaKnapp tittel="Forrige funn (k)" disabled={indeks <= 0} onClick={() => onVelg(rekkefolge[indeks - 1])}>
            <ChevronUp className="size-4" aria-hidden />
          </BlaKnapp>
          <BlaKnapp
            tittel="Neste funn (j)"
            disabled={indeks >= rekkefolge.length - 1}
            onClick={() => onVelg(rekkefolge[indeks + 1])}
          >
            <ChevronDown className="size-4" aria-hidden />
          </BlaKnapp>
        </div>
      </nav>

      <div key={funn.id} className="tynn-rull min-h-0 flex-1 overflow-y-auto">
        <div className="flex flex-col gap-7 px-6 pb-10 pt-6">
          <header>
            <p className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[13px] font-medium">
              <span
                className="inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5"
                style={{ background: `var(--${funn.alvorlighet}-lys)`, color: `var(--${funn.alvorlighet})` }}
              >
                {ALVORLIGHET[funn.alvorlighet].navn} alvorlighet
              </span>
              <span className="text-grafitt">{vurderingNavn(funn)}</span>
            </p>
            <h2 className="mt-3 text-[24px] font-semibold leading-tight tracking-[-0.015em]">{begrepNavn(funn.begrep)}</h2>
            <p className="mt-1 text-[14px] text-grafitt">
              {erOmfang(funn) ? "Gjelder hele kontrakten" : nr ? `Punkt ${nr} i kontrakten` : "Mangler i kontrakten"}
            </p>
          </header>

          {betinget && (
            <button
              type="button"
              onClick={() => onVelg(omfang!)}
              className="-mt-3 rounded-lg border border-middels/30 bg-middels-lys/50 px-3.5 py-2.5 text-left text-[14px] leading-snug text-blekk hover:bg-middels-lys"
            >
              Forutsetter at bustadoppføringslova gjelder.{" "}
              <span className="font-medium text-fjord">Se varselet om virkeområdet</span>
            </button>
          )}

          <Kildekontroll funn={funn} laast={laast} />

          <section>
            <h3 className="mb-2 text-[14px] font-semibold">Begrunnelse</h3>
            <p className="text-[15.5px] leading-[1.6] text-blekk">{funn.begrunnelse}</p>
          </section>

          {klausul && (
            <section className="lg:hidden">
              <h3 className="mb-2 text-[14px] font-semibold">Klausulen</h3>
              <p className="lesetekst whitespace-pre-line rounded-xl bg-papir-2 px-4 py-3 text-[15px]">{klausul.tekst}</p>
            </section>
          )}

          <Lovgrunnlag funn={funn} />

          {funn.forslag_tekst && <Forslag key={funn.id} forslag={funn.forslag_tekst} original={klausul?.tekst ?? null} />}

          {(funn.regelbrudd?.length ?? 0) > 0 && (
            <section>
              <h3 className="mb-2 text-[14px] font-semibold">Regelsjekk</h3>
              <ul className="flex flex-col gap-2">
                {funn.regelbrudd!.map((r) => (
                  <li key={r.regel_id + r.felt} className="rounded-lg bg-papir-2 px-3.5 py-2.5 text-[14px]">
                    <span className="font-medium">{r.krav}</span>
                    {r.verdi != null && (
                      <span className="text-grafitt"> Kontrakten har {String(r.verdi)}.</span>
                    )}
                    <span className="ml-1 text-[12px] text-dempet">{r.regel_id}</span>
                  </li>
                ))}
              </ul>
            </section>
          )}

          <p className="text-[13px] text-dempet">Avgjort av: {AVGJORT_AV[funn.avgjort_av]}</p>
        </div>
      </div>

      <Vurdering key={`vurdering-${funn.id}`} kjoringId={kjoringId} funn={funn} rekkefolge={rekkefolge} laast={laast} onVelg={onVelg} />
    </>
  );
}

function BlaKnapp({ tittel, disabled, onClick, children }: {
  tittel: string;
  disabled: boolean;
  onClick: () => void;
  children: React.ReactNode;
}) {
  return (
    <button
      type="button"
      title={tittel}
      aria-label={tittel}
      disabled={disabled}
      onClick={onClick}
      className="grid size-8 place-items-center rounded-full text-grafitt hover:bg-papir-2 hover:text-blekk disabled:opacity-30 disabled:hover:bg-transparent"
    >
      {children}
    </button>
  );
}

/** Hva kildekontrollen sa om funnet. Dette er salgspoenget, så det står øverst og i klartekst. */
function Kildekontroll({ funn, laast }: { funn: Funn; laast: boolean }) {
  const harSitat = (funn.sitater?.length ?? 0) > 0;
  if (funn.status === "verifisert") {
    return (
      <Boks farge="kontroll" Ikon={ShieldCheck} tittel="Kildekontrollert">
        Sitatet står ordrett i loven, og en egen kontroll har bekreftet at leddet støtter vurderingen.
      </Boks>
    );
  }
  if (funn.status === "uverifisert") {
    return (
      <Boks farge="middels" Ikon={ShieldAlert} tittel="Ikke bekreftet av kildekontrollen">
        {harSitat
          ? "Kontrollen kunne ikke bekrefte at lovteksten støtter vurderingen. Les leddet før du avgjør."
          : "Funnet har ikke noe lovsitat å kontrollere. Vurder det ut fra kontraktsteksten."}
      </Boks>
    );
  }
  return (
    <Boks farge="fjord" Ikon={UserCheck} tittel={funn.status === "godkjent" ? "Godkjent av advokat" : "Avvist av advokat"}>
      {laast ? "Funnet er vurdert, og Word-fila er laget." : "Funnet er vurdert. Du kan endre vurderingen nederst."}
    </Boks>
  );
}

function Boks({ farge, Ikon, tittel, children }: {
  farge: "kontroll" | "middels" | "fjord";
  Ikon: typeof ShieldCheck;
  tittel: string;
  children: React.ReactNode;
}) {
  return (
    <div
      className="flex gap-3 rounded-xl px-4 py-3"
      style={{ background: `color-mix(in srgb, var(--${farge}) 9%, white)` }}
    >
      <Ikon className="mt-0.5 size-5 shrink-0" style={{ color: `var(--${farge})` }} aria-hidden />
      <div>
        <p className="text-[14px] font-semibold" style={{ color: `var(--${farge})` }}>
          {tittel}
        </p>
        <p className="mt-0.5 text-[14px] leading-snug text-grafitt">{children}</p>
      </div>
    </div>
  );
}
