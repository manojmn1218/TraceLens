import os
import unittest
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch
from uuid import uuid4

os.environ["LANGSMITH_TRACING"] = "false"
os.environ["LANGCHAIN_TRACING_V2"] = "false"

from fastapi.testclient import TestClient

import database
import main
import monitoring


class _FakeResult:
    def __init__(self, data):
        self.data = data


class _FakeTableQuery:
    def __init__(self, store: dict[str, list[dict]], table_name: str):
        self._store = store
        self._table_name = table_name
        self._op = None
        self._payload = None
        self._filters: list[tuple[str, object]] = []
        self._order_col: str | None = None
        self._order_desc = False
        self._limit: int | None = None

    def select(self, _columns: str):
        self._op = "select"
        return self

    def insert(self, payload: dict):
        self._op = "insert"
        self._payload = dict(payload)
        return self

    def update(self, payload: dict):
        self._op = "update"
        self._payload = dict(payload)
        return self

    def delete(self):
        self._op = "delete"
        return self

    def eq(self, column: str, value: object):
        self._filters.append((column, value))
        return self

    def order(self, column: str, desc: bool = False):
        self._order_col = column
        self._order_desc = desc
        return self

    def limit(self, count: int):
        self._limit = count
        return self

    def _matches(self, row: dict) -> bool:
        return all(row.get(col) == val for col, val in self._filters)

    def execute(self):
        rows = self._store[self._table_name]
        now = datetime.now(timezone.utc).isoformat()

        if self._op == "insert":
            record = dict(self._payload)
            record.setdefault("id", str(uuid4()))
            record.setdefault("created_at", now)
            if self._table_name == "chat_sessions":
                record.setdefault("updated_at", now)
                record.setdefault("title", "New Chat")
            rows.append(record)
            return _FakeResult([dict(record)])

        if self._op == "select":
            matched = [dict(r) for r in rows if self._matches(r)]
            if self._order_col:
                matched.sort(key=lambda r: r.get(self._order_col, ""), reverse=self._order_desc)
            if self._limit is not None:
                matched = matched[: self._limit]
            return _FakeResult(matched)

        if self._op == "update":
            updated = []
            for r in rows:
                if self._matches(r):
                    r.update(self._payload)
                    updated.append(dict(r))
            return _FakeResult(updated)

        if self._op == "delete":
            kept = []
            deleted = []
            for r in rows:
                if self._matches(r):
                    deleted.append(dict(r))
                else:
                    kept.append(r)
            self._store[self._table_name] = kept
            if self._table_name == "chat_sessions" and deleted:
                deleted_ids = {d["id"] for d in deleted}
                self._store["chat_messages"] = [
                    m for m in self._store["chat_messages"] if m.get("session_id") not in deleted_ids
                ]
            return _FakeResult(deleted)

        return _FakeResult([])


class _FakeSupabaseClient:
    def __init__(self):
        self.store = {
            "chat_sessions": [],
            "chat_messages": [],
            "chat_runs": [],
        }

    def table(self, name: str):
        return _FakeTableQuery(self.store, name)


class DatabaseIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(main.app)

    def test_unconfigured_supabase_degrades_gracefully(self):
        with patch.dict(os.environ, {"SUPABASE_URL": "", "SUPABASE_SERVICE_ROLE_KEY": "", "SUPABASE_KEY": ""}):
            database._cached_client = None
            database._cached_credentials = None

            health = self.client.get("/health")
            self.assertEqual(health.status_code, 200)
            self.assertEqual(health.json()["database"], "not_configured")

            sessions = self.client.get("/chat/sessions")
            self.assertEqual(sessions.status_code, 200)
            self.assertEqual(sessions.json(), {"configured": False, "database_status": "not_configured", "sessions": []})

            self.assertEqual(self.client.post("/chat/sessions", json={"title": "Test"}).status_code, 503)
            self.assertEqual(self.client.get("/monitoring/db-runs").status_code, 503)

            with patch("main.run_agent", return_value="Hello without DB") as mock_agent:
                chat_resp = self.client.post("/chat", json={"question": "Hi"})
                self.assertEqual(chat_resp.status_code, 200)
                self.assertEqual(chat_resp.json(), {"answer": "Hello without DB", "session_id": None})
                mock_agent.assert_called_once_with("Hi", history=[])

    def test_supabase_session_memory_and_crud_lifecycle(self):
        fake_db = _FakeSupabaseClient()
        env_vars = {
            "SUPABASE_URL": "https://demo.supabase.co",
            "SUPABASE_SERVICE_ROLE_KEY": "fake-service-key",
        }
        with patch.dict(os.environ, env_vars), patch("database.get_supabase_client", return_value=fake_db):
            health = self.client.get("/health")
            self.assertEqual(health.status_code, 200)
            self.assertEqual(health.json()["database"], "connected")

            with patch("main.run_agent", side_effect=["x = 5", "5 * 10 = 50"]) as mock_agent:
                first = self.client.post("/chat", json={"question": "Solve 2x + 5 = 15"})
                self.assertEqual(first.status_code, 200)
                first_data = first.json()
                session_id = first_data["session_id"]
                self.assertIsNotNone(session_id)
                self.assertEqual(first_data["answer"], "x = 5")
                self.assertEqual(mock_agent.call_args_list[0].kwargs["history"], [])

                follow_up = self.client.post(
                    "/chat",
                    json={"question": "Multiply that by 10", "session_id": session_id},
                )
                self.assertEqual(follow_up.status_code, 200)
                self.assertEqual(follow_up.json()["answer"], "5 * 10 = 50")

                passed_history = mock_agent.call_args_list[1].kwargs["history"]
                self.assertEqual(len(passed_history), 2)
                self.assertEqual(passed_history[0]["content"], "Solve 2x + 5 = 15")
                self.assertEqual(passed_history[1]["content"], "x = 5")

            # Verify stored sessions, messages, and db-runs
            sessions = self.client.get("/chat/sessions").json()["sessions"]
            self.assertEqual(len(sessions), 1)
            self.assertEqual(sessions[0]["title"], "Solve 2x + 5 = 15")

            msgs = self.client.get(f"/chat/sessions/{session_id}/messages").json()["messages"]
            self.assertEqual([m["role"] for m in msgs], ["user", "assistant", "user", "assistant"])

            runs = self.client.get("/monitoring/db-runs").json()["runs"]
            self.assertEqual(len(runs), 2)
            self.assertEqual(runs[0]["status"], "success")

            # Invalid UUID returns 400
            self.assertEqual(self.client.get("/chat/sessions/not-a-uuid/messages").status_code, 400)

            # Deleting session cascades messages and returns 404 afterward
            deleted = self.client.delete(f"/chat/sessions/{session_id}")
            self.assertEqual(deleted.status_code, 200)
            self.assertTrue(deleted.json()["deleted"])
            self.assertEqual(self.client.get(f"/chat/sessions/{session_id}/messages").status_code, 404)

    def test_sb_secret_strips_bearer_header_and_health_hints(self):
        with patch.dict(
            os.environ,
            {
                "SUPABASE_URL": "https://example.supabase.co",
                "SUPABASE_SERVICE_ROLE_KEY": "sb_secret_dummy_key",
            },
        ):
            database._cached_client = None
            database._cached_credentials = None
            client = database.get_supabase_client()
            self.assertIsNotNone(client)
            self.assertNotIn("authorization", {k.lower() for k in client.postgrest.session.headers.keys()})
            self.assertEqual(client.postgrest.session.headers.get("apikey"), "sb_secret_dummy_key")

        with patch.dict(
            os.environ,
            {"SUPABASE_URL": "postgresql://bad-url", "SUPABASE_SERVICE_ROLE_KEY": "sb_secret_dummy"},
        ):
            database._cached_client = None
            database._cached_credentials = None
            health = self.client.get("/health")
            self.assertEqual(health.status_code, 200)
            self.assertEqual(health.json()["database"], "error")
            self.assertIn("SUPABASE_URL", health.json()["database_hint"])

    def test_root_route_and_rest_v1_url_normalization(self):
        root_resp = self.client.get("/")
        self.assertEqual(root_resp.status_code, 200)
        self.assertEqual(root_resp.json()["health"], "/health")

        with patch.dict(
            os.environ,
            {
                "SUPABASE_URL": "https://abc123.supabase.co/rest/v1/",
                "SUPABASE_SERVICE_ROLE_KEY": "sb_secret_dummy",
            },
        ):
            url, _ = database._get_credentials()
            self.assertEqual(url, "https://abc123.supabase.co")

        with patch.dict(
            os.environ,
            {
                "SUPABASE_URL": "https://supabase.com/dashboard/project/abc123",
                "SUPABASE_SERVICE_ROLE_KEY": "sb_secret_dummy",
            },
        ):
            health = self.client.get("/health")
            self.assertEqual(health.json()["database"], "error")
            self.assertIn("dashboard", health.json()["database_hint"].lower())

    def test_monitoring_filters_chain_and_sorts_trace_by_start_time(self):
        class _FakeRun:
            def __init__(self, run_id, name, start_iso, parent_id=None):
                self.id = run_id
                self.parent_run_id = parent_id
                self.trace_id = "trace-1"
                self.name = name
                self.run_type = "chain"
                self.error = None
                self.start_time = datetime.fromisoformat(start_iso)
                self.end_time = datetime.fromisoformat(start_iso)
                self.inputs = {}
                self.outputs = {}
                self.extra = {}
                self.total_tokens = 10
                self.prompt_tokens = 6
                self.completion_tokens = 4

        fake_client = MagicMock()
        fake_client.list_runs.side_effect = [
            [_FakeRun("r1", "LangGraph", "2026-12-11T10:00:00+00:00")],
            [
                _FakeRun("child-2", "SecondStep", "2026-12-11T10:00:02+00:00", parent_id="r1"),
                _FakeRun("child-1", "FirstStep", "2026-12-11T10:00:01+00:00", parent_id="r1"),
            ],
        ]

        with patch("monitoring._get_langsmith_client", return_value=fake_client):
            recent = monitoring.get_recent_runs(limit=10)
            self.assertEqual(len(recent), 1)
            fake_client.list_runs.assert_any_call(
                project_name=monitoring.get_project_name(),
                is_root=True,
                run_type="chain",
                limit=10,
            )

            trace = monitoring.get_run_trace("00000000-0000-0000-0000-000000000001")
            self.assertEqual([item["name"] for item in trace], ["FirstStep", "SecondStep"])
            self.assertTrue(all(item["start_time"] is not None for item in trace))

        bad_trace = self.client.get("/monitoring/runs/not-a-uuid/trace")
        self.assertEqual(bad_trace.status_code, 400)


if __name__ == "__main__":
    unittest.main()
