from __future__ import annotations

import logging
from typing import Any

from .base import CommandBase

_RESET_COMMANDS = [
    "new chat",
    "reset chat",
    "nuevo chat",
    "reiniciar chat",
    "borrar historial",
]


class ChatResetCommand(CommandBase):
    """Resets the LLM conversation history."""

    name = "chat_reset"
    priority = 80

    def __init__(self) -> None:
        self._matched = False

    def match(self, text: str) -> bool:
        lowered = text.lower()
        self._matched = any(cmd in lowered for cmd in _RESET_COMMANDS)
        if self._matched:
            logging.debug("Chat reset command detected")
        return self._matched

    def execute(self, ctx: Any) -> bool:
        if not self._matched:
            return False

        llm = getattr(ctx, "llm", None)
        tts = getattr(ctx, "tts", None)
        if llm is not None:
            llm.reset_history()
        if tts is not None:
            tts.speak("Historial borrado.")
            tts.queue.join()
        return True
