"""Regression tests for the smaller findings of the three audits of 2026-12-15
(audits/combined.md): one test per finding, named after what it guards."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "viz"))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))


def test_harvest_autotrain_loop_imports_presence(monkeypatch):
    """Audit finding: the loop imported omnicortex_remote without first
    importing remote_hosts (which puts it on the path), so the thread died."""
    import importlib
    import studio
    for m in [k for k in sys.modules if k in ("remote_hosts", "omnicortex_remote")
              or k.startswith("omnicortex_remote.")]:
        monkeypatch.delitem(sys.modules, m)
    monkeypatch.setattr(sys, "path", [p for p in sys.path if Path(p) != ROOT / "remote"])
    calls = []

    def stop(_s):
        calls.append(1)
        raise SystemExit
    monkeypatch.setattr(studio.time, "sleep", stop)
    with pytest.raises(SystemExit):
        studio.harvest_autotrain_loop()
    assert calls and importlib.util.find_spec("omnicortex_remote") is not None
