.PHONY: test-porter schema ingest app

## Kjør porttestene (samme som git-hookene)
test-porter:
	@.githooks/kjor-porter

## Last lovene inn i Postgres, OpenSearch og Neo4j (idempotent; tjenestene må kjøre)
ingest:
	@uv run --quiet python -m ingest

## Generer typene i schema/ fra contracts/schema.linkml.yaml og ontology/
schema:
	@uv run --quiet scripts/generer-schema

# Eierens kommandoer ligger med vilje ikke her, fordi Makefile ikke er låst og en agent
# kunne endret hva de gjør. Kjør det låste skriptet direkte:
#   scripts/godkjenn-porter              godkjenn endringer og forslag, og lås
#   scripts/godkjenn-porter --laas-opp   lås opp for redigering for hånd
#   scripts/godkjenn-porter --laas-paa   slå på agentsperrer og git-hooks, godkjenn og lås
#   scripts/godkjenn-porter --laas-av    slå av hele låsen (oppsettfase)

## Start API (:8000), Temporal-worker og web (:3000) sammen. Ctrl-C stopper alle tre.
app:
	@test -d web/node_modules || (cd web && pnpm install)
	@trap 'kill 0' INT TERM EXIT; \
	 uv run uvicorn api:app --port 8000 & \
	 uv run python -m review.worker & \
	 (cd web && pnpm dev) & \
	 wait
