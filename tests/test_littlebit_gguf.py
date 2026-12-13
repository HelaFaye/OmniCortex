"""Regression tests for the Qwen3 Q6_K -> HF checkpoint exploration."""

from __future__ import annotations

import sys
from enum import IntEnum
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import littlebit_gguf  # noqa: E402


class FakeFileType(IntEnum):
    MOSTLY_Q6_K = 18
    MOSTLY_Q5_K = 17


class FakeQuantType(IntEnum):
    Q6_K = 14
    F16 = 1


class FakeField:
    def __init__(self, value):
        self.value = value

    def contents(self):
        return self.value


class FakeTensor:
    def __init__(self, name, tensor_type, shape, stored_bytes):
        self.name = name
        self.tensor_type = tensor_type
        self.shape = shape
        self.n_elements = 1
        for dim in shape:
            self.n_elements *= dim
        self.n_bytes = stored_bytes


class FakeReader:
    fields = {
        "general.architecture": FakeField("qwen3"),
        "general.name": FakeField("Qwen3-8B"),
        "general.file_type": FakeField(int(FakeFileType.MOSTLY_Q6_K)),
        "general.quantization_version": FakeField(2),
        "split.count": FakeField(1),
        "split.no": FakeField(0),
    }
    tensors = [
        FakeTensor("token_embd.weight", FakeQuantType.Q6_K, [4096, 151936], 400_000_000),
        FakeTensor("blk.0.attn_q.weight", FakeQuantType.Q6_K, [4096, 4096], 14_000_000),
        FakeTensor("output_norm.weight", FakeQuantType.F16, [4096], 8192),
    ]

    def __init__(self, path):
        self.path = path


def install_fake_gguf(monkeypatch):
    fake = SimpleNamespace(GGUFReader=FakeReader, LlamaFileType=FakeFileType)
    monkeypatch.setitem(sys.modules, "gguf", fake)


def test_inspect_reads_metadata_and_tensor_table_without_materializing_data(tmp_path, monkeypatch):
    install_fake_gguf(monkeypatch)
    source = tmp_path / "qwen3-q6_k.gguf"
    source.write_bytes(b"GGUF fixture")

    report = littlebit_gguf.inspect_gguf(source)

    assert report["architecture"] == "qwen3"
    assert report["file_type"] == "MOSTLY_Q6_K"
    assert report["split_count"] == 1
    assert report["tensor_count"] == 3
    assert report["q6_k_tensor_count"] == 2
    assert report["parameter_count_from_tensor_shapes"] == 4096 * 151936 + 4096 * 4096 + 4096
    assert report["inspection_mode"] == "metadata-and-tensor-table-only"
    assert {row["ggml_type"] for row in report["tensors"]} == {"Q6_K", "F16"}


def test_validate_accepts_dense_qwen3_q6k():
    report = {
        "architecture": "qwen3",
        "file_type": "MOSTLY_Q6_K",
        "split_count": 1,
        "split_number": 0,
        "q6_k_tensor_count": 1,
    }
    littlebit_gguf.validate_qwen3_q6k(report)


@pytest.mark.parametrize("architecture", ["qwen3_moe", "qwen3vl", "qwen4", "deepseek4", None])
def test_validate_rejects_other_architectures(architecture):
    report = {
        "architecture": architecture,
        "file_type": "MOSTLY_Q6_K",
        "split_count": 1,
        "split_number": 0,
        "q6_k_tensor_count": 1,
    }
    with pytest.raises(littlebit_gguf.LittleBitGGUFError, match="dense Qwen3"):
        littlebit_gguf.validate_qwen3_q6k(report)


def test_validate_rejects_wrong_file_type():
    report = {
        "architecture": "qwen3",
        "file_type": "MOSTLY_Q5_K",
        "split_count": 1,
        "split_number": 0,
        "q6_k_tensor_count": 1,
    }
    with pytest.raises(littlebit_gguf.LittleBitGGUFError, match="MOSTLY_Q6_K"):
        littlebit_gguf.validate_qwen3_q6k(report)


def test_validate_rejects_split_gguf():
    report = {
        "architecture": "qwen3",
        "file_type": "MOSTLY_Q6_K",
        "split_count": 2,
        "split_number": 0,
        "q6_k_tensor_count": 1,
    }
    with pytest.raises(littlebit_gguf.LittleBitGGUFError, match="split GGUFs"):
        littlebit_gguf.validate_qwen3_q6k(report)


def test_validate_rejects_missing_q6k_tensors():
    report = {
        "architecture": "qwen3",
        "file_type": "MOSTLY_Q6_K",
        "split_count": 1,
        "split_number": 0,
        "q6_k_tensor_count": 0,
    }
    with pytest.raises(littlebit_gguf.LittleBitGGUFError, match="contains no Q6_K"):
        littlebit_gguf.validate_qwen3_q6k(report)


def test_loading_info_fails_closed_for_uninitialized_parameters():
    with pytest.raises(littlebit_gguf.LittleBitGGUFError, match="partially initialized"):
        littlebit_gguf._verify_loading_info(
            {"missing_keys": ["model.layers.0.self_attn.q_proj.weight"]},
            tie_word_embeddings=False,
        )


def test_loading_info_allows_only_tied_lm_head_missing():
    littlebit_gguf._verify_loading_info(
        {"missing_keys": ["lm_head.weight"], "unexpected_keys": [], "mismatched_keys": [], "error_msgs": []},
        tie_word_embeddings=True,
    )



def test_json_safe_normalizes_set_and_tuple_metadata_deterministically():
    value = {
        "architectures": {"Qwen3ForCausalLM", "Qwen3Model"},
        "loading": {
            "missing_keys": frozenset({"lm_head.weight", "embed_tokens.weight"}),
            "nested": ("q_proj", "k_proj"),
        },
    }
    normalized = littlebit_gguf._json_safe(value)
    assert normalized == {
        "architectures": ["Qwen3ForCausalLM", "Qwen3Model"],
        "loading": {
            "missing_keys": ["embed_tokens.weight", "lm_head.weight"],
            "nested": ["q_proj", "k_proj"],
        },
    }
    # A second serialization must not depend on hash/set iteration order.
    import json
    assert json.loads(json.dumps(normalized, sort_keys=True)) == normalized
