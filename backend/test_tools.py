import os
import unittest
from unittest.mock import MagicMock, patch

os.environ["LANGSMITH_TRACING"] = "false"
os.environ["LANGCHAIN_TRACING_V2"] = "false"

import requests

from tools import (
    ALL_TOOLS,
    calculate,
    calculator,
    convert_currency,
    convert_units,
    get_current_datetime,
    get_weather,
    solve_equation,
    text_statistics,
    web_search,
)


class ToolTests(unittest.TestCase):
    def test_all_tools_registered(self):
        names = {t.name for t in ALL_TOOLS}
        self.assertEqual(
            names,
            {
                "calculator",
                "solve_equation",
                "text_statistics",
                "get_current_datetime",
                "convert_units",
                "convert_currency",
                "get_weather",
                "web_search",
            },
        )

    def test_calculator_arithmetic_and_scientific(self):
        self.assertEqual(calculate("(25 * 4) + 10"), 110)
        self.assertEqual(calculate("2^8"), 256)
        self.assertEqual(calculate("sqrt(144) + factorial(5)"), 132.0)
        self.assertAlmostEqual(calculate("sin(pi / 2) + log10(100)"), 3.0)
        self.assertEqual(calculate("round(3.14159, 2)"), 3.14)

    def test_calculator_safety_rejections(self):
        for bad in ["__import__('os').system('echo hi')", "open('x')", "10**101", "sqrt(-1)"]:
            res = calculator.invoke({"expression": bad})
            self.assertTrue(res.startswith("Invalid expression:"), f"Unexpected pass for {bad}: {res}")

    def test_solve_equation(self):
        self.assertEqual(solve_equation.invoke({"equation": "2x + 5 = 15"}), "x = 5")
        self.assertEqual(solve_equation.invoke({"equation": "x^2 - 5x + 6 = 0"}), "x = 2, 3")
        self.assertIn("unsupported characters", solve_equation.invoke({"equation": "__import__('os') = 1"}))
        self.assertIn("Invalid variable name", solve_equation.invoke({"equation": "x = 1", "variable": "pi"}))

    def test_text_statistics(self):
        res = text_statistics.invoke({"text": "Hello world. How are you?"})
        self.assertEqual(res, "Words: 5, Characters: 25, Sentences: 2")

    def test_get_current_datetime(self):
        res = get_current_datetime.invoke({"timezone": "IST", "convert_to_timezone": "America/New_York"})
        self.assertIn("Asia/Kolkata:", res)
        self.assertIn("America/New_York:", res)
        self.assertIn("Time difference", res)
        self.assertIn("Unknown timezone", get_current_datetime.invoke({"timezone": "Invalid/Zone"}))

    def test_convert_units(self):
        self.assertEqual(convert_units.invoke({"value": 5, "from_unit": "km", "to_unit": "miles"}), "5 km = 3.10686 mi")
        self.assertEqual(convert_units.invoke({"value": 100, "from_unit": "C", "to_unit": "F"}), "100 C = 212 F")
        self.assertEqual(convert_units.invoke({"value": 2, "from_unit": "gb", "to_unit": "mb"}), "2 gb = 2000 mb")
        self.assertIn("incompatible", convert_units.invoke({"value": 5, "from_unit": "km", "to_unit": "kg"}))

    @patch("tools.requests.get")
    def test_convert_currency_primary_and_fallback(self, mock_get):
        primary_resp = MagicMock(ok=True)
        primary_resp.json.return_value = {"date": "2026-12-10", "rates": {"INR": 92.5}}
        mock_get.return_value = primary_resp

        res = convert_currency.invoke({"amount": 10, "from_currency": "usd", "to_currency": "inr"})
        self.assertIn("925.00 INR", res)

        # Fallback to open.er-api when frankfurter returns non-ok
        fallback_first = MagicMock(ok=False)
        fallback_second = MagicMock(ok=True)
        fallback_second.json.return_value = {"rates": {"AED": 3.6725}}
        mock_get.side_effect = [fallback_first, fallback_second]

        res2 = convert_currency.invoke({"amount": 100, "from_currency": "USD", "to_currency": "AED"})
        self.assertIn("367.25 AED", res2)

    @patch("tools.requests.get")
    def test_get_weather(self, mock_get):
        geo_resp = MagicMock()
        geo_resp.json.return_value = {
            "results": [{"name": "Bengaluru", "admin1": "Karnataka", "country": "India", "latitude": 12.97, "longitude": 77.59}]
        }
        forecast_resp = MagicMock()
        forecast_resp.json.return_value = {
            "current": {
                "temperature_2m": 25.4,
                "apparent_temperature": 26.0,
                "relative_humidity_2m": 60,
                "weather_code": 2,
                "wind_speed_10m": 12.5,
            },
            "daily": {
                "time": ["2026-12-11", "2026-12-12"],
                "temperature_2m_min": [17.0, 16.5],
                "temperature_2m_max": [27.0, 26.8],
                "precipitation_probability_max": [10, 20],
            },
        }
        mock_get.side_effect = [geo_resp, forecast_resp]

        res = get_weather.invoke({"city": "Bengaluru"})
        self.assertIn("Weather for Bengaluru, Karnataka, India:", res)
        self.assertIn("Partly cloudy, 25.4°C", res)
        self.assertIn("3-day forecast:", res)

        mock_get.side_effect = requests.RequestException("network down")
        err = get_weather.invoke({"city": "Bengaluru"})
        self.assertIn("Unable to fetch weather data", err)

    @patch("tools.DDGS")
    def test_web_search(self, mock_ddgs):
        mock_ddgs.return_value.text.return_value = [
            {"title": "FastAPI Docs", "href": "https://fastapi.tiangolo.com", "body": "Modern web framework."}
        ]
        res = web_search.invoke({"query": "FastAPI", "max_results": 3})
        self.assertIn("1. FastAPI Docs", res)
        self.assertIn("https://fastapi.tiangolo.com", res)


if __name__ == "__main__":
    unittest.main()
