from __future__ import annotations

import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass
from itertools import pairwise

from .models import DesktopApplication


def normalize(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value.casefold())
    without_marks = "".join(char for char in decomposed if not unicodedata.combining(char))
    tokens: list[str] = []
    current: list[str] = []
    for char in without_marks:
        if char.isalnum():
            current.append(char)
        elif current:
            tokens.append("".join(current))
            current.clear()
    if current:
        tokens.append("".join(current))
    return " ".join(tokens)


def _subsequence_score(query: str, candidate: str) -> float:
    if not query or not candidate or len(query) > len(candidate):
        return 0.0

    positions: list[int] = []
    cursor = 0
    for char in query:
        position = candidate.find(char, cursor)
        if position < 0:
            return 0.0
        positions.append(position)
        cursor = position + 1

    gaps = sum(max(0, right - left - 1) for left, right in pairwise(positions))
    consecutive_pairs = sum(right == left + 1 for left, right in pairwise(positions))
    word_starts = sum(position == 0 or candidate[position - 1] == " " for position in positions)
    length_penalty = max(0, len(candidate) - len(query)) * 0.25
    score = 120.0 + word_starts * 70.0 + consecutive_pairs * 30.0
    score -= gaps * 4.0 + length_penalty
    return max(0.0, score)


def _field_score(query: str, candidate: str) -> float:
    if not candidate:
        return 0.0
    if candidate == query:
        return 1000.0
    if candidate.startswith(query):
        return 900.0 - min(len(candidate) - len(query), 80) * 0.25
    words = candidate.split()
    if any(word.startswith(query) for word in words):
        return 820.0
    if query in candidate:
        return 720.0
    return _subsequence_score(query, candidate)


@dataclass(frozen=True, slots=True)
class SearchResult:
    application: DesktopApplication
    score: float


class SearchEngine:
    """Small in-memory ranked search index for installed desktop applications."""

    FIELD_WEIGHTS = (
        ("name", 1.00),
        ("generic_name", 0.86),
        ("keywords", 0.78),
        ("categories", 0.62),
        ("comment", 0.56),
        ("exec_line", 0.35),
    )

    def __init__(self, applications: Iterable[DesktopApplication] = ()):
        self.set_applications(applications)

    def set_applications(
        self,
        applications: Iterable[DesktopApplication],
    ) -> None:
        self._applications = tuple(applications)
        self._indexed: list[tuple[DesktopApplication, dict[str, tuple[str, ...]]]] = []
        for app in self._applications:
            fields = {
                "name": (normalize(app.name),),
                "generic_name": (normalize(app.generic_name),),
                "keywords": tuple(normalize(item) for item in app.keywords),
                "categories": tuple(normalize(item) for item in app.categories),
                "comment": (normalize(app.comment),),
                "exec_line": (normalize(app.exec_line),),
            }
            self._indexed.append((app, fields))

    def search(self, query: str, limit: int = 12) -> list[SearchResult]:
        normalized_query = normalize(query)
        if not normalized_query or limit <= 0:
            return []

        terms = normalized_query.split()
        ranked: list[SearchResult] = []

        for app, fields in self._indexed:
            total = 0.0
            matched = True

            for term in terms:
                best = 0.0
                for field, weight in self.FIELD_WEIGHTS:
                    for candidate in fields[field]:
                        best = max(
                            best,
                            _field_score(term, candidate) * weight,
                        )

                if best <= 0:
                    matched = False
                    break

                total += best

            if matched:
                ranked.append(SearchResult(app, total / len(terms)))

        ranked.sort(
            key=lambda result: (
                -result.score,
                result.application.name.casefold(),
                result.application.desktop_id,
            )
        )
        return ranked[:limit]
