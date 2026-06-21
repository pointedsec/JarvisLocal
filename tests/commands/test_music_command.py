"""Tests for the music command."""

import os
import sys
import unittest
from unittest.mock import MagicMock

sys.path.insert(
    0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "src"))
)

from voice_assistant.commands.music import MusicCommand


class TestMusicCommand(unittest.TestCase):
    def _make_ctx(self):
        ctx = MagicMock()
        ctx.music = MagicMock()
        ctx.music.available.return_value = True
        ctx.tts = MagicMock()
        return ctx

    def test_play_music(self):
        ctx = self._make_ctx()
        ctx.music.play.return_value = "Imagine"
        cmd = MusicCommand()

        self.assertTrue(cmd.match("pon la canción Imagine"))
        self.assertTrue(cmd.execute(ctx))

        ctx.music.play.assert_called_once_with("imagine")
        ctx.tts.speak.assert_any_call("Buscando imagine.")

    def test_stop_music(self):
        ctx = self._make_ctx()
        ctx.music.stop.return_value = True
        cmd = MusicCommand()

        self.assertTrue(cmd.match("para la música"))
        self.assertTrue(cmd.execute(ctx))

        ctx.music.stop.assert_called_once()
        ctx.tts.speak.assert_any_call("Hecho.")

    def test_stop_when_nothing_playing(self):
        ctx = self._make_ctx()
        ctx.music.stop.return_value = False
        cmd = MusicCommand()

        self.assertTrue(cmd.match("stop"))
        self.assertTrue(cmd.execute(ctx))

        ctx.tts.speak.assert_any_call("No había nada sonando.")

    def test_unavailable_player(self):
        ctx = self._make_ctx()
        ctx.music.available.return_value = False
        cmd = MusicCommand()

        self.assertTrue(cmd.match("reproduce algo"))
        self.assertTrue(cmd.execute(ctx))

        ctx.music.play.assert_not_called()
        ctx.tts.speak.assert_called_once_with(
            "No tengo el reproductor de música disponible."
        )

    def test_play_failure(self):
        ctx = self._make_ctx()
        ctx.music.play.return_value = None
        cmd = MusicCommand()

        self.assertTrue(cmd.match("toca metal"))
        self.assertTrue(cmd.execute(ctx))

        ctx.tts.speak.assert_any_call("No he podido encontrarla.")

    def test_no_match(self):
        cmd = MusicCommand()
        self.assertFalse(cmd.match("qué hora es"))


if __name__ == "__main__":
    unittest.main()
