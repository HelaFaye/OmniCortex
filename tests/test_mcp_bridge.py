import sys
from pathlib import Path

import mcp_client

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import mcp_bridge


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
