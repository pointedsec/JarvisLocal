import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

import pytest

from voice_assistant.modes.manager import ModeManager
from voice_assistant.modes.registry import ModeConfig, ModeRegistry


@pytest.fixture
def config_path(tmp_path: Path) -> Path:
    path = tmp_path / "modes_config.yaml"
    path.write_text(
        """
modes:
  - name: "Manolo Lama"
    activate_phrases:
      - "modo manolo lama"
      - "manolo lama"
    prompt_augment: "IMPORTANTE: responde como Manolo Lama."
  - name: "Poeta"
    activate_phrases:
      - "modo poeta"
    prompt_augment: "Responde en verso."
""",
        encoding="utf-8",
    )
    return path


def test_detect_and_activate(config_path: Path) -> None:
    manager = ModeManager(ModeRegistry(config_path))
    assert manager.active_mode is None

    assert manager.detect_and_activate("Activa el modo Manolo Lama, por favor") is True
    assert manager.active_mode is not None
    assert manager.active_mode.name == "Manolo Lama"
    assert isinstance(manager.active_mode, ModeConfig)


def test_apply_and_clear_one_shot(config_path: Path) -> None:
    manager = ModeManager(ModeRegistry(config_path))
    manager.detect_and_activate("modo manolo lama")

    system_prompt = "Eres un asistente."
    augmented = manager.apply_and_clear(system_prompt, "cuéntame algo")

    assert manager.active_mode is None
    assert augmented.startswith("IMPORTANTE: responde como Manolo Lama.")
    assert system_prompt in augmented
    assert augmented.endswith("IMPORTANTE: responde como Manolo Lama.")


def test_no_match(config_path: Path) -> None:
    manager = ModeManager(ModeRegistry(config_path))
    assert manager.detect_and_activate("¿Qué hora es?") is False
    assert manager.active_mode is None


def test_apply_without_active_mode(config_path: Path) -> None:
    manager = ModeManager(ModeRegistry(config_path))
    system_prompt = "Eres un asistente."
    assert manager.apply_and_clear(system_prompt, "hola") is system_prompt


def test_missing_config_file(tmp_path: Path) -> None:
    missing = tmp_path / "missing.yaml"
    manager = ModeManager(ModeRegistry(missing))
    assert manager.detect_and_activate("modo manolo lama") is False
    assert manager.active_mode is None


def test_normalize_text_accent_and_case_fold(config_path: Path) -> None:
    manager = ModeManager(ModeRegistry(config_path))
    assert manager.normalize_text("MÓDO MAÑolo LÁMA.") == "modo manolo lama"
