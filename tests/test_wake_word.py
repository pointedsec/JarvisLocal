import threading
import time
import unittest
from unittest.mock import MagicMock, patch

import numpy as np

from voice_assistant.wake_word import WakeWordLoop


class TestWakeWordLoop(unittest.TestCase):
    def _make_args(self, **overrides):
        defaults = {
            "wakeword": "hey jarvis",
            "wakeword_threshold": 0.40,
            "wakeword_cooldown": 1.0,
            "echo_suppression": True,
            "echo_cooldown_ms": 500,
            "music_wakeword_threshold": 0.65,
        }
        defaults.update(overrides)
        return MagicMock(**defaults)

    def _make_loop(self, args=None, tts_speaking=False, music_playing=False):
        args = args or self._make_args()
        audio = MagicMock()
        audio.get_chunk.return_value = np.zeros(480, dtype=np.int16).tobytes()

        oww_model = MagicMock()
        oww_model.predict.return_value = {"jarvis": 0.0}

        tts = MagicMock()
        tts.is_speaking = tts_speaking

        music = MagicMock()
        music.is_playing.return_value = music_playing

        interrupt = threading.Event()

        loop = WakeWordLoop(
            args=args,
            audio=audio,
            oww_model=oww_model,
            wakeword_key="jarvis",
            tts=tts,
            music=music,
            interrupt_event=interrupt,
        )
        return loop, audio, oww_model, tts, music, interrupt

    def test_suppressed_while_tts_speaking(self):
        loop, audio, oww_model, tts, music, interrupt = self._make_loop(
            tts_speaking=True
        )
        self.assertTrue(loop._is_suppressed())
        oww_model.predict.assert_not_called()

    def test_not_suppressed_when_disabled(self):
        args = self._make_args(echo_suppression=False)
        loop, audio, oww_model, tts, music, interrupt = self._make_loop(args=args)
        self.assertFalse(loop._is_suppressed())

    def test_music_raises_threshold(self):
        args = self._make_args(
            wakeword_threshold=0.40, music_wakeword_threshold=0.65
        )
        loop, *_ = self._make_loop(args=args, music_playing=True)
        self.assertEqual(loop._effective_threshold(), 0.65)

    def test_base_threshold_without_music(self):
        args = self._make_args(wakeword_threshold=0.40)
        loop, *_ = self._make_loop(args=args, music_playing=False)
        self.assertEqual(loop._effective_threshold(), 0.40)

    def test_wait_detects_wakeword(self):
        loop, audio, oww_model, tts, music, interrupt = self._make_loop()
        # First few low scores, then high scores to trigger detection.
        predictions = [{"jarvis": 0.1}] * 10 + [{"jarvis": 0.95}] * 10
        oww_model.predict.side_effect = predictions

        def wait_then_interrupt():
            time.sleep(0.2)
            interrupt.set()

        threading.Thread(target=wait_then_interrupt, daemon=True).start()
        result = loop.wait()
        # Detection should happen before the interrupt.
        self.assertTrue(result)

    def test_wait_returns_false_on_interrupt(self):
        loop, audio, oww_model, tts, music, interrupt = self._make_loop()

        def interrupt_soon():
            time.sleep(0.05)
            interrupt.set()

        threading.Thread(target=interrupt_soon, daemon=True).start()
        result = loop.wait()
        self.assertFalse(result)


if __name__ == "__main__":
    unittest.main()
