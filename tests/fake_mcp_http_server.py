#!/usr/bin/env python3
"""A real FastMCP HTTP/SSE fixture for transport integration tests."""
import argparse

from mcp.server.fastmcp import FastMCP

app = FastMCP("omnicortex-test-http")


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
    app.settings.host = "127.0.0.1"
    app.settings.port = args.port
    app.run(transport=args.transport)


if __name__ == "__main__":
    main()
