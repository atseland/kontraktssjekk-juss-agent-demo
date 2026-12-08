"""send(sti, kropp) mot `codex exec` i stedet for Opper, for lokal testing uten å bruke Opper på completions.

Eierens valg (2026-12-08): lokalt går Claude-rollene (fakta, skriv, eskaler) via Codex; Opper brukes bare
til Jev, embedding og rerank. Slås på med `llm.leverandor = "codex"` i config.

Tar imot den samme Anthropic-kroppen som OpperLLM bygger, kjører `codex exec` med verktøyets input_schema
som --output-schema, og svarer i Anthropic-form med ett tool_use-kall. Sjekk, nye forsøk og cache i
OpperLLM virker derfor som før. Kostnaden er 0 (ChatGPT-abonnementet, ikke penger). Svarene kommer fra
GPT og ikke Claude, så de kan ikke sammenlignes direkte med kjøringer via Opper.
"""
from __future__ import annotations

import copy
import json
import logging
import subprocess
import tempfile
from collections.abc import Callable
from pathlib import Path

from .klient import KOSTNAD_FELT, LLMFeil

log = logging.getLogger("llm.codex")

MODELL = "codex/standard"   # står i Funn-loggen og i cachenøkkelen, så svar fra Opper og Codex ikke blandes


class CodexFeil(LLMFeil):
    pass


def _streng(skjema: dict) -> dict:
    """Strukturerte svar krever at hvert objekt lister alle felt som påkrevd og ikke tillater flere."""
    s = copy.deepcopy(skjema)

    def gaa(node):
        if isinstance(node, dict):
            if node.get("type") == "object" or (isinstance(node.get("type"), list) and "object" in node["type"]):
                props = node.get("properties") or {}
                node["required"] = list(props)
                node["additionalProperties"] = False
            for v in node.values():
                gaa(v)
        elif isinstance(node, list):
            for v in node:
                gaa(v)
    gaa(s)
    return s


def codex_send(effort: dict[str, str], timeout: float = 600.0) -> Callable[[str, dict], dict]:
    """effort: modellnavnet i kroppen (rolle) → model_reasoning_effort. Kroppens model er f"{MODELL}#{rolle}"."""

    def send(sti: str, kropp: dict) -> dict:
        verktoy = kropp["tools"][0]
        rolle = kropp["model"].split("#", 1)[-1]
        prompt = (f"{kropp['system']}\n\n{kropp['messages'][0]['content']}\n\n"
                  f"(Du har ikke verktøy her. Svar med JSON-objektet du ville gitt til `{verktoy['name']}`, "
                  "etter skjemaet.)")
        with tempfile.TemporaryDirectory(prefix="juss-codex-") as d:
            mappe = Path(d)
            (mappe / "skjema.json").write_text(json.dumps(_streng(verktoy["input_schema"]), ensure_ascii=False))
            r = subprocess.run(
                ["codex", "exec", "--ephemeral", "--skip-git-repo-check", "-s", "read-only", "-C", d,
                 "-c", f"model_reasoning_effort={effort.get(rolle, 'low')}",
                 "--output-schema", str(mappe / "skjema.json"), "-o", str(mappe / "svar.json"), "-"],
                input=prompt, capture_output=True, text=True, timeout=timeout, check=False)
            if r.returncode:
                raise CodexFeil(f"codex exec feilet ({r.returncode}): {(r.stderr or r.stdout)[-500:]}")
            tekst = (mappe / "svar.json").read_text(encoding="utf-8")
        try:
            inn = json.loads(tekst)
        except json.JSONDecodeError as e:
            raise CodexFeil(f"codex exec ga ikke JSON: {tekst[:300]}") from e
        return {"content": [{"type": "tool_use", "name": verktoy["name"], "input": inn}],
                "stop_reason": "tool_use", "usage": {}, KOSTNAD_FELT: 0.0}

    return send
