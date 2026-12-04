#!/usr/bin/env python3
"""Measure retained-session KV reuse and concurrent decode on a persistent llama-server.

Examples:
  python scripts/session_bench.py run --model models/model.gguf --out runs/solo-a1 --scenario solo --slots 1
  python scripts/session_bench.py run --model models/model.gguf --out runs/switch-b --scenario switch --slots 2
  python scripts/session_bench.py run --model models/model.gguf --out runs/solo-a2 --scenario solo --slots 1
  python scripts/session_bench.py compare --a1 runs/solo-a1 --b runs/switch-b --a2 runs/solo-a2
  python scripts/session_bench.py run --model models/model.gguf --out runs/switch-b --scenario switch --slots 2 --resume

The runner uses the server's /apply-template and /completion APIs. It pins each
conversation to a slot, sends the full rendered transcript with cache_prompt=true,
and records the server's cache_n/prompt_n counters and generated token IDs. It is
separate from engine_optimizer.py: one persistent process, fixed workload, no
parameter search.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import math
import os
import platform
import re
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from statistics import median

PROTOCOL = "omnicortex-session-bench/1"
FLAG_RE = re.compile(r"(?<![\w-])--?[A-Za-z][A-Za-z0-9-]*")
SENSITIVE_ARG_RE = re.compile(r"(?i)(?:api[-_]?key|access[-_]?token|auth(?:orization)?|password|passwd|secret|credential)")
RESERVED_SERVER_FLAGS = {
    "-m", "--model", "-c", "--ctx-size", "--context-size", "-ngl", "--n-gpu-layers",
    "--host", "-H", "--port", "-np", "--parallel", "-cb", "--cont-batching",
    "--cache-prompt", "--no-cache-prompt", "--cache-reuse", "--cache-ram", "-cram",
    "--kv-unified", "-kvu", "--no-kv-unified", "-no-kvu", "--cache-idle-slots",
    "--no-cache-idle-slots", "--slots", "--slot-save-path", "-ctk", "--cache-type-k", "-ctv", "--cache-type-v",
}


class BenchError(RuntimeError):
    pass


def canonical_json(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(8 * 1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def read_json(path: Path) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise BenchError(f"cannot read JSON from {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise BenchError(f"{path} must contain a JSON object")
    return value


def load_workload(path: Path) -> dict:
    workload = read_json(path)
    if workload.get("schema") != "omnicortex-session-workload/1":
        raise BenchError("workload schema must be omnicortex-session-workload/1")
    system = workload.get("system")
    sessions = workload.get("sessions")
    if not isinstance(system, str) or not system.strip():
        raise BenchError("workload.system must be a non-empty string")
    if not isinstance(sessions, list) or len(sessions) != 2:
        raise BenchError("workload.sessions must contain exactly two independent sessions")
    ids = set()
    for session in sessions:
        if not isinstance(session, dict):
            raise BenchError("each session must be an object")
        sid = session.get("id")
        turns = session.get("turns")
        if not isinstance(sid, str) or not sid or sid in ids:
            raise BenchError("session IDs must be non-empty and unique")
        ids.add(sid)
        if not isinstance(turns, list) or len(turns) < 2 or any(not isinstance(t, str) or not t.strip() for t in turns):
            raise BenchError(f"session {sid!r} needs at least two non-empty string turns")
        checks = session.get("checks", [])
        if not isinstance(checks, list):
            raise BenchError(f"session {sid!r}.checks must be a list")
        for check in checks:
            if not isinstance(check, dict) or not isinstance(check.get("after_turn"), int):
                raise BenchError(f"session {sid!r} checks need an integer after_turn")
            if not 0 <= check["after_turn"] < len(turns):
                raise BenchError(f"session {sid!r} check after_turn is outside the transcript")
            has_assertion = False
            for field in ("contains", "not_contains"):
                values = check.get(field, [])
                if not isinstance(values, list) or any(not isinstance(v, str) or not v.strip() for v in values):
                    raise BenchError(f"session {sid!r} check {field} must be a list of non-empty strings")
                has_assertion = has_assertion or bool(values)
            if not has_assertion:
                raise BenchError(
                    f"session {sid!r} semantic checks need at least one contains or not_contains assertion"
                )
    auxiliary = workload.get("auxiliary", [])
    if not isinstance(auxiliary, list) or any(not isinstance(x, str) or not x.strip() for x in auxiliary):
        raise BenchError("workload.auxiliary must be a list of non-empty strings")
    return workload


def _sessions_missing_semantic_checks(workload: dict) -> list[str]:
    """Return session IDs without at least one semantic assertion."""
    return [session["id"] for session in workload["sessions"] if not session.get("checks")]


def parse_help_flags(help_text: str) -> set[str]:
    return set(FLAG_RE.findall(help_text))


def choose_flag(flags: set[str], choices: tuple[str, ...], label: str, required: bool = False) -> str | None:
    for flag in choices:
        if flag in flags:
            return flag
    if required:
        raise BenchError(f"server --help does not advertise {label} ({' / '.join(choices)})")
    return None


def validate_extra_args(extra: list[str]) -> None:
    short_flags = {flag for flag in RESERVED_SERVER_FLAGS if flag.startswith("-") and not flag.startswith("--")}
    for arg in extra:
        flag = arg.split("=", 1)[0]
        if SENSITIVE_ARG_RE.search(arg):
            raise BenchError("credential-like server arguments are rejected so secrets cannot enter manifests, summaries or logs")
        attached_short = any(arg.startswith(short) and len(arg) > len(short) for short in short_flags)
        if flag in RESERVED_SERVER_FLAGS or attached_short:
            raise BenchError(f"{arg!r} overrides a harness-controlled server option; use the matching harness argument")


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def host_snapshot() -> dict:
    ram_bytes = None
    try:
        if hasattr(os, "sysconf"):
            ram_bytes = int(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES"))
    except (OSError, ValueError):
        pass
    env_names = ("HIP_VISIBLE_DEVICES", "ROCR_VISIBLE_DEVICES", "HSA_OVERRIDE_GFX_VERSION",
                 "HSA_ENABLE_SDMA", "GGML_ENABLE_CUSTOM_AR", "OMP_NUM_THREADS", "ROCM_PATH", "HIP_PATH")
    cpu_model = None
    try:
        for line in Path("/proc/cpuinfo").read_text(errors="replace").splitlines():
            if line.lower().startswith(("model name", "hardware")):
                cpu_model = line.partition(":")[2].strip()
                if cpu_model:
                    break
    except OSError:
        pass
    return {
        "platform": platform.platform(), "system": platform.system(), "machine": platform.machine(),
        "processor": platform.processor(), "cpu_model": cpu_model,
        "python": platform.python_version(), "logical_cpus": os.cpu_count(), "ram_bytes": ram_bytes,
        "environment": {k: os.environ[k] for k in env_names if k in os.environ},
    }


class HTTP:
    def __init__(self, base_url: str, timeout: float):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def get_json(self, route: str) -> dict | list:
        req = urllib.request.Request(self.base_url + route, headers={"Accept": "application/json"})
        return self._json(req)

    def post_json(self, route: str, body: dict) -> dict:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(self.base_url + route, data=data,
                                     headers={"Content-Type": "application/json", "Accept": "application/json"})
        result = self._json(req)
        if not isinstance(result, dict):
            raise BenchError(f"{route} returned a non-object JSON response")
        return result

    def _json(self, req: urllib.request.Request) -> dict | list:
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as response:
                return json.loads(response.read())
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[-1200:]
            raise BenchError(f"HTTP {exc.code} {req.full_url}: {detail}") from exc
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            raise BenchError(f"request failed for {req.full_url}: {exc}") from exc

    def stream_completion(self, body: dict) -> dict:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(self.base_url + "/completion", data=data,
                                     headers={"Content-Type": "application/json", "Accept": "text/event-stream"})
        started = time.monotonic()
        first_token = None
        chunks: list[str] = []
        token_ids: list[int] = []
        timings: dict = {}
        progress: list[dict] = []
        actual_slot = None
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as response:
                for raw in response:
                    line = raw.decode("utf-8", errors="replace").strip()
                    if not line.startswith("data:"):
                        continue
                    payload = line[5:].strip()
                    if payload == "[DONE]":
                        break
                    if not payload:
                        continue
                    try:
                        item = json.loads(payload)
                    except json.JSONDecodeError as exc:
                        raise BenchError(f"invalid SSE JSON: {payload[:300]}") from exc
                    if not isinstance(item, dict):
                        continue
                    if item.get("error"):
                        raise BenchError(f"server completion error: {item['error']}")
                    text = item.get("content")
                    ids = item.get("tokens") or []
                    if isinstance(text, str) and text:
                        chunks.append(text)
                    if isinstance(ids, list):
                        for token in ids:
                            if isinstance(token, int):
                                token_ids.append(token)
                    if first_token is None and ((isinstance(text, str) and text) or ids):
                        first_token = time.monotonic()
                    if isinstance(item.get("timings"), dict):
                        timings.update(item["timings"])
                    if isinstance(item.get("prompt_progress"), dict):
                        progress.append(item["prompt_progress"])
                    if isinstance(item.get("id_slot"), int):
                        actual_slot = item["id_slot"]
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[-1200:]
            raise BenchError(f"HTTP {exc.code} {req.full_url}: {detail}") from exc
        except (urllib.error.URLError, TimeoutError) as exc:
            raise BenchError(f"completion stream failed: {exc}") from exc
        ended = time.monotonic()
        return {
            "content": "".join(chunks), "token_ids": token_ids, "timings": timings,
            "prompt_progress": progress, "actual_slot": actual_slot,
            "ttft_ms": round((first_token - started) * 1000, 3) if first_token else None,
            "wall_ms": round((ended - started) * 1000, 3),
            "started_mono": started, "ended_mono": ended,
        }


class ServerProcess:
    def __init__(self, args: argparse.Namespace, model: Path, out: Path):
        self.args = args
        self.model = model
        self.out = out.expanduser().resolve()
        self.snapshot_dir = None
        if args.snapshot_resume:
            self.snapshot_dir = self.out / "slot-snapshots"
            self.snapshot_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
            if self.snapshot_dir.is_symlink():
                raise BenchError("slot snapshot directory must not be a symlink")
            os.chmod(self.snapshot_dir, 0o700)
        self.binary = Path(args.server).expanduser().resolve()
        if not self.binary.is_file():
            raise BenchError(f"no llama-server at {self.binary}; set --server or OC_LLAMA_SERVER")
        if not os.access(self.binary, os.X_OK):
            raise BenchError(f"llama-server is not executable: {self.binary}")
        try:
            help_run = subprocess.run([str(self.binary), "--help"], capture_output=True, text=True, timeout=30)
            self.help_text = help_run.stdout + help_run.stderr
            if not self.help_text.strip():
                raise BenchError("could not read llama-server --help")
            version_run = subprocess.run([str(self.binary), "--version"], capture_output=True,
                                         text=True, timeout=30)
            self.version = (version_run.stdout + version_run.stderr).strip() or self.help_text.splitlines()[0]
        except subprocess.TimeoutExpired as exc:
            raise BenchError(f"llama-server metadata probe timed out: {exc.cmd}") from exc
        except OSError as exc:
            raise BenchError(f"could not run llama-server metadata probe: {exc}") from exc
        self.flags = parse_help_flags(self.help_text)
        self.command_template = self._build_command("<PORT>")
        self.process = None
        self.log_handle = None
        self.port = None
        self.http = None
        self.slots_endpoint = False

    def _build_command(self, port: str) -> list[str]:
        a = self.args
        validate_extra_args(a.server_arg or [])
        model_flag = choose_flag(self.flags, ("-m", "--model"), "model path", True)
        ctx_flag = choose_flag(self.flags, ("-c", "--ctx-size", "--context-size"), "context size", True)
        host_flag = choose_flag(self.flags, ("--host", "-H"), "host bind", True)
        port_flag = choose_flag(self.flags, ("--port",), "port bind", True)
        parallel_flag = choose_flag(self.flags, ("-np", "--parallel"), "parallel slot count", True)
        cmd = [str(self.binary), model_flag, str(self.model), ctx_flag, str(a.ctx),
               host_flag, "127.0.0.1", port_flag, str(port), parallel_flag, str(a.slots)]
        ngl_flag = choose_flag(self.flags, ("-ngl", "--n-gpu-layers"), "GPU layer count")
        if ngl_flag:
            cmd += [ngl_flag, str(a.ngl)]
        cont_batching_flag = choose_flag(
            self.flags, ("--cont-batching", "-cb"), "continuous batching", required=True)
        cmd.append(cont_batching_flag)
        slots_flag = choose_flag(self.flags, ("--slots",), "slot inspection endpoint", required=True)
        cmd.append(slots_flag)
        if not a.no_prompt_cache:
            cache_prompt_flag = choose_flag(self.flags, ("--cache-prompt",), "prompt cache")
            if cache_prompt_flag:
                cmd.append(cache_prompt_flag)
        else:
            no_cache_flag = choose_flag(self.flags, ("--no-cache-prompt",), "disable prompt cache")
            if no_cache_flag:
                cmd.append(no_cache_flag)
        if a.cache_reuse is not None:
            flag = choose_flag(self.flags, ("--cache-reuse",), "prompt cache reuse threshold", True)
            cmd += [flag, str(a.cache_reuse)]
        if a.cache_ram_mib is not None:
            flag = choose_flag(self.flags, ("-cram", "--cache-ram"), "RAM prompt-cache budget", True)
            cmd += [flag, str(a.cache_ram_mib)]
        if a.kv_unified != "auto":
            names = (("-kvu", "--kv-unified") if a.kv_unified == "on" else ("-no-kvu", "--no-kv-unified"))
            flag = choose_flag(self.flags, names, f"{a.kv_unified} unified KV", True)
            cmd.append(flag)
        cache_k_flag = choose_flag(self.flags, ("-ctk", "--cache-type-k"), "K-cache data type", True)
        cache_v_flag = choose_flag(self.flags, ("-ctv", "--cache-type-v"), "V-cache data type", True)
        cmd += [cache_k_flag, a.cache_type_k, cache_v_flag, a.cache_type_v]
        if a.cache_idle_slots == "on":
            if a.cache_ram_mib is None or a.cache_ram_mib == 0:
                raise BenchError("--cache-idle-slots on requires --cache-ram-mib set to a nonzero value")
            flag = choose_flag(self.flags, ("--cache-idle-slots",), "idle-slot cache", True)
            cmd.append(flag)
        elif a.cache_idle_slots == "off":
            flag = choose_flag(self.flags, ("--no-cache-idle-slots",), "disable idle-slot cache", required=True)
            if flag:
                cmd.append(flag)
        if a.snapshot_resume:
            flag = choose_flag(self.flags, ("--slot-save-path",), "persistent slot save/restore", required=True)
            cmd += [flag, str(self.snapshot_dir)]
        return cmd + list(a.server_arg or [])

    def identity(self) -> dict:
        return {
            "path": str(self.binary), "sha256": sha256_file(self.binary), "version": self.version,
            "help_sha256": sha256_bytes(self.help_text.encode("utf-8")),
            "supported_flags": sorted(self.flags), "command_template": self.command_template,
        }

    def start(self) -> None:
        self.port = free_port()
        cmd = self._build_command(str(self.port))
        self.out.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.log_handle = (self.out / "server.log").open("ab", buffering=0)
        os.chmod(self.out / "server.log", 0o600)
        self.process = subprocess.Popen(cmd, stdout=self.log_handle, stderr=subprocess.STDOUT)
        self.http = HTTP(f"http://127.0.0.1:{self.port}", self.args.request_timeout)
        deadline = time.monotonic() + self.args.load_timeout
        last_error = "not ready"
        while time.monotonic() < deadline:
            if self.process.poll() is not None:
                raise BenchError(f"llama-server exited with {self.process.returncode}; see {self.out / 'server.log'}")
            try:
                health = self.http.get_json("/health")
                if isinstance(health, dict) and health.get("status") == "ok":
                    break
            except BenchError as exc:
                last_error = str(exc)
            time.sleep(0.5)
        else:
            raise BenchError(f"llama-server did not become ready: {last_error}; see {self.out / 'server.log'}")
        # Fail closed unless this build renders chat messages using its own template.
        probe = self.http.post_json("/apply-template", {"messages": [{"role": "user", "content": "probe"}]})
        if not isinstance(probe.get("prompt"), str) or not probe["prompt"]:
            raise BenchError("/apply-template did not return a rendered prompt; refusing to benchmark an invented template")
        slots = self.http.get_json("/slots")
        self.slots_endpoint = isinstance(slots, list)
        if not self.slots_endpoint:
            raise BenchError("/slots did not return slot metadata; refusing to infer slot state")
        if len(slots) < self.args.slots:
            raise BenchError(f"server exposes {len(slots)} slots; requested {self.args.slots}")
        slot_ids = {item.get("id") for item in slots if isinstance(item, dict) and isinstance(item.get("id"), int)}
        required_ids = set(range(self.args.slots))
        if not required_ids.issubset(slot_ids):
            raise BenchError(f"server slot IDs {sorted(slot_ids)} do not include the required IDs {sorted(required_ids)}")

    def stop(self) -> None:
        if self.process and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=20)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=5)
        if self.log_handle:
            self.log_handle.close()



def _metric_number(event: dict, field: str) -> float | None:
    value = event.get(field)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    result = float(value)
    return result if math.isfinite(result) else None


def _mean(values: list[float]) -> float | None:
    return round(sum(values) / len(values), 3) if values else None


def _request_tokens(event: dict) -> int:
    value = event.get("predicted_n")
    if isinstance(value, int) and not isinstance(value, bool) and value > 0:
        return value
    token_ids = event.get("token_ids")
    return len(token_ids) if isinstance(token_ids, list) else 0


def _latest_request_events(events: list[dict]) -> list[dict]:
    latest: dict[tuple[str, str], dict] = {}
    for event in events:
        if event.get("type") != "request" or not isinstance(event.get("event_id"), str):
            continue
        key = (str(event.get("run_id", "")), event["event_id"])
        prior = latest.get(key)
        attempt = event.get("attempt", 0)
        prior_attempt = prior.get("attempt", 0) if prior else -1
        if prior is None or (isinstance(attempt, int) and attempt >= prior_attempt):
            latest[key] = event
    return list(latest.values())


def _inference_accounting(session_requests: list[dict], batches: list[dict]) -> dict:
    """Pool measured numerators/denominators and calculate means from raw request observations."""
    ttft = [v for e in session_requests if (v := _metric_number(e, "ttft_ms")) is not None and v >= 0]
    prompt_ms = [v for e in session_requests if (v := _metric_number(e, "prompt_ms")) is not None and v >= 0]
    decode_ms = [v for e in session_requests if (v := _metric_number(e, "predicted_ms")) is not None and v >= 0]

    decode_rows = []
    for event in session_requests:
        tokens = _request_tokens(event)
        duration = _metric_number(event, "predicted_ms")
        if tokens >= 0 and duration is not None and duration > 0:
            decode_rows.append((tokens, duration))
    prompt_rows = []
    for event in session_requests:
        tokens = event.get("prompt_n")
        duration = _metric_number(event, "prompt_ms")
        if isinstance(tokens, int) and not isinstance(tokens, bool) and tokens >= 0 and duration is not None and duration > 0:
            prompt_rows.append((tokens, duration))

    measured_decode_tokens = sum(tokens for tokens, _ in decode_rows)
    decode_time_ms = sum(duration for _, duration in decode_rows)
    measured_prompt_tokens = sum(tokens for tokens, _ in prompt_rows)
    prompt_time_ms = sum(duration for _, duration in prompt_rows)

    batch_rows = []
    for event in batches:
        tokens = event.get("generated_tokens")
        wall_s = _metric_number(event, "wall_s")
        if isinstance(tokens, int) and not isinstance(tokens, bool) and tokens >= 0 and wall_s is not None and wall_s > 0:
            batch_rows.append((tokens, wall_s))
    batch_tokens = sum(tokens for tokens, _ in batch_rows)
    batch_wall_s = sum(seconds for _, seconds in batch_rows)

    return {
        "sample_count": len(session_requests),
        "generated_tokens": sum(_request_tokens(e) for e in session_requests),
        "decode_rate": {
            "measured_sample_count": len(decode_rows),
            "generated_tokens_with_timing": measured_decode_tokens,
            "inference_decode_time_ms": round(decode_time_ms, 3),
            "pooled_tokens_per_second": round(measured_decode_tokens / (decode_time_ms / 1000), 3)
                if decode_time_ms > 0 else None,
        },
        "prompt_rate": {
            "measured_sample_count": len(prompt_rows),
            "newly_processed_prompt_tokens": measured_prompt_tokens,
            "prompt_processing_time_ms": round(prompt_time_ms, 3),
            "pooled_tokens_per_second": round(measured_prompt_tokens / (prompt_time_ms / 1000), 3)
                if prompt_time_ms > 0 else None,
        },
        "request_timing_means": {
            "ttft_sample_count": len(ttft),
            "mean_ttft_ms": _mean(ttft),
            "median_ttft_ms": round(median(ttft), 3) if ttft else None,
            "prompt_processing_sample_count": len(prompt_ms),
            "mean_prompt_processing_ms": _mean(prompt_ms),
            "decode_sample_count": len(decode_ms),
            "mean_decode_ms": _mean(decode_ms),
            "note": "Arithmetic means and medians are recomputed from deduplicated request observations, not averaged from segment summaries.",
        },
        "rate_interpretation": (
            "Pooled decode and prompt rates use summed per-request durations. In concurrent mode these are "
            "per-request activity rates, not system aggregate rates; system aggregate decode throughput is "
            "calculated separately from complete-batch wall spans."
        ),
        "concurrent_batches": {
            "complete_batch_count": len(batch_rows),
            "generated_tokens": batch_tokens,
            "aggregate_inference_wall_time_s": round(batch_wall_s, 6),
            "pooled_aggregate_tokens_per_second": round(batch_tokens / batch_wall_s, 3)
                if batch_wall_s > 0 else None,
        },
    }


def _preload_accounting(events: list[dict], deduplicated_event_records: int = 0) -> dict:
    """Summarize physical process preloads and restores separately from scored inference."""
    preloads = [e for e in events if e.get("type") == "preload" and e.get("kind") == "server_model"]
    restores = [e for e in events if e.get("type") == "restore"]
    exact = [e for e in restores if e.get("mode") == "exact_snapshot"]
    replay = [e for e in restores if e.get("mode") == "transcript_replay"]
    exact_ok = [e for e in exact if e.get("ok")]
    preload_elapsed = [v for e in preloads if (v := _metric_number(e, "elapsed_ms")) is not None and v >= 0]
    preload_ok_elapsed = [v for e in preloads if e.get("ok")
                          and (v := _metric_number(e, "elapsed_ms")) is not None and v >= 0]
    restore_elapsed = [v for e in exact_ok if (v := _metric_number(e, "elapsed_ms")) is not None and v >= 0]
    engine_restore_ms = [v for e in exact_ok if (v := _metric_number(e, "restore_ms")) is not None and v >= 0]
    weighted_elapsed = [
        (elapsed, int(tokens))
        for e in exact_ok
        if (elapsed := _metric_number(e, "elapsed_ms")) is not None and elapsed >= 0
        and isinstance((tokens := e.get("restored_tokens")), int) and not isinstance(tokens, bool) and tokens > 0
    ]
    weighted_engine = [
        (duration, int(tokens))
        for e in exact_ok
        if (duration := _metric_number(e, "restore_ms")) is not None and duration >= 0
        and isinstance((tokens := e.get("restored_tokens")), int) and not isinstance(tokens, bool) and tokens > 0
    ]
    snapshots = [e for e in _latest_request_events(events) if e.get("ok") and e.get("kind") != "auxiliary"
                 and isinstance(e.get("snapshot"), dict)]
    saved_bytes = sum(int(e["snapshot"].get("bytes") or 0) for e in snapshots)
    saved_tokens = sum(int(e["snapshot"].get("tokens") or 0) for e in snapshots)

    preload_by_run: dict[str, list[dict]] = {}
    for event in preloads:
        preload_by_run.setdefault(str(event.get("run_id", "")), []).append(event)
    resume_invocations = 0
    for rows in preload_by_run.values():
        flagged = [e for e in rows if isinstance(e.get("resumed"), bool)]
        legacy = [e for e in rows if not isinstance(e.get("resumed"), bool)]
        # Older ledgers have no resumed flag: the first physical start is the initial
        # preload and each additional legacy start is a resume. Mixed ledgers may
        # contain both legacy starts and explicit new-format starts.
        resume_invocations += sum(1 for e in flagged if e["resumed"])
        resume_invocations += max(0, len(legacy) - 1)

    successful_requests = [e for e in _latest_request_events(events)
                           if e.get("ok") and e.get("kind") != "auxiliary"]
    weighted_elapsed_sum = sum(duration * weight for duration, weight in weighted_elapsed)
    weighted_elapsed_tokens = sum(weight for _, weight in weighted_elapsed)
    weighted_engine_sum = sum(duration * weight for duration, weight in weighted_engine)
    weighted_engine_tokens = sum(weight for _, weight in weighted_engine)

    return {
        "server_model_preload_attempts": len(preloads),
        "server_model_preload_successes": sum(1 for e in preloads if e.get("ok")),
        "server_model_preload_failures": sum(1 for e in preloads if not e.get("ok")),
        "server_model_preload_time_ms": round(sum(preload_elapsed), 3),
        "server_model_preload_success_time_ms": round(sum(preload_ok_elapsed), 3),
        "snapshot_restore_attempts": len(restores),
        "snapshot_restore_successes": sum(1 for e in restores if e.get("ok")),
        "snapshot_restore_failures": sum(1 for e in restores if not e.get("ok")),
        "exact_snapshot_restore_attempts": len(exact),
        "exact_snapshot_restore_successes": len(exact_ok),
        "exact_snapshot_restore_failures": sum(1 for e in exact if not e.get("ok")),
        "transcript_replay_restore_attempts": len(replay),
        "transcript_replay_restore_successes": sum(1 for e in replay if e.get("ok")),
        "transcript_replay_restore_failures": sum(1 for e in replay if not e.get("ok")),
        "snapshot_bytes_saved": saved_bytes,
        "snapshot_tokens_saved": saved_tokens,
        "snapshot_bytes_restored": sum(int(e.get("snapshot_bytes") or 0) for e in exact_ok),
        "snapshot_tokens_restored": sum(int(e.get("restored_tokens") or 0) for e in exact_ok),
        "snapshot_restore_elapsed_time_ms": round(sum(
            v for e in exact if (v := _metric_number(e, "elapsed_ms")) is not None and v >= 0), 3),
        "snapshot_restore_time_ms": round(sum(
            v for e in restores if (v := _metric_number(e, "elapsed_ms")) is not None and v >= 0), 3),
        "snapshot_restore_success_elapsed_time_ms": round(sum(restore_elapsed), 3),
        "snapshot_restore_engine_reported_time_ms": round(sum(engine_restore_ms), 3),
        "weighted_mean_snapshot_restore_elapsed_ms_by_tokens": round(
            weighted_elapsed_sum / weighted_elapsed_tokens, 3) if weighted_elapsed_tokens else None,
        "unweighted_mean_snapshot_restore_elapsed_ms": _mean(restore_elapsed),
        "snapshot_restore_elapsed_sample_count": len(restore_elapsed),
        "weighted_mean_engine_restore_ms_by_tokens": round(
            weighted_engine_sum / weighted_engine_tokens, 3) if weighted_engine_tokens else None,
        "unweighted_mean_engine_restore_ms": _mean(engine_restore_ms),
        "resume_invocations": resume_invocations,
        "server_process_start_count": len(preloads),
        "unique_scored_requests": len(successful_requests),
        "deduplicated_event_records": deduplicated_event_records,
        "unique_server_model_preload_event_ids": len({
            (str(e.get("run_id", "")), e.get("event_id")) for e in preloads
        }),
        "unique_snapshot_restore_event_ids": len({
            (str(e.get("run_id", "")), e.get("event_id")) for e in restores
        }),
        "note": (
            "Preload time is reported separately and is not counted again in per-request "
            "or per-batch performance metrics."
        ),
        "details": (
            "Server/model preload and snapshot-restore overhead are separate from inference. The weighted restore "
            "mean uses restored token counts as weights; the unweighted mean gives each successful exact restore "
            "one vote. Elapsed restore time is client-observed wall time; engine-reported restore_ms is shown separately."
        ),
    }


def _write_summary_files(out: Path, store: "ResultStore", summary: dict) -> None:
    store.write_summary(summary)
    summary_md = out / "summary.md"
    summary_md.write_text(_summary_markdown(summary), encoding="utf-8")
    os.chmod(summary_md, 0o600)


def _summary_markdown(summary: dict) -> str:
    perf = summary.get("performance_accounting") or {}
    preload = summary.get("preload_accounting") or {}
    decode = perf.get("decode_rate") or {}
    prompt = perf.get("prompt_rate") or {}
    timing = perf.get("request_timing_means") or {}
    batches = perf.get("concurrent_batches") or {}
    lines = [
        "# Session benchmark summary", "",
        f"- **Status:** {'complete' if summary.get('complete') else 'incomplete/resumable' if (summary.get('slice') or {}).get('paused') else 'incomplete/failed'}",
        f"- **Scenario:** {summary.get('scenario')} ({summary.get('slots')} slots)",
        f"- **Unique scored requests:** {summary.get('requests_completed', 0)}",
        f"- **Snapshot mode:** {summary.get('snapshot_resume_mode')}",
        "", "## Pooled inference metrics", "",
        "| Metric | Value |", "|---|---:|",
        f"| Generated tokens | {perf.get('generated_tokens', 0)} |",
        f"| Pooled per-request decode rate | {decode.get('pooled_tokens_per_second')} tokens/s |",
        f"| Decode time | {decode.get('inference_decode_time_ms')} ms |",
        f"| Pooled per-request prompt rate | {prompt.get('pooled_tokens_per_second')} tokens/s |",
        f"| Mean TTFT | {timing.get('mean_ttft_ms')} ms ({timing.get('ttft_sample_count', 0)} samples) |",
        f"| Mean prompt processing | {timing.get('mean_prompt_processing_ms')} ms |",
        f"| Mean decode duration | {timing.get('mean_decode_ms')} ms |",
        f"| Complete concurrent batches | {batches.get('complete_batch_count', 0)} |",
        f"| Pooled concurrent aggregate throughput | {batches.get('pooled_aggregate_tokens_per_second')} tokens/s |",
        "", "## Preload and resume accounting", "",
        "| Metric | Value |", "|---|---:|",
        f"| Server/model preload attempts | {preload.get('server_model_preload_attempts', 0)} |",
        f"| Successful / failed starts | {preload.get('server_model_preload_successes', 0)} / {preload.get('server_model_preload_failures', 0)} |",
        f"| Total server/model preload time | {preload.get('server_model_preload_time_ms', 0)} ms |",
        f"| Restore attempts (all modes) | {preload.get('snapshot_restore_attempts', 0)} |",
        f"| Successful / failed restores (all modes) | {preload.get('snapshot_restore_successes', 0)} / {preload.get('snapshot_restore_failures', 0)} |",
        f"| Exact snapshot restores: attempts / successes / failures | {preload.get('exact_snapshot_restore_attempts', 0)} / {preload.get('exact_snapshot_restore_successes', 0)} / {preload.get('exact_snapshot_restore_failures', 0)} |",
        f"| Saved snapshot bytes / tokens | {preload.get('snapshot_bytes_saved', 0)} / {preload.get('snapshot_tokens_saved', 0)} |",
        f"| Restored snapshot bytes / tokens | {preload.get('snapshot_bytes_restored', 0)} / {preload.get('snapshot_tokens_restored', 0)} |",
        f"| Successful restore wall time | {preload.get('snapshot_restore_success_elapsed_time_ms', 0)} ms |",
        f"| Token-weighted restore wall-time mean | {preload.get('weighted_mean_snapshot_restore_elapsed_ms_by_tokens')} ms |",
        f"| Unweighted restore wall-time mean | {preload.get('unweighted_mean_snapshot_restore_elapsed_ms')} ms |",
        f"| Resumed invocations | {preload.get('resume_invocations', 0)} |",
        f"| Deduplicated event records | {preload.get('deduplicated_event_records', 0)} |",
        "", perf.get("rate_interpretation", ""), "", preload.get("note", ""), "",
    ]
    return "\n".join(lines)


class ResultStore:
    def __init__(self, out: Path, identity: dict, resume: bool):
        self.out = out.expanduser().resolve()
        self.out.mkdir(parents=True, exist_ok=True, mode=0o700)
        os.chmod(self.out, 0o700)
        self.manifest_path = self.out / "manifest.json"
        self.events_path = self.out / "events.jsonl"
        self.lock = threading.Lock()
        identity_hash = sha256_bytes(canonical_json(identity))
        if self.manifest_path.exists():
            if not resume:
                raise BenchError(f"{self.manifest_path} already exists; use --resume or choose a new --out directory")
            old = read_json(self.manifest_path)
            if old.get("identity_sha256") != identity_hash:
                raise BenchError("resume refused: run identity differs (model/build/workload/settings/host)")
            self.manifest = old
        else:
            if resume:
                raise BenchError(f"cannot resume: no manifest exists in {self.out}")
            self.manifest = {"protocol": PROTOCOL, "run_id": sha256_bytes(
                                 f"{os.getpid()}:{time.time_ns()}".encode("utf-8")),
                             "identity": identity, "identity_sha256": identity_hash,
                             "created_unix": time.time()}
            self._write_json(self.manifest_path, self.manifest)
        self.run_id = self.manifest.get("run_id") or sha256_bytes(canonical_json({
            "identity_sha256": self.manifest.get("identity_sha256"),
            "created_unix": self.manifest.get("created_unix"),
        }))
        self.events: list[dict] = []
        self.latest: dict[str, dict] = {}
        successful_requests: set[str] = set()
        if self.events_path.exists():
            raw = self.events_path.read_bytes()
            if raw and not raw.endswith(b"\n"):
                last_newline = raw.rfind(b"\n")
                tail = raw[last_newline + 1:]
                try:
                    json.loads(tail)
                except (json.JSONDecodeError, UnicodeDecodeError):
                    if not resume:
                        raise BenchError("events.jsonl has an incomplete final record; use --resume to recover it")
                    with self.events_path.open("r+b") as stream:
                        stream.truncate(last_newline + 1)
                        stream.flush()
                        os.fsync(stream.fileno())
                    raw = raw[:last_newline + 1]
                else:
                    with self.events_path.open("ab") as stream:
                        stream.write(b"\n")
                        stream.flush()
                        os.fsync(stream.fileno())
                    raw += b"\n"
            for number, line in enumerate(raw.decode("utf-8").splitlines(), 1):
                try:
                    item = json.loads(line)
                except json.JSONDecodeError as exc:
                    raise BenchError(f"malformed events.jsonl line {number}; refusing unsafe resume") from exc
                if not isinstance(item, dict) or not isinstance(item.get("event_id"), str):
                    raise BenchError(f"invalid events.jsonl record on line {number}")
                self.events.append(item)
                if item.get("type") == "request":
                    event_id = item["event_id"]
                    if event_id in successful_requests:
                        raise BenchError(f"request event {event_id!r} was recorded after a successful attempt")
                    if item.get("ok"):
                        successful_requests.add(event_id)
                    self.latest[event_id] = item
        elif resume:
            raise BenchError("cannot resume: events.jsonl does not exist")

    @staticmethod
    def _write_json(path: Path, value: dict) -> None:
        tmp = path.with_suffix(path.suffix + ".tmp")
        with tmp.open("w", encoding="utf-8") as f:
            json.dump(value, f, indent=2, ensure_ascii=False)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp, 0o600)
        tmp.replace(path)

    def append(self, event: dict) -> None:
        with self.lock:
            event.setdefault("run_id", self.run_id)
            if event.get("type") == "request" and self.success(event.get("event_id", "")):
                raise BenchError(f"refusing to append another attempt after successful request {event['event_id']!r}")
            prior = [e for e in self.events if e.get("event_id") == event.get("event_id")]
            event["attempt"] = 1 + max((int(e.get("attempt", 0)) for e in prior), default=0)
            fd = os.open(self.events_path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
            with os.fdopen(fd, "a", encoding="utf-8") as f:
                f.write(json.dumps(event, ensure_ascii=False, separators=(",", ":")) + "\n")
                f.flush()
                os.fsync(f.fileno())
            os.chmod(self.events_path, 0o600)
            self.events.append(event)
            if event.get("type") == "request":
                self.latest[event["event_id"]] = event

    def success(self, event_id: str) -> dict | None:
        item = self.latest.get(event_id)
        return item if item and item.get("ok") else None

    def write_summary(self, summary: dict) -> None:
        self._write_json(self.out / "summary.json", summary)


class SessionRunner:
    def __init__(self, args: argparse.Namespace, workload: dict, http: HTTP, store: ResultStore,
                 slots_endpoint: bool):
        self.args, self.workload, self.http, self.store = args, workload, http, store
        self.slots_endpoint = slots_endpoint
        self.sessions = workload["sessions"]
        self.system = workload["system"]
        self.histories = {s["id"]: [{"role": "system", "content": self.system}] for s in self.sessions}
        self.session_slots = {s["id"]: min(i, args.slots - 1) for i, s in enumerate(self.sessions)}
        self.restore_done: set[str] = set()
        self.snapshot_dir = self.store.out / "slot-snapshots"
        self.newly_completed_requests = 0
        self.slice_lock = threading.Lock()
        self.slice_paused = False
        self.started = time.monotonic()
        self._rebuild_histories()

    def _rebuild_histories(self) -> None:
        for session in self.sessions:
            sid = session["id"]
            for index, user_text in enumerate(session["turns"]):
                item = self.store.success(f"request:{sid}:{index}")
                if not item:
                    break
                self.histories[sid].extend([
                    {"role": "user", "content": user_text},
                    {"role": "assistant", "content": item.get("content", "")},
                ])

    def render(self, messages: list[dict]) -> str:
        result = self.http.post_json("/apply-template", {"messages": messages})
        prompt = result.get("prompt")
        if not isinstance(prompt, str) or not prompt:
            raise BenchError("/apply-template returned no prompt")
        return prompt

    def _slot_snapshot(self, event_id: str, phase: str) -> None:
        if not self.slots_endpoint:
            return
        try:
            slots = self.http.get_json("/slots")
            if not isinstance(slots, list):
                raise BenchError("/slots returned a non-list response")
            rows = []
            for item in slots:
                if not isinstance(item, dict):
                    continue
                rows.append({key: item.get(key) for key in (
                    "id", "n_ctx", "is_processing", "n_prompt_tokens",
                    "n_prompt_tokens_processed", "n_prompt_tokens_cache")})
            self.store.append({"type": "slot_snapshot", "event_id": f"slots:{event_id}:{phase}",
                               "phase": phase, "slots": rows, "t": time.time(), "ok": True})
        except Exception as exc:
            self.store.append({"type": "slot_snapshot", "event_id": f"slots:{event_id}:{phase}",
                               "phase": phase, "t": time.time(), "ok": False,
                               "error": f"{type(exc).__name__}: {exc}"[:800]})

    def _snapshot_metadata_for_restore(self, sid: str) -> tuple[dict, int]:
        completed_turns = (len(self.histories[sid]) - 1) // 2
        last_turn = completed_turns - 1
        if last_turn < 0:
            raise BenchError(f"session {sid!r} has no committed turn to restore")
        committed = self.store.success(f"request:{sid}:{last_turn}")
        if not committed:
            raise BenchError(f"session {sid!r} has no committed request event for turn {last_turn}")
        snapshot = committed.get("snapshot")
        if not isinstance(snapshot, dict):
            raise BenchError(f"session {sid!r} turn {last_turn} has no committed slot snapshot")
        expected = {
            "session_id": sid,
            "slot_id": self.session_slots[sid],
            "turn_index": last_turn,
            "identity_sha256": self.store.manifest["identity_sha256"],
        }
        for key, value in expected.items():
            if snapshot.get(key) != value:
                raise BenchError(f"snapshot metadata mismatch for {sid!r}: {key}")
        filename = snapshot.get("filename")
        if not isinstance(filename, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,180}", filename):
            raise BenchError("snapshot filename is invalid")
        if self.snapshot_dir.is_symlink() or not self.snapshot_dir.is_dir():
            raise BenchError("slot snapshot directory is missing or unsafe")
        path = self.snapshot_dir / filename
        if path.is_symlink() or path.resolve().parent != self.snapshot_dir.resolve() or not path.is_file():
            raise BenchError(f"committed slot snapshot is missing or unsafe: {filename}")
        size_bytes = snapshot.get("bytes")
        if not isinstance(size_bytes, int) or size_bytes <= 0 or path.stat().st_size != size_bytes:
            raise BenchError(f"slot snapshot byte-count mismatch for {filename}")
        digest = snapshot.get("sha256")
        if not isinstance(digest, str) or sha256_file(path) != digest:
            raise BenchError(f"slot snapshot SHA-256 mismatch for {filename}")
        return snapshot, last_turn

    def _save_slot_snapshot(self, event_id: str, sid: str, turn_index: int, slot: int,
                            prompt_sha256: str) -> dict:
        """Save a private immutable slot checkpoint before committing its request event."""
        if not self.args.snapshot_resume or sid.startswith("auxiliary-"):
            raise BenchError("slot snapshots are only enabled for pinned session requests")
        if self.snapshot_dir.is_symlink() or not self.snapshot_dir.is_dir():
            raise BenchError("slot snapshot directory is missing or unsafe")
        nonce = sha256_bytes(f"{event_id}:{time.time_ns()}".encode("utf-8"))[:16]
        sid_hash = sha256_bytes(sid.encode("utf-8"))[:12]
        stem = f"slot-{slot}-{sid_hash}-turn-{turn_index}-{nonce}"
        temporary_name = f"{stem}.tmp"
        final_name = f"{stem}.slot"
        temporary_path = self.snapshot_dir / temporary_name
        final_path = self.snapshot_dir / final_name
        try:
            result = self.http.post_json(f"/slots/{slot}?action=save", {"filename": temporary_name})
            timing = result.get("timings") if isinstance(result.get("timings"), dict) else {}
            save_ms = timing.get("save_ms")
            if result.get("id_slot") != slot or result.get("filename") != temporary_name:
                raise BenchError("slot-save response does not match requested slot or filename")
            tokens = result.get("n_saved")
            reported_bytes = result.get("n_written")
            if not isinstance(tokens, int) or tokens <= 0:
                raise BenchError("slot-save response omitted a positive n_saved token count")
            if not isinstance(reported_bytes, int) or reported_bytes <= 0:
                raise BenchError("slot-save response omitted a positive n_written byte count")
            if not isinstance(save_ms, (int, float)) or save_ms < 0:
                raise BenchError("slot-save response omitted a valid timings.save_ms")
            if temporary_path.is_symlink() or not temporary_path.is_file():
                raise BenchError("slot-save endpoint did not create a regular snapshot file")
            actual_bytes = temporary_path.stat().st_size
            if actual_bytes <= 0 or actual_bytes != reported_bytes:
                raise BenchError(f"slot-save byte-count mismatch: server={reported_bytes}, file={actual_bytes}")
            digest = sha256_file(temporary_path)
            os.chmod(temporary_path, 0o600)
            os.replace(temporary_path, final_path)
            os.chmod(final_path, 0o600)
            dir_fd = os.open(self.snapshot_dir, os.O_RDONLY)
            try:
                os.fsync(dir_fd)
            finally:
                os.close(dir_fd)
            return {
                "snapshot_id": nonce, "filename": final_name, "sha256": digest,
                "bytes": actual_bytes, "tokens": tokens, "save_ms": round(float(save_ms), 3),
                "session_id": sid, "slot_id": slot, "turn_index": turn_index,
                "prompt_sha256": prompt_sha256,
                "identity_sha256": self.store.manifest["identity_sha256"], "t": time.time(),
            }
        finally:
            try:
                temporary_path.unlink(missing_ok=True)
            except OSError:
                pass

    def _restore(self, sid: str, user_text: str) -> None:
        """Restore a committed engine snapshot, or explicitly use legacy transcript replay."""
        slot = self.session_slots[sid]
        event_id = f"restore:{sid}:{os.getpid()}:{time.time_ns()}"
        mode = "exact_snapshot" if self.args.snapshot_resume else "transcript_replay"
        snapshot = None
        started_unix = time.time()
        started_mono = time.monotonic()
        try:
            if self.args.snapshot_resume:
                snapshot, last_turn = self._snapshot_metadata_for_restore(sid)
                result = self.http.post_json(
                    f"/slots/{slot}?action=restore", {"filename": snapshot["filename"]})
                timing = result.get("timings") if isinstance(result.get("timings"), dict) else {}
                restore_ms = timing.get("restore_ms")
                if result.get("id_slot") != slot or result.get("filename") != snapshot["filename"]:
                    raise BenchError("slot-restore response does not match requested slot or filename")
                if result.get("n_restored") != snapshot["tokens"] or result.get("n_read") != snapshot["bytes"]:
                    raise BenchError("slot-restore token or byte count differs from committed snapshot metadata")
                if not isinstance(restore_ms, (int, float)) or restore_ms < 0:
                    raise BenchError("slot-restore response omitted a valid timings.restore_ms")
                event = {
                    "type": "restore", "event_id": event_id, "mode": mode, "session_id": sid,
                    "requested_slot": slot, "actual_slot": result["id_slot"],
                    "snapshot_id": snapshot["snapshot_id"], "snapshot_sha256": snapshot["sha256"],
                    "snapshot_bytes": result["n_read"], "restored_tokens": result["n_restored"],
                    "restore_ms": round(float(restore_ms), 3), "source_turn_index": last_turn,
                    "identity_sha256": self.store.manifest["identity_sha256"],
                    "started_unix": started_unix, "completed_unix": time.time(),
                    "elapsed_ms": round((time.monotonic() - started_mono) * 1000, 3),
                    "t": time.time(), "ok": True,
                }
            else:
                history = self.histories[sid] + [{"role": "user", "content": user_text}]
                prompt = self.render(history)
                body = {"prompt": prompt, "n_predict": 0, "temperature": 0, "seed": self.args.seed,
                        "id_slot": slot, "cache_prompt": False, "stream": False, "return_tokens": True}
                result = self.http.post_json("/completion", body)
                timing = result.get("timings") if isinstance(result.get("timings"), dict) else {}
                event = {
                    "type": "restore", "event_id": event_id, "mode": mode, "degraded": True,
                    "session_id": sid, "requested_slot": slot, "actual_slot": result.get("id_slot"),
                    "identity_sha256": self.store.manifest["identity_sha256"],
                    "prompt_n": timing.get("prompt_n"), "cache_n": timing.get("cache_n", 0),
                    "prompt_chars": len(prompt), "prompt_sha256": sha256_bytes(prompt.encode("utf-8")),
                    "started_unix": started_unix, "completed_unix": time.time(),
                    "elapsed_ms": round((time.monotonic() - started_mono) * 1000, 3),
                    "t": time.time(), "ok": True,
                }
            if event["actual_slot"] != slot:
                raise BenchError(f"restore for {sid} landed in slot {event['actual_slot']}, expected slot {slot}")
            self.store.append(event)
            self.restore_done.add(sid)
        except Exception as exc:
            self.store.append({
                "type": "restore", "event_id": event_id, "mode": mode, "session_id": sid,
                "requested_slot": slot, "snapshot_id": snapshot.get("snapshot_id") if snapshot else None,
                "identity_sha256": self.store.manifest["identity_sha256"],
                "started_unix": started_unix, "completed_unix": time.time(),
                "elapsed_ms": round((time.monotonic() - started_mono) * 1000, 3),
                "t": time.time(), "ok": False, "error": f"{type(exc).__name__}: {exc}"[:1200],
            })
            raise

    def _request(self, event_id: str, sid: str, turn_index: int, user_text: str,
                 slot: int, kind: str = "session", batch_id: str | None = None) -> dict:
        try:
            messages = self.histories[sid] + [{"role": "user", "content": user_text}]
            prompt = self.render(messages)
            started = time.time()
            self._slot_snapshot(event_id, "before")
            result = self.http.stream_completion({
                "prompt": prompt, "n_predict": self.args.max_tokens, "temperature": 0.0,
                "top_k": 1, "seed": self.args.seed, "ignore_eos": True,
                "id_slot": slot, "cache_prompt": not self.args.no_prompt_cache,
                "return_tokens": True, "return_progress": True, "timings_per_token": True,
                "stream": True,
            })
            actual_slot = result["actual_slot"]
            if not isinstance(actual_slot, int):
                raise BenchError("completion response omitted id_slot; cannot verify slot affinity")
            if slot >= 0 and actual_slot != slot:
                raise BenchError(f"server assigned {sid} to slot {actual_slot}, expected slot {slot}")
            timing = result["timings"]
            predicted_n = timing.get("predicted_n")
            if not isinstance(predicted_n, int):
                predicted_n = len(result["token_ids"]) or None
            event = {
                "type": "request", "event_id": event_id, "kind": kind, "session_id": sid,
                "turn_index": turn_index, "batch_id": batch_id, "requested_slot": slot, "actual_slot": actual_slot,
                "prompt_sha256": sha256_bytes(prompt.encode("utf-8")), "prompt_chars": len(prompt),
                "cache_prompt": not self.args.no_prompt_cache,
                "cache_n": timing.get("cache_n"), "prompt_n": timing.get("prompt_n"),
                "prompt_ms": timing.get("prompt_ms"), "predicted_n": predicted_n,
                "predicted_ms": timing.get("predicted_ms"), "prompt_tps": timing.get("prompt_per_second"),
                "decode_tps": timing.get("predicted_per_second"), "ttft_ms": result["ttft_ms"],
                "wall_ms": result["wall_ms"], "token_ids": result["token_ids"],
                "token_ids_available": bool(result["token_ids"]), "content": result["content"],
                "prompt_progress": result["prompt_progress"], "t": started, "ok": True,
                "inference_start_mono": result["started_mono"],
                "inference_end_mono": result["ended_mono"],
            }
            if self.args.snapshot_resume and kind == "session":
                event["snapshot"] = self._save_slot_snapshot(
                    event_id, sid, turn_index, slot, event["prompt_sha256"])
        except Exception as exc:
            self.store.append({"type": "request", "event_id": event_id, "kind": kind, "session_id": sid,
                               "turn_index": turn_index, "batch_id": batch_id, "requested_slot": slot,
                               "t": time.time(), "ok": False, "error": f"{type(exc).__name__}: {exc}"[:1200]})
            raise
        self.store.append(event)
        if kind == "session":
            with self.slice_lock:
                self.newly_completed_requests += 1
        self._slot_snapshot(event_id, "after")
        self.histories[sid].extend([
            {"role": "user", "content": user_text},
            {"role": "assistant", "content": result["content"]},
        ])
        return event

    def _run_auxiliary(self, index: int, user_text: str) -> dict:
        sid = f"auxiliary-{index}"
        event_id = f"aux:{index}"
        existing = self.store.success(event_id)
        if existing:
            return existing
        try:
            messages = [{"role": "system", "content": self.system}, {"role": "user", "content": user_text}]
            # -1 asks the server to choose an idle slot; record the actual slot to expose displacement/eviction.
            prompt = self.render(messages)
            self._slot_snapshot(event_id, "before")
            result = self.http.stream_completion({
                "prompt": prompt, "n_predict": min(16, self.args.max_tokens), "temperature": 0.0,
                "top_k": 1, "seed": self.args.seed, "ignore_eos": True,
                "id_slot": -1, "cache_prompt": not self.args.no_prompt_cache,
                "return_tokens": True, "return_progress": True, "timings_per_token": True, "stream": True,
            })
            if not isinstance(result["actual_slot"], int):
                raise BenchError("auxiliary request omitted actual id_slot")
            timing = result["timings"]
            event = {
                "type": "request", "event_id": event_id, "kind": "auxiliary", "session_id": sid,
                "turn_index": index, "requested_slot": -1, "actual_slot": result["actual_slot"],
                "prompt_sha256": sha256_bytes(prompt.encode("utf-8")), "prompt_chars": len(prompt),
                "cache_prompt": not self.args.no_prompt_cache, "cache_n": timing.get("cache_n"),
                "prompt_n": timing.get("prompt_n"), "prompt_ms": timing.get("prompt_ms"),
                "predicted_n": timing.get("predicted_n", len(result["token_ids"]) or None),
                "predicted_ms": timing.get("predicted_ms"), "prompt_tps": timing.get("prompt_per_second"),
                "decode_tps": timing.get("predicted_per_second"), "ttft_ms": result["ttft_ms"],
                "wall_ms": result["wall_ms"], "token_ids": result["token_ids"],
                "token_ids_available": bool(result["token_ids"]), "content": result["content"],
                "prompt_progress": result["prompt_progress"], "t": time.time(), "ok": True,
            }
        except Exception as exc:
            self.store.append({"type": "request", "event_id": event_id, "kind": "auxiliary", "session_id": sid,
                               "turn_index": index, "requested_slot": -1, "t": time.time(), "ok": False,
                               "error": f"{type(exc).__name__}: {exc}"[:1200]})
            raise
        self.store.append(event)
        self._slot_snapshot(event_id, "after")
        return event

    def _slice_limit_reached(self) -> bool:
        limit = self.args.max_new_requests
        if limit is not None and self.newly_completed_requests >= limit:
            self.slice_paused = True
            return True
        return False

    def run_solo(self) -> None:
        if self.args.slots != 1:
            raise BenchError("scenario=solo requires --slots 1")
        for session in self.sessions:
            sid = session["id"]
            for turn_index, user_text in enumerate(session["turns"]):
                event_id = f"request:{sid}:{turn_index}"
                if self.store.success(event_id):
                    continue
                if self.args.resume and sid not in self.restore_done and len(self.histories[sid]) > 1:
                    self._restore(sid, user_text)
                self._request(event_id, sid, turn_index, user_text, 0)
                if self._slice_limit_reached():
                    return

    def run_switch(self) -> None:
        max_turns = max(len(s["turns"]) for s in self.sessions)
        aux_index = 0
        for turn_index in range(max_turns):
            for session in self.sessions:
                sid = session["id"]
                if turn_index >= len(session["turns"]):
                    continue
                event_id = f"request:{sid}:{turn_index}"
                if self.store.success(event_id):
                    continue
                if self.args.resume and sid not in self.restore_done and len(self.histories[sid]) > 1:
                    self._restore(sid, session["turns"][turn_index])
                self._request(event_id, sid, turn_index, session["turns"][turn_index], self.session_slots[sid])
                if self._slice_limit_reached():
                    return
            if turn_index + 1 < max_turns and self.workload.get("auxiliary") and self.args.aux_every > 0:
                if (turn_index + 1) % self.args.aux_every == 0:
                    aux = self.workload["auxiliary"][aux_index % len(self.workload["auxiliary"])]
                    self._run_auxiliary(aux_index, aux)
                    aux_index += 1

    def run_concurrent(self) -> None:
        max_turns = max(len(s["turns"]) for s in self.sessions)
        aux_index = 0
        for turn_index in range(max_turns):
            cohort = [session for session in self.sessions if turn_index < len(session["turns"])]
            pending = []
            for session in cohort:
                sid = session["id"]
                event_id = f"request:{sid}:{turn_index}"
                if self.store.success(event_id):
                    continue
                if self.args.resume and sid not in self.restore_done and len(self.histories[sid]) > 1:
                    self._restore(sid, session["turns"][turn_index])
                pending.append((session, sid, event_id, session["turns"][turn_index], self.session_slots[sid]))
            if pending:
                barrier = threading.Barrier(len(pending))
                def worker(item):
                    session, sid, event_id, user_text, slot = item
                    barrier.wait(timeout=30)
                    return self._request(event_id, sid, turn_index, user_text, slot, batch_id=f"batch:{turn_index}")
                group_start = time.monotonic()
                with concurrent.futures.ThreadPoolExecutor(max_workers=len(pending)) as pool:
                    futures = [pool.submit(worker, item) for item in pending]
                    results = []
                    for future in concurrent.futures.as_completed(futures):
                        results.append(future.result())
                group_end = time.monotonic()
                token_count = sum(int(e.get("predicted_n") or len(e.get("token_ids") or [])) for e in results)
                starts = [e.get("inference_start_mono") for e in results
                          if isinstance(e.get("inference_start_mono"), (int, float))]
                ends = [e.get("inference_end_mono") for e in results
                        if isinstance(e.get("inference_end_mono"), (int, float))]
                if len(starts) == len(results) and len(ends) == len(results):
                    span = max(1e-9, max(ends) - min(starts))
                else:
                    span = max(1e-9, group_end - group_start)
                # A resumed partial turn or an uneven final turn is not a concurrent batch.
                if len(cohort) == len(self.sessions) and len(results) == len(self.sessions):
                    batch_event = {
                        "type": "batch", "event_id": f"batch:{turn_index}", "turn_index": turn_index,
                        "sessions": [e["session_id"] for e in results], "generated_tokens": token_count,
                        "wall_s": round(span, 6), "aggregate_tps": round(token_count / span, 3),
                        "t": time.time(), "ok": True,
                    }
                    self.store.append(batch_event)
            # Concurrent slices stop only after a whole cohort and its batch event
            # have committed; a two-request batch may exceed the budget by one.
            if self._slice_limit_reached():
                return
            if (turn_index + 1 < max_turns and self.workload.get("auxiliary") and self.args.aux_every > 0
                    and (turn_index + 1) % self.args.aux_every == 0):
                aux = self.workload["auxiliary"][aux_index % len(self.workload["auxiliary"])]
                self._run_auxiliary(aux_index, aux)
                aux_index += 1

    def run(self) -> dict:
        if self.args.scenario == "solo":
            self.run_solo()
        elif self.args.scenario == "switch":
            self.run_switch()
        else:
            self.run_concurrent()
        return self.summarize()

    def _slot_context_capacity(self) -> dict:
        capacity = {}
        for event in self.store.events:
            if event.get("type") != "slot_snapshot" or not event.get("ok"):
                continue
            for slot in event.get("slots", []):
                if isinstance(slot.get("id"), int) and isinstance(slot.get("n_ctx"), int):
                    capacity[str(slot["id"])] = slot["n_ctx"]
        return capacity

    def _slot_metric_high_water(self, field: str) -> dict:
        high = {}
        for event in self.store.events:
            if event.get("type") != "slot_snapshot" or not event.get("ok"):
                continue
            for slot in event.get("slots", []):
                sid = slot.get("id")
                value = slot.get(field)
                if isinstance(sid, int) and isinstance(value, int):
                    high[str(sid)] = max(high.get(str(sid), 0), value)
        return high

    def summarize(self) -> dict:
        latest_requests = {}
        for event in self.store.events:
            if event.get("type") == "request":
                latest_requests[event["event_id"]] = event
        requests = [e for e in latest_requests.values() if e.get("ok")]
        session_requests = [e for e in requests if e.get("kind") != "auxiliary"]
        cache_values = [e["cache_n"] for e in session_requests if isinstance(e.get("cache_n"), int)]
        prompt_values = [e["prompt_n"] for e in session_requests if isinstance(e.get("prompt_n"), int)]
        ttft = [e["ttft_ms"] for e in session_requests if isinstance(e.get("ttft_ms"), (int, float))]
        switch_ttft = [e["ttft_ms"] for e in session_requests if e.get("turn_index", 0) > 0
                       and isinstance(e.get("ttft_ms"), (int, float))]
        generated = sum(int(e.get("predicted_n") or len(e.get("token_ids") or [])) for e in session_requests)
        per_session = {}
        semantic_checks = []
        for session in self.sessions:
            sid = session["id"]
            rows = [e for e in session_requests if e.get("session_id") == sid]
            for check in session.get("checks", []):
                event = next((e for e in rows if e.get("turn_index") == check["after_turn"]), None)
                content = (event or {}).get("content", "")
                folded = content.casefold()
                contains = check.get("contains", [])
                not_contains = check.get("not_contains", [])
                semantic_checks.append({
                    "session_id": sid, "after_turn": check["after_turn"],
                    "contains": contains, "not_contains": not_contains,
                    "matched": bool(event and all(v.casefold() in folded for v in contains)
                                    and all(v.casefold() not in folded for v in not_contains)),
                    "observed_content": content,
                })
            session_tokens = sum(int(e.get("predicted_n") or len(e.get("token_ids") or [])) for e in rows)
            session_decode_ms = sum(float(e.get("predicted_ms") or 0) for e in rows)
            per_session[sid] = {
                "completed_turns": len(rows), "generated_tokens": session_tokens,
                "decode_tps": round(session_tokens / (session_decode_ms / 1000), 3) if session_decode_ms > 0 else None,
                "median_ttft_ms": round(median([e["ttft_ms"] for e in rows if isinstance(e.get("ttft_ms"), (int, float))]), 3)
                    if any(isinstance(e.get("ttft_ms"), (int, float)) for e in rows) else None,
                "reused_prompt_tokens": sum(int(e.get("cache_n") or 0) for e in rows),
                "processed_prompt_tokens": sum(int(e.get("prompt_n") or 0) for e in rows),
            }
        latest_batches = {}
        for event in self.store.events:
            if event.get("type") == "batch":
                latest_batches[event["event_id"]] = event
        batches = [e for e in latest_batches.values() if e.get("ok")]
        complete = all(
            self.store.success(f"request:{session['id']}:{index}")
            for session in self.sessions for index in range(len(session["turns"]))
        )
        preload_events = [e for e in self.store.events if e.get("type") == "preload"
                          and e.get("kind") == "server_model"]
        restore_events = [e for e in self.store.events if e.get("type") == "restore"]
        return {
            "protocol": PROTOCOL, "scenario": self.args.scenario, "slots": self.args.slots,
            "requests_completed": len(session_requests), "auxiliary_requests_completed": sum(1 for e in requests if e.get("kind") == "auxiliary"),
            "requests_failed": sum(1 for e in latest_requests.values() if not e.get("ok")),
            "request_attempt_failures": sum(1 for e in self.store.events
                                             if e.get("type") == "request" and not e.get("ok")),
            "generated_tokens": generated, "reused_prompt_tokens": sum(cache_values),
            "processed_prompt_tokens": sum(prompt_values),
            "cache_metric_coverage": f"{len(cache_values)}/{len(session_requests)}",
            "token_id_coverage": f"{sum(1 for e in session_requests if e.get('token_ids_available'))}/{len(session_requests)}",
            "median_ttft_ms": round(median(ttft), 3) if ttft else None,
            "median_switch_ttft_ms": round(median(switch_ttft), 3) if switch_ttft else None,
            "sessions": per_session,
            "semantic_checks": semantic_checks,
            "semantic_checks_pass": (all(item["matched"] for item in semantic_checks) if semantic_checks else None),
            "concurrent_batches": batches,
            "concurrent_batch_coverage": (
                f"{len(batches)}/{sum(1 for i in range(max(len(s['turns']) for s in self.sessions)) if all(i < len(s['turns']) for s in self.sessions))}"
                if self.args.scenario == "concurrent" else None
            ),
            "slot_inspection_endpoint": self.slots_endpoint,
            "slot_context_capacity": self._slot_context_capacity(),
            "slot_prompt_token_high_water": self._slot_metric_high_water("n_prompt_tokens"),
            "slot_prompt_processed_high_water": self._slot_metric_high_water("n_prompt_tokens_processed"),
            "slot_prompt_cache_high_water": self._slot_metric_high_water("n_prompt_tokens_cache"),
            "snapshot_resume_mode": ("exact_snapshot" if self.args.snapshot_resume else "transcript_replay_fallback"),
            "run_id": self.store.run_id,
            "performance_accounting": _inference_accounting(session_requests, batches),
            "slot_snapshot_accounting": {
                "committed_snapshots": sum(1 for e in session_requests if isinstance(e.get("snapshot"), dict)),
                "bytes_written": sum(int(e["snapshot"].get("bytes") or 0) for e in session_requests
                                     if isinstance(e.get("snapshot"), dict)),
                "tokens_saved": sum(int(e["snapshot"].get("tokens") or 0) for e in session_requests
                                    if isinstance(e.get("snapshot"), dict)),
                "save_time_ms": round(sum(float(e["snapshot"].get("save_ms") or 0) for e in session_requests
                                           if isinstance(e.get("snapshot"), dict)), 3),
                "restore_attempts": sum(1 for e in self.store.events if e.get("type") == "restore"),
                "restore_successes": sum(1 for e in self.store.events
                                         if e.get("type") == "restore" and e.get("ok")),
                "restore_failures": sum(1 for e in self.store.events
                                        if e.get("type") == "restore" and not e.get("ok")),
                "restore_bytes_read": sum(int(e.get("snapshot_bytes") or 0) for e in self.store.events
                                          if e.get("type") == "restore" and e.get("ok")
                                          and e.get("mode") == "exact_snapshot"),
                "restore_tokens": sum(int(e.get("restored_tokens") or 0) for e in self.store.events
                                      if e.get("type") == "restore" and e.get("ok")
                                      and e.get("mode") == "exact_snapshot"),
                "restore_time_ms": round(sum(float(e.get("restore_ms") or 0) for e in self.store.events
                                              if e.get("type") == "restore" and e.get("ok")
                                              and e.get("mode") == "exact_snapshot"), 3),
            },
            "slice": {
                "max_new_requests": self.args.max_new_requests,
                "newly_completed_requests": self.newly_completed_requests,
                "paused": bool(self.slice_paused and not complete),
            },
            "preload_accounting": _preload_accounting(
                self.store.events, deduplicated_event_records=0),
            "inference_metric_note": (
                "Snapshot save/restore maintenance is excluded from request timing and concurrent-batch throughput."
            ),
            "elapsed_s": round(time.monotonic() - self.started, 3),
            "complete": complete,
        }


def parse_args(argv=None) -> argparse.Namespace:
    if argv is None:
        argv = sys.argv[1:]
    argv = list(argv)
    command = argv.pop(0) if argv and argv[0] in ("run", "compare", "report") else "run"
    if command == "report":
        parser = argparse.ArgumentParser(description="Pool and deduplicate imported session benchmark ledgers")
        parser.add_argument("--run", action="append", required=True, dest="run_dirs",
                            help="run directory containing manifest.json, events.jsonl and summary.json (repeatable)")
        parser.add_argument("--out", required=True, help="directory for report.json and report.md")
        return argparse.Namespace(command="report", **vars(parser.parse_args(argv)))
    if command == "compare":
        parser = argparse.ArgumentParser(description="Compare a solo A/B/A series with a two-slot session run")
        parser.add_argument("--a1", required=True, help="first solo reference run (scenario=solo, slots=1)")
        parser.add_argument("--b", required=True, help="two-slot candidate run (scenario=switch or concurrent)")
        parser.add_argument("--a2", required=True, help="second solo reference run (scenario=solo, slots=1)")
        parser.add_argument("--out", help="write comparison.json here (default: candidate run directory)")
        return argparse.Namespace(command="compare", **vars(parser.parse_args(argv)))
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--model", required=True, help="GGUF model served throughout the run")
    p.add_argument("--server", default=os.environ.get("OC_LLAMA_SERVER") or
                   str(Path(os.environ.get("OC_LLAMA", "~/mx-llama.cpp")).expanduser() / "build" / "bin" / "llama-server"))
    p.add_argument("--workload", default=str(Path(__file__).resolve().parents[1] / "qa" / "session_workload.json"))
    p.add_argument("--out", required=True, help="new run directory; use the same directory with --resume")
    p.add_argument("--scenario", choices=["solo", "switch", "concurrent"], default="switch")
    p.add_argument("--slots", type=int, choices=[1, 2], default=2)
    p.add_argument("--ctx", type=int, default=8192)
    p.add_argument("--ngl", type=int, default=99)
    p.add_argument("--max-tokens", type=int, default=48)
    p.add_argument("--cache-reuse", type=int, default=None, help="engine prompt-cache reuse threshold; only if supported")
    p.add_argument("--cache-ram-mib", type=int, default=0,
                   help="shared cross-slot RAM prompt-cache budget in MiB (0/off by default)")
    p.add_argument("--kv-unified", choices=["auto", "on", "off"], default="auto")
    p.add_argument("--cache-type-k", default="f16", help="KV key-cache type (default: f16)")
    p.add_argument("--cache-type-v", default="f16", help="KV value-cache type (default: f16)")
    p.add_argument("--cache-idle-slots", choices=["auto", "on", "off"], default="off",
                   help="shared idle-slot snapshots (off by default; opt in only for isolation stress tests)")
    p.add_argument("--no-prompt-cache", action="store_true", help="disable request-level and launch-time prompt caching")
    p.add_argument("--aux-every", type=int, default=0,
                   help="insert an unrelated unpinned request every N rounds (0/off by default)")
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--load-timeout", type=float, default=600)
    p.add_argument("--request-timeout", type=float, default=600)
    p.add_argument("--server-arg", action="append", default=[], metavar="ARG", help="extra literal server arg; reserved flags are rejected")
    p.add_argument("--resume", action="store_true", help="resume only when every run identity field matches")
    p.add_argument("--snapshot-resume", action="store_true",
                   help="save per-turn engine slot snapshots and restore exact KV state on --resume; requires --slot-save-path")
    p.add_argument("--max-new-requests", type=int, default=None,
                   help="cleanly pause after this many newly committed session requests; concurrent runs stop at batch boundaries")
    p.add_argument("--require-semantic-checks", action="store_true",
                   help="require semantic assertions for each session and fail if any assertion does not match")
    a = p.parse_args(argv)
    a.command = "run"
    if (a.scenario == "solo" and a.slots != 1) or (a.scenario != "solo" and a.slots != 2):
        p.error("--scenario solo requires --slots 1; switch and concurrent require --slots 2")
    if a.ctx <= 0 or a.max_tokens <= 0 or a.load_timeout <= 0 or a.request_timeout <= 0:
        p.error("--ctx, --max-tokens, --load-timeout and --request-timeout must be positive")
    if a.aux_every < 0 or (a.cache_reuse is not None and a.cache_reuse < 0):
        p.error("--aux-every and --cache-reuse cannot be negative")
    if a.no_prompt_cache and a.cache_reuse is not None:
        p.error("--cache-reuse requires prompt caching; do not combine it with --no-prompt-cache")
    if a.cache_ram_mib is not None and a.cache_ram_mib < -1:
        p.error("--cache-ram-mib must be -1 (unlimited), 0 (off), or positive")
    if a.max_new_requests is not None and a.max_new_requests <= 0:
        p.error("--max-new-requests must be positive")
    return a




def estimate_slot_kv_capacity(model: Path, slot_context_capacity: dict, cache_type_k: str,
                              cache_type_v: str) -> dict:
    """Estimate full logical KV payload capacity from GGUF shape and server slot limits.

    This is not a runtime VRAM sample. It is the architecture-derived full-capacity
    payload, before backend alignment, allocation overhead, or CPU/GPU placement.
    """
    result = {
        "status": "unavailable", "method": "scripts/vram_budget.py::kv_cache_bytes",
        "cache_type_k": cache_type_k, "cache_type_v": cache_type_v,
        "bytes_per_slot_capacity": {}, "total_bytes": None,
        "note": ("Full logical KV payload capacity from GGUF architecture metadata and /slots n_ctx; "
                 "not measured resident allocation. Actual GPU bytes depend on KV placement, layer offload, "
                 "unified-pool behavior, alignment and backend overhead."),
    }
    if not slot_context_capacity:
        result["reason"] = "server did not provide per-slot n_ctx values"
        return result
    try:
        import vram_budget
        shape = vram_budget.read_gguf_shape(str(model))
        per_token = vram_budget.kv_cache_bytes(shape, 1, cache_type_k, cache_type_v)
        if per_token is None:
            result["reason"] = "GGUF is missing one or more KV shape fields"
            return result
        by_slot = {}
        for slot_id, ctx in slot_context_capacity.items():
            value = vram_budget.kv_cache_bytes(shape, int(ctx), cache_type_k, cache_type_v)
            if value is None:
                result["reason"] = f"could not estimate slot {slot_id}"
                return result
            by_slot[str(slot_id)] = int(value)
        result.update({
            "status": "estimated", "model_shape": {
                "architecture": shape.get("arch"), "layers": shape.get("n_layers"),
                "kv_heads": shape.get("n_kv_head"), "head_dim_k": shape.get("head_dim_k"),
                "head_dim_v": shape.get("head_dim_v"),
            },
            "bytes_per_token_all_layers": int(per_token),
            "bytes_per_slot_capacity": by_slot,
            "total_bytes": sum(by_slot.values()),
        })
    except (ImportError, ModuleNotFoundError, KeyError, OSError, ValueError, SystemExit) as exc:
        result["reason"] = f"KV capacity estimate unavailable: {type(exc).__name__}: {exc}"[:800]
    except Exception as exc:
        result["reason"] = f"unexpected KV capacity estimate error: {type(exc).__name__}: {exc}"[:800]
    return result



def _manifest_run_id(manifest: dict) -> str:
    if isinstance(manifest.get("run_id"), str) and manifest["run_id"]:
        return manifest["run_id"]
    return sha256_bytes(canonical_json({
        "identity_sha256": manifest.get("identity_sha256"),
        "created_unix": manifest.get("created_unix"),
    }))


def _load_ledger(directory: str) -> tuple[dict, dict, list[dict], Path, dict | None]:
    root = Path(directory).expanduser().resolve()
    manifest = read_json(root / "manifest.json")
    summary = read_json(root / "summary.json")
    if manifest.get("protocol") != PROTOCOL or summary.get("protocol") != PROTOCOL:
        raise BenchError(f"{root} is not a {PROTOCOL} run")
    manifest_identity = manifest.get("identity")
    manifest_identity_sha = manifest.get("identity_sha256")
    if (not isinstance(manifest_identity, dict) or not isinstance(manifest_identity_sha, str)
            or sha256_bytes(canonical_json(manifest_identity)) != manifest_identity_sha):
        raise BenchError(f"{root} manifest identity hash mismatch")
    events_path = root / "events.jsonl"
    try:
        lines = events_path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        raise BenchError(f"cannot read {events_path}: {exc}") from exc
    events = []
    for number, line in enumerate(lines, 1):
        try:
            event = json.loads(line)
        except json.JSONDecodeError as exc:
            raise BenchError(f"malformed {events_path} line {number}") from exc
        if not isinstance(event, dict) or not isinstance(event.get("event_id"), str) or not event["event_id"]:
            raise BenchError(f"invalid event record in {events_path} line {number}")
        events.append(event)
    controller = None
    controller_path = root / "slice-controller.json"
    if controller_path.is_file():
        try:
            controller = read_json(controller_path)
        except BenchError:
            controller = None
    return manifest, summary, events, root, controller


def _aggregate_ledgers(ledgers: list[tuple[dict, dict, list[dict], Path, dict | None]]) -> dict:
    if not ledgers:
        raise BenchError("report requires at least one run ledger")
    identity_sha = ledgers[0][0].get("identity_sha256")
    if not identity_sha or any(item[0].get("identity_sha256") != identity_sha for item in ledgers):
        raise BenchError("cannot pool ledgers with different benchmark identities; aggregate one configuration at a time")

    unique_events: dict[tuple, dict] = {}
    duplicate_records = 0
    duplicate_request_keys: set[tuple[str, str]] = set()
    duplicate_preload_ids: set[tuple[str, str]] = set()
    duplicate_restore_ids: set[tuple[str, str]] = set()
    run_info: dict[str, dict] = {}
    for manifest, summary, rows, root, controller in ledgers:
        run_id = _manifest_run_id(manifest)
        prior_run = run_info.get(run_id)
        if prior_run and prior_run["identity_sha256"] != identity_sha:
            raise BenchError(f"run ID {run_id} was reused with a different identity")
        if prior_run is None:
            run_info[run_id] = {
                "identity_sha256": identity_sha,
                "summary": summary,
                "root": root,
                "controller": controller,
                "manifest": manifest,
            }
        else:
            prior_summary = prior_run["summary"]
            if (bool(summary.get("complete")) and not bool(prior_summary.get("complete"))) or (
                int(summary.get("requests_completed") or 0) > int(prior_summary.get("requests_completed") or 0)
            ):
                prior_run["summary"] = summary
                prior_run["root"] = root
                prior_run["controller"] = controller
        for raw in rows:
            event = dict(raw)
            if event.get("run_id") not in (None, run_id):
                raise BenchError(f"event {event['event_id']!r} carries a run ID that disagrees with its manifest")
            event["run_id"] = run_id
            event_type = event.get("type", "unknown")
            event_id = event["event_id"]
            if event_type == "request":
                attempt = event.get("attempt", 1)
                key = (run_id, event_type, event_id, attempt)
            elif event_type in ("preload", "restore"):
                key = (run_id, event_type, event_id)
            else:
                key = (run_id, event_type, event_id, event.get("attempt", 1))
            prior = unique_events.get(key)
            if prior is not None:
                if canonical_json(prior) != canonical_json(event):
                    raise BenchError(
                        f"conflicting duplicate event {event_type}:{event_id} in imported ledgers"
                    )
                duplicate_records += 1
                if event_type == "request":
                    if event.get("ok") and event.get("kind") != "auxiliary":
                        duplicate_request_keys.add((run_id, event_id))
                elif event_type == "preload":
                    duplicate_preload_ids.add((run_id, event_id))
                elif event_type == "restore":
                    duplicate_restore_ids.add((run_id, event_id))
                continue
            unique_events[key] = event

    events = list(unique_events.values())
    latest = _latest_request_events(events)
    scored = [e for e in latest if e.get("ok") and e.get("kind") != "auxiliary"]
    auxiliary = [e for e in latest if e.get("ok") and e.get("kind") == "auxiliary"]
    failed_attempts = [e for e in events if e.get("type") == "request" and not e.get("ok")]
    batches = [e for e in events if e.get("type") == "batch" and e.get("ok")]
    inference = _inference_accounting(scored, batches)
    preload = _preload_accounting(events, deduplicated_event_records=duplicate_records)
    complete = all(bool(info["summary"].get("complete")) for info in run_info.values())
    controllers = [info["controller"] for info in run_info.values() if info.get("controller")]
    retry_budget = None
    if controllers:
        retry_budget = {
            "controller_count": len(controllers),
            "all_controllers_complete": all(bool(item.get("complete")) for item in controllers),
            "within_retry_budget": all(
                isinstance(item.get("max_attempts"), int)
                and len(item.get("invocations", [])) <= item.get("max_attempts")
                for item in controllers
            ),
            "max_attempts": [item.get("max_attempts") for item in controllers],
        }
    first_summary = ledgers[0][1]
    return {
        "schema": "omnicortex-session-bench-report/1",
        "identity_sha256": identity_sha,
        "scenario": first_summary.get("scenario"),
        "slots": first_summary.get("slots"),
        "run_count": len(run_info),
        "complete": complete,
        "snapshot_resume_modes": sorted({
            str(info["summary"].get("snapshot_resume_mode", "unknown")) for info in run_info.values()
        }),
        "request_accounting": {
            "unique_scored_requests": len(scored),
            "unique_auxiliary_requests": len(auxiliary),
            "unique_request_attempt_failures": len(failed_attempts),
            "duplicate_scored_request_ids": len(duplicate_request_keys),
        },
        "performance_accounting": inference,
        "preload_and_resume_accounting": {
            **preload,
            "duplicate_preload_event_ids": len(duplicate_preload_ids),
            "duplicate_snapshot_restore_event_ids": len(duplicate_restore_ids),
            "server_model_preload_time_ms": preload["server_model_preload_time_ms"],
            "snapshot_restore_wall_time_ms": preload["snapshot_restore_elapsed_time_ms"],
            "retry_budget": retry_budget,
            "complete_within_retry_budget": (
                bool(retry_budget["all_controllers_complete"] and retry_budget["within_retry_budget"])
                if retry_budget else None
            ),
        },
        "deduplication": {
            "input_ledger_count": len(ledgers),
            "unique_run_count": len(run_info),
            "unique_event_records": len(events),
            "duplicate_event_records_ignored": duplicate_records,
        },
        "note": "Preload and snapshot-restore overhead is excluded from pooled inference throughput and request timing.",
    }


def _report_markdown(report: dict) -> str:
    inference = report.get("performance_accounting") or {}
    decode = inference.get("decode_rate") or {}
    prompt = inference.get("prompt_rate") or {}
    timing = inference.get("request_timing_means") or {}
    batches = inference.get("concurrent_batches") or {}
    preload = report.get("preload_and_resume_accounting") or {}
    request = report.get("request_accounting") or {}
    lines = [
        "# Aggregated session benchmark report", "",
        f"- **Status:** {'complete' if report.get('complete') else 'incomplete'}",
        f"- **Scenario:** {report.get('scenario')} ({report.get('slots')} slots)",
        f"- **Independent runs:** {report.get('run_count')}",
        f"- **Unique scored requests:** {request.get('unique_scored_requests')}",
        "", "## Pooled inference metrics", "",
        "| Metric | Value |", "|---|---:|",
        f"| Generated tokens | {inference.get('generated_tokens')} |",
        f"| Pooled per-request decode rate | {decode.get('pooled_tokens_per_second')} tokens/s |",
        f"| Pooled per-request prompt rate | {prompt.get('pooled_tokens_per_second')} tokens/s |",
        f"| Mean TTFT | {timing.get('mean_ttft_ms')} ms ({timing.get('ttft_sample_count')} samples) |",
        f"| Median TTFT | {timing.get('median_ttft_ms')} ms |",
        f"| Complete concurrent batches | {batches.get('complete_batch_count')} |",
        f"| Pooled concurrent aggregate throughput | {batches.get('pooled_aggregate_tokens_per_second')} tokens/s |",
        "", "## Preload and resume accounting", "",
        "| Metric | Value |", "|---|---:|",
        f"| Server/model preload attempts | {preload.get('server_model_preload_attempts')} |",
        f"| Successful / failed starts | {preload.get('server_model_preload_successes')} / {preload.get('server_model_preload_failures')} |",
        f"| Total server/model preload time | {preload.get('server_model_preload_time_ms')} ms |",
        f"| Restore attempts (all modes) | {preload.get('snapshot_restore_attempts')} |",
        f"| Successful / failed restores (all modes) | {preload.get('snapshot_restore_successes')} / {preload.get('snapshot_restore_failures')} |",
        f"| Exact snapshot restores: attempts / successes / failures | {preload.get('exact_snapshot_restore_attempts')} / {preload.get('exact_snapshot_restore_successes')} / {preload.get('exact_snapshot_restore_failures')} |",
        f"| Saved bytes / tokens | {preload.get('snapshot_bytes_saved')} / {preload.get('snapshot_tokens_saved')} |",
        f"| Restored bytes / tokens | {preload.get('snapshot_bytes_restored')} / {preload.get('snapshot_tokens_restored')} |",
        f"| Token-weighted mean restore wall time | {preload.get('weighted_mean_snapshot_restore_elapsed_ms_by_tokens')} ms |",
        f"| Unweighted mean restore wall time | {preload.get('unweighted_mean_snapshot_restore_elapsed_ms')} ms |",
        f"| Resume invocations | {preload.get('resume_invocations')} |",
        f"| Completed within CI retry budget | {preload.get('complete_within_retry_budget')} |",
        f"| Duplicate event records ignored | {report.get('deduplication', {}).get('duplicate_event_records_ignored')} |",
        "", inference.get("rate_interpretation", ""), "", preload.get("note", ""), "",
    ]
    return "\n".join(lines)


def aggregate_runs(run_dirs: list[str], out_dir: str) -> dict:
    ledgers = [_load_ledger(directory) for directory in run_dirs]
    report = _aggregate_ledgers(ledgers)
    target = Path(out_dir).expanduser().resolve()
    target.mkdir(parents=True, exist_ok=True)
    ResultStore._write_json(target / "report.json", report)
    markdown_path = target / "report.md"
    markdown_path.write_text(_report_markdown(report), encoding="utf-8")
    os.chmod(markdown_path, 0o600)
    print(json.dumps(report, indent=2))
    return report


def _load_run(directory: str) -> tuple[dict, dict, dict[str, dict]]:
    manifest, summary, events, root, _ = _load_ledger(directory)
    requests: dict[str, dict] = {}
    for event in events:
        if event.get("type") == "request":
            requests[event["event_id"]] = event
    if not summary.get("complete"):
        raise BenchError(f"{root} is incomplete; A/B/A comparison requires complete runs")
    return manifest, summary, requests


def _median_field(events: list[dict], field: str) -> float | None:
    values = [float(event[field]) for event in events if isinstance(event.get(field), (int, float))]
    return round(median(values), 3) if values else None


def compare_runs(a1_dir: str, b_dir: str, a2_dir: str, out_dir: str | None = None) -> dict:
    """Compare solo A1 / two-slot B / solo A2 without silently mixing identities."""
    runs = [_load_run(path) for path in (a1_dir, b_dir, a2_dir)]
    (m1, s1, e1), (mb, sb, eb), (m2, s2, e2) = runs
    identities = [m.get("identity", {}) for m, _, _ in runs]
    base_identity = identities[0]
    for label, identity in (("B", identities[1]), ("A2", identities[2])):
        for key in ("model", "workload", "host"):
            if identity.get(key) != base_identity.get(key):
                raise BenchError(f"A/B/A identity mismatch in {key} between A1 and {label}")
        for key in ("path", "sha256", "version", "help_sha256"):
            if identity.get("server", {}).get(key) != base_identity.get("server", {}).get(key):
                raise BenchError(f"A/B/A server binary mismatch in {key} between A1 and {label}")
        for key in ("path", "sha256"):
            if identity.get("harness", {}).get(key) != base_identity.get("harness", {}).get(key):
                raise BenchError(f"A/B/A harness mismatch in {key} between A1 and {label}")
        settings = dict(identity.get("settings", {}))
        reference = dict(base_identity.get("settings", {}))
        for item in (settings, reference):
            item.pop("scenario", None)
            item.pop("slots", None)
        if settings != reference:
            raise BenchError(f"A/B/A run settings differ between A1 and {label} beyond scenario/slot count")
    if s1.get("scenario") != "solo" or s2.get("scenario") != "solo" or s1.get("slots") != 1 or s2.get("slots") != 1:
        raise BenchError("A1 and A2 must both be solo runs with one slot")
    if sb.get("scenario") not in ("switch", "concurrent") or sb.get("slots") != 2:
        raise BenchError("B must be a two-slot switch or concurrent run")
    expected_ids = set(e1) & set(e2) & set(eb)
    session_ids = sorted(key for key in expected_ids if key.startswith("request:") and
                         e1[key].get("kind") != "auxiliary")
    if not session_ids:
        raise BenchError("the three runs have no overlapping session request IDs")
    token_coverage = all(isinstance(e1[k].get("token_ids"), list) and e1[k].get("token_ids") and
                         isinstance(e2[k].get("token_ids"), list) and e2[k].get("token_ids") and
                         isinstance(eb[k].get("token_ids"), list) and eb[k].get("token_ids") for k in session_ids)
    a1_a2_parity = all(e1[k].get("token_ids") == e2[k].get("token_ids") for k in session_ids) if token_coverage else None
    b_a1_parity = all(eb[k].get("token_ids") == e1[k].get("token_ids") for k in session_ids) if token_coverage else None
    prompt_hash_coverage = all(isinstance(e1[k].get("prompt_sha256"), str) and
                               isinstance(e2[k].get("prompt_sha256"), str) and
                               isinstance(eb[k].get("prompt_sha256"), str) for k in session_ids)
    a1_a2_prompt_parity = all(e1[k].get("prompt_sha256") == e2[k].get("prompt_sha256")
                              for k in session_ids) if prompt_hash_coverage else None
    b_a1_prompt_parity = all(eb[k].get("prompt_sha256") == e1[k].get("prompt_sha256")
                             for k in session_ids) if prompt_hash_coverage else None
    first_turn_candidates = [k for k in session_ids if e1[k].get("turn_index") == 0]
    # The second solo conversation can share the common system prefix with the first.
    # Use the first session as the cold-start regression control in every A/B/A arm.
    cold_control_id = min(first_turn_candidates, key=lambda k: e1[k].get("t", 0)) if first_turn_candidates else None
    cold_session_id = e1[cold_control_id].get("session_id") if cold_control_id else None
    first_turn = [k for k in first_turn_candidates if e1[k].get("session_id") == cold_session_id]
    continuation = [k for k in session_ids if e1[k].get("turn_index", 0) > 0]
    a_first = [e[k] for e in (e1, e2) for k in first_turn if e[k].get("ok")]
    b_first = [eb[k] for k in first_turn if eb[k].get("ok")]
    a_cont = [e[k] for e in (e1, e2) for k in continuation if e[k].get("ok")]
    b_cont = [eb[k] for k in continuation if eb[k].get("ok")]
    a_first_ttft = _median_field(a_first, "ttft_ms")
    b_first_ttft = _median_field(b_first, "ttft_ms")
    a_cont_ttft = _median_field(a_cont, "ttft_ms")
    b_cont_ttft = _median_field(b_cont, "ttft_ms")
    switch_ratio = (b_cont_ttft / a_cont_ttft) if b_cont_ttft is not None and a_cont_ttft else None
    regression = (b_first_ttft / a_first_ttft - 1) if b_first_ttft is not None and a_first_ttft else None

    def decode_rate(events: list[dict]) -> float | None:
        token_n = 0
        seconds = 0.0
        for event in events:
            n = event.get("predicted_n") or len(event.get("token_ids") or [])
            ms = event.get("predicted_ms")
            if isinstance(n, int) and isinstance(ms, (int, float)) and ms > 0:
                token_n += n
                seconds += float(ms) / 1000.0
        return round(token_n / seconds, 3) if seconds else None

    b_batches = [event for event in sb.get("concurrent_batches", []) if event.get("ok")]
    b_batch_tokens = sum(int(event.get("generated_tokens") or 0) for event in b_batches)
    b_batch_seconds = sum(float(event.get("wall_s") or 0) for event in b_batches)
    b_batch_tps = round(b_batch_tokens / b_batch_seconds, 3) if b_batch_seconds > 0 else None
    result = {
        "protocol": PROTOCOL, "comparison": "solo-A1 / two-slot-B / solo-A2",
        "candidate_scenario": sb.get("scenario"),
        "identity_sha256": {"a1": m1.get("identity_sha256"), "b": mb.get("identity_sha256"),
                            "a2": m2.get("identity_sha256")},
        "requests_compared": len(session_ids),
        "correctness": {"token_id_coverage_complete": token_coverage,
                        "solo_a1_a2_token_parity": a1_a2_parity,
                        "candidate_vs_solo_token_parity": b_a1_parity,
                        "rendered_prompt_hash_coverage_complete": prompt_hash_coverage,
                        "solo_a1_a2_prompt_parity": a1_a2_prompt_parity,
                        "candidate_vs_solo_prompt_parity": b_a1_prompt_parity,
                        "semantic_checks": {"a1": s1.get("semantic_checks_pass"),
                                            "candidate": sb.get("semantic_checks_pass"),
                                            "a2": s2.get("semantic_checks_pass")}},
        "latency": {"cold_start_control_session_id": cold_session_id,
                    "cold_start_control_session_sample_count": len(a_first),
                    "solo_first_turn_median_ttft_ms": a_first_ttft,
                    "candidate_first_turn_median_ttft_ms": b_first_ttft,
                    "single_session_first_turn_regression_fraction": round(regression, 4) if regression is not None else None,
                    "solo_continuation_median_ttft_ms": a_cont_ttft,
                    "candidate_continuation_median_ttft_ms": b_cont_ttft,
                    "candidate_to_solo_continuation_ttft_ratio": round(switch_ratio, 4) if switch_ratio is not None else None},
        "throughput": {"solo_reference_decode_tps": decode_rate([e[k] for e in (e1, e2) for k in session_ids]),
                       "candidate_per_request_decode_tps": decode_rate([eb[k] for k in session_ids]),
                       "candidate_concurrent_batch_aggregate_tps": b_batch_tps},
        "cache": {"solo_continuation_reused_tokens": sum(int(e[k].get("cache_n") or 0) for e in (e1, e2) for k in continuation),
                  "candidate_continuation_reused_tokens": sum(int(eb[k].get("cache_n") or 0) for k in continuation),
                  "candidate_continuation_processed_tokens": sum(int(eb[k].get("prompt_n") or 0) for k in continuation)},
        "candidate_concurrent_batch_coverage": sb.get("concurrent_batch_coverage"),
        "candidate_concurrent_batch_count": len(b_batches),
        "preload_and_resume_accounting": {
            "a1": _aggregate_ledgers([_load_ledger(a1_dir)])["preload_and_resume_accounting"],
            "candidate": _aggregate_ledgers([_load_ledger(b_dir)])["preload_and_resume_accounting"],
            "a2": _aggregate_ledgers([_load_ledger(a2_dir)])["preload_and_resume_accounting"],
        },
        "slot_context_capacity": sb.get("slot_context_capacity", {}),
        "kv_capacity_estimate": sb.get("kv_capacity_estimate", {"status": "unavailable"}),
        "interpretation": "Token-ID parity is a correctness gate. TTFT and throughput are descriptive: keep the two-slot profile opt-in until repeated A/B/A runs show a repeatable target-workload benefit with acceptable per-session latency and memory headroom.",
    }
    semantic = [s1.get("semantic_checks_pass"), sb.get("semantic_checks_pass"), s2.get("semantic_checks_pass")]
    if (a1_a2_parity is False or b_a1_parity is False or
            a1_a2_prompt_parity is False or b_a1_prompt_parity is False or
            (semantic[0] is True and semantic[1] is False and semantic[2] is True)):
        result["correctness"]["verdict"] = "fail"
    elif token_coverage and a1_a2_parity and b_a1_parity and prompt_hash_coverage and a1_a2_prompt_parity and b_a1_prompt_parity:
        result["correctness"]["verdict"] = "pass" if all(v is not False for v in semantic) else "inconclusive"
    else:
        result["correctness"]["verdict"] = "inconclusive"
    target = Path(out_dir or b_dir).expanduser().resolve()
    target.mkdir(parents=True, exist_ok=True)
    path = target / "comparison.json"
    ResultStore._write_json(path, result)
    print(json.dumps(result, indent=2))
    return result


def main(argv=None) -> int:
    args = parse_args(argv)
    if args.command == "compare":
        compare_runs(args.a1, args.b, args.a2, args.out)
        return 0
    if args.command == "report":
        aggregate_runs(args.run_dirs, args.out)
        return 0
    model = Path(args.model).expanduser().resolve()
    workload_path = Path(args.workload).expanduser().resolve()
    if not model.is_file():
        raise SystemExit(f"model file not found: {model}")
    workload = load_workload(workload_path)
    if args.require_semantic_checks:
        missing_semantic_sessions = _sessions_missing_semantic_checks(workload)
        if missing_semantic_sessions:
            raise BenchError(
                "--require-semantic-checks requires at least one semantic check for each session; "
                f"missing checks for: {', '.join(missing_semantic_sessions)}"
            )
    out = Path(args.out).expanduser().resolve()
    server = ServerProcess(args, model, out)
    model_stat = model.stat()
    identity = {
        "protocol": PROTOCOL,
        "harness": {"path": str(Path(__file__).resolve()), "sha256": sha256_file(Path(__file__).resolve())},
        "model": {"path": str(model), "size_bytes": model_stat.st_size, "sha256": sha256_file(model)},
        "workload": {"path": str(workload_path), "sha256": sha256_file(workload_path)},
        "server": server.identity(), "host": host_snapshot(),
        "settings": {
            "snapshot_resume": args.snapshot_resume,
            "scenario": args.scenario, "slots": args.slots, "ctx": args.ctx, "ngl": args.ngl,
            "max_tokens": args.max_tokens, "seed": args.seed, "cache_prompt": not args.no_prompt_cache,
            "cache_reuse": args.cache_reuse, "cache_ram_mib": args.cache_ram_mib,
            "kv_unified": args.kv_unified, "cache_idle_slots": args.cache_idle_slots,
            "cache_type_k": args.cache_type_k, "cache_type_v": args.cache_type_v,
            "aux_every": args.aux_every, "server_arg": args.server_arg,
            "require_semantic_checks": args.require_semantic_checks,
        },
    }
    store = ResultStore(out, identity, args.resume)
    try:
        preload_event_id = f"preload:server-model:{os.getpid()}:{time.time_ns()}"
        preload_started_unix = time.time()
        preload_started_mono = time.monotonic()
        try:
            server.start()
        except Exception as exc:
            preload_completed_unix = time.time()
            elapsed_ms = round((time.monotonic() - preload_started_mono) * 1000, 3)
            store.append({
                "type": "preload", "event_id": preload_event_id, "kind": "server_model",
                "invocation_id": preload_event_id, "identity_sha256": store.manifest["identity_sha256"],
                "model_sha256": identity["model"]["sha256"],
                "model_size_bytes": identity["model"]["size_bytes"],
                "server_sha256": identity["server"]["sha256"], "server_version": server.version,
                "started_unix": preload_started_unix, "completed_unix": preload_completed_unix,
                "elapsed_ms": elapsed_ms,
                "t": preload_started_unix, "ok": False, "resumed": bool(args.resume),
                "error": f"{type(exc).__name__}: {exc}"[:1200],
            })
            failed_summary = {
                "protocol": PROTOCOL, "scenario": args.scenario, "slots": args.slots,
                "run_id": store.run_id, "identity_sha256": store.manifest["identity_sha256"],
                "requests_completed": 0, "requests_failed": 0, "complete": False,
                "snapshot_resume_mode": ("exact_snapshot" if args.snapshot_resume else "transcript_replay_fallback"),
                "preload_start_failed": True,
                "preload_failure": f"{type(exc).__name__}: {exc}"[:1200],
                "elapsed_s": round(time.monotonic() - preload_started_mono, 3),
                "slice": {"max_new_requests": args.max_new_requests,
                          "newly_completed_requests": 0, "paused": False},
                "performance_accounting": _inference_accounting([], []),
                "preload_accounting": _preload_accounting(store.events, deduplicated_event_records=0),
                "inference_metric_note": (
                    "No inference was scored because the server/model preload failed."
                ),
            }
            _write_summary_files(out, store, failed_summary)
            raise
        preload_completed_unix = time.time()
        store.append({
            "type": "preload", "event_id": preload_event_id, "kind": "server_model",
            "invocation_id": preload_event_id, "identity_sha256": store.manifest["identity_sha256"],
            "model_sha256": identity["model"]["sha256"],
            "model_size_bytes": identity["model"]["size_bytes"],
            "server_sha256": identity["server"]["sha256"], "server_version": server.version,
            "started_unix": preload_started_unix, "completed_unix": preload_completed_unix,
            "elapsed_ms": round((time.monotonic() - preload_started_mono) * 1000, 3),
            "t": preload_started_unix, "ok": True, "resumed": bool(args.resume),
        })
        assert server.http is not None
        runner = SessionRunner(args, workload, server.http, store, server.slots_endpoint)
        summary = runner.run()
        summary["kv_capacity_estimate"] = estimate_slot_kv_capacity(
            model, summary.get("slot_context_capacity", {}), args.cache_type_k, args.cache_type_v)
        summary["identity_sha256"] = store.manifest["identity_sha256"]
        summary["server_version"] = server.version
        summary["server_command"] = server._build_command(str(server.port))
        _write_summary_files(out, store, summary)
        print(json.dumps(summary, indent=2))
        if summary["requests_failed"]:
            return 2
        if not summary["complete"] and not summary["slice"]["paused"]:
            return 2
        if args.require_semantic_checks and summary.get("semantic_checks_pass") is not True:
            return 3
        return 0
    finally:
        server.stop()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except BenchError as exc:
        print(f"session_bench: {exc}", file=sys.stderr)
        raise SystemExit(2)
