from __future__ import annotations

import importlib
import logging
import pkgutil
from typing import Any, List, Optional

from .base import CommandBase


class CommandRegistry:
    """Keeps a collection of ``CommandBase`` subclasses and routes text to them."""

    def __init__(self) -> None:
        self._commands: List[CommandBase] = []

    def register(self, command: CommandBase) -> None:
        """Add a command instance to the registry."""
        if not isinstance(command, CommandBase):
            raise TypeError(
                f"Expected CommandBase instance, got {type(command).__name__}"
            )
        self._commands.append(command)
        logging.debug(
            f"[CommandRegistry] Registered {command.name} (priority {command.priority})"
        )

    def try_handle(self, ctx: Any, text: str) -> bool:
        """Iterate commands by priority and run the first one that matches."""
        for command in sorted(
            self._commands, key=lambda cmd: cmd.priority, reverse=True
        ):
            try:
                if command.match(text):
                    logging.debug(f"[CommandRegistry] {command.name} matched '{text}'")
                    if command.execute(ctx):
                        return True
            except Exception:
                logging.exception(
                    f"[CommandRegistry] {command.name} failed for '{text}'"
                )
        return False

    def discover(self, package: Optional[str] = None) -> None:
        """Auto-import every module in *package* and register concrete commands."""
        if package is None:
            package = __package__
        if package is None:
            raise RuntimeError("Cannot discover commands without a package name")

        module = importlib.import_module(package)
        package_path = getattr(module, "__path__", [])
        if not package_path:
            return

        for _finder, modname, _ispkg in pkgutil.iter_modules(package_path):
            full_name = f"{package}.{modname}"
            try:
                importlib.import_module(full_name)
            except Exception:
                logging.exception(
                    f"[CommandRegistry] Could not import command module {full_name}"
                )

        for cls in CommandBase.__subclasses__():
            if not getattr(cls, "__abstractmethods__", None):
                self.register(cls())
