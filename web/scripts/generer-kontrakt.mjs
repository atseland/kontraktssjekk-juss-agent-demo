// Genererer web/src/kontrakt/api.ts fra contracts/api.openapi.yaml (port G1).
// Fila skal aldri redigeres for hånd: kjør `pnpm generer` når kontrakten endres.
import { createHash } from "node:crypto";
import { readFileSync, writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import openapiTS, { astToString } from "openapi-typescript";

const web = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const kilde = resolve(web, "../contracts/api.openapi.yaml");
const maal = resolve(web, "src/kontrakt/api.ts");

const hash = createHash("sha256").update(readFileSync(kilde)).digest("hex");
const ast = await openapiTS(pathToFileURL(kilde));
const hode = [
  "// GENERERT fra contracts/api.openapi.yaml med web/scripts/generer-kontrakt.mjs. Ikke rediger.",
  `// kontrakt-sha256: ${hash}`,
  "",
].join("\n");
writeFileSync(maal, hode + astToString(ast));
console.log(`skrev ${maal} (kontrakt-sha256 ${hash.slice(0, 12)}…)`);
