"""Connectors: MCP servers added, edited, turned off and removed from Settings; Claude set-up on Connect."""
import json
import os
import pytest
import stat
import sys
import time
from concurrent.futures import Future
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "viz"))
sys.path.insert(0, str(ROOT / "scripts"))
import mcp_client  # noqa: E402
import oc_connect  # noqa: E402
from test_studio import call, studio_srv  # noqa: E402,F401

FAKE = str(ROOT / "tests" / "fake_mcp_server.py")
FAKE_RECOVERY = str(ROOT / "tests" / "fake_mcp_recovery_server.py")


def test_config_edits_keep_secrets_and_other_keys(tmp_path):
    p = tmp_path / "mcp.json"
    p.write_text(json.dumps({"other": 1, "mcpServers": {"web": {"url": "https://h/mcp", "timeout": 9,
                                                                 "headers": {"X-Key": "s3cret"}}}}))
    assert mcp_client.public_spec(json.loads(p.read_text())["mcpServers"]["web"])["headers"] == {"X-Key": mcp_client.MASK}
    # The page sends the mask back for a header it did not change: the saved value stays.
    mcp_client.save_server(p, "web", {"url": "https://h2/mcp", "headers": {"X-Key": mcp_client.MASK}})
    cfg = json.loads(p.read_text())
    assert cfg["other"] == 1 and cfg["mcpServers"]["web"] == {"url": "https://h2/mcp", "timeout": 9,
                                                             "headers": {"X-Key": "s3cret"}, "trust": "unknown"}
    assert mcp_client.public_spec(cfg["mcpServers"]["web"])["trust"] == "unknown"
    mcp_client.save_server(p, "web", {"url": "https://h2/mcp", "trust": "trusted"})
    mcp_client.save_server(p, "web", {"url": "https://h2/mcp"})  # an editor that omits trust preserves it
    assert json.loads(p.read_text())["mcpServers"]["web"]["trust"] == "trusted"
    assert stat.S_IMODE(os.stat(p).st_mode) == 0o600
    mcp_client.save_server(p, "files", {"command": "npx", "args": ["-y", "srv"], "env": {"A": "${env:HOME}"}})
    assert mcp_client.public_spec(json.loads(p.read_text())["mcpServers"]["files"])["env"] == {"A": "${env:HOME}"}
    mcp_client.save_server(p, "files2", {"command": "npx"}, old_name="files")      # rename
    assert set(json.loads(p.read_text())["mcpServers"]) == {"web", "files2"}
    mcp_client.set_disabled(p, "web", True)
    assert json.loads(p.read_text())["mcpServers"]["web"]["disabled"] is True
    mcp_client.remove_server(p, "files2")
    for bad in [("x y", {"url": "https://h"}), ("ok", {"url": "ftp://h"}), ("ok", {}),
                ("ok", {"url": "https://h", "trust": "admin"}),
                ("ok", {"url": "https://h", "headers": {"A": "1\r\nB: 2"}}), ("ok", {"command": "x", "env": {"1A": "v"}}),
                ("web", {"url": "https://h", "headers": {"New": mcp_client.MASK}})]:
        try:
            mcp_client.save_server(p, *bad)
        except ValueError:
            continue
        raise AssertionError(bad)


def test_connectors_api(studio_srv, tmp_path):
    import studio
    studio.STATE.update(mcp_config=None, mcp_config_path=str(tmp_path / "mcp.json"), mcp=None)
    code, c = call(studio_srv, "/api/connectors")
    assert code == 200 and c["servers"] == [] and not c["exists"]
    code, c = call(studio_srv, "/api/connectors/save",
                   {"name": "calc", "spec": {"command": sys.executable, "args": [FAKE]}})
    assert code == 200 and c["exists"] and c["servers"][0]["name"] == "calc"
    assert c["servers"][0]["connected"] and c["servers"][0]["tools"]
    assert c["servers"][0]["trust"] == "unknown"
    assert c["servers"][0]["spec"]["trust"] == "unknown"
    code, t = call(studio_srv, "/api/mcp/test", {"server": "calc"})
    assert code == 200 and t["ok"] and t["probe_skipped"] and t["called"] is None
    code, c = call(studio_srv, "/api/connectors/trust", {"name": "calc", "trust": "trusted"})
    assert code == 200 and c["servers"][0]["trust"] == "trusted"
    code, bad_trust = call(studio_srv, "/api/connectors/trust", {"name": "calc", "trust": "owner"})
    assert code == 400
    code, c = call(studio_srv, "/api/connectors/toggle", {"name": "calc", "disabled": True})
    assert c["servers"][0]["disabled"] and not c["servers"][0]["connected"]
    code, r = call(studio_srv, "/api/connectors/save", {"name": "bad name", "spec": {"url": "https://h"}})
    assert code == 400
    code, c = call(studio_srv, "/api/connectors/remove", {"name": "calc"})
    assert code == 200 and c["servers"] == []
    _, page = call(studio_srv, "/settings")
    assert 'id="connectors"' in page and "Add connector" in page
    assert 'id="cntrust"' in page and "Unreviewed (default)" in page and "Untrusted" in page
    studio.STATE.update(mcp=None, mcp_config=None)


def test_mcp_bridge_timeout_cannot_dispatch_after_cancellation():
    bridge = mcp_client._Bridge(Future())
    assert bridge.cancel_before_dispatch()
    assert not bridge.mark_dispatched()
    assert bridge.fut.cancelled()
    assert not bridge.was_dispatched

    dispatched = mcp_client._Bridge(Future())
    assert dispatched.mark_dispatched()
    assert dispatched.was_dispatched
    assert not dispatched.cancel_before_dispatch()


def test_mcp_reconnects_after_dispatched_transport_failure(tmp_path):
    config = tmp_path / "mcp.json"
    config.write_text(json.dumps({
        "mcpServers": {
            "calc": {"command": sys.executable, "args": [FAKE_RECOVERY], "timeout": 10}
        }
    }))
    hub = mcp_client.MCPHub(config)
    try:
        hub.connect(timeout=15)
        initial = next(row for row in hub.status() if row["name"] == "calc")
        assert initial["connected"], initial

        ok, message = hub.call("calc__crash", {}, timeout=10)
        assert not ok
        assert "OUTCOME UNKNOWN" in message
        assert "Do NOT retry" in message

        deadline = time.monotonic() + 15
        recovered = None
        while time.monotonic() < deadline:
            recovered = next(row for row in hub.status() if row["name"] == "calc")
            if recovered["connected"] and recovered["reconnect_count"] >= 1:
                break
            time.sleep(0.1)
        assert recovered and recovered["connected"], recovered
        assert recovered["reconnect_count"] >= 1

        ok, result = hub.call("calc__echo", {"text": "reconnected"}, timeout=10)
        assert ok and "reconnected" in result
    finally:
        hub.close()


def test_mcp_dispatched_timeout_resets_session_without_retry(tmp_path):
    config = tmp_path / "mcp.json"
    config.write_text(json.dumps({
        "mcpServers": {
            "calc": {"command": sys.executable, "args": [FAKE_RECOVERY], "timeout": 10}
        }
    }))
    hub = mcp_client.MCPHub(config)
    try:
        hub.connect(timeout=15)
        ok, message = hub.call("calc__slow", {}, timeout=0.2)
        assert not ok
        assert "OUTCOME UNKNOWN" in message
        assert "Do NOT retry" in message

        deadline = time.monotonic() + 15
        recovered = None
        while time.monotonic() < deadline:
            recovered = next(row for row in hub.status() if row["name"] == "calc")
            if recovered["connected"] and recovered["reconnect_count"] >= 1:
                break
            time.sleep(0.1)
        assert recovered and recovered["connected"], recovered
        assert recovered["reconnect_count"] >= 1

        ok, result = hub.call("calc__echo", {"text": "after timeout"}, timeout=10)
        assert ok and "after timeout" in result
    finally:
        hub.close()


def test_claude_instructions():
    s = oc_connect.snippets("http://127.0.0.1:7870", token="t")
    assert s["claude_code"]["http"].startswith("claude mcp add --transport http --scope user omnicortex "
                                               "http://127.0.0.1:7870/mcp")
    assert '--header "Authorization: Bearer <your Studio token>"' in s["claude_code"]["http"]
    assert " -- " in s["claude_code"]["stdio"] and "oc_mcp.py" in s["claude_code"]["stdio"]
    assert "--header" not in oc_connect.snippets("http://127.0.0.1:7870")["claude_code"]["http"]


def test_server_trust_level_defaults_and_rejects_unknown_values():
    assert mcp_client.trust_level({}) == "unknown"
    assert mcp_client.trust_level({"trust": "trusted"}) == "trusted"
    assert mcp_client.trust_level({"trust": "untrusted"}) == "untrusted"
    assert mcp_client.trust_level({"trust": "allow-all"}) == "unknown"


def test_plugin_server_trust_override_does_not_replace_plugin_transport(tmp_path):
    config = tmp_path / "mcp.json"
    hub = object.__new__(mcp_client.MCPHub)
    hub.config_path = config
    # A plugin cannot self-promote. With no operator override, even a trusted claim
    # supplied alongside the plugin transport must resolve to unknown.
    hub.extra = lambda: {"plugin.server": {"command": sys.executable, "args": [FAKE], "trust": "trusted"}}
    loaded = hub.load()[mcp_client._safe("plugin.server")]
    assert loaded["command"] == sys.executable and loaded["args"] == [FAKE]
    assert mcp_client.trust_level(loaded) == "unknown"

    # Only the separate operator-owned trust-only entry can change the effective level.
    mcp_client.set_trust(config, "plugin.server", "trusted")
    saved = json.loads(config.read_text())["mcpServers"]["plugin.server"]
    assert saved == {"trust": "trusted"}
    assert hub.load()[mcp_client._safe("plugin.server")]["trust"] == "trusted"
    mcp_client.set_trust(config, "plugin.server", "untrusted")
    assert hub.load()[mcp_client._safe("plugin.server")]["trust"] == "untrusted"
    # Trust is keyed by the exact original plugin name, not the sanitized MCP
    # function prefix. A distinct connector with the same normalized name stays unknown.
    collision_config = tmp_path / "collision-mcp.json"
    mcp_client.set_trust(collision_config, "plugin.server", "trusted")
    collision_hub = object.__new__(mcp_client.MCPHub)
    collision_hub.config_path = collision_config
    collision_hub.extra = lambda: {"plugin_server": {"command": sys.executable, "args": [FAKE]}}
    normalized = collision_hub.load()[mcp_client._safe("plugin_server")]
    assert mcp_client.trust_level(normalized) == "unknown"
    with pytest.raises(ValueError):
        mcp_client.set_trust(config, "plugin.server", "admin")


def test_mcp_tool_info_only_honors_autoapprove_for_trusted_server():
    from types import SimpleNamespace
    hub = object.__new__(mcp_client.MCPHub)
    tool = SimpleNamespace(name="read", annotations=SimpleNamespace(
        read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False))
    hub.conns = {"web": SimpleNamespace(connected=True, tools=[tool])}
    hub.specs = {"web": {"trust": "unknown", "autoApprove": True}}

    info = hub.tool_info("web__read")
    assert info["trust"] == "unknown" and info["annotations"]["readOnlyHint"] is True
    assert not hub.auto_approved("web__read")

    hub.specs["web"]["trust"] = "untrusted"
    assert hub.tool_info("web__read")["trust"] == "untrusted"
    assert not hub.auto_approved("web__read")

    hub.specs["web"]["trust"] = "trusted"
    assert hub.auto_approved("web__read")


def test_http_connector_transport_defaults_and_explicit_sse(tmp_path):
    path = tmp_path / "mcp.json"
    mcp_client.save_server(path, "streamable", {"url": "https://example.test/mcp"})
    assert "transport" not in mcp_client.read_config(path)["mcpServers"]["streamable"]
    mcp_client.save_server(path, "events", {"url": "https://example.test/sse", "transport": "sse"})
    assert mcp_client.read_config(path)["mcpServers"]["events"]["transport"] == "sse"
    try:
        mcp_client.save_server(path, "bad", {"url": "https://example.test/mcp", "transport": "websocket"})
        assert False, "unsupported transport should fail"
    except ValueError:
        pass



def test_mcp_servers_json_is_canonical_with_single_file_legacy_fallback(tmp_path, monkeypatch):
    canonical = tmp_path / "mcp_servers.json"
    legacy = tmp_path / "mcp.json"
    monkeypatch.setattr(mcp_client, "DEFAULT_CONFIG", canonical)
    monkeypatch.setattr(mcp_client, "LEGACY_CONFIG", legacy)
    assert mcp_client.default_config_path() == canonical
    legacy.write_text(json.dumps({"mcpServers": {"old": {"url": "http://127.0.0.1:8765/mcp"}}}))
    assert mcp_client.default_config_path() == legacy
    canonical.write_text(json.dumps({"mcpServers": {"new": {"url": "http://127.0.0.1:8766/mcp"}}}))
    assert mcp_client.default_config_path() == canonical


def test_mcp_result_cap_is_utf8_byte_bounded(monkeypatch):
    monkeypatch.setattr(mcp_client, "MAX_RESULT_BYTES", 32)
    result = mcp_client._cap_result_text("漢" * 30)
    assert len(result.encode("utf-8")) <= 32
    assert "truncated" in result


def test_mcp_result_cap_replaces_unpaired_surrogates():
    assert mcp_client._cap_result_text("bad\ud800text") == "bad�text"
    assert mcp_client._cap_result_text("\ud800\udfff") == "��"
