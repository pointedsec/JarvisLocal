from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class CommandBase(ABC):
    """Abstract base class for voice commands.

    Subclasses define a ``name``, an optional ``priority`` (higher values run
    first), and implement ``match`` / ``execute``.
    """

    name: str = "base"
    priority: int = 0

    @abstractmethod
    def match(self, text: str) -> bool:
        """Return True if this command should handle *text*."""
        ...

    @abstractmethod
    def execute(self, ctx: Any) -> bool:
        """Run the command using the assistant object *ctx*.

        Return True on success. Returning False lets the registry keep trying
        other commands.
        """
        ...

    def __repr__(self) -> str:
        return f"<{self.__class__.__name__} name={self.name} priority={self.priority}>"
