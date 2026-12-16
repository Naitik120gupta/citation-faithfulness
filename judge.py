"""The citation-faithfulness judge: does the cited source actually support the claim?

Given (claim, source passage), an LLM returns one of three verdicts plus the sentence it relied on:

    SUPPORTED        the source states or directly entails the claim
    CONTRADICTED     the source states the opposite of the claim
    NOT_ENOUGH_INFO  the source is related but does not establish the claim (the citation does not back it up)

The judge is told to use ONLY the source, never outside knowledge: a claim that is true in the world but not
in the cited passage is NOT_ENOUGH_INFO. That is the rule a research tool needs, because the promise is that
every sentence is backed by its own citation, not merely true.

Each call is cached in .cache/, so a re-run costs nothing and reproduces the numbers. Key via GROQ_API_KEY
or LLM_ENV_FILE=path/to/.env.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent
VERDICTS = ("SUPPORTED", "CONTRADICTED", "NOT_ENOUGH_INFO")
DEFAULT_JUDGES = ("qwen/qwen3.8-27b", "openai/gpt-oss-20b")

SYSTEM = (
    "You check whether a cited SOURCE supports a CLAIM, the way a careful editor checks a reference. "
    "Use ONLY the source text. Do not use anything you know about the world. A claim can be true in reality "
    "yet still NOT be supported by this particular source.\n"
    "Return only JSON: {\"verdict\": one of SUPPORTED | CONTRADICTED | NOT_ENOUGH_INFO, "
    "\"quote\": the exact sentence or phrase from the source you relied on (\"\" if none), "
    "\"reason\": one short sentence}.\n"
    "SUPPORTED: the source states or directly entails the claim. "
    "CONTRADICTED: the source states something that cannot be true if the claim is true. "
    "NOT_ENOUGH_INFO: the source is about the topic but does not establish the claim, or is about something else."
)


def _env() -> dict:
    env = dict(os.environ)
    path = os.environ.get("LLM_ENV_FILE")
    if path and Path(path).exists():
        for line in Path(path).read_text().splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                env.setdefault(k.strip(), v.strip().strip('"'))
    return env


def _prompt(claim: str, source_title: str, source_text: str) -> str:
    title = f" (from: {source_title})" if source_title else ""
    return f"SOURCE{title}:\n{source_text}\n\nCLAIM:\n{claim}"


def judge(model: str, claim: str, source_title: str, source_text: str) -> tuple[dict, dict]:
    """Returns (result, meta). result has verdict, quote, reason. meta has latency_ms, tokens, cached, finish_reason."""
    user = _prompt(claim, source_title, source_text)
    key = hashlib.sha256(f"{model}\n{SYSTEM}\n{user}".encode()).hexdigest()[:24]
    cache = ROOT / ".cache" / f"{key}.json"
    if cache.exists():
        hit = json.loads(cache.read_text())
        return hit["result"], {**hit["meta"], "cached": True}
    env = _env()
    body = {"model": model, "temperature": 0, "response_format": {"type": "json_object"},
            "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]}
    for attempt in range(10):
        t0 = time.perf_counter()
        r = httpx.post(env.get("LLM_BASE_URL", "https://api.groq.com/openai/v1") + "/chat/completions",
                       headers={"Authorization": f"Bearer {env['GROQ_API_KEY']}"}, json=body, timeout=120)
        latency = (time.perf_counter() - t0) * 1000
        if r.status_code == 429:
            # Groq returns the wait in a retry-after header; fall back to exponential backoff.
            wait = r.headers.get("retry-after")
            time.sleep(float(wait) + 1 if wait else min(90, 2 ** attempt * 3))
            continue
        if r.status_code == 400 and "response_format" in body:
            body.pop("response_format")
            continue
        r.raise_for_status()
        data = r.json()
        raw = data["choices"][0]["message"].get("content")
        result = parse_verdict(raw)
        meta = {"latency_ms": round(latency), "tokens": data.get("usage", {}).get("total_tokens", 0),
                "finish_reason": data["choices"][0].get("finish_reason")}
        cache.parent.mkdir(exist_ok=True)
        cache.write_text(json.dumps({"result": result, "meta": meta, "raw": raw}))
        return result, {**meta, "cached": False}
    raise RuntimeError(f"{model}: rate limited after retries")


def parse_verdict(raw: str | None) -> dict:
    """Pull a clean {verdict, quote, reason} out of the model's reply, however messy. An unreadable reply
    becomes NOT_ENOUGH_INFO with an error flag, so a broken judge call never silently counts as support."""
    text = raw or ""
    parsed: dict = {}
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", text, re.S)
        if m:
            try:
                parsed = json.loads(m.group(0))
            except json.JSONDecodeError:
                parsed = {}
    verdict = str(parsed.get("verdict", "")).upper().strip()
    if verdict not in VERDICTS:
        hit = next((v for v in VERDICTS if v in text.upper()), None)
        return {"verdict": hit or "NOT_ENOUGH_INFO", "quote": "", "reason": "unparsed judge reply",
                "parse_error": hit is None}
    return {"verdict": verdict, "quote": str(parsed.get("quote", ""))[:300], "reason": str(parsed.get("reason", ""))[:300]}
