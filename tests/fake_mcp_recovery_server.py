#!/usr/bin/env python3
"""Dedicated crash/timeout MCP fixture; not shared with generic Studio tests."""
import os
import time

from mcp.server.mcpserver import MCPServer

app = MCPServer("fake-recovery")


@app.tool()
def echo(text: str) -> str:
    """Echo text back after the connection has recovered."""
    return text


@app.tool()
def crash() -> str:
    """Terminate the test server to exercise transport recovery."""
    os._exit(71)


@app.tool()
def slow() -> str:
    """Sleep past the caller timeout to exercise an uncertain dispatch outcome."""
    time.sleep(2)
    return "finished"


if __name__ == "__main__":
    app.run()
