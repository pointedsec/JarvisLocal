from __future__ import annotations

import gc
import logging
import re
import time
from typing import Any, Optional

import numpy as np

from .constants import SENTENCE_END_PUNCTUATION
from .text_correction import FuzzyEntityCorrector


class ConversationHandler:
    """Records a user phrase, transcribes it, and routes it to commands or the LLM."""

    def __init__(self, assistant: Any) -> None:
        self.assistant = assistant
        self.args = assistant.args
        self.audio = assistant.audio
        self.transcriber = assistant.transcriber
        self.tts = assistant.tts
        self.music = assistant.music
        self.llm = assistant.llm
        self.command_registry = assistant.command_registry
        self.mode_manager = assistant.mode_manager
        self.corrector = self._build_corrector()

    def _build_corrector(self) -> Optional[FuzzyEntityCorrector]:
        if not getattr(self.args, "correction_enabled", True):
            return None
        entities_raw = getattr(self.args, "correction_entities", "")
        entities = [e.strip() for e in entities_raw.split(",") if e.strip()]
        if not entities:
            return None
        return FuzzyEntityCorrector(
            entities,
            max_distance=getattr(self.args, "correction_max_distance", 2),
            min_word_length=getattr(self.args, "correction_min_word_length", 3),
        )

    def handle(self, skip_acknowledgment: bool = False) -> bool:
        """Handle one user turn. Returns True if the user spoke."""
        ctx = self.assistant
        conversation_start = time.time()

        mem_before = 0.0
        if self.args.debug and getattr(self.args, "memory_profiling", False):
            from .audio_utils import monitor_memory

            mem_before = monitor_memory()
            logging.debug(f"Memory at conversation start: {mem_before:.2f} MB")

        self.audio.stop()
        self.audio.clear_buffer()

        # Pause music while we listen and respond so the mic does not pick it up.
        music_was_playing = (
            self.music is not None
            and self.music.is_playing()
            and not self.music.is_paused
        )
        if music_was_playing:
            self.music.pause()

        if not skip_acknowledgment:
            logging.debug("Playing acknowledgment")
            self.tts.speak("¿Sí?")
            self.tts.queue.join()

        ctx.interrupt_event.clear()

        logging.debug("Starting audio recording for command")
        self.audio.start()
        time.sleep(0.4)

        recording_start = time.time()
        audio_np = self.audio.record_phrase(
            ctx.interrupt_event, self.args.listen_timeout
        )
        recording_duration = time.time() - recording_start
        self.audio.stop()

        if audio_np is None:
            logging.debug(
                f"No audio recorded (recording took {recording_duration:.2f}s)"
            )
            self._finish_turn(music_was_playing)
            return False

        logging.debug(f"Audio recording completed in {recording_duration:.2f}s")
        audio_rms = np.sqrt(np.mean(audio_np**2))
        audio_peak = np.max(np.abs(audio_np))
        audio_std = np.std(audio_np)
        logging.debug(
            f"Audio quality - RMS: {audio_rms:.4f}, Peak: {audio_peak:.4f}, StdDev: {audio_std:.4f}"
        )
        if audio_peak > 0.98:
            logging.warning(f"Audio may be clipping (Peak: {audio_peak:.4f})")

        # Discard recordings that are too quiet to be real speech.
        min_audio_rms = getattr(self.args, "min_audio_rms", 0.015)
        if audio_rms < min_audio_rms:
            logging.warning(
                f"Audio energy too low (RMS: {audio_rms:.4f} < {min_audio_rms:.4f}), "
                "treating as silence."
            )
            self._finish_turn(music_was_playing)
            return False

        user_text = self._transcribe_with_retry(audio_np)
        del audio_np

        if not user_text or not user_text.strip():
            self._finish_turn(music_was_playing)
            return True

        original_text = user_text
        if getattr(self.args, "trim_wake_word", True):
            user_text = self._trim_wakeword(user_text)
            if user_text != original_text:
                logging.debug(f"Wake word trimmed: '{original_text}' -> '{user_text}'")

        if not user_text or not user_text.strip():
            self._finish_turn(music_was_playing)
            return True

        # Use only the first sentence for commands/LLM input.
        sentences = re.split(r"(?<=[.?!])\s+", user_text)
        first_sentence = sentences[0] if sentences else user_text
        if first_sentence != user_text:
            logging.debug(f"Using first sentence only: '{first_sentence}'")
            user_text = first_sentence

        # Fuzzy correction of known entities.
        if self.corrector is not None:
            corrected = self.corrector.correct(user_text)
            if corrected != user_text:
                logging.debug(f"Text corrected: '{user_text}' -> '{corrected}'")
                user_text = corrected

        # Plugin replacements.
        user_text = self._process_plugins(user_text)

        logging.info(f"You: {user_text}")

        # Try to detect/activate one-shot modes from the raw user text.
        self.mode_manager.detect_and_activate(user_text)

        # Route to command registry first.
        if self.command_registry.try_handle(ctx, user_text):
            self._finish_turn(music_was_playing)
            return True

        # Fallback: stream from LLM.
        self._stream_llm_response(user_text)

        self.assistant.conversation_count += 1
        conversation_duration = time.time() - conversation_start
        logging.debug(
            f"Conversation #{self.assistant.conversation_count} completed in "
            f"{conversation_duration:.2f}s"
        )

        if (
            self.args.gc_interval > 0
            and self.assistant.conversation_count % self.args.gc_interval == 0
        ):
            gc.collect()
            logging.debug(
                f"Periodic garbage collection triggered (every {self.args.gc_interval} conversations)"
            )

        if (
            self.args.debug
            and getattr(self.args, "memory_profiling", False)
            and mem_before > 0
        ):
            from .audio_utils import monitor_memory

            mem_after = monitor_memory()
            logging.debug(
                f"Memory at conversation end: {mem_after:.2f} MB "
                f"(delta: {mem_after - mem_before:+.2f} MB)"
            )

        self._finish_turn(music_was_playing)
        return True

    def _finish_turn(self, resume_music: bool) -> None:
        """Resume music and restart the audio stream after a turn."""
        if resume_music and self.music is not None and self.music.is_paused:
            self.music.resume()
        self.audio.start()

    def _transcribe_with_retry(self, audio_np: np.ndarray, max_retries: int = 3) -> str:
        """Transcribe with progressive threshold relaxation."""
        original_logprob = self.args.whisper_avg_logprob
        original_nospeech = self.args.whisper_no_speech_prob

        threshold_steps = [
            (original_logprob, original_nospeech),
            (original_logprob - 0.15, original_nospeech + 0.1),
            (original_logprob - 0.3, original_nospeech + 0.2),
        ]

        logging.debug(
            f"Starting transcription (initial thresholds: logprob={original_logprob}, "
            f"no_speech={original_nospeech})"
        )

        for attempt in range(min(max_retries, len(threshold_steps))):
            logprob_threshold, nospeech_threshold = threshold_steps[attempt]
            self.args.whisper_avg_logprob = logprob_threshold
            self.args.whisper_no_speech_prob = nospeech_threshold

            logging.debug(
                f"Transcription attempt {attempt + 1}/{max_retries} "
                f"(logprob={logprob_threshold:.2f}, no_speech={nospeech_threshold:.2f})"
            )

            user_text = self.transcriber.transcribe(audio_np)
            if user_text and user_text.strip():
                logging.debug(
                    f"Transcription successful on attempt {attempt + 1}: '{user_text}'"
                )
                self.args.whisper_avg_logprob = original_logprob
                self.args.whisper_no_speech_prob = original_nospeech
                return user_text

            if attempt < max_retries - 1:
                logging.debug(
                    f"Attempt {attempt + 1} failed, trying with relaxed thresholds"
                )

        self.args.whisper_avg_logprob = original_logprob
        self.args.whisper_no_speech_prob = original_nospeech
        logging.warning(f"All {max_retries} transcription attempts failed")
        return ""

    def _trim_wakeword(self, text: str) -> str:
        """Trim configured wake words from the start/end of the transcription."""
        text_lower = text.lower().strip()
        patterns_to_match = []

        for wakeword in self.args.wakewords_list:
            wakeword_lower = wakeword.lower().strip()
            patterns_to_match.append(re.escape(wakeword_lower))
            words = wakeword_lower.split()
            if len(words) > 1:
                core_name = words[-1]
                prefix = r"\s*".join(re.escape(w) for w in words[:-1])
                patterns_to_match.append(
                    r"(?:" + prefix + r"\s*)?" + re.escape(core_name)
                )
            else:
                patterns_to_match.append(re.escape(wakeword_lower))

        core_names = [
            "jarvis",
            "jarlis",
            "jarvas",
            "jarves",
            "jarvys",
            "jarvois",
        ]
        for name in core_names:
            patterns_to_match.append(r"(?:hey\s*)?" + re.escape(name))
            patterns_to_match.append(re.escape(name))

        combined_start = r"^(?:" + "|".join(patterns_to_match) + r")\b[.,!?]*\s*"
        match_start = re.match(combined_start, text_lower, re.IGNORECASE)
        if match_start:
            return text[len(match_start.group(0)) :].strip()

        combined_end = r"\s*\b(?:" + "|".join(patterns_to_match) + r")[.,!?]*$"
        match_end = re.search(combined_end, text_lower, re.IGNORECASE)
        if match_end:
            return text[: match_end.start()].strip()

        return text

    def _process_plugins(self, text: str) -> str:
        if "[current time]" in text.lower():
            current_time = time.strftime("%I:%M %p")
            logging.debug(f"Plugin found: [current time] -> {current_time}")
            text = re.sub(r"\[current time\]", current_time, text, flags=re.IGNORECASE)
        return text

    def _stream_llm_response(self, user_text: str) -> None:
        """Send text to the LLM and stream the spoken response."""
        # Apply any active one-shot mode to the system prompt.
        original_system = self.args.system_prompt
        augmented_system = self.mode_manager.apply_and_clear(original_system, user_text)
        if augmented_system != original_system:
            self.llm.messages[0]["content"] = augmented_system

        logging.debug("Sending to LLM")
        llm_start = time.time()
        sentence_buffer = ""
        token_count = 0

        try:
            for token in self.llm.chat_stream(user_text):
                if token is None:
                    logging.error("LLM returned None token")
                    break
                if self.assistant.interrupt_event.is_set():
                    logging.debug("Conversation interrupted")
                    self.tts.clear_queue()
                    break

                token_count += 1
                sentence_buffer += token

                if any(p in token for p in SENTENCE_END_PUNCTUATION):
                    sentence = sentence_buffer.strip()
                    if sentence:
                        logging.debug(f"Queuing sentence for TTS: '{sentence[:50]}...'")
                        self.tts.speak(sentence)
                    sentence_buffer = ""
        finally:
            # Restore original system prompt after the one-shot mode.
            if augmented_system != original_system:
                self.llm.messages[0]["content"] = original_system

            if sentence_buffer.strip() and not self.assistant.interrupt_event.is_set():
                logging.debug(
                    f"Queuing final buffer for TTS: '{sentence_buffer.strip()}'"
                )
                self.tts.speak(sentence_buffer.strip())

            logging.debug("Waiting for TTS to complete")
            self.tts.queue.join()

            llm_duration = time.time() - llm_start
            logging.debug(
                f"LLM streaming completed in {llm_duration:.2f}s ({token_count} tokens)"
            )
