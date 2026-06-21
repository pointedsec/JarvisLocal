from __future__ import annotations

import json
import logging
import os
import shutil
import socket
import subprocess
import threading
import tempfile


class MPVNotAvailableError(Exception):
    """Raised when mpv is not installed or not found on PATH."""

    pass


def _find_mpv() -> str | None:
    """Locate mpv binary cross-platform (Windows + Linux/ARM)."""
    on_path = shutil.which("mpv")
    if on_path:
        return on_path
    # Common Windows install locations (shinchiro build, mpv.net)
    candidates = [
        r"C:\Program Files\MPV Player\mpv.exe",
        r"C:\Program Files\mpv\mpv.exe",
        r"C:\Program Files (x86)\mpv\mpv.exe",
        r"C:\Program Files\mpv.net\mpv.net.exe",
    ]
    for c in candidates:
        if os.path.isfile(c):
            return c
    return None


class MusicPlayer:
    """Plays YouTube audio via yt-dlp + mpv. Cross-platform (Win + OrangePi ARM)."""

    def __init__(self):
        self._proc: subprocess.Popen | None = None
        self._lock = threading.Lock()
        self._mpv = _find_mpv()
        self._ipc_socket: str | None = None
        self._paused = False
        if not self._mpv:
            logging.warning(
                "mpv no encontrado en PATH. La reproducción de música no funcionará."
            )
        try:
            import yt_dlp  # noqa: F401

            self._ytdlp_ok = True
        except ImportError:
            logging.warning(
                "yt_dlp no instalado. La reproducción de música no funcionará."
            )
            self._ytdlp_ok = False

    def available(self) -> bool:
        return bool(self._mpv) and self._ytdlp_ok

    def _resolve_stream(self, query: str) -> tuple[str | None, str | None]:
        """Returns (audio_url, title) for the best match on YouTube."""
        import yt_dlp

        ydl_opts = {
            "format": "bestaudio/best",
            "quiet": True,
            "no_warnings": True,
            "noplaylist": True,
            "default_search": "ytsearch1",
            "skip_download": True,
        }
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(query, download=False)
            if "entries" in info:
                entries = info["entries"]
                if not entries:
                    return None, None
                info = entries[0]
            return info.get("url"), info.get("title")
        except Exception as e:
            logging.error(f"yt-dlp falló buscando '{query}': {e}")
            return None, None

    def _send_ipc(self, command: list) -> bool:
        """Send a JSON command to the running mpv IPC socket."""
        with self._lock:
            sock_path = self._ipc_socket
            proc = self._proc

        if not sock_path or proc is None or proc.poll() is not None:
            return False

        try:
            sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            sock.settimeout(1.0)
            sock.connect(sock_path)
            payload = json.dumps({"command": command}) + "\n"
            sock.sendall(payload.encode("utf-8"))
            sock.close()
            return True
        except Exception as e:
            logging.debug(f"[MusicPlayer] IPC command failed: {e}")
            return False

    def play(self, query: str) -> str | None:
        """Plays the first YouTube result for `query`. Returns the song title or None."""
        if not self.available():
            return None

        self.stop()

        url, title = self._resolve_stream(query)
        if not url:
            return None

        logging.info(f"Reproduciendo: {title}")

        # Create a fresh IPC socket for this playback.
        fd, ipc_socket = tempfile.mkstemp(prefix="jarvis-mpv-", suffix=".sock")
        os.close(fd)
        # Remove the file so mpv can create the socket.
        try:
            os.remove(ipc_socket)
        except FileNotFoundError:
            pass

        cmd = [
            self._mpv,
            "--no-video",
            "--no-terminal",
            "--really-quiet",
            "--no-input-terminal",
            f"--input-ipc-server={ipc_socket}",
            url,
        ]
        try:
            with self._lock:
                self._ipc_socket = ipc_socket
                self._paused = False
                self._proc = subprocess.Popen(
                    cmd,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    stdin=subprocess.DEVNULL,
                )
            return title
        except Exception as e:
            logging.error(f"No se pudo lanzar mpv: {e}")
            self._cleanup_socket(ipc_socket)
            return None

    def _cleanup_socket(self, sock_path: str | None) -> None:
        if not sock_path:
            return
        try:
            if os.path.exists(sock_path):
                os.remove(sock_path)
        except Exception as e:
            logging.debug(f"[MusicPlayer] Could not remove IPC socket: {e}")

    def pause(self) -> bool:
        """Pause playback via mpv IPC. Returns True on success."""
        if not self.is_playing():
            return False
        if self._send_ipc(["set_property", "pause", True]):
            with self._lock:
                self._paused = True
            logging.debug("[MusicPlayer] Playback paused")
            return True
        return False

    def resume(self) -> bool:
        """Resume playback via mpv IPC. Returns True on success."""
        if not self._paused or not self.is_playing():
            return False
        if self._send_ipc(["set_property", "pause", False]):
            with self._lock:
                self._paused = False
            logging.debug("[MusicPlayer] Playback resumed")
            return True
        return False

    def stop(self) -> bool:
        """Stops current playback if any. Returns True if something was stopped."""
        with self._lock:
            proc = self._proc
            sock_path = self._ipc_socket
            self._proc = None
            self._ipc_socket = None
            self._paused = False

        self._cleanup_socket(sock_path)

        if proc is None or proc.poll() is not None:
            return False
        try:
            proc.terminate()
            try:
                proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                proc.kill()
        except Exception as e:
            logging.error(f"Error parando mpv: {e}")
        return True

    def is_playing(self) -> bool:
        with self._lock:
            return self._proc is not None and self._proc.poll() is None

    @property
    def is_paused(self) -> bool:
        with self._lock:
            return self._paused
