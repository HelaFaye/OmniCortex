#!/usr/bin/env python3
"""A tiny stdio MCP server for tests: add, echo, failure and transport crash."""
import os
import time

from mcp.server.mcpserver import MCPServer

app = MCPServer("fake")


@app.tool()
def add(a: int, b: int) -> int:
    """Add two integers."""
    return a + b


@app.tool()
def echo(text: str) -> str:
    """Echo text back."""
    return text


@app.tool()
def boom() -> str:
    """Always fails."""
    raise RuntimeError("kaboom")


@app.tool()
def crash() -> str:
    """Terminate the test server to exercise transport recovery."""
    os._exit(71)


@app.tool()
def slow() -> str:
    """Sleep past the client timeout to test cancellation and recovery."""
    time.sleep(2)
    return "finished"


if __name__ == "__main__":
    app.run()
