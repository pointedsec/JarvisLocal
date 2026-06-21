from __future__ import annotations

import logging
import re
from typing import Any

from .base import CommandBase

WEATHER_PATTERNS = [
    r"\bqu[eé]\s+tiempo\b",
    r"\bc[oó]mo\s+est[aá]\s+el\s+tiempo\b",
    r"\bc[oó]mo\s+est[aá]\s+(?:la\s+)?temperatura\b",
    r"\bcu[aá]ntos\s+grados\b",
    r"\bqu[eé]\s+temperatura\b",
    r"\bva\s+a\s+llover\b",
    r"\best[aá]\s+lloviendo\b",
    r"^(?:el\s+)?tiempo\.?\??$",
    r"^temperatura\.?\??$",
]


class WeatherCommand(CommandBase):
    """Fetches and speaks current weather."""

    name = "weather"
    priority = 20

    def __init__(self) -> None:
        self._matched = False

    def match(self, text: str) -> bool:
        self._matched = False
        t = text.lower().strip().rstrip(".?!,¿¡")
        for pat in WEATHER_PATTERNS:
            if re.search(pat, t, flags=re.IGNORECASE):
                self._matched = True
                return True
        return False

    def execute(self, ctx: Any) -> bool:
        if not self._matched:
            return False

        weather = getattr(ctx, "weather", None)
        tts = getattr(ctx, "tts", None)
        if weather is None:
            return False

        logging.info("[WeatherCommand] Consultando el tiempo...")
        data = weather.get_current()
        if data is None:
            if tts is not None:
                tts.speak(
                    "No he podido obtener el tiempo. Sin conexión o Open-Meteo caído."
                )
        else:
            if tts is not None:
                tts.speak(weather.format_response(data))
        if tts is not None:
            tts.queue.join()
        return True
