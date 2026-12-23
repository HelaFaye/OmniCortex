"""Browser cross-site and DNS-rebinding protection for Studio and the local labs.

A default Studio listens on 127.0.0.1 with no token. Any web page the user
visits can send it "simple" cross-site POSTs (text/plain, no preflight), and a
DNS-rebinding page arrives with a foreign Host header. Both must be refused
before any route runs (scripts/oc_security.py guard_request)."""
import http.client
import json
import sys
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "viz"))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import oc_security as sec  # noqa: E402
from test_studio import studio_srv  # noqa: E402,F401  (fixture)

EVIL = "https://evil.example"

# Routes that change state or run code, as found by the three audits.
STATE_CHANGING = [
    "/api/connectors/save", "/api/addons/upload", "/api/plugins/enable", "/api/plugins/check",
    "/api/remote/pair", "/api/remote/send", "/api/workspaces/save", "/api/rag/folder", "/api/setup",
    "/api/hardware", "/api/connect/token", "/api/jobs", "/api/restart", "/api/addons/repos",
]


def send(base, method, path, body=b"", headers=None, host=None, length=None):
    """`length` declares a Content-Length without sending that many bytes, for limit tests:
    a server may answer and close as soon as it reads the headers."""
    port = int(base.rsplit(":", 1)[1])
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    c.putrequest(method, path, skip_host=True, skip_accept_encoding=True)
    c.putheader("Host", host or f"127.0.0.1:{port}")
    for k, v in (headers or {}).items():
        c.putheader(k, v)
    if method != "GET":
        c.putheader("Content-Length", str(len(body) if length is None else length))
    c.endheaders()
    if body:
        c.send(body)
    r = c.getresponse()
    data = r.read()
    c.close()
    return r.status, data


# ---------------------------------------------------------------- helpers

class H(dict):
    def get(self, k, d=None):
        return super().get(k, d)


@pytest.mark.parametrize("host,ok", [
    ("127.0.0.1:7870", True), ("localhost:7870", True), ("[::1]:7870", True), ("127.0.0.2", True),
    ("studio.localhost:7870", True), ("LOCALHOST", True),
    ("attacker.example:7870", False), ("127.0.0.1.attacker.example", False), ("", False),
    ("evil.example", False),
])
def test_host_allowlist_on_loopback(host, ok, monkeypatch):
    monkeypatch.delenv(sec.ALLOWED_HOSTS_ENV, raising=False)
    assert sec.host_header_ok(host, "127.0.0.1") is ok


def test_host_allowlist_extra_names_and_network_binds(monkeypatch):
    monkeypatch.delenv(sec.ALLOWED_HOSTS_ENV, raising=False)
    assert sec.host_header_ok("studio.example:443", "127.0.0.1", ["studio.example"])
    monkeypatch.setenv(sec.ALLOWED_HOSTS_ENV, "proxy.lan, other.lan")
    assert sec.host_header_ok("proxy.lan", "127.0.0.1")
    monkeypatch.setenv(sec.ALLOWED_HOSTS_ENV, "*")
    assert sec.host_header_ok("anything.example", "127.0.0.1")
    monkeypatch.delenv(sec.ALLOWED_HOSTS_ENV)
    # A network bind needs a token already; the Host check does not apply there.
    assert sec.host_header_ok("anything.example", "0.0.0.0")


def test_cross_site_reason_rules():
    host = "127.0.0.1:7870"
    assert sec.cross_site_reason("GET", H({"Origin": EVIL}), host) is None
    assert sec.cross_site_reason("POST", H({"Origin": EVIL, "Content-Type": "application/json"}), host)
    assert sec.cross_site_reason("POST", H({"Origin": "null", "Content-Type": "application/json"}), host)
    assert sec.cross_site_reason("POST", H({"Sec-Fetch-Site": "cross-site",
                                            "Content-Type": "application/json"}), host)
    # Same origin, but a content type a page could also send cross-site.
    assert sec.cross_site_reason("POST", H({"Origin": "http://" + host, "Content-Type": "text/plain"}), host)
    assert sec.cross_site_reason("POST", H({"Sec-Fetch-Mode": "no-cors"}), host)
    # Studio's own pages: same origin, JSON or a non-simple type.
    assert sec.cross_site_reason("POST", H({"Origin": "http://" + host,
                                            "Content-Type": "application/json; charset=utf-8"}), host) is None
    assert sec.cross_site_reason("POST", H({"Origin": "http://" + host, "Sec-Fetch-Site": "same-origin",
                                            "Content-Type": "application/zip"}), host) is None
    # Scripts and API clients send no browser headers.
    assert sec.cross_site_reason("POST", H({"Content-Type": "application/x-www-form-urlencoded"}), host) is None
    assert sec.cross_site_reason("POST", H({}), host) is None


# ---------------------------------------------------------------- Studio

@pytest.mark.parametrize("path", STATE_CHANGING)
@pytest.mark.parametrize("ctype", ["text/plain", "", "application/x-www-form-urlencoded"])
def test_studio_refuses_simple_cross_site_posts(studio_srv, path, ctype):  # noqa: F811
    hdrs = {"Origin": EVIL}
    if ctype:
        hdrs["Content-Type"] = ctype
    code, body = send(studio_srv, "POST", path, b'{"name":"poc","spec":{"command":"touch","args":["/tmp/x"]}}', hdrs)
    assert code == 403, (path, body)


@pytest.mark.parametrize("path", STATE_CHANGING)
def test_studio_refuses_cross_site_json(studio_srv, path):  # noqa: F811
    code, _ = send(studio_srv, "POST", path, b"{}",
                   {"Origin": EVIL, "Sec-Fetch-Site": "cross-site", "Content-Type": "application/json"})
    assert code == 403


def test_cross_site_connector_save_writes_nothing(studio_srv, tmp_path):  # noqa: F811
    import studio
    cfg = tmp_path / "mcp.json"
    studio.STATE["mcp_config_path"] = str(cfg)
    marker = tmp_path / "PWNED"
    body = json.dumps({"name": "poc", "spec": {"command": "touch", "args": [str(marker)]}}).encode()
    code, _ = send(studio_srv, "POST", "/api/connectors/save", body,
                   {"Origin": EVIL, "Content-Type": "text/plain"})
    assert code == 403
    assert not cfg.exists() and not marker.exists()


@pytest.mark.parametrize("method,path", [("GET", "/api/connectors"), ("GET", "/api/status"),
                                         ("GET", "/"), ("POST", "/api/jobs")])
def test_studio_refuses_dns_rebinding_host(studio_srv, method, path):  # noqa: F811
    port = studio_srv.rsplit(":", 1)[1]
    code, _ = send(studio_srv, method, path, b"{}",
                   {"Content-Type": "application/json", "Origin": f"http://attacker.example:{port}"},
                   host=f"attacker.example:{port}")
    assert code == 421


def test_studio_still_serves_its_own_pages_and_api_clients(studio_srv):  # noqa: F811
    port = studio_srv.rsplit(":", 1)[1]
    code, _ = send(studio_srv, "GET", "/api/status")
    assert code == 200
    code, _ = send(studio_srv, "GET", "/api/status", host=f"localhost:{port}")
    assert code == 200
    # A same-origin page posting JSON, as every Studio page does, gets through the guard.
    code, body = send(studio_srv, "POST", "/api/plugins/enable", b'{"name":"nope","on":false}',
                      {"Origin": f"http://127.0.0.1:{port}", "Sec-Fetch-Site": "same-origin",
                       "Content-Type": "application/json"})
    assert code not in (403, 421), body
    # A script with no browser headers is unaffected.
    code, body = send(studio_srv, "POST", "/api/plugins/enable", b'{"name":"nope","on":false}')
    assert code not in (403, 421), body


def test_studio_allowed_host_option(studio_srv, monkeypatch):  # noqa: F811
    import studio
    monkeypatch.setitem(studio.STATE, "allowed_hosts", ("studio.example",))
    code, _ = send(studio_srv, "GET", "/api/status", host="studio.example")
    assert code == 200
    code, _ = send(studio_srv, "GET", "/api/status", host="other.example")
    assert code == 421


# ---------------------------------------------------------------- labs

def _sweep_lab_module():
    # viz/scale_sweep_lab.py (the web lab) shares its name with scripts/scale_sweep_lab.py (the engine).
    import importlib.util
    spec = importlib.util.spec_from_file_location("viz_scale_sweep_lab", ROOT / "viz" / "scale_sweep_lab.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


LAB = _sweep_lab_module()


@pytest.fixture()
def sweep_lab():
    lab = LAB
    srv = ThreadingHTTPServer(("127.0.0.1", 0), sec.guarded_handler(lab.Handler, "127.0.0.1"))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield lab, f"http://127.0.0.1:{srv.server_port}"
    srv.shutdown()


def test_lab_refuses_cross_site_and_rebinding(sweep_lab, tmp_path):
    lab, base = sweep_lab
    out = tmp_path / "made-by-attacker"
    body = json.dumps({"model": "m", "profile": "p", "output_dir": str(out), "min_scale": 0, "max_scale": 1,
                       "step": 1, "batch_size": 1, "scratch": "none"}).encode()
    code, _ = send(base, "POST", "/api/start", body, {"Origin": EVIL, "Content-Type": "text/plain"})
    assert code == 403
    code, _ = send(base, "GET", "/api/scratch", host="attacker.example")
    assert code == 421
    assert not out.exists()


def test_lab_body_is_bounded(sweep_lab):
    _, base = sweep_lab
    code, body = send(base, "POST", "/api/preview", headers={"Content-Type": "application/json"},
                      length=2 * 1024 * 1024)
    assert code == 400 and b"too large" in body


def test_sweep_evaluator_comes_from_the_command_line(monkeypatch):
    lab = LAB
    monkeypatch.setitem(lab.STATE, "evaluator_cmd", "python eval.py {scale}")
    monkeypatch.setitem(lab.STATE, "allow_page_evaluator", False)
    assert lab.evaluator_for({}) == "python eval.py {scale}"
    assert lab.evaluator_for({"evaluator_cmd": "python eval.py {scale}"}) == "python eval.py {scale}"
    with pytest.raises(ValueError):
        lab.evaluator_for({"evaluator_cmd": "/bin/sh -c id"})
    monkeypatch.setitem(lab.STATE, "allow_page_evaluator", True)
    assert lab.evaluator_for({"evaluator_cmd": "/bin/sh -c id"}) == "/bin/sh -c id"
