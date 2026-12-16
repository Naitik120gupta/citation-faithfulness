"""Builds data/claims.jsonl: claim + the single source passage it was checked against + a gold verdict.

Source: FEVER with gold evidence (copenlu/fever_gold_evidence), read through the HF datasets-server rows
API (no download, no token). Every row is (claim, evidence sentence, label); we keep the first evidence
sentence as "the cited source" and map the label to a citation-faithfulness verdict:

    SUPPORTS         -> SUPPORTED          the source establishes the claim
    REFUTES          -> CONTRADICTED       the source says the opposite (a citation that argues against the claim)
    NOT ENOUGH INFO  -> NOT_ENOUGH_INFO    the source is on topic but does not establish the claim

The third case is the one a research tool must catch: a real-looking citation attached to a claim it does
not actually support. FEVER is Wikipedia, not papers; see LIMITATIONS.md. The method is domain-agnostic and
the same judge runs on scientific abstracts (see data/fetch_scifact.py).
"""
from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent
BASE = "https://datasets-server.huggingface.co"
DATASET, CONFIG, SPLIT = "copenlu/fever_gold_evidence", "default", "validation"
LABELS = {"SUPPORTS": "SUPPORTED", "REFUTES": "CONTRADICTED", "NOT ENOUGH INFO": "NOT_ENOUGH_INFO"}


def rows(offset: int, length: int) -> list[dict]:
    r = httpx.get(f"{BASE}/rows", params={"dataset": DATASET, "config": CONFIG, "split": SPLIT,
                                          "offset": offset, "length": length}, timeout=60)
    r.raise_for_status()
    return [x["row"] for x in r.json()["rows"]]


def source_from_evidence(evidence: list) -> tuple[str, str] | None:
    """FEVER evidence is [[page_title, sent_id, sentence_text], ...]; return (title, text) of the first that has text."""
    for item in evidence or []:
        if isinstance(item, list) and len(item) >= 3 and isinstance(item[2], str) and item[2].strip():
            title = str(item[0]).replace("_", " ").replace("-LRB-", "(").replace("-RRB-", ")").strip()
            return title, item[2].strip()
    return None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-class", type=int, default=40, help="how many claims to keep per gold verdict")
    ap.add_argument("--scan", type=int, default=600, help="how many FEVER rows to scan to fill the quota")
    args = ap.parse_args()

    kept: dict[str, list] = defaultdict(list)
    seen: set[str] = set()
    offset = 0
    while any(len(kept[v]) < args.per_class for v in LABELS.values()) and offset < args.scan:
        batch = rows(offset, 100)
        if not batch:
            break
        for row in batch:
            verdict = LABELS.get(row.get("label", ""))
            if verdict is None or len(kept[verdict]) >= args.per_class:
                continue
            src = source_from_evidence(row.get("evidence"))
            claim = (row.get("claim") or "").strip()
            if not src or not claim or claim in seen:
                continue
            seen.add(claim)
            kept[verdict].append({"id": row.get("id") or f"fever-{offset}-{len(seen)}", "claim": claim,
                                  "source_title": src[0], "source_text": src[1], "gold": verdict})
        offset += len(batch)

    out = ROOT / "claims.jsonl"
    with out.open("w") as f:
        for verdict in LABELS.values():
            for rec in kept[verdict]:
                f.write(json.dumps(rec) + "\n")
    total = sum(len(v) for v in kept.values())
    print(f"{total} claims -> {out}  ({dict(Counter({v: len(kept[v]) for v in LABELS.values()}))})")


if __name__ == "__main__":
    main()
