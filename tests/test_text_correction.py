import unittest

from voice_assistant.text_correction import (
    FuzzyEntityCorrector,
    _levenshtein,
    _normalize,
)


class TestLevenshtein(unittest.TestCase):
    def test_identical(self):
        self.assertEqual(_levenshtein("victor", "victor"), 0)

    def test_one_insertion(self):
        self.assertEqual(_levenshtein("victor", "vistor"), 1)

    def test_one_deletion(self):
        self.assertEqual(_levenshtein("comandante", "comendante"), 1)

    def test_substitution(self):
        self.assertEqual(_levenshtein("rodrigo", "rodrgo"), 1)


class TestNormalize(unittest.TestCase):
    def test_lowercase_and_accent_fold(self):
        self.assertEqual(_normalize("VíctOr"), "victor")

    def test_strips_punctuation(self):
        self.assertEqual(_normalize("¡Víctor!"), "victor")


class TestFuzzyEntityCorrector(unittest.TestCase):
    def setUp(self):
        self.corrector = FuzzyEntityCorrector(
            ["Victor", "Rodrigo", "Alberto", "Bragado", "Topo", "Elvira", "Varo"],
            max_distance=2,
            min_word_length=3,
        )

    def test_corrects_victor_typo(self):
        self.assertEqual(self.corrector.correct("vistor"), "Victor")

    def test_corrects_comandante_typo(self):
        corrector = FuzzyEntityCorrector(["comandante"], max_distance=2)
        self.assertEqual(corrector.correct("comendante"), "comandante")

    def test_keeps_known_entities(self):
        self.assertEqual(self.corrector.correct("Victor"), "Victor")

    def test_keeps_unrelated_words(self):
        self.assertEqual(self.corrector.correct("hola que tal"), "hola que tal")

    def test_preserves_spacing(self):
        text = "vistor  y  rodrigo"
        self.assertEqual(self.corrector.correct(text), "Victor  y  Rodrigo")

    def test_short_words_not_corrected(self):
        corrector = FuzzyEntityCorrector(["Topo"], max_distance=2, min_word_length=4)
        self.assertEqual(corrector.correct("top"), "top")

    def test_distance_ratio_limits_long_words(self):
        corrector = FuzzyEntityCorrector(
            ["Atlético de Madrid"], max_distance=2, distance_ratio=0.34
        )
        # Two errors in a long word is within the ratio cap.
        self.assertEqual(corrector.correct("Atletico de Madridd"), "Atlético de Madrid")

    def test_empty_entities_returns_text(self):
        corrector = FuzzyEntityCorrector([])
        self.assertEqual(corrector.correct("vistor"), "vistor")


if __name__ == "__main__":
    unittest.main()
