import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

import pytest

from voice_assistant.modes.registry import ModeConfig, ModeRegistry


@pytest.fixture
def sample_config(tmp_path: Path) -> Path:
    config_path = tmp_path / "modes_config.yaml"
    config_path.write_text(
        """
modes:
  - name: "Manolo Lama"
    activate_phrases:
      - "modo manolo lama"
      - "manolo lama"
    prompt_augment: "Responde como Manolo Lama."
  - name: "Poeta"
    activate_phrases:
      - "modo poeta"
    prompt_augment: "Responde en verso."
    deactivate_phrases:
      - "basta"
""",
        encoding="utf-8",
    )
    return config_path


def test_load_modes_from_yaml(sample_config: Path) -> None:
    registry = ModeRegistry(sample_config)
    modes = registry.load_modes()

    assert len(modes) == 2
    assert all(isinstance(m, ModeConfig) for m in modes)

    manolo = modes[0]
    assert manolo.name == "Manolo Lama"
    assert "modo manolo lama" in manolo.activate_phrases
    assert "manolo lama" in manolo.activate_phrases
    assert "Responde como Manolo Lama." in manolo.prompt_augment

    poeta = modes[1]
    assert poeta.name == "Poeta"
    assert poeta.deactivate_phrases == ["basta"]


def test_load_modes_missing_file(tmp_path: Path) -> None:
    missing = tmp_path / "does_not_exist.yaml"
    registry = ModeRegistry(missing)
    assert registry.load_modes() == []
