"""Tests for the chat reset command."""

import os
import sys
import unittest
from unittest.mock import MagicMock

sys.path.insert(
    0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "src"))
)

from voice_assistant.commands.chat_reset import ChatResetCommand


class TestChatResetCommand(unittest.TestCase):
    def _make_ctx(self):
        ctx = MagicMock()
        ctx.llm = MagicMock()
        ctx.tts = MagicMock()
        return ctx

    def test_match_variants(self):
        cmd = ChatResetCommand()
        self.assertTrue(cmd.match("new chat"))
        self.assertTrue(cmd.match("reset chat"))
        self.assertTrue(cmd.match("nuevo chat"))
        self.assertTrue(cmd.match("reiniciar chat"))
        self.assertTrue(cmd.match("borrar historial"))
        self.assertFalse(cmd.match("hola"))

    def test_execute_resets_history(self):
        ctx = self._make_ctx()
        cmd = ChatResetCommand()

        self.assertTrue(cmd.match("borrar historial"))
        self.assertTrue(cmd.execute(ctx))

        ctx.llm.reset_history.assert_called_once()
        ctx.tts.speak.assert_called_once_with("Historial borrado.")
        ctx.tts.queue.join.assert_called_once()


if __name__ == "__main__":
    unittest.main()
