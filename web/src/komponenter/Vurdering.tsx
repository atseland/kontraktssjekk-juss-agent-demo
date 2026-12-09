"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Check, LoaderCircle, X } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { ApiFeil, DEMO, type Funn, vurderFunn } from "@/lib/api";
import { erOmfang } from "@/lib/juss";

type Svar = "godkjent" | "avvist";

/** Advokatens avgjørelse. Står fast nederst i panelet, så den alltid er ett klikk unna. */
export function Vurdering({ kjoringId, funn, rekkefolge, laast, onVelg }: {
  kjoringId: string;
  laast: boolean;
  funn: Funn;
  rekkefolge: Funn[];
  onVelg: (f: Funn | null) => void;
}) {
  const klient = useQueryClient();
  const [kommentar, setKommentar] = useState("");
  const [visKommentar, setVisKommentar] = useState(false);

  const vurder = useMutation({
    mutationFn: (status: Svar) => vurderFunn(funn, status, kommentar),
    onSuccess: (oppdatert, status) => {
      const forrige = klient.getQueryData<Funn[]>(["funn", kjoringId]) ?? [];
      const liste = forrige.map((f) => (f.id === oppdatert.id ? oppdatert : f));
      klient.setQueryData(["funn", kjoringId], liste);
      klient.invalidateQueries({ queryKey: ["kjoring", kjoringId] });
      setKommentar("");
      setVisKommentar(false);

      const igjen = liste.filter((f) => f.status === "uverifisert");
      const hva = erOmfang(funn) ? "Varselet" : "Funnet";
      toast(`${hva} er ${status === "godkjent" ? "godkjent" : "avvist"}`, {
        description: igjen.length === 0 ? (DEMO ? "Alle funn er vurdert. Word-fila i demoen er fra den innspilte kjøringen." : "Alle funn er vurdert. Word-fila lages nå.") : undefined,
      });

      // Gå videre til neste funn som venter, i samme rekkefølge som listen.
      const her = rekkefolge.findIndex((f) => f.id === funn.id);
      const neste = [...rekkefolge.slice(her + 1), ...rekkefolge.slice(0, her)].find(
        (f) => liste.find((x) => x.id === f.id)?.status === "uverifisert",
      );
      if (neste) onVelg(neste);
    },
    onError: (e) => {
      toast.error(e instanceof ApiFeil ? e.message : "Vurderingen ble ikke lagret. Prøv igjen.");
    },
  });

  const vurdert = funn.status === "godkjent" || funn.status === "avvist";
  const omfang = erOmfang(funn);
  const opptatt = vurder.isPending ? vurder.variables : null;

  // Word-fila skrives én gang når kjøringen blir ferdig, så en endring etterpå ville ikke kommet med i den.
  if (laast && !vurdert) return null;

  return (
    <div className="shrink-0 border-t border-linje bg-papir px-5 py-4 shadow-[0_-12px_24px_-20px_rgba(22,32,42,0.35)]">
      {vurdert ? (
        <div className="flex items-center justify-between gap-3">
          <p className="text-[14px] text-grafitt">
            Du har {funn.status === "godkjent" ? "godkjent" : "avvist"} {omfang ? "varselet" : "funnet"}.
          </p>
          {!laast && <button
            type="button"
            disabled={vurder.isPending}
            onClick={() => vurder.mutate(funn.status === "godkjent" ? "avvist" : "godkjent")}
            className="inline-flex items-center gap-1.5 rounded-full border border-linje px-4 py-2 text-[14px] font-medium hover:border-dempet disabled:opacity-60"
          >
            {vurder.isPending && <LoaderCircle className="size-4 animate-spin" aria-hidden />}
            Endre til {funn.status === "godkjent" ? "avvist" : "godkjent"}
          </button>}
        </div>
      ) : (
        <>
          {visKommentar ? (
            <label className="mb-3 block">
              <span className="sr-only">Kommentar til vurderingen</span>
              <textarea
                autoFocus
                rows={2}
                value={kommentar}
                onChange={(e) => setKommentar(e.target.value)}
                placeholder="Kommentar til vurderingen (valgfritt)"
                className="w-full resize-none rounded-lg border border-linje bg-white px-3 py-2 text-[14px] outline-none placeholder:text-dempet focus:border-fjord"
              />
            </label>
          ) : null}
          <div className="flex items-center gap-2">
            {!visKommentar && !DEMO && (
              <button
                type="button"
                onClick={() => setVisKommentar(true)}
                className="mr-auto rounded-full px-2 py-2 text-[14px] font-medium text-grafitt hover:text-blekk"
              >
                <span className="hidden sm:inline">Legg til kommentar</span>
                <span className="sm:hidden">Kommentar</span>
              </button>
            )}
            <div className={`flex gap-2 ${visKommentar ? "ml-auto" : ""}`}>
              <button
                type="button"
                disabled={vurder.isPending}
                onClick={() => vurder.mutate("avvist")}
                className="inline-flex items-center gap-1.5 rounded-full border border-linje bg-white px-4 py-2.5 text-[14px] font-medium hover:border-hoy hover:text-hoy disabled:opacity-60"
              >
                {opptatt === "avvist" ? <LoaderCircle className="size-4 animate-spin" aria-hidden /> : <X className="size-4" aria-hidden />}
                Avvis
              </button>
              <button
                type="button"
                disabled={vurder.isPending}
                onClick={() => vurder.mutate("godkjent")}
                className="inline-flex items-center gap-1.5 rounded-full bg-blekk px-5 py-2.5 text-[14px] font-medium text-papir hover:bg-fjord disabled:opacity-60"
              >
                {opptatt === "godkjent" ? <LoaderCircle className="size-4 animate-spin" aria-hidden /> : <Check className="size-4" aria-hidden />}
                Godkjenn {omfang ? "varselet" : "funnet"}
              </button>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
