# output/

`OutputWriter.skriv(kontrakt, kildefil, funn) -> bytes` gir kontrakten som .docx med én Word-kommentar per funn (python-docx `Document.add_comment`, fra versjon 1.2). Forfatter: «Kontraktssjekk».

## Hvor kommentaren står

- **.docx-kilde:** i kildefila, fra første til siste avsnitt i `Klausul.anker` (indekser i python-docx `Document.paragraphs`, se parse/README.md). Avsnittene slås opp før noe settes inn.
- **PDF-kilde** (gjenkjent på `%PDF` i starten, fordi `skriv` ikke får filnavnet): en ny .docx bygges av klausulene, med hovedpunktene som overskrifter og én linje per avsnitt eller tabellrad. Kommentarene forankres i den. Formatering og sideoppsett fra PDF-en er ikke med.
- **Funn uten klausul** (`klausul_id = null`, mangler) og funn med en `klausul_id` som ikke finnes i kontrakten, samles i et avsnitt øverst i dokumentet, med én linje og én kommentar per funn.

## Innhold i kommentaren

1. Vurdering, alvorlighet og begrep.
2. «OBS: …» når funnet har status `uverifisert`.
3. Begrunnelse og forslag til ny tekst.
4. Hvert sitat: `ledd_id`, status og lenke til paragrafen på Lovdata (`https://lovdata.no/lov/<dato-nr>/§<paragraf>`; leddet har ikke eget anker), og sitatet. Et sitat er bare «verifisert» når `verifisering.status` sier det. Uten verifisering merkes det «UVERIFISERT – ikke bekreftet mot lovteksten».

`FalskOutputWriter` er testfaken: en enkel .docx med ett avsnitt per funn.
