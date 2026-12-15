"""Regression tests for the smaller findings of the three audits of 2026-12-15
(audits/combined.md): one test per finding, named after what it guards."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "viz"))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
from test_studio import studio_srv  # noqa: E402,F401


def test_harvest_autotrain_loop_imports_presence(monkeypatch):
    """Audit finding: the loop imported omnicortex_remote without first
    importing remote_hosts (which puts it on the path), so the thread died."""
    import importlib
    import studio
    for m in [k for k in sys.modules if k in ("remote_hosts", "omnicortex_remote")
              or k.startswith("omnicortex_remote.")]:
        monkeypatch.delitem(sys.modules, m)
    monkeypatch.setattr(sys, "path", [p for p in sys.path if Path(p) != ROOT / "remote"])
    calls = []

    def stop(_s):
        calls.append(1)
        raise SystemExit
    monkeypatch.setattr(studio.time, "sleep", stop)
    with pytest.raises(SystemExit):
        studio.harvest_autotrain_loop()
    assert calls and importlib.util.find_spec("omnicortex_remote") is not None


def _answering(status, body):
    """A one-shot HTTP server that answers every request with status and JSON body."""
    import json
    import threading
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    class H(BaseHTTPRequestHandler):
        def _any(self):
            n = int(self.headers.get("Content-Length") or 0)
            self.rfile.read(n)
            data = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        do_PUT = do_GET = do_POST = _any

        def log_message(self, *a):
            pass
    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def test_upload_409_without_size_is_a_failure():
    """Audit finding: Studio treated a host's 409 refusal with no size as a
    resume hint and reported the upload as done."""
    import remote_hosts
    rem = remote_hosts.Remote(lambda: [], lambda links: None)
    srv = _answering(409, {"error": "this partial upload belongs to another controller"})
    rec = {"url": f"http://127.0.0.1:{srv.server_port}", "token": "t", "name": "h"}
    try:
        with pytest.raises(remote_hosts.RemoteError, match="another controller"):
            rem._put(rec, "/upload/a.gguf?offset=0", b"x")
        srv.shutdown()
        srv = _answering(409, {"error": "offset mismatch; resume from size", "size": 5})
        rec["url"] = f"http://127.0.0.1:{srv.server_port}"
        assert rem._put(rec, "/upload/a.gguf?offset=0", b"x")["size"] == 5
    finally:
        srv.shutdown()


def test_receive_page_writes_only_accepted_files_at_their_size():
    """Audit finding: the receive page wrote any file-begin the peer sent, outside
    the batch the user accepted, with no cap at the declared size."""
    html = (ROOT / "web" / "model_transfer.html").read_text()
    begin = html[html.index("async function beginReceive"):html.index("async function finishReceive")]
    assert "rec.accepted.get(String(m.id))" in begin and "rec.accepted.delete" in begin
    assert begin.index("rec.accepted") < begin.index("uniqueHandle")      # checked before any file is made
    assert "more data than the offered size" in html


def test_find_model_reuses_a_recent_scan_and_rescans_on_a_miss(studio_srv, tmp_path, monkeypatch):
    """Audit finding: every /v1 lookup rescanned every models folder."""
    import studio
    d = tmp_path / "models" / "pub" / "repo"
    d.mkdir(parents=True)
    (d / "a.gguf").write_bytes(b"GGUF")
    monkeypatch.setitem(studio.STATE, "models_dirs", [str(tmp_path / "models")])
    calls = []
    real = studio.scan_models
    monkeypatch.setattr(studio, "scan_models", lambda: calls.append(1) or real())
    studio._SCAN_CACHE.update(t=0.0)
    assert studio.find_model("repo/a")["name"] == "a.gguf"
    assert studio.find_model("repo/a")["name"] == "a.gguf"
    assert len(calls) == 1
    (d / "b.gguf").write_bytes(b"GGUF")
    assert studio.find_model("repo/b")["name"] == "b.gguf"      # a miss scans again
    assert len(calls) == 2
    (d / "a.gguf").unlink()
    assert studio.find_model("repo/a") is None                   # a hit on a deleted file scans again


def test_meta_cache_stays_bounded(studio_srv, tmp_path, monkeypatch):
    import studio
    d = tmp_path / "models" / "pub" / "repo"
    d.mkdir(parents=True)
    monkeypatch.setitem(studio.STATE, "models_dirs", [str(tmp_path / "models")])
    monkeypatch.setattr(studio, "_META_CACHE", {})
    f = d / "a.gguf"
    for i in range(200):
        f.write_bytes(b"GGUF" + b"x" * i)
        studio.scan_models()
    assert len(studio._META_CACHE) <= 2 * 1 + 64 + 1


def test_names_starting_with_a_dash_are_not_options():
    """Audit finding: model and ssh names starting with - reached lms, ollama and
    ssh as options."""
    sys.path.insert(0, str(ROOT / "remote"))
    from omnicortex_remote import agent as nsr
    with pytest.raises(nsr.ToolError):
        nsr.not_an_option("-oProxyCommand=evil")
    assert nsr.not_an_option("qwen3-8b") == "qwen3-8b"


def test_scoreboard_rate_limit_forgets_quiet_addresses():
    sys.path.insert(0, str(ROOT / "scripts"))
    import scoreboard_server as sb
    lim = sb.SubmitLimit(limit=2, window=100, max_addresses=10)
    assert lim.allow("a", 0) and lim.allow("a", 1) and not lim.allow("a", 2)
    for i in range(50):                             # one new address every 50 s
        assert lim.allow(f"10.0.0.{i}", 200 + 50 * i)
    assert len(lim.hits) <= 11                      # only recent ones are kept
    assert lim.allow("a", 5000)                     # its window has passed
