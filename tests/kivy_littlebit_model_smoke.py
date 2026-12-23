#!/usr/bin/env python3
"""Drive the actual Kivy client through pairing, model selection, chat and unpair."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXPECTED_STEPS = ("pair", "models", "chat", "new-chat", "unpair")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifacts-dir", required=True)
    args = parser.parse_args()
    artifacts = Path(args.artifacts_dir).resolve()
    artifacts.mkdir(parents=True, exist_ok=True)

    link_file = os.environ.get("OC_LITTLEBIT_PAIR_LINK_FILE", "")
    link = Path(link_file).read_text(encoding="utf-8").strip() if link_file else ""
    model = os.environ.get("OC_LITTLEBIT_MODEL", "")
    if not link or not model:
        raise SystemExit("OC_LITTLEBIT_PAIR_LINK and OC_LITTLEBIT_MODEL are required")

    config = {
        "link": link,
        "name": "LittleBit CI desktop client",
        "quit": True,
        "shots": False,
        "steps": list(EXPECTED_STEPS),
        "chat_timeout": 180,
    }
    command = [
        "xvfb-run", "-a", sys.executable,
        str(ROOT / "clients" / "kivy" / "main.py"),
    ]
    # The pairing link and any saved device token belong in a disposable
    # private directory, never the uploaded diagnostics/artifacts folder.
    with tempfile.TemporaryDirectory(prefix="omnicortex-kivy-littlebit-") as private_dir:
        data_dir = Path(private_dir)
        (data_dir / "oc_selftest.json").write_text(json.dumps(config), encoding="utf-8")
        env = {
            **os.environ,
            "OC_CLIENT_DIR": str(data_dir),
            "KIVY_NO_ARGS": "1",
        }
        result = subprocess.run(
            command,
            cwd=ROOT / "clients" / "kivy",
            env=env,
            capture_output=True,
            text=True,
            timeout=300,
            check=False,
        )
    log = (result.stdout or "") + "\n" + (result.stderr or "")
    (artifacts / "kivy-client.log").write_text(log, encoding="utf-8")

    done = re.findall(r"\[OC-SELFTEST\s*\]\s*DONE pass=(\d+) fail=(\d+)", log)
    step_results = {
        name: bool(re.search(rf"\[OC-SELFTEST\s*\]\s*{re.escape(name)} ok\b", log))
        for name in EXPECTED_STEPS
    }
    passed, failed = (map(int, done[-1]) if done else (0, -1))
    report = {
        "schema": "omnicortex.littlebit-client-smoke/1",
        "client": "kivy-desktop",
        "model": model,
        "steps": step_results,
        "selftest_passed": passed,
        "selftest_failed": failed,
        "process_exit_code": result.returncode,
        "status": "passed" if result.returncode == 0 and passed == len(EXPECTED_STEPS)
                  and failed == 0 and all(step_results.values()) else "failed",
    }
    (artifacts / "kivy-client.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    if report["status"] != "passed":
        print(log[-8000:], file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
