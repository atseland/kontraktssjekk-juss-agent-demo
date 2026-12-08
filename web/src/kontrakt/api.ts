// GENERERT fra contracts/api.openapi.yaml med web/scripts/generer-kontrakt.mjs. Ikke rediger.
// kontrakt-sha256: 22150d1eb813d1b403bebdda64027589ecede8604c428a6f24df4c8fb19f3339
export interface paths {
    "/kontrakter": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["start_gjennomgang"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/kjoringer": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** @description Sortert etter lagret `startet` synkende, deretter `id` synkende ved likt tidspunkt. */
        get: operations["list_kjoringer"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/kjoringer/{id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["hent_kjoring"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/kjoringer/{id}/funn": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["list_funn"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/kjoringer/{id}/kontrakt": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["hent_kontrakt"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/kjoringer/{id}/docx": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["hent_docx"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/funn/{id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch: operations["vurder_funn"];
        trace?: never;
    };
    "/ledd": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["hent_ledd"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/sok": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["sok_i_loven"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/verifiser": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["verifiser"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/eval/siste": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["hent_eval"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
}
export type webhooks = Record<string, never>;
export interface components {
    schemas: {
        LeddId: string;
        Fremdrift: {
            klausuler: number;
            ferdige: number;
        };
        Anker: {
            fra_avsnitt: number;
            til_avsnitt: number;
        };
        Klausul: {
            id: string;
            nummer: string;
            overskrift?: string | null;
            tekst: string;
            sti?: string[];
            anker: components["schemas"]["Anker"];
        };
        Sannsynlighet: {
            alternativ: string;
            sannsynlighet: number;
        };
        Beslutning: {
            /** @enum {string} */
            type: "KLASSIFISER_BEGREP" | "VELG_LEDD" | "VURDER_SAMSVAR" | "STOTTER_PASTAND" | "REGULERER_BEGREP";
            valgt?: unknown;
            sannsynligheter?: components["schemas"]["Sannsynlighet"][];
            konfidens: number;
            /** @enum {string} */
            utfall: "godta" | "eskaler" | "avsta";
            terskel: number;
            modell: string;
            latens_ms?: number;
        };
        Sitat: {
            ledd_id: components["schemas"]["LeddId"];
            tekst: string;
            verifisering?: components["schemas"]["Verifisering"];
        };
        Regelbrudd: {
            regel_id: string;
            begrep: string;
            felt: string;
            verdi?: unknown;
            krav: string;
            ledd_id?: components["schemas"]["LeddId"];
        };
        VerifiserPastand: {
            tekst: string;
            ledd_id: components["schemas"]["LeddId"];
            sitat?: string | null;
        };
        StegMaal: {
            steg: string;
            presisjon: number;
            dekning: number;
        };
        KjoringStartet: {
            kjoring_id: string;
        };
        Kjoring: {
            id: string;
            kontrakt_id: string;
            /** @enum {string} */
            status: "mottatt" | "parser" | "analyserer" | "venter_vurdering" | "ferdig" | "feilet";
            fremdrift: components["schemas"]["Fremdrift"];
            /** Format: date-time */
            startet: string;
            /** Format: date-time */
            ferdig?: string | null;
            kostnad_usd: number;
            feil?: string | null;
        };
        Funn: {
            id: string;
            kjoring_id: string;
            klausul_id?: string | null;
            /** @enum {string} */
            type: "strid" | "avvik" | "mangel";
            begrep: string;
            /** @enum {string} */
            vurdering: "SAMSVAR" | "STRIDER_MOT_LOV" | "AVVIK_PLAYBOOK" | "KAN_IKKE_AVGJORES";
            /** @enum {string} */
            alvorlighet: "hoy" | "middels" | "lav";
            begrunnelse: string;
            forslag_tekst?: string | null;
            sitater?: components["schemas"]["Sitat"][];
            regelbrudd?: components["schemas"]["Regelbrudd"][];
            /** @enum {string} */
            avgjort_av: "regel" | "jev" | "opus";
            /** @enum {string} */
            status: "verifisert" | "uverifisert" | "godkjent" | "avvist";
        };
        Kontrakt: {
            id: string;
            filnavn: string;
            sha256: string;
            type: string;
            klausuler?: components["schemas"]["Klausul"][];
        };
        Ledd: {
            id: components["schemas"]["LeddId"];
            lov_id: string;
            lov_kort: string;
            paragraf: string;
            ledd_nr: number;
            tekst: string;
            url: string;
            begreper?: string[];
        };
        Kandidat: {
            ledd: components["schemas"]["Ledd"];
            kilder: ("begrep" | "bm25" | "knn" | "graf")[];
            score: number;
            graf_sti?: string[];
        };
        Funnvurdering: {
            /** @enum {string} */
            status: "godkjent" | "avvist";
            kommentar?: string | null;
        };
        Sokeforesporsel: {
            tekst: string;
            lover?: string[];
            k?: number;
        };
        Verifiseringsforesporsel: {
            pastander: components["schemas"]["VerifiserPastand"][];
        };
        Verifisering: {
            ordrett: boolean;
            stotter: components["schemas"]["Beslutning"];
            /** @enum {string} */
            status: "verifisert" | "uverifisert";
        };
        EvalRapport: {
            /** Format: date-time */
            kjort: string;
            kontrakter: number;
            plantede_feil: number;
            funnet: number;
            falske_alarmer: number;
            feil_henvisninger_per_100: number;
            eskaleringsandel: number;
            kostnad_per_kontrakt_usd: number;
            tid_per_kontrakt_s: number;
            per_steg?: components["schemas"]["StegMaal"][];
        };
    };
    responses: {
        /** @description Feil (RFC 9457) */
        Feil: {
            headers: {
                [name: string]: unknown;
            };
            content: {
                "application/problem+json": {
                    type?: string;
                    title: string;
                    status: number;
                    detail?: string;
                };
            };
        };
    };
    parameters: {
        Id: string;
    };
    requestBodies: never;
    headers: never;
    pathItems: never;
}
export type $defs = Record<string, never>;
export interface operations {
    start_gjennomgang: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "multipart/form-data": {
                    /** Format: binary */
                    fil: string;
                };
            };
        };
        responses: {
            /** @description Startet */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["KjoringStartet"];
                };
            };
            default: components["responses"]["Feil"];
        };
    };
    list_kjoringer: {
        parameters: {
            query?: {
                grense?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description OK */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Kjoring"][];
                };
            };
            default: components["responses"]["Feil"];
        };
    };
    hent_kjoring: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                id: components["parameters"]["Id"];
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description OK */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Kjoring"];
                };
            };
            default: components["responses"]["Feil"];
        };
    };
    list_funn: {
        parameters: {
            query?: {
                status?: string;
                alvorlighet?: string;
            };
            header?: never;
            path: {
                id: components["parameters"]["Id"];
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description OK */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Funn"][];
                };
            };
            default: components["responses"]["Feil"];
        };
    };
    hent_kontrakt: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                id: components["parameters"]["Id"];
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description OK */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Kontrakt"];
                };
            };
            default: components["responses"]["Feil"];
        };
    };
    hent_docx: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                id: components["parameters"]["Id"];
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Word-fil med kommentarer */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": string;
                };
            };
            409: components["responses"]["Feil"];
            default: components["responses"]["Feil"];
        };
    };
    vurder_funn: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                id: components["parameters"]["Id"];
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["Funnvurdering"];
            };
        };
        responses: {
            /** @description OK */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Funn"];
                };
            };
            default: components["responses"]["Feil"];
        };
    };
    hent_ledd: {
        parameters: {
            query: {
                ledd_id: components["schemas"]["LeddId"];
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description OK */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Ledd"];
                };
            };
            default: components["responses"]["Feil"];
        };
    };
    sok_i_loven: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["Sokeforesporsel"];
            };
        };
        responses: {
            /** @description OK */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Kandidat"][];
                };
            };
            default: components["responses"]["Feil"];
        };
    };
    verifiser: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["Verifiseringsforesporsel"];
            };
        };
        responses: {
            /** @description OK */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Verifisering"][];
                };
            };
            default: components["responses"]["Feil"];
        };
    };
    hent_eval: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description OK */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["EvalRapport"];
                };
            };
            default: components["responses"]["Feil"];
        };
    };
}
