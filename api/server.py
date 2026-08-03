"""Safe, loopback-first TunaSwarm API server.

The Python server is the canonical local API. It uses only the standard
library and SQLite; it never contacts a freelance platform, payment provider,
registrar, exchange, or deployment service.
"""

from __future__ import annotations

import json
import sqlite3
import urllib.parse
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from allocation.profit_allocator import AllocationRules
from api.policy import validate_run_payload, validate_token_usage
from config.runtime import RuntimeConfig
from lib.sqlite import connect


class RequestTooLarge(ValueError):
    """Raised when a request exceeds the configured local body limit."""


def _db_paths(config: RuntimeConfig) -> tuple[Path, Path, Path]:
    return (
        config.data_dir / "workflow.db",
        config.data_dir / "tracking.db",
        config.data_dir / "allocation.db",
    )


def init_dbs(config: RuntimeConfig) -> None:
    config.data_dir.mkdir(parents=True, exist_ok=True)
    workflow_db, tracking_db, allocation_db = _db_paths(config)
    schemas = {
        workflow_db: config.root / "orchestration" / "schema.sql",
        tracking_db: config.root / "tracking" / "schema.sql",
        allocation_db: config.root / "allocation" / "schema.sql",
    }
    for db_path, schema_path in schemas.items():
        with connect(db_path) as connection:
            connection.executescript(schema_path.read_text(encoding="utf-8"))


def db_execute(db_path: Path, sql: str, params: tuple[Any, ...] = ()) -> list[tuple[Any, ...]]:
    with connect(db_path) as connection:
        return connection.execute(sql, params).fetchall()


class Handler(BaseHTTPRequestHandler):
    runtime: RuntimeConfig

    def log_message(self, format: str, *args: Any) -> None:
        return

    def _origin(self) -> str:
        request_origin = self.headers.get("Origin", "")
        allowed = self.runtime.allowed_origins or ("http://127.0.0.1:3000",)
        return request_origin if request_origin in allowed else allowed[0]

    def _send_json(self, code: int, obj: Any) -> None:
        payload = json.dumps(obj, default=str).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", self._origin())
        self.send_header("Access-Control-Allow-Methods", "GET,POST,PUT,OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def _read_json(self) -> dict[str, Any]:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError as exc:
            raise ValueError("invalid Content-Length") from exc
        if length > self.runtime.max_body_bytes:
            raise RequestTooLarge("request body is too large")
        body = self.rfile.read(length) if length else b"{}"
        try:
            value = json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError("request body must be valid JSON") from exc
        if not isinstance(value, dict):
            raise ValueError("request body must be a JSON object")
        return value

    def do_OPTIONS(self) -> None:  # noqa: N802
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", self._origin())
        self.send_header("Access-Control-Allow-Methods", "GET,POST,PUT,OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self) -> None:  # noqa: N802
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        query = urllib.parse.parse_qs(parsed.query)
        workflow_db, tracking_db, allocation_db = _db_paths(self.runtime)

        if path in ("/", ""):
            readme = self.runtime.root / "README.md"
            payload = (readme.read_text(encoding="utf-8") if readme.exists() else "# TunaSwarm\n").encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/markdown; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            return

        if path == "/api/health":
            return self._send_json(200, {"status": "ok", "service": "tunaswarm", "mode": "local_simulation"})

        if path == "/api/runs":
            rows = db_execute(workflow_db, "SELECT id, status, current_agent, current_step, total_steps, updated_at FROM workflow_runs ORDER BY created_at DESC")
            return self._send_json(200, [{"id": r[0], "status": r[1], "current_agent": r[2], "current_step": r[3], "total_steps": r[4], "updated_at": r[5]} for r in rows])

        if path.startswith("/api/runs/"):
            run_id = path.split("/")[3]
            rows = db_execute(workflow_db, "SELECT id, status, current_agent, current_step, total_steps, created_at, updated_at, finished_at, metadata FROM workflow_runs WHERE id = ?", (run_id,))
            if not rows:
                return self._send_json(404, {"error": "not found"})
            row = rows[0]
            return self._send_json(200, {"id": row[0], "status": row[1], "current_agent": row[2], "current_step": row[3], "total_steps": row[4], "created_at": row[5], "updated_at": row[6], "finished_at": row[7], "metadata": json.loads(row[8] or "{}")})

        if path == "/api/tokens/totals":
            run_id = query.get("project", [None])[0]
            sql = "SELECT COALESCE(SUM(est_cost_usd),0) FROM token_usages"
            params: tuple[Any, ...] = ()
            if run_id:
                sql += " WHERE run_id = ?"
                params = (run_id,)
            total = float(db_execute(tracking_db, sql, params)[0][0] or 0.0)
            return self._send_json(200, {"run_id": run_id, "total_cost_usd": total})

        if path == "/api/tokens/budgets":
            rows = db_execute(tracking_db, "SELECT agent_id, budget_per_run, max_consecutive_runs, updated_at FROM agent_budgets ORDER BY agent_id")
            return self._send_json(200, [{"agent_id": r[0], "budget_per_run": r[1], "max_consecutive_runs": r[2], "updated_at": r[3]} for r in rows])

        if path == "/api/allocation/rules":
            rules_path = self.runtime.data_dir / "allocation_rules.json"
            if not rules_path.exists():
                return self._send_json(200, AllocationRules().to_dict())
            try:
                return self._send_json(200, AllocationRules.from_dict(json.loads(rules_path.read_text(encoding="utf-8")).copy()).to_dict())
            except (ValueError, json.JSONDecodeError):
                return self._send_json(500, {"error": "stored allocation rules are invalid"})

        if path == "/api/allocation/history":
            rows = db_execute(allocation_db, "SELECT id, year, month, owner_payout_usd, ai_reinvestment_usd, emergency_reserve_usd, rules_snapshot, created_at FROM monthly_allocations ORDER BY year DESC, month DESC")
            return self._send_json(200, [{"id": r[0], "year": r[1], "month": r[2], "owner_payout_usd": r[3], "ai_reinvestment_usd": r[4], "emergency_reserve_usd": r[5], "rules": json.loads(r[6]), "created_at": r[7]} for r in rows])

        return self._send_json(404, {"error": "not found", "path": path})

    def do_POST(self) -> None:  # noqa: N802
        try:
            body = self._read_json()
        except RequestTooLarge as exc:
            return self._send_json(413, {"error": str(exc)})
        except ValueError as exc:
            return self._send_json(400, {"error": str(exc)})

        path = urllib.parse.urlparse(self.path).path
        workflow_db, tracking_db, _ = _db_paths(self.runtime)
        if path == "/api/runs":
            try:
                payload = validate_run_payload(body)
            except ValueError as exc:
                return self._send_json(400, {"error": str(exc)})
            if db_execute(workflow_db, "SELECT id FROM workflow_runs WHERE id = ?", (payload["run_id"],)):
                return self._send_json(409, {"error": "run already exists", "run_id": payload["run_id"]})
            now = datetime.now(timezone.utc).isoformat()
            with connect(workflow_db) as connection:
                connection.execute("INSERT INTO workflow_runs (id, status, current_agent, current_step, total_steps, created_at, updated_at, metadata) VALUES (?, ?, ?, ?, ?, ?, ?, ?)", (payload["run_id"], "running", None, 0, payload["total_steps"], now, now, json.dumps(payload["metadata"])))
                connection.execute("INSERT INTO workflow_events (run_id, ts, agent_id, event_type, payload) VALUES (?, ?, ?, ?, ?)", (payload["run_id"], now, "system", "run_started", json.dumps({"total_steps": payload["total_steps"]})))
            return self._send_json(201, {"id": payload["run_id"], "status": "running", "mode": "local_simulation"})

        if path.startswith("/api/runs/") and path.endswith("/complete"):
            run_id = path.split("/")[3]
            rows = db_execute(workflow_db, "SELECT status, current_step, total_steps FROM workflow_runs WHERE id = ?", (run_id,))
            if not rows:
                return self._send_json(404, {"error": "not found", "run_id": run_id})
            status, current_step, total_steps = rows[0]
            if status != "running" or current_step >= total_steps:
                return self._send_json(409, {"error": "run is not active", "run_id": run_id})
            agent_id = str(body.get("agent_id") or "system").strip()[:120]
            payload = body.get("payload") or {}
            if not isinstance(payload, dict):
                return self._send_json(400, {"error": "payload must be a JSON object"})
            next_step = min(current_step + 1, total_steps)
            now = datetime.now(timezone.utc).isoformat()
            with connect(workflow_db) as connection:
                connection.execute("UPDATE workflow_runs SET current_step = ?, current_agent = ?, updated_at = ? WHERE id = ?", (next_step, agent_id, now, run_id))
                connection.execute("INSERT INTO workflow_events (run_id, ts, agent_id, event_type, payload) VALUES (?, ?, ?, ?, ?)", (run_id, now, agent_id, "agent_completed", json.dumps(payload)))
            return self._send_json(200, {"run_id": run_id, "current_step": next_step, "total_steps": total_steps})

        if path == "/api/tokens/usage":
            try:
                usage = validate_token_usage(body)
            except ValueError as exc:
                return self._send_json(400, {"error": str(exc)})
            now = datetime.now(timezone.utc).isoformat()
            with connect(tracking_db) as connection:
                connection.execute("INSERT INTO token_usages (ts, run_id, agent_id, prompt_tokens, completion_tokens, total_tokens, est_cost_usd, model) VALUES (?, ?, ?, ?, ?, ?, ?, ?)", (now, usage["run_id"], usage["agent_id"], usage["prompt_tokens"], usage["completion_tokens"], usage["total_tokens"], usage["est_cost_usd"], usage["model"]))
            return self._send_json(201, {"recorded": True})

        return self._send_json(404, {"error": "not found", "path": path})

    def do_PUT(self) -> None:  # noqa: N802
        try:
            body = self._read_json()
        except RequestTooLarge as exc:
            return self._send_json(413, {"error": str(exc)})
        except ValueError as exc:
            return self._send_json(400, {"error": str(exc)})
        path = urllib.parse.urlparse(self.path).path
        if path == "/api/allocation/rules":
            try:
                rules = AllocationRules.from_dict(body)
            except (TypeError, ValueError) as exc:
                return self._send_json(400, {"error": str(exc)})
            self.runtime.data_dir.mkdir(parents=True, exist_ok=True)
            (self.runtime.data_dir / "allocation_rules.json").write_text(json.dumps(rules.to_dict(), indent=2), encoding="utf-8")
            return self._send_json(200, {"saved": True, "rules": rules.to_dict()})
        return self._send_json(404, {"error": "not found", "path": path})


def create_server(config: RuntimeConfig | None = None) -> ThreadingHTTPServer:
    runtime = config or RuntimeConfig.from_env()
    init_dbs(runtime)

    class ConfiguredHandler(Handler):
        pass

    ConfiguredHandler.runtime = runtime
    server = ThreadingHTTPServer((runtime.host, runtime.port), ConfiguredHandler)
    server.daemon_threads = True
    return server


def main() -> None:
    config = RuntimeConfig.from_env()
    server = create_server(config)
    print(f"TunaSwarm local API on http://{config.host}:{server.server_address[1]}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
