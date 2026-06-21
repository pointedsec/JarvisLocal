from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

try:
    import yaml
except ImportError:  # pragma: no cover - PyYAML may not be installed
    yaml = None

logger = logging.getLogger(__name__)

DEFAULT_CONFIG_PATH = Path(__file__).resolve().parents[3] / "modes_config.yaml"


@dataclass
class ModeConfig:
    """Simple configuration object for a single mode."""

    name: str
    activate_phrases: List[str]
    prompt_augment: str = ""
    deactivate_phrases: List[str] = field(default_factory=list)


class ModeRegistry:
    """Loads mode definitions from ``modes_config.yaml`` at project root."""

    def __init__(self, config_path: Path | str | None = None) -> None:
        self.config_path: Path = Path(
            config_path if config_path is not None else DEFAULT_CONFIG_PATH
        )

    def load_modes(self) -> List[ModeConfig]:
        """Parse the YAML config and return a list of ``ModeConfig`` objects."""
        if not self.config_path.exists():
            logger.warning("Modes config not found at %s", self.config_path)
            return []

        if yaml is None:
            logger.warning("PyYAML is not installed; cannot load modes config")
            return []

        raw_data: Optional[object] = yaml.safe_load(
            self.config_path.read_text(encoding="utf-8")
        )
        data = raw_data or {}
        modes: List[ModeConfig] = []
        for entry in data.get("modes", []) or []:
            if not isinstance(entry, dict):
                logger.warning("Skipping invalid mode entry: %r", entry)
                continue
            modes.append(
                ModeConfig(
                    name=str(entry.get("name", "")),
                    activate_phrases=list(entry.get("activate_phrases", [])),
                    prompt_augment=str(entry.get("prompt_augment", "")),
                    deactivate_phrases=list(entry.get("deactivate_phrases", [])),
                )
            )
        return modes
