// Gjennomganger brukeren har startet eller åpnet i denne nettleseren. API-et har ingen liste
// over kjøringer ennå (se docs/kontraktsendringer/005), så listen ligger lokalt.
export type Oppføring = { id: string; filnavn?: string; startet: string };

const NOKKEL = "kontraktssjekk.gjennomganger";
const MAKS = 30;

export function lesHistorikk(): Oppføring[] {
  try {
    const verdi = JSON.parse(localStorage.getItem(NOKKEL) ?? "[]");
    return Array.isArray(verdi) ? verdi : [];
  } catch {
    return [];
  }
}

export function husk(o: Oppføring) {
  try {
    const liste = lesHistorikk();
    const forrige = liste.find((x) => x.id === o.id);
    const ny = { ...forrige, ...o, filnavn: o.filnavn ?? forrige?.filnavn };
    const resten = liste.filter((x) => x.id !== o.id);
    localStorage.setItem(NOKKEL, JSON.stringify([ny, ...resten].slice(0, MAKS)));
  } catch {
    /* privat modus o.l.: historikken er bare en snarvei */
  }
}
