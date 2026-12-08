// GENERERT av scripts/generer-schema fra contracts/schema.linkml.yaml. Ikke rediger.
// kontrakt-sha256: 0cf51898720d3548d1a59730d801f6cb4598a9db5fff8f5b1f8c97daf20e61e6
export type LeddId = string;
export type BegrepId = string;
export type KlausulId = string;
export type KontraktId = string;
export type FunnId = string;
export type KjoringId = string;
export type PlaybookregelId = string;

export enum Kontraktstype {
    
    buofl_oppforing = "buofl_oppforing",
};

export enum Treffkilde {
    
    begrep = "begrep",
    bm25 = "bm25",
    knn = "knn",
    graf = "graf",
};

export enum Beslutningstype {
    
    KLASSIFISER_BEGREP = "KLASSIFISER_BEGREP",
    VELG_LEDD = "VELG_LEDD",
    VURDER_SAMSVAR = "VURDER_SAMSVAR",
    STOTTER_PASTAND = "STOTTER_PASTAND",
    REGULERER_BEGREP = "REGULERER_BEGREP",
};

export enum Utfall {
    
    godta = "godta",
    eskaler = "eskaler",
    avsta = "avsta",
};

export enum Vurdering {
    
    SAMSVAR = "SAMSVAR",
    STRIDER_MOT_LOV = "STRIDER_MOT_LOV",
    AVVIK_PLAYBOOK = "AVVIK_PLAYBOOK",
    KAN_IKKE_AVGJORES = "KAN_IKKE_AVGJORES",
};

export enum Funntype {
    
    strid = "strid",
    avvik = "avvik",
    mangel = "mangel",
};
/**
* Om kontrakten hører under buofl (§ 1). Modellens vurdering; uavklart når grunnlaget ikke holder.
*/
export enum Omfang {
    
    innenfor = "innenfor",
    utenfor = "utenfor",
    uavklart = "uavklart",
};

export enum Alvorlighet {
    
    hoy = "hoy",
    middels = "middels",
    lav = "lav",
};

export enum AvgjortAv {
    
    regel = "regel",
    jev = "jev",
    opus = "opus",
};

export enum Funnstatus {
    
    verifisert = "verifisert",
    uverifisert = "uverifisert",
    godkjent = "godkjent",
    avvist = "avvist",
};

export enum Verifiseringsstatus {
    
    verifisert = "verifisert",
    uverifisert = "uverifisert",
};

export enum Kjoringsstatus {
    
    mottatt = "mottatt",
    parser = "parser",
    analyserer = "analyserer",
    venter_vurdering = "venter_vurdering",
    ferdig = "ferdig",
    feilet = "feilet",
};



export interface Anything {
}



export interface Ledd {
    id: string,
    lov_id: string,
    lov_kort: string,
    paragraf: string,
    ledd_nr: number,
    tekst: string,
    url: string,
    begreper?: string[],
}



export interface Begrep {
    id: string,
    pref_label: string,
    alt_labels?: string[],
    bredere?: string,
    pakrevd_i?: string,
}



export interface Anker {
    fra_avsnitt: number,
    til_avsnitt: number,
}



export interface Klausul {
    id: string,
    nummer: string,
    overskrift?: string,
    tekst: string,
    sti?: string[],
    anker: Anker,
}



export interface Kontrakt {
    id: string,
    filnavn: string,
    sha256: string,
    type: string,
    klausuler?: Klausul[],
}



export interface Kandidat {
    ledd: Ledd,
    kilder: string,
    score: number,
    graf_sti?: string[],
}



export interface Sannsynlighet {
    alternativ: string,
    sannsynlighet: number,
}



export interface Beslutning {
    type: string,
    valgt?: Anything,
    sannsynligheter?: Sannsynlighet[],
    konfidens: number,
    utfall: string,
    terskel: number,
    modell: string,
    latens_ms?: number,
}



export interface Regelbrudd {
    regel_id: string,
    begrep: string,
    felt: string,
    verdi?: Anything,
    krav: string,
    ledd_id?: string,
}



export interface Feltsitat {
    /** Feltet i Kontraktsfakta sitatet støtter */
    felt: string,
    /** Ordrett tekst fra kontrakten */
    tekst: string,
}


/**
 * Fakta om hele kontrakten, hentet én gang per kjøring. Tomme felt er ukjente. Et felt brukes bare når et Feltsitat for det finnes ordrett i kontrakten.
 */
export interface Kontraktsfakta {
    kontrakt_id: string,
    /** Samlet avtalt vederlag i kroner */
    vederlag_kr?: number,
    /** buofl § 1 første ledd bokstav b */
    omfatter_rett_til_grunn?: boolean,
    omfang: string,
    /** Kort begrunnelse når omfang er utenfor eller uavklart. Mangler den, bruker review/ en fast tekst. */
    omfang_begrunnelse?: string,
    sitater?: Feltsitat[],
}



export interface Verifisering {
    ordrett: boolean,
    stotter: Beslutning,
    status: string,
}



export interface Sitat {
    ledd_id: string,
    tekst: string,
    verifisering?: Verifisering,
}



export interface Pastand {
    tekst: string,
    sitat: Sitat,
}



export interface FunnUtkast {
    begrunnelse: string,
    forslag_tekst?: string,
    alvorlighet: string,
    pastander?: Pastand[],
}



export interface Eskalering {
    vurdering: string,
    begrunnelse: string,
    sitater?: Sitat[],
    usikker: boolean,
}



export interface Funn {
    id: string,
    kjoring_id: string,
    klausul_id?: string,
    type: string,
    begrep: string,
    vurdering: string,
    alvorlighet: string,
    begrunnelse: string,
    forslag_tekst?: string,
    sitater?: Sitat[],
    regelbrudd?: Regelbrudd[],
    avgjort_av: string,
    status: string,
    promptversjon?: string,
}



export interface Fremdrift {
    klausuler: number,
    ferdige: number,
}



export interface Kjoring {
    id: string,
    kontrakt_id: string,
    status: string,
    fremdrift: Fremdrift,
    startet: string,
    ferdig?: string,
    kostnad_usd: string,
    feil?: string,
}



export interface Betingelse {
    felt: string,
    operator: string,
    verdi: Anything,
}



export interface Playbookregel {
    id: string,
    begrep: string,
    beskrivelse: string,
    alvorlighet: string,
    betingelse?: Betingelse,
    instruksjon?: string,
    forankret_i?: string,
}



export interface StegMaal {
    steg: string,
    presisjon: number,
    dekning: number,
}



export interface EvalRapport {
    kjort: string,
    kontrakter: number,
    plantede_feil: number,
    funnet: number,
    falske_alarmer: number,
    feil_henvisninger_per_100: number,
    eskaleringsandel: number,
    kostnad_per_kontrakt_usd: number,
    tid_per_kontrakt_s: number,
    per_steg?: StegMaal[],
}



export interface Sokeforesporsel {
    tekst: string,
    lover?: string[],
    k?: number,
}



export interface VerifiserPastand {
    tekst: string,
    ledd_id: string,
    sitat?: string,
}



export interface Verifiseringsforesporsel {
    pastander: VerifiserPastand[],
}



export interface Funnvurdering {
    status: string,
    kommentar?: string,
}



export interface KjoringStartet {
    kjoring_id: string,
}



