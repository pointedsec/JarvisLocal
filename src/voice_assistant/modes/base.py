from __future__ import annotations

import unicodedata
from abc import ABC
from typing import List


def _normalize_text(text: str) -> str:
    """Lowercase, strip outer punctuation/whitespace, and fold accents."""
    t = text.lower().strip().strip(".?!,¿¡")
    t = "".join(
        c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn"
    )
    return t


class ModeBase(ABC):
    """Abstract base class for a voice-assistant mode.

    Subclasses define a ``name``, the phrases that activate the mode, and an
    optional ``style_instruction`` used by the default prompt augmentation.
    """

    name: str = ""
    activate_phrases: List[str] = []
    deactivate_phrases: List[str] = []
    style_instruction: str = ""

    def matches_activation(self, text: str) -> bool:
        """Return ``True`` if *text* contains any activate phrase."""
        normalized = _normalize_text(text)
        return any(
            _normalize_text(phrase) in normalized for phrase in self.activate_phrases
        )

    def augment_prompt(self, system_prompt: str, user_text: str) -> str:
        """Return *system_prompt* wrapped with the mode's style instruction.

        If no style instruction is configured the original prompt is returned.
        """
        instruction = self.style_instruction.strip()
        if not instruction:
            return system_prompt
        return f"{instruction}\n\n{system_prompt}\n\n{instruction}"
