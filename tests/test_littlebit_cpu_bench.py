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



def test_cpu_fingerprint_reads_identity_and_instruction_features(tmp_path):
    source = tmp_path / "cpuinfo"
    source.write_text("""processor : 0
vendor_id : GenuineIntel
cpu family : 6
model : 173
stepping : 4
microcode : 0x1234
model name : Example Xeon
flags : fpu avx avx2 avx512f fma

processor : 1
model name : ignored second CPU
""", encoding="utf-8")
    info = bench.cpu_fingerprint(source)
    assert info["cpu_vendor_id"] == "GenuineIntel"
    assert info["cpu_family"] == "6"
    assert info["cpu_model"] == "173"
    assert info["cpu_stepping"] == "4"
    assert info["cpu_microcode"] == "0x1234"
    assert info["cpu_model_name"] == "Example Xeon"
    # Every flag the kernel reports is kept (sorted), including fpu.
    assert info["cpu_features"] == ["avx", "avx2", "avx512f", "fma", "fpu"]


def test_cmake_build_metadata_captures_native_cpu_settings(tmp_path):
    build_dir = tmp_path / "build"
    binary_dir = build_dir / "bin"
    binary_dir.mkdir(parents=True)
    executable = binary_dir / "llama-bench"
    executable.write_text("", encoding="utf-8")
    (build_dir / "CMakeCache.txt").write_text("""CMAKE_BUILD_TYPE:STRING=Release
CMAKE_CXX_COMPILER:FILEPATH=/usr/bin/g++
GGML_NATIVE:BOOL=ON
GGML_AVX512:BOOL=ON
NOT_RELEVANT:BOOL=ON
""", encoding="utf-8")
    metadata = bench.cmake_build_metadata(str(executable))
    assert metadata["available"] is True
    assert metadata["settings"]["CMAKE_BUILD_TYPE"] == "Release"
    assert metadata["settings"]["CMAKE_CXX_COMPILER"] == "/usr/bin/g++"
    assert metadata["settings"]["GGML_NATIVE"] == "ON"
    assert metadata["settings"]["GGML_AVX512"] == "ON"
    assert "NOT_RELEVANT" not in metadata["settings"]
