from __future__ import annotations

import logging
import os
import unicodedata
from typing import Any, Dict, List, Optional

import yaml

from .base import CommandBase

_PROJECT_ROOT = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
)
_DEFAULT_CONFIG_PATH = os.path.join(_PROJECT_ROOT, "triggers_config.yaml")


def _load_triggers(path: str) -> List[Dict[str, Any]]:
    """Load voice triggers from a YAML file."""
    if not os.path.exists(path):
        return []

    try:
        with open(path, encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        triggers = data.get("triggers", [])
        if not isinstance(triggers, list):
            logging.warning(f"[VoiceTrigger] Invalid triggers config at {path}")
            return []
        return triggers
    except Exception:
        logging.exception(f"[VoiceTrigger] Could not load {path}")
        return []


def _normalize_for_trigger(text: str) -> str:
    """Lowercase + strip accents + collapse whitespace, for tolerant matching."""
    t = text.lower().strip().rstrip(".?!,¿¡")
    t = "".join(
        c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn"
    )
    return t


class VoiceTriggerCommand(CommandBase):
    """Hard-coded voice triggers that bypass the LLM and play a specific song."""

    name = "voice_trigger"
    priority = 100

    def __init__(self, config_path: Optional[str] = None) -> None:
        self._config_path = config_path or _DEFAULT_CONFIG_PATH
        self._triggers = _load_triggers(self._config_path)
        self._normalized_text = ""
        self._matched_trigger: Optional[Dict[str, Any]] = None

    def match(self, text: str) -> bool:
        self._normalized_text = _normalize_for_trigger(text)
        self._matched_trigger = None
        logging.info(f"[VoiceTrigger] Evaluando: '{self._normalized_text}'")

        for trigger in self._triggers:
            required = trigger.get("required_words", [])
            groups = [g if isinstance(g, (list, tuple)) else [g] for g in required]
            matched_per_group = [
                next((w for w in group if w in self._normalized_text), None)
                for group in groups
            ]
            if all(matched_per_group):
                logging.info(
                    f"[VoiceTrigger] '{trigger.get('name')}' matched — "
                    f"hits {matched_per_group} in '{self._normalized_text}'"
                )
                self._matched_trigger = trigger
                return True
        return False

    def execute(self, ctx: Any) -> bool:
        trigger = self._matched_trigger
        if trigger is None:
            return False

        query = trigger.get("music_query", "")
        name = trigger.get("name", "unknown")
        tts = getattr(ctx, "tts", None)
        music = getattr(ctx, "music", None)

        if music is None or not music.available():
            if tts is not None:
                tts.speak("No tengo el reproductor de música disponible.")
                tts.queue.join()
            return True

        announce = trigger.get("announce")
        if announce:
            tts.speak(announce)
            tts.queue.join()
        else:
            tts.speak(f"Buscando {query}.")
            tts.queue.join()

        logging.info(f"[VoiceTrigger] Llamando music.play('{query}')")
        title = music.play(query)
        if title:
            logging.info(f"[VoiceTrigger] '{name}' sonando: {title}")
        else:
            logging.warning(f"[VoiceTrigger] '{name}' — music.play devolvió None/vacío")
            if tts is not None:
                tts.speak("No he podido encontrarla.")
                tts.queue.join()
        return True
