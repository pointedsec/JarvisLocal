from __future__ import annotations

import logging
import re
import threading
import time
from typing import Any, Dict, Optional

from .. import timer_store
from .base import CommandBase

TIMER_PATTERNS = [
    r"^(?:pon|ponme|crea|activa|lanza)?\s*(?:un\s+)?temporizador\s+(?:de\s+)?(.+)",
    r"^av[ií]same\s+(?:en|dentro\s+de)\s+(.+)",
    r"^(?:en|dentro\s+de)\s+(\d+\s+(?:hora|horas|minuto|minutos|segundo|segundos))\s+av[ií]same",
]

TIMER_CANCEL_PATTERNS = [
    r"^(?:cancela|cancelar|para|parar|det[eé]n|detener|quita|quitar|borra|borrar|elimina|eliminar|anula|anular|olv[ií]date\s+del?)\s+(?:el\s+|los\s+|todos\s+los\s+|mi\s+)?temporizador(?:es)?\b",
    r"^temporizador(?:es)?\s+(?:cancela(?:do|dos)?|fuera|stop)\b",
]


def _parse_timer_duration(text: str) -> Optional[int]:
    """Parses a time expression and returns total seconds, or None if unparseable."""
    text = text.lower().strip().rstrip(".?!,¿¡")
    total = 0
    found = False

    patterns = [
        (r"(\d+)\s*hora(?:s)?", 3600),
        (r"media\s+hora", 1800),
        (r"cuarto\s+de\s+hora", 900),
        (r"(\d+)\s*minuto(?:s)?", 60),
        (r"medio\s+minuto", 30),
        (r"(\d+)\s*segundo(?:s)?", 1),
    ]

    for pattern, multiplier in patterns:
        m = re.search(pattern, text)
        if m:
            found = True
            value = int(m.group(1)) if m.lastindex else 1
            total += value * multiplier

    return total if found and total > 0 else None


def _format_label(seconds: int) -> str:
    if seconds >= 3600 and seconds % 3600 == 0:
        count = seconds // 3600
        return f"{count} hora{'s' if count != 1 else ''}"
    if seconds >= 60 and seconds % 60 == 0:
        count = seconds // 60
        return f"{count} minuto{'s' if count != 1 else ''}"
    return f"{seconds} segundo{'s' if seconds != 1 else ''}"


class TimerCommand(CommandBase):
    """Sets or cancels voice timers."""

    name = "timer"
    priority = 50

    def __init__(self) -> None:
        self._pending: Optional[Dict[str, Any]] = None

    def match(self, text: str) -> bool:
        self._pending = None
        t = text.lower().strip().rstrip(".?!,¿¡")

        for pat in TIMER_CANCEL_PATTERNS:
            if re.match(pat, t, flags=re.IGNORECASE):
                self._pending = {"action": "cancel"}
                return True

        for pat in TIMER_PATTERNS:
            m = re.match(pat, t, flags=re.IGNORECASE)
            if m:
                duration_text = m.group(1).strip()
                seconds = _parse_timer_duration(duration_text)
                self._pending = {
                    "action": "create",
                    "seconds": seconds,
                    "duration_text": duration_text,
                }
                return True

        return False

    def execute(self, ctx: Any) -> bool:
        pending = self._pending
        if pending is None:
            return False

        tts = getattr(ctx, "tts", None)

        if pending["action"] == "cancel":
            return self._execute_cancel(ctx, tts)

        return self._execute_create(ctx, tts, pending)

    def _execute_cancel(self, ctx: Any, tts: Any) -> bool:
        timers_lock = getattr(ctx, "timers_lock", None)
        active_timers = getattr(ctx, "active_timers", None)
        if timers_lock is None or active_timers is None:
            return False

        with timers_lock:
            not_fired = [t for t in active_timers if not t["event"].is_set()]
            if not not_fired:
                if tts is not None:
                    tts.speak(
                        "No hay ningún temporizador activo. Tranquilidad absoluta."
                    )
                    tts.queue.join()
                return True

            count = len(not_fired)
            for timer in not_fired:
                timer["event"].set()
            active_timers.clear()
            timer_store.clear()

        if count == 1:
            msg = "Temporizador cancelado. Como si nunca hubiera existido."
        else:
            msg = f"Cancelados {count} temporizadores. Vaya lío llevabas."
        if tts is not None:
            tts.speak(msg)
            tts.queue.join()
        logging.info(f"[Timer] Cancelados {count} temporizadores")
        return True

    def _execute_create(self, ctx: Any, tts: Any, pending: Dict[str, Any]) -> bool:
        seconds = pending["seconds"]
        if seconds is None:
            if tts is not None:
                tts.speak(
                    "No he entendido el tiempo. "
                    "Dime algo como: temporizador de cinco minutos."
                )
                tts.queue.join()
            return True

        label = _format_label(seconds)
        if tts is not None:
            tts.speak(
                f"Temporizador de {label}. No se me olvidará, aunque me gustaría."
            )
            tts.queue.join()
        logging.info(f"[Timer] Iniciado: {seconds}s")

        fire_at = time.time() + seconds
        cancel_event = threading.Event()

        def _fire(secs: int, lbl: str, assistant: Any, ev: threading.Event) -> None:
            was_cancelled = ev.wait(timeout=secs)
            if was_cancelled:
                logging.info(f"[Timer] {lbl} cancelado antes de disparar")
                return
            logging.info(f"[Timer] Disparado tras {secs}s")
            assistant_tts = getattr(assistant, "tts", None)
            if assistant_tts is not None:
                assistant_tts.speak(f"Han pasado {lbl}. Ya puede dejar de ignorarme.")
                assistant_tts.queue.join()
            active = getattr(assistant, "active_timers", None)
            lock = getattr(assistant, "timers_lock", None)
            if active is not None and lock is not None:
                with lock:
                    active[:] = [x for x in active if x["event"] is not ev]
                    timer_store.save(active)

        t_thread = threading.Thread(
            target=_fire,
            args=(seconds, label, ctx, cancel_event),
            daemon=True,
        )

        timers_lock = getattr(ctx, "timers_lock", None)
        active_timers = getattr(ctx, "active_timers", None)
        if active_timers is not None and timers_lock is not None:
            with timers_lock:
                active_timers.append(
                    {
                        "event": cancel_event,
                        "label": label,
                        "thread": t_thread,
                        "fire_at": fire_at,
                    }
                )
                timer_store.save(active_timers)

        t_thread.start()
        return True
