#!/usr/bin/env python3
"""Deterministic, local-only Studio API for the Godot client's UI journey."""
from __future__ import annotations

import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock

LOCK = Lock()
CALLS: list[dict] = []
JOBS: list[dict] = []
PROJECTS: list[dict] = []
LAB_RUNNING = False

MODEL = {
    "id": "fake-model",
    "path": "/fake/models/fake-model-Q4_K_M.gguf",
    "size": 1_073_741_824,
    "quant": "Q4_K_M",
    "arch": "llama",
}


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *_args) -> None:
        pass

    def _body(self) -> dict:
        size = int(self.headers.get("Content-Length", "0") or "0")
        if not size:
            return {}
        raw = self.rfile.read(size)
        try:
            value = json.loads(raw)
            return value if isinstance(value, dict) else {}
        except (ValueError, UnicodeDecodeError):
            return {}

    def _send(self, code: int, value) -> None:
        body = json.dumps(value, separators=(",", ":")).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _record(self, method: str, body=None) -> None:
        with LOCK:
            CALLS.append({"method": method, "path": self.path.split("?", 1)[0], "body": body or {}})

    def do_GET(self) -> None:
        self._record("GET")
        path = self.path.split("?", 1)[0]
        if path == "/api/status":
            return self._send(200, {
                "role": "owner", "id": "godot-ui-fake", "workspace": "ui-test",
                "auto_ready": True, "started": 1,
            })
        if path == "/api/models":
            return self._send(200, [MODEL])
        if path == "/api/jobs/defaults":
            return self._send(200, {
                "root": "/tmp/godot-ui-test", "workspace": "ui-test",
                "gguf": "", "cett": "", "server": "", "llama": "", "traces": "",
            })
        if path == "/api/jobs/specs":
            return self._send(200, {
                "ui_probe": {
                    "title": "UI probe", "group": "Test", "help": "A safe fake-only job",
                    "fields": [
                        {"name": "enabled", "kind": "bool", "default": False, "choices": None, "required": False},
                        {"name": "mode", "kind": "str", "default": "quick", "choices": ["quick", "full"], "required": False},
                        {"name": "prompt", "kind": "str", "default": "hello", "choices": None, "required": False},
                    ],
                },
            })
        if path == "/api/jobs":
            with LOCK:
                return self._send(200, list(JOBS))
        if path.startswith("/api/jobs/") and path.endswith("/log"):
            return self._send(200, {"log": "fake job completed; no process was launched"})
        if path == "/api/projects":
            with LOCK:
                return self._send(200, {"projects": list(PROJECTS)})
        if path == "/api/projects/project-e2e":
            with LOCK:
                project_status = next((p["status"] for p in PROJECTS if p["id"] == "project-e2e"), "draft")
            return self._send(200, {
                "id": "project-e2e", "title": "Godot UI project", "status": project_status,
                "version": 1, "requirements": {}, "tasks": [],
            })
        if path == "/api/workspaces":
            return self._send(200, {"workspaces": [{
                "name": "ui-test", "active": True,
                "resolved": {"root": "/tmp/godot-ui-test", "models_dirs": ["/tmp/models"]},
            }]})
        if path == "/api/settings":
            return self._send(200, {
                "subjects": {"general": {"best": "fake-model", "chosen": None}},
                "models": ["fake-model"],
                "tool_rules": {"default": "ask", "rules": [], "categories": {"filesystem": "ask"}},
                "tool_kinds": ["filesystem"],
            })
        if path == "/api/doctor":
            return self._send(200, {"checks": []})
        if path == "/api/requirements":
            return self._send(200, {"features": {}})
        if path == "/api/features/list":
            return self._send(200, {"dicts": [], "emotions": [], "graphs": []})
        if path == "/api/review":
            return self._send(200, {"models": []})
        if path == "/api/traces":
            return self._send(200, {"traces": []})
        if path == "/api/lab":
            return self._send(200, {"services": {
                "fake_service": {
                    "running": LAB_RUNNING,
                    "desc": "A deterministic fake service used by the Godot UI test.",
                    "port": 18766,
                },
            }})
        if path == "/__test__/seen":
            with LOCK:
                return self._send(200, {"calls": list(CALLS)})
        return self._send(404, {"error": "fake Studio has no route " + path})

    def do_POST(self) -> None:
        body = self._body()
        self._record("POST", body)
        path = self.path.split("?", 1)[0]
        if path == "/v1/chat/completions":
            return self._send(200, {
                "model": "fake-model",
                "choices": [{"message": {"role": "assistant", "content": "fake reply: 4"}}],
            })
        if path == "/api/trace":
            return self._send(200, {
                "prob": [0.1, 0.8, 0.2], "flagged": [1], "max": 0.8,
                "url": "/viz/fake-trace/",
            })
        if path == "/api/jobs":
            job = {
                "id": "job-e2e", "kind": body.get("kind"), "title": "UI probe",
                "status": "done", "started": 1,
            }
            with LOCK:
                JOBS[:] = [job]
            return self._send(200, {"id": "job-e2e"})
        if path == "/api/projects":
            project = {"id": "project-e2e", "title": body.get("title", "Godot UI project"), "status": "draft"}
            with LOCK:
                PROJECTS[:] = [project]
            return self._send(200, {"id": "project-e2e"})
        if path.startswith("/api/projects/project-e2e/"):
            with LOCK:
                for project in PROJECTS:
                    project["status"] = "approved"
            return self._send(200, {"ok": True})
        if path in ("/api/settings/tool-rules", "/api/settings/subjects"):
            return self._send(200, {"ok": True})
        if path == "/api/lab/start":
            global LAB_RUNNING
            LAB_RUNNING = True
            return self._send(200, {"ok": True, "running": True})
        if path == "/api/lab/stop":
            LAB_RUNNING = False
            return self._send(200, {"ok": True, "running": False})
        if path == "/api/review/summary":
            return self._send(200, {
                "n": 0, "n_right": 0, "n_wrong": 0, "error_rate": None,
                "note": "fake review response", "top": [], "timeline": [],
            })
        return self._send(404, {"error": "fake Studio has no route " + path})


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=18765)
    args = parser.parse_args()
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"fake Studio listening at http://{args.host}:{args.port}", flush=True)
    try:
        server.serve_forever()
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
