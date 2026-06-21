import os
import socket
import subprocess
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from voice_assistant.music_player import MusicPlayer


class TestMusicPlayerPauseResume(unittest.TestCase):
    def setUp(self):
        self.player = MusicPlayer()
        self.player._mpv = "/usr/bin/mpv"
        self.player._ytdlp_ok = True

    def _mock_popen(self, returncode=None):
        proc = MagicMock()
        proc.poll.return_value = returncode
        proc.wait.return_value = 0
        return proc

    @patch("voice_assistant.music_player.subprocess.Popen")
    @patch("voice_assistant.music_player.tempfile.mkstemp", return_value=(99, "/tmp/jarvis-mpv-test.sock"))
    @patch("os.close")
    @patch("os.remove")
    @patch("voice_assistant.music_player.shutil.which", return_value="/usr/bin/mpv")
    def test_play_creates_ipc_socket(
        self, mock_which, mock_remove, mock_close, mock_mkstemp, mock_popen
    ):
        proc = self._mock_popen()
        mock_popen.return_value = proc

        with patch.object(
            self.player, "_resolve_stream", return_value=("http://audio.url", "Song")
        ):
            self.player.play("test query")

        mock_popen.assert_called_once()
        cmd = mock_popen.call_args[0][0]
        self.assertTrue(any("--input-ipc-server=" in arg for arg in cmd))
        self.assertEqual(self.player._ipc_socket, "/tmp/jarvis-mpv-test.sock")

    @patch("voice_assistant.music_player.socket.socket")
    def test_pause_sends_ipc_command(self, mock_socket_cls):
        proc = self._mock_popen()
        self.player._proc = proc
        self.player._ipc_socket = "/tmp/jarvis-mpv-test.sock"
        self.player._paused = False

        mock_sock = MagicMock()
        mock_socket_cls.return_value = mock_sock

        self.assertTrue(self.player.pause())
        mock_sock.connect.assert_called_once_with("/tmp/jarvis-mpv-test.sock")
        mock_sock.sendall.assert_called_once()
        sent = mock_sock.sendall.call_args[0][0]
        self.assertIn(b'"set_property"', sent)
        self.assertIn(b'"pause"', sent)
        self.assertTrue(self.player.is_paused)

    @patch("voice_assistant.music_player.socket.socket")
    def test_resume_sends_ipc_command(self, mock_socket_cls):
        proc = self._mock_popen()
        self.player._proc = proc
        self.player._ipc_socket = "/tmp/jarvis-mpv-test.sock"
        self.player._paused = True

        mock_sock = MagicMock()
        mock_socket_cls.return_value = mock_sock

        self.assertTrue(self.player.resume())
        sent = mock_sock.sendall.call_args[0][0]
        self.assertIn(b'"pause"', sent)
        self.assertIn(b"false", sent)
        self.assertFalse(self.player.is_paused)

    def test_pause_when_not_playing(self):
        self.player._proc = None
        self.assertFalse(self.player.pause())


if __name__ == "__main__":
    unittest.main()
