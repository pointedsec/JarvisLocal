from __future__ import annotations

import logging
import re
from typing import Any, Dict, Optional

from .base import CommandBase

MUSIC_PLAY_VERBS = r"(?:pon|ponme|ponte|reproduce|reproduceme|reprodúceme|escucha|escuchar|quiero\s+escuchar|quiero\s+oir|quiero\s+oír|dale\s+a|toca|tocame|tócame|busca|suena|sonar|cántame|cantame|canta)"
MUSIC_PLAY_FILLER = r"(?:la\s+canci[oó]n\s+|la\s+m[uú]sica\s+|el\s+tema\s+|m[uú]sica\s+de\s+|algo\s+de\s+|tema\s+de\s+)?"
MUSIC_PLAY_PATTERNS = [
    rf"^(?:por\s+favor\s+)?{MUSIC_PLAY_VERBS}\s+{MUSIC_PLAY_FILLER}(.+)",
]
MUSIC_STOP_PATTERNS = [
    r"\b(?:para|pausa|deten|detén|detente|c[aá]llate|silencio|stop|apaga|quita|cierra|corta)\s+(?:la\s+|el\s+)?(?:m[uú]sica|canci[oó]n|tema|reproducci[oó]n)\b",
    r"^(?:para|pausa|stop|c[aá]llate|silencio|basta)\.?$",
]


class MusicCommand(CommandBase):
    """Detects and executes music play/stop commands."""

    name = "music"
    priority = 40

    def __init__(self) -> None:
        self._pending: Optional[Dict[str, Any]] = None

    def match(self, text: str) -> bool:
        self._pending = None
        t = text.lower().strip().rstrip(".?!,¿¡")
        logging.info(f"[MusicCommand] Evaluando: '{t}'")

        for pat in MUSIC_STOP_PATTERNS:
            if re.search(pat, t, flags=re.IGNORECASE):
                self._pending = {"action": "stop"}
                return True

        for pat in MUSIC_PLAY_PATTERNS:
            m = re.match(pat, t, flags=re.IGNORECASE)
            if m:
                query = m.group(m.lastindex).strip()
                self._pending = {"action": "play", "query": query}
                return bool(query)

        return False

    def execute(self, ctx: Any) -> bool:
        pending = self._pending
        if pending is None:
            return False

        tts = getattr(ctx, "tts", None)
        music = getattr(ctx, "music", None)

        if pending["action"] == "stop":
            if music is not None and music.stop():
                logging.info("Música detenida por comando de voz.")
                if tts is not None:
                    tts.speak("Hecho.")
            else:
                if tts is not None:
                    tts.speak("No había nada sonando.")
            if tts is not None:
                tts.queue.join()
            return True

        # Play
        query = pending["query"]
        if music is None or not music.available():
            if tts is not None:
                tts.speak("No tengo el reproductor de música disponible.")
                tts.queue.join()
            return True

        logging.info(f"Comando música: '{query}'")
        if tts is not None:
            tts.speak(f"Buscando {query}.")
            tts.queue.join()
        title = music.play(query)
        if title:
            logging.info(f"Sonando: {title}")
        else:
            if tts is not None:
                tts.speak("No he podido encontrarla.")
                tts.queue.join()
        return True
