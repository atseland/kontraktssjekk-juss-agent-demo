"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import { ApiFeil, type Funn, hentFunn, hentKjoring, hentKontrakt } from "@/lib/api";
import { husk } from "@/lib/historikk";
import { blarekkefolge, fase as finnFase } from "@/lib/juss";
import { Dokument } from "./Dokument";
import { Funnpanel } from "./Funnpanel";
import { Topplinje } from "./Topplinje";

export function Arbeidsflate({ id }: { id: string }) {
  const klient = useQueryClient();

  const kjoring = useQuery({
    queryKey: ["kjoring", id],
    queryFn: () => hentKjoring(id),
    // Fremdrift hentes hvert sekund mens løypa jobber (docs/kontrakter.md §2), sjeldnere mens den venter.
    refetchInterval: (q) => {
      const s = q.state.data?.status;
      if (s === "ferdig" || s === "feilet") return false;
      return s === "venter_vurdering" ? 3000 : 1000;
    },
  });
  const fase = finnFase(kjoring.data);
  const jobber = fase === "leser" || fase === "analyserer";

  const kontrakt = useQuery({
    queryKey: ["kontrakt", id],
    queryFn: () => hentKontrakt(id),
    enabled: !!kjoring.data && fase !== "feilet",
    refetchInterval: (q) => (q.state.data ? false : 1500),
    staleTime: Infinity,
  });

  const funn = useQuery({
    queryKey: ["funn", id],
    queryFn: () => hentFunn(id),
    enabled: !!kjoring.data,
    refetchInterval: jobber ? 2000 : false,
  });

  // Hent funnene på nytt når løypa skifter fase, så listen er komplett når analysen er ferdig.
  useEffect(() => {
    if (kjoring.data) klient.invalidateQueries({ queryKey: ["funn", id] });
  }, [fase, id, klient, kjoring.data]);

  useEffect(() => {
    if (kontrakt.data) husk({ id, filnavn: kontrakt.data.filnavn, startet: kjoring.data?.startet ?? new Date().toISOString() });
  }, [id, kontrakt.data, kjoring.data?.startet]);

  const alle = useMemo(() => funn.data ?? [], [funn.data]);
  const rekkefolge = useMemo(() => blarekkefolge(alle), [alle]);
  const [valgtId, setValgtId] = useState<string | null>(null);
  const valgt = rekkefolge.find((f) => f.id === valgtId) ?? null;

  const velg = useCallback((f: Funn | null) => setValgtId(f?.id ?? null), []);

  if (kjoring.error) return <IkkeFunnet feil={kjoring.error} />;
  if (funn.error && !funn.data) return <IkkeFunnet feil={funn.error} />;

  return (
    <div className="flex h-dvh flex-col">
      <Topplinje id={id} kjoring={kjoring.data} kontrakt={kontrakt.data ?? null} funn={alle} />
      <div className="grid min-h-0 flex-1 grid-rows-[minmax(0,1fr)] lg:grid-cols-[minmax(0,1fr)_minmax(440px,40%)]">
        <Dokument
          kontrakt={kontrakt.data ?? null}
          funn={alle}
          valgt={valgt}
          onVelg={velg}
          fase={fase}
          feil={fase === "feilet" ? kjoring.data?.feil ?? "Gjennomgangen stoppet." : null}
        />
        <Funnpanel
          kjoringId={id}
          fase={fase}
          funn={alle}
          rekkefolge={rekkefolge}
          kontrakt={kontrakt.data ?? null}
          valgt={valgt}
          onVelg={velg}
          laster={funn.isPending}
        />
      </div>
    </div>
  );
}

function IkkeFunnet({ feil }: { feil: Error }) {
  const ikkeFunnet = feil instanceof ApiFeil && feil.status === 404;
  return (
    <main className="grid min-h-dvh place-items-center px-6">
      <div className="max-w-md">
        <AlertTriangle className="mb-4 size-6 text-middels" aria-hidden />
        <h1 className="font-serif text-2xl">{ikkeFunnet ? "Fant ikke gjennomgangen" : "Fikk ikke kontakt med tjenesten"}</h1>
        <p className="mt-2 text-grafitt">
          {ikkeFunnet
            ? "Lenken peker på en gjennomgang som ikke finnes. Start en ny fra forsiden."
            : "API-et svarer ikke. Sjekk at det kjører på maskinen, og last siden på nytt."}
        </p>
        <Link href="/" className="mt-6 inline-block rounded-full bg-blekk px-5 py-2.5 text-[15px] font-medium text-papir hover:bg-fjord">
          Til forsiden
        </Link>
      </div>
    </main>
  );
}
