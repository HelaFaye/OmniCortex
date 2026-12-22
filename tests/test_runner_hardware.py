"""Tests for portable runner hardware inventory capture."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import runner_hardware as RH  # noqa: E402


def test_parse_linux_cpuinfo_extracts_identity_and_topology():
    sample = """processor : 0
vendor_id : GenuineIntel
cpu family : 6
model : 143
model name : Intel Example CPU
stepping : 8
physical id : 0
core id : 0
flags : fpu avx avx2

processor : 1
vendor_id : GenuineIntel
cpu family : 6
model : 143
model name : Intel Example CPU
stepping : 8
physical id : 0
core id : 1
flags : fpu avx avx2
"""
    result = RH.parse_linux_cpuinfo(sample)
    assert result["model"] == "Intel Example CPU"
    assert result["vendor"] == "GenuineIntel"
    assert result["family"] == "6"
    assert result["model_number"] == "143"
    assert result["stepping"] == "8"
    assert result["logical_processors"] == 2
    assert result["physical_cores"] == 2
    assert result["sockets"] == 1
    assert result["flags"] == ["fpu", "avx", "avx2"]


def test_parse_linux_cpuinfo_handles_missing_topology():
    result = RH.parse_linux_cpuinfo("processor : 0\nmodel name : Minimal CPU\n")
    assert result["model"] == "Minimal CPU"
    assert result["logical_processors"] == 1
    assert result["physical_cores"] is None


def test_parse_linux_cpuinfo_does_not_infer_physical_cores_without_core_ids():
    result = RH.parse_linux_cpuinfo(
        "processor : 0\nmodel name : Arm CPU\n\n"
        "processor : 1\nmodel name : Arm CPU\n"
    )
    assert result["logical_processors"] == 2
    assert result["physical_cores"] is None


def test_run_command_records_missing_optional_command(monkeypatch):
    def missing(*args, **kwargs):
        raise FileNotFoundError("not installed")
    monkeypatch.setattr(RH.subprocess, "run", missing)
    result = RH.run_command(["not-installed"])
    assert result["available"] is False
    assert "not installed" in result["error"]


def test_disk_inventory_records_workspace_capacity(tmp_path):
    result = RH.disk_inventory(tmp_path)
    assert result["path"] == str(tmp_path)
    assert result["total_bytes"] > 0
    assert result["free_bytes_at_capture"] > 0


def test_runtime_limits_report_cpu_affinity_without_requiring_cgroups():
    result = RH.runtime_limits()
    assert isinstance(result, dict)
    if "cpu_affinity_logical_processors" in result:
        assert result["cpu_affinity_logical_processors"] >= 1


def test_torch_inventory_is_json_serializable():
    import json
    result = RH.torch_runtime_inventory()
    assert isinstance(result, dict)
    json.dumps(result)


def test_markdown_summary_uses_github_runner_environment_names():
    report = {
        "runner": {
            "RUNNER_NAME": "GitHub Actions 42",
            "RUNNER_OS": "Linux",
            "RUNNER_ARCH": "X64",
            "RUNNER_ENVIRONMENT": "github-hosted",
        },
        "host": {"system": "Linux", "release": "test-kernel", "machine": "x86_64"},
        "cpu": {"model": "Test CPU", "physical_cores": 2, "logical_processors": 4},
        "memory": {"total_bytes": 16 * 1024**3},
        "gpu": {"nvidia_smi": {"output": ""}, "rocm_smi": {"output": ""},
                "display_devices": {"output": ""}},
        "framework_accelerators": {},
        "runtime_limits": {"cpu_affinity_logical_processors": 4},
        "storage": {"workspace": {"free_bytes_at_capture": 80 * 1024**3}},
        "software": {"python": "3.12", "packages": {}},
        "captured_at_utc": "2026-12-21T12:00:00+00:00",
    }
    summary = RH.markdown_summary(report)
    assert "GitHub Actions 42" in summary
    assert "(Linux / X64; environment: github-hosted)" in summary
    assert "local-runner" not in summary


def test_model_run_workflows_retain_hardware_inventory():
    workflow_root = ROOT / ".github" / "workflows"
    required = {
        "tests.yml": 4,
        "swebench-lite-pilot.yml": 1,
        "littlebit-client-e2e.yml": 1,
        "re-describe.yml": 1,
        "llama-compat.yml": 1,
    }
    for filename, minimum_captures in required.items():
        workflow = (workflow_root / filename).read_text(encoding="utf-8")
        assert "scripts/runner_hardware.py" in workflow, filename
        assert "runner-hardware.json" in workflow, filename
        assert workflow.count("actions/upload-artifact@v4") >= 1, filename
        if filename == "tests.yml":
            assert workflow.count("scripts/runner_hardware.py") >= minimum_captures
    tests = (workflow_root / "tests.yml").read_text(encoding="utf-8")
    assert "OC_EMOTION_MODEL_RUNNER_HARDWARE" in tests
    assert "OC_QWEN3_Q6_RUNNER_HARDWARE" in tests
    assert "--runner-hardware artifacts/littlebit-gguf-smoke/runner-hardware.json" in tests
    assert "artifacts/qwen3-q6-smoke/runner-hardware.json" in tests
    assert "emotion-builder-qwen3-0.6b/runner-hardware.json" in tests
    swebench = (workflow_root / "swebench-lite-pilot.yml").read_text(encoding="utf-8")
    assert "hashlib.sha256(hardware_path.read_bytes()).hexdigest()" in swebench
    assert '"sha256": hardware_sha256' in swebench
    redescribe = (workflow_root / "re-describe.yml").read_text(encoding="utf-8")
    assert '"runner_hardware": {' in redescribe
    assert 'runs/runner-hardware.json' in redescribe
    llama_compat = (workflow_root / "llama-compat.yml").read_text(encoding="utf-8")
    assert "Write runner-bound compatibility test manifest" in llama_compat
    assert '"schema": "omnicortex-llama-compat-run/1"' in llama_compat
    assert 'hashlib.sha256(hardware_path.read_bytes()).hexdigest()' in llama_compat
    assert '"sha256": hashlib.sha256(hardware_path.read_bytes()).hexdigest() if hardware else None' in llama_compat


def test_markdown_summary_reports_missing_gpu_inventory_explicitly():
    report = {
        "runner": {"GITHUB_RUNNER_NAME": "hosted-test", "GITHUB_RUNNER_OS": "Linux",
                   "GITHUB_RUNNER_ARCH": "X64", "RUNNER_ENVIRONMENT": "github-hosted"},
        "host": {"system": "Linux", "release": "test-kernel", "machine": "x86_64"},
        "cpu": {"model": "Test CPU", "physical_cores": 4, "logical_processors": 8},
        "memory": {"total_bytes": 8 * 1024**3},
        "gpu": {"nvidia_smi": {"output": ""}, "rocm_smi": {"output": ""},
                "display_devices": {"output": ""}},
        "framework_accelerators": {"cuda_available": False, "rocm_hip_version": None,
                                   "xpu_available": False, "cuda_devices": [], "xpu_devices": []},
        "runtime_limits": {"cpu_affinity_logical_processors": 8, "cpu_quota_cores": 4.0},
        "storage": {"workspace": {"free_bytes_at_capture": 20 * 1024**3}},
        "software": {"python": "3.11", "packages": {}},
        "captured_at_utc": "2026-12-20T12:00:00+00:00",
    }
    summary = RH.markdown_summary(report)
    assert "hosted-test" in summary
    assert "4 physical cores / 8 logical processors" in summary
    assert "No GPU reported by the available inventory sources" in summary
    assert "20.00 GiB" in summary
