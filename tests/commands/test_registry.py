"""Tests for the command registry."""

import os
import sys
import unittest
from unittest.mock import MagicMock

sys.path.insert(
    0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "src"))
)

from voice_assistant.commands import CommandBase, CommandRegistry


class AlwaysTrueCommand(CommandBase):
    name = "always_true"
    priority = 10

    def match(self, text: str) -> bool:
        return True

    def execute(self, ctx) -> bool:
        return True


class AlwaysFalseMatchCommand(CommandBase):
    name = "always_false_match"
    priority = 20

    def match(self, text: str) -> bool:
        return False

    def execute(self, ctx) -> bool:
        return True


class HighPriorityFailingCommand(CommandBase):
    name = "high_failing"
    priority = 100

    def match(self, text: str) -> bool:
        return True

    def execute(self, ctx) -> bool:
        return False


class TestCommandRegistry(unittest.TestCase):
    def test_register_and_handle(self):
        registry = CommandRegistry()
        registry.register(AlwaysTrueCommand())

        ctx = MagicMock()
        self.assertTrue(registry.try_handle(ctx, "anything"))

    def test_priority_ordering(self):
        registry = CommandRegistry()
        registry.register(AlwaysTrueCommand())
        registry.register(HighPriorityFailingCommand())

        ctx = MagicMock()
        # High priority matches but fails; lower priority should run and succeed.
        self.assertTrue(registry.try_handle(ctx, "text"))

    def test_no_command_handles(self):
        registry = CommandRegistry()
        registry.register(AlwaysFalseMatchCommand())

        ctx = MagicMock()
        self.assertFalse(registry.try_handle(ctx, "text"))

    def test_register_invalid_type(self):
        registry = CommandRegistry()
        with self.assertRaises(TypeError):
            registry.register("not a command")

    def test_discover_loads_commands(self):
        registry = CommandRegistry()
        registry.discover("voice_assistant.commands")

        names = {cmd.name for cmd in registry._commands}
        self.assertIn("voice_trigger", names)
        self.assertIn("timer", names)
        self.assertIn("music", names)
        self.assertIn("lights", names)
        self.assertIn("weather", names)
        self.assertIn("exit", names)
        self.assertIn("chat_reset", names)

    def test_discover_without_arguments(self):
        registry = CommandRegistry()
        registry.discover()

        names = {cmd.name for cmd in registry._commands}
        self.assertIn("timer", names)
        self.assertIn("music", names)


if __name__ == "__main__":
    unittest.main()
