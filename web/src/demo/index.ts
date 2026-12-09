// Demo-modus (NEXT_PUBLIC_DEMO=1): spiller av ekte, innspilte kjøringer i nettleseren, uten API.
// Dataene lages med `uv run scripts/eksporter-demo`. Ingenting sendes noe sted; vurderingene
// advokaten gjør, lagres bare i denne nettleseren.
//
// Kjørings-ID-er i demoen:
//   demo-<kort>          ferdig analysert (lenker, «se igjen»)
//   demo-<kort>-<ms>     avspilling startet på tidspunktet <ms>: leser, analyserer, så ferdig
import type { Funn, Kjoring, Kontrakt, LeddMedTittel } from "@/lib/api";
import u2 from "./data/u2.json";
import u4 from "./data/u4.json";
import u6 from "./data/u6.json";

type Opptak = { kjoring: Kjoring; kontrakt: Kontrakt; funn: Funn[]; ledd: Record<string, LeddMedTittel> };

export type Eksempel = { kort: string; tittel: string; tekst: string };

const OPPTAK: Record<string, Opptak> = { u4, u2, u6 } as unknown as Record<string, Opptak>;

export const EKSEMPLER: Eksempel[] = [
  { kort: "u4", tittel: "Tømrerarbeid på enebolig", tekst: "Funn som venter på deg: kildekontrollen kunne ikke bekrefte alt." },
  { kort: "u2", tittel: "Hytte på egen tomt", tekst: "Alle funn er kildekontrollert, med forslag til ny tekst." },
  { kort: "u6", tittel: "Tak og etterisolering", tekst: "Kontrakten er trolig utenfor bustadoppføringslova. Se varselet." },
];

const LESER_MS = 2500;
const ANALYSE_MS = 22000;
const NOKKEL = "kontraktssjekk.demo.vurderinger";

function tolk(id: string): { opptak: Opptak; start: number | null } {
  const m = /^demo-([a-z0-9]+)(?:-(\d+))?$/.exec(id);
  const opptak = m ? OPPTAK[m[1]] : undefined;
  if (!m || !opptak) throw new DemoFeil(404, "Fant ikke kjøringen", id);
  return { opptak, start: m[2] ? Number(m[2]) : null };
}

export class DemoFeil extends Error {
  constructor(public status: number, tittel: string, public detalj?: string) {
    super(tittel);
  }
}

/** Hvor langt avspillingen har kommet, 0–1. null mens kontrakten «leses». */
function andel(start: number | null): number | null {
  if (start === null) return 1;
  const gatt = Date.now() - start;
  if (gatt < LESER_MS) return null;
  return Math.min(1, (gatt - LESER_MS) / ANALYSE_MS);
}

function vurderinger(): Record<string, "godkjent" | "avvist"> {
  try {
    return JSON.parse(localStorage.getItem(NOKKEL) ?? "{}");
  } catch {
    return {};
  }
}

function lagre(v: Record<string, "godkjent" | "avvist">) {
  try {
    localStorage.setItem(NOKKEL, JSON.stringify(v));
  } catch {
    /* privat modus: vurderingen gjelder bare til siden lastes på nytt */
  }
}

function synligeFunn(o: Opptak, a: number, id: string): Funn[] {
  const plass = new Map((o.kontrakt.klausuler ?? []).map((k, i) => [k.id, i]));
  const grense = a * (o.kontrakt.klausuler?.length ?? 0);
  const v = vurderinger();
  return o.funn
    .filter((f) => (f.klausul_id ? (plass.get(f.klausul_id) ?? 0) < grense : a >= 1))
    .map((f) => (v[`${id}/${f.id}`] ? { ...f, status: v[`${id}/${f.id}`] } : f));
}

const vent = (ms = 120) => new Promise((r) => setTimeout(r, ms));

export async function startEksempel(kort: string): Promise<string> {
  const o = OPPTAK[kort];
  if (!o) throw new DemoFeil(404, "Fant ikke eksempelet", kort);
  // Vurderingene lagres per kjørings-ID, så en ny avspilling starter uten vurderinger.
  await vent(400);
  return `demo-${kort}-${Date.now()}`;
}

export async function hentKjoring(id: string): Promise<Kjoring> {
  const { opptak: o, start } = tolk(id);
  await vent();
  const a = andel(start);
  const n = o.kontrakt.klausuler?.length ?? 0;
  const startet = new Date(start ?? Date.parse(o.kjoring.startet)).toISOString();
  if (a === null) return { ...o.kjoring, id, status: "parser", startet, ferdig: undefined, fremdrift: { klausuler: 0, ferdige: 0 } };
  if (a < 1) return { ...o.kjoring, id, status: "analyserer", startet, ferdig: undefined, fremdrift: { klausuler: n, ferdige: Math.round(a * n) } };
  const venter = synligeFunn(o, 1, id).some((f) => f.status === "uverifisert");
  return {
    ...o.kjoring,
    id,
    status: venter ? "venter_vurdering" : "ferdig",
    startet,
    ferdig: venter ? undefined : new Date(start ? start + LESER_MS + ANALYSE_MS : Date.parse(o.kjoring.startet)).toISOString(),
    fremdrift: { klausuler: n, ferdige: n },
  };
}

export async function hentKontrakt(id: string): Promise<Kontrakt | null> {
  const { opptak: o, start } = tolk(id);
  await vent();
  return andel(start) === null ? null : { ...o.kontrakt, id };
}

export async function hentFunn(id: string): Promise<Funn[]> {
  const { opptak: o, start } = tolk(id);
  await vent();
  const a = andel(start);
  return a === null ? [] : synligeFunn(o, a, id).map((f) => ({ ...f, kjoring_id: id }));
}

export async function hentLedd(leddId: string): Promise<LeddMedTittel> {
  await vent();
  for (const o of Object.values(OPPTAK)) if (o.ledd[leddId]) return o.ledd[leddId];
  throw new DemoFeil(404, "Fant ikke lovleddet", leddId);
}

export async function vurderFunn(kjoringId: string, funnId: string, status: "godkjent" | "avvist"): Promise<Funn> {
  const f = Object.values(OPPTAK).flatMap((o) => o.funn).find((x) => x.id === funnId);
  if (!f) throw new DemoFeil(404, "Fant ikke funnet", funnId);
  await vent(250);
  lagre({ ...vurderinger(), [`${kjoringId}/${funnId}`]: status });
  return { ...f, kjoring_id: kjoringId, status };
}

export const docxUrl = (id: string) => `/demo/${id.split("-")[1]}.docx`;
