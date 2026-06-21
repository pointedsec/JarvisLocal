from __future__ import annotations

import logging
import os
import random
import threading
import time
from typing import Any

from . import timer_store
from .audio_input import AudioInput
from .commands import (
    ChatResetCommand,
    CommandRegistry,
    ExitCommand,
    LightsCommand,
    MusicCommand,
    TimerCommand,
    VoiceTriggerCommand,
    WeatherCommand,
)
from .constants import DEFAULT_DIRECT_MODE_TIMEOUT, STARTUP_GREETINGS
from .conversation import ConversationHandler
from .groq_handler import GroqHandler
from .llm_handler import LLMHandler
from .modes import ModeManager, ModeRegistry
from .music_player import MusicPlayer
from .shelly_controller import ShellyController
from .synthesizer import Synthesizer
from .transcriber import Transcriber
from .wake_word import WakeWordLoop
from .weather import WeatherClient


def _detect_oww_framework() -> str:
    """Return 'onnx' if onnxruntime is importable, otherwise 'tflite'."""
    try:
        import onnxruntime  # noqa: F401

        return "onnx"
    except ImportError:
        return "tflite"


def _resolve_inference_framework(configured: str) -> str:
    """Resolve the openwakeword inference framework to use."""
    if configured == "auto":
        framework = _detect_oww_framework()
        logging.info(
            f"inference_framework=auto → detected '{framework}' backend for openwakeword"
        )
        return framework
    if configured not in ("onnx", "tflite"):
        logging.warning(
            f"Unknown inference_framework '{configured}', falling back to 'auto' detection."
        )
        return _detect_oww_framework()
    return configured


def _resolve_wakeword_model_path(model_path: str, framework: str) -> str:
    """Return the correct model file path for the chosen inference framework."""
    if framework == "tflite" and model_path.endswith(".onnx"):
        tflite_path = model_path[: -len(".onnx")] + ".tflite"
        if os.path.exists(tflite_path):
            logging.info(f"Switching wakeword model to TFLite variant: {tflite_path}")
            return tflite_path
        logging.warning(
            f"TFLite model not found at '{tflite_path}'. "
            "Will attempt to load the ONNX file with tflite framework."
        )
    return model_path


class VoiceAssistant:
    """Top-level orchestrator for the hands-free voice assistant."""

    def __init__(self, args: Any, client: Any):
        self.args = args
        self.client = client
        self.interrupt_event = threading.Event()
        self.conversation_count = 0
        self.is_handling_conversation = False

        # Active timers — each entry: {"event": Event, "label": str, "thread": Thread}
        self.active_timers: list[dict[str, Any]] = []
        self.timers_lock = threading.Lock()

        # Audio / STT / TTS
        self.audio = AudioInput(args)
        self.transcriber = Transcriber(args)
        self.tts = Synthesizer(args, self.interrupt_event)
        self.music = MusicPlayer()
        self.shelly = ShellyController(args)
        self.weather = WeatherClient(args)

        # LLM
        backend = getattr(args, "effective_llm_backend", "ollama")
        if backend == "groq":
            self.llm = GroqHandler(client, args)
            logging.info(f"LLM handler: Groq (model: {args.groq_model})")
        else:
            self.llm = LLMHandler(client, args)
            logging.info(f"LLM handler: Ollama (model: {args.ollama_model})")

        # Commands
        self.command_registry = CommandRegistry()
        self._register_commands()

        # Modes
        mode_registry = ModeRegistry(args.modes_config_path)
        self.mode_manager = ModeManager(mode_registry)

        # Conversation handler
        self.conversation = ConversationHandler(self)

        # Wake word model
        if not os.path.exists(args.wakeword_model_path):
            raise FileNotFoundError(
                f"Wakeword model missing: {args.wakeword_model_path}"
            )

        inference_framework = _resolve_inference_framework(
            getattr(args, "inference_framework", "auto")
        )
        wakeword_model_path = _resolve_wakeword_model_path(
            args.wakeword_model_path, inference_framework
        )

        logging.debug(
            f"Loading wakeword model from: {wakeword_model_path} "
            f"(framework: {inference_framework})"
        )
        from openwakeword.model import Model

        self.oww_model = Model(
            wakeword_model_paths=[wakeword_model_path],
            inference_framework=inference_framework,
        )
        self.wakeword_key = list(self.oww_model.models.keys())[0]
        logging.debug(f"Wakeword model loaded with key: {self.wakeword_key}")

        self.wake_word = WakeWordLoop(
            args=args,
            audio=self.audio,
            oww_model=self.oww_model,
            wakeword_key=self.wakeword_key,
            tts=self.tts,
            music=self.music,
            interrupt_event=self.interrupt_event,
        )

        self._restore_timers()

    def _register_commands(self) -> None:
        """Register all voice commands. Higher priority commands are checked first."""
        self.command_registry.register(ExitCommand())
        self.command_registry.register(
            VoiceTriggerCommand(self.args.triggers_config_path)
        )
        self.command_registry.register(TimerCommand())
        self.command_registry.register(MusicCommand())
        self.command_registry.register(LightsCommand())
        self.command_registry.register(WeatherCommand())
        self.command_registry.register(ChatResetCommand())

    def _restore_timers(self) -> None:
        """Recreate timer threads for timers that survived a reboot."""
        pending = timer_store.load()
        if not pending:
            return
        for entry in pending:
            remaining = entry["remaining_seconds"]
            label = entry["label"]
            fire_at = entry["fire_at"]
            cancel_event = threading.Event()

            def _fire_r(
                secs: float, lbl: str, assistant: Any, ev: threading.Event
            ) -> None:
                was_cancelled = ev.wait(timeout=secs)
                if was_cancelled:
                    return
                assistant.tts.speak(f"Han pasado {lbl}. Ya puede dejar de ignorarme.")
                assistant.tts.queue.join()
                with assistant.timers_lock:
                    assistant.active_timers[:] = [
                        x for x in assistant.active_timers if x["event"] is not ev
                    ]
                    timer_store.save(assistant.active_timers)

            t_thread = threading.Thread(
                target=_fire_r,
                args=(remaining, label, self, cancel_event),
                daemon=True,
            )
            with self.timers_lock:
                self.active_timers.append(
                    {
                        "event": cancel_event,
                        "label": label,
                        "thread": t_thread,
                        "fire_at": fire_at,
                    }
                )
            t_thread.start()
            status = (
                "ya expirado, disparando en 5s"
                if entry.get("already_expired")
                else f"{remaining:.0f}s restantes"
            )
            logging.info(f"[Timer] Restaurado '{label}' ({status})")

    def run(self) -> None:
        wakewords_display = "', '".join(self.args.wakewords_list)

        greeting = random.choice(STARTUP_GREETINGS)
        logging.info(f"Saludo: {greeting}")
        self.tts.speak(greeting)
        self.tts.queue.join()

        direct_mode_timeout = getattr(
            self.args, "direct_mode_timeout", DEFAULT_DIRECT_MODE_TIMEOUT
        )
        self.audio.start()

        if direct_mode_timeout > 0:
            logging.info(
                f"Activo en modo directo. Tras {direct_mode_timeout:.0f}s de silencio "
                f"se activará el wakeword '{wakewords_display}'."
            )
        else:
            logging.info(
                f"Modo directo desactivado. Esperando siempre el wakeword "
                f"'{wakewords_display}'."
            )

        last_interaction_time = time.time()
        in_wakeword_mode = direct_mode_timeout <= 0

        try:
            while True:
                time_since_last = time.time() - last_interaction_time

                if not in_wakeword_mode and time_since_last >= direct_mode_timeout:
                    in_wakeword_mode = True
                    logging.info(
                        f"Silencio de {direct_mode_timeout:.0f}s alcanzado. "
                        f"Esperando wakeword '{wakewords_display}'..."
                    )

                if not in_wakeword_mode:
                    got_response = self.conversation.handle(skip_acknowledgment=True)
                    if got_response:
                        last_interaction_time = time.time()
                    continue

                # Wakeword mode
                if self.wake_word.wait():
                    self.conversation.handle(skip_acknowledgment=False)
                    last_interaction_time = time.time()
                    in_wakeword_mode = False
                    if direct_mode_timeout > 0:
                        logging.info(
                            f"Modo directo reactivado. {direct_mode_timeout:.0f}s "
                            f"hasta volver al wakeword."
                        )

        except KeyboardInterrupt:
            logging.info("Stopping...")
        finally:
            self.is_handling_conversation = False
            self.cleanup()

    def cleanup(self) -> None:
        logging.debug("Starting cleanup")
        self.music.stop()
        self.audio.stop()
        self.tts.stop()
        self.transcriber.close()
        logging.debug("Cleanup complete")
