#!/usr/bin/env python3
"""Safely load the published LittleBit HF checkpoint and run CPU inference."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tarfile
from pathlib import Path, PurePosixPath
from typing import Any


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def normalize_tokenizer_config(checkpoint: Path) -> dict[str, str | bool]:
    """Adapt the published special-token list to the pinned Transformers schema.

    The original checkpoint remains protected by the verified archive hash.
    This only rewrites tokenizer_config.json in the temporary CI extraction.
    """
    path = checkpoint / "tokenizer_config.json"
    if not path.is_file():
        raise SystemExit(f"checkpoint tokenizer config is missing: {path}")
    original = path.read_bytes()
    try:
        config = json.loads(original)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise SystemExit(f"invalid tokenizer_config.json: {exc}") from exc
    if not isinstance(config, dict):
        raise SystemExit("tokenizer_config.json must contain a JSON object")

    extra = config.get("extra_special_tokens")
    normalized = False
    if extra is not None:
        if not isinstance(extra, list) or not all(isinstance(item, str) for item in extra):
            raise SystemExit("extra_special_tokens must be a list of token strings")
        additional = config.get("additional_special_tokens")
        if additional is not None and additional != extra:
            raise SystemExit("conflicting extra_special_tokens and additional_special_tokens lists")
        config["additional_special_tokens"] = extra
        del config["extra_special_tokens"]
        path.write_text(json.dumps(config, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        normalized = True

    normalized_bytes = path.read_bytes()
    return {
        "file": path.name,
        "source_sha256": hashlib.sha256(original).hexdigest(),
        "normalized_sha256": hashlib.sha256(normalized_bytes).hexdigest(),
        "schema_normalized": normalized,
        "normalization": (
            "extra_special_tokens(list)->additional_special_tokens(list)" if normalized
            else "none"
        ),
    }

def resolve_export_name(package: Any, requested: str, field: str) -> str:
    """Resolve known checkpoint aliases to exact pinned upstream exports."""
    if not isinstance(requested, str) or not requested.strip():
        raise SystemExit(f"{field} must be a non-empty exported symbol name")
    aliases = {
        "quant_func": {"smoothsign": "SmoothSign", "stebinary": "STEBinary"},
        "quant_mod": {"littlebit": "LittleBitLinear"},
    }
    canonical = aliases.get(field, {}).get(requested.casefold(), requested)
    # Compare exact names, not case-folded package attributes: importing a
    # package also exposes submodules (for example `littlebit`) alongside
    # the class it re-exports (`LittleBitLinear`).
    if canonical not in dir(package) or canonical.startswith("_"):
        raise SystemExit(f"cannot resolve {field}={requested!r} to exported symbol {canonical!r}")
    return canonical

def normalize_quantization_config(
    checkpoint: Path, quantization_functions: Any, quantization_modules: Any
) -> dict[str, dict[str, str | bool]]:
    """Normalize checkpoint symbol casing to the exact pinned upstream exports."""
    results: dict[str, dict[str, str | bool]] = {}
    targets = {
        "littlebit_config.json": {"quant_func": quantization_functions},
        "config.json": {"quant_func": quantization_functions, "quant_mod": quantization_modules},
    }
    for filename, packages in targets.items():
        path = checkpoint / filename
        original = path.read_bytes()
        try:
            config = json.loads(original)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise SystemExit(f"invalid {filename}: {exc}") from exc
        if not isinstance(config, dict):
            raise SystemExit(f"{filename} must contain a JSON object")
        changes: dict[str, str] = {}
        for field, package in packages.items():
            if field not in config:
                continue
            requested = config[field]
            canonical = resolve_export_name(package, requested, field)
            if canonical != requested:
                config[field] = canonical
                changes[field] = f"{requested}->{canonical}"
        if changes:
            path.write_text(json.dumps(config, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        normalized_bytes = path.read_bytes()
        results[filename] = {
            "source_sha256": hashlib.sha256(original).hexdigest(),
            "normalized_sha256": hashlib.sha256(normalized_bytes).hexdigest(),
            "schema_normalized": bool(changes),
            "normalization": ";".join(f"{k}:{v}" for k, v in sorted(changes.items())) or "none",
        }
    return results
def safe_extract_checkpoint(archive_path: Path, destination: Path) -> Path:
    """Extract only regular files/directories whose paths remain under destination."""
    destination.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive_path, "r:*") as archive:
        members = archive.getmembers()
        total_size = 0
        for member in members:
            relative = PurePosixPath(member.name)
            if relative.is_absolute() or ".." in relative.parts:
                raise SystemExit(f"unsafe path in checkpoint archive: {member.name!r}")
            if not (member.isdir() or member.isfile()):
                raise SystemExit(f"unsupported link or special file in checkpoint archive: {member.name!r}")
            total_size += member.size
            if total_size > 4 * 1024 * 1024 * 1024:
                raise SystemExit("checkpoint archive expands beyond the 4 GiB CI safety limit")
        archive.extractall(destination, members=members, filter="data")

    candidates = [
        path.parent for path in destination.rglob("config.json")
        if (path.parent / "littlebit_config.json").is_file()
    ]
    if len(candidates) != 1:
        raise SystemExit(
            f"expected exactly one LittleBit checkpoint directory, found {len(candidates)}"
        )
    return candidates[0].resolve()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--expected-archive-sha256", required=True)
    parser.add_argument("--upstream", required=True, type=Path)
    parser.add_argument("--expected-upstream-commit", required=True)
    parser.add_argument("--extract-dir", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    parser.add_argument("--runner-hardware", required=True, type=Path)
    parser.add_argument("--trust-remote-code", action="store_true",
                        help="explicitly acknowledge upstream AutoConfig/AutoModel trust_remote_code=True")
    args = parser.parse_args()

    if not args.trust_remote_code:
        raise SystemExit("pinned LittleBit loader executes Transformers trust_remote_code=True; pass --trust-remote-code")
    archive = args.archive.resolve()
    if not archive.is_file():
        raise SystemExit(f"checkpoint archive does not exist: {archive}")
    archive_hash = sha256_file(archive)
    if archive_hash != args.expected_archive_sha256:
        raise SystemExit(
            f"checkpoint archive SHA-256 mismatch: expected={args.expected_archive_sha256}, actual={archive_hash}"
        )

    import subprocess
    revision = subprocess.run(
        ["git", "-C", str(args.upstream.resolve()), "rev-parse", "HEAD"],
        check=True, capture_output=True, text=True,
    ).stdout.strip()
    if revision != args.expected_upstream_commit:
        raise SystemExit(f"LittleBit upstream revision mismatch: {revision}")

    checkpoint = safe_extract_checkpoint(archive, args.extract_dir.resolve())
    sys.path.insert(0, str(args.upstream.resolve()))
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    import littlebit  # noqa: PLC0415
    from quantization import functions as quantization_functions  # noqa: PLC0415
    from quantization import hub  # noqa: PLC0415
    from quantization import modules as quantization_modules  # noqa: PLC0415

    upstream_root = args.upstream.resolve()
    if not Path(hub.__file__).resolve().is_relative_to(upstream_root):
        raise SystemExit(f"LittleBit loader imported outside the pinned checkout: {hub.__file__}")

    inspection = littlebit.inspect_checkpoint(checkpoint, hash_weights=True)
    if inspection.get("model_type") != "qwen3":
        raise SystemExit(f"expected qwen3 checkpoint, found {inspection.get('model_type')!r}")

    import torch
    import transformers
    # The pinned LittleBit loader creates Qwen3 under torch.device("meta").
    # Import its modeling module before that context so PyTorch's lazy module
    # initialization does not create global constants on the meta device.
    import transformers.models.qwen3.modeling_qwen3  # noqa: F401, PLC0415
    from transformers import AutoTokenizer

    tokenizer_config = normalize_tokenizer_config(checkpoint)
    quantization_config = normalize_quantization_config(
        checkpoint, quantization_functions, quantization_modules
    )
    torch.set_num_threads(2)
    tokenizer = AutoTokenizer.from_pretrained(
        str(checkpoint), local_files_only=True, trust_remote_code=False
    )
    if not tokenizer.get_vocab():
        raise SystemExit("checkpoint tokenizer vocabulary is empty")

    print(f"Loading real LittleBit checkpoint on CPU: {checkpoint}", flush=True)
    model = hub.LittleBitModel.from_pretrained(
        str(checkpoint), torch_dtype=torch.float32, device="cpu", fold=True
    )
    model.eval()
    if getattr(model.config, "model_type", None) != "qwen3":
        raise SystemExit("loaded model config does not identify Qwen3")

    inputs = tokenizer("Answer briefly: what is 2 + 2?", return_tensors="pt")
    if inputs["input_ids"].ndim != 2 or inputs["input_ids"].shape[1] < 2:
        raise SystemExit("tokenizer produced an invalid prompt tensor")
    with torch.inference_mode():
        logits = model(
            input_ids=inputs["input_ids"],
            attention_mask=inputs.get("attention_mask"),
            use_cache=False,
        ).logits
    if logits.ndim != 3 or not bool(torch.isfinite(logits).all().item()):
        raise SystemExit("LittleBit forward pass returned invalid or non-finite logits")

    eos = tokenizer.eos_token_id
    generation_args: dict[str, Any] = {
        "input_ids": inputs["input_ids"],
        "attention_mask": inputs.get("attention_mask"),
        "do_sample": False,
        "max_new_tokens": 12,
        "use_cache": True,
    }
    if eos is not None:
        generation_args["pad_token_id"] = int(eos)
    with torch.inference_mode():
        generated = model.generate(**generation_args)
    new_ids = generated[0, inputs["input_ids"].shape[1]:]
    if new_ids.numel() < 1:
        raise SystemExit("LittleBit generate() returned no new tokens")
    decoded = tokenizer.decode(new_ids, skip_special_tokens=True).strip()

    hardware_path = args.runner_hardware.resolve()
    if not hardware_path.is_file():
        raise SystemExit(f"runner hardware record does not exist: {hardware_path}")
    report = {
        "schema": "omnicortex-littlebit-real-checkpoint-smoke/1",
        "runner_hardware": {
            "file": hardware_path.name,
            "sha256": sha256_file(hardware_path),
            "schema": hardware["schema"],
            "captured_at_utc": hardware.get("captured_at_utc"),
        },
        "qualification": "real-checkpoint-load-cpu-forward-and-greedy-generation-smoke-only",
        "archive": {
            "sha256": archive_hash,
            "size_bytes": archive.stat().st_size,
        },
        "upstream": {
            "repository": littlebit.UPSTREAM_REPOSITORY,
            "commit": revision,
            "loader_path": str(Path(hub.__file__).resolve()),
        },
        "checkpoint": {
            "path": str(checkpoint),
            "tokenizer_config_compatibility": tokenizer_config,
            "quantization_config_compatibility": quantization_config,
            "model_type": inspection["model_type"],
            "base_model": inspection.get("base_model"),
            "littlebit_config": inspection.get("quantization"),
            "file_count": len(inspection.get("files", [])),
            "files": inspection.get("files", []),
            "tokenizer_vocab_size": len(tokenizer.get_vocab()),
        },
        "runtime": {
            "device": "cpu",
            "dtype": "float32",
            "torch": torch.__version__,
            "transformers": transformers.__version__,
            "input_tokens": int(inputs["input_ids"].shape[1]),
            "logits_shape": [int(x) for x in logits.shape],
            "logits_finite": True,
            "generated_tokens": int(new_ids.numel()),
            "decoded_output": decoded,
        },
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
