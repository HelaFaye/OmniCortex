"""The release gate requires every main test job except macOS ones; macOS results are recorded.

v0.1.2 waited on "Native client installer (macOS ARM64)", which GitHub could not assign to a hosted
runner twice ("The job was not acquired by Runner of type hosted even after multiple attempts")
while every other job had passed.
"""

import json
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
GATE = ROOT / "scripts/ci/release_gate.py"
BINARIES = ROOT / ".github/workflows/binaries.yml"


def job(name, conclusion, status="completed"):
    return {"name": name, "status": status, "conclusion": conclusion}


def run_gate(tmp_path, jobs):
    path = tmp_path / "jobs.json"
    path.write_text(json.dumps({"total_count": len(jobs), "jobs": jobs}))
    return subprocess.run([sys.executable, str(GATE), str(path)], capture_output=True, text=True, check=False)


def test_unacquired_macos_job_does_not_block_and_is_recorded(tmp_path):
    res = run_gate(tmp_path, [
        job("pytest (Python 3.11)", "success"),
        job("Native client installer (Linux x86-64)", "success"),
        job("pinned mx-llama.cpp CPU slot snapshot integration", "skipped"),
        job("Native client installer (macOS ARM64)", "cancelled"),
    ])
    assert res.returncode == 0, res.stderr
    assert res.stdout.strip() == "optional (not required): Native client installer (macOS ARM64): cancelled"


def test_failed_macos_job_is_recorded_not_blocking(tmp_path):
    res = run_gate(tmp_path, [job("pytest (Python 3.13)", "success"), job("macos-x64", "failure")])
    assert res.returncode == 0
    assert "macos-x64: failure" in res.stdout


def test_any_other_failure_or_cancellation_blocks(tmp_path):
    for bad in (job("pytest (Python 3.11)", "failure"), job("Browser UI (Playwright)", "cancelled"),
                job("Native client installer (Windows x64)", "timed_out"), job("Godot native UI (headless)", None, "in_progress")):
        res = run_gate(tmp_path, [job("Native client installer (macOS ARM64)", "success"), bad])
        assert res.returncode == 1, bad
        assert "required job did not pass: " + bad["name"] in res.stderr


def test_all_passing_prints_nothing(tmp_path):
    res = run_gate(tmp_path, [job("pytest (Python 3.11)", "success"), job("Native client installer (macOS ARM64)", "success")])
    assert res.returncode == 0 and res.stdout == ""


def test_empty_job_list_blocks(tmp_path):
    assert run_gate(tmp_path, []).returncode == 1


def test_workflow_uses_the_gate_and_keeps_required_assets():
    text = BINARIES.read_text()
    wf = yaml.safe_load(text)
    jobs = wf["jobs"]
    verify = next(s for s in jobs["main-ci-gate"]["steps"] if s.get("id") == "verify")["run"]
    assert "python3 scripts/ci/release_gate.py tests-jobs.json" in verify
    assert 'select(.status == "completed")' in verify
    # Android still has to pass outright.
    assert 'android.yml/runs' in verify and '.conclusion == "success"' in verify
    assert jobs["native"]["continue-on-error"] == "${{ startsWith(matrix.target, 'macos-') }}"
    release = jobs["release"]
    assert release["if"].startswith("${{ always() &&")
    for need in ("resolve-llama", "main-ci-gate", "extension"):
        assert f"needs.{need}.result == 'success'" in release["if"]
    required = next(s for s in release["steps"] if s.get("name") == "Require the non-optional release assets")["run"]
    for asset in ("omnicortex-linux-x64.tar.gz", "omnicortex-linux-arm64.tar.gz", "omnicortex-windows-x64.zip",
                  "omnicortex-windows-arm64.zip", "omnicortex-extension-chromium.zip", "omnicortex-extension-firefox.zip"):
        assert asset in required.split("for f in", 2)[1], asset
    provenance = next(s for s in release["steps"] if s.get("name") == "Record build provenance and checksums")["run"]
    assert "Optional assets not built in this run" in provenance and "TESTS_OPTIONAL" in provenance
