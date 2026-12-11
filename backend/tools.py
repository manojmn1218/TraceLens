import ast
import math
import operator
import re
from datetime import datetime
from zoneinfo import ZoneInfo, available_timezones

import requests
from ddgs import DDGS
from langchain.tools import tool

_HTTP_TIMEOUT_SECONDS = 8

_BINARY_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Pow: operator.pow,
    ast.Mod: operator.mod,
}

_UNARY_OPERATORS = {
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}

_MATH_CONSTANTS = {
    "pi": math.pi,
    "e": math.e,
    "tau": math.tau,
}


def _safe_factorial(value: int | float) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        if isinstance(value, float) and value.is_integer():
            value = int(value)
        else:
            raise ValueError("factorial() requires an integer.")
    if value < 0 or value > 170:
        raise ValueError("factorial() argument must be between 0 and 170.")
    return math.factorial(value)


def _safe_log(value: float, base: float | None = None) -> float:
    return math.log(value) if base is None else math.log(value, base)


def _safe_round(value: float, digits: int | float = 0) -> int | float:
    if isinstance(digits, float) and digits.is_integer():
        digits = int(digits)
    if not isinstance(digits, int) or abs(digits) > 12:
        raise ValueError("round() digits must be a small integer.")
    return round(value) if digits == 0 else round(value, digits)


_MATH_FUNCTIONS = {
    "sqrt": (math.sqrt, 1, 1),
    "abs": (abs, 1, 1),
    "round": (_safe_round, 1, 2),
    "floor": (math.floor, 1, 1),
    "ceil": (math.ceil, 1, 1),
    "sin": (math.sin, 1, 1),
    "cos": (math.cos, 1, 1),
    "tan": (math.tan, 1, 1),
    "asin": (math.asin, 1, 1),
    "acos": (math.acos, 1, 1),
    "atan": (math.atan, 1, 1),
    "log": (_safe_log, 1, 2),
    "log10": (math.log10, 1, 1),
    "log2": (math.log2, 1, 1),
    "exp": (math.exp, 1, 1),
    "pow": (pow, 2, 2),
    "min": (min, 1, 20),
    "max": (max, 1, 20),
    "factorial": (_safe_factorial, 1, 1),
}

_TIMEZONE_ALIASES = {
    "UTC": "UTC",
    "GMT": "Europe/London",
    "BST": "Europe/London",
    "UK": "Europe/London",
    "LONDON": "Europe/London",
    "IST": "Asia/Kolkata",
    "INDIA": "Asia/Kolkata",
    "KOLKATA": "Asia/Kolkata",
    "EST": "America/New_York",
    "EDT": "America/New_York",
    "NEW YORK": "America/New_York",
    "CST": "America/Chicago",
    "CDT": "America/Chicago",
    "MST": "America/Denver",
    "MDT": "America/Denver",
    "PST": "America/Los_Angeles",
    "PDT": "America/Los_Angeles",
    "CET": "Europe/Berlin",
    "CEST": "Europe/Berlin",
    "JST": "Asia/Tokyo",
    "JAPAN": "Asia/Tokyo",
    "TOKYO": "Asia/Tokyo",
    "SGT": "Asia/Singapore",
    "SINGAPORE": "Asia/Singapore",
    "GST": "Asia/Dubai",
    "DUBAI": "Asia/Dubai",
    "AEST": "Australia/Sydney",
    "AEDT": "Australia/Sydney",
    "SYDNEY": "Australia/Sydney",
}

_TIMEZONE_LOOKUP = {name.lower(): name for name in available_timezones()}

_UNIT_ALIASES = {
    "mm": "mm", "millimeter": "mm", "millimeters": "mm", "millimetre": "mm", "millimetres": "mm",
    "cm": "cm", "centimeter": "cm", "centimeters": "cm", "centimetre": "cm", "centimetres": "cm",
    "m": "m", "meter": "m", "meters": "m", "metre": "m", "metres": "m",
    "km": "km", "kilometer": "km", "kilometers": "km", "kilometre": "km", "kilometres": "km",
    "in": "in", "inch": "in", "inches": "in",
    "ft": "ft", "foot": "ft", "feet": "ft",
    "yd": "yd", "yard": "yd", "yards": "yd",
    "mi": "mi", "mile": "mi", "miles": "mi",
    "mg": "mg", "milligram": "mg", "milligrams": "mg",
    "g": "g", "gram": "g", "grams": "g",
    "kg": "kg", "kilogram": "kg", "kilograms": "kg",
    "t": "t", "tonne": "t", "tonnes": "t", "metric_ton": "t", "metric ton": "t",
    "oz": "oz", "ounce": "oz", "ounces": "oz",
    "lb": "lb", "lbs": "lb", "pound": "lb", "pounds": "lb",
    "c": "c", "°c": "c", "celsius": "c", "centigrade": "c",
    "f": "f", "°f": "f", "fahrenheit": "f",
    "k": "k", "kelvin": "k",
    "b": "b", "byte": "b", "bytes": "b",
    "kb": "kb", "kilobyte": "kb", "kilobytes": "kb",
    "mb": "mb", "megabyte": "mb", "megabytes": "mb",
    "gb": "gb", "gigabyte": "gb", "gigabytes": "gb",
    "tb": "tb", "terabyte": "tb", "terabytes": "tb",
    "kib": "kib", "mib": "mib", "gib": "gib", "tib": "tib",
    "ms": "ms", "millisecond": "ms", "milliseconds": "ms",
    "s": "s", "sec": "s", "secs": "s", "second": "s", "seconds": "s",
    "min": "min", "mins": "min", "minute": "min", "minutes": "min",
    "h": "hr", "hr": "hr", "hrs": "hr", "hour": "hr", "hours": "hr",
    "day": "day", "days": "day",
    "week": "week", "weeks": "week",
    "m/s": "m/s", "mps": "m/s",
    "km/h": "km/h", "kmh": "km/h", "kph": "km/h",
    "mph": "mph",
    "knot": "knot", "knots": "knot", "kt": "knot",
    "ml": "ml", "milliliter": "ml", "milliliters": "ml", "millilitre": "ml", "millilitres": "ml",
    "l": "l", "liter": "l", "liters": "l", "litre": "l", "litres": "l",
    "gal": "gal", "gallon": "gal", "gallons": "gal",
    "m2": "m2", "sqm": "m2", "sq m": "m2",
    "ft2": "ft2", "sqft": "ft2", "sq ft": "ft2",
    "acre": "acre", "acres": "acre",
    "ha": "hectare", "hectare": "hectare", "hectares": "hectare",
}

_UNIT_FACTORS = {
    "mm": ("length", 0.001),
    "cm": ("length", 0.01),
    "m": ("length", 1.0),
    "km": ("length", 1000.0),
    "in": ("length", 0.0254),
    "ft": ("length", 0.3048),
    "yd": ("length", 0.9144),
    "mi": ("length", 1609.344),
    "mg": ("mass", 1e-6),
    "g": ("mass", 0.001),
    "kg": ("mass", 1.0),
    "t": ("mass", 1000.0),
    "oz": ("mass", 0.028349523125),
    "lb": ("mass", 0.45359237),
    "b": ("data", 1.0),
    "kb": ("data", 1_000.0),
    "mb": ("data", 1_000_000.0),
    "gb": ("data", 1_000_000_000.0),
    "tb": ("data", 1_000_000_000_000.0),
    "kib": ("data", 1024.0),
    "mib": ("data", 1024.0**2),
    "gib": ("data", 1024.0**3),
    "tib": ("data", 1024.0**4),
    "ms": ("time", 0.001),
    "s": ("time", 1.0),
    "min": ("time", 60.0),
    "hr": ("time", 3600.0),
    "day": ("time", 86400.0),
    "week": ("time", 604800.0),
    "m/s": ("speed", 1.0),
    "km/h": ("speed", 1000.0 / 3600.0),
    "mph": ("speed", 1609.344 / 3600.0),
    "knot": ("speed", 1852.0 / 3600.0),
    "ml": ("volume", 0.001),
    "l": ("volume", 1.0),
    "gal": ("volume", 3.785411784),
    "m2": ("area", 1.0),
    "ft2": ("area", 0.09290304),
    "acre": ("area", 4046.8564224),
    "hectare": ("area", 10000.0),
}

_TEMPERATURE_UNITS = {"c", "f", "k"}

_WMO_WEATHER_CODES = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Dense drizzle",
    56: "Light freezing drizzle",
    57: "Dense freezing drizzle",
    61: "Slight rain",
    63: "Moderate rain",
    65: "Heavy rain",
    66: "Light freezing rain",
    67: "Heavy freezing rain",
    71: "Slight snowfall",
    73: "Moderate snowfall",
    75: "Heavy snowfall",
    77: "Snow grains",
    80: "Slight rain showers",
    81: "Moderate rain showers",
    82: "Violent rain showers",
    85: "Slight snow showers",
    86: "Heavy snow showers",
    95: "Thunderstorm",
    96: "Thunderstorm with slight hail",
    99: "Thunderstorm with heavy hail",
}

_ALLOWED_EQUATION_CHARS = re.compile(r"^[A-Za-z0-9_+\-*/^().= ,]+$")
_VALID_VARIABLE_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,15}$")
_RESERVED_EQUATION_NAMES = frozenset(
    {"pi", "e", "tau", "sqrt", "abs", "sin", "cos", "tan", "asin", "acos", "atan", "log", "exp"}
)


def _validate_numeric_result(result: object) -> int | float:
    if isinstance(result, complex):
        raise ValueError("Complex numbers are not supported.")
    if isinstance(result, float) and (math.isnan(result) or math.isinf(result)):
        raise ValueError("Result is undefined or infinite.")
    if abs(result) > 10**100:
        raise ValueError("Result is too large.")
    return result


def calculate(expression: str) -> int | float:
    """Safely evaluate arithmetic and scientific math expressions without eval()."""
    if not expression or len(expression) > 300:
        raise ValueError("Expression must be between 1 and 300 characters.")

    normalized = expression.strip().replace("^", "**")

    def evaluate(node: ast.AST) -> int | float:
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            if abs(node.value) > 10**12:
                raise ValueError("Number is too large.")
            return node.value

        if isinstance(node, ast.Name) and node.id in _MATH_CONSTANTS:
            return _MATH_CONSTANTS[node.id]

        if isinstance(node, ast.BinOp) and type(node.op) in _BINARY_OPERATORS:
            left = evaluate(node.left)
            right = evaluate(node.right)
            if isinstance(node.op, ast.Pow):
                if abs(right) > 100 or (abs(left) > 1000 and right > 30):
                    raise ValueError("Exponent is too large.")
            return _validate_numeric_result(_BINARY_OPERATORS[type(node.op)](left, right))

        if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPERATORS:
            return _validate_numeric_result(_UNARY_OPERATORS[type(node.op)](evaluate(node.operand)))

        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and not node.keywords:
            func_spec = _MATH_FUNCTIONS.get(node.func.id)
            if func_spec is None:
                raise ValueError(f"Unsupported function: {node.func.id}")
            fn, min_args, max_args = func_spec
            if not (min_args <= len(node.args) <= max_args):
                raise ValueError(f"Invalid argument count for {node.func.id}.")
            evaluated_args = [evaluate(arg) for arg in node.args]
            return _validate_numeric_result(fn(*evaluated_args))

        raise ValueError("Only arithmetic and supported math functions are allowed.")

    tree = ast.parse(normalized, mode="eval")
    return evaluate(tree.body)


@tool
def text_statistics(text: str) -> str:
    """Count words, characters, and sentences in a given text."""
    words = re.findall(r"\b[\w'-]+\b", text)
    sentences = [s for s in re.split(r"[.!?]+", text.strip()) if s.strip()]
    return (
        f"Words: {len(words)}, "
        f"Characters: {len(text)}, "
        f"Sentences: {len(sentences)}"
    )


@tool
def calculator(expression: str) -> str:
    """Evaluate arithmetic and scientific math expressions (e.g., '(25 * 4) + sqrt(144)', 'sin(pi / 2)')."""
    try:
        return str(calculate(expression))
    except (ValueError, TypeError, ZeroDivisionError, OverflowError, SyntaxError, ArithmeticError) as exc:
        return f"Invalid expression: {exc}"


@tool
def solve_equation(equation: str, variable: str = "x") -> str:
    """Solve an algebraic equation or expression for a variable, e.g., '2*x + 5 = 15' or 'x^2 - 5x + 6 = 0'."""
    cleaned = equation.strip()
    var_name = variable.strip() or "x"

    if not cleaned or len(cleaned) > 200:
        return "Equation must be between 1 and 200 characters."
    if "__" in cleaned or not _ALLOWED_EQUATION_CHARS.match(cleaned):
        return "Equation contains unsupported characters."
    if not _VALID_VARIABLE_NAME.match(var_name) or var_name in _RESERVED_EQUATION_NAMES:
        return "Invalid variable name."
    if cleaned.count("=") > 1:
        return "Equation can contain at most one '=' sign."

    try:
        import sympy as sp
        from sympy.parsing.sympy_parser import (
            convert_xor,
            implicit_multiplication_application,
            parse_expr,
            standard_transformations,
        )

        sym = sp.Symbol(var_name)
        allowed_locals = {
            var_name: sym,
            "pi": sp.pi,
            "e": sp.E,
            "sqrt": sp.sqrt,
            "abs": sp.Abs,
            "sin": sp.sin,
            "cos": sp.cos,
            "tan": sp.tan,
            "asin": sp.asin,
            "acos": sp.acos,
            "atan": sp.atan,
            "log": sp.log,
            "exp": sp.exp,
        }
        safe_globals = {
            "__builtins__": {},
            "Integer": sp.Integer,
            "Float": sp.Float,
            "Rational": sp.Rational,
            "Symbol": sp.Symbol,
        }
        transformations = standard_transformations + (
            implicit_multiplication_application,
            convert_xor,
        )

        def parse_side(side: str):
            return parse_expr(
                side.strip(),
                local_dict=allowed_locals,
                global_dict=safe_globals,
                transformations=transformations,
            )

        if "=" in cleaned:
            left_str, right_str = cleaned.split("=", 1)
            if not left_str.strip() or not right_str.strip():
                return "Both sides of '=' must be non-empty."
            target = sp.Eq(parse_side(left_str), parse_side(right_str))
        else:
            target = parse_side(cleaned)

        solutions = sp.solve(target, sym)
        if solutions is True:
            return f"Infinite solutions (identity for all {var_name})."
        if not solutions:
            return f"No solution found for {var_name}."

        formatted = []
        for sol in solutions[:10]:
            exact = str(sol)
            try:
                approx = complex(sol.evalf())
                if approx.imag == 0 and not sol.is_Integer:
                    formatted.append(f"{exact} (~{approx.real:.6g})")
                    continue
            except (TypeError, ValueError):
                pass
            formatted.append(exact)

        return f"{var_name} = {', '.join(formatted)}"
    except Exception as exc:
        return f"Could not solve equation: {exc}"


def _resolve_timezone(name: str) -> ZoneInfo:
    key = name.strip()
    if not key:
        return ZoneInfo("UTC")

    alias = _TIMEZONE_ALIASES.get(key.upper())
    if alias:
        return ZoneInfo(alias)

    canonical = _TIMEZONE_LOOKUP.get(key.lower())
    if canonical:
        return ZoneInfo(canonical)

    return ZoneInfo(key)


@tool
def get_current_datetime(timezone: str = "UTC", convert_to_timezone: str = "") -> str:
    """Get current date/time in a timezone (e.g., 'UTC', 'IST', 'Asia/Kolkata', 'America/New_York') and optionally compare with a second timezone."""
    try:
        primary_tz = _resolve_timezone(timezone)
    except Exception:
        return f"Unknown timezone '{timezone}'. Try an IANA name like 'Asia/Kolkata' or 'America/New_York'."

    now_primary = datetime.now(primary_tz)
    offset_primary = now_primary.strftime("%z")
    offset_fmt = f"{offset_primary[:3]}:{offset_primary[3:]}" if len(offset_primary) == 5 else offset_primary

    lines = [
        (
            f"{primary_tz.key}: {now_primary.strftime('%Y-%m-%d %H:%M:%S')} "
            f"({now_primary.strftime('%A, %I:%M %p')}, UTC{offset_fmt})"
        )
    ]

    if convert_to_timezone.strip():
        try:
            target_tz = _resolve_timezone(convert_to_timezone)
        except Exception:
            return f"Unknown target timezone '{convert_to_timezone}'."

        now_target = now_primary.astimezone(target_tz)
        offset_target = now_target.strftime("%z")
        target_offset_fmt = f"{offset_target[:3]}:{offset_target[3:]}" if len(offset_target) == 5 else offset_target
        diff_hours = (
            now_target.utcoffset().total_seconds() - now_primary.utcoffset().total_seconds()
        ) / 3600.0
        lines.append(
            f"{target_tz.key}: {now_target.strftime('%Y-%m-%d %H:%M:%S')} "
            f"({now_target.strftime('%A, %I:%M %p')}, UTC{target_offset_fmt})"
        )
        lines.append(f"Time difference ({target_tz.key} - {primary_tz.key}): {diff_hours:+.2f} hours")

    return "\n".join(lines)


def _convert_temperature(value: float, src: str, dst: str) -> float:
    if src == dst:
        return value
    celsius = value if src == "c" else (value - 32.0) * 5.0 / 9.0 if src == "f" else value - 273.15
    if dst == "c":
        return celsius
    if dst == "f":
        return celsius * 9.0 / 5.0 + 32.0
    return celsius + 273.15


@tool
def convert_units(value: float, from_unit: str, to_unit: str) -> str:
    """Convert a numeric value between units of length, mass, temperature, data, time, speed, volume, or area."""
    src = _UNIT_ALIASES.get(from_unit.strip().lower())
    dst = _UNIT_ALIASES.get(to_unit.strip().lower())

    if not src or not dst:
        return f"Unsupported unit conversion: '{from_unit}' to '{to_unit}'."

    if src in _TEMPERATURE_UNITS and dst in _TEMPERATURE_UNITS:
        converted = _convert_temperature(value, src, dst)
        return f"{value:g} {src.upper()} = {converted:.6g} {dst.upper()}"

    src_spec = _UNIT_FACTORS.get(src)
    dst_spec = _UNIT_FACTORS.get(dst)
    if not src_spec or not dst_spec or src_spec[0] != dst_spec[0]:
        return f"Cannot convert between incompatible units '{from_unit}' and '{to_unit}'."

    converted = value * src_spec[1] / dst_spec[1]
    return f"{value:g} {src} = {converted:.6g} {dst}"


@tool
def convert_currency(amount: float, from_currency: str, to_currency: str) -> str:
    """Convert an amount between two 3-letter currencies using live exchange rates (e.g., USD to INR)."""
    src = from_currency.strip().upper()
    dst = to_currency.strip().upper()

    if not re.fullmatch(r"[A-Z]{3}", src) or not re.fullmatch(r"[A-Z]{3}", dst):
        return "Currency codes must be 3 letters (e.g., USD, INR, EUR)."
    if amount < 0:
        return "Amount must be non-negative."
    if src == dst:
        return f"{amount:,.2f} {src} = {amount:,.2f} {dst} (rate: 1.0000)"

    try:
        resp = requests.get(
            "https://api.frankfurter.app/latest",
            params={"amount": 1, "from": src, "to": dst},
            timeout=_HTTP_TIMEOUT_SECONDS,
        )
        if resp.ok:
            data = resp.json()
            rate = data.get("rates", {}).get(dst)
            if isinstance(rate, (int, float)):
                converted = amount * rate
                date = data.get("date", "latest")
                return f"{amount:,.2f} {src} = {converted:,.2f} {dst} (1 {src} = {rate:.4f} {dst}, date: {date})"
    except requests.RequestException:
        pass

    try:
        resp = requests.get(
            f"https://open.er-api.com/v6/latest/{src}",
            timeout=_HTTP_TIMEOUT_SECONDS,
        )
        resp.raise_for_status()
        data = resp.json()
        rate = data.get("rates", {}).get(dst)
        if not isinstance(rate, (int, float)):
            return f"Currency rate unavailable for {src} -> {dst}."
        converted = amount * rate
        return f"{amount:,.2f} {src} = {converted:,.2f} {dst} (1 {src} = {rate:.4f} {dst})"
    except requests.RequestException as exc:
        return f"Unable to fetch live exchange rates: {exc}"


@tool
def get_weather(city: str) -> str:
    """Get current weather conditions and a 3-day forecast for a city."""
    query = city.strip()
    if not query:
        return "Please provide a city name."

    try:
        geo_resp = requests.get(
            "https://geocoding-api.open-meteo.com/v1/search",
            params={"name": query, "count": 1, "language": "en", "format": "json"},
            timeout=_HTTP_TIMEOUT_SECONDS,
        )
        geo_resp.raise_for_status()
        results = geo_resp.json().get("results") or []
        if not results:
            return f"Could not find location '{query}'."

        place = results[0]
        location_parts = [place.get("name"), place.get("admin1"), place.get("country")]
        location_label = ", ".join(part for part in location_parts if part)

        forecast_resp = requests.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": place["latitude"],
                "longitude": place["longitude"],
                "current": "temperature_2m,relative_humidity_2m,apparent_temperature,weather_code,wind_speed_10m",
                "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max",
                "timezone": "auto",
                "forecast_days": 3,
            },
            timeout=_HTTP_TIMEOUT_SECONDS,
        )
        forecast_resp.raise_for_status()
        forecast = forecast_resp.json()

        current = forecast.get("current", {})
        condition = _WMO_WEATHER_CODES.get(current.get("weather_code"), "Unknown")
        lines = [
            f"Weather for {location_label}:",
            (
                f"Current: {condition}, {current.get('temperature_2m')}°C "
                f"(feels like {current.get('apparent_temperature')}°C), "
                f"Humidity {current.get('relative_humidity_2m')}%, "
                f"Wind {current.get('wind_speed_10m')} km/h"
            ),
        ]

        daily = forecast.get("daily", {})
        dates = daily.get("time", [])
        mins = daily.get("temperature_2m_min", [])
        maxs = daily.get("temperature_2m_max", [])
        rains = daily.get("precipitation_probability_max", [])
        if dates:
            forecast_parts = [
                f"{d}: {lo}–{hi}°C (rain {rain}%)"
                for d, lo, hi, rain in zip(dates, mins, maxs, rains)
            ]
            lines.append("3-day forecast: " + "; ".join(forecast_parts))

        return "\n".join(lines)
    except requests.RequestException as exc:
        return f"Unable to fetch weather data: {exc}"


@tool
def web_search(query: str, max_results: int = 5) -> str:
    """Search the web for live information, current events, documentation, or recent facts."""
    cleaned = query.strip()
    if not cleaned:
        return "Please provide a search query."

    limit = max(1, min(int(max_results), 8))
    try:
        results = list(DDGS().text(cleaned, max_results=limit))
    except Exception as exc:
        return f"Web search failed: {exc}"

    if not results:
        return f"No web results found for '{cleaned}'."

    formatted = []
    for idx, item in enumerate(results, start=1):
        title = (item.get("title") or "Untitled").strip()
        url = (item.get("href") or "").strip()
        snippet = (item.get("body") or "").strip()
        if len(snippet) > 260:
            snippet = snippet[:257] + "..."
        formatted.append(f"{idx}. {title}\n   {snippet}\n   Source: {url}")

    return "\n".join(formatted)


ALL_TOOLS = [
    calculator,
    solve_equation,
    text_statistics,
    get_current_datetime,
    convert_units,
    convert_currency,
    get_weather,
    web_search,
]
