"""Scoring for the citation-faithfulness judge: confusion matrix, per-class precision/recall, agreement,
and the two numbers a research tool actually cares about."""
from __future__ import annotations

from judge import VERDICTS


def confusion(pairs: list[tuple[str, str]]) -> dict[str, dict[str, int]]:
    """pairs are (gold, predicted). Returns matrix[gold][pred]."""
    m = {g: {p: 0 for p in VERDICTS} for g in VERDICTS}
    for gold, pred in pairs:
        if gold in m and pred in m[gold]:
            m[gold][pred] += 1
    return m


def per_class(m: dict[str, dict[str, int]]) -> dict[str, dict[str, float]]:
    out = {}
    for c in VERDICTS:
        tp = m[c][c]
        fp = sum(m[g][c] for g in VERDICTS if g != c)
        fn = sum(m[c][p] for p in VERDICTS if p != c)
        prec = tp / (tp + fp) if tp + fp else 0.0
        rec = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
        out[c] = {"precision": prec, "recall": rec, "f1": f1, "support": tp + fn}
    return out


def accuracy(m: dict[str, dict[str, int]]) -> float:
    n = total(m)
    return sum(m[c][c] for c in VERDICTS) / n if n else 0.0


def total(m: dict[str, dict[str, int]]) -> int:
    return sum(m[g][p] for g in VERDICTS for p in VERDICTS)


def cohen_kappa(pairs: list[tuple[str, str]]) -> float:
    """Agreement between judge and gold beyond chance. 1 = perfect, 0 = chance-level."""
    n = len(pairs)
    if not n:
        return 0.0
    po = sum(g == p for g, p in pairs) / n
    pe = 0.0
    for c in VERDICTS:
        pg = sum(g == c for g, _ in pairs) / n
        pp = sum(p == c for _, p in pairs) / n
        pe += pg * pp
    return (po - pe) / (1 - pe) if pe != 1 else 1.0


def false_support_rate(pairs: list[tuple[str, str]]) -> tuple[int, int]:
    """The dangerous error: the judge passed a claim as SUPPORTED when the source does not support it
    (gold CONTRADICTED or NOT_ENOUGH_INFO). Returns (false supports, number of unsupported cases)."""
    unsupported = [(g, p) for g, p in pairs if g != "SUPPORTED"]
    bad = sum(p == "SUPPORTED" for _, p in unsupported)
    return bad, len(unsupported)


def caught_rate(pairs: list[tuple[str, str]]) -> tuple[int, int]:
    """Of the claims the source does NOT support, how many the judge flags as not SUPPORTED
    (CONTRADICTED or NOT_ENOUGH_INFO). This is what removes an unsupported claim before it ships."""
    unsupported = [(g, p) for g, p in pairs if g != "SUPPORTED"]
    caught = sum(p != "SUPPORTED" for _, p in unsupported)
    return caught, len(unsupported)
