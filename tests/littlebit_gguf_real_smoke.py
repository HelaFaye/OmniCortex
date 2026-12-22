#!/usr/bin/env python3
"""Exercise a converted real Qwen3 GGUF checkpoint with a CPU forward pass."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkpoint", required=True, type=Path)
    parser.add_argument("--expected-source-sha256", required=True)
    parser.add_argument("--report", required=True, type=Path)
    parser.add_argument("--runner-hardware", required=True, type=Path)
    args = parser.parse_args()

    hardware_path = args.runner_hardware.resolve()
    if not hardware_path.is_file():
        raise SystemExit(f"runner hardware record missing: {hardware_path}")
    hardware = json.loads(hardware_path.read_text(encoding="utf-8"))
    if hardware.get("schema") != "omnicortex.runner-hardware/1":
        raise SystemExit("runner hardware record has an unsupported schema")
    runner_hardware = {
        "file": hardware_path.name,
        "sha256": hashlib.sha256(hardware_path.read_bytes()).hexdigest(),
        "schema": hardware["schema"],
        "captured_at_utc": hardware.get("captured_at_utc"),
    }

    checkpoint = args.checkpoint.resolve()
    manifest_path = checkpoint / "omnicortex-gguf-source-manifest.json"
    if not manifest_path.is_file():
        raise SystemExit(f"conversion manifest missing: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    actual_sha = manifest["source"]["sha256"]
    if actual_sha != args.expected_source_sha256:
        raise SystemExit(
            f"source hash mismatch: manifest={actual_sha}, expected={args.expected_source_sha256}"
        )
    if manifest["source"]["architecture"] != "qwen3":
        raise SystemExit("manifest source architecture is not qwen3")
    if manifest["source"]["file_type"] != "MOSTLY_Q6_K":
        raise SystemExit("manifest source file type is not MOSTLY_Q6_K")
    if manifest["conversion"]["model_type"] != "qwen3":
        raise SystemExit("converted manifest model type is not qwen3")

    shards = sorted(checkpoint.glob("*.safetensors"))
    if not shards or list(checkpoint.glob("*.bin")):
        raise SystemExit("checkpoint must contain safetensors and no pickle-based .bin weights")

    dtype_name = manifest["conversion"]["dtype"]
    dtype = {
        "bfloat16": torch.bfloat16,
        "float16": torch.float16,
        "float32": torch.float32,
    }.get(dtype_name)
    if dtype is None:
        raise SystemExit(f"unsupported recorded output dtype: {dtype_name}")

    tokenizer = AutoTokenizer.from_pretrained(
        str(checkpoint), local_files_only=True, trust_remote_code=False
    )
    vocab = tokenizer.get_vocab()
    if not vocab:
        raise SystemExit("saved tokenizer vocabulary is empty")
    vocab_payload = json.dumps(
        vocab, sort_keys=True, ensure_ascii=False, separators=(",", ":")
    )
    vocab_sha = hashlib.sha256(vocab_payload.encode("utf-8")).hexdigest()
    if vocab_sha != manifest["conversion"]["tokenizer_vocab_sha256"]:
        raise SystemExit("saved tokenizer vocabulary does not match the conversion manifest")

    torch.set_num_threads(2)
    model = AutoModelForCausalLM.from_pretrained(
        str(checkpoint),
        torch_dtype=dtype,
        device_map={"": "cpu"},
        low_cpu_mem_usage=True,
        local_files_only=True,
        trust_remote_code=False,
    )
    if model.config.model_type != "qwen3":
        raise SystemExit(f"loaded model type is {model.config.model_type!r}, not qwen3")
    model.eval()

    inputs = tokenizer("OmniCortex GGUF conversion smoke test.", return_tensors="pt")
    if inputs["input_ids"].numel() < 2:
        raise SystemExit("tokenizer produced too few tokens for a forward pass")
    with torch.inference_mode():
        logits = model(**inputs).logits
    if logits.ndim != 3 or logits.shape[0] != 1 or logits.shape[-1] != model.config.vocab_size:
        raise SystemExit(f"unexpected logits shape: {tuple(logits.shape)}")
    if not bool(torch.isfinite(logits).all().item()):
        raise SystemExit("CPU forward pass produced non-finite logits")

    report = {
        "schema": "omnicortex-littlebit-gguf-real-smoke/1",
        "runner_hardware": runner_hardware,
        "source_sha256": actual_sha,
        "source_file_type": manifest["source"]["file_type"],
        "source_architecture": manifest["source"]["architecture"],
        "transformers_version": manifest["conversion"]["transformers_version"],
        "output_dtype": dtype_name,
        "model_type": model.config.model_type,
        "tokenizer_vocab_size": len(vocab),
        "tokenizer_vocab_sha256": vocab_sha,
        "input_token_count": int(inputs["input_ids"].shape[-1]),
        "logits_shape": [int(x) for x in logits.shape],
        "logits_finite": True,
        "safetensors_shards": [p.name for p in shards],
        "execution_device": "cpu",
        "qualification": "real-file-import-and-forward-smoke-only",
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
