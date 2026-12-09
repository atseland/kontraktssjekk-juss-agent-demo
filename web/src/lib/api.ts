// Typet klient mot api/. Typene kommer fra src/kontrakt/api.ts, som er generert fra
// contracts/api.openapi.yaml (port G1). Nettleseren kaller /api/*, og Next sender videre.
import createClient from "openapi-fetch";
import * as demo from "@/demo";
import type { components, paths } from "@/kontrakt/api";

export type Skjema = components["schemas"];
export type Kjoring = Skjema["Kjoring"];
export type Funn = Skjema["Funn"];
export type Kontrakt = Skjema["Kontrakt"];
export type Klausul = Skjema["Klausul"];
export type Sitat = Skjema["Sitat"];
export type Ledd = Skjema["Ledd"];
// /ledd sender også paragraf_tittel, som ikke står i kontrakten. Bare dette ene ekstra feltet brukes,
// og det er valgfritt, så UI-et virker uten det.
export type LeddMedTittel = Ledd & { paragraf_tittel?: string | null };

export const api = createClient<paths>({ baseUrl: "/api" });

type Problem = { title?: string; detail?: string; status?: number };

export class ApiFeil extends Error {
  constructor(public status: number, tittel: string, public detalj?: string) {
    super(tittel);
  }
}

/** Demo-modus: innspilte kjøringer spilles av i nettleseren, uten API (se src/demo/). */
export const DEMO = process.env.NEXT_PUBLIC_DEMO === "1";

async function viaDemo<T>(kall: () => Promise<T>): Promise<T> {
  try {
    return await kall();
  } catch (e) {
    if (e instanceof demo.DemoFeil) throw new ApiFeil(e.status, e.message, e.detalj);
    throw e;
  }
}

function feil(svar: Response, problem: unknown): ApiFeil {
  const p = (problem ?? {}) as Problem;
  return new ApiFeil(svar.status, p.title ?? `Feil ${svar.status}`, p.detail);
}

export async function listKjoringer(grense = 6): Promise<Kjoring[]> {
  if (DEMO) return [];
  const { data, error, response } = await api.GET("/kjoringer", { params: { query: { grense } } });
  if (!data) throw feil(response, error);
  return data;
}

export async function hentKjoring(id: string): Promise<Kjoring> {
  if (DEMO) return viaDemo(() => demo.hentKjoring(id));
  const { data, error, response } = await api.GET("/kjoringer/{id}", { params: { path: { id } } });
  if (!data) throw feil(response, error);
  return data;
}

export async function hentFunn(id: string): Promise<Funn[]> {
  if (DEMO) return viaDemo(() => demo.hentFunn(id));
  const { data, error, response } = await api.GET("/kjoringer/{id}/funn", { params: { path: { id } } });
  if (!data) throw feil(response, error);
  return data;
}

/** null mens kontrakten ikke er lest inn ennå (409). */
export async function hentKontrakt(id: string): Promise<Kontrakt | null> {
  if (DEMO) return viaDemo(() => demo.hentKontrakt(id));
  const { data, error, response } = await api.GET("/kjoringer/{id}/kontrakt", { params: { path: { id } } });
  if (response.status === 409) return null;
  if (!data) throw feil(response, error);
  return data;
}

export async function hentLedd(ledd_id: string): Promise<LeddMedTittel> {
  if (DEMO) return viaDemo(() => demo.hentLedd(ledd_id));
  const { data, error, response } = await api.GET("/ledd", { params: { query: { ledd_id } } });
  if (!data) throw feil(response, error);
  return data as LeddMedTittel;
}

export async function vurderFunn(funn: Funn, status: "godkjent" | "avvist", kommentar?: string): Promise<Funn> {
  const id = funn.id;
  if (DEMO) return viaDemo(() => demo.vurderFunn(funn.kjoring_id, id, status));
  const { data, error, response } = await api.PATCH("/funn/{id}", {
    params: { path: { id } },
    body: { status, kommentar: kommentar?.trim() || null },
  });
  if (!data) throw feil(response, error);
  return data;
}

export async function startGjennomgang(fil: File): Promise<string> {
  const { data, error, response } = await api.POST("/kontrakter", {
    body: { fil: fil as unknown as string },
    bodySerializer: () => {
      const skjema = new FormData();
      skjema.append("fil", fil);
      return skjema;
    },
  });
  if (!data) throw feil(response, error);
  return data.kjoring_id;
}

export const docxUrl = (id: string) => (DEMO ? demo.docxUrl(id) : `/api/kjoringer/${encodeURIComponent(id)}/docx`);
