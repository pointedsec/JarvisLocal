from __future__ import annotations

import logging
import threading
import time
from typing import Any

import numpy as np


class WakeWordLoop:
    """Listens for the configured wake word while handling echo suppression."""

    def __init__(
        self,
        args: Any,
        audio: Any,
        oww_model: Any,
        wakeword_key: str,
        tts: Any,
        music: Any,
        interrupt_event: threading.Event,
    ) -> None:
        self.args = args
        self.audio = audio
        self.oww_model = oww_model
        self.wakeword_key = wakeword_key
        self.tts = tts
        self.music = music
        self.interrupt_event = interrupt_event

        self.last_wakeword_time = 0.0
        self.wakeword_cooldown = getattr(args, "wakeword_cooldown", 1.0)
        self.consecutive_detection_count = 0
        self.required_consecutive = 2

        self.score_history: list[float] = []
        self.weighted_scores: list[float] = []

        self._suppression_end_time = 0.0

    def _is_suppressed(self) -> bool:
        """Return True when we should ignore audio (TTS active or echo cooldown)."""
        if not getattr(self.args, "echo_suppression", True):
            return False

        now = time.time()

        # Suppress while Jarvis is speaking.
        if self.tts is not None and self.tts.is_speaking:
            self._suppression_end_time = now + (
                getattr(self.args, "echo_cooldown_ms", 500) / 1000.0
            )
            return True

        # Keep suppressing during the trailing echo cooldown.
        if now < self._suppression_end_time:
            return True

        return False

    def _effective_threshold(self) -> float:
        """Raise the threshold while music is playing to avoid false triggers."""
        base = self.args.wakeword_threshold
        if self.music is not None and self.music.is_playing():
            return getattr(self.args, "music_wakeword_threshold", base)
        return base

    def reset(self) -> None:
        """Reset internal state when entering wakeword mode."""
        self.oww_model.reset()
        self.score_history.clear()
        self.weighted_scores.clear()
        self.consecutive_detection_count = 0
        self._suppression_end_time = 0.0

    def wait(self) -> bool:
        """Block until the wake word is detected. Returns False on interruption."""
        self.reset()
        logging.info(
            f"Esperando wakeword '{self.args.wakeword}' "
            f"(threshold={self.args.wakeword_threshold:.2f})..."
        )

        while not self.interrupt_event.is_set():
            chunk = self.audio.get_chunk()
            if not chunk:
                time.sleep(0.001)
                continue

            # Echo suppression: discard audio while we are producing sound.
            if self._is_suppressed():
                continue

            int16_audio = np.frombuffer(chunk, dtype=np.int16)
            prediction = self.oww_model.predict(int16_audio)
            score = prediction.get(self.wakeword_key, 0.0)

            self.score_history.append(score)
            if len(self.score_history) > 100:
                self.score_history.pop(0)

            self.weighted_scores.append(score)
            if len(self.weighted_scores) > 5:
                self.weighted_scores.pop(0)
            avg_score = sum(self.weighted_scores) / len(self.weighted_scores)

            threshold = self._effective_threshold()
            current_time = time.time()

            if score > threshold:
                if current_time - self.last_wakeword_time > self.wakeword_cooldown:
                    self.consecutive_detection_count += 1
                    logging.debug(
                        f"Wakeword candidate (score: {score:.2f}, avg: {avg_score:.2f}, "
                        f"consecutive: {self.consecutive_detection_count}/{self.required_consecutive})"
                    )

                    if (
                        self.consecutive_detection_count >= self.required_consecutive
                        and avg_score > threshold * 0.85
                    ):
                        recent_scores = [f"{s:.2f}" for s in self.score_history[-10:]]
                        logging.info(
                            f"Wakeword detected! (score: {score:.2f}, avg: {avg_score:.2f}, "
                            f"recent: {', '.join(recent_scores)})"
                        )

                        self.last_wakeword_time = current_time
                        self.consecutive_detection_count = 0
                        self.weighted_scores.clear()
                        self.oww_model.reset()
                        return True
                else:
                    time_since_wake = current_time - self.last_wakeword_time
                    logging.debug(
                        f"Wakeword in cooldown (score: {score:.2f}, "
                        f"since last: {time_since_wake:.2f}s)"
                    )
            else:
                if self.consecutive_detection_count > 0:
                    logging.debug(f"Wakeword sequence broken (score: {score:.2f})")
                    self.consecutive_detection_count = 0

        return False
