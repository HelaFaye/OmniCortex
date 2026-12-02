"""Real CPU/GPU save/restart/restore integration for the pinned mx-llama.cpp server.

The test is opt-in so the normal fake-server suite remains fast. CI sets
OC_MX_LLAMA and OC_MX_LLAMA_SERVER after building the exact source pin.
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PINNED_MX_COMMIT = "557a6068f4c5c8fb0ba9982d2a912eeeb2dcaa08"
MX_ROOT_VALUE = os.environ.get("OC_MX_LLAMA")
MX_ROOT = Path(MX_ROOT_VALUE).expanduser().resolve() if MX_ROOT_VALUE else None
try:
    TEST_NGL = int(os.environ.get("OC_MX_TEST_NGL", "0"))
except ValueError as exc:
    raise RuntimeError("OC_MX_TEST_NGL must be a non-negative integer") from exc
if TEST_NGL < 0:
    raise RuntimeError("OC_MX_TEST_NGL must be a non-negative integer")


def _parse_expect_gpu(value: str | None) -> bool:
    """Parse the GPU acceptance switch without silently downgrading invalid values."""
    if value is None:
        return False
    normalized = value.strip()
    if normalized not in {"0", "1"}:
        raise RuntimeError("OC_MX_EXPECT_GPU must be exactly '0' (optional) or '1' (required GPU gate)")
    return normalized == "1"


EXPECT_GPU = _parse_expect_gpu(os.environ.get("OC_MX_EXPECT_GPU"))
EXPECTED_GPU_DEVICE = os.environ.get("OC_MX_EXPECT_GPU_DEVICE", "").strip()
QUALIFICATION_REPORT = os.environ.get("OC_MX_QUALIFICATION_REPORT")
MX_SERVER = Path(os.environ.get("OC_MX_LLAMA_SERVER", "")).expanduser().resolve() if os.environ.get(
    "OC_MX_LLAMA_SERVER") else (MX_ROOT / "build" / "bin" / "llama-server" if MX_ROOT else None)
CONVERTER = MX_ROOT / "convert_hf_to_gguf.py" if MX_ROOT else None

def _integration_skip_reason(
    expect_gpu: bool,
    mx_root: Path | None,
    mx_server: Path | None,
    converter: Path | None,
) -> str | None:
    """Skip an optional CPU integration, but never skip an explicitly required GPU gate."""
    if expect_gpu:
        return None
    configured = (
        mx_root is not None and mx_root.is_dir()
        and mx_server is not None and mx_server.is_file()
        and converter is not None and converter.is_file()
    )
    if not configured:
        return "set OC_MX_LLAMA and OC_MX_LLAMA_SERVER to the pinned mx-llama.cpp build"
    return None


INTEGRATION_SKIP_REASON = _integration_skip_reason(EXPECT_GPU, MX_ROOT, MX_SERVER, CONVERTER)


def _mx_server_path_error(mx_root: Path | None, mx_server: Path | None) -> str | None:
    """Require the executed server binary to belong to the revision-checked checkout."""
    if mx_root is None:
        return "OC_MX_LLAMA must identify the pinned mx-llama.cpp checkout"
    expected = (mx_root / "build" / "bin" / "llama-server").resolve()
    if mx_server is None:
        return f"OC_MX_LLAMA_SERVER must identify {expected}"
    actual = mx_server.expanduser().resolve()
    if actual != expected:
        return (
            f"OC_MX_LLAMA_SERVER resolves to {actual}, but the pinned checkout server is {expected}; "
            "the qualification must execute the binary from the revision-checked checkout"
        )
    return None


def _gpu_qualification_errors(
    expect_gpu: bool,
    ngl: int,
    expected_device: str,
    qualification_report: str | None,
    hipconfig_version: str | None,
    hipcc_version: str | None,
) -> list[str]:
    """Return missing evidence requirements for an explicitly requested GPU qualification."""
    if not expect_gpu:
        return []
    errors = []
    if ngl <= 0:
        errors.append("OC_MX_TEST_NGL must be greater than zero")
    if not expected_device.strip():
        errors.append("OC_MX_EXPECT_GPU_DEVICE must name the expected GPU (for example MI50)")
    if not qualification_report or not qualification_report.strip():
        errors.append("OC_MX_QUALIFICATION_REPORT must name the required JSON report path")
    if not hipconfig_version:
        errors.append("hipconfig --version must succeed and return version information")
    if not hipcc_version:
        errors.append("hipcc --version must succeed and return version information")
    return errors


sys.path.insert(0, str(ROOT / "tests"))
import tiny_models  # noqa: E402


def test_gpu_qualification_switch_defaults_to_optional_cpu_mode():
    assert _parse_expect_gpu(None) is False
    assert _parse_expect_gpu("0") is False
    assert _parse_expect_gpu(" 0 ") is False


def test_gpu_qualification_switch_requires_exact_boolean_value():
    assert _parse_expect_gpu("1") is True
    assert _parse_expect_gpu(" 1 ") is True
    for invalid in ("", " ", "true", "yes", "on", "2"):
        with pytest.raises(RuntimeError, match="OC_MX_EXPECT_GPU must be exactly"):
            _parse_expect_gpu(invalid)


def test_mx_server_binary_must_belong_to_revision_checked_checkout(tmp_path):
    mx_root = tmp_path / "mx-llama.cpp"
    expected = mx_root / "build" / "bin" / "llama-server"
    expected.parent.mkdir(parents=True)
    expected.write_text("#!/bin/sh\\n", encoding="utf-8")
    assert _mx_server_path_error(mx_root, expected) is None

    unrelated_server = tmp_path / "other" / "llama-server"
    unrelated_server.parent.mkdir()
    unrelated_server.write_text("#!/bin/sh\\n", encoding="utf-8")
    error = _mx_server_path_error(mx_root, unrelated_server)
    assert error is not None
    assert "revision-checked checkout" in error


def test_mx_server_path_requires_pinned_checkout_and_server():
    assert _mx_server_path_error(None, None) is not None
    assert _mx_server_path_error(Path("/mx"), None) is not None


def test_gpu_qualification_is_not_skipped_when_build_configuration_is_missing():
    assert _integration_skip_reason(True, None, None, None) is None


def test_optional_cpu_integration_skips_when_build_configuration_is_missing():
    assert _integration_skip_reason(False, None, None, None) is not None


def test_configured_cpu_integration_is_not_skipped(tmp_path):
    server = tmp_path / "llama-server"
    converter = tmp_path / "convert_hf_to_gguf.py"
    server.write_text("#!/bin/sh\\n")
    converter.write_text("# converter fixture\\n")
    assert _integration_skip_reason(False, tmp_path, server, converter) is None


def test_cpu_qualification_does_not_require_gpu_provenance():
    assert _gpu_qualification_errors(False, 0, "", None, None, None) == []


def test_gpu_qualification_requires_report_and_hip_toolchain():
    errors = _gpu_qualification_errors(True, 99, "MI50", None, None, None)
    assert any("OC_MX_QUALIFICATION_REPORT" in error for error in errors)
    assert any("hipconfig" in error for error in errors)
    assert any("hipcc" in error for error in errors)


def test_gpu_qualification_accepts_complete_provenance():
    assert _gpu_qualification_errors(
        True, 99, "MI50", "artifacts/mi50.json",
        "HIP version: 6.x", "HIP version: 6.x",
    ) == []


def _optional_command_output(command: list[str]) -> str | None:
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.TimeoutExpired):
        return None
    value = (result.stdout + result.stderr).strip()
    return value[:2000] if result.returncode == 0 and value else None


def _events(run_dir: Path) -> list[dict]:
    return [
        json.loads(line)
        for line in (run_dir / "events.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _run_benchmark(model: Path, out: Path, *, sliced: bool, resume: bool) -> dict:
    command = [
        sys.executable, str(ROOT / "scripts" / "session_bench.py"), "run",
        "--model", str(model), "--server", str(MX_SERVER),
        "--workload", str(ROOT / "qa" / "session_workload.json"),
        "--out", str(out), "--scenario", "switch", "--slots", "2",
        "--ctx", "2048", "--ngl", str(TEST_NGL), "--max-tokens", "8",
        "--snapshot-resume", "--load-timeout", "180", "--request-timeout", "120",
    ]
    if sliced:
        command += ["--max-new-requests", "1"]
    if resume:
        command.append("--resume")
    result = subprocess.run(command, capture_output=True, text=True, timeout=300)
    assert result.returncode == 0, (
        f"session benchmark failed (resume={resume}, sliced={sliced})\n"
        f"command: {command!r}\nstdout:\n{result.stdout[-5000:]}\nstderr:\n{result.stderr[-5000:]}"
    )
    summary_path = out / "summary.json"
    assert summary_path.is_file(), f"benchmark did not write {summary_path}"
    return json.loads(summary_path.read_text(encoding="utf-8"))


def _scored_requests(run_dir: Path) -> dict[str, dict]:
    rows = [
        event for event in _events(run_dir)
        if event.get("type") == "request" and event.get("kind") == "session" and event.get("ok")
    ]
    return {event["event_id"]: event for event in rows}


def _assert_stable_distinct_session_slots(requests: dict[str, dict]) -> dict[str, int]:
    slots: dict[str, int] = {}
    for event_id, event in requests.items():
        session_id = event.get("session_id")
        requested = event.get("requested_slot")
        actual = event.get("actual_slot")
        assert isinstance(session_id, str) and session_id
        assert isinstance(requested, int) and isinstance(actual, int)
        assert actual == requested, f"{event_id}: server returned a different slot than requested"
        previous = slots.setdefault(session_id, actual)
        assert previous == actual, f"{event_id}: session moved from slot {previous} to {actual}"
    assert len(slots) == 2, f"expected two isolated sessions, got {slots}"
    assert len(set(slots.values())) == 2, f"sessions share a server slot: {slots}"
    return slots


@pytest.mark.skipif(
    INTEGRATION_SKIP_REASON is not None,
    reason=INTEGRATION_SKIP_REASON or "optional pinned mx CPU integration is not configured",
)
def test_pinned_mx_cpu_slot_snapshot_survives_process_restart_with_token_parity(tmp_path):
    assert MX_ROOT is not None and MX_ROOT.is_dir(), (
        "GPU/CPU qualification requires OC_MX_LLAMA to point to the pinned mx-llama.cpp checkout"
    )
    assert MX_SERVER is not None and MX_SERVER.is_file(), (
        "GPU/CPU qualification requires OC_MX_LLAMA_SERVER to point to an executable llama-server"
    )
    assert os.access(MX_SERVER, os.X_OK), f"llama-server is not executable: {MX_SERVER}"
    assert CONVERTER is not None and CONVERTER.is_file(), (
        f"GPU/CPU qualification requires the mx GGUF converter at {CONVERTER}"
    )
    server_path_error = _mx_server_path_error(MX_ROOT, MX_SERVER)
    assert server_path_error is None, server_path_error
    revision = subprocess.run(
        ["git", "-C", str(MX_ROOT), "rev-parse", "HEAD"],
        check=True, capture_output=True, text=True,
    ).stdout.strip()
    assert revision == PINNED_MX_COMMIT, (
        f"expected pinned mx-llama.cpp {PINNED_MX_COMMIT}, got {revision}"
    )

    report_path = Path(QUALIFICATION_REPORT).expanduser() if QUALIFICATION_REPORT else None
    hipconfig_version = _optional_command_output(["hipconfig", "--version"]) if EXPECT_GPU else None
    hipcc_version = _optional_command_output(["hipcc", "--version"]) if EXPECT_GPU else None
    gpu_errors = _gpu_qualification_errors(
        EXPECT_GPU, TEST_NGL, EXPECTED_GPU_DEVICE, QUALIFICATION_REPORT,
        hipconfig_version, hipcc_version,
    )
    assert not gpu_errors, "GPU qualification prerequisites missing: " + "; ".join(gpu_errors)

    device_list = ""
    if EXPECT_GPU:
        assert report_path is not None
        report_path.parent.mkdir(parents=True, exist_ok=True)
        assert report_path.parent.is_dir() and os.access(report_path.parent, os.W_OK), (
            f"GPU qualification report directory is not writable: {report_path.parent}"
        )
        assert not report_path.exists() or report_path.is_file(), (
            f"GPU qualification report path is not a regular file: {report_path}"
        )
        listed = subprocess.run(
            [str(MX_SERVER), "--list-devices"], capture_output=True, text=True, timeout=30
        )
        device_list = listed.stdout + listed.stderr
        assert listed.returncode == 0, f"llama-server --list-devices failed: {device_list[-3000:]}"
        assert EXPECTED_GPU_DEVICE.casefold() in device_list.casefold(), (
            f"expected GPU device {EXPECTED_GPU_DEVICE!r} not found in --list-devices:\\n{device_list}"
        )
    elif report_path is not None:
        report_path.parent.mkdir(parents=True, exist_ok=True)

    hf_model = tiny_models.make_tiny_llama(
        tmp_path / "tiny-model", layers=2, hidden=64, ff=128, seed=17, context_length=2048
    )
    gguf = tmp_path / "tiny-session.gguf"
    converted = subprocess.run(
        [sys.executable, str(CONVERTER), str(hf_model), "--outfile", str(gguf), "--outtype", "f16"],
        capture_output=True, text=True, timeout=180,
    )
    assert converted.returncode == 0 and gguf.is_file(), (
        f"mx GGUF conversion failed\\nstdout:\\n{converted.stdout[-5000:]}\\nstderr:\\n{converted.stderr[-5000:]}"
    )

    control_dir = tmp_path / "uninterrupted"
    control_summary = _run_benchmark(gguf, control_dir, sliced=False, resume=False)
    assert control_summary["complete"] is True
    assert control_summary["requests_completed"] == 8
    control_requests = _scored_requests(control_dir)
    assert len(control_requests) == 8
    control_slots = _assert_stable_distinct_session_slots(control_requests)

    resumed_dir = tmp_path / "restarted"
    summary = None
    invocation_count = 0
    for invocation_count in range(1, 12):
        summary = _run_benchmark(
            gguf, resumed_dir, sliced=True, resume=(invocation_count > 1)
        )
        if summary["complete"]:
            break
        assert summary["slice"]["paused"] is True, (
            f"slice {invocation_count} stopped without a clean resumable pause: {summary['slice']}"
        )
    assert summary is not None and summary["complete"] is True, "bounded snapshot resume did not finish"
    assert summary["requests_completed"] == 8
    assert invocation_count == 8, f"one-request slices should require 8 invocations, got {invocation_count}"

    resumed_events = _events(resumed_dir)
    resumed_requests = _scored_requests(resumed_dir)
    assert set(resumed_requests) == set(control_requests)
    resumed_slots = _assert_stable_distinct_session_slots(resumed_requests)
    assert resumed_slots == control_slots
    assert all(event.get("token_ids_available") and event.get("token_ids") for event in resumed_requests.values())
    assert {
        event_id: event["token_ids"] for event_id, event in resumed_requests.items()
    } == {
        event_id: event["token_ids"] for event_id, event in control_requests.items()
    }, "greedy token IDs changed across exact slot restore"

    for event in resumed_requests.values():
        snapshot = event.get("snapshot")
        assert isinstance(snapshot, dict), f"{event['event_id']} has no committed snapshot"
        path = resumed_dir / "slot-snapshots" / snapshot["filename"]
        assert path.is_file() and path.stat().st_size == snapshot["bytes"] > 0
        assert hashlib.sha256(path.read_bytes()).hexdigest() == snapshot["sha256"]
        assert snapshot["session_id"] == event["session_id"]
        assert snapshot["slot_id"] == resumed_slots[event["session_id"]]
        assert snapshot["turn_index"] == event["turn_index"]

    preloads = [event for event in resumed_events if event.get("type") == "preload"]
    restores = [
        event for event in resumed_events
        if event.get("type") == "restore" and event.get("mode") == "exact_snapshot"
    ]
    assert len(preloads) == 8 and all(event.get("ok") for event in preloads)
    assert sum(1 for event in preloads if event.get("resumed") is True) == 7
    assert len(restores) == 6 and all(event.get("ok") for event in restores)
    assert all(event.get("restored_tokens", 0) > 0 and event.get("snapshot_sha256") for event in restores)
    saved_by_session_turn = {
        (event["session_id"], event["turn_index"]): event["snapshot"]
        for event in resumed_requests.values()
    }
    assert len(saved_by_session_turn) == 8
    for event in restores:
        sid = event["session_id"]
        restored_slot = resumed_slots[sid]
        assert event["requested_slot"] == restored_slot
        assert event["actual_slot"] == restored_slot
        source = saved_by_session_turn[(sid, event["source_turn_index"])]
        assert event["snapshot_id"] == source["snapshot_id"]
        assert event["snapshot_sha256"] == source["sha256"]
    assert {
        (event["session_id"], event["source_turn_index"]) for event in restores
    } == {
        (sid, turn) for sid in resumed_slots for turn in (0, 1, 2)
    }
    assert summary["snapshot_resume_mode"] == "exact_snapshot"
    assert summary["preload_accounting"]["resume_invocations"] == 7
    assert summary["preload_accounting"]["snapshot_restore_successes"] == 6
    assert summary["preload_accounting"]["snapshot_restore_failures"] == 0

    gpu_offload_verified = False
    if EXPECT_GPU:
        for run_dir in (control_dir, resumed_dir):
            server_log = (run_dir / "server.log").read_text(encoding="utf-8", errors="replace")
            assert re.search(r"offloaded\s+[1-9]\d*/\d+\s+layers to GPU", server_log, re.IGNORECASE), (
                f"GPU was listed but no model layers were confirmed offloaded in {run_dir / 'server.log'}"
            )
        gpu_offload_verified = True

    if report_path is not None:
        result = {
            "test": "pinned-mx-slot-snapshot-process-restart-token-parity",
            "mx_llama_cpp_commit": revision,
            "llama_server_sha256": hashlib.sha256(MX_SERVER.read_bytes()).hexdigest(),
            "llama_server_version": _optional_command_output([str(MX_SERVER), "--version"]),
            "host_platform": platform.platform(),
            "host_machine": platform.machine(),
            "hipconfig_version": hipconfig_version or _optional_command_output(["hipconfig", "--version"]),
            "hipcc_version": hipcc_version or _optional_command_output(["hipcc", "--version"]),
            "hip_visible_devices": os.environ.get("HIP_VISIBLE_DEVICES") or None,
            "rocr_visible_devices": os.environ.get("ROCR_VISIBLE_DEVICES") or None,
            "model_context_length": 2048,
            "server_context_length": 2048,
            "server_slot_count": 2,
            "max_generation_tokens": 8,
            "model_sha256": hashlib.sha256(gguf.read_bytes()).hexdigest(),
            "workload_sha256": hashlib.sha256((ROOT / "qa" / "session_workload.json").read_bytes()).hexdigest(),
            "server_ngl": TEST_NGL,
            "gpu_expected": EXPECT_GPU,
            "gpu_device_match": EXPECTED_GPU_DEVICE or None,
            "gpu_device_list": device_list or None,
            "gpu_offload_verified": gpu_offload_verified,
            "session_slots": resumed_slots,
            "session_slot_isolation_verified": True,
            "uninterrupted_scored_requests": len(control_requests),
            "resumed_scored_requests": len(resumed_requests),
            "resume_invocations": summary["preload_accounting"]["resume_invocations"],
            "snapshot_restore_successes": summary["preload_accounting"]["snapshot_restore_successes"],
            "snapshot_restore_failures": summary["preload_accounting"]["snapshot_restore_failures"],
            "snapshot_bytes_saved": summary["preload_accounting"]["snapshot_bytes_saved"],
            "snapshot_tokens_saved": summary["preload_accounting"]["snapshot_tokens_saved"],
            "snapshot_bytes_restored": summary["preload_accounting"]["snapshot_bytes_restored"],
            "snapshot_tokens_restored": summary["preload_accounting"]["snapshot_tokens_restored"],
            "committed_snapshots": len(saved_by_session_turn),
            "token_id_parity_verified": True,
        }
        report_path.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
