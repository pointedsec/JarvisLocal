from __future__ import annotations

from typing import List, Optional

from .base import ModeBase, _normalize_text
from .registry import ModeConfig, ModeRegistry


class _ConfiguredMode(ModeBase):
    """Concrete mode created from a ``ModeConfig`` entry."""

    def __init__(self, config: ModeConfig) -> None:
        self.name = config.name
        self.activate_phrases = config.activate_phrases
        self.deactivate_phrases = config.deactivate_phrases
        self._prompt_augment = config.prompt_augment

    def augment_prompt(self, system_prompt: str, user_text: str) -> str:
        if not self._prompt_augment:
            return system_prompt
        return f"{self._prompt_augment}\n\n{system_prompt}\n\n{self._prompt_augment}"


class ModeManager:
    """Detects and applies one-shot prompt augmentations from registered modes."""

    def __init__(self, registry: ModeRegistry) -> None:
        self.registry = registry
        self._modes = self._build_modes(registry.load_modes())
        self.active_mode: Optional[ModeConfig] = None

    def _build_modes(self, configs: List[ModeConfig]) -> List[_ConfiguredMode]:
        return [_ConfiguredMode(config) for config in configs]

    def normalize_text(self, text: str) -> str:
        """Case-insensitive, accent-folded text normalization for matching."""
        return _normalize_text(text)

    def detect_and_activate(self, text: str) -> bool:
        """Activate the first mode whose activate phrase is found in *text*."""
        for mode in self._modes:
            if mode.matches_activation(text):
                self.active_mode = ModeConfig(
                    name=mode.name,
                    activate_phrases=mode.activate_phrases,
                    prompt_augment=mode._prompt_augment,
                    deactivate_phrases=mode.deactivate_phrases,
                )
                return True
        return False

    def apply_and_clear(self, system_prompt: str, user_text: str) -> str:
        """Apply the active mode's augmentation and clear it (one-shot)."""
        if self.active_mode is None:
            return system_prompt

        mode = _ConfiguredMode(self.active_mode)
        augmented = mode.augment_prompt(system_prompt, user_text)
        self.active_mode = None
        return augmented
