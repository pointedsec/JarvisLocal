"""Tests for the weather command."""

import os
import sys
import unittest
from unittest.mock import MagicMock

sys.path.insert(
    0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "src"))
)

from voice_assistant.commands.weather import WeatherCommand


class TestWeatherCommand(unittest.TestCase):
    def _make_ctx(self):
        ctx = MagicMock()
        ctx.weather = MagicMock()
        ctx.tts = MagicMock()
        return ctx

    def test_weather_query(self):
        ctx = self._make_ctx()
        ctx.weather.get_current.return_value = {
            "temperature": 22,
            "description": "cielo despejado",
            "wind_speed": 10,
            "humidity": 45,
        }
        ctx.weather.format_response.return_value = (
            "22 grados, cielo despejado. "
            "Viento a 10 kilómetros por hora y humedad del 45 por ciento."
        )
        cmd = WeatherCommand()

        self.assertTrue(cmd.match("qué tiempo hace"))
        self.assertTrue(cmd.execute(ctx))

        ctx.weather.get_current.assert_called_once()
        ctx.tts.speak.assert_called_once_with(
            "22 grados, cielo despejado. "
            "Viento a 10 kilómetros por hora y humedad del 45 por ciento."
        )

    def test_weather_failure(self):
        ctx = self._make_ctx()
        ctx.weather.get_current.return_value = None
        cmd = WeatherCommand()

        self.assertTrue(cmd.match("cómo está el tiempo"))
        self.assertTrue(cmd.execute(ctx))

        ctx.tts.speak.assert_called_once_with(
            "No he podido obtener el tiempo. Sin conexión o Open-Meteo caído."
        )

    def test_no_match(self):
        cmd = WeatherCommand()
        self.assertFalse(cmd.match("pon música"))


if __name__ == "__main__":
    unittest.main()
