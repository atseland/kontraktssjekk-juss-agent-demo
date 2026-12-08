// Ord og regler for visningen: navn på begreper og lover, lovhenvisninger i vanlig form, og
// hvordan funnene grupperes. Navnene på begrepene speiler titlene i ontology/kontraktsjuss.linkml.yaml.
// web/ kan ikke importere ontology/ (docs/moduler.yaml), så de står her. Valg (agenten).
import type { Funn, Kjoring } from "./api";

const BEGREPER: Record<string, string> = {
  "kj:Garanti": "Garanti for oppfylling",
  "kj:Forskudd": "Forskuddsbetaling",
  "kj:Betaling": "Betaling og forfall",
  "kj:Overtakelse": "Overtakelse",
  "kj:Frist": "Avtalt ferdigstillelse",
  "kj:Dagmulkt": "Dagmulkt ved forsinkelse",
  "kj:Erstatning": "Erstatning og ansvarsbegrensning",
  "kj:Mangel": "Mangler og reklamasjon",
  "kj:Tilbakehold": "Tilbakeholdsrett",
  "kj:Endring": "Endringer og tilleggsarbeid",
  "kj:Prisstigning": "Prisstigning og indeksregulering",
  "kj:Prisoverslag": "Prisoverslag",
  "kj:Avbestilling": "Avbestilling",
  "kj:Ufravikelighet": "Vilkår dårligere for forbrukeren",
  "kj:Virkeomrade": "Lovens virkeområde",
};

export function begrepNavn(begrep: string): string {
  return BEGREPER[begrep] ?? begrep.replace(/^kj:/, "").replace(/([a-z])([A-Z])/g, "$1 $2");
}

export const BUOFL = "LOV-1997-06-13-43";

const LOVER: Record<string, { navn: string; kort: string }> = {
  [BUOFL]: { navn: "Bustadoppføringslova", kort: "buofl." },
  "LOV-1989-06-16-63": { navn: "Håndverkertjenesteloven", kort: "hvtjl." },
  "LOV-1992-07-03-93": { navn: "Avhendingslova", kort: "avhl." },
  "LOV-2002-06-21-34": { navn: "Forbrukerkjøpsloven", kort: "fkjl." },
  "LOV-1918-05-31-4": { navn: "Avtaleloven", kort: "avtl." },
  "LOV-2020-12-18-146": { navn: "Finansavtaleloven", kort: "finansavtl." },
};

const ORDENSTALL = ["", "første", "andre", "tredje", "fjerde", "femte", "sjette", "sjuende", "åttende",
  "niende", "tiende", "ellevte", "tolvte"];

export type Henvisning = { lovId: string; lov: string; kort: string; paragraf: string; ledd: number };

/** "LOV-1997-06-13-43/§30/1" → buofl. § 30 første ledd */
export function tolkLeddId(leddId: string): Henvisning {
  const [lovId, par = "", ledd = "0"] = leddId.split("/");
  const lov = LOVER[lovId] ?? { navn: lovId, kort: lovId };
  return { lovId, lov: lov.navn, kort: lov.kort, paragraf: par.replace("§", ""), ledd: Number(ledd) };
}

export function leddTekst(h: Henvisning, form: "kort" | "lang" = "lang"): string {
  const ledd = ORDENSTALL[h.ledd] ?? `${h.ledd}.`;
  const lov = form === "kort" ? h.kort : h.lov;
  return `${lov} § ${h.paragraf} ${ledd} ledd`;
}

export const ALVORLIGHET = {
  hoy: { navn: "Høy", rang: 0 },
  middels: { navn: "Middels", rang: 1 },
  lav: { navn: "Lav", rang: 2 },
} as const;

export function vurderingNavn(f: Funn): string {
  if (f.type === "mangel") return "Mangler i kontrakten";
  switch (f.vurdering) {
    case "STRIDER_MOT_LOV": return "Strider mot loven";
    case "AVVIK_PLAYBOOK": return "Avviker fra playbooken";
    case "KAN_IKKE_AVGJORES": return "Kunne ikke avgjøres";
    default: return "I samsvar";
  }
}

export const AVGJORT_AV: Record<Funn["avgjort_av"], string> = {
  regel: "Regelsjekk mot faste krav",
  jev: "Beslutningsmodell",
  opus: "Eskalert til språkmodell for ny vurdering",
};

/** Funnet som sier at kontrakten kan være utenfor bustadoppføringslova. */
export const erOmfang = (f: Funn) => f.begrep === "kj:Virkeomrade";

/** Funn som review/ ikke rakk å vurdere fordi budsjettet var brukt opp. */
export const erUferdig = (f: Funn) =>
  f.vurdering === "KAN_IKKE_AVGJORES" && /budsjettet for kjøringen var brukt opp/i.test(f.begrunnelse);

/** Bygger funnet på bustadoppføringslova? Da gjelder det bare om loven gjelder. */
export const byggerPaBuofl = (f: Funn) => (f.sitater ?? []).some((s) => s.ledd_id.startsWith(BUOFL + "/"));

export const erVurdert = (f: Funn) => f.status === "godkjent" || f.status === "avvist";
export const venterPaAdvokat = (f: Funn) => f.status === "uverifisert";

export function klausulNummer(f: Funn): string | null {
  if (!f.klausul_id) return null;
  return f.klausul_id.split("/").slice(1).join("/") || null;
}

/** Rekkefølge i listen: alvorlighet, så ekte vurderinger før «kunne ikke avgjøres», så klausulnummer. */
export function sorterFunn(a: Funn, b: Funn): number {
  const kan = (f: Funn) => (f.vurdering === "KAN_IKKE_AVGJORES" ? 1 : 0);
  return (
    kan(a) - kan(b) ||
    ALVORLIGHET[a.alvorlighet].rang - ALVORLIGHET[b.alvorlighet].rang ||
    (klausulNummer(a) ?? "~").localeCompare(klausulNummer(b) ?? "~", "nb", { numeric: true })
  );
}

export type Gruppe = { id: "venter" | "kontrollert" | "vurdert"; tittel: string; hjelp: string; funn: Funn[] };

export function grupper(funn: Funn[]): Gruppe[] {
  const vanlige = funn.filter((f) => !erOmfang(f) && !erUferdig(f));
  const g: Gruppe[] = [
    {
      id: "venter",
      tittel: "Venter på deg",
      hjelp: "Kildekontrollen kunne ikke bekrefte disse. Godkjenn eller avvis hvert funn før kontrakten med kommentarer kan lastes ned.",
      funn: vanlige.filter(venterPaAdvokat).sort(sorterFunn),
    },
    {
      id: "kontrollert",
      tittel: "Kildekontrollert",
      hjelp: "Sitatet står ordrett i loven, og leddet støtter vurderingen. Du kan likevel godkjenne eller avvise.",
      funn: vanlige.filter((f) => f.status === "verifisert").sort(sorterFunn),
    },
    {
      id: "vurdert",
      tittel: "Vurdert av deg",
      hjelp: "",
      funn: vanlige.filter(erVurdert).sort(sorterFunn),
    },
  ];
  return g.filter((x) => x.funn.length > 0);
}

/** Rekkefølgen funnene blas i: samme som i listen, med omfangsvarselet først. */
export function blarekkefolge(funn: Funn[]): Funn[] {
  const omfang = funn.filter(erOmfang);
  const uferdige = funn.filter(erUferdig).sort(sorterFunn);
  return [...omfang, ...grupper(funn).flatMap((g) => g.funn), ...uferdige];
}

export type Fase = "leser" | "analyserer" | "venter" | "ferdig" | "feilet";

export function fase(k: Kjoring | undefined): Fase {
  switch (k?.status) {
    case undefined:
    case "mottatt":
    case "parser": return "leser";
    case "analyserer": return "analyserer";
    case "venter_vurdering": return "venter";
    case "ferdig": return "ferdig";
    case "feilet": return "feilet";
  }
}

const DATO = new Intl.DateTimeFormat("nb-NO", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
export const datoTekst = (iso: string) => DATO.format(new Date(iso));

export function antallTekst(n: number, entall: string, flertall: string) {
  return `${n} ${n === 1 ? entall : flertall}`;
}
