"""
Tests for BaseLLMHandler shared behavior.
"""

from __future__ import annotations

import argparse
import os
import sys
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(
    0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "src"))
)

from voice_assistant.constants import MAX_HISTORY_MESSAGES
from voice_assistant.llm import BaseLLMHandler


class ConcreteHandler(BaseLLMHandler):
    """Concrete implementation for testing the shared base class."""

    def chat_stream(self, user_text: str):
        yield "token"


class TestBaseHandlerSharedLogic(unittest.TestCase):
    """Tests that _build_augmented_prompt and _prune_history are shared."""

    def setUp(self):
        self.mock_client = MagicMock()
        self.args = argparse.Namespace(
            system_prompt="You are a helpful assistant.", ollama_model="test_model"
        )
        self.handler = ConcreteHandler(self.mock_client, self.args)

    def test_initialization_sets_system_prompt(self):
        self.assertEqual(len(self.handler.messages), 1)
        self.assertEqual(self.handler.messages[0]["role"], "system")
        self.assertEqual(self.handler.messages[0]["content"], self.args.system_prompt)

    def test_reset_history(self):
        self.handler.messages.append({"role": "user", "content": "Hello"})
        self.handler.reset_history()
        self.assertEqual(len(self.handler.messages), 1)
        self.assertEqual(self.handler.messages[0]["role"], "system")

    @patch("voice_assistant.llm.base.is_football_query", return_value=False)
    @patch("voice_assistant.llm.base.needs_web_search", return_value=False)
    def test_build_augmented_prompt_no_augmentation(
        self, mock_needs_search, mock_is_football
    ):
        user_text = "¿Cuánto es 2 + 2?"
        result = self.handler._build_augmented_prompt(user_text)
        self.assertEqual(result, user_text)

    @patch("voice_assistant.llm.base.is_football_query", return_value=True)
    @patch("voice_assistant.llm.base.needs_web_search", return_value=False)
    def test_build_augmented_prompt_football(self, mock_needs_search, mock_is_football):
        user_text = "¿Cómo quedó el Atleti?"
        result = self.handler._build_augmented_prompt(user_text)
        self.assertIn("Manolo Lama", result)
        self.assertIn(user_text, result)

    @patch("voice_assistant.llm.base.web_search")
    @patch("voice_assistant.llm.base.is_football_query", return_value=False)
    @patch("voice_assistant.llm.base.needs_web_search", return_value=True)
    def test_build_augmented_prompt_web_search(
        self, mock_needs_search, mock_is_football, mock_web_search
    ):
        mock_web_search.return_value = [
            {"title": "Result", "body": "Info", "href": "https://example.com"}
        ]
        user_text = "¿Qué pasó ayer?"
        result = self.handler._build_augmented_prompt(user_text)
        self.assertIn("[Resultados de búsqueda en internet]:", result)
        self.assertIn(user_text, result)

    @patch("voice_assistant.llm.base.gc.collect")
    def test_prune_history_trims_excess_messages(self, mock_gc):
        for i in range(MAX_HISTORY_MESSAGES + 5):
            self.handler.messages.append({"role": "user", "content": f"User {i}"})
            self.handler.messages.append({"role": "assistant", "content": f"Bot {i}"})

        self.handler._prune_history()

        expected = MAX_HISTORY_MESSAGES * 2 + 1
        self.assertEqual(len(self.handler.messages), expected)
        self.assertEqual(self.handler.messages[0]["role"], "system")
        mock_gc.assert_called_once()

    def test_prune_history_no_op_when_within_limit(self):
        self.handler.messages.append({"role": "user", "content": "Hi"})
        self.handler.messages.append({"role": "assistant", "content": "Hello"})

        self.handler._prune_history()

        self.assertEqual(len(self.handler.messages), 3)


if __name__ == "__main__":
    unittest.main()
