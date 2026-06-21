from __future__ import annotations

import logging
import sys
from typing import Any

from .base import CommandBase

_EXIT_COMMANDS = ["exit", "goodbye", "salir", "adiós", "adios"]


class ExitCommand(CommandBase):
    """Detects exit/goodbye commands and terminates the process."""

    name = "exit"
    priority = 90

    def __init__(self) -> None:
        self._matched = False

    def match(self, text: str) -> bool:
        lowered = text.lower()
        self._matched = any(cmd in lowered for cmd in _EXIT_COMMANDS)
        if self._matched:
            logging.debug("Exit command detected")
        return self._matched

    def execute(self, ctx: Any) -> bool:
        if not self._matched:
            return False

        tts = getattr(ctx, "tts", None)
        if tts is not None:
            tts.speak("Adiós.")
            tts.queue.join()
        logging.info("[ExitCommand] Terminating assistant")
        sys.exit(0)
        return True  # unreachable, but keeps the return type consistent
