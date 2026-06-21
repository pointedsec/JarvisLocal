import unittest
from unittest.mock import MagicMock, patch

import numpy as np

from voice_assistant.conversation import ConversationHandler


class TestConversationHandler(unittest.TestCase):
    def _make_handler(self, **args_overrides):
        assistant = MagicMock()
        args = MagicMock()
        defaults = {
            "wakewords_list": ["hey jarvis", "jarvis"],
            "trim_wake_word": True,
            "correction_enabled": True,
            "correction_entities": "Victor, Rodrigo",
            "correction_max_distance": 2,
            "correction_min_word_length": 3,
            "whisper_avg_logprob": -1.5,
            "whisper_no_speech_prob": 0.8,
            "debug": False,
            "memory_profiling": False,
            "gc_interval": 0,
        }
        defaults.update(args_overrides)
        for key, value in defaults.items():
            setattr(args, key, value)

        assistant.args = args
        assistant.audio = MagicMock()
        assistant.transcriber = MagicMock()
        assistant.tts = MagicMock()
        assistant.music = MagicMock()
        assistant.music.is_playing.return_value = False
        assistant.music.is_paused = False
        assistant.llm = MagicMock()
        assistant.command_registry = MagicMock()
        assistant.command_registry.try_handle.return_value = False
        assistant.mode_manager = MagicMock()
        assistant.mode_manager.apply_and_clear.return_value = "system prompt"
        assistant.interrupt_event = MagicMock()

        return ConversationHandler(assistant)

    def test_trim_wakeword_start(self):
        handler = self._make_handler()
        result = handler._trim_wakeword("hey jarvis dime la hora")
        self.assertEqual(result, "dime la hora")

    def test_trim_wakeword_end(self):
        handler = self._make_handler()
        result = handler._trim_wakeword("dime la hora jarvis")
        self.assertEqual(result, "dime la hora")

    def test_build_corrector_disabled(self):
        handler = self._make_handler(correction_enabled=False)
        self.assertIsNone(handler.corrector)

    def test_build_corrector_enabled(self):
        handler = self._make_handler()
        self.assertIsNotNone(handler.corrector)
        self.assertIn("victor", handler.corrector._word_entities)

    def test_process_plugins_current_time(self):
        handler = self._make_handler()
        with patch("time.strftime", return_value="12:00 PM"):
            result = handler._process_plugins("Son las [current time]")
        self.assertEqual(result, "Son las 12:00 PM")

    def test_finish_turn_resumes_music(self):
        handler = self._make_handler()
        handler.music.is_paused = True
        handler._finish_turn(resume_music=True)
        handler.music.resume.assert_called_once()
        handler.audio.start.assert_called_once()

    def test_finish_turn_does_not_resume_if_not_paused(self):
        handler = self._make_handler()
        handler.music.is_paused = False
        handler._finish_turn(resume_music=True)
        handler.music.resume.assert_not_called()
        handler.audio.start.assert_called_once()


if __name__ == "__main__":
    unittest.main()
