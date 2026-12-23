#!/usr/bin/env python3
"""Hosted-CI CPU throughput A/B harness for pinned LittleBit GGUF and Qwen3 reference files.

This is a llama-bench microbenchmark, not a quality or GPU qualification test.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import platform
import re
import shutil
import statistics
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Sequence

SCHEMA = "omnicortex-littlebit-cpu-throughput/2"
RSS_MARKER = "OMNICORTEX_BENCH_RSS_KIB="
ELAPSED_MARKER = "OMNICORTEX_BENCH_ELAPSED_SEC="


class BenchmarkError(RuntimeError):
    pass


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def trial_order(pair_index: int) -> tuple[str, str]:
    """Alternate AB and BA ordering across paired repetitions."""
    return ("littlebit", "reference") if pair_index % 2 == 0 else ("reference", "littlebit")


def build_llama_bench_command(
    executable: str,
    model: Path,
    *,
    threads: int,
    prompt_tokens: int,
    generation_tokens: int,
    batch_size: int,
    ubatch_size: int,
) -> list[str]:
    return [
        executable, "-m", str(model), "-ngl", "0", "-t", str(threads),
        "-p", str(prompt_tokens), "-n", str(generation_tokens), "-r", "1",
        "-b", str(batch_size), "-ub", str(ubatch_size), "-fa", "off", "-o", "json",
    ]


def parse_llama_bench_json(
    stdout: str,
    *,
    prompt_tokens: int,
    generation_tokens: int,
    threads: int,
) -> dict[str, dict[str, Any]]:
    try:
        rows = json.loads(stdout)
    except json.JSONDecodeError as first_error:
        start = stdout.find("[")
        if start < 0:
            raise BenchmarkError(f"llama-bench did not emit JSON: {first_error}") from first_error
        try:
            rows, _ = json.JSONDecoder().raw_decode(stdout[start:])
        except json.JSONDecodeError as exc:
            raise BenchmarkError(f"llama-bench emitted invalid JSON: {exc}") from exc
    if not isinstance(rows, list) or not rows:
        raise BenchmarkError("llama-bench JSON must be a non-empty array")

    wanted = {(prompt_tokens, 0): "prefill", (0, generation_tokens): "generation"}
    parsed: dict[str, dict[str, Any]] = {}
    for row in rows:
        if not isinstance(row, dict):
            raise BenchmarkError("llama-bench result rows must be objects")
        try:
            key = (int(row["n_prompt"]), int(row["n_gen"]))
        except (KeyError, TypeError, ValueError) as exc:
            raise BenchmarkError("row lacks valid n_prompt/n_gen fields") from exc
        category = wanted.get(key)
        if category is None:
            continue
        if int(row.get("n_threads", -1)) != threads:
            raise BenchmarkError(f"{category} row used an unexpected thread count")
        if int(row.get("n_gpu_layers", -1)) != 0:
            raise BenchmarkError(f"{category} row was not CPU-only")
        backend = str(row.get("backends", "")).upper()
        if backend and backend != "CPU":
            raise BenchmarkError(f"{category} row reported non-CPU backend(s): {backend}")
        samples = row.get("samples_ts")
        if not isinstance(samples, list) or len(samples) != 1:
            raise BenchmarkError(f"{category} row must contain one samples_ts value")
        try:
            rate = float(samples[0])
            avg_rate = float(row["avg_ts"])
            spread = float(row.get("stddev_ts", 0.0))
        except (KeyError, TypeError, ValueError) as exc:
            raise BenchmarkError(f"{category} row has invalid throughput values") from exc
        if not all(math.isfinite(value) and value > 0 for value in (rate, avg_rate)):
            raise BenchmarkError(f"{category} throughput must be finite and positive")
        if not math.isfinite(spread) or spread < 0:
            raise BenchmarkError(f"{category} standard deviation is invalid")
        parsed[category] = {
            "tokens_per_second": rate,
            "llama_bench_avg_tokens_per_second": avg_rate,
            "llama_bench_stddev_tokens_per_second": spread,
            "build_commit": row.get("build_commit"),
            "cpu_info": row.get("cpu_info"),
            "backends": row.get("backends"),
            "model_type": row.get("model_type"),
            "model_size_bytes_reported_by_runtime": row.get("model_size"),
            "model_parameter_count": row.get("model_n_params"),
            "n_batch": row.get("n_batch"),
            "n_ubatch": row.get("n_ubatch"),
            "n_threads": row.get("n_threads"),
            "n_gpu_layers": row.get("n_gpu_layers"),
            "test_time": row.get("test_time"),
        }
    missing = {"prefill", "generation"} - parsed.keys()
    if missing:
        raise BenchmarkError(f"llama-bench output omitted: {', '.join(sorted(missing))}")
    return parsed


def summarize(values: list[float]) -> dict[str, float | int]:
    if not values:
        raise BenchmarkError("cannot summarize an empty measurement set")
    if not all(math.isfinite(value) for value in values):
        raise BenchmarkError("measurements must be finite")
    return {
        "count": len(values),
        "mean": statistics.mean(values),
        "median": statistics.median(values),
        "stdev": statistics.stdev(values) if len(values) > 1 else 0.0,
        "min": min(values),
        "max": max(values),
    }


def parse_time_markers(stderr: str) -> tuple[int | None, float | None]:
    rss = re.search(r"^" + re.escape(RSS_MARKER) + r"(\d+)$", stderr, re.MULTILINE)
    elapsed = re.search(r"^" + re.escape(ELAPSED_MARKER) + r"([0-9.]+)$", stderr, re.MULTILINE)
    return (int(rss.group(1)) if rss else None, float(elapsed.group(1)) if elapsed else None)


def cpu_fingerprint(path: Path = Path("/proc/cpuinfo")) -> dict[str, Any]:
    """Return the first logical CPU identity and exposed ISA feature flags."""
    if not path.is_file():
        return {}
    fields: dict[str, Any] = {}
    features: set[str] = set()
    names = {
        "vendor_id": "cpu_vendor_id",
        "cpu family": "cpu_family",
        "model": "cpu_model",
        "stepping": "cpu_stepping",
        "microcode": "cpu_microcode",
        "model name": "cpu_model_name",
        "hardware": "cpu_model_name",
    }
    seen_processor = False
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        key, separator, value = line.partition(":")
        if not separator:
            continue
        normalized = key.strip().lower()
        value = value.strip()
        if normalized == "processor":
            if seen_processor:
                break
            seen_processor = True
        if normalized in {"flags", "features"}:
            features.update(value.split())
        elif normalized in names:
            fields[names[normalized]] = value
    if features:
        fields["cpu_features"] = sorted(features)
    return fields


def cpu_governor() -> str | None:
    path = Path("/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor")
    if path.is_file():
        return path.read_text(encoding="utf-8", errors="replace").strip() or None
    return None


def cmake_build_metadata(executable: str) -> dict[str, Any]:
    """Capture the effective CMake cache options used to compile llama-bench."""
    build_dir = Path(executable).expanduser().resolve().parent.parent
    cache_path = build_dir / "CMakeCache.txt"
    if not cache_path.is_file():
        return {"available": False, "cache_path": str(cache_path), "settings": {}}
    wanted = {
        "CMAKE_BUILD_TYPE",
        "CMAKE_CXX_COMPILER",
        "CMAKE_CXX_COMPILER_ID",
        "CMAKE_CXX_COMPILER_VERSION",
        "CMAKE_CXX_FLAGS",
        "CMAKE_GENERATOR",
    }
    settings: dict[str, str] = {}
    for line in cache_path.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line or line.startswith(("//", "#")) or "=" not in line:
            continue
        left, value = line.split("=", 1)
        name = left.split(":", 1)[0]
        if name.startswith("GGML_") or name in wanted:
            settings[name] = value
    return {"available": True, "cache_path": str(cache_path), "settings": dict(sorted(settings.items()))}


def markdown_report(report: dict[str, Any]) -> str:
    lines = [
        "# LittleBit hosted CPU throughput benchmark",
        "",
        f"**Status:** {report['status']}",
        "",
        "This CPU-only llama-bench microbenchmark measures prompt-processing and token-generation throughput in separate fresh processes. It does not measure answer quality, tokenizer/sampling overhead, server time-to-first-token, concurrency, or GPU performance.",
        "",
        "The LittleBit GGUF is an independently published experimental Qwen3-0.6B research checkpoint, not a model produced by OmniCortex's SamsungLabs/LittleBit Hugging Face trainer. Its publisher cautions that its answer quality is weak and positions it as a tooling research artifact.",
        "",
        "## Inputs",
        "",
        "| Model | llama-bench model type | SHA-256 | File size |",
        "|---|---|---|---:|",
    ]
    for label in ("littlebit", "reference"):
        model = report["models"][label]
        model_type = model.get("runtime_model_type") or "not reported"
        lines.append(f"| {label} | {model_type} | {model['sha256']} | {model['file_size_bytes']:,} bytes |")
    lines.extend([
        "",
        f"- Runtime repository: {report['runtime']['repository']} at {report['runtime']['repository_commit']}",
        f"- llama.cpp submodule: {report['runtime']['llama_cpp_commit']}",
        f"- llama-bench build commit: {report['runtime']['llama_bench_build_commit'] or 'not reported'}",
        f"- Runner: {report['environment']['platform']} / {report['environment']['architecture']}",
        f"- Benchmark replica: {report['environment'].get('benchmark_replica') or 'single run'}",
        f"- CPU: {report['environment']['cpu_info'] or 'not reported'}",
        f"- CPU vendor/family/model/stepping: {report['environment'].get('cpu_vendor_id', 'n/a')} / {report['environment'].get('cpu_family', 'n/a')} / {report['environment'].get('cpu_model', 'n/a')} / {report['environment'].get('cpu_stepping', 'n/a')}",
        f"- CPU governor: {report['environment'].get('cpu_governor') or 'not exposed'}",
        f"- CPU ISA flags: {', '.join(report['environment'].get('cpu_features', [])) or 'not exposed'}",
        f"- CMake settings: {', '.join(f'{key}={value}' for key, value in report.get('build', {}).get('settings', {}).items()) or 'not available'}",
        f"- Settings: {report['settings']['threads']} threads; prompt {report['settings']['prompt_tokens']} tokens; generation {report['settings']['generation_tokens']} tokens; batch {report['settings']['batch_size']}; microbatch {report['settings']['ubatch_size']}; {report['settings']['repetitions']} paired repetitions; CPU only.",
        "",
        "## Results",
        "",
        "| Workload | LittleBit median tok/s | Reference median tok/s | LittleBit / reference |",
        "|---|---:|---:|---:|",
    ])
    for category, title in (("prefill", "Prompt processing"), ("generation", "Token generation")):
        summary = report["summary"]["throughput"].get(category, {})
        lb = summary.get("littlebit")
        ref = summary.get("reference")
        ratio = summary.get("littlebit_to_reference_median_ratio")
        lines.append(
            f"| {title} | {lb['median']:.2f} | {ref['median']:.2f} | {ratio:.3f}x |"
            if lb and ref and ratio is not None
            else f"| {title} | incomplete | incomplete | n/a |"
        )
    rss = report["summary"]["peak_rss_kib"]
    lb_rss, ref_rss = rss.get("littlebit"), rss.get("reference")
    rss_ratio = rss.get("littlebit_to_reference_median_ratio")
    lines.extend([
        "",
        "| Process peak RSS | LittleBit median | Reference median | LittleBit / reference |",
        "|---|---:|---:|---:|",
        (
            f"| Maximum resident set size | {lb_rss['median']:,.0f} KiB | {ref_rss['median']:,.0f} KiB | {rss_ratio:.3f}x |"
            if lb_rss and ref_rss and rss_ratio is not None
            else "| Maximum resident set size | incomplete | incomplete | n/a |"
        ),
        "",
        f"**File-size ratio (LittleBit / reference):** {report['summary']['littlebit_to_reference_file_size_ratio']:.3f}x.",
        "",
        "Every trial, command, process wall time, peak RSS, and raw stdout/stderr are retained. llama-bench's default warm-up remains enabled; each timed result is one internal repetition in a new process. Paired trial order alternates AB/BA.",
        "",
        "## Qualification limits",
        "",
        "- These values characterize this GitHub-hosted x86-64 CPU runner, this pinned runtime, these two Qwen3-0.6B GGUF files, and the recorded settings only.",
        "- The LittleBit model is an independently published research checkpoint and the runtime is its separately maintained patched llama.cpp fork. This does not test OmniCortex's HF/PyTorch LittleBit loader or GGUF importer.",
        "- The checkpoints use different quantizations and have different file sizes. This is a size/speed comparison, not a quality-equivalent comparison.",
        "- No perplexity, paired TestQA, KL, Truth Probe, H-Neuron/CETT, output fidelity, TTFT, server concurrency, power, thermal, MI50/gfx906, ROCm/HIP, ARM, or physical-hardware qualification is performed.",
        "- Higher throughput must not be interpreted as a model-quality or deployment acceptance result.",
        "",
        "## Trial completeness",
        "",
        f"- Expected paired repetitions: {report['settings']['repetitions']}",
        f"- Successful process trials: {len(report['trials'])}",
        f"- Failed process trials: {len(report['failures'])}",
        f"- Complete: {'yes' if report['status'] == 'complete' else 'no'}",
        "",
    ])
    if report["failures"]:
        lines.extend(["### Failures", ""])
        for failure in report["failures"]:
            lines.append(f"- Pair {failure['pair_index']}, {failure['model']}: {failure['error']}")
        lines.append("")
    return "\n".join(lines)


def run(args: argparse.Namespace) -> dict[str, Any]:
    output = Path(args.output_dir).expanduser().resolve()
    output.mkdir(parents=True, exist_ok=True)
    logs = output / "raw"
    logs.mkdir(parents=True, exist_ok=True)

    executable = shutil.which(args.llama_bench) if not Path(args.llama_bench).is_file() else str(Path(args.llama_bench).resolve())
    if not executable:
        raise BenchmarkError(f"llama-bench executable not found: {args.llama_bench}")
    if not Path(args.time_binary).is_file():
        raise BenchmarkError(f"GNU time executable not found: {args.time_binary}")

    model_paths = {
        "littlebit": Path(args.littlebit_model).expanduser().resolve(),
        "reference": Path(args.reference_model).expanduser().resolve(),
    }
    expected_hashes = {
        "littlebit": args.littlebit_sha256.lower(),
        "reference": args.reference_sha256.lower(),
    }
    models: dict[str, Any] = {}
    for label, path in model_paths.items():
        if not path.is_file():
            raise BenchmarkError(f"{label} model file is missing: {path}")
        actual = sha256_file(path)
        if actual != expected_hashes[label]:
            raise BenchmarkError(f"{label} SHA-256 mismatch: expected {expected_hashes[label]}, got {actual}")
        models[label] = {"path": str(path), "sha256": actual, "file_size_bytes": path.stat().st_size}

    report: dict[str, Any] = {
        "schema": SCHEMA,
        "status": "incomplete",
        "scope": "hosted-cpu-throughput-microbenchmark-only",
        "runtime": {
            "repository": args.runtime_repository,
            "repository_commit": args.runtime_commit,
            "llama_cpp_commit": args.llama_cpp_commit,
            "llama_bench_path": executable,
            "llama_bench_build_commit": None,
        },
        "models": models,
        "build": cmake_build_metadata(executable),
        "environment": {
            "platform": platform.platform(),
            "architecture": platform.machine(),
            "python": sys.version.split()[0],
            "cpu_info": cpu_fingerprint().get("cpu_model_name") or platform.processor() or None,
            **cpu_fingerprint(),
            "cpu_governor": cpu_governor(),
            "logical_cpu_count": os.cpu_count(),
            "runner_os": os.environ.get("RUNNER_OS"),
            "runner_arch": os.environ.get("RUNNER_ARCH"),
            "image_os": os.environ.get("ImageOS"),
            "benchmark_replica": os.environ.get("LITTLEBIT_BENCH_REPLICA"),
        },
        "settings": {
            "threads": args.threads,
            "prompt_tokens": args.prompt_tokens,
            "generation_tokens": args.generation_tokens,
            "batch_size": args.batch_size,
            "ubatch_size": args.ubatch_size,
            "repetitions": args.repetitions,
            "timeout_seconds_per_process": args.timeout_seconds,
            "n_gpu_layers": 0,
            "llama_bench_repetitions_per_process": 1,
            "warmup": "llama-bench default warm-up enabled",
            "trial_order": "alternating AB/BA pairs",
        },
        "trials": [],
        "failures": [],
    }

    for pair in range(args.repetitions):
        order = trial_order(pair)
        for label in order:
            pair_number = pair + 1
            stem = f"pair-{pair_number:02d}-{label}"
            stdout_path = logs / f"{stem}.stdout.json"
            stderr_path = logs / f"{stem}.stderr.log"
            llama_command = build_llama_bench_command(
                executable,
                model_paths[label],
                threads=args.threads,
                prompt_tokens=args.prompt_tokens,
                generation_tokens=args.generation_tokens,
                batch_size=args.batch_size,
                ubatch_size=args.ubatch_size,
            )
            time_format = RSS_MARKER + "%M\\n" + ELAPSED_MARKER + "%e"
            command = [args.time_binary, "-f", time_format, *llama_command]
            started = time.perf_counter()
            try:
                completed = subprocess.run(
                    command,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=args.timeout_seconds,
                    check=False,
                )
                wrapper_elapsed = time.perf_counter() - started
                stdout_path.write_text(completed.stdout, encoding="utf-8")
                stderr_path.write_text(completed.stderr, encoding="utf-8")
                rss_kib, elapsed = parse_time_markers(completed.stderr)
                if completed.returncode != 0:
                    raise BenchmarkError(f"llama-bench exited {completed.returncode}; see {stderr_path.relative_to(output)}")
                measurements = parse_llama_bench_json(
                    completed.stdout,
                    prompt_tokens=args.prompt_tokens,
                    generation_tokens=args.generation_tokens,
                    threads=args.threads,
                )
                if rss_kib is None or elapsed is None:
                    raise BenchmarkError("GNU time did not report elapsed time and peak RSS")
                report["trials"].append({
                    "pair_index": pair_number,
                    "model": label,
                    "order": "AB" if order[0] == "littlebit" else "BA",
                    "measurements": measurements,
                    "process_elapsed_seconds": elapsed,
                    "wrapper_elapsed_seconds": wrapper_elapsed,
                    "peak_rss_kib": rss_kib,
                    "command": command,
                    "stdout_log": str(stdout_path.relative_to(output)),
                    "stderr_log": str(stderr_path.relative_to(output)),
                })
            except subprocess.TimeoutExpired as exc:
                stdout_text = exc.stdout.decode("utf-8", "replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
                stderr_text = exc.stderr.decode("utf-8", "replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
                stdout_path.write_text(stdout_text, encoding="utf-8")
                stderr_path.write_text(stderr_text, encoding="utf-8")
                report["failures"].append({
                    "pair_index": pair_number,
                    "model": label,
                    "error": f"timed out after {args.timeout_seconds} seconds",
                    "stdout_log": str(stdout_path.relative_to(output)),
                    "stderr_log": str(stderr_path.relative_to(output)),
                })
            except (BenchmarkError, OSError, ValueError, KeyError) as exc:
                report["failures"].append({
                    "pair_index": pair_number,
                    "model": label,
                    "error": str(exc),
                    "stdout_log": str(stdout_path.relative_to(output)),
                    "stderr_log": str(stderr_path.relative_to(output)),
                })

    for label in ("littlebit", "reference"):
        reported_types = sorted({
            str(trial["measurements"]["prefill"].get("model_type"))
            for trial in report["trials"] if trial["model"] == label and trial["measurements"]["prefill"].get("model_type")
        })
        if len(reported_types) == 1:
            models[label]["runtime_model_type"] = reported_types[0]
        elif len(reported_types) > 1:
            raise BenchmarkError(f"{label} runtime model type changed between trials: {reported_types}")

    report["status"] = (
        "complete" if len(report["trials"]) == args.repetitions * 2 and not report["failures"]
        else "incomplete"
    )
    if report["trials"]:
        report["runtime"]["llama_bench_build_commit"] = report["trials"][0]["measurements"]["prefill"].get("build_commit")

    summary: dict[str, Any] = {"throughput": {}, "peak_rss_kib": {}}
    for category in ("prefill", "generation"):
        category_summary: dict[str, Any] = {}
        for label in ("littlebit", "reference"):
            values = [
                trial["measurements"][category]["tokens_per_second"]
                for trial in report["trials"] if trial["model"] == label
            ]
            if values:
                category_summary[label] = summarize(values)
        if set(category_summary) == {"littlebit", "reference"}:
            category_summary["littlebit_to_reference_median_ratio"] = (
                category_summary["littlebit"]["median"] / category_summary["reference"]["median"]
            )
        summary["throughput"][category] = category_summary

    for label in ("littlebit", "reference"):
        values = [float(t["peak_rss_kib"]) for t in report["trials"] if t["model"] == label]
        if values:
            summary["peak_rss_kib"][label] = summarize(values)
    if set(summary["peak_rss_kib"]) == {"littlebit", "reference"}:
        summary["peak_rss_kib"]["littlebit_to_reference_median_ratio"] = (
            summary["peak_rss_kib"]["littlebit"]["median"] / summary["peak_rss_kib"]["reference"]["median"]
        )
    summary["littlebit_to_reference_file_size_ratio"] = (
        models["littlebit"]["file_size_bytes"] / models["reference"]["file_size_bytes"]
    )
    report["summary"] = summary

    (output / "littlebit-cpu-benchmark.json").write_text(
        json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8"
    )
    (output / "littlebit-cpu-benchmark.md").write_text(markdown_report(report), encoding="utf-8")
    return report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--llama-bench", required=True)
    parser.add_argument("--littlebit-model", required=True)
    parser.add_argument("--reference-model", required=True)
    parser.add_argument("--littlebit-sha256", required=True)
    parser.add_argument("--reference-sha256", required=True)
    parser.add_argument("--runtime-repository", required=True)
    parser.add_argument("--runtime-commit", required=True)
    parser.add_argument("--llama-cpp-commit", required=True)
    parser.add_argument("--output-dir", default="artifacts/littlebit-cpu-bench")
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--prompt-tokens", type=int, default=128)
    parser.add_argument("--generation-tokens", type=int, default=32)
    parser.add_argument("--batch-size", type=int, default=2048)
    parser.add_argument("--ubatch-size", type=int, default=512)
    parser.add_argument("--repetitions", type=int, default=5)
    parser.add_argument("--timeout-seconds", type=int, default=600)
    parser.add_argument("--time-binary", default="/usr/bin/time")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    for name in ("threads", "prompt_tokens", "generation_tokens", "batch_size", "ubatch_size", "repetitions", "timeout_seconds"):
        if getattr(args, name) <= 0:
            parser.error(f"--{name.replace('_', '-')} must be positive")
    try:
        report = run(args)
    except (BenchmarkError, OSError) as exc:
        print(f"LittleBit CPU benchmark setup failed: {exc}", file=sys.stderr)
        return 2
    print(json.dumps({
        "status": report["status"],
        "successful_trials": len(report["trials"]),
        "failed_trials": len(report["failures"]),
        "report": str(Path(args.output_dir) / "littlebit-cpu-benchmark.json"),
    }, indent=2))
    return 0 if report["status"] == "complete" else 1


if __name__ == "__main__":
    raise SystemExit(main())
