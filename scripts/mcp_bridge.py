"""Compact, approval-preserving facade over OmniCortex's existing MCPHub."""
from __future__ import annotations

from typing import Callable

try:
    from . import mcp_client
except ImportError:
    import mcp_client


class MCPBridgeError(RuntimeError):
    pass


def _field(obj, *names):
    for name in names:
        value = obj.get(name) if isinstance(obj, dict) else getattr(obj, name, None)
        if value is not None:
            return value
    return None


class MCPBridge:
    """Reuse MCPHub transports, reconnect logic, trust and call dispatch.

    The bridge never executes a remote tool itself. Every call must pass the
    Studio-supplied authorize callback, which evaluates the original server,
    original tool, arguments, tool rules, action permissions and approval.
    """

    def __init__(self, hub):
        self.hub = hub

    def servers(self) -> list[dict]:
        return [{"name": row["name"], "transport": row["transport"],
                 "connected": row["connected"], "tool_count": len(row.get("tools") or [])}
                for row in self.hub.status() if row.get("connected")]

    def catalog_line(self, max_chars: int = 150) -> str:
        entries = []
        for server in self.servers():
            name = server["name"]
            capabilities = []
            conn = self.hub.conns.get(name)
            for tool in (conn.tools if conn and conn.connected else []):
                description = str(_field(tool, "description") or _field(tool, "name") or "")
                if description:
                    capabilities.append(description.split(".", 1)[0].strip())
            caps = ", ".join(dict.fromkeys(capabilities[:3])) or "tools available"
            entries.append(f"- {name}: {caps}")
        text = "Connected MCP servers: " + ("; ".join(entries) if entries else "none")
        return text[:max(0, max_chars)]

    def list_tools(self, server: str) -> list[dict]:
        name = mcp_client._safe(str(server))
        conn = self.hub.conns.get(name)
        if conn is None or not conn.connected:
            raise MCPBridgeError(f"MCP server {server!r} is not connected")
        out = []
        for tool in conn.tools:
            schema = _field(tool, "input_schema", "inputSchema")
            if not isinstance(schema, dict):
                schema = {"type": "object", "properties": {}}
            out.append({"name": str(_field(tool, "name") or ""),
                        "description": str(_field(tool, "description") or "")[:300],
                        "input_schema": schema})
        return out

    def call(self, server: str, tool: str, args: dict,
             authorize: Callable[[dict, dict], None]) -> str:
        if not isinstance(args, dict):
            raise MCPBridgeError("MCP arguments must be a JSON object")
        name = mcp_client._safe(str(server))
        fn = name + mcp_client.SEP + mcp_client._safe(str(tool))
        try:
            info = self.hub.tool_info(fn)
        except KeyError as exc:
            raise MCPBridgeError(str(exc)) from exc
        # Fail closed: no callback, no external side effect.
        if not callable(authorize):
            raise MCPBridgeError("MCP authorization callback is required")
        authorize(info, args)
        ok, result = self.hub.call(fn, args)
        if not ok:
            raise MCPBridgeError(result)
        return result
