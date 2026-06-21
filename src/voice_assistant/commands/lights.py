from __future__ import annotations

import logging
import re
from typing import Any, Optional

from .base import CommandBase

LIGHT_ON_PATTERNS = [
    r"\b(?:enciende|encender|prende|prender|pon|conecta|activa)\b.{0,20}\bluc(?:es|e)?\b",
    r"\bluc(?:es|e)?\b.{0,15}\b(?:on|encendida|encendidas|encendido)\b",
    r"^(?:luz|luces)\s+on\.?$",
]
LIGHT_OFF_PATTERNS = [
    r"\b(?:apaga|apagar|quita|quitar|desconecta|desconectar|corta|cortar)\b.{0,20}\bluc(?:es|e)?\b",
    r"\bluc(?:es|e)?\b.{0,15}\b(?:off|apagada|apagadas|apagado)\b",
    r"^(?:luz|luces)\s+off\.?$",
]
LIGHT_TOGGLE_PATTERNS = [
    r"\b(?:cambia|toggle|cambia)\b.{0,15}\bluc(?:es|e)?\b",
]
LIGHT_STATUS_PATTERNS = [
    r"\b(?:estado|c[oó]mo\s+est[aá]|est[aá])\b.{0,20}\bluc(?:es|e)?\b",
    r"\bluc(?:es|e)?\b.{0,15}\b(?:encendida|apagada|estado)\b",
    r"^(?:luz|luces)\s+(?:estado|status)\??$",
]


class LightsCommand(CommandBase):
    """Controls Shelly lights."""

    name = "lights"
    priority = 30

    def __init__(self) -> None:
        self._action: Optional[str] = None

    def match(self, text: str) -> bool:
        self._action = None
        t = text.lower().strip().rstrip(".?!,¿¡")

        for pat in LIGHT_ON_PATTERNS:
            if re.search(pat, t, flags=re.IGNORECASE):
                self._action = "on"
                return True
        for pat in LIGHT_OFF_PATTERNS:
            if re.search(pat, t, flags=re.IGNORECASE):
                self._action = "off"
                return True
        for pat in LIGHT_TOGGLE_PATTERNS:
            if re.search(pat, t, flags=re.IGNORECASE):
                self._action = "toggle"
                return True
        for pat in LIGHT_STATUS_PATTERNS:
            if re.search(pat, t, flags=re.IGNORECASE):
                self._action = "status"
                return True
        return False

    def execute(self, ctx: Any) -> bool:
        action = self._action
        if action is None:
            return False

        shelly = getattr(ctx, "shelly", None)
        tts = getattr(ctx, "tts", None)
        if shelly is None or not shelly.available():
            return False

        logging.info(f"[LightCommand] Comando {action} detectado")

        if action == "on":
            ok = shelly.turn_on()
            msg = "Luz encendida." if ok else "No he podido contactar con el Shelly."
        elif action == "off":
            ok = shelly.turn_off()
            msg = "Luz apagada." if ok else "No he podido contactar con el Shelly."
        elif action == "toggle":
            ok = shelly.toggle()
            msg = "Hecho." if ok else "No he podido contactar con el Shelly."
        else:  # status
            status = shelly.get_status()
            if status is None:
                msg = "No he podido contactar con el Shelly."
            elif status:
                msg = "La luz está encendida."
            else:
                msg = "La luz está apagada."

        if tts is not None:
            tts.speak(msg)
            tts.queue.join()
        return True
