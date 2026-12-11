import os
import unittest
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch
from uuid import uuid4

os.environ["LANGSMITH_TRACING"] = "false"
os.environ["LANGCHAIN_TRACING_V2"] = "false"

import requests
from fastapi.testclient import TestClient

import database
import main
import monitoring
import tools
from tools import (
    ALL_TOOLS,
    calculate,
    calculator,
    convert_currency,
    convert_units,
    developer_utility,
    dictionary_lookup,
    get_current_datetime,
    get_weather,
    solve_equation,
    summarize_webpage,
    text_statistics,
    web_search,
)


class _FakeResult:
    def __init__(self, data):
        self.data = data


class _FakeQuery:
    def __init__(self, store: dict[str, list[dict]], table: str):
        self.store, self.table = store, table
        self.op, self.payload, self.filters, self.order_col, self.desc, self.limit_n = None, None, [], None, False, None

    def select(self, _cols: str): self.op = "select"; return self
    def insert(self, payload: dict): self.op, self.payload = "insert", dict(payload); return self
    def update(self, payload: dict): self.op, self.payload = "update", dict(payload); return self
    def delete(self): self.op = "delete"; return self
    def eq(self, col: str, val: object): self.filters.append((col, val)); return self
    def order(self, col: str, desc: bool = False): self.order_col, self.desc = col, desc; return self
    def limit(self, n: int): self.limit_n = n; return self

    def execute(self):
        rows = self.store[self.table]
        now = datetime.now(timezone.utc).isoformat()
        match = lambda r: all(r.get(c) == v for c, v in self.filters)

        if self.op == "insert":
            rec = {**self.payload, "id": str(uuid4()), "created_at": now}
            if self.table == "chat_sessions":
                rec.setdefault("updated_at", now)
                rec.setdefault("title", "New Chat")
            rows.append(rec)
            return _FakeResult([dict(rec)])

        if self.op == "select":
            matched = [dict(r) for r in rows if match(r)]
            if self.order_col:
                matched.sort(key=lambda r: r.get(self.order_col, ""), reverse=self.desc)
            return _FakeResult(matched[: self.limit_n] if self.limit_n is not None else matched)

        if self.op == "update":
            updated = []
            for r in rows:
                if match(r):
                    r.update(self.payload)
                    updated.append(dict(r))
            return _FakeResult(updated)

        if self.op == "delete":
            kept, deleted = [], []
            for r in rows:
                (deleted if match(r) else kept).append(r)
            self.store[self.table] = kept
            if self.table == "chat_sessions" and deleted:
                gone = {d["id"] for d in deleted}
                self.store["chat_messages"] = [m for m in self.store["chat_messages"] if m.get("session_id") not in gone]
            return _FakeResult([dict(d) for d in deleted])

        return _FakeResult([])


class _FakeSupabase:
    def __init__(self):
        self.store = {"chat_sessions": [], "chat_messages": [], "chat_runs": []}

    def table(self, name: str):
        return _FakeQuery(self.store, name)


class ToolTests(unittest.TestCase):
    def test_all_tools_registered(self):
        self.assertEqual(
            {t.name for t in ALL_TOOLS},
            {
                "calculator",
                "solve_equation",
                "text_statistics",
                "get_current_datetime",
                "convert_units",
                "convert_currency",
                "get_weather",
                "web_search",
                "summarize_webpage",
                "dictionary_lookup",
                "developer_utility",
            },
        )

    def test_calculator_and_safety(self):
        self.assertEqual(calculate("(25 * 4) + 10"), 110)
        self.assertEqual(calculate("2^8"), 256)
        self.assertEqual(calculate("sqrt(144) + factorial(5)"), 132.0)
        self.assertAlmostEqual(calculate("sin(pi / 2) + log10(100)"), 3.0)
        self.assertEqual(calculate("round(3.14159, 2)"), 3.14)
        for bad in ("__import__('os').system('echo hi')", "open('x')", "10**101", "sqrt(-1)"):
            self.assertTrue(calculator.invoke({"expression": bad}).startswith("Invalid expression:"))

    def test_solve_equation(self):
        self.assertEqual(solve_equation.invoke({"equation": "2x + 5 = 15"}), "x = 5")
        self.assertEqual(solve_equation.invoke({"equation": "x^2 - 5x + 6 = 0"}), "x = 2, 3")
        self.assertIn("unsupported characters", solve_equation.invoke({"equation": "__import__('os') = 1"}))
        self.assertIn("Invalid variable name", solve_equation.invoke({"equation": "x = 1", "variable": "pi"}))

    def test_text_datetime_and_units(self):
        self.assertEqual(text_statistics.invoke({"text": "Hello world. How are you?"}), "Words: 5, Characters: 25, Sentences: 2")
        dt = get_current_datetime.invoke({"timezone": "IST", "convert_to_timezone": "America/New_York"})
        self.assertIn("Asia/Kolkata:", dt)
        self.assertIn("America/New_York:", dt)
        self.assertIn("Unknown timezone", get_current_datetime.invoke({"timezone": "Invalid/Zone"}))
        self.assertEqual(convert_units.invoke({"value": 5, "from_unit": "km", "to_unit": "miles"}), "5 km = 3.10686 mi")
        self.assertEqual(convert_units.invoke({"value": 100, "from_unit": "C", "to_unit": "F"}), "100 C = 212 F")
        self.assertEqual(convert_units.invoke({"value": 2, "from_unit": "gb", "to_unit": "mb"}), "2 gb = 2000 mb")
        self.assertIn("incompatible", convert_units.invoke({"value": 5, "from_unit": "km", "to_unit": "kg"}))

    @patch("tools.requests.get")
    def test_currency_and_weather(self, mock_get):
        tools._TTL_CACHE.clear()
        p_resp = MagicMock(ok=True)
        p_resp.json.return_value = {"date": "2026-12-10", "rates": {"INR": 92.5}}
        mock_get.return_value = p_resp
        self.assertIn("925.00 INR", convert_currency.invoke({"amount": 10, "from_currency": "usd", "to_currency": "inr"}))
        # Cached rate hit avoids extra HTTP call
        self.assertIn("1,850.00 INR", convert_currency.invoke({"amount": 20, "from_currency": "usd", "to_currency": "inr"}))
        self.assertEqual(mock_get.call_count, 1)

        fb1, fb2 = MagicMock(ok=False), MagicMock(ok=True)
        fb2.json.return_value = {"rates": {"AED": 3.6725}}
        mock_get.side_effect = [fb1, fb2]
        self.assertIn("367.25 AED", convert_currency.invoke({"amount": 100, "from_currency": "USD", "to_currency": "AED"}))

        geo_empty, geo, fc = MagicMock(), MagicMock(), MagicMock()
        geo_empty.json.return_value = {"results": []}
        geo.json.return_value = {"results": [{"name": "Bengaluru", "admin1": "Karnataka", "country": "India", "latitude": 12.97, "longitude": 77.59}]}
        fc.json.return_value = {
            "current": {"temperature_2m": 25.4, "apparent_temperature": 26.0, "relative_humidity_2m": 60, "weather_code": 2, "wind_speed_10m": 12.5},
            "daily": {"time": ["2026-12-11"], "temperature_2m_min": [17.0], "temperature_2m_max": [27.0], "precipitation_probability_max": [10]},
        }
        mock_get.side_effect = [geo_empty, geo, fc]
        weather = get_weather.invoke({"city": "Bengaluru 560024"})
        self.assertIn("Weather for Bengaluru, Karnataka, India:", weather)
        self.assertIn("Partly cloudy, 25.4°C", weather)

        # Fallback to wttr.in when Open-Meteo fails
        wttr_resp = MagicMock()
        wttr_resp.json.return_value = {
            "current_condition": [{"temp_C": "22", "FeelsLikeC": "22", "humidity": "55", "windspeedKmph": "10", "weatherDesc": [{"value": "Clear"}]}],
            "weather": [{"date": "2026-12-11", "mintempC": "16", "maxtempC": "28"}],
        }
        mock_get.side_effect = [requests.RequestException("429"), wttr_resp]
        fallback_wx = get_weather.invoke({"city": "Mysuru"})
        self.assertIn("Clear, 22°C", fallback_wx)

        mock_get.side_effect = requests.RequestException("network down")
        self.assertIn("Unable to fetch weather data", get_weather.invoke({"city": "OfflineCity"}))

    @patch("tools.DDGS")
    def test_web_search(self, mock_ddgs):
        mock_ddgs.return_value.text.return_value = [{"title": "FastAPI Docs", "href": "https://fastapi.tiangolo.com", "body": "Modern web framework."}]
        res = web_search.invoke({"query": "FastAPI", "max_results": 3})
        self.assertIn("1. FastAPI Docs", res)

    def test_developer_utility(self):
        self.assertIn('"a": 1', developer_utility.invoke({"action": "format_json", "payload": '{"a":1}'}))
        self.assertIn("Valid JSON", developer_utility.invoke({"action": "validate_json", "payload": '[1,2]'}))
        self.assertIn("Invalid JSON", developer_utility.invoke({"action": "validate_json", "payload": '{bad'}))
        encoded = developer_utility.invoke({"action": "base64_encode", "payload": "TraceLens"})
        self.assertEqual(developer_utility.invoke({"action": "base64_decode", "payload": encoded}), "TraceLens")
        self.assertEqual(len(developer_utility.invoke({"action": "hash_sha256", "payload": "TraceLens"})), 64)
        self.assertIn("IST:", developer_utility.invoke({"action": "unix_timestamp", "payload": "now"}))

    @patch("tools.requests.get")
    @patch("tools.socket.getaddrinfo")
    def test_webpage_ssrf_and_dictionary(self, mock_dns, mock_get):
        tools._TTL_CACHE.clear()
        self.assertIn("blocked", summarize_webpage.invoke({"url": "http://localhost:8000/health"}).lower())
        mock_dns.return_value = [(2, 1, 6, "", ("169.254.169.254", 80))]
        self.assertIn("blocked", summarize_webpage.invoke({"url": "http://metadata.example/latest"}).lower())

        mock_dns.return_value = [(2, 1, 6, "", ("93.184.216.34", 443))]
        page_resp = MagicMock(is_redirect=False, is_permanent_redirect=False, encoding="utf-8")
        page_resp.headers = {"content-type": "text/html; charset=utf-8"}
        page_resp.iter_content.return_value = [
            b"<html><head><title>FastAPI</title><script>bad()</script></head><body><h1>FastAPI Docs</h1><p>Modern Python APIs.</p></body></html>"
        ]
        dict_resp = MagicMock(status_code=200)
        dict_resp.json.return_value = [{
            "word": "telemetry",
            "phonetic": "/təˈlɛmətri/",
            "meanings": [{"partOfSpeech": "noun", "definitions": [{"definition": "Remote measurement", "example": "Agent telemetry."}], "synonyms": ["monitoring"]}],
        }]
        mock_get.side_effect = [page_resp, dict_resp]

        summary = summarize_webpage.invoke({"url": "https://example.com"})
        self.assertIn("Title: FastAPI", summary)
        self.assertIn("Modern Python APIs.", summary)
        self.assertNotIn("bad()", summary)

        defn = dictionary_lookup.invoke({"word": "telemetry"})
        self.assertIn("Remote measurement", defn)
        self.assertIn("monitoring", defn)


class BackendApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(main.app)

    def test_unconfigured_supabase_degrades_gracefully(self):
        with patch.dict(os.environ, {"SUPABASE_URL": "", "SUPABASE_SERVICE_ROLE_KEY": "", "SUPABASE_KEY": ""}):
            database._cached_client = database._cached_creds = None
            self.assertEqual(self.client.get("/health").json()["database"], "not_configured")
            self.assertEqual(self.client.get("/chat/sessions").json()["configured"], False)
            self.assertEqual(self.client.post("/chat/sessions", json={"title": "Test"}).status_code, 503)
            with patch("main.run_agent", return_value="Hello without DB") as mock_agent:
                resp = self.client.post("/chat", json={"question": "Hi"})
                self.assertEqual(resp.json(), {"answer": "Hello without DB", "session_id": None})
                mock_agent.assert_called_once_with("Hi", history=[], mode="balanced")

    def test_capabilities_endpoint(self):
        caps = self.client.get("/capabilities")
        self.assertEqual(caps.status_code, 200)
        data = caps.json()
        self.assertEqual(len(data["tools"]), 11)
        self.assertEqual([m["id"] for m in data["modes"]], ["balanced", "code", "tutor", "concise"])

    def test_supabase_session_memory_and_crud(self):
        fake_db = _FakeSupabase()
        with patch.dict(os.environ, {"SUPABASE_URL": "https://demo.supabase.co", "SUPABASE_SERVICE_ROLE_KEY": "fake"}), patch("database.get_supabase_client", return_value=fake_db):
            self.assertEqual(self.client.get("/health").json()["database"], "connected")
            with patch("main.run_agent", side_effect=["x = 5", "50"]) as mock_agent:
                r1 = self.client.post("/chat", json={"question": "Solve 2x + 5 = 15"})
                sid = r1.json()["session_id"]
                self.assertIsNotNone(sid)
                r2 = self.client.post("/chat", json={"question": "Multiply by 10", "session_id": sid})
                self.assertEqual(r2.json()["answer"], "50")
                self.assertEqual(len(mock_agent.call_args_list[1].kwargs["history"]), 2)

            self.assertEqual(len(self.client.get("/chat/sessions").json()["sessions"]), 1)
            self.assertEqual(len(self.client.get(f"/chat/sessions/{sid}/messages").json()["messages"]), 4)
            self.assertEqual(len(self.client.get("/monitoring/db-runs").json()["runs"]), 2)
            self.assertEqual(self.client.get("/chat/sessions/bad-uuid/messages").status_code, 400)
            self.assertTrue(self.client.delete(f"/chat/sessions/{sid}").json()["deleted"])
            self.assertEqual(self.client.get(f"/chat/sessions/{sid}/messages").status_code, 404)

    def test_url_normalization_sb_secret_and_monitoring(self):
        self.assertEqual(self.client.get("/").status_code, 200)
        with patch.dict(os.environ, {"SUPABASE_URL": "https://abc.supabase.co/rest/v1/", "SUPABASE_SERVICE_ROLE_KEY": "sb_secret_dummy"}):
            database._cached_client = database._cached_creds = None
            url, _ = database._get_credentials()
            self.assertEqual(url, "https://abc.supabase.co")
            c = database.get_supabase_client()
            self.assertNotIn("authorization", {k.lower() for k in c.postgrest.session.headers})

        with patch.dict(os.environ, {"SUPABASE_URL": "https://supabase.com/dashboard/project/abc", "SUPABASE_SERVICE_ROLE_KEY": "sb_secret_dummy"}):
            self.assertIn("dashboard", self.client.get("/health").json()["database_hint"].lower())

        class _Run:
            def __init__(self, rid, name, ts, pid=None):
                self.id, self.parent_run_id, self.trace_id = rid, pid, "t1"
                self.name, self.run_type, self.error = name, "chain", None
                self.start_time = self.end_time = datetime.fromisoformat(ts)
                self.inputs = self.outputs = self.extra = {}
                self.total_tokens, self.prompt_tokens, self.completion_tokens = 10, 6, 4

        fake_ls = MagicMock()
        fake_ls.list_runs.side_effect = [
            [_Run("r1", "LangGraph", "2026-12-11T10:00:00+00:00")],
            [_Run("c2", "Second", "2026-12-11T10:00:02+00:00", "r1"), _Run("c1", "First", "2026-12-11T10:00:01+00:00", "r1")],
        ]
        with patch("monitoring._get_langsmith_client", return_value=fake_ls):
            self.assertEqual(len(monitoring.get_recent_runs(limit=10)), 1)
            trace = monitoring.get_run_trace("00000000-0000-0000-0000-000000000001")
            self.assertEqual([t["name"] for t in trace], ["First", "Second"])
        self.assertEqual(self.client.get("/monitoring/runs/not-a-uuid/trace").status_code, 400)


if __name__ == "__main__":
    unittest.main()
