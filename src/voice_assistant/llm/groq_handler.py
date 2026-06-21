from __future__ import annotations

import logging

from .base import BaseLLMHandler


class GroqHandler(BaseLLMHandler):
    """LLM handler that uses the Groq API for fast cloud inference."""

    def __init__(self, client, args):
        super().__init__(client, args)
        self.total_prompt_tokens = 0
        self.total_completion_tokens = 0

    def chat_stream(self, user_text: str):
        """Yields tokens from the Groq API response."""
        augmented_text = self._build_augmented_prompt(user_text)
        self.messages.append({"role": "user", "content": augmented_text})
        self._prune_history()

        full_response = ""
        try:
            prompt_tokens = sum(len(m["content"]) // 4 for m in self.messages)
            stream = self.client.chat.completions.create(
                model=self.args.groq_model,
                messages=self.messages,
                stream=True,
            )
            for chunk in stream:
                token = chunk.choices[0].delta.content or ""
                full_response += token
                yield token

            completion_tokens = len(full_response) // 4
            self.total_prompt_tokens += prompt_tokens
            self.total_completion_tokens += completion_tokens
            logging.info(
                f"[Groq tokens] prompt≈{prompt_tokens} completion≈{completion_tokens} "
                f"total≈{prompt_tokens + completion_tokens} | "
                f"acumulado≈{self.total_prompt_tokens + self.total_completion_tokens}"
            )

            self.messages.append({"role": "assistant", "content": full_response})

        except Exception as e:
            logging.error(f"Groq Error: {e}")
            if self.messages and self.messages[-1]["role"] == "user":
                self.messages.pop()
            yield None
