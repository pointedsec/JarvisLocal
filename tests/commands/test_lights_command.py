"""Tests for the lights command."""

import os
import sys
import unittest
from unittest.mock import MagicMock

sys.path.insert(
    0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "src"))
)

from voice_assistant.commands.lights import LightsCommand


class TestLightsCommand(unittest.TestCase):
    def _make_ctx(self):
        ctx = MagicMock()
        ctx.shelly = MagicMock()
        ctx.shelly.available.return_value = True
        ctx.tts = MagicMock()
        return ctx

    def test_turn_on(self):
        ctx = self._make_ctx()
        ctx.shelly.turn_on.return_value = True
        cmd = LightsCommand()

        self.assertTrue(cmd.match("enciende las luces"))
        self.assertTrue(cmd.execute(ctx))

        ctx.shelly.turn_on.assert_called_once()
        ctx.tts.speak.assert_called_once_with("Luz encendida.")

    def test_turn_off(self):
        ctx = self._make_ctx()
        ctx.shelly.turn_off.return_value = True
        cmd = LightsCommand()

        self.assertTrue(cmd.match("apaga las luces"))
        self.assertTrue(cmd.execute(ctx))

        ctx.shelly.turn_off.assert_called_once()
        ctx.tts.speak.assert_called_once_with("Luz apagada.")

    def test_toggle(self):
        ctx = self._make_ctx()
        ctx.shelly.toggle.return_value = True
        cmd = LightsCommand()

        self.assertTrue(cmd.match("cambia las luces"))
        self.assertTrue(cmd.execute(ctx))

        ctx.shelly.toggle.assert_called_once()
        ctx.tts.speak.assert_called_once_with("Hecho.")

    def test_status_on(self):
        ctx = self._make_ctx()
        ctx.shelly.get_status.return_value = True
        cmd = LightsCommand()

        self.assertTrue(cmd.match("luces estado"))
        self.assertTrue(cmd.execute(ctx))

        ctx.shelly.get_status.assert_called_once()
        ctx.tts.speak.assert_called_once_with("La luz está encendida.")

    def test_status_off(self):
        ctx = self._make_ctx()
        ctx.shelly.get_status.return_value = False
        cmd = LightsCommand()

        self.assertTrue(cmd.match("estado luces"))
        self.assertTrue(cmd.execute(ctx))

        ctx.tts.speak.assert_called_once_with("La luz está apagada.")

    def test_shelly_unavailable(self):
        ctx = self._make_ctx()
        ctx.shelly.available.return_value = False
        cmd = LightsCommand()

        self.assertFalse(cmd.execute(ctx))
        ctx.shelly.turn_on.assert_not_called()

    def test_shelly_failure(self):
        ctx = self._make_ctx()
        ctx.shelly.turn_on.return_value = False
        cmd = LightsCommand()

        self.assertTrue(cmd.match("enciende las luces"))
        self.assertTrue(cmd.execute(ctx))

        ctx.tts.speak.assert_called_once_with("No he podido contactar con el Shelly.")

    def test_no_match(self):
        cmd = LightsCommand()
        self.assertFalse(cmd.match("qué hora es"))


if __name__ == "__main__":
    unittest.main()
