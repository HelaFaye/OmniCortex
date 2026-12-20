"""Unit tests for the hosted LittleBit CPU benchmark harness."""
from __future__ import annotations

import json
import statistics
from pathlib import Path

import pytest

from scripts import littlebit_cpu_bench as bench


def _rows():
    common = {
        "build_commit": "abc123",
        "cpu_info": "Test CPU",
        "backends": "CPU",
        "model_type": "Qwen3 0.6B",
        "n_batch": 2048,
        "n_ubatch": 512,
        "n_threads": 4,
        "n_gpu_layers": 0,
    }
    return [
        {**common, "n_prompt": 128, "n_gen": 0, "samples_ts": [120.0], "avg_ts": 120.0, "stddev_ts": 0.0},
        {**common, "n_prompt": 0, "n_gen": 32, "samples_ts": [30.0], "avg_ts": 30.0, "stddev_ts": 0.0},
    ]


def test_parse_llama_bench_json_separates_prefill_and_generation():
    parsed = bench.parse_llama_bench_json(json.dumps(_rows()), prompt_tokens=128, generation_tokens=32, threads=4)
    assert parsed["prefill"]["tokens_per_second"] == 120.0
    assert parsed["generation"]["tokens_per_second"] == 30.0
    assert parsed["prefill"]["build_commit"] == "abc123"


def test_parse_llama_bench_json_accepts_diagnostic_prefix():
    parsed = bench.parse_llama_bench_json("diagnostic line\n" + json.dumps(_rows()), prompt_tokens=128, generation_tokens=32, threads=4)
    assert set(parsed) == {"prefill", "generation"}


def test_parser_rejects_non_cpu_backend():
    rows = _rows()
    rows[0]["backends"] = "CPU,CUDA"
    with pytest.raises(bench.BenchmarkError, match="non-CPU"):
        bench.parse_llama_bench_json(json.dumps(rows), prompt_tokens=128, generation_tokens=32, threads=4)


def test_parser_rejects_missing_generation_row():
    with pytest.raises(bench.BenchmarkError, match="omitted"):
        bench.parse_llama_bench_json(json.dumps(_rows()[:1]), prompt_tokens=128, generation_tokens=32, threads=4)


def test_parser_rejects_wrong_thread_count():
    rows = _rows()
    rows[0]["n_threads"] = 2
    with pytest.raises(bench.BenchmarkError, match="thread count"):
        bench.parse_llama_bench_json(json.dumps(rows), prompt_tokens=128, generation_tokens=32, threads=4)


def test_parser_rejects_non_finite_rate():
    rows = _rows()
    rows[0]["samples_ts"] = [float("nan")]
    with pytest.raises(bench.BenchmarkError, match="finite and positive"):
        bench.parse_llama_bench_json(json.dumps(rows), prompt_tokens=128, generation_tokens=32, threads=4)


def test_pair_order_alternates():
    assert bench.trial_order(0) == ("littlebit", "reference")
    assert bench.trial_order(1) == ("reference", "littlebit")
    assert bench.trial_order(2) == ("littlebit", "reference")
    assert bench.trial_order(3) == ("reference", "littlebit")


def test_summary_reports_dispersion():
    values = [1.0, 2.0, 3.0, 4.0, 5.0]
    result = bench.summarize(values)
    assert result["count"] == 5
    assert result["mean"] == statistics.mean(values)
    assert result["median"] == 3.0
    assert result["stdev"] == statistics.stdev(values)


def test_command_forces_cpu_and_one_measurement_per_process():
    command = bench.build_llama_bench_command(
        "llama-bench", Path("model.gguf"), threads=4,
        prompt_tokens=128, generation_tokens=32, batch_size=2048, ubatch_size=512,
    )
    assert command[command.index("-ngl") + 1] == "0"
    assert command[command.index("-t") + 1] == "4"
    assert command[command.index("-r") + 1] == "1"
    assert command[command.index("-o") + 1] == "json"
