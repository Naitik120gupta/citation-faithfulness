"""Run the citation-faithfulness judge over the labelled claims and write a report.

    python3 evaluate.py                       # both judge models, all claims -> results/
    python3 evaluate.py --judges qwen/qwen3.8-27b --limit 30

For each claim the judge sees only the one cited source and returns SUPPORTED / CONTRADICTED /
NOT_ENOUGH_INFO. We score that against the gold verdict and report where an unsupported claim would
slip through. Every call is cached, so re-runs are free.
"""
from __future__ import annotations

import argparse
import json
import statistics
from pathlib import Path

import metrics
from judge import DEFAULT_JUDGES, VERDICTS, judge

ROOT = Path(__file__).resolve().parent


def run(model: str, claims: list[dict]) -> list[dict]:
    runs = []
    for i, c in enumerate(claims, 1):
        result, meta = judge(model, c["claim"], c.get("source_title", ""), c["source_text"])
        runs.append({**c, "pred": result["verdict"], "quote": result.get("quote", ""),
                     "reason": result.get("reason", ""), "parse_error": result.get("parse_error", False), **meta})
        print(f"\r{model:22} {i}/{len(claims)}", end="", flush=True)
    print()
    return runs


def summarize(runs: list[dict]) -> dict:
    pairs = [(r["gold"], r["pred"]) for r in runs]
    m = metrics.confusion(pairs)
    fs, n_unsup = metrics.false_support_rate(pairs)
    caught, _ = metrics.caught_rate(pairs)
    lat = sorted(r["latency_ms"] for r in runs if not r.get("cached"))
    return {"confusion": m, "per_class": metrics.per_class(m), "accuracy": metrics.accuracy(m),
            "kappa": metrics.cohen_kappa(pairs), "false_supports": fs, "unsupported": n_unsup,
            "caught": caught, "parse_errors": sum(r["parse_error"] for r in runs),
            "p50_ms": statistics.median(lat) if lat else 0, "n": len(runs)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--judges", nargs="*", default=list(DEFAULT_JUDGES))
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--per-class", type=int, default=0,
                    help="keep only the first N claims of each gold verdict (keeps the set balanced)")
    ap.add_argument("--out", default="results")
    args = ap.parse_args()

    claims = [json.loads(l) for l in (ROOT / "data" / "claims.jsonl").open()]
    if args.per_class:
        from collections import defaultdict
        kept, counts = [], defaultdict(int)
        for c in claims:
            if counts[c["gold"]] < args.per_class:
                kept.append(c)
                counts[c["gold"]] += 1
        claims = kept
    if args.limit:
        claims = claims[: args.limit]
    out = ROOT / args.out
    out.mkdir(exist_ok=True)

    all_runs, summaries = {}, {}
    for model in args.judges:
        runs = run(model, claims)
        all_runs[model] = runs
        summaries[model] = summarize(runs)
    with (out / "runs.jsonl").open("w") as f:
        for model, runs in all_runs.items():
            for r in runs:
                f.write(json.dumps(r) + "\n")
    write_report(summaries, out)
    write_errors(all_runs, out)


def pct(n: int, d: int) -> str:
    return f"{100 * n / d:.0f}%" if d else "—"


def write_report(summaries: dict, out: Path) -> None:
    any_s = next(iter(summaries.values()))
    per_class = any_s["per_class"]["SUPPORTED"]["support"]
    lines = ["# Citation-faithfulness eval", "",
             "Each claim is shown to the judge with only its one cited source. The judge must decide, from the "
             "source alone, whether it SUPPORTS, CONTRADICTS, or does NOT establish the claim. Gold labels are "
             f"FEVER's. {any_s['n']} claims, {per_class} per class.", "",
             "| Judge model | Accuracy | Cohen's κ | False-support rate | Unsupported claims caught | p50 latency |",
             "|---|---|---|---|---|---|"]
    for model, s in summaries.items():
        fs = f"**{pct(s['false_supports'], s['unsupported'])}** ({s['false_supports']}/{s['unsupported']})"
        caught = f"{pct(s['caught'], s['unsupported'])} ({s['caught']}/{s['unsupported']})"
        lines.append(f"| {model} | {pct(round(s['accuracy'] * s['n']), s['n'])} | {s['kappa']:.2f} | {fs} | {caught} "
                     f"| {s['p50_ms'] / 1000:.1f} s |")
    lines += ["",
              "- **False-support rate** is the share of claims the source does *not* support (gold CONTRADICTED or "
              "NOT_ENOUGH_INFO) that the judge still passed as SUPPORTED. For a tool that promises every sentence is "
              "backed by its citation, this is the error that reaches the reader, so it is the number to drive down.",
              "- **Unsupported claims caught** is the complement: how many unsupported claims the judge flags for review "
              "or removal.", ""]
    for model, s in summaries.items():
        lines += [f"## {model}", "", "Confusion matrix (rows = gold, columns = judge):", "",
                  "| gold \\ judge | SUPPORTED | CONTRADICTED | NOT_ENOUGH_INFO |", "|---|---|---|---|"]
        for g in VERDICTS:
            row = s["confusion"][g]
            lines.append(f"| **{g}** | {row['SUPPORTED']} | {row['CONTRADICTED']} | {row['NOT_ENOUGH_INFO']} |")
        lines += ["", "| Verdict | Precision | Recall | F1 | Support |", "|---|---|---|---|---|"]
        for c in VERDICTS:
            pc = s["per_class"][c]
            lines.append(f"| {c} | {pc['precision']:.2f} | {pc['recall']:.2f} | {pc['f1']:.2f} | {pc['support']} |")
        if s["parse_errors"]:
            lines.append(f"\n{s['parse_errors']} judge replies could not be parsed and were counted NOT_ENOUGH_INFO.")
        lines.append("")
    lines.append("Every disagreement with gold: [errors.md](errors.md).")
    (out / "report.md").write_text("\n".join(lines) + "\n")
    print((out / "report.md").read_text())


def write_errors(all_runs: dict, out: Path) -> None:
    el = ["# Every judge–gold disagreement", "",
          "| Judge | Gold | Judge said | Claim | Source | Judge's reason |", "|---|---|---|---|---|---|"]
    for model, runs in all_runs.items():
        for r in runs:
            if r["pred"] != r["gold"]:
                src = f"{r.get('source_title', '')}: {r['source_text']}"[:140].replace("|", "\\|")
                el.append(f"| {model} | {r['gold']} | **{r['pred']}** | {r['claim'][:120].replace('|', '\\|')} "
                          f"| {src} | {r.get('reason', '')[:120].replace('|', '\\|')} |")
    (out / "errors.md").write_text("\n".join(el) + "\n")


if __name__ == "__main__":
    main()
