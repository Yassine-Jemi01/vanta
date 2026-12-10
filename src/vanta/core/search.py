from __future__ import annotations

import unicodedata
from collections.abc import Iterable, Mapping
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


def _damerau_levenshtein(left: str, right: str, maximum: int) -> int | None:
    """Return edit distance, including adjacent transpositions, within a small bound."""
    if abs(len(left) - len(right)) > maximum:
        return None
    if left == right:
        return 0

    rows = len(left) + 1
    columns = len(right) + 1
    distances = [[0] * columns for _ in range(rows)]

    for row in range(rows):
        distances[row][0] = row
    for column in range(columns):
        distances[0][column] = column

    for row in range(1, rows):
        for column in range(1, columns):
            cost = 0 if left[row - 1] == right[column - 1] else 1
            distances[row][column] = min(
                distances[row - 1][column] + 1,
                distances[row][column - 1] + 1,
                distances[row - 1][column - 1] + cost,
            )
            if (
                row > 1
                and column > 1
                and left[row - 1] == right[column - 2]
                and left[row - 2] == right[column - 1]
            ):
                distances[row][column] = min(
                    distances[row][column],
                    distances[row - 2][column - 2] + 1,
                )

    distance = distances[-1][-1]
    return distance if distance <= maximum else None


def _typo_score(query: str, candidate: str) -> float:
    if len(query) < 3:
        return 0.0

    maximum = 1 if len(query) <= 5 else 2 if len(query) <= 10 else 3
    best = 0.0
    for word in candidate.split():
        distance = _damerau_levenshtein(query, word, maximum)
        if distance is None:
            continue
        length_difference = abs(len(query) - len(word))
        score = 620.0 - distance * 110.0 - length_difference * 7.0
        if word.startswith(query[:1]):
            score += 12.0
        best = max(best, score)
    return best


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

    typo = _typo_score(query, candidate)
    if typo:
        return typo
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

    def search(
        self,
        query: str,
        limit: int = 12,
        *,
        boosts: Mapping[str, float] | None = None,
    ) -> list[SearchResult]:
        normalized_query = normalize(query)
        if not normalized_query or limit <= 0:
            return []

        terms = normalized_query.split()
        ranked: list[SearchResult] = []
        ranking_boosts = boosts or {}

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
                score = total / len(terms)
                score += max(0.0, ranking_boosts.get(app.desktop_id, 0.0))
                ranked.append(SearchResult(app, score))

        ranked.sort(
            key=lambda result: (
                -result.score,
                result.application.name.casefold(),
                result.application.desktop_id,
            )
        )
        return ranked[:limit]
