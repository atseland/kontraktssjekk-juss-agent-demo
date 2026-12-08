"use client";

import { useMutation, useQueries, useQuery } from "@tanstack/react-query";
import { ArrowUpFromLine, FileText, LoaderCircle } from "lucide-react";
import { motion } from "motion/react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { EKSEMPLER, startEksempel } from "@/demo";
import { ApiFeil, DEMO, hentKontrakt, listKjoringer, startGjennomgang } from "@/lib/api";
import { husk, lesHistorikk, type Oppføring } from "@/lib/historikk";
import { datoTekst } from "@/lib/juss";
import { Merke } from "./Merke";

const TILLATT = [".docx", ".pdf"];

export function Start() {
  const router = useRouter();
  const [historikk, setHistorikk] = useState<Oppføring[]>([]);
  useEffect(() => setHistorikk(lesHistorikk()), []);
  const kjoringer = useQuery({ queryKey: ["kjoringer"], queryFn: () => listKjoringer(6), staleTime: 10_000 });
  // Listen kommer fra API-et. Lokal historikk brukes bare til filnavn vi allerede kjenner,
  // og som reserve hvis API-et ikke svarer.
  const kjente = new Map(historikk.map((o) => [o.id, o]));
  const liste: Oppføring[] = kjoringer.data
    ? kjoringer.data.map((k) => ({ id: k.id, filnavn: kjente.get(k.id)?.filnavn, startet: k.startet, status: k.status }))
    : kjoringer.isError ? historikk : [];

  const start = useMutation({
    mutationFn: startGjennomgang,
    onSuccess: (id, fil) => {
      husk({ id, filnavn: fil.name, startet: new Date().toISOString() });
      router.push(`/kjoring/${id}`);
    },
  });

  return (
    <div className="min-h-full">
      <header className="mx-auto flex max-w-5xl items-center px-6 pt-7 sm:px-10">
        <Merke />
      </header>

      <main className="mx-auto grid max-w-5xl grid-cols-1 gap-14 px-6 pb-20 pt-16 sm:px-10 lg:grid-cols-[1.05fr_1fr] lg:gap-16 lg:pt-24">
        <section>
          <h1 className="max-w-[17ch] font-serif text-[2.6rem] leading-[1.08] tracking-[-0.015em] text-blekk sm:text-[3.1rem]">
            Gå gjennom en kontrakt om oppføring av bolig
          </h1>
          <p className="mt-6 max-w-[46ch] text-[17px] leading-relaxed text-grafitt">
            Du får klausulene som strider mot bustadoppføringslova eller avviker fra playbooken, med forslag
            til ny tekst og ordrett lovsitat. Sitater som ikke kan bekreftes, legges frem for deg. Du avgjør
            hvert funn.
          </p>
          <Slik />
        </section>

        <section className="flex flex-col gap-10">
          {DEMO ? (
            <Eksempler />
          ) : (
            <>
              <Slipp
                opptatt={start.isPending}
                feil={start.error ? feilTekst(start.error) : null}
                onFil={(fil) => start.mutate(fil)}
              />
              {liste.length > 0 && <Tidligere liste={liste} />}
            </>
          )}
        </section>
      </main>
    </div>
  );
}

function Slik() {
  const steg = [
    DEMO
      ? ["Velg en kontrakt", "Demoen spiller av en ekte gjennomgang, kortet ned til under et halvt minutt."]
      : ["Last opp", "Word eller PDF. Gjennomgangen tar vanligvis 2–4 minutter."],
    ["Les funnene", "Hvert funn står ved siden av klausulen, med lovteksten det bygger på."],
    ["Avgjør", "Godkjenn eller avvis. Så laster du ned kontrakten med kommentarer i Word."],
  ];
  return (
    <ol className="mt-12 grid max-w-[46ch] gap-5 border-l border-linje pl-6">
      {steg.map(([tittel, tekst]) => (
        <li key={tittel} className="relative">
          <span aria-hidden className="absolute -left-[30.5px] top-[7px] size-[11px] rounded-full border-2 border-flate bg-dempet" />
          <p className="font-medium text-blekk">{tittel}</p>
          <p className="text-[15px] text-grafitt">{tekst}</p>
        </li>
      ))}
    </ol>
  );
}

/** Demo: velg en av de innspilte kontraktene i stedet for å laste opp. */
function Eksempler() {
  const router = useRouter();
  const start = useMutation({ mutationFn: startEksempel, onSuccess: (id) => router.push(`/kjoring/${id}`) });
  return (
    <div>
      <h2 className="mb-3 text-[14px] font-medium text-grafitt">Velg en eksempelkontrakt</h2>
      <ul className="flex flex-col gap-3">
        {EKSEMPLER.map((e) => (
          <li key={e.kort}>
            <button
              type="button"
              disabled={start.isPending}
              onClick={() => start.mutate(e.kort)}
              className="group flex w-full items-start gap-4 rounded-[12px] border border-linje bg-papir px-5 py-4 text-left shadow-[0_1px_0_rgba(22,32,42,0.04),0_12px_30px_-24px_rgba(22,32,42,0.35)] transition-colors hover:border-fjord disabled:opacity-60"
            >
              <FileText className="mt-0.5 size-5 shrink-0 text-dempet transition-colors group-hover:text-fjord" aria-hidden />
              <span className="flex-1">
                <span className="block text-[16px] font-medium text-blekk">{e.tittel}</span>
                <span className="block text-[14px] text-grafitt">{e.tekst}</span>
              </span>
              {start.isPending && start.variables === e.kort && (
                <LoaderCircle className="mt-1 size-4 shrink-0 animate-spin text-dempet" aria-hidden />
              )}
            </button>
          </li>
        ))}
      </ul>
      <p className="mt-4 max-w-[52ch] text-[13px] leading-relaxed text-dempet">
        Dette er innspilte kjøringer av ekte gjennomganger av syntetiske kontrakter. Ingen analyse skjer live, og
        ingenting du gjør her, sendes noe sted.
      </p>
    </div>
  );
}

function feilTekst(e: Error): string {
  if (e instanceof ApiFeil) return e.detalj ? `${e.message}. ${e.detalj}` : e.message;
  return "Fikk ikke kontakt med tjenesten. Sjekk at API-et kjører, og prøv igjen.";
}

function Slipp({ opptatt, feil, onFil }: { opptatt: boolean; feil: string | null; onFil: (f: File) => void }) {
  const input = useRef<HTMLInputElement>(null);
  const [over, setOver] = useState(false);
  const [lokalFeil, setLokalFeil] = useState<string | null>(null);

  function velg(fil: File | undefined) {
    if (!fil) return;
    if (!TILLATT.some((s) => fil.name.toLowerCase().endsWith(s))) {
      setLokalFeil("Bare .docx og .pdf kan gjennomgås.");
      return;
    }
    setLokalFeil(null);
    onFil(fil);
  }

  const melding = lokalFeil ?? feil;

  return (
    <div>
      <motion.button
        type="button"
        disabled={opptatt}
        onClick={() => input.current?.click()}
        onDragOver={(e) => {
          e.preventDefault();
          setOver(true);
        }}
        onDragLeave={() => setOver(false)}
        onDrop={(e) => {
          e.preventDefault();
          setOver(false);
          velg(e.dataTransfer.files[0]);
        }}
        animate={{ scale: over ? 1.015 : 1 }}
        transition={{ type: "spring", stiffness: 300, damping: 24 }}
        className={`group relative flex aspect-[5/4] w-full flex-col items-center justify-center gap-5 overflow-hidden rounded-[14px] border bg-papir px-8 text-center shadow-[0_1px_0_rgba(22,32,42,0.04),0_18px_40px_-24px_rgba(22,32,42,0.35)] transition-colors ${
          over ? "border-fjord" : "border-linje hover:border-dempet"
        }`}
      >
        <Ark aktiv={over || opptatt} />
        {opptatt ? (
          <span className="flex items-center gap-2 text-[15px] text-grafitt">
            <LoaderCircle className="size-4 animate-spin" aria-hidden /> Laster opp
          </span>
        ) : (
          <span className="flex flex-col items-center gap-1.5">
            <span className="inline-flex items-center gap-2 rounded-full bg-blekk px-5 py-2.5 text-[15px] font-medium text-papir transition-colors group-hover:bg-fjord">
              <ArrowUpFromLine className="size-4" aria-hidden /> Velg kontrakt
            </span>
            <span className="text-[14px] text-dempet">eller slipp fila her</span>
          </span>
        )}
      </motion.button>
      <input
        ref={input}
        type="file"
        accept=".docx,.pdf,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        className="sr-only"
        onChange={(e) => {
          velg(e.target.files?.[0]);
          e.target.value = "";
        }}
      />
      {melding && (
        <p role="alert" className="mt-3 text-[14px] text-hoy">
          {melding}
        </p>
      )}
    </div>
  );
}

/** Et stilisert kontraktsark i slippsonen. Linjene markeres når en fil holdes over. */
function Ark({ aktiv }: { aktiv: boolean }) {
  const linjer = [92, 78, 85, 60, 88, 72, 40];
  return (
    <div aria-hidden className="relative w-[46%] rounded-md border border-linje-2 bg-white px-4 py-4 shadow-sm">
      <div className="mb-3 h-1.5 w-1/2 rounded-full bg-blekk/70" />
      <div className="flex flex-col gap-2">
        {linjer.map((b, i) => (
          <motion.div
            key={i}
            className="h-1 rounded-full"
            style={{ width: `${b}%` }}
            animate={{
              backgroundColor: aktiv && (i === 2 || i === 4) ? (i === 2 ? "#a4262c" : "#9a6210") : "#d3d9d6",
            }}
            transition={{ delay: aktiv ? i * 0.05 : 0, duration: 0.25 }}
          />
        ))}
      </div>
    </div>
  );
}

function Tidligere({ liste }: { liste: Oppføring[] }) {
  const vis = liste.slice(0, 6);
  // Filnavnet står på kontrakten. Det hentes bare for rader vi ikke kjenner navnet på.
  const kontrakter = useQueries({
    queries: vis.map((o) => ({
      queryKey: ["kontrakt", o.id],
      queryFn: () => hentKontrakt(o.id),
      enabled: !o.filnavn,
      staleTime: Infinity,
    })),
  });

  return (
    <div>
      <h2 className="mb-2 text-[14px] font-medium text-grafitt">Siste gjennomganger</h2>
      <ul className="divide-y divide-linje border-y border-linje">
        {vis.map((o, i) => {
          const filnavn = o.filnavn ?? kontrakter[i]?.data?.filnavn;
          return (
            <li key={o.id}>
              <Link
                href={`/kjoring/${o.id}`}
                onClick={() => husk({ id: o.id, filnavn, startet: o.startet })}
                className="flex items-center gap-3 py-3 text-[15px] transition-colors hover:text-fjord"
              >
                <FileText className="size-4 shrink-0 text-dempet" aria-hidden />
                <span className="min-w-0 flex-1 truncate">{filnavn ?? "Kontrakt"}</span>
                <span className="shrink-0 text-[13px] text-dempet">{statusKort(o.status)}</span>
                <span className="w-28 shrink-0 text-right text-[13px] text-dempet">{datoTekst(o.startet)}</span>
              </Link>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

function statusKort(s: string | undefined) {
  switch (s) {
    case "mottatt":
    case "parser":
    case "analyserer": return "Pågår";
    case "venter_vurdering": return "Venter på deg";
    case "ferdig": return "Ferdig";
    case "feilet": return "Feilet";
    default: return "";
  }
}
