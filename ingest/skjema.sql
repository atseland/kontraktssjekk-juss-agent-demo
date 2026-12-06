-- Postgres-skjemaet etter contracts/lagring.yaml (kolonner og primærnøkler derfra) og
-- docs/kontrakter.md §6. Idempotent: kan kjøres på nytt. Dropper og tømmer aldri noe.
-- ingest/ eier og skriver lov, ledd, henvisning, konstant og begrep_ledd. De andre tabellene
-- opprettes her så skjemaet finnes på ett sted, men fylles av api/, review/ og eval/.
-- Kolonner utover lagring.yaml er merket «tillegg».

-- Lovkildene --------------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS lov (
    id      text PRIMARY KEY,                 -- LOV-1997-06-13-43
    kort    text NOT NULL,                    -- buofl
    tittel  text NOT NULL,
    url     text NOT NULL,                    -- https://lovdata.no/lov/1997-06-13-43
    hentet  timestamptz NOT NULL
);

CREATE TABLE IF NOT EXISTS ledd (
    id               text PRIMARY KEY,        -- LOV-1997-06-13-43/§18/2
    lov_id           text NOT NULL REFERENCES lov (id),
    paragraf         text NOT NULL,           -- 18, 1a, 4-19
    ledd_nr          integer NOT NULL,
    tekst            text NOT NULL,           -- ordrett fra Lovdata, bokstavpunkter med («a. …»)
    tekst_norm       text NOT NULL,           -- se ingest/README.md: mellomrom, anførselstegn, bindestrek
    url              text NOT NULL,           -- https://lovdata.no/lov/1997-06-13-43/§18
    paragraf_tittel  text,                    -- tillegg: «Dagmulkt»
    rekkefolge       integer,                 -- tillegg: rekkefølgen i loven
    UNIQUE (lov_id, paragraf, ledd_nr)
);

CREATE TABLE IF NOT EXISTS henvisning (
    fra        text NOT NULL REFERENCES ledd (id) ON DELETE CASCADE,
    til        text NOT NULL,                 -- LeddId eller paragraf-ID (LOV-…/§12)
    til_type   text NOT NULL CHECK (til_type IN ('ledd', 'paragraf')),
    type       text NOT NULL,                 -- jf | henvisning
    kilde      text NOT NULL,                 -- regex | llm
    sikkerhet  real NOT NULL,
    UNIQUE (fra, til, type, kilde)
);
CREATE INDEX IF NOT EXISTS henvisning_til ON henvisning (til);

CREATE TABLE IF NOT EXISTS konstant (
    id           text PRIMARY KEY,            -- LOV.buofl18.sats
    verdi        numeric NOT NULL,
    enhet        text NOT NULL,
    ledd_id      text NOT NULL REFERENCES ledd (id) ON DELETE CASCADE,
    beskrivelse  text,                        -- tillegg
    belegg       text                         -- tillegg: ordrett utdrag fra leddet som gir tallet
);

CREATE TABLE IF NOT EXISTS begrep_ledd (
    begrep_id  text NOT NULL,                 -- kj:Dagmulkt
    ledd_id    text NOT NULL REFERENCES ledd (id) ON DELETE CASCADE,
    kilde      text NOT NULL,                 -- manuelt | foreslatt
    UNIQUE (begrep_id, ledd_id)
);
CREATE INDEX IF NOT EXISTS begrep_ledd_ledd ON begrep_ledd (ledd_id);

-- Kontrakter og kjøringer (fylles av andre moduler) ---------------------------------------------

CREATE TABLE IF NOT EXISTS kontrakt (
    id       text PRIMARY KEY,                -- ULID
    filnavn  text NOT NULL,
    sha256   text NOT NULL,
    type     text NOT NULL                    -- Kontraktstype
);

CREATE TABLE IF NOT EXISTS klausul (
    id           text PRIMARY KEY,            -- {KontraktId}/{nummer}
    kontrakt_id  text NOT NULL REFERENCES kontrakt (id) ON DELETE CASCADE,
    nummer       text NOT NULL,
    overskrift   text,
    tekst        text NOT NULL,
    sti          text[] NOT NULL DEFAULT '{}',
    fra_avsnitt  integer NOT NULL,
    til_avsnitt  integer NOT NULL
);

CREATE TABLE IF NOT EXISTS kjoring (
    id           text PRIMARY KEY,            -- ULID
    kontrakt_id  text,                        -- ikke fremmednøkkel: kjøringen finnes før kontrakten er parset
    status       text NOT NULL,
    startet      timestamptz NOT NULL DEFAULT now(),
    ferdig       timestamptz,
    kostnad_usd  numeric NOT NULL DEFAULT 0,
    feil         text,
    klausuler    integer NOT NULL DEFAULT 0,  -- tillegg (review/): Kjoring.fremdrift.klausuler
    ferdige      integer NOT NULL DEFAULT 0,  -- tillegg (review/): Kjoring.fremdrift.ferdige
    docx_ref     text                         -- tillegg (review/): sti til .docx med kommentarer
);
-- Tillegg for databaser laget før kolonnene over kom med (review/lager.py gjør det samme ved oppstart).
ALTER TABLE kjoring ADD COLUMN IF NOT EXISTS klausuler integer NOT NULL DEFAULT 0;
ALTER TABLE kjoring ADD COLUMN IF NOT EXISTS ferdige integer NOT NULL DEFAULT 0;
ALTER TABLE kjoring ADD COLUMN IF NOT EXISTS docx_ref text;

CREATE TABLE IF NOT EXISTS funn (
    id             text PRIMARY KEY,          -- ULID
    kjoring_id     text NOT NULL REFERENCES kjoring (id) ON DELETE CASCADE,
    klausul_id     text,                      -- null ved mangel
    type           text NOT NULL,             -- strid | avvik | mangel
    begrep         text NOT NULL,
    vurdering      text NOT NULL,
    alvorlighet    text NOT NULL,
    begrunnelse    text NOT NULL,
    forslag_tekst  text,
    avgjort_av     text NOT NULL,             -- regel | jev | opus
    status         text NOT NULL,
    promptversjon  text
);

-- ledd_id er bevisst ikke fremmednøkkel: et uverifisert sitat kan peke på en ID som ikke finnes.
CREATE TABLE IF NOT EXISTS sitat (
    funn_id  text NOT NULL REFERENCES funn (id) ON DELETE CASCADE,
    ledd_id  text NOT NULL,
    tekst    text NOT NULL,
    ordrett  boolean,
    status   text                             -- verifisert | uverifisert
);

CREATE TABLE IF NOT EXISTS steg_resultat (
    kjoring_id  text NOT NULL,
    steg        text NOT NULL,
    nokkel      text NOT NULL,
    payload     jsonb NOT NULL,
    opprettet   timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (kjoring_id, steg, nokkel)
);

CREATE TABLE IF NOT EXISTS eval_rapport (
    id       text PRIMARY KEY,
    kjort    timestamptz NOT NULL DEFAULT now(),
    payload  jsonb NOT NULL
);

-- Tillegg: cache for modellsvar (LLM, beslutninger, embeddings) på (modell, prompt-hash),
-- jf. docs/kontrakter.md §10. Ikke i steg_resultat.
CREATE TABLE IF NOT EXISTS modell_cache (
    modell       text NOT NULL,
    prompt_hash  text NOT NULL,               -- sha256 av forespørselen
    svar         jsonb NOT NULL,
    kostnad_usd  numeric,
    opprettet    timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (modell, prompt_hash)
);
