"""Tests for the exit command."""

import os
import sys
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(
    0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "src"))
)

from voice_assistant.commands.exit import ExitCommand


class TestExitCommand(unittest.TestCase):
    def _make_ctx(self):
        ctx = MagicMock()
        ctx.tts = MagicMock()
        return ctx

    def test_match_variants(self):
        cmd = ExitCommand()
        self.assertTrue(cmd.match("salir"))
        self.assertTrue(cmd.match("adiós"))
        self.assertTrue(cmd.match("adios"))
        self.assertTrue(cmd.match("exit"))
        self.assertTrue(cmd.match("goodbye"))
        self.assertFalse(cmd.match("hola"))

    @patch("voice_assistant.commands.exit.sys.exit")
    def test_execute_exits(self, mock_exit):
        ctx = self._make_ctx()
        cmd = ExitCommand()

        self.assertTrue(cmd.match("salir"))
        self.assertTrue(cmd.execute(ctx))

        ctx.tts.speak.assert_called_once_with("Adiós.")
        ctx.tts.queue.join.assert_called_once()
        mock_exit.assert_called_once_with(0)


if __name__ == "__main__":
    unittest.main()
