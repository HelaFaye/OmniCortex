"""Godot client launcher version selection and fail-closed behavior."""
import importlib.util
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
OPEN_PATH = ROOT / "plugins" / "godot-client" / "open.py"
SPEC = importlib.util.spec_from_file_location("omnicortex_godot_open", OPEN_PATH)
assert SPEC and SPEC.loader
godot_open = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(godot_open)


@pytest.mark.parametrize(
    "output,expected",
    [
        ("4.7.2.stable.official.6c...", (4, 7, 2)),
        ("Godot Engine v4.7.stable.official", (4, 7, 0)),
        ("4.6.3.stable.official", (4, 6, 3)),
        ("not a version", None),
    ],
)
def test_parse_godot_version(output, expected):
    assert godot_open.parse_godot_version(output) == expected


def test_probe_godot_accepts_project_minimum(monkeypatch):
    monkeypatch.setattr(
        godot_open.subprocess,
        "run",
        lambda *args, **kwargs: subprocess.CompletedProcess(args[0], 0, stdout="4.7.0.stable", stderr=""),
    )
    version, error = godot_open.probe_godot("/usr/bin/godot")
    assert version == (4, 7, 0)
    assert error is None


def test_explicit_old_godot_is_rejected(monkeypatch, tmp_path):
    monkeypatch.setattr(
        godot_open.subprocess,
        "run",
        lambda *args, **kwargs: subprocess.CompletedProcess(args[0], 0, stdout="4.6.2.stable", stderr=""),
    )
    with pytest.raises(SystemExit, match="requires Godot 4.7 or newer"):
        godot_open.resolve_godot("/opt/godot-old", home=tmp_path, environ={})


def test_old_path_godot_falls_back_to_verified_pinned_runtime(monkeypatch, tmp_path):
    old = tmp_path / "old-godot"
    old.write_text("not actually executed")
    home = tmp_path / "home"
    mine = home / ".omnicortex" / "godot" / "godot"
    calls = []

    def which(_name):
        return str(old)

    def fake_run(command, **kwargs):
        calls.append(command)
        if len(command) > 1 and str(command[1]).endswith("get_godot.py"):
            folder = Path(command[command.index("--folder") + 1])
            folder.mkdir(parents=True, exist_ok=True)
            (folder / "godot").write_text("pinned runtime placeholder")
            return subprocess.CompletedProcess(command, 0, stdout="", stderr="")
        if command[0] == str(old):
            return subprocess.CompletedProcess(command, 0, stdout="4.6.1.stable", stderr="")
        if command[0] == str(mine):
            return subprocess.CompletedProcess(command, 0, stdout="4.7.2.stable", stderr="")
        raise AssertionError(f"unexpected subprocess: {command}")

    monkeypatch.setattr(godot_open.shutil, "which", which)
    monkeypatch.setattr(godot_open.subprocess, "run", fake_run)
    selected = godot_open.resolve_godot(home=home, environ={})
    assert selected == str(mine)
    download = next(command for command in calls if len(command) > 1 and str(command[1]).endswith("get_godot.py"))
    assert download[download.index("--version") + 1] == "4.7.2-stable"
    assert mine.is_file()
