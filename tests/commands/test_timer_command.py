"""Tests for the timer command."""

import os
import sys
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(
    0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "src"))
)

from voice_assistant.commands.timer import TimerCommand


class TestTimerCommand(unittest.TestCase):
    def _make_ctx(self):
        ctx = MagicMock()
        ctx.active_timers = []
        ctx.timers_lock = MagicMock()
        ctx.timers_lock.__enter__ = MagicMock(return_value=None)
        ctx.timers_lock.__exit__ = MagicMock(return_value=None)
        return ctx

    @patch("voice_assistant.commands.timer.timer_store")
    @patch("voice_assistant.commands.timer.threading.Thread")
    def test_create_timer(self, mock_thread, mock_store):
        ctx = self._make_ctx()
        cmd = TimerCommand()

        self.assertTrue(cmd.match("temporizador de 5 minutos"))
        self.assertTrue(cmd.execute(ctx))

        ctx.tts.speak.assert_any_call(
            "Temporizador de 5 minutos. No se me olvidará, aunque me gustaría."
        )
        self.assertEqual(len(ctx.active_timers), 1)
        self.assertEqual(ctx.active_timers[0]["label"], "5 minutos")
        mock_thread.return_value.start.assert_called_once()
        mock_store.save.assert_called_once_with(ctx.active_timers)

    @patch("voice_assistant.commands.timer.timer_store")
    @patch("voice_assistant.commands.timer.threading.Thread")
    def test_create_timer_seconds(self, mock_thread, mock_store):
        ctx = self._make_ctx()
        cmd = TimerCommand()

        self.assertTrue(cmd.match("avísame en 30 segundos"))
        self.assertTrue(cmd.execute(ctx))

        self.assertEqual(ctx.active_timers[0]["label"], "30 segundos")

    def test_unparseable_duration(self):
        ctx = self._make_ctx()
        cmd = TimerCommand()

        self.assertTrue(cmd.match("temporizador de nada"))
        self.assertTrue(cmd.execute(ctx))
        ctx.tts.speak.assert_called_once_with(
            "No he entendido el tiempo. Dime algo como: temporizador de cinco minutos."
        )

    @patch("voice_assistant.commands.timer.timer_store")
    def test_cancel_timer(self, mock_store):
        ctx = self._make_ctx()
        event = MagicMock()
        event.is_set.return_value = False
        ctx.active_timers.append(
            {
                "event": event,
                "label": "5 minutos",
                "thread": MagicMock(),
                "fire_at": 0,
            }
        )

        cmd = TimerCommand()
        self.assertTrue(cmd.match("cancela el temporizador"))
        self.assertTrue(cmd.execute(ctx))

        event.set.assert_called_once()
        self.assertEqual(len(ctx.active_timers), 0)
        mock_store.clear.assert_called_once()
        ctx.tts.speak.assert_any_call(
            "Temporizador cancelado. Como si nunca hubiera existido."
        )

    @patch("voice_assistant.commands.timer.timer_store")
    def test_cancel_no_active_timers(self, mock_store):
        ctx = self._make_ctx()
        cmd = TimerCommand()

        self.assertTrue(cmd.match("cancela temporizador"))
        self.assertTrue(cmd.execute(ctx))

        ctx.tts.speak.assert_called_once_with(
            "No hay ningún temporizador activo. Tranquilidad absoluta."
        )
        mock_store.clear.assert_not_called()

    def test_no_match(self):
        cmd = TimerCommand()
        self.assertFalse(cmd.match("qué hora es"))


if __name__ == "__main__":
    unittest.main()
