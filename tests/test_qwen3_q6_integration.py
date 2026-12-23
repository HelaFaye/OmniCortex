"""Pinned Qwen3-4B Q6_K runtime smoke against the project's real llama.cpp server.

This proves GGUF loading and a short OpenAI-compatible completion on CPU. It does
not build or validate OmniCortex emotion vectors: scripts/emotions.py currently
uses the Hugging Face/PyTorch hidden-state path.
"""
from __future__ import annotations

import hashlib
import json
import os
import socket
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

MODEL_REPO = "Qwen/Qwen3-4B-GGUF"
MODEL_REVISION = "a9a60d009fa7ff9606305047c2bf77ac25dbec49"
MODEL_FILENAME = "Qwen3-4B-Q6_K.gguf"
MODEL_SHA256 = "8a08533841623c2a689763b9318d8e27b3e052ad5b38015d4be4c04fa96f68a3"
EXPECTED_REPLY = "OMNICORTEX_QWEN3_Q6_PASS"

pytestmark = pytest.mark.skipif(
    os.environ.get("OC_QWEN3_Q6") != "1",
    reason="set OC_QWEN3_Q6=1 to run the pinned Qwen3 Q6_K integration",
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def log_tail(path: Path, limit: int = 6000) -> str:
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8", errors="replace")[-limit:]


def write_report(path: Path, report: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def test_official_qwen3_4b_q6_gguf_completes_chat_request(tmp_path: Path) -> None:
    """Load the immutable official Q6_K artifact and get a real model completion."""
    report_path = Path(os.environ.get("OC_QWEN3_Q6_REPORT", "artifacts/qwen3-q6-smoke/report.json"))
    report = {
        "schema": "omnicortex-qwen3-q6-smoke/1",
        "status": "failed",
        "scope": "GGUF loader and OpenAI-compatible CPU inference smoke; not emotion-vector extraction",
        "model": {
            "repo_id": MODEL_REPO,
            "revision": MODEL_REVISION,
            "filename": MODEL_FILENAME,
            "expected_sha256": MODEL_SHA256,
            "quantization": "Q6_K",
        },
        "runtime": {"backend": "CPU", "context_size": 4096, "gpu_layers": 0},
    }
    server_proc: subprocess.Popen | None = None
    server_log = tmp_path / "llama-server.log"
    log_handle = None

    try:
        hardware_path = Path(os.environ.get(
            "OC_QWEN3_Q6_RUNNER_HARDWARE",
            report_path.parent / "runner-hardware.json",
        )).resolve()
        if not hardware_path.is_file():
            raise AssertionError(f"runner hardware record is missing: {hardware_path}")
        hardware = json.loads(hardware_path.read_text(encoding="utf-8"))
        if hardware.get("schema") != "omnicortex.runner-hardware/1":
            raise AssertionError("runner hardware record has an unsupported schema")
        report["runner_hardware"] = {
            "file": hardware_path.name,
            "sha256": sha256_file(hardware_path),
            "schema": hardware["schema"],
            "captured_at_utc": hardware.get("captured_at_utc"),
        }

        llama_root = Path(os.environ.get("OC_LLAMA", "")).expanduser().resolve()
        server_binary = llama_root / "build" / "bin" / "llama-server"
        assert llama_root.is_dir(), "OC_LLAMA must point to the pinned llama.cpp checkout"
        assert server_binary.is_file() and os.access(server_binary, os.X_OK), (
            f"llama-server is not executable: {server_binary}"
        )

        engine_revision = subprocess.run(
            ["git", "-C", str(llama_root), "rev-parse", "HEAD"],
            check=True, capture_output=True, text=True, timeout=10,
        ).stdout.strip()
        report["runtime"].update({
            "llama_cpp_revision": engine_revision,
            "llama_server_sha256": sha256_file(server_binary),
        })

        from huggingface_hub import hf_hub_download

        model_path = Path(hf_hub_download(
            repo_id=MODEL_REPO,
            filename=MODEL_FILENAME,
            revision=MODEL_REVISION,
            repo_type="model",
        ))
        actual_sha = sha256_file(model_path)
        report["model"].update({
            "path": str(model_path),
            "actual_sha256": actual_sha,
            "size_bytes": model_path.stat().st_size,
        })
        assert actual_sha == MODEL_SHA256, (
            f"pinned Qwen GGUF checksum mismatch: expected {MODEL_SHA256}, got {actual_sha}"
        )
        with model_path.open("rb") as handle:
            assert handle.read(4) == b"GGUF", "downloaded model does not have GGUF magic"

        import gguf

        reader = gguf.GGUFReader(str(model_path))
        q6_type = gguf.GGMLQuantizationType.Q6_K
        q6_tensors = [
            tensor.name for tensor in reader.tensors
            if tensor.tensor_type == q6_type
        ]
        assert q6_tensors, "GGUF metadata contains no Q6_K tensors"
        report["model"]["q6_k_tensor_count"] = len(q6_tensors)

        port = free_port()
        base_url = f"http://127.0.0.1:{port}"
        log_handle = server_log.open("w", encoding="utf-8")
        command = [
            str(server_binary),
            "--model", str(model_path),
            "--host", "127.0.0.1",
            "--port", str(port),
            "--ctx-size", "4096",
            "--batch-size", "256",
            "--ubatch-size", "128",
            "--parallel", "1",
            "--n-gpu-layers", "0",
            "--threads", "2",
            "--threads-batch", "2",
            "--jinja",
            "--chat-template-kwargs", '{"enable_thinking": false}',
            "--reasoning-format", "none",
        ]
        server_proc = subprocess.Popen(
            command,
            cwd=llama_root,
            stdout=log_handle,
            stderr=subprocess.STDOUT,
            text=True,
            env={**os.environ, "OMP_NUM_THREADS": "2"},
        )

        ready = False
        for _ in range(600):
            if server_proc.poll() is not None:
                raise AssertionError(
                    f"llama-server exited with {server_proc.returncode} before becoming ready"
                )
            try:
                with urllib.request.urlopen(base_url + "/health", timeout=2) as response:
                    if response.status == 200:
                        ready = True
                        break
            except (urllib.error.URLError, TimeoutError, OSError):
                time.sleep(0.5)
        assert ready, "llama-server did not become healthy within 5 minutes"

        request_body = json.dumps({
            "model": MODEL_REPO,
            "messages": [{
                "role": "user",
                "content": (
                    "For this runtime test, return exactly this identifier and nothing else: "
                    f"{EXPECTED_REPLY}"
                ),
            }],
            "temperature": 0,
            "max_tokens": 64,
            "stream": False,
        }).encode("utf-8")
        request = urllib.request.Request(
            base_url + "/v1/chat/completions",
            data=request_body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=240) as response:
                completion = json.loads(response.read())
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            raise AssertionError(f"chat completion returned HTTP {exc.code}: {body}") from exc

        choices = completion.get("choices") or []
        assert choices, f"chat completion has no choices: {completion}"
        content = choices[0].get("message", {}).get("content") or ""
        assert EXPECTED_REPLY in content, (
            f"Qwen3 did not emit the requested marker; content={content!r}"
        )
        report["inference"] = {
            "endpoint": "/v1/chat/completions",
            "completion_tokens": completion.get("usage", {}).get("completion_tokens"),
            "reply": content,
            "marker_observed": True,
        }
        report["status"] = "passed"
        print(json.dumps({
            "model": f"{MODEL_REPO}@{MODEL_REVISION}",
            "quantization": "Q6_K",
            "sha256": actual_sha,
            "q6_k_tensor_count": len(q6_tensors),
            "llama_cpp_revision": engine_revision,
            "completion": content,
        }, indent=2))
    except Exception as exc:
        report["error"] = f"{type(exc).__name__}: {exc}"
        raise
    finally:
        if server_proc is not None:
            if server_proc.poll() is None:
                server_proc.terminate()
                try:
                    server_proc.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    server_proc.kill()
                    server_proc.wait(timeout=10)
        if log_handle is not None:
            log_handle.close()
        tail = log_tail(server_log)
        if tail:
            report["runtime"]["server_log_tail"] = tail
        write_report(report_path, report)
