import socket
import subprocess
import sys
import time
from pathlib import Path

import mcp_client
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import mcp_bridge
from session_compaction import SessionStore


class Tool:
    def __init__(self, name, description, schema):
        self.name, self.description, self.inputSchema = name, description, schema


class Conn:
    connected = True
    tools = [Tool("decompile", "Decompile a function", {
        "type": "object", "properties": {"address": {"type": "string"}}, "required": ["address"]
    })]


class Hub:
    conns = {"ghidra": Conn()}

    def status(self):
        return [{"name": "ghidra", "transport": "stdio", "connected": True, "tools": [{"name": "decompile"}]}]

    def tool_info(self, name):
        assert name == "ghidra__decompile"
        return {"server": "ghidra", "tool": "decompile", "annotations": {}, "trust": "unknown"}

    def call(self, name, args):
        return True, f"{name}:{args['address']}"


def test_server_scoped_schema_catalog_and_authorized_call():
    bridge = mcp_bridge.MCPBridge(Hub())
    assert bridge.servers()[0]["name"] == "ghidra"
    catalog = bridge.catalog_line()
    assert "ghidra" in catalog and "1 tools" in catalog
    assert "Decompile a function" not in catalog
    schema = bridge.list_tools("ghidra")
    assert schema[0]["name"] == "decompile"
    seen = []
    result = bridge.call("ghidra", "decompile", {"address": "0x401000"},
                         lambda info, args: seen.append((info, args)))
    assert result == "ghidra__decompile:0x401000"
    assert seen[0][0]["tool"] == "decompile"


def test_call_fails_closed_without_authorizer():
    bridge = mcp_bridge.MCPBridge(Hub())
    try:
        bridge.call("ghidra", "decompile", {"address": "0x401000"}, None)
        assert False, "missing authorization callback must fail closed"
    except mcp_bridge.MCPBridgeError as exc:
        assert "authorization" in str(exc)


def test_bridge_uses_real_stdio_hub_and_authorizes_original_tool(tmp_path):
    root = Path(__file__).resolve().parents[1]
    config = tmp_path / "mcp.json"
    mcp_client.save_server(config, "calc", {
        "command": sys.executable,
        "args": [str(root / "tests" / "fake_mcp_server.py")],
    })
    hub = mcp_client.MCPHub(config)
    try:
        hub.connect(timeout=15)
        bridge = mcp_bridge.MCPBridge(hub)
        assert any(row["name"] == "calc" for row in bridge.servers())
        tools = bridge.list_tools("calc")
        assert {tool["name"] for tool in tools} >= {"add", "echo"}
        authorized = []
        result = bridge.call("calc", "add", {"a": 20, "b": 22},
                             lambda info, args: authorized.append((info, args)))
        assert "42" in result
        assert authorized[0][0]["server"] == "calc"
        assert authorized[0][0]["tool"] == "add"
        assert authorized[0][1] == {"a": 20, "b": 22}
    finally:
        hub.close()



@pytest.mark.parametrize(
    ("transport", "endpoint"),
    [("streamable-http", "/mcp"), ("sse", "/sse")],
)
def test_bridge_uses_real_http_and_sse_hubs(tmp_path, transport, endpoint):
    root = Path(__file__).resolve().parents[1]
    probe = socket.socket()
    probe.bind(("127.0.0.1", 0))
    port = probe.getsockname()[1]
    probe.close()
    proc = subprocess.Popen(
        [sys.executable, str(root / "tests" / "fake_mcp_http_server.py"),
         "--transport", transport, "--port", str(port)],
        stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True,
    )
    config = tmp_path / f"{transport}.json"
    mcp_client.save_server(config, "calc", {
        "url": f"http://127.0.0.1:{port}{endpoint}",
        **({"transport": "sse"} if transport == "sse" else {}),
        "timeout": 15,
    })
    hub = mcp_client.MCPHub(config)
    try:
        deadline = time.monotonic() + 15
        listening = False
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                detail = proc.stderr.read().strip() if proc.stderr else ""
                raise AssertionError(
                    f"fake {transport} MCP server exited: {proc.returncode}; stderr: {detail}"
                )
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=0.2):
                    listening = True
                    break
            except OSError:
                time.sleep(0.05)
        assert listening, f"fake {transport} MCP server did not start"
        hub.connect(timeout=20)
        bridge = mcp_bridge.MCPBridge(hub)
        assert any(row["name"] == "calc" and row["connected"] for row in bridge.servers())
        tools = bridge.list_tools("calc")
        assert {tool["name"] for tool in tools} >= {"add", "echo"}
        authorized = []
        result = bridge.call("calc", "add", {"a": 19, "b": 23},
                             lambda info, args: authorized.append((info, args)))
        assert "42" in result
        assert authorized[0][0]["server"] == "calc"
        assert authorized[0][0]["tool"] == "add"
        assert authorized[0][1] == {"a": 19, "b": 23}
        large_authorized = []
        large = bridge.call("calc", "large_output", {"lines": 5000},
                            lambda info, args: large_authorized.append((info, args)))
        assert len(large) > 100_000
        assert large_authorized[0][0]["tool"] == "large_output"
        assert large_authorized[0][1] == {"lines": 5000}
        store = SessionStore(tmp_path / f"{transport}-compaction.sqlite")
        _filtered, metadata = store.ingest(f"mcp-{transport}", "calc", large)
        assert metadata["offloaded"] is True
        assert store.artifact(f"mcp-{transport}", metadata["variable_name"]) == large
    finally:
        hub.close()
        if proc.poll() is None:
            proc.terminate()
        try:
            proc.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.communicate(timeout=5)


def test_bridge_rejects_tool_names_that_collide_after_normalization():
    from types import SimpleNamespace
    import pytest
    import mcp_bridge
    class CollisionHub:
        conns = {"ghidra": SimpleNamespace(connected=True, tools=[
            SimpleNamespace(name="foo.bar", description="first", inputSchema={"type": "object"}),
            SimpleNamespace(name="foo/bar", description="second", inputSchema={"type": "object"}),
        ])}
        def status(self):
            return [{"name": "ghidra", "transport": "stdio", "connected": True, "tools": []}]
    with pytest.raises(mcp_bridge.MCPBridgeError, match="collide after normalization"):
        mcp_bridge.MCPBridge(CollisionHub()).list_tools("ghidra")


def test_bridge_rejects_oversized_arguments_before_external_call():
    import pytest
    import mcp_bridge
    hub = Hub()
    bridge = mcp_bridge.MCPBridge(hub)
    with pytest.raises(mcp_bridge.MCPBridgeError, match="1 MiB limit"):
        bridge.call("ghidra", "decompile", {"source": "x" * (mcp_bridge.MAX_ARGUMENT_BYTES + 1)},
                    lambda _info, _args: pytest.fail("authorization should not run"))
