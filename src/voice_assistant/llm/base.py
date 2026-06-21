from __future__ import annotations

import gc
import logging
from abc import ABC, abstractmethod
from typing import Any

from ..constants import MAX_HISTORY_MESSAGES
from ..web_search import (
    MANOLO_LAMA_STYLE,
    format_search_results,
    is_football_query,
    needs_web_search,
    web_search,
)


class BaseLLMHandler(ABC):
    """Shared base class for LLM handlers."""

    def __init__(self, client: Any, args: Any):
        self.client = client
        self.args = args
        self.messages: list[dict[str, str]] = []
        self.reset_history()

    def reset_history(self):
        """Reset the conversation history, keeping only the system prompt."""
        self.messages = [{"role": "system", "content": self.args.system_prompt}]

    def _build_augmented_prompt(self, user_text: str) -> str:
        """
        Augments the user prompt with web search results and/or football style
        instructions when needed.

        Returns the (possibly augmented) user text to send to the LLM.
        """
        parts = []

        # Check if the query is football-related
        if is_football_query(user_text):
            logging.info("Football query detected — activating Manolo Lama mode")
            parts.append(MANOLO_LAMA_STYLE)

        # Check if the query needs current information from the internet
        if needs_web_search(user_text):
            logging.info("Query may need current info — performing web search")
            results = web_search(user_text)
            if results:
                context = format_search_results(results)
                parts.append(context)
                logging.debug(f"Web search context added ({len(results)} results)")
            else:
                logging.debug("No web search results found")

        if parts:
            # Prepend the augmented context to the user text
            return "\n\n".join(parts) + "\n\n" + user_text

        return user_text

    def _prune_history(self):
        """More aggressive history management.

        Keep the system prompt (index 0) plus the most recent
        MAX_HISTORY_MESSAGES user/assistant pairs and force garbage
        collection after any prune.
        """
        max_pairs = MAX_HISTORY_MESSAGES

        if len(self.messages) > (max_pairs * 2 + 1):
            # Keep system prompt (index 0)
            system_prompt = self.messages[0]
            # Keep only recent messages
            recent = self.messages[-(max_pairs * 2) :]
            self.messages = [system_prompt] + recent

            # Force garbage collection after major prune
            gc.collect()

    @abstractmethod
    def chat_stream(self, user_text: str):
        """Yields tokens from the LLM response."""
        ...
