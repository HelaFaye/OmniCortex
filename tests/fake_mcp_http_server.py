#!/usr/bin/env python3
"""A real FastMCP HTTP/SSE fixture for transport integration tests."""
import argparse

from mcp.server.mcpserver import MCPServer

app = MCPServer("omnicortex-test-http")


@app.tool()
def add(a: int, b: int) -> int:
    """Add two integers."""
    return a + b


@app.tool()
def echo(text: str) -> str:
    """Echo text back."""
    return text


@app.tool()
def large_output(lines: int = 5000) -> str:
    """Return a deterministic large response for artifact-offload transport tests."""
    return "verified-output-line\\n" * max(0, min(lines, 8000))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--transport", choices=("streamable-http", "sse"), required=True)
    parser.add_argument("--port", type=int, required=True)
    args = parser.parse_args()
    if args.transport == "streamable-http":
        app.run(transport=args.transport, host="127.0.0.1", port=args.port,
                streamable_http_path="/mcp")
    else:
        app.run(transport="sse", host="127.0.0.1", port=args.port,
                sse_path="/sse")


if __name__ == "__main__":
    main()
