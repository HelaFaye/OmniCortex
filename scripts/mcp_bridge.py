"""Compact, approval-preserving facade over OmniCortex's existing MCPHub."""
from __future__ import annotations

from typing import Callable
import json

try:
    from . import mcp_client
except ImportError:
    import mcp_client


class MCPBridgeError(RuntimeError):
    pass


MAX_SERVER_TOOLS = 128
MAX_SCHEMA_BYTES = 64 * 1024
MAX_TOTAL_SCHEMA_BYTES = 64 * 1024
MAX_ARGUMENT_BYTES = 1024 * 1024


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
        # Server/tool descriptions are remote-controlled prompt content. Keep the
        # stable system prefix to sanitized identifiers and counts only.
        entries = [
            f"- {row['name']} ({row['tool_count']} tools)"
            for row in self.servers()
        ]
        text = "Connected MCP servers: " + ("; ".join(entries) if entries else "none")
        return text[:max(0, max_chars)]

    def list_tools(self, server: str) -> list[dict]:
        name = mcp_client._safe(str(server))
        conn = self.hub.conns.get(name)
        if conn is None or not conn.connected:
            raise MCPBridgeError(f"MCP server {server!r} is not connected")
        tools = list(conn.tools)
        if len(tools) > MAX_SERVER_TOOLS:
            raise MCPBridgeError(
                f"MCP server {server!r} exposes {len(tools)} tools; limit is {MAX_SERVER_TOOLS}"
            )
        out, total_bytes, safe_names = [], 0, {}
        for tool in tools:
            schema = _field(tool, "input_schema", "inputSchema")
            if not isinstance(schema, dict):
                schema = {"type": "object", "properties": {}}
            try:
                encoded = json.dumps(schema, ensure_ascii=False, allow_nan=False,
                                     separators=(",", ":")).encode("utf-8")
            except (TypeError, ValueError, RecursionError) as exc:
                raise MCPBridgeError(f"MCP tool schema is not bounded JSON: {exc}") from exc
            if len(encoded) > MAX_SCHEMA_BYTES:
                raise MCPBridgeError("MCP tool schema exceeds 64 KiB")
            tool_name = str(_field(tool, "name") or "")
            if not tool_name or len(tool_name) > 128:
                raise MCPBridgeError("MCP server returned an invalid tool name")
            safe_name = mcp_client._safe(tool_name)
            if safe_name in safe_names:
                raise MCPBridgeError(
                    f"MCP tool names {safe_names[safe_name]!r} and {tool_name!r} collide after normalization"
                )
            safe_names[safe_name] = tool_name
            entry = {"name": tool_name,
                     "description": str(_field(tool, "description") or "")[:300],
                     "input_schema": schema}
            total_bytes += len(json.dumps(entry, ensure_ascii=False, allow_nan=False,
                                          separators=(",", ":")).encode("utf-8"))
            if total_bytes > MAX_TOTAL_SCHEMA_BYTES:
                raise MCPBridgeError("MCP server tool metadata exceeds the 64 KiB aggregate limit")
            out.append(entry)
        return out

    @staticmethod
    def validate_args(args: dict) -> None:
        if not isinstance(args, dict):
            raise MCPBridgeError("MCP arguments must be a JSON object")
        try:
            encoded = json.dumps(args, ensure_ascii=False, allow_nan=False,
                                 separators=(",", ":")).encode("utf-8")
        except (TypeError, ValueError, RecursionError) as exc:
            raise MCPBridgeError(f"MCP arguments must be bounded JSON: {exc}") from exc
        if len(encoded) > MAX_ARGUMENT_BYTES:
            raise MCPBridgeError("MCP arguments exceed the 1 MiB limit")

    def call(self, server: str, tool: str, args: dict,
             authorize: Callable[[dict, dict], None]) -> str:
        self.validate_args(args)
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
