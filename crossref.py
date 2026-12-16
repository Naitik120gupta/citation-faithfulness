"""Resolve a citation (DOI) to the source a faithfulness check would read.

A research tool's real pipeline is: a sentence cites a DOI -> fetch that work -> check the sentence against it.
This module does the fetch step through the public Crossref REST API (no key). Crossref always returns
metadata (title, authors, year); an abstract is present for some works and absent for others (e.g. many
Nature papers), so faithfulness checking against the abstract alone can only cover the works that publish one.
That coverage gap is itself worth reporting to a tool that promises every claim is checked against its source.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

import httpx

# Crossref asks automated clients to identify themselves with a generic client name, not a person's details.
HEADERS = {"User-Agent": "citation-faithfulness-eval/0.1 (https://github.com/Naitik120gupta/citation-faithfulness)"}


@dataclass
class Work:
    doi: str
    title: str
    year: int | None
    authors: list[str]
    abstract: str | None

    @property
    def has_source_text(self) -> bool:
        return bool(self.abstract)


def _strip_jats(text: str) -> str:
    """Crossref abstracts are JATS XML; keep the words."""
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def parse_work(message: dict) -> Work:
    authors = [" ".join(p for p in (a.get("given"), a.get("family")) if p) for a in message.get("author", [])]
    year = None
    parts = (message.get("issued") or {}).get("date-parts") or [[None]]
    if parts and parts[0]:
        year = parts[0][0]
    abstract = message.get("abstract")
    return Work(doi=message.get("DOI", ""), title=(message.get("title") or [""])[0], year=year,
                authors=authors, abstract=_strip_jats(abstract) if abstract else None)


def resolve(doi: str, timeout: float = 30) -> Work:
    doi = re.sub(r"^https?://(dx\.)?doi\.org/", "", doi.strip())
    r = httpx.get(f"https://api.crossref.org/works/{doi}", headers=HEADERS, timeout=timeout)
    r.raise_for_status()
    return parse_work(r.json()["message"])


if __name__ == "__main__":
    import sys
    for d in sys.argv[1:] or ["10.1016/j.cell.2011.02.013"]:
        w = resolve(d)
        print(f"{w.doi}\n  {w.title} ({w.year})\n  abstract: {'yes, ' + str(len(w.abstract)) + ' chars' if w.abstract else 'none'}")
