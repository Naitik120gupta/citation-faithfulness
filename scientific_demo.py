"""The same judge, on real paper abstracts — the domain AnswerThis works in.

Each case is a claim written against a real, citable paper. The script resolves the DOI through Crossref
(crossref.py), feeds the abstract and the claim to the judge, and checks the verdict against what the paper
actually says. The cases include the failure a research tool must catch: a claim whose numbers or dates do not
match the cited abstract (a "distorted citation"), which is faithful-looking but wrong.

    LLM_ENV_FILE=/path/to/.env python3 scientific_demo.py
"""
from __future__ import annotations

import json
from pathlib import Path

import crossref
from judge import DEFAULT_JUDGES, judge

ROOT = Path(__file__).resolve().parent

# (doi, claim, expected verdict, what the paper actually says)
CASES = [
    ("10.7554/eLife.00013",
     "A sulfonolipid produced by the bacterium Algoriphagus machipongonensis induces rosette colony "
     "development in the choanoflagellate Salpingoeca rosetta.",
     "SUPPORTED", "The abstract states exactly this."),
    ("10.3390/nu13020617",
     "In the 5xFAD mouse model of Alzheimer's disease, serum ascorbic acid levels were markedly lower than in controls.",
     "SUPPORTED", "Abstract: serum AA in 5xFAD mice was markedly lower than controls."),
    ("10.3390/ijerph17124609",
     "This narrative review on COVID-19 and dentistry selected twelve articles.",
     "SUPPORTED", "Abstract: twelve articles were selected."),
    ("10.3390/ijerph17082690",
     "The World Health Organization declared SARS-CoV-2 a global pandemic in January 2020.",
     "CONTRADICTED", "Abstract says the declaration was in March 2020, not January."),
    ("10.3390/ijerph18052470",
     "The systematic review followed PRISMA guidelines and analysed 16 studies with over 400,000 participants.",
     "CONTRADICTED", "Abstract says 40,076 participants, not over 400,000 (a distorted number)."),
    ("10.3390/nu12061562",
     "The paper shows that vitamin D supplementation reduces COVID-19 mortality.",
     "NOT_ENOUGH_INFO", "Abstract discusses protein, vitamin A and zinc, not vitamin D or mortality."),
]


def main() -> None:
    # gpt-oss-20b by default; the larger qwen judge shares the same free-tier daily quota.
    model = DEFAULT_JUDGES[1]
    rows, correct = [], 0
    for doi, claim, expected, note in CASES:
        work = crossref.resolve(doi)
        if not work.has_source_text:
            print(f"skip {doi}: Crossref has no abstract")
            continue
        result, _ = judge(model, claim, f"{work.title} ({work.year})", work.abstract)
        ok = result["verdict"] == expected
        correct += ok
        rows.append({"doi": doi, "title": work.title, "claim": claim, "expected": expected,
                     "verdict": result["verdict"], "ok": ok, "reason": result.get("reason", ""), "note": note})
        print(f"[{'ok ' if ok else 'MISS'}] {expected:16} -> {result['verdict']:16} {doi}")

    out = ROOT / "results" / "scientific_demo.md"
    out.parent.mkdir(exist_ok=True)
    lines = [f"# Scientific-domain demo ({model})", "",
             "The citation-faithfulness judge run on real paper abstracts, resolved live from each DOI through "
             "Crossref. Gold is the author's reading of the abstract; the point is that the judge behaves the same "
             "on scientific text as on the labelled benchmark, and catches a distorted number or date.", "",
             f"**{correct}/{len(rows)} agreed with the paper.**", "",
             "| DOI | Claim | Should be | Judge | Judge's reason |", "|---|---|---|---|---|"]
    for r in rows:
        mark = "" if r["ok"] else " ❌"
        lines.append(f"| [{r['doi']}](https://doi.org/{r['doi']}) | {r['claim'][:90]} | {r['expected']} "
                     f"| **{r['verdict']}**{mark} | {r['reason'][:110]} |")
    out.write_text("\n".join(lines) + "\n")
    (ROOT / "results" / "scientific_demo.json").write_text(json.dumps(rows, indent=2))
    print(f"\n{correct}/{len(rows)} correct -> {out}")


if __name__ == "__main__":
    main()
