# Citation-faithfulness eval

A small, reproducible harness that measures the one thing an AI research tool must get right:
**does the cited source actually support the claim?**

AnswerThis promises that "claims are checked against their sources, unsourced claims are removed," and
offers enterprise logs "for regulators or reviewers." That promise is only as good as the check behind it —
and I couldn't find any public number for how well that check works. This repo is a way to put a number on it:
a calibrated LLM-as-judge that reads a claim and its one cited passage and decides whether the passage
**supports**, **contradicts**, or **does not establish** the claim — then scores itself against gold labels so
the judge itself is trustworthy, not just asserted.

Built by Naitik Gupta as proof-of-work for the AnswerThis Product Engineer role.
GitHub: https://github.com/Naitik120gupta · LinkedIn: https://linkedin.com/in/naitik-gupta · Portfolio: https://vegnance.vercel.app

## The result

60 claims, 20 per class, from FEVER's gold evidence (labelled SUPPORTS / REFUTES / NOT ENOUGH INFO).
Each claim is shown to the judge with **only** its one cited source; the judge never uses outside knowledge, so
a claim that is true in the world but absent from its citation is correctly called unsupported — exactly the rule
a citation-faithfulness check needs.

| Judge model | Accuracy | Cohen's κ | False-support rate | Unsupported claims caught |
|---|---|---|---|---|
| qwen/qwen3.8-27b | 82% | 0.72 | **2%** (1/40) | 98% (39/40) |
| openai/gpt-oss-20b | 83% | 0.75 | **2%** (1/40) | 98% (39/40) |

- **False-support rate** — of the claims the source does *not* support (gold REFUTES or NOT ENOUGH INFO), how
  many the judge still passed as SUPPORTED. This is the error that reaches a reader or a regulator's log, so it is
  the number to drive down. Both judges leak **1 in 40**.
- The SUPPORTED boundary is crisp (0.95 precision and recall). Almost all of the remaining error is the judge
  confusing **CONTRADICTED** with **NOT_ENOUGH_INFO** — telling "the source argues the opposite" from "the source
  is silent." For a faithfulness guard that is the safer direction to fail in (both still block the claim), but
  it's a real, measurable weakness and the kind of thing this harness exists to track.

Full tables and every single disagreement: [results/report.md](results/report.md), [results/errors.md](results/errors.md).

## It works on real papers, not just the benchmark

FEVER is Wikipedia. AnswerThis works on scientific papers, so [`scientific_demo.py`](scientific_demo.py) runs the
same judge on real, citable abstracts, each resolved live from its DOI through Crossref:

**6/6 correct**, including the two failures a research tool must catch:

| Claim | Cited paper | Judge |
|---|---|---|
| "WHO declared SARS-CoV-2 a pandemic in **January** 2020" | [10.3390/ijerph17082690](https://doi.org/10.3390/ijerph17082690) (says March) | CONTRADICTED ✓ |
| "...analysed 16 studies with **over 400,000** participants" | [10.3390/ijerph18052470](https://doi.org/10.3390/ijerph18052470) (says 40,076) | CONTRADICTED ✓ |
| "vitamin D supplementation reduces COVID-19 mortality" | [10.3390/nu12061562](https://doi.org/10.3390/nu12061562) (discusses protein/zinc) | NOT_ENOUGH_INFO ✓ |

A distorted date and a distorted number are the faithful-looking citations that slip past a human skim. The judge
flags both. Full run: [results/scientific_demo.md](results/scientific_demo.md).

## How it works

```
data/fetch_fever.py   ->  data/claims.jsonl   (claim + its one cited source + gold verdict)
judge.py              ->  (claim, source) -> SUPPORTED | CONTRADICTED | NOT_ENOUGH_INFO + the sentence relied on
metrics.py            ->  confusion matrix, per-class P/R, Cohen's κ, false-support & catch rates
evaluate.py           ->  runs the judge over the set, writes results/report.md + errors.md
crossref.py           ->  resolve a DOI to its abstract (the real "fetch the source" step)
scientific_demo.py    ->  the judge on real paper abstracts
```

- **Judge** (`judge.py`): an open-weight model on Groq, temperature 0, JSON mode. It returns the verdict, a one-line
  reason, and the exact source sentence it relied on — so every decision is auditable, which is the point for a
  tool that ships logs to reviewers. An unparseable reply defaults to NOT_ENOUGH_INFO with an error flag, so a
  broken call never silently counts as support. Every call is cached in `.cache/`, so re-runs are free and
  reproduce the numbers exactly.
- **Metrics** (`metrics.py`): the headline is false-support rate, because for this product a false SUPPORTED is far
  worse than a false flag.

## Run it

```bash
pip install -r requirements.txt
export GROQ_API_KEY=...            # or LLM_ENV_FILE=/path/to/.env

python3 data/fetch_fever.py --per-class 40     # rebuild the dataset (120 claims)
python3 evaluate.py --per-class 20             # 60-claim balanced run, both judges
python3 scientific_demo.py                     # the judge on real DOIs
python3 -m pytest tests/ -q                    # 13 offline tests (maths, parsing, Crossref)
```

The committed run is 60 claims (20/class) because Groq's free tier allows 100 requests/day per model; the dataset
holds the full 120 and `evaluate.py` runs all of them on a paid key (drop `--per-class`). See
[LIMITATIONS.md](LIMITATIONS.md) for what these numbers do and don't show.
