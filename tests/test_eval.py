"""Offline tests: scoring maths, the judge's reply parser, Crossref parsing, and the FEVER adapter.
No network and no API key needed — they exercise the deterministic parts the eval depends on."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import crossref  # noqa: E402
import metrics  # noqa: E402
from data.fetch_fever import source_from_evidence  # noqa: E402
from judge import VERDICTS, parse_verdict  # noqa: E402


# ---- metrics -------------------------------------------------------------
def _pairs():
    # gold, pred
    return [
        ("SUPPORTED", "SUPPORTED"), ("SUPPORTED", "SUPPORTED"), ("SUPPORTED", "NOT_ENOUGH_INFO"),
        ("CONTRADICTED", "CONTRADICTED"), ("CONTRADICTED", "SUPPORTED"),
        ("NOT_ENOUGH_INFO", "NOT_ENOUGH_INFO"), ("NOT_ENOUGH_INFO", "SUPPORTED"),
    ]


def test_confusion_and_accuracy():
    m = metrics.confusion(_pairs())
    assert m["SUPPORTED"]["SUPPORTED"] == 2
    assert m["SUPPORTED"]["NOT_ENOUGH_INFO"] == 1
    assert m["CONTRADICTED"]["SUPPORTED"] == 1
    assert metrics.total(m) == 7
    assert metrics.accuracy(m) == 4 / 7


def test_false_support_counts_only_wrong_supports():
    # Two unsupported cases (one CONTRADICTED, one NEI) were wrongly called SUPPORTED.
    bad, n = metrics.false_support_rate(_pairs())
    assert (bad, n) == (2, 4)
    caught, n2 = metrics.caught_rate(_pairs())
    assert (caught, n2) == (2, 4)  # the other two unsupported were not called SUPPORTED


def test_per_class_precision_recall():
    pc = metrics.per_class(metrics.confusion(_pairs()))
    # SUPPORTED: tp=2, fp=2 (the two wrong supports), fn=1
    assert pc["SUPPORTED"]["precision"] == 2 / 4
    assert pc["SUPPORTED"]["recall"] == 2 / 3


def test_kappa_perfect_and_chance():
    perfect = [("SUPPORTED", "SUPPORTED"), ("CONTRADICTED", "CONTRADICTED"), ("NOT_ENOUGH_INFO", "NOT_ENOUGH_INFO")]
    assert metrics.cohen_kappa(perfect) == 1.0
    assert metrics.cohen_kappa(_pairs()) < 1.0


# ---- judge reply parsing -------------------------------------------------
def test_parse_clean_json():
    r = parse_verdict('{"verdict": "SUPPORTED", "quote": "x", "reason": "y"}')
    assert r["verdict"] == "SUPPORTED" and r["quote"] == "x"


def test_parse_json_embedded_in_prose():
    r = parse_verdict('Sure!\n{"verdict":"CONTRADICTED","quote":"q","reason":"r"} hope that helps')
    assert r["verdict"] == "CONTRADICTED"


def test_parse_bare_word_recovers_verdict():
    r = parse_verdict("The verdict is NOT_ENOUGH_INFO because the source is off topic.")
    assert r["verdict"] == "NOT_ENOUGH_INFO"


def test_parse_garbage_is_safe_default():
    r = parse_verdict("???")
    assert r["verdict"] == "NOT_ENOUGH_INFO" and r["parse_error"] is True


def test_parse_unknown_verdict_value():
    # a verdict the judge should never emit must not crash or count as support
    r = parse_verdict('{"verdict": "MAYBE"}')
    assert r["verdict"] in VERDICTS
    assert r["verdict"] != "SUPPORTED"


# ---- crossref parsing (no network) --------------------------------------
def test_crossref_parse_and_jats_strip():
    msg = {"DOI": "10.1/x", "title": ["A Study"], "issued": {"date-parts": [[2021, 2]]},
           "author": [{"given": "A", "family": "Bee"}, {"family": "Sea"}],
           "abstract": "<jats:p>Hello <jats:italic>world</jats:italic>.</jats:p>"}
    w = crossref.parse_work(msg)
    assert w.year == 2021 and w.authors == ["A Bee", "Sea"]
    assert w.abstract == "Hello world ." and w.has_source_text


def test_crossref_missing_abstract():
    w = crossref.parse_work({"DOI": "10.1/y", "title": ["No Abstract"], "issued": {"date-parts": [[2015]]}})
    assert w.abstract is None and not w.has_source_text


# ---- FEVER evidence adapter ---------------------------------------------
def test_source_from_evidence_cleans_title():
    ev = [["Jackie_-LRB-2016_film-RRB-", "0", "Jackie is a 2016 film directed by Pablo Larrain."]]
    title, text = source_from_evidence(ev)
    assert title == "Jackie (2016 film)" and text.startswith("Jackie is a 2016")


def test_source_from_evidence_none_when_empty():
    assert source_from_evidence([]) is None
    assert source_from_evidence([["Page", "0", ""]]) is None
