import ast
import math
import operator
import re
import time
from datetime import datetime
from urllib.parse import quote
from zoneinfo import ZoneInfo, available_timezones

import requests
from ddgs import DDGS
from langchain.tools import tool

_HTTP_TIMEOUT = 6
_TTL_CACHE: dict[str, tuple[float, object]] = {}


def _cache_get(key: str):
    entry = _TTL_CACHE.get(key)
    if not entry:
        return None
    expires_at, value = entry
    if time.monotonic() > expires_at:
        _TTL_CACHE.pop(key, None)
        return None
    return value


def _cache_set(key: str, value: object, ttl_seconds: int) -> None:
    if len(_TTL_CACHE) > 200:
        _TTL_CACHE.clear()
    _TTL_CACHE[key] = (time.monotonic() + ttl_seconds, value)
_BINARY_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Pow: operator.pow,
    ast.Mod: operator.mod,
}
_UNARY_OPS = {ast.USub: operator.neg, ast.UAdd: operator.pos}
_CONSTANTS = {"pi": math.pi, "e": math.e, "tau": math.tau}


def _safe_factorial(n: int | float) -> int:
    if isinstance(n, float) and n.is_integer():
        n = int(n)
    if isinstance(n, bool) or not isinstance(n, int) or not 0 <= n <= 170:
        raise ValueError("factorial() requires an integer between 0 and 170.")
    return math.factorial(n)


def _safe_round(value: float, digits: int | float = 0) -> int | float:
    if isinstance(digits, float) and digits.is_integer():
        digits = int(digits)
    if not isinstance(digits, int) or abs(digits) > 12:
        raise ValueError("round() digits must be a small integer.")
    return round(value) if digits == 0 else round(value, digits)


_MATH_FUNCS = {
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
    "log": (lambda x, b=None: math.log(x) if b is None else math.log(x, b), 1, 2),
    "log10": (math.log10, 1, 1),
    "log2": (math.log2, 1, 1),
    "exp": (math.exp, 1, 1),
    "pow": (pow, 2, 2),
    "min": (min, 1, 20),
    "max": (max, 1, 20),
    "factorial": (_safe_factorial, 1, 1),
}

_TIMEZONE_ALIASES = {
    "UTC": "UTC", "GMT": "Europe/London", "BST": "Europe/London", "UK": "Europe/London",
    "LONDON": "Europe/London", "IST": "Asia/Kolkata", "INDIA": "Asia/Kolkata",
    "KOLKATA": "Asia/Kolkata", "EST": "America/New_York", "EDT": "America/New_York",
    "NEW YORK": "America/New_York", "CST": "America/Chicago", "CDT": "America/Chicago",
    "MST": "America/Denver", "MDT": "America/Denver", "PST": "America/Los_Angeles",
    "PDT": "America/Los_Angeles", "CET": "Europe/Berlin", "CEST": "Europe/Berlin",
    "JST": "Asia/Tokyo", "JAPAN": "Asia/Tokyo", "TOKYO": "Asia/Tokyo",
    "SGT": "Asia/Singapore", "SINGAPORE": "Asia/Singapore", "GST": "Asia/Dubai",
    "DUBAI": "Asia/Dubai", "AEST": "Australia/Sydney", "AEDT": "Australia/Sydney",
    "SYDNEY": "Australia/Sydney",
}
_TIMEZONE_LOOKUP = {name.lower(): name for name in available_timezones()}

_UNIT_GROUPS = {
    "length": {"mm": 0.001, "cm": 0.01, "m": 1.0, "km": 1000.0, "in": 0.0254, "ft": 0.3048, "yd": 0.9144, "mi": 1609.344},
    "mass": {"mg": 1e-6, "g": 0.001, "kg": 1.0, "t": 1000.0, "oz": 0.028349523125, "lb": 0.45359237},
    "data": {"b": 1.0, "kb": 1e3, "mb": 1e6, "gb": 1e9, "tb": 1e12, "kib": 1024.0, "mib": 1024.0**2, "gib": 1024.0**3, "tib": 1024.0**4},
    "time": {"ms": 0.001, "s": 1.0, "min": 60.0, "hr": 3600.0, "day": 86400.0, "week": 604800.0},
    "speed": {"m/s": 1.0, "km/h": 1000.0 / 3600.0, "mph": 1609.344 / 3600.0, "knot": 1852.0 / 3600.0},
    "volume": {"ml": 0.001, "l": 1.0, "gal": 3.785411784},
    "area": {"m2": 1.0, "ft2": 0.09290304, "acre": 4046.8564224, "hectare": 10000.0},
}
_UNIT_FACTORS = {u: (cat, factor) for cat, units in _UNIT_GROUPS.items() for u, factor in units.items()}
_UNIT_ALIASES = {
    "millimeter": "mm", "millimetre": "mm", "centimeter": "cm", "centimetre": "cm",
    "meter": "m", "metre": "m", "kilometer": "km", "kilometre": "km",
    "inch": "in", "inches": "in", "foot": "ft", "feet": "ft", "yard": "yd", "mile": "mi",
    "milligram": "mg", "gram": "g", "kilogram": "kg", "tonne": "t", "metric_ton": "t",
    "metric ton": "t", "ounce": "oz", "lbs": "lb", "pound": "lb",
    "c": "c", "°c": "c", "celsius": "c", "centigrade": "c",
    "f": "f", "°f": "f", "fahrenheit": "f", "k": "k", "kelvin": "k",
    "byte": "b", "kilobyte": "kb", "megabyte": "mb", "gigabyte": "gb", "terabyte": "tb",
    "millisecond": "ms", "sec": "s", "second": "s", "mins": "min", "minute": "min",
    "h": "hr", "hrs": "hr", "hour": "hr",
    "mps": "m/s", "kmh": "km/h", "kph": "km/h", "kt": "knot",
    "milliliter": "ml", "millilitre": "ml", "liter": "l", "litre": "l", "gallon": "gal",
    "sqm": "m2", "sq m": "m2", "sqft": "ft2", "sq ft": "ft2", "ha": "hectare",
}
_TEMP_UNITS = {"c", "f", "k"}

_WMO_CODES = {
    0: "Clear sky", 1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast",
    45: "Fog", 48: "Depositing rime fog",
    51: "Light drizzle", 53: "Moderate drizzle", 55: "Dense drizzle",
    56: "Light freezing drizzle", 57: "Dense freezing drizzle",
    61: "Slight rain", 63: "Moderate rain", 65: "Heavy rain",
    66: "Light freezing rain", 67: "Heavy freezing rain",
    71: "Slight snowfall", 73: "Moderate snowfall", 75: "Heavy snowfall", 77: "Snow grains",
    80: "Slight rain showers", 81: "Moderate rain showers", 82: "Violent rain showers",
    85: "Slight snow showers", 86: "Heavy snow showers",
    95: "Thunderstorm", 96: "Thunderstorm with slight hail", 99: "Thunderstorm with heavy hail",
}

_EQUATION_CHARS = re.compile(r"^[A-Za-z0-9_+\-*/^().= ,]+$")
_VAR_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,15}$")
_RESERVED_NAMES = frozenset({"pi", "e", "tau", "sqrt", "abs", "sin", "cos", "tan", "asin", "acos", "atan", "log", "exp"})


def _check_result(value: object) -> int | float:
    if isinstance(value, complex):
        raise ValueError("Complex numbers are not supported.")
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        raise ValueError("Result is undefined or infinite.")
    if abs(value) > 10**100:
        raise ValueError("Result is too large.")
    return value


def calculate(expression: str) -> int | float:
    """Safely evaluate arithmetic and scientific math expressions without eval()."""
    if not expression or len(expression) > 300:
        raise ValueError("Expression must be between 1 and 300 characters.")

    def evaluate(node: ast.AST) -> int | float:
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            if abs(node.value) > 10**12:
                raise ValueError("Number is too large.")
            return node.value
        if isinstance(node, ast.Name) and node.id in _CONSTANTS:
            return _CONSTANTS[node.id]
        if isinstance(node, ast.BinOp) and type(node.op) in _BINARY_OPS:
            left, right = evaluate(node.left), evaluate(node.right)
            if isinstance(node.op, ast.Pow) and (abs(right) > 100 or (abs(left) > 1000 and right > 30)):
                raise ValueError("Exponent is too large.")
            return _check_result(_BINARY_OPS[type(node.op)](left, right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPS:
            return _check_result(_UNARY_OPS[type(node.op)](evaluate(node.operand)))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and not node.keywords:
            spec = _MATH_FUNCS.get(node.func.id)
            if not spec:
                raise ValueError(f"Unsupported function: {node.func.id}")
            fn, lo, hi = spec
            if not lo <= len(node.args) <= hi:
                raise ValueError(f"Invalid argument count for {node.func.id}.")
            return _check_result(fn(*(evaluate(arg) for arg in node.args)))
        raise ValueError("Only arithmetic and supported math functions are allowed.")

    tree = ast.parse(expression.strip().replace("^", "**"), mode="eval")
    return evaluate(tree.body)


@tool
def text_statistics(text: str) -> str:
    """Count words, characters, and sentences in a given text."""
    words = re.findall(r"\b[\w'-]+\b", text)
    sentences = [s for s in re.split(r"[.!?]+", text.strip()) if s.strip()]
    return f"Words: {len(words)}, Characters: {len(text)}, Sentences: {len(sentences)}"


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
    if "__" in cleaned or not _EQUATION_CHARS.match(cleaned):
        return "Equation contains unsupported characters."
    if not _VAR_NAME.match(var_name) or var_name in _RESERVED_NAMES:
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
        locals_map = {
            var_name: sym, "pi": sp.pi, "e": sp.E, "sqrt": sp.sqrt, "abs": sp.Abs,
            "sin": sp.sin, "cos": sp.cos, "tan": sp.tan, "asin": sp.asin,
            "acos": sp.acos, "atan": sp.atan, "log": sp.log, "exp": sp.exp,
        }
        globals_map = {"__builtins__": {}, "Integer": sp.Integer, "Float": sp.Float, "Rational": sp.Rational, "Symbol": sp.Symbol}
        transforms = standard_transformations + (implicit_multiplication_application, convert_xor)

        def parse_side(expr: str):
            return parse_expr(expr.strip(), local_dict=locals_map, global_dict=globals_map, transformations=transforms)

        if "=" in cleaned:
            lhs, rhs = cleaned.split("=", 1)
            if not lhs.strip() or not rhs.strip():
                return "Both sides of '=' must be non-empty."
            target = sp.Eq(parse_side(lhs), parse_side(rhs))
        else:
            target = parse_side(cleaned)

        solutions = sp.solve(target, sym)
        if solutions is True:
            return f"Infinite solutions (identity for all {var_name})."
        if not solutions:
            return f"No solution found for {var_name}."

        parts = []
        for sol in solutions[:10]:
            try:
                approx = complex(sol.evalf())
                if approx.imag == 0 and not sol.is_Integer:
                    parts.append(f"{sol} (~{approx.real:.6g})")
                    continue
            except (TypeError, ValueError):
                pass
            parts.append(str(sol))
        return f"{var_name} = {', '.join(parts)}"
    except Exception as exc:
        return f"Could not solve equation: {exc}"


def _resolve_timezone(name: str) -> ZoneInfo:
    key = name.strip()
    if not key:
        return ZoneInfo("UTC")
    mapped = _TIMEZONE_ALIASES.get(key.upper()) or _TIMEZONE_LOOKUP.get(key.lower()) or key
    return ZoneInfo(mapped)


def _format_dt(dt: datetime, tz_key: str) -> str:
    off = dt.strftime("%z")
    off_fmt = f"{off[:3]}:{off[3:]}" if len(off) == 5 else off
    return f"{tz_key}: {dt.strftime('%Y-%m-%d %H:%M:%S')} ({dt.strftime('%A, %I:%M %p')}, UTC{off_fmt})"


@tool
def get_current_datetime(timezone: str = "UTC", convert_to_timezone: str = "") -> str:
    """Get current date/time in a timezone (e.g., 'UTC', 'IST', 'Asia/Kolkata', 'America/New_York') and optionally compare with a second timezone."""
    try:
        primary_tz = _resolve_timezone(timezone)
    except Exception:
        return f"Unknown timezone '{timezone}'. Try an IANA name like 'Asia/Kolkata' or 'America/New_York'."

    now_primary = datetime.now(primary_tz)
    lines = [_format_dt(now_primary, primary_tz.key)]

    if convert_to_timezone.strip():
        try:
            target_tz = _resolve_timezone(convert_to_timezone)
        except Exception:
            return f"Unknown target timezone '{convert_to_timezone}'."
        now_target = now_primary.astimezone(target_tz)
        diff_hours = (now_target.utcoffset().total_seconds() - now_primary.utcoffset().total_seconds()) / 3600.0
        lines.append(_format_dt(now_target, target_tz.key))
        lines.append(f"Time difference ({target_tz.key} - {primary_tz.key}): {diff_hours:+.2f} hours")

    return "\n".join(lines)


def _normalize_unit(raw: str) -> str | None:
    key = raw.strip().lower()
    for candidate in (key, key[:-1] if key.endswith("s") and key not in _UNIT_FACTORS and key not in _UNIT_ALIASES else ""):
        if not candidate:
            continue
        if candidate in _UNIT_FACTORS or candidate in _TEMP_UNITS:
            return candidate
        if candidate in _UNIT_ALIASES:
            return _UNIT_ALIASES[candidate]
    return None


@tool
def convert_units(value: float, from_unit: str, to_unit: str) -> str:
    """Convert a numeric value between units of length, mass, temperature, data, time, speed, volume, or area."""
    src, dst = _normalize_unit(from_unit), _normalize_unit(to_unit)
    if not src or not dst:
        return f"Unsupported unit conversion: '{from_unit}' to '{to_unit}'."

    if src in _TEMP_UNITS and dst in _TEMP_UNITS:
        c = value if src == "c" else (value - 32.0) * 5.0 / 9.0 if src == "f" else value - 273.15
        out = c if dst == "c" else c * 9.0 / 5.0 + 32.0 if dst == "f" else c + 273.15
        return f"{value:g} {src.upper()} = {out:.6g} {dst.upper()}"

    src_spec, dst_spec = _UNIT_FACTORS.get(src), _UNIT_FACTORS.get(dst)
    if not src_spec or not dst_spec or src_spec[0] != dst_spec[0]:
        return f"Cannot convert between incompatible units '{from_unit}' and '{to_unit}'."
    return f"{value:g} {src} = {value * src_spec[1] / dst_spec[1]:.6g} {dst}"


@tool
def convert_currency(amount: float, from_currency: str, to_currency: str) -> str:
    """Convert an amount between two 3-letter currencies using live exchange rates (e.g., USD to INR)."""
    src, dst = from_currency.strip().upper(), to_currency.strip().upper()
    if not re.fullmatch(r"[A-Z]{3}", src) or not re.fullmatch(r"[A-Z]{3}", dst):
        return "Currency codes must be 3 letters (e.g., USD, INR, EUR)."
    if amount < 0:
        return "Amount must be non-negative."
    if src == dst:
        return f"{amount:,.2f} {src} = {amount:,.2f} {dst} (rate: 1.0000)"

    cache_key = f"fx:{src}:{dst}"
    cached = _cache_get(cache_key)
    if cached is not None:
        rate, date_suffix = cached
        return f"{amount:,.2f} {src} = {amount * rate:,.2f} {dst} (1 {src} = {rate:.4f} {dst}{date_suffix})"

    sources = [
        ("https://api.frankfurter.app/latest", {"amount": 1, "from": src, "to": dst}),
        (f"https://open.er-api.com/v6/latest/{src}", None),
    ]
    last_error: Exception | None = None
    for url, params in sources:
        try:
            resp = requests.get(url, params=params, timeout=_HTTP_TIMEOUT)
            if not resp.ok:
                continue
            data = resp.json()
            rate = data.get("rates", {}).get(dst)
            if isinstance(rate, (int, float)):
                date_suffix = f", date: {data['date']}" if data.get("date") else ""
                _cache_set(cache_key, (rate, date_suffix), ttl_seconds=900)
                return f"{amount:,.2f} {src} = {amount * rate:,.2f} {dst} (1 {src} = {rate:.4f} {dst}{date_suffix})"
        except requests.RequestException as exc:
            last_error = exc

    return f"Unable to fetch live exchange rates: {last_error}" if last_error else f"Currency rate unavailable for {src} -> {dst}."


def _fetch_open_meteo_weather(city_query: str) -> str | None:
    candidates = [city_query]
    no_postal = re.sub(r"\b\d{4,6}\b", "", city_query).strip(" ,")
    if no_postal and no_postal.lower() != city_query.lower():
        candidates.append(no_postal)

    place = None
    for candidate in candidates:
        geo = requests.get(
            "https://geocoding-api.open-meteo.com/v1/search",
            params={"name": candidate, "count": 1, "language": "en", "format": "json"},
            timeout=_HTTP_TIMEOUT,
        )
        geo.raise_for_status()
        places = geo.json().get("results") or []
        if places:
            place = places[0]
            break

    if not place:
        return None

    label = ", ".join(p for p in (place.get("name"), place.get("admin1"), place.get("country")) if p)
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
        timeout=_HTTP_TIMEOUT,
    )
    forecast_resp.raise_for_status()
    data = forecast_resp.json()

    cur = data.get("current", {})
    daily = data.get("daily", {})
    lines = [
        f"Weather for {label}:",
        (
            f"Current: {_WMO_CODES.get(cur.get('weather_code'), 'Unknown')}, {cur.get('temperature_2m')}°C "
            f"(feels like {cur.get('apparent_temperature')}°C), "
            f"Humidity {cur.get('relative_humidity_2m')}%, Wind {cur.get('wind_speed_10m')} km/h"
        ),
    ]
    days = list(zip(
        daily.get("time", []),
        daily.get("temperature_2m_min", []),
        daily.get("temperature_2m_max", []),
        daily.get("precipitation_probability_max", []),
    ))
    if days:
        lines.append("3-day forecast: " + "; ".join(f"{d}: {lo}–{hi}°C (rain {rain}%)" for d, lo, hi, rain in days))
    return "\n".join(lines)


def _fetch_wttr_fallback(city_query: str) -> str | None:
    clean = re.sub(r"\b\d{4,6}\b", "", city_query).strip(" ,") or city_query
    resp = requests.get(
        f"https://wttr.in/{quote(clean)}",
        params={"format": "j1"},
        headers={"User-Agent": "TraceLens-Agent/1.0"},
        timeout=_HTTP_TIMEOUT,
    )
    resp.raise_for_status()
    data = resp.json()
    cur = (data.get("current_condition") or [{}])[0]
    if not cur:
        return None
    desc = ((cur.get("weatherDesc") or [{}])[0]).get("value", "Unknown").strip()
    lines = [
        f"Weather for {clean}:",
        (
            f"Current: {desc}, {cur.get('temp_C')}°C "
            f"(feels like {cur.get('FeelsLikeC')}°C), "
            f"Humidity {cur.get('humidity')}%, Wind {cur.get('windspeedKmph')} km/h"
        ),
    ]
    forecast_days = []
    for day in (data.get("weather") or [])[:3]:
        forecast_days.append(f"{day.get('date')}: {day.get('mintempC')}–{day.get('maxtempC')}°C")
    if forecast_days:
        lines.append("3-day forecast: " + "; ".join(forecast_days))
    return "\n".join(lines)


@tool
def get_weather(city: str) -> str:
    """Get current weather conditions and a 3-day forecast for a city."""
    query = city.strip()
    if not query:
        return "Please provide a city name."

    cache_key = f"wx:{query.lower()}"
    cached = _cache_get(cache_key)
    if isinstance(cached, str):
        return cached

    last_error: Exception | None = None
    for provider in (_fetch_open_meteo_weather, _fetch_wttr_fallback):
        try:
            report = provider(query)
            if report:
                _cache_set(cache_key, report, ttl_seconds=600)
                return report
        except requests.RequestException as exc:
            last_error = exc

    if last_error:
        return f"Unable to fetch weather data: {last_error}"
    return f"Could not find location '{query}'."


@tool
def web_search(query: str, max_results: int = 5) -> str:
    """Search the web for live information, current events, documentation, or recent facts."""
    cleaned = query.strip()
    if not cleaned:
        return "Please provide a search query."

    try:
        results = list(DDGS().text(cleaned, max_results=max(1, min(int(max_results), 8))))
    except Exception as exc:
        return f"Web search failed: {exc}"

    if not results:
        return f"No web results found for '{cleaned}'."

    lines = []
    for idx, item in enumerate(results, start=1):
        title = (item.get("title") or "Untitled").strip()
        snippet = (item.get("body") or "").strip()
        if len(snippet) > 260:
            snippet = snippet[:257] + "..."
        lines.append(f"{idx}. {title}\n   {snippet}\n   Source: {(item.get('href') or '').strip()}")
    return "\n".join(lines)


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
