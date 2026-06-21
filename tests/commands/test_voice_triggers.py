"""Tests for the voice trigger command."""

import os
import sys
import tempfile
import unittest
from unittest.mock import MagicMock

sys.path.insert(
    0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "src"))
)

from voice_assistant.commands.voice_triggers import VoiceTriggerCommand


class TestVoiceTriggerCommand(unittest.TestCase):
    def test_default_config_loads(self):
        cmd = VoiceTriggerCommand()
        self.assertEqual(len(cmd._triggers), 1)
        self.assertEqual(cmd._triggers[0]["name"], "El Comandante")

    def test_accent_folded_matching(self):
        cmd = VoiceTriggerCommand()
        self.assertTrue(cmd.match("el comandante está aquí"))
        self.assertTrue(cmd.match("el comendante aki"))
        self.assertFalse(cmd.match("el comandante se fue"))

    def test_trigger_with_announce(self):
        ctx = MagicMock()
        ctx.music.available.return_value = True
        ctx.music.play.return_value = "El Comandante"

        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            f.write("""triggers:
  - name: "El Comandante"
    required_words:
      - ["comandante"]
      - ["aqui"]
    music_query: "https://www.youtube.com/watch?v=r2DZzyeni6I"
    announce: "A formar, el Comandante ha llegado."
""")
            f.flush()
            cmd = VoiceTriggerCommand(config_path=f.name)

        self.assertTrue(cmd.match("El comandante está aquí"))
        self.assertTrue(cmd.execute(ctx))
        ctx.music.play.assert_called_once_with(
            "https://www.youtube.com/watch?v=r2DZzyeni6I"
        )
        ctx.tts.speak.assert_any_call("A formar, el Comandante ha llegado.")

    def test_trigger_no_announce(self):
        ctx = MagicMock()
        ctx.music.available.return_value = True
        ctx.music.play.return_value = "Song"

        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            f.write("""triggers:
  - name: "Test"
    required_words:
      - ["test"]
    music_query: "query"
""")
            f.flush()
            cmd = VoiceTriggerCommand(config_path=f.name)

        self.assertTrue(cmd.match("this is a test"))
        self.assertTrue(cmd.execute(ctx))
        ctx.tts.speak.assert_any_call("Buscando query.")

    def test_trigger_unavailable_player(self):
        ctx = MagicMock()
        ctx.music.available.return_value = False

        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            f.write("""triggers:
  - name: "Test"
    required_words:
      - ["test"]
    music_query: "query"
""")
            f.flush()
            cmd = VoiceTriggerCommand(config_path=f.name)

        self.assertTrue(cmd.match("test here"))
        self.assertTrue(cmd.execute(ctx))
        ctx.music.play.assert_not_called()
        ctx.tts.speak.assert_called_once_with(
            "No tengo el reproductor de música disponible."
        )

    def test_trigger_play_failure(self):
        ctx = MagicMock()
        ctx.music.available.return_value = True
        ctx.music.play.return_value = None

        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            f.write("""triggers:
  - name: "Test"
    required_words:
      - ["test"]
    music_query: "query"
""")
            f.flush()
            cmd = VoiceTriggerCommand(config_path=f.name)

        self.assertTrue(cmd.match("test"))
        self.assertTrue(cmd.execute(ctx))
        ctx.tts.speak.assert_any_call("No he podido encontrarla.")


if __name__ == "__main__":
    unittest.main()
