"""Deterministic tests for the persistent session benchmark harness."""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "session_bench.py"
spec = importlib.util.spec_from_file_location("session_bench", SCRIPT)
bench = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = bench
spec.loader.exec_module(bench)


FAKE_SERVER = r'''#!/usr/bin/env python3
import hashlib
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

args = sys.argv[1:]
if "--help" in args:
    print("""usage: fake-llama-server
  -m, --model F
  -c, --ctx-size N
  -ngl, --n-gpu-layers N
  --host HOST
  --port PORT
  -np, --parallel N
  -cb, --cont-batching
  --slots
  --cache-prompt
  --no-cache-prompt
  --cache-reuse N
  -cram, --cache-ram N
  -kvu, --kv-unified
  -no-kvu, --no-kv-unified
  --cache-idle-slots
  --no-cache-idle-slots
  --slot-save-path PATH
  -ctk, --cache-type-k TYPE
  -ctv, --cache-type-v TYPE
""")
    raise SystemExit(0)
if "--version" in args:
    print("fake-llama-server 1.0 test-build")
    raise SystemExit(0)

def arg_value(*names, default=None):
    for i, value in enumerate(args[:-1]):
        if value in names:
            return args[i + 1]
    return default

port = int(arg_value("--port", default="8080"))
slots_n = int(arg_value("-np", "--parallel", default="1"))
ctx = int(arg_value("-c", "--ctx-size", default="4096"))
slot_state = {i: "" for i in range(slots_n)}
slot_processed = {i: 0 for i in range(slots_n)}
slot_save_path = arg_value("--slot-save-path")
lock = threading.Lock()

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *unused):
        pass

    def send_json(self, obj, status=200):
        data = json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/health":
            return self.send_json({"status": "ok"})
        if self.path == "/slots":
            with lock:
                rows = [{"id": i, "n_ctx": ctx // slots_n, "is_processing": False,
                         "n_prompt_tokens": len(slot_state[i].split()),
                         "n_prompt_tokens_processed": slot_processed[i],
                         "n_prompt_tokens_cache": 0} for i in range(slots_n)]
            return self.send_json(rows)
        return self.send_json({"error": "not found"}, 404)

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))))
        parsed = urlsplit(self.path)
        if parsed.path.startswith("/slots/"):
            if not slot_save_path:
                return self.send_json({"error": "slot save path disabled"}, 400)
            try:
                slot = int(parsed.path.rsplit("/", 1)[1])
                filename = body["filename"]
                path = Path(slot_save_path) / filename
                action = parse_qs(parsed.query).get("action", [""])[0]
                if slot < 0 or slot >= slots_n or Path(filename).name != filename:
                    return self.send_json({"error": "bad slot or filename"}, 400)
                if action == "save":
                    with lock:
                        state = {"state": slot_state[slot], "processed": slot_processed[slot]}
                    raw = json.dumps(state).encode()
                    path.write_bytes(raw)
                    return self.send_json({
                        "id_slot": slot, "filename": filename,
                        "n_saved": len(state["state"].split()), "n_written": len(raw),
                        "timings": {"save_ms": 1.25},
                    })
                if action == "restore":
                    raw = path.read_bytes()
                    state = json.loads(raw)
                    with lock:
                        slot_state[slot] = state["state"]
                        slot_processed[slot] = state["processed"]
                    return self.send_json({
                        "id_slot": slot, "filename": filename,
                        "n_restored": len(state["state"].split()), "n_read": len(raw),
                        "timings": {"restore_ms": 1.5},
                    })
                return self.send_json({"error": "bad slot action"}, 400)
            except FileNotFoundError:
                return self.send_json({"error": "snapshot missing"}, 404)
            except Exception as exc:
                return self.send_json({"error": str(exc)}, 400)
        if parsed.path == "/apply-template":
            messages = body.get("messages", [])
            prompt = "\n".join(f"{m.get('role')}: {m.get('content')}" for m in messages)
            if not messages or messages[-1].get("role") != "assistant":
                prompt += "\nassistant:"
            return self.send_json({"prompt": prompt})
        if self.path != "/completion":
            return self.send_json({"error": "not found"}, 404)
        prompt = body.get("prompt", "")
        slot = int(body.get("id_slot", -1))
        if slot < 0:
            slot = 0
        if slot >= slots_n:
            return self.send_json({"error": "bad slot"}, 400)
        with lock:
            previous = slot_state[slot].split()
            current = prompt.split()
            common = 0
            while common < min(len(previous), len(current)) and previous[common] == current[common]:
                common += 1
            prompt_n = max(0, len(current) - common)
            slot_processed[slot] = common + prompt_n
            has_amber = "Amber Heron" in prompt
            has_cobalt = "Cobalt Finch" in prompt
            if "What are the project codename and revision number?" in prompt:
                answer = "Amber Heron, 17" if has_amber and not has_cobalt else (
                    "Cobalt Finch, 29" if has_cobalt and not has_amber else "Amber Heron, 17; Cobalt Finch, 29")
            elif "What is the project codename I asked you to remember?" in prompt:
                answer = "Amber Heron" if has_amber and not has_cobalt else (
                    "Cobalt Finch" if has_cobalt and not has_amber else "Amber Heron; Cobalt Finch")
            else:
                answer = "ACK"
            output = " " + answer
            slot_state[slot] = prompt + output
        timing = {"cache_n": common, "prompt_n": prompt_n, "prompt_ms": 10.0,
                  "predicted_n": 3, "predicted_ms": 20.0, "predicted_per_second": 150.0,
                  "prompt_per_second": max(1.0, prompt_n * 100.0)}
        if body.get("stream"):
            token_id = int(hashlib.sha256((prompt + output).encode()).hexdigest()[:7], 16)
            events = [
                {"content": output, "tokens": [token_id]},
                {"content": "", "tokens": [], "timings": timing, "id_slot": slot},
            ]
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            for event in events:
                self.wfile.write(("data: " + json.dumps(event) + "\n\n").encode())
            self.wfile.write(b"data: [DONE]\n\n")
            return
        return self.send_json({"id_slot": slot, "timings": timing})

ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
'''


@pytest.fixture
def fake_server(tmp_path):
    path = tmp_path / "fake-llama-server"
    path.write_text(FAKE_SERVER, encoding="utf-8")
    path.chmod(0o700)
    return path


@pytest.fixture
def model_file(tmp_path):
    path = tmp_path / "tiny.gguf"
    path.write_bytes(b"fake model weights for identity testing\n")
    return path


@pytest.fixture
def workload_file(tmp_path):
    source = ROOT / "qa" / "session_workload.json"
    path = tmp_path / "workload.json"
    shutil.copyfile(source, path)
    return path


def run_bench(model, server, workload, out, *extra):
    args = ["run", "--model", str(model), "--server", str(server), "--workload", str(workload),
            "--out", str(out), "--ctx", "512", "--ngl", "0", "--max-tokens", "4",
            "--request-timeout", "10", "--load-timeout", "10", *extra]
    return bench.main(args)


def event_log(out):
    return [json.loads(line) for line in (out / "events.jsonl").read_text().splitlines()]


def test_workload_rejects_duplicate_sessions(tmp_path):
    value = {"schema": "omnicortex-session-workload/1", "system": "x",
             "sessions": [{"id": "a", "turns": ["a", "b"]}, {"id": "a", "turns": ["c", "d"]}]}
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(value))
    with pytest.raises(bench.BenchError, match="unique"):
        bench.load_workload(path)

def test_workload_rejects_empty_semantic_assertions(tmp_path):
    value = {
        "schema": "omnicortex-session-workload/1",
        "system": "x",
        "sessions": [
            {"id": "a", "turns": ["a", "b"], "checks": [{"after_turn": 0}]},
            {"id": "b", "turns": ["c", "d"]},
        ],
    }
    path = tmp_path / "empty-check.json"
    path.write_text(json.dumps(value))
    with pytest.raises(bench.BenchError, match="at least one contains or not_contains"):
        bench.load_workload(path)


def test_require_semantic_checks_requires_coverage_for_each_session(
    fake_server, model_file, workload_file, tmp_path
):
    workload = json.loads(workload_file.read_text(encoding="utf-8"))
    workload["sessions"][1]["checks"] = []
    workload_file.write_text(json.dumps(workload), encoding="utf-8")
    out = tmp_path / "missing-semantic-coverage"
    with pytest.raises(bench.BenchError, match="missing checks for: cobalt"):
        run_bench(model_file, fake_server, workload_file, out, "--require-semantic-checks")
    assert not (out / "manifest.json").exists()


def test_require_semantic_checks_fails_when_an_assertion_does_not_match(
    fake_server, model_file, workload_file, tmp_path
):
    workload = json.loads(workload_file.read_text(encoding="utf-8"))
    workload["sessions"][0]["checks"][0]["contains"] = ["impossible-semantic-sentinel-9f2c"]
    workload_file.write_text(json.dumps(workload), encoding="utf-8")
    out = tmp_path / "failed-semantic-check"
    assert run_bench(
        model_file, fake_server, workload_file, out, "--require-semantic-checks"
    ) == 3
    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert summary["semantic_checks_pass"] is False



def test_extra_args_cannot_override_parallelism_or_log_credentials():
    with pytest.raises(bench.BenchError, match="harness-controlled"):
        bench.validate_extra_args(["--parallel=1"])
    with pytest.raises(bench.BenchError, match="credential-like"):
        bench.validate_extra_args(["--api-key", "do-not-log-this"])
    with pytest.raises(bench.BenchError, match="harness-controlled"):
        bench.validate_extra_args(["--slot-save-path", "/tmp/override"])


def test_result_store_refuses_identity_mismatch_and_recovers_torn_tail(tmp_path):
    identity = {"model": "a", "settings": {"slots": 2}}
    store = bench.ResultStore(tmp_path, identity, resume=False)
    store.append({"type": "request", "event_id": "request:a:0", "ok": False})
    store.append({"type": "request", "event_id": "request:a:0", "ok": True, "token_ids": [1]})
    assert store.success("request:a:0")["token_ids"] == [1]
    with (tmp_path / "events.jsonl").open("ab") as f:
        f.write(b'{"event_id":"torn"')
    resumed = bench.ResultStore(tmp_path, identity, resume=True)
    assert len(resumed.events) == 2
    assert resumed.success("request:a:0")["token_ids"] == [1]
    assert (tmp_path / "events.jsonl").read_bytes().endswith(b"\n")
    with pytest.raises(bench.BenchError, match="identity differs"):
        bench.ResultStore(tmp_path, {"model": "b"}, resume=True)


def test_solo_switch_ab_a_correctness_cache_and_resume(fake_server, model_file, workload_file, tmp_path):
    a1, b, a2 = (tmp_path / name for name in ("a1", "b", "a2"))
    assert run_bench(model_file, fake_server, workload_file, a1,
                     "--scenario", "solo", "--slots", "1", "--snapshot-resume") == 0
    assert run_bench(model_file, fake_server, workload_file, b,
                     "--scenario", "switch", "--slots", "2", "--snapshot-resume") == 0
    assert run_bench(model_file, fake_server, workload_file, a2,
                     "--scenario", "solo", "--slots", "1", "--snapshot-resume") == 0

    events = event_log(b)
    requests = {e["event_id"]: e for e in events if e.get("type") == "request"}
    assert requests["request:amber:1"]["actual_slot"] == 0
    assert requests["request:cobalt:1"]["actual_slot"] == 1
    assert requests["request:cobalt:1"]["cache_n"] > 0
    assert any(e.get("type") == "slot_snapshot" and e.get("ok") for e in events)
    assert not any(e.get("kind") == "auxiliary" for e in requests.values())
    saved = requests["request:cobalt:2"]["snapshot"]
    assert saved["session_id"] == "cobalt" and saved["slot_id"] == 1 and saved["turn_index"] == 2
    saved_path = b / "slot-snapshots" / saved["filename"]
    assert saved_path.is_file() and saved_path.stat().st_size == saved["bytes"] > 0
    assert bench.sha256_file(saved_path) == saved["sha256"]
    assert saved_path.stat().st_mode & 0o777 == 0o600
    server_command = json.loads((b / "summary.json").read_text())["server_command"]
    # The harness prefers the short alias when the server advertises both.
    cache_ram_flag = next((flag for flag in ("-cram", "--cache-ram") if flag in server_command), None)
    assert cache_ram_flag is not None
    assert server_command[server_command.index(cache_ram_flag) + 1] == "0"
    assert "--no-cache-idle-slots" in server_command
    assert "--slot-save-path" in server_command
    assert Path(server_command[server_command.index("--slot-save-path") + 1]) == b / "slot-snapshots"
    initial_summary = json.loads((b / "summary.json").read_text())
    assert initial_summary["snapshot_resume_mode"] == "exact_snapshot"
    assert initial_summary["slot_snapshot_accounting"]["committed_snapshots"] == 8
    assert initial_summary["slot_snapshot_accounting"]["bytes_written"] > 0

    comparison = bench.compare_runs(str(a1), str(b), str(a2), str(tmp_path / "comparison"))
    assert comparison["correctness"]["verdict"] == "pass"
    assert comparison["correctness"]["solo_a1_a2_token_parity"] is True
    assert comparison["correctness"]["candidate_vs_solo_token_parity"] is True
    assert comparison["latency"]["cold_start_control_session_id"] == "amber"
    assert comparison["latency"]["cold_start_control_session_sample_count"] == 2
    assert comparison["slot_context_capacity"] == {"0": 256, "1": 256}
    assert comparison["kv_capacity_estimate"]["status"] in ("estimated", "unavailable")

    # Simulate an interruption after all turns except the final one; a restarted
    # server must restore the last committed binary slot snapshot.
    lines = (b / "events.jsonl").read_text().splitlines()
    kept = [line for line in lines if json.loads(line).get("event_id") not in {
        "request:cobalt:3", "slots:request:cobalt:3:before", "slots:request:cobalt:3:after"}]
    kept.append(json.dumps({"type": "request", "event_id": "request:cobalt:3", "ok": False,
                            "session_id": "cobalt", "turn_index": 3, "t": 0, "error": "simulated interruption"}))
    (b / "events.jsonl").write_text("\n".join(kept) + "\n")
    assert run_bench(model_file, fake_server, workload_file, b, "--scenario", "switch", "--slots", "2",
                     "--snapshot-resume", "--resume") == 0
    resumed_events = event_log(b)
    exact_restores = [e for e in resumed_events if e.get("type") == "restore" and e.get("session_id") == "cobalt"]
    assert len(exact_restores) == 1
    assert exact_restores[0]["ok"] and exact_restores[0]["mode"] == "exact_snapshot"
    assert exact_restores[0]["snapshot_sha256"] == requests["request:cobalt:2"]["snapshot"]["sha256"]
    assert exact_restores[0]["restored_tokens"] == requests["request:cobalt:2"]["snapshot"]["tokens"]
    assert exact_restores[0]["snapshot_bytes"] == requests["request:cobalt:2"]["snapshot"]["bytes"]
    assert any(e.get("event_id") == "request:cobalt:3" and e.get("ok") for e in resumed_events)
    resumed_summary = json.loads((b / "summary.json").read_text())
    assert resumed_summary["requests_failed"] == 0
    assert resumed_summary["request_attempt_failures"] == 1
    assert resumed_summary["snapshot_resume_mode"] == "exact_snapshot"
    assert resumed_summary["slot_snapshot_accounting"]["restore_successes"] == 1
    assert resumed_summary["slot_snapshot_accounting"]["restore_time_ms"] == 1.5
    assert resumed_summary["slot_snapshot_accounting"]["save_time_ms"] > 0
    assert resumed_summary["inference_metric_note"].startswith("Snapshot save/restore maintenance is excluded")
    assert resumed_summary["slot_prompt_token_high_water"]
    assert resumed_summary["slot_prompt_processed_high_water"]

    # A/B/A comparisons must not mix measurements produced by different harness revisions.
    manifest_path = b / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    manifest["identity"]["harness"]["sha256"] = "different-harness"
    manifest["identity_sha256"] = bench.sha256_bytes(bench.canonical_json(manifest["identity"]))
    manifest_path.write_text(json.dumps(manifest))
    with pytest.raises(bench.BenchError, match="harness mismatch"):
        bench.compare_runs(str(a1), str(b), str(a2))



def test_snapshot_resume_rejects_corrupt_committed_snapshot(fake_server, model_file, workload_file, tmp_path):
    out = tmp_path / "corrupt-resume"
    assert run_bench(model_file, fake_server, workload_file, out,
                     "--scenario", "switch", "--slots", "2", "--snapshot-resume") == 0
    rows = event_log(out)
    committed = next(e for e in rows if e.get("event_id") == "request:cobalt:2")
    snapshot = committed["snapshot"]
    snapshot_path = out / "slot-snapshots" / snapshot["filename"]
    payload = snapshot_path.read_bytes()
    snapshot_path.write_bytes(bytes([payload[0] ^ 0x01]) + payload[1:])

    # Remove the final committed turn to force resume from the previous checkpoint.
    lines = (out / "events.jsonl").read_text().splitlines()
    kept = [line for line in lines if json.loads(line).get("event_id") not in {
        "request:cobalt:3", "slots:request:cobalt:3:before", "slots:request:cobalt:3:after"}]
    kept.append(json.dumps({"type": "request", "event_id": "request:cobalt:3", "ok": False,
                            "session_id": "cobalt", "turn_index": 3, "t": 0,
                            "error": "simulated interruption"}))
    (out / "events.jsonl").write_text("\n".join(kept) + "\n")

    with pytest.raises(bench.BenchError, match="SHA-256 mismatch"):
        run_bench(model_file, fake_server, workload_file, out,
                  "--scenario", "switch", "--slots", "2", "--snapshot-resume", "--resume")


def test_snapshot_save_overhead_is_excluded_from_concurrent_batch_span(fake_server, model_file, workload_file, tmp_path):
    out = tmp_path / "concurrent-snapshot"
    assert run_bench(model_file, fake_server, workload_file, out,
                     "--scenario", "concurrent", "--slots", "2", "--snapshot-resume") == 0
    events = event_log(out)
    session_requests = [e for e in events if e.get("type") == "request" and e.get("kind") == "session"]
    batches = [e for e in events if e.get("type") == "batch" and e.get("ok")]
    assert len(batches) == 4
    for batch in batches:
        requests = [e for e in session_requests if e.get("batch_id") == batch["event_id"]]
        assert len(requests) == 2
        inference_span = max(e["inference_end_mono"] for e in requests) - min(
            e["inference_start_mono"] for e in requests)
        assert batch["wall_s"] == pytest.approx(inference_span, abs=1e-6)
    summary = json.loads((out / "summary.json").read_text())
    assert summary["slot_snapshot_accounting"]["committed_snapshots"] == 8
    assert summary["slot_snapshot_accounting"]["save_time_ms"] == 10.0
    assert summary["slot_snapshot_accounting"]["restore_time_ms"] == 0


def test_concurrent_mode_requires_two_slots(fake_server, model_file, workload_file, tmp_path):
    with pytest.raises(SystemExit):
        bench.parse_args(["run", "--model", str(model_file), "--out", str(tmp_path / "bad"),
                          "--scenario", "concurrent", "--slots", "1"])


def test_cli_supports_run_prefix_and_compare(fake_server, model_file, workload_file, tmp_path):
    args = bench.parse_args(["run", "--model", str(model_file), "--out", str(tmp_path / "out"),
                             "--scenario", "solo", "--slots", "1"])
    assert args.command == "run"
    assert args.cache_ram_mib == 0
    assert args.cache_idle_slots == "off"
    assert args.aux_every == 0
    assert args.snapshot_resume is False
    snapshot_args = bench.parse_args(["run", "--model", str(model_file), "--out", str(tmp_path / "snapshot"),
                                      "--scenario", "solo", "--slots", "1", "--snapshot-resume"])
    assert snapshot_args.snapshot_resume is True
    slice_args = bench.parse_args(["run", "--model", str(model_file), "--out", str(tmp_path / "slice"),
                                   "--scenario", "solo", "--slots", "1", "--max-new-requests", "2"])
    assert slice_args.max_new_requests == 2
    with pytest.raises(SystemExit):
        bench.parse_args(["run", "--model", str(model_file), "--out", str(tmp_path / "bad-slice"),
                          "--scenario", "solo", "--slots", "1", "--max-new-requests", "0"])
    compare = bench.parse_args(["compare", "--a1", "one", "--b", "two", "--a2", "three"])
    assert compare.command == "compare" and compare.a1 == "one"


def test_concurrent_requests_use_distinct_slots_and_record_batches(fake_server, model_file, workload_file, tmp_path):
    out = tmp_path / "concurrent"
    # Keep the A/B/A candidate settings aligned with the solo controls.
    # Unpinned auxiliary traffic is exercised in a separate stress run below.
    assert run_bench(model_file, fake_server, workload_file, out,
                     "--scenario", "concurrent", "--slots", "2") == 0
    events = event_log(out)
    requests = [e for e in events if e.get("type") == "request" and e.get("kind") == "session"]
    assert len(requests) == 8
    assert {e["session_id"]: e["actual_slot"] for e in requests if e["turn_index"] == 0} == {
        "amber": 0, "cobalt": 1}
    batches = [e for e in events if e.get("type") == "batch" and e.get("ok")]
    assert len(batches) == 4
    assert all(set(e["sessions"]) == {"amber", "cobalt"} and e["aggregate_tps"] > 0 for e in batches)
    assert sum(1 for e in events if e.get("type") == "request" and e.get("kind") == "auxiliary") == 0

    auxiliary_out = tmp_path / "concurrent-auxiliary"
    assert run_bench(model_file, fake_server, workload_file, auxiliary_out,
                     "--scenario", "concurrent", "--slots", "2", "--aux-every", "1") == 0
    auxiliary_events = event_log(auxiliary_out)
    assert sum(1 for e in auxiliary_events
               if e.get("type") == "request" and e.get("kind") == "auxiliary") == 3

    a1, a2 = tmp_path / "solo-a1", tmp_path / "solo-a2"
    assert run_bench(model_file, fake_server, workload_file, a1, "--scenario", "solo", "--slots", "1") == 0
    assert run_bench(model_file, fake_server, workload_file, a2, "--scenario", "solo", "--slots", "1") == 0
    comparison = bench.compare_runs(str(a1), str(out), str(a2))
    assert comparison["correctness"]["verdict"] == "pass"
    assert comparison["throughput"]["candidate_concurrent_batch_aggregate_tps"] > 0
    assert comparison["candidate_concurrent_batch_coverage"] == "4/4"
    assert comparison["candidate_concurrent_batch_count"] == 4



def _run_sliced_to_completion(model_file, fake_server, workload_file, out, scenario, slots,
                              max_per_slice, max_attempts=16):
    options = [
        "--scenario", scenario, "--slots", str(slots), "--snapshot-resume",
        "--max-new-requests", "1",
    ]
    invocation_summaries = []
    for invocation in range(max_attempts):
        resume_args = ["--resume"] if invocation else []
        result = run_bench(model_file, fake_server, workload_file, out, *options, *resume_args)
        assert result == 0
        summary = json.loads((out / "summary.json").read_text())
        assert summary["requests_failed"] == 0
        slice_info = summary["slice"]
        assert 0 < slice_info["newly_completed_requests"] <= max_per_slice
        invocation_summaries.append({
            "invocation": invocation + 1,
            "newly_completed_requests": slice_info["newly_completed_requests"],
            "complete": summary["complete"],
            "paused": slice_info["paused"],
        })
        if summary["complete"]:
            assert slice_info["paused"] is False
            break
        assert slice_info["paused"] is True
    else:
        pytest.fail(f"{scenario} benchmark did not complete within {max_attempts} bounded invocations")

    events = event_log(out)
    requests = [e for e in events if e.get("type") == "request" and e.get("kind") == "session"]
    successful = [e for e in requests if e.get("ok")]
    expected_ids = {
        f"request:{session_id}:{turn_index}"
        for session_id in ("amber", "cobalt")
        for turn_index in range(4)
    }
    successful_ids = [e["event_id"] for e in successful]
    assert set(successful_ids) == expected_ids
    assert len(successful_ids) == len(set(successful_ids)) == 8
    assert sum(item["newly_completed_requests"] for item in invocation_summaries) == 8
    assert all(e.get("snapshot", {}).get("sha256") for e in successful)
    preloads = [e for e in events if e.get("type") == "preload" and e.get("kind") == "server_model"]
    assert len(preloads) == len(invocation_summaries)
    assert len({e["event_id"] for e in preloads}) == len(preloads)
    manifest = json.loads((out / "manifest.json").read_text())
    assert all(e.get("ok") and e.get("elapsed_ms", -1) >= 0 for e in preloads)
    assert all(e.get("identity_sha256") == manifest["identity_sha256"] for e in preloads)
    restores = [e for e in events if e.get("type") == "restore"]
    assert all(e.get("ok") and e.get("mode") == "exact_snapshot" for e in restores)
    summary = json.loads((out / "summary.json").read_text())
    assert summary["complete"] is True
    assert summary["requests_completed"] == 8
    assert summary["concurrent_batch_coverage"] == ("4/4" if scenario == "concurrent" else None)
    assert summary["preload_accounting"]["server_model_preload_attempts"] == len(invocation_summaries)
    assert summary["preload_accounting"]["server_model_preload_successes"] == len(invocation_summaries)
    assert summary["preload_accounting"]["snapshot_restore_attempts"] == len(restores)
    assert summary["preload_accounting"]["snapshot_restore_successes"] == len(restores)
    assert summary["preload_accounting"]["snapshot_restore_failures"] == 0
    assert summary["preload_accounting"]["unique_scored_requests"] == 8
    assert summary["preload_accounting"]["note"] == (
        "Preload time is reported separately and is not counted again in per-request "
        "or per-batch performance metrics."
    )
    (out / "slice-controller.json").write_text(json.dumps({
        "scenario": scenario,
        "max_new_requests_per_invocation": 1,
        "max_attempts": max_attempts,
        "invocations": invocation_summaries,
        "complete": True,
        "unique_scored_request_count": len(successful_ids),
        "server_model_preload_count": len(preloads),
        "snapshot_restore_count": len(restores),
    }, indent=2) + "\n")

    # Exercise the real importer over a fully resumed ledger, not just a fresh run.
    imported = bench.aggregate_runs([str(out), str(out)], str(out / "aggregated-report"))
    assert imported["complete"] is True
    assert imported["request_accounting"]["unique_scored_requests"] == 8
    assert imported["deduplication"]["duplicate_event_records_ignored"] == len(events)
    assert imported["preload_and_resume_accounting"]["server_model_preload_attempts"] == len(preloads)
    assert imported["preload_and_resume_accounting"]["resume_invocations"] == len(invocation_summaries) - 1
    accounting = imported["preload_and_resume_accounting"]
    assert accounting["complete_within_retry_budget"] is True
    assert accounting["duplicate_preload_event_ids"] == len(preloads)
    assert accounting["duplicate_snapshot_restore_event_ids"] == len(restores)

    batch_events = [e for e in events if e.get("type") == "batch" and e.get("ok")]
    pooled_batches = imported["performance_accounting"]["concurrent_batches"]
    expected_tokens = sum(int(e.get("generated_tokens") or 0) for e in batch_events)
    expected_wall_s = sum(float(e.get("wall_s") or 0) for e in batch_events)
    assert pooled_batches["complete_batch_count"] == len(batch_events)
    assert pooled_batches["generated_tokens"] == expected_tokens
    assert pooled_batches["aggregate_inference_wall_time_s"] == pytest.approx(expected_wall_s)
    expected_rate = expected_tokens / expected_wall_s if expected_wall_s else None
    if expected_rate is None:
        assert pooled_batches["pooled_aggregate_tokens_per_second"] is None
    else:
        assert pooled_batches["pooled_aggregate_tokens_per_second"] == pytest.approx(expected_rate, rel=1e-3)

    report_md = (out / "aggregated-report" / "report.md").read_text()
    assert "Completed within CI retry budget | True" in report_md
    assert "Pooled decode and prompt rates use summed per-request durations" in report_md
    return summary


def test_repeated_resume_slices_all_scenarios_and_solo_ab_a(fake_server, model_file, workload_file, tmp_path):
    artifact_root = Path(os.environ.get("OC_SESSION_BENCH_ARTIFACT_DIR", tmp_path / "session-bench-artifacts"))
    out_root = artifact_root / "repeated-resume"
    out_root.mkdir(parents=True, exist_ok=True)
    a1 = out_root / "solo-a1"
    switch = out_root / "switch"
    a2 = out_root / "solo-a2"
    concurrent = out_root / "concurrent"

    _run_sliced_to_completion(model_file, fake_server, workload_file, a1, "solo", 1, 1)
    switch_summary = _run_sliced_to_completion(model_file, fake_server, workload_file, switch, "switch", 2, 1)
    _run_sliced_to_completion(model_file, fake_server, workload_file, a2, "solo", 1, 1)

    comparison = bench.compare_runs(
        str(a1), str(switch), str(a2), str(out_root / "comparison-switch"))
    assert comparison["correctness"]["verdict"] == "pass"
    assert comparison["correctness"]["solo_a1_a2_token_parity"] is True
    assert comparison["correctness"]["candidate_vs_solo_token_parity"] is True
    assert switch_summary["requests_completed"] == 8

    concurrent_summary = _run_sliced_to_completion(
        model_file, fake_server, workload_file, concurrent, "concurrent", 2, 2)
    assert concurrent_summary["concurrent_batch_coverage"] == "4/4"
    assert len(concurrent_summary["concurrent_batches"]) == 4


def test_slot_kv_capacity_uses_existing_architecture_formula(monkeypatch, tmp_path):
    import types
    fake_budget = types.SimpleNamespace(
        read_gguf_shape=lambda path: {"arch": "fixture", "n_layers": 2, "n_kv_head": 4,
                                     "head_dim_k": 8, "head_dim_v": 8},
        kv_cache_bytes=lambda shape, ctx, cache_k, cache_v: ctx * 1024,
    )
    monkeypatch.setitem(sys.modules, "vram_budget", fake_budget)
    result = bench.estimate_slot_kv_capacity(tmp_path / "fixture.gguf", {"0": 512, "1": 256}, "f16", "f16")
    assert result["status"] == "estimated"
    assert result["bytes_per_token_all_layers"] == 1024
    assert result["bytes_per_slot_capacity"] == {"0": 512 * 1024, "1": 256 * 1024}
    assert result["total_bytes"] == 768 * 1024



def _write_aggregate_run(root, run_id, events, *, complete=True, scenario="solo"):
    root.mkdir(parents=True, exist_ok=True)
    identity = {"fixture": "aggregate-report-tests"}
    manifest = {
        "protocol": bench.PROTOCOL,
        "run_id": run_id,
        "identity": identity,
        "identity_sha256": bench.sha256_bytes(bench.canonical_json(identity)),
        "created_unix": 1000 + len(run_id),
    }
    summary = {
        "protocol": bench.PROTOCOL,
        "complete": complete,
        "scenario": scenario,
        "slots": 1 if scenario == "solo" else 2,
        "requests_completed": sum(1 for e in events if e.get("type") == "request" and e.get("ok")
                                  and e.get("kind") != "auxiliary"),
        "snapshot_resume_mode": "exact_snapshot",
    }
    (root / "manifest.json").write_text(json.dumps(manifest))
    (root / "summary.json").write_text(json.dumps(summary))
    normalized = []
    for event in events:
        row = {"run_id": run_id, **event}
        normalized.append(row)
    (root / "events.jsonl").write_text("".join(json.dumps(e) + "\n" for e in normalized))
    return root


def test_report_pools_rates_sample_means_and_token_weighted_restore_times(tmp_path):
    run_a = _write_aggregate_run(tmp_path / "run-a", "run-a", [
        {"type": "request", "event_id": "request:amber:0", "attempt": 1, "kind": "session", "ok": True,
         "predicted_n": 100, "predicted_ms": 10000, "prompt_n": 50, "prompt_ms": 5000, "ttft_ms": 10},
        {"type": "preload", "event_id": "preload:a", "kind": "server_model", "ok": True, "elapsed_ms": 100},
        {"type": "restore", "event_id": "restore:a", "mode": "exact_snapshot", "ok": True,
         "elapsed_ms": 10, "restore_ms": 2, "restored_tokens": 100, "snapshot_bytes": 1000},
    ])
    run_b = _write_aggregate_run(tmp_path / "run-b", "run-b", [
        {"type": "request", "event_id": f"request:cobalt:{i}", "attempt": 1, "kind": "session", "ok": True,
         "predicted_n": 100, "predicted_ms": 1000, "prompt_n": 50, "prompt_ms": 2500, "ttft_ms": 30}
        for i in range(3)
    ] + [
        {"type": "preload", "event_id": "preload:b", "kind": "server_model", "ok": True, "elapsed_ms": 200},
        {"type": "restore", "event_id": "restore:b", "mode": "exact_snapshot", "ok": True,
         "elapsed_ms": 30, "restore_ms": 3, "restored_tokens": 300, "snapshot_bytes": 3000},
    ])

    report = bench.aggregate_runs([str(run_a), str(run_b)], str(tmp_path / "report"))
    perf = report["performance_accounting"]
    preload = report["preload_and_resume_accounting"]

    assert report["complete"] is True
    assert report["run_count"] == 2
    assert report["request_accounting"]["unique_scored_requests"] == 4
    assert perf["request_timing_means"]["ttft_sample_count"] == 4
    assert perf["request_timing_means"]["mean_ttft_ms"] == 25.0  # sample-weighted, not (10 + 30) / 2
    assert perf["decode_rate"]["generated_tokens_with_timing"] == 400
    assert perf["decode_rate"]["inference_decode_time_ms"] == 13000
    assert perf["decode_rate"]["pooled_tokens_per_second"] == pytest.approx(30.769, abs=0.001)
    assert perf["prompt_rate"]["newly_processed_prompt_tokens"] == 200
    assert perf["prompt_rate"]["prompt_processing_time_ms"] == 12500
    assert perf["prompt_rate"]["pooled_tokens_per_second"] == 16.0
    assert preload["server_model_preload_attempts"] == 2
    assert preload["server_model_preload_time_ms"] == 300
    assert preload["snapshot_bytes_restored"] == 4000
    assert preload["snapshot_tokens_restored"] == 400
    assert preload["weighted_mean_snapshot_restore_elapsed_ms_by_tokens"] == 25.0
    assert preload["unweighted_mean_snapshot_restore_elapsed_ms"] == 20.0
    assert (tmp_path / "report" / "report.json").is_file()
    assert "Preload and resume accounting" in (tmp_path / "report" / "report.md").read_text()


def test_report_deduplicates_reimported_ledgers_but_scopes_request_ids_by_run(tmp_path):
    shared_ids = [
        {"type": "request", "event_id": "request:amber:0", "attempt": 1, "kind": "session", "ok": True,
         "predicted_n": 4, "predicted_ms": 20, "ttft_ms": 2},
        {"type": "request", "event_id": "request:amber:1", "attempt": 1, "kind": "session", "ok": False,
         "error": "transient"},
        {"type": "request", "event_id": "request:amber:1", "attempt": 2, "kind": "session", "ok": True,
         "predicted_n": 5, "predicted_ms": 25, "ttft_ms": 3},
        {"type": "preload", "event_id": "physical-preload-id", "kind": "server_model", "ok": True, "elapsed_ms": 40},
        {"type": "restore", "event_id": "physical-restore-id", "mode": "exact_snapshot", "ok": True,
         "elapsed_ms": 4, "restore_ms": 1, "restored_tokens": 9, "snapshot_bytes": 90},
    ]
    run_a = _write_aggregate_run(tmp_path / "run-a", "run-a", shared_ids)
    # A separate physical run can legitimately have the same local request IDs and event labels.
    run_b = _write_aggregate_run(tmp_path / "run-b", "run-b", shared_ids[:1] + shared_ids[3:])

    report = bench.aggregate_runs(
        [str(run_a), str(run_a), str(run_b)], str(tmp_path / "deduplicated-report"))
    preload = report["preload_and_resume_accounting"]

    assert report["run_count"] == 2
    assert report["request_accounting"]["unique_scored_requests"] == 3
    assert report["request_accounting"]["unique_request_attempt_failures"] == 1
    assert report["deduplication"]["duplicate_event_records_ignored"] == len(shared_ids)
    assert report["request_accounting"]["duplicate_scored_request_ids"] == 2
    # Event IDs are interpreted in run scope: the second independent process's preload/restore are counted.
    assert preload["server_model_preload_attempts"] == 2
    assert preload["snapshot_restore_attempts"] == 2
    assert preload["snapshot_tokens_restored"] == 18
    assert preload["duplicate_preload_event_ids"] == 1
    assert preload["duplicate_snapshot_restore_event_ids"] == 1


def test_failed_request_reimport_does_not_count_as_a_duplicate_scored_request(tmp_path):
    run = _write_aggregate_run(tmp_path / "failed-only", "failed-only", [
        {"type": "request", "event_id": "request:amber:0", "attempt": 1, "kind": "session",
         "ok": False, "error": "failed before scoring"},
    ])
    report = bench.aggregate_runs([str(run), str(run)], str(tmp_path / "failed-only-report"))
    assert report["request_accounting"]["unique_scored_requests"] == 0
    assert report["request_accounting"]["unique_request_attempt_failures"] == 1
    assert report["request_accounting"]["duplicate_scored_request_ids"] == 0
    assert report["deduplication"]["duplicate_event_records_ignored"] == 1


def test_report_rejects_conflicting_duplicate_event_ids(tmp_path):
    events = [
        {"type": "request", "event_id": "request:amber:0", "attempt": 1, "kind": "session", "ok": True,
         "predicted_n": 4, "predicted_ms": 20, "ttft_ms": 2},
    ]
    run_a = _write_aggregate_run(tmp_path / "run-a", "same-run", events)
    run_b = _write_aggregate_run(tmp_path / "run-b", "same-run", [
        {**events[0], "predicted_n": 99},
    ])
    with pytest.raises(bench.BenchError, match="conflicting duplicate event"):
        bench.aggregate_runs([str(run_a), str(run_b)], str(tmp_path / "conflict"))


def test_report_cli_parses_repeated_run_arguments(tmp_path):
    args = bench.parse_args(["report", "--run", "one", "--run", "two", "--out", str(tmp_path / "report")])
    assert args.command == "report"
    assert args.run_dirs == ["one", "two"]
    assert args.out == str(tmp_path / "report")



def test_failed_server_preload_remains_importable_for_overhead_accounting(fake_server, model_file, workload_file, tmp_path):
    failing_server = tmp_path / "failing-llama-server"
    script = fake_server.read_text()
    assert "ThreadingHTTPServer((\"127.0.0.1\", port), Handler).serve_forever()" in script
    failing_server.write_text(script.replace(
        "ThreadingHTTPServer((\"127.0.0.1\", port), Handler).serve_forever()",
        "raise SystemExit(7)",
    ))
    failing_server.chmod(0o700)

    out = tmp_path / "failed-preload"
    with pytest.raises(bench.BenchError, match="llama-server exited with 7"):
        run_bench(model_file, failing_server, workload_file, out, "--scenario", "solo", "--slots", "1",
                  "--snapshot-resume")

    summary = json.loads((out / "summary.json").read_text())
    assert summary["preload_start_failed"] is True
    assert summary["complete"] is False
    assert summary["preload_accounting"]["server_model_preload_attempts"] == 1
    assert summary["preload_accounting"]["server_model_preload_failures"] == 1
    assert (out / "summary.md").is_file()
    assert "Pooled decode and prompt rates use summed per-request durations" in (
        (out / "summary.md").read_text()
    )
    events = event_log(out)
    failed_preloads = [e for e in events if e.get("type") == "preload" and not e.get("ok")]
    assert len(failed_preloads) == 1 and failed_preloads[0]["resumed"] is False

    report = bench.aggregate_runs([str(out)], str(tmp_path / "failed-report"))
    assert report["complete"] is False
    assert report["preload_and_resume_accounting"]["server_model_preload_attempts"] == 1
    assert report["preload_and_resume_accounting"]["server_model_preload_failures"] == 1
    assert report["performance_accounting"]["decode_rate"]["pooled_tokens_per_second"] is None



def test_report_rejects_different_benchmark_identities(tmp_path):
    run_a = _write_aggregate_run(tmp_path / "run-a", "run-a", [
        {"type": "request", "event_id": "request:amber:0", "attempt": 1, "kind": "session", "ok": True,
         "predicted_n": 4, "predicted_ms": 20, "ttft_ms": 2},
    ])
    run_b = _write_aggregate_run(tmp_path / "run-b", "run-b", [
        {"type": "request", "event_id": "request:amber:0", "attempt": 1, "kind": "session", "ok": True,
         "predicted_n": 5, "predicted_ms": 25, "ttft_ms": 3},
    ])
    manifest = json.loads((run_b / "manifest.json").read_text())
    manifest["identity"] = {"fixture": "a-different-model-or-setting"}
    manifest["identity_sha256"] = bench.sha256_bytes(bench.canonical_json(manifest["identity"]))
    (run_b / "manifest.json").write_text(json.dumps(manifest))
    with pytest.raises(bench.BenchError, match="different benchmark identities"):
        bench.aggregate_runs([str(run_a), str(run_b)], str(tmp_path / "mismatch"))



def test_preload_resume_count_handles_legacy_and_mixed_event_formats():
    legacy = [
        {"type": "preload", "event_id": "preload:old-1", "kind": "server_model", "ok": True, "elapsed_ms": 10},
        {"type": "preload", "event_id": "preload:old-2", "kind": "server_model", "ok": True, "elapsed_ms": 20},
        {"type": "preload", "event_id": "preload:old-3", "kind": "server_model", "ok": True, "elapsed_ms": 30},
    ]
    assert bench._preload_accounting(legacy)["resume_invocations"] == 2

    mixed = [
        {"type": "preload", "event_id": "preload:old-1", "kind": "server_model", "run_id": "run",
         "ok": True, "elapsed_ms": 10},
        {"type": "preload", "event_id": "preload:old-2", "kind": "server_model", "run_id": "run",
         "ok": True, "elapsed_ms": 20},
        {"type": "preload", "event_id": "preload:new-3", "kind": "server_model", "run_id": "run",
         "ok": True, "elapsed_ms": 30, "resumed": True},
    ]
    assert bench._preload_accounting(mixed)["resume_invocations"] == 2

    current = [
        {"type": "preload", "event_id": "preload:new-1", "kind": "server_model", "run_id": "run",
         "ok": True, "elapsed_ms": 10, "resumed": False},
        {"type": "preload", "event_id": "preload:new-2", "kind": "server_model", "run_id": "run",
         "ok": True, "elapsed_ms": 20, "resumed": True},
    ]
    assert bench._preload_accounting(current)["resume_invocations"] == 1



def test_report_validates_manifest_identity_hash_and_does_not_count_auxiliary_duplicates(tmp_path):
    run = _write_aggregate_run(tmp_path / "run", "run", [
        {"type": "request", "event_id": "request:amber:0", "attempt": 1, "kind": "session", "ok": True,
         "predicted_n": 4, "predicted_ms": 20, "ttft_ms": 2},
        {"type": "request", "event_id": "aux:0", "attempt": 1, "kind": "auxiliary", "ok": True,
         "predicted_n": 2, "predicted_ms": 10, "ttft_ms": 1},
    ])
    report = bench.aggregate_runs([str(run), str(run)], str(tmp_path / "aux-report"))
    assert report["request_accounting"]["unique_scored_requests"] == 1
    assert report["request_accounting"]["unique_auxiliary_requests"] == 1
    assert report["request_accounting"]["duplicate_scored_request_ids"] == 1
    assert report["deduplication"]["duplicate_event_records_ignored"] == 2

    manifest_path = run / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    manifest["identity"]["fixture"] = "mutated-without-updating-hash"
    manifest_path.write_text(json.dumps(manifest))
    with pytest.raises(bench.BenchError, match="manifest identity hash mismatch"):
        bench.aggregate_runs([str(run)], str(tmp_path / "bad-manifest-report"))
