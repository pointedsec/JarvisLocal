from __future__ import annotations

import logging

from .base import BaseLLMHandler


class OllamaHandler(BaseLLMHandler):
    """LLM handler that uses a local Ollama instance."""

    def chat_stream(self, user_text: str):
        """Yields tokens from the Ollama response."""
        augmented_text = self._build_augmented_prompt(user_text)
        self.messages.append({"role": "user", "content": augmented_text})
        self._prune_history()

        full_response = ""
        try:
            stream = self.client.chat(
                model=self.args.ollama_model, messages=self.messages, stream=True
            )
            for chunk in stream:
                token = chunk.get("message", {}).get("content", "")
                full_response += token
                yield token

            self.messages.append({"role": "assistant", "content": full_response})

        except Exception as e:
            logging.error(f"Ollama Error: {e}")
            # Rollback user message on failure
            if self.messages and self.messages[-1]["role"] == "user":
                self.messages.pop()
            yield None
