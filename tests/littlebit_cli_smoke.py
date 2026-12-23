#!/usr/bin/env python3
"""Run the terminal client's list-models and chat commands against a live LittleBit-backed Studio."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(command: list[str], timeout: int) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, cwd=ROOT, text=True, capture_output=True, timeout=timeout, check=False)


def chat_failed(returncode: int, reply: str) -> bool:
    """A CLI banner/error is not evidence of a successful model response."""
    lowered = reply.lower()
    failure_markers = (
        "error:",
        "studio said 4",
        "studio said 5",
        "backend hot-swap tried",
        "could not load ",
    )
    return returncode != 0 or not reply.strip() or any(marker in lowered for marker in failure_markers)


def main() -> int:
    artifacts = Path(os.environ.get("OC_LITTLEBIT_ARTIFACTS", "artifacts/littlebit-client-e2e")).resolve()
    artifacts.mkdir(parents=True, exist_ok=True)
    base = os.environ["OC_STUDIO_URL"]
    model = os.environ["OC_LITTLEBIT_MODEL"]
    cli = ROOT / "scripts" / "oc.py"
    common = [sys.executable, str(cli), "--studio", base]

    listing = run(common + ["list-models"], 60)
    (artifacts / "cli-model-list.txt").write_text(
        (listing.stdout or "") + "\n" + (listing.stderr or ""), encoding="utf-8"
    )
    if listing.returncode != 0 or model not in listing.stdout:
        raise SystemExit(f"CLI list-models failed to discover {model!r}: {listing.stdout[-2000:]} {listing.stderr[-2000:]}")

    chat = run(
        common + ["chat", "--model", model, "Reply with one short sentence: say hello."],
        240,
    )
    reply = (chat.stdout or "").strip()
    (artifacts / "cli-chat-reply.txt").write_text(reply + "\n", encoding="utf-8")
    if chat_failed(chat.returncode, reply):
        raise SystemExit(f"CLI chat failed (exit={chat.returncode}): {reply[-2000:]} {chat.stderr[-2000:]}")

    report = {
        "schema": "omnicortex.littlebit-client-smoke/1",
        "client": "terminal-cli",
        "model": model,
        "reply_characters": len(reply),
        "status": "passed",
    }
    (artifacts / "cli-client.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
