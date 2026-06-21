from __future__ import annotations

import logging
import re
import unicodedata
from typing import Iterable, List, Optional, Set


def _normalize(text: str) -> str:
    """Lowercase, strip accents, and remove surrounding punctuation."""
    text = text.lower().strip().strip(".?!,¿¡")
    return "".join(
        c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn"
    )


def _levenshtein(a: str, b: str) -> int:
    """Classic iterative Levenshtein distance (O(len(a)*len(b)))."""
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)

    previous = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        current = [i]
        for j, cb in enumerate(b, 1):
            insertions = previous[j] + 1
            deletions = current[j - 1] + 1
            substitutions = previous[j - 1] + (0 if ca == cb else 1)
            current.append(min(insertions, deletions, substitutions))
        previous = current
    return previous[-1]


class FuzzyEntityCorrector:
    """Corrects common Whisper mistranscriptions against a known entity list.

    Example: "vistor" -> "Victor", "comendante" -> "comandante".
    """

    def __init__(
        self,
        entities: Iterable[str],
        max_distance: int = 2,
        min_word_length: int = 3,
        distance_ratio: float = 0.34,
    ) -> None:
        """Initialize the corrector.

        Args:
            entities: Known entities (names, commands, magic words). Multi-word
                entities are split into individual words as well as kept whole.
            max_distance: Hard cap on Levenshtein distance.
            min_word_length: Words shorter than this are never corrected.
            distance_ratio: Alternative cap as a fraction of the word length.
        """
        self.max_distance = max_distance
        self.min_word_length = min_word_length
        self.distance_ratio = distance_ratio

        self._word_entities: Set[str] = set()
        self._word_canonical: dict[str, str] = {}
        self._phrase_entities: Set[str] = set()
        self._phrase_canonical: dict[str, str] = {}

        for entity in entities:
            normalized = _normalize(entity)
            if not normalized:
                continue

            # Whole-entity (phrase) lookup.
            if " " in normalized and normalized not in self._phrase_entities:
                self._phrase_entities.add(normalized)
                self._phrase_canonical[normalized] = entity

            # Per-word lookup.
            for word in normalized.split():
                if word and word not in self._word_entities:
                    self._word_entities.add(word)
                    self._word_canonical[word] = _capitalize_like(word, entity)

    def _allowed_distance(self, word: str) -> int:
        return min(self.max_distance, max(1, int(len(word) * self.distance_ratio)))

    def _find_word_correction(self, word: str) -> Optional[str]:
        """Return a corrected entity word or None if no good match."""
        normalized = _normalize(word)
        if len(normalized) < self.min_word_length:
            return None

        # Exact match -> canonical form (fixes casing/accent).
        if normalized in self._word_entities:
            return self._word_canonical[normalized]

        allowed = self._allowed_distance(normalized)
        best_entity: Optional[str] = None
        best_distance = allowed + 1

        for entity in self._word_entities:
            distance = _levenshtein(normalized, entity)
            if distance < best_distance:
                best_distance = distance
                best_entity = entity

        if best_entity is None:
            return None

        logging.debug(
            f"[TextCorrection] '{word}' -> '{self._word_canonical[best_entity]}' "
            f"(distance {best_distance})"
        )
        return self._word_canonical[best_entity]

    def correct(self, text: str) -> str:
        """Apply fuzzy correction to each word in *text*."""
        if not (self._word_entities or self._phrase_entities) or not text:
            return text

        # Split preserving whitespace.
        tokens = re.split(r"(\s+)", text)
        word_positions = [i for i, t in enumerate(tokens) if t.strip()]
        if not word_positions:
            return text

        # Optional: exact multi-word phrase replacement (longest first).
        if self._phrase_entities:
            max_words = max(len(p.split()) for p in self._phrase_entities)
            corrections: List[tuple[int, int, str]] = []
            words = [tokens[i] for i in word_positions]
            for start in range(len(words)):
                for length in range(min(max_words, len(words) - start), 0, -1):
                    phrase = " ".join(
                        _normalize(w) for w in words[start : start + length]
                    )
                    if phrase in self._phrase_entities:
                        corrections.append(
                            (start, start + length, self._phrase_canonical[phrase])
                        )
                        break

            # Apply non-overlapping phrase corrections right-to-left.
            corrections.sort(key=lambda c: c[0], reverse=True)
            seen = set()
            for start, end, replacement in corrections:
                if any(i in seen for i in range(start, end)):
                    continue
                for i in range(start, end):
                    seen.add(i)
                start_token = word_positions[start]
                tokens[start_token] = replacement
                for idx in word_positions[start + 1 : end]:
                    tokens[idx] = ""

            # Recompute word positions after phrase replacements.
            word_positions = [i for i, t in enumerate(tokens) if t.strip()]

        # Per-word fuzzy correction.
        for idx in word_positions:
            word = tokens[idx]
            correction = self._find_word_correction(word)
            if correction is not None:
                tokens[idx] = correction

        return "".join(tokens)


def _capitalize_like(word: str, entity: str) -> str:
    """Return *word* with the casing style of the first occurrence in *entity*."""
    normalized_word = _normalize(word)
    for raw in entity.split():
        if _normalize(raw) == normalized_word:
            return raw
    return word.capitalize()
