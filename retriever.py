"""Lexical retrieval and citation helpers for the documentation index."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Iterable, Sequence

from ingest import Chunk


STOPWORDS = {
    "a",
    "an",
    "and",
    "are",
    "can",
    "don",
    "do",
    "does",
    "for",
    "how",
    "i",
    "in",
    "is",
    "it",
    "if",
    "know",
    "me",
    "my",
    "not",
    "of",
    "on",
    "or",
    "t",
    "the",
    "then",
    "to",
    "what",
    "where",
    "which",
    "why",
    "with",
    "this",
    "your",
    "app",
    "accept",
    "accepted",
}
TOKEN_ALIASES = {
    "af2": "alphafold2",
    "alphafold": "alphafold2",
    "hotspots": "hotspot",
    "residues": "residue",
    "chains": "chain",
    "ranges": "range",
}
HOTSPOT_CONTEXT_TERMS = {
    "binding",
    "chain",
    "chains",
    "comma",
    "range",
    "ranges",
    "residue",
    "residues",
}


def tokenize(value: str) -> list[str]:
    tokens = []
    for token in re.findall(r"[a-z0-9]+", value.lower()):
        if token not in STOPWORDS:
            tokens.append(TOKEN_ALIASES.get(token, token))
    return tokens


def _query_terms(value: str) -> list[str]:
    """Return searchable terms, adding the documented hotspot vocabulary."""

    terms = list(dict.fromkeys(tokenize(value)))
    if "hotspot" in terms:
        terms.extend(term for term in ("residue", "chain", "range") if term not in terms)
    return terms


@dataclass(frozen=True)
class RetrievalResult:
    chunk: Chunk
    score: float
    matched_terms: tuple[str, ...]


def _source_priority(chunk: Chunk) -> int:
    """Prefer current app guidance when lexical scores are tied."""

    if chunk.audience == "end-user" or chunk.component == "kod-proteindesign":
        return 0
    if chunk.component == "ProteinDJ3 local checkout":
        return 1
    if chunk.component == "ProteinDJ research article":
        return 2
    return 3


def _source_diversity_key(chunk: Chunk) -> tuple[str, str]:
    """Treat local and public copies of the same document as one source."""

    component = chunk.component
    if component.startswith("ProteinDJ3"):
        component = "ProteinDJ3"
    elif component.startswith("nf-binder-design"):
        component = "nf-binder-design"
    return component, chunk.source_label


class Retriever:
    def __init__(self, chunks: Sequence[Chunk]):
        self.chunks = list(chunks)
        self._tokens: list[list[str]] = []
        self._document_frequency: dict[str, int] = {}
        for chunk in self.chunks:
            searchable = f"{chunk.section} {chunk.source_label} {chunk.text}"
            tokens = tokenize(searchable)
            self._tokens.append(tokens)
            for term in set(tokens):
                self._document_frequency[term] = self._document_frequency.get(term, 0) + 1

    def _idf(self, term: str) -> float:
        return math.log((len(self.chunks) + 1) / (self._document_frequency.get(term, 0) + 1)) + 1

    def retrieve(self, query: str, top_k: int = 5, min_score: float = 0.22) -> list[RetrievalResult]:
        query_terms = _query_terms(query)
        if not query_terms or not self.chunks:
            return []
        total_weight = sum(self._idf(term) for term in query_terms)
        scored: list[RetrievalResult] = []
        normalized_query = " ".join(tokenize(query))
        for chunk, tokens in zip(self.chunks, self._tokens):
            counts: dict[str, int] = {}
            for token in tokens:
                counts[token] = counts.get(token, 0) + 1
            matched = tuple(term for term in query_terms if counts.get(term, 0))
            if not matched:
                continue
            matched_weight = sum(self._idf(term) for term in matched)
            coverage = matched_weight / total_weight
            density = sum(min(counts[term], 2) * self._idf(term) for term in matched)
            density /= total_weight * 2
            score = 0.7 * coverage + 0.3 * min(density, 1.0)
            normalized_text = " ".join(tokenize(f"{chunk.section} {chunk.text}"))
            if normalized_query and normalized_query in normalized_text:
                score = min(1.0, score + 0.08)
            if chunk.audience == "end-user":
                score = min(1.0, score + 0.04)
            if "hotspot" in query_terms:
                context_hits = len(HOTSPOT_CONTEXT_TERMS.intersection(tokens))
                score = min(1.0, score + min(0.4, context_hits * 0.1))
                if "syntax" in query_terms and not context_hits:
                    score *= 0.65
            if score >= min_score:
                scored.append(RetrievalResult(chunk, round(score, 4), matched))
        scored.sort(
            key=lambda result: (
                -result.score,
                _source_priority(result.chunk),
                result.chunk.source_label,
                result.chunk.section,
            )
        )
        # Keep the context source-diverse so a long upstream reference cannot
        # crowd all current-app citations out of a short result set.
        selected: list[RetrievalResult] = []
        seen_sources: set[tuple[str, str]] = set()
        for result in scored:
            source_key = _source_diversity_key(result.chunk)
            if source_key not in seen_sources:
                selected.append(result)
                seen_sources.add(source_key)
            if len(selected) == top_k:
                return selected
        return selected


def format_citation(chunk: Chunk, markdown: bool = False) -> str:
    label = f"{chunk.source_label} > {chunk.section}"
    source_link = chunk.source_link
    if markdown and source_link.startswith(("http://", "https://")):
        return f"[{label}]({source_link})"
    if not markdown and source_link.startswith(("http://", "https://")):
        return f"{label} ({source_link})"
    return label


def format_citations(results: Iterable[RetrievalResult], markdown: bool = False) -> list[str]:
    seen: set[tuple[str, str]] = set()
    citations: list[str] = []
    for result in results:
        key = (result.chunk.source, result.chunk.section)
        if key not in seen:
            citations.append(format_citation(result.chunk, markdown=markdown))
            seen.add(key)
    return citations
