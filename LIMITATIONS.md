# What this does and doesn't show

This is a 1–2 day proof of concept, not a finished benchmark. Being honest about the edges is part of the point —
a faithfulness eval that overstates itself would be its own kind of unfaithful.

**The domain is a proxy.** The labelled set is FEVER (Wikipedia claims), because it has clean, public
SUPPORTS / REFUTES / NOT-ENOUGH-INFO labels with the evidence text inline. AnswerThis works on scientific papers.
The *method* is domain-agnostic — `scientific_demo.py` shows the same judge working on real paper abstracts — but
the headline numbers (82–83% accuracy, 2% false-support) are measured on Wikipedia, and scientific text is harder:
hedged findings, methods-vs-results, statistical claims. The real number on AnswerThis's own corpus will differ,
and should be re-measured there. The scientific demo is only 6 hand-labelled cases: a demonstration, not a score.

**60 claims is small.** The committed run is 20 per class because Groq's free tier caps at 100 requests/day per
model. With 20 unsupported-per-class, a 2% false-support rate is 1 case — the confidence interval is wide. The
dataset ships with 120 claims and the harness runs all of them (and more) on a paid key. Treat the numbers as
directional.

**The gold labels aren't perfect.** FEVER's labels are crowd-sourced and have known noise; some judge "errors"
against gold are arguably gold errors. `results/errors.md` lists every disagreement so they can be inspected rather
than trusted blindly.

**One judge is not an oracle.** Scoring an LLM's output with another LLM has a ceiling. This harness reduces that
risk by calibrating the judge against human gold labels and reporting κ, rather than assuming the judge is right —
but a production system would want periodic human audits of the judge itself, especially on the
CONTRADICTED ↔ NOT_ENOUGH_INFO boundary where it is weakest.

**Crossref abstract coverage is partial.** The DOI→source step only works where the publisher deposits an abstract
in Crossref; many do not (e.g. several Nature journals). A production pipeline would fall back to the full text or
the publisher's own API. The demo DOIs were chosen because they expose abstracts.

**Retrieval is assumed.** This measures the *faithfulness* check given a claim and its cited passage. It does not
measure whether the right passage was retrieved in the first place — a separate (and also important) problem.
