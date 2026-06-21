import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from voice_assistant.modes.base import ModeBase


class _TestMode(ModeBase):
    name = "Test Mode"
    activate_phrases = ["modo test", "prueba"]
    deactivate_phrases = ["salir"]
    style_instruction = "Responde como un robot de prueba."


class _PlainMode(ModeBase):
    name = "Plain"
    activate_phrases = ["plain"]


def test_matches_activation_case_and_accent_insensitive():
    mode = _TestMode()
    assert mode.matches_activation("Activa el MODO TÉST") is True


def test_matches_activation_with_punctuation():
    mode = _TestMode()
    assert mode.matches_activation("Esto es una prueba, ¿vale?") is True


def test_no_match():
    mode = _TestMode()
    assert mode.matches_activation("Nada por aquí") is False


def test_augment_prompt_wraps_instruction():
    mode = _TestMode()
    original = "Eres un asistente útil."
    augmented = mode.augment_prompt(original, "hola")
    assert augmented.startswith(mode.style_instruction)
    assert augmented.endswith(mode.style_instruction)
    assert original in augmented


def test_augment_prompt_returns_original_without_instruction():
    mode = _PlainMode()
    original = "Eres un asistente útil."
    assert mode.augment_prompt(original, "hola") is original
