#!/usr/bin/env python3
"""Inspect Q6_K GGUFs and import supported Qwen3 files as HF safetensors for LittleBit.

The importer dequantizes the GGUF into ordinary model weights. It does not
recover the original pre-quantization checkpoint and does not itself run
LittleBit training.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any

from gguf_utils import read_kv


class LittleBitGGUFError(RuntimeError):
    """Invalid GGUF input or an unsupported conversion environment."""


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _tensor_type_name(tensor: Any) -> str:
    value = getattr(tensor, "tensor_type", None)
    return getattr(value, "name", str(value))


def _tensor_bytes(tensor: Any) -> int:
    value = getattr(tensor, "n_bytes", None)
    if value is not None:
        return int(value)
    data = getattr(tensor, "data", None)
    return int(getattr(data, "nbytes", 0))


def _tensor_elements(tensor: Any) -> int:
    value = getattr(tensor, "n_elements", None)
    if value is not None:
        return int(value)
    count = 1
    for dim in getattr(tensor, "shape", ()):
        count *= int(dim)
    return count


def inspect_gguf(path: str | os.PathLike[str]) -> dict[str, Any]:
    """Read GGUF metadata and tensor table only; never materialize tensor payloads."""
    source = Path(path).expanduser().resolve()
    if not source.is_file():
        raise LittleBitGGUFError(f"GGUF file does not exist or is not a regular file: {source}")

    try:
        import gguf
    except ImportError as exc:
        raise LittleBitGGUFError(
            "the GGUF Python package is required; install the gguf-py package "
            "from the same llama.cpp checkout used by OmniCortex"
        ) from exc

    try:
        reader = gguf.GGUFReader(str(source))
        architecture = read_kv(reader, "general.architecture")
        file_type_value = read_kv(reader, "general.file_type")
        file_type_name = "unknown"
        if file_type_value is not None:
            try:
                file_type_name = gguf.LlamaFileType(int(file_type_value)).name
            except (AttributeError, ValueError, TypeError):
                file_type_name = str(file_type_value)

        type_counts: Counter[str] = Counter()
        type_bytes: Counter[str] = Counter()
        type_elements: Counter[str] = Counter()
        tensor_rows = []
        parameter_count = 0
        stored_bytes = 0
        for tensor in reader.tensors:
            name = _tensor_type_name(tensor)
            byte_count = _tensor_bytes(tensor)
            element_count = _tensor_elements(tensor)
            type_counts[name] += 1
            type_bytes[name] += byte_count
            type_elements[name] += element_count
            parameter_count += element_count
            stored_bytes += byte_count
            tensor_rows.append({
                "name": str(tensor.name),
                "shape": [int(x) for x in tensor.shape],
                "elements": element_count,
                "stored_bytes": byte_count,
                "ggml_type": name,
            })

        split_count = read_kv(reader, "split.count")
        split_no = read_kv(reader, "split.no")
        split_count = int(split_count) if split_count is not None else 1
        split_no = int(split_no) if split_no is not None else 0

        q6_bytes = type_bytes.get("Q6_K", 0)
        return {
            "schema": "omnicortex-littlebit-gguf-inspection/1",
            "source_file": source.name,
            "file_size_bytes": source.stat().st_size,
            "general_name": read_kv(reader, "general.name"),
            "architecture": str(architecture) if architecture is not None else None,
            "file_type_value": int(file_type_value) if file_type_value is not None else None,
            "file_type": file_type_name,
            "quantization_version": read_kv(reader, "general.quantization_version"),
            "split_count": split_count,
            "split_number": split_no,
            "tensor_count": len(reader.tensors),
            "parameter_count_from_tensor_shapes": parameter_count,
            "tensor_payload_bytes": stored_bytes,
            "q6_k_tensor_count": type_counts.get("Q6_K", 0),
            "q6_k_payload_fraction": q6_bytes / stored_bytes if stored_bytes else 0.0,
            "tensor_types": [
                {
                    "type": kind,
                    "count": type_counts[kind],
                    "elements": type_elements[kind],
                    "stored_bytes": type_bytes[kind],
                    "byte_fraction": type_bytes[kind] / stored_bytes if stored_bytes else 0.0,
                }
                for kind in sorted(type_counts)
            ],
            "tensors": tensor_rows,
            "inspection_mode": "metadata-and-tensor-table-only",
        }
    except LittleBitGGUFError:
        raise
    except Exception as exc:
        raise LittleBitGGUFError(f"could not parse GGUF metadata/tensor table: {exc}") from exc


def validate_qwen3_q6k(report: dict[str, Any]) -> None:
    """Fail closed to the first experimentally selected format and architecture."""
    if report.get("architecture") != "qwen3":
        raise LittleBitGGUFError(
            f"this prototype imports dense Qwen3 GGUF only; found architecture "
            f"{report.get('architecture')!r}. Qwen3-MoE, Qwen3-VL, Qwen4 and DeepSeek "
            "need separate tensor-coverage work"
        )
    if report.get("file_type") != "MOSTLY_Q6_K":
        raise LittleBitGGUFError(
            f"expected general.file_type MOSTLY_Q6_K; found {report.get('file_type')!r}"
        )
    if int(report.get("split_count", 1)) != 1 or int(report.get("split_number", 0)) != 0:
        raise LittleBitGGUFError(
            "split GGUFs are not supported by this first importer; provide a single-file GGUF"
        )
    if int(report.get("q6_k_tensor_count", 0)) < 1:
        raise LittleBitGGUFError("the GGUF declares Q6_K but contains no Q6_K tensors")


def _load_transformers_stack():
    try:
        import torch
        import transformers
        from transformers import AutoModelForCausalLM, AutoTokenizer
        from transformers.modeling_gguf_pytorch_utils import GGUF_SUPPORTED_ARCHITECTURES
        from transformers.utils.quantization_config import GgufConfig
    except Exception as exc:
        raise LittleBitGGUFError(
            "the selected Python environment needs PyTorch, Accelerate, Transformers "
            "with Qwen3 GGUF import support, and gguf-py"
        ) from exc

    # Stable Transformers releases have not all shipped Qwen3's GGUF metadata
    # mapping. Check the actual implementation rather than guessing from its
    # version string or silently loading an incomplete model.
    if "qwen3" not in GGUF_SUPPORTED_ARCHITECTURES:
        raise LittleBitGGUFError(
            "this Transformers build does not register Qwen3 in "
            "GGUF_SUPPORTED_ARCHITECTURES. Use a reviewed Transformers revision "
            "that includes the Qwen3 entry in transformers/integrations/ggml.py; "
            "the exploration was checked against "
            "huggingface/transformers@4d3c8dcf9064055d92f5ff36b6b5e25706cb79c0"
        )
    return torch, transformers, AutoModelForCausalLM, AutoTokenizer, GgufConfig


def _dtype(torch, name: str):
    mapping = {
        "bfloat16": torch.bfloat16,
        "float16": torch.float16,
        "float32": torch.float32,
    }
    return mapping[name]


def _json_safe(value: Any) -> Any:
    """Normalize deterministic JSON-compatible manifest values from Transformers.

    Some Transformers revisions expose loading-info collections as sets. Preserve
    their contents as sorted arrays instead of allowing manifest serialization to
    fail after the expensive dequantization and model save have completed.
    """
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (set, frozenset)):
        normalized = [_json_safe(item) for item in value]
        return sorted(
            normalized,
            key=lambda item: json.dumps(item, sort_keys=True, separators=(",", ":"), ensure_ascii=False),
        )
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    if isinstance(value, Path):
        return str(value)
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    raise TypeError(f"unsupported value in GGUF source manifest: {type(value).__name__}")


def _verify_loading_info(info: dict[str, Any], tie_word_embeddings: bool) -> None:
    missing = set(info.get("missing_keys", []))
    unexpected = set(info.get("unexpected_keys", []))
    mismatched = info.get("mismatched_keys", [])
    errors = info.get("error_msgs", [])

    allowed_missing = {"lm_head.weight"} if tie_word_embeddings else set()
    unexplained_missing = missing - allowed_missing
    if unexplained_missing or unexpected or mismatched or errors:
        details = {
            "missing_keys": sorted(unexplained_missing),
            "allowed_tied_missing_keys": sorted(missing & allowed_missing),
            "unexpected_keys": sorted(unexpected),
            "mismatched_keys": mismatched,
            "error_msgs": errors,
        }
        raise LittleBitGGUFError(
            "Transformers did not load a complete, shape-compatible Qwen3 checkpoint; "
            "refusing to save partially initialized weights: "
            + json.dumps(details, default=str)
        )


def convert_gguf(
    gguf_path: str | os.PathLike[str],
    output_dir: str | os.PathLike[str],
    *,
    dtype_name: str = "bfloat16",
    max_shard_size: str = "2GB",
) -> dict[str, Any]:
    """Dequantize a Qwen3 Q6_K GGUF to a safe HF safetensors checkpoint."""
    source = Path(gguf_path).expanduser().resolve()
    output = Path(output_dir).expanduser().resolve()
    report = inspect_gguf(source)
    validate_qwen3_q6k(report)

    if output == source or source.is_relative_to(output):
        raise LittleBitGGUFError("output directory must not contain or overwrite the source GGUF")
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        raise LittleBitGGUFError(f"output directory must be new or empty: {output}")

    torch, transformers, AutoModelForCausalLM, AutoTokenizer, GgufConfig = _load_transformers_stack()
    dtype = _dtype(torch, dtype_name)
    source_stat = source.stat()
    source_sha256 = _sha256(source)

    print(
        f"Importing {source.name}: architecture=qwen3, file_type=MOSTLY_Q6_K, "
        f"dtype={dtype_name}; tensor payloads will be dequantized"
    )
    print("Loading tokenizer from GGUF metadata...")
    try:
        tokenizer = AutoTokenizer.from_pretrained(
            str(source.parent),
            gguf_file=source.name,
            local_files_only=True,
            trust_remote_code=False,
        )
        print("Loading Qwen3 weights through Transformers' GGUF importer...")
        model, loading_info = AutoModelForCausalLM.from_pretrained(
            str(source.parent),
            gguf_file=source.name,
            torch_dtype=dtype,
            device_map={"": "cpu"},
            low_cpu_mem_usage=True,
            output_loading_info=True,
            quantization_config=GgufConfig(dequantize=True),
            local_files_only=True,
            trust_remote_code=False,
        )
    except Exception as exc:
        raise LittleBitGGUFError(
            "Transformers failed to import this Qwen3 GGUF. The loader must support "
            "the file's exact tensor layout; no output checkpoint was written. "
            f"Original error: {exc}"
        ) from exc

    config = model.config
    if getattr(config, "model_type", None) != "qwen3":
        raise LittleBitGGUFError(
            f"GGUF importer returned model_type={getattr(config, 'model_type', None)!r}, not 'qwen3'"
        )
    _verify_loading_info(loading_info, bool(getattr(config, "tie_word_embeddings", False)))
    if getattr(model, "is_quantized", False) or hasattr(model, "hf_quantizer"):
        raise LittleBitGGUFError(
            "Transformers did not complete GGUF dequantization; refusing to serialize a model "
            "that still carries quantizer state"
        )
    if getattr(config, "quantization_config", None) is not None:
        raise LittleBitGGUFError(
            "dequantized Qwen3 config still contains quantization_config; refusing ambiguous output"
        )

    vocab = tokenizer.get_vocab()
    if not isinstance(vocab, dict) or not vocab:
        raise LittleBitGGUFError("the GGUF tokenizer import returned an empty vocabulary")
    tokenizer_payload = json.dumps(vocab, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    tokenizer_sha256 = hashlib.sha256(tokenizer_payload.encode("utf-8")).hexdigest()

    output.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(output, safe_serialization=True, max_shard_size=max_shard_size)
    tokenizer.save_pretrained(output)

    config_path = output / "config.json"
    if not config_path.is_file():
        raise LittleBitGGUFError("Transformers did not write config.json")
    saved_config = json.loads(config_path.read_text(encoding="utf-8"))
    if saved_config.get("model_type") != "qwen3":
        raise LittleBitGGUFError("saved checkpoint config does not identify the Qwen3 architecture")

    shards = sorted(output.glob("*.safetensors"))
    if not shards:
        raise LittleBitGGUFError("no safetensors weights were written; refusing pickle-based checkpoint output")
    if any(output.glob("*.bin")):
        raise LittleBitGGUFError("unexpected pickle-based .bin weights were written")

    # The existing LittleBit trainer fingerprints every file in this directory.
    manifest = {
        "schema": "omnicortex-littlebit-gguf-source/1",
        "created_unix": int(time.time()),
        "source": {
            "file_name": source.name,
            "sha256": source_sha256,
            "size_bytes": source_stat.st_size,
            "architecture": report["architecture"],
            "file_type": report["file_type"],
            "quantization_version": report["quantization_version"],
            "split_count": report["split_count"],
            "tensor_count": report["tensor_count"],
            "parameter_count_from_tensor_shapes": report["parameter_count_from_tensor_shapes"],
            "tensor_types": report["tensor_types"],
        },
        "conversion": {
            "method": "Transformers GGUF import with GgufConfig(dequantize=True), followed by safe HF save_pretrained",
            "transformers_version": getattr(transformers, "__version__", "unknown"),
            "dtype": dtype_name,
            "device": "cpu",
            "trust_remote_code": False,
            "model_type": config.model_type,
            "architectures": getattr(config, "architectures", None),
            "tie_word_embeddings": bool(getattr(config, "tie_word_embeddings", False)),
            "tokenizer_vocab_sha256": tokenizer_sha256,
            "allowed_missing_keys": loading_info.get("missing_keys", []),
            "unexpected_keys": loading_info.get("unexpected_keys", []),
            "mismatched_keys": loading_info.get("mismatched_keys", []),
        },
        "output": {
            "directory": output.name,
            "weight_shards": [
                {"file_name": p.name, "size_bytes": p.stat().st_size}
                for p in shards
            ],
            "tokenizer_files": sorted(
                p.name for p in output.iterdir()
                if p.is_file() and (
                    "tokenizer" in p.name
                    or p.name in {"vocab.json", "merges.txt", "special_tokens_map.json"}
                )
            ),
        },
        "limitations": [
            "The source was already Q6_K-quantized; dequantization does not recover the original BF16/FP16 weights.",
            "This manifest records import provenance, not LittleBit training quality or deployment acceptance.",
            "This prototype covers dense Qwen3 GGUF only, not Qwen3-MoE, Qwen3-VL, Qwen4, or DeepSeek-V4.",
        ],
    }

    if source.stat().st_size != source_stat.st_size or source.stat().st_mtime_ns != source_stat.st_mtime_ns:
        raise LittleBitGGUFError("source GGUF changed during conversion; output must be treated as invalid")

    manifest_path = output / "omnicortex-gguf-source-manifest.json"
    manifest_path.write_text(json.dumps(_json_safe(manifest), indent=2, sort_keys=True) + "\n", encoding="utf-8")
    result = {
        "output_directory": str(output),
        "manifest": str(manifest_path),
        "source_sha256": source_sha256,
        "safetensors_shards": len(shards),
        "transformers_version": manifest["conversion"]["transformers_version"],
        "dtype": dtype_name,
        "model_type": config.model_type,
        "tokenizer_vocab_size": len(vocab),
    }
    print(json.dumps(result, indent=2))
    del model
    del tokenizer
    return result


def command_inspect(args: argparse.Namespace) -> int:
    report = inspect_gguf(args.gguf)
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(f"File:          {report['source_file']}")
        print(f"Architecture:  {report['architecture']}")
        print(f"File type:     {report['file_type']}")
        print(f"Split:         {report['split_number'] + 1}/{report['split_count']}")
        print(f"Parameters:    {report['parameter_count_from_tensor_shapes']:,}")
        print(f"Tensor count:  {report['tensor_count']:,}")
        print(f"Q6_K tensors:  {report['q6_k_tensor_count']:,}")
        print("Tensor types:")
        for item in report["tensor_types"]:
            print(
                f"  {item['type']:<12} {item['count']:>6,} tensors "
                f"{item['stored_bytes'] / (1024 ** 3):>8.3f} GiB"
            )
        print("Inspection did not materialize or dequantize tensor payloads.")
    return 0


def command_convert(args: argparse.Namespace) -> int:
    convert_gguf(args.gguf, args.out, dtype_name=args.dtype, max_shard_size=args.max_shard_size)
    return 0


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)

    inspect = commands.add_parser("inspect", help="read GGUF metadata and tensor inventory without dequantizing")
    inspect.add_argument("--gguf", required=True)
    inspect.add_argument("--json", action="store_true", help="print the complete tensor inventory as JSON")
    inspect.set_defaults(func=command_inspect)

    convert = commands.add_parser("convert", help="convert dense Qwen3 Q6_K GGUF to a HF safetensors checkpoint")
    convert.add_argument("--gguf", required=True)
    convert.add_argument("--out", required=True)
    convert.add_argument("--dtype", choices=["bfloat16", "float16", "float32"], default="bfloat16")
    convert.add_argument("--max-shard-size", default="2GB")
    convert.set_defaults(func=command_convert)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        return int(args.func(args))
    except LittleBitGGUFError as exc:
        print(f"littlebit-gguf: error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
