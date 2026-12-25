#!/usr/bin/env python3
"""Pinned integration wrapper for the maintained HelaFaye/LittleBit fork.

OmniCortex deliberately delegates the model algorithm to a separately maintained fork
of SamsungLabs/LittleBit. This script provides reproducible preflight, launch, and checkpoint
inspection without importing Torch or deserializing model weights itself.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import shutil
import struct
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence


UPSTREAM_REPOSITORY = "https://github.com/HelaFaye/LittleBit"
UPSTREAM_COMMIT = "b6acb8ef8159e4a394c43edaac54134b653435d9"
MANIFEST_NAME = "omnicortex-littlebit-manifest.json"
SAFETENSORS_HEADER_LIMIT = 64 * 1024 * 1024


class LittleBitError(RuntimeError):
    """A validation or execution error in the LittleBit integration."""


def _run(argv: Sequence[str], *, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    """Run an argument vector without a shell and retain useful diagnostics."""
    try:
        return subprocess.run(
            [str(x) for x in argv],
            cwd=str(cwd) if cwd else None,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
    except OSError as exc:
        raise LittleBitError(f"could not execute {argv[0]!r}: {exc}") from exc


def _normalized_github_repository(url: str) -> str:
    """Normalize common HTTPS/SSH GitHub remote forms for the origin check."""
    value = url.strip()
    if value.startswith("git@github.com:"):
        value = "https://github.com/" + value.split(":", 1)[1]
    elif value.startswith("ssh://git@github.com/"):
        value = "https://github.com/" + value.removeprefix("ssh://git@github.com/")
    if value.endswith(".git"):
        value = value[:-4]
    return value.rstrip("/").casefold()


def validate_upstream(upstream: str | os.PathLike[str]) -> dict[str, str]:
    """Require the maintained fork exact commit, origin, and a clean checkout."""
    root = Path(upstream).expanduser().resolve()
    if not root.is_dir():
        raise LittleBitError(f"LittleBit checkout does not exist: {root}")

    remote = _run(["git", "-C", root, "remote", "get-url", "origin"])
    if remote.returncode != 0:
        raise LittleBitError(
            f"cannot read LittleBit origin remote: {remote.stderr.strip() or remote.stdout.strip()}"
        )
    actual_repository = _normalized_github_repository(remote.stdout)
    expected_repository = _normalized_github_repository(UPSTREAM_REPOSITORY)
    if actual_repository != expected_repository:
        raise LittleBitError(
            f"LittleBit checkout origin is {remote.stdout.strip()!r}; expected the maintained fork "
            f"{UPSTREAM_REPOSITORY}. Do not substitute the upstream parent or another checkout."
        )

    required = (
        root / "main.py",
        root / "eval.py",
        root / "quantization" / "modules" / "littlebit.py",
        root / "quantization" / "hub.py",
    )
    missing = [str(path.relative_to(root)) for path in required if not path.is_file()]
    if missing:
        raise LittleBitError("not a complete LittleBit checkout; missing: " + ", ".join(missing))

    head = _run(["git", "-C", root, "rev-parse", "HEAD"])
    if head.returncode != 0:
        raise LittleBitError(f"cannot read LittleBit Git revision: {head.stderr.strip() or head.stdout.strip()}")
    revision = head.stdout.strip()
    if revision != UPSTREAM_COMMIT:
        raise LittleBitError(
            f"unsupported LittleBit revision {revision}; this integration is pinned to "
            f"{UPSTREAM_COMMIT}. Review fork/upstream changes before updating the pin."
        )

    status = _run(["git", "-C", root, "status", "--porcelain", "--untracked-files=all"])
    if status.returncode != 0:
        raise LittleBitError(f"cannot inspect LittleBit checkout status: {status.stderr.strip()}")
    if status.stdout.strip():
        raise LittleBitError(
            "LittleBit checkout is not clean; commit or discard local changes before using the pinned integration"
        )

    return {
        "repository": UPSTREAM_REPOSITORY,
        "commit": revision,
        "path": str(root),
    }


def _stream(argv: Sequence[str], *, cwd: Path | None = None) -> int:
    """Run a long upstream task with inherited output so Studio can stream its log."""
    try:
        return subprocess.run(
            [str(x) for x in argv],
            cwd=str(cwd) if cwd else None,
            check=False,
        ).returncode
    except OSError as exc:
        raise LittleBitError(f"could not execute {argv[0]!r}: {exc}") from exc


def _resolve_model_identifier(value: str) -> str:
    """Resolve a local model directory before changing cwd; preserve Hub IDs unchanged."""
    candidate = Path(value).expanduser()
    if not candidate.exists():
        return value
    if not candidate.is_dir():
        raise LittleBitError(f"local model path is not a directory: {candidate}")
    return str(candidate.resolve())


def resolve_python(value: str | None) -> str:
    requested = value or sys.executable
    candidate = shutil.which(requested)
    if candidate is None:
        path = Path(requested).expanduser()
        if path.is_file() and os.access(path, os.X_OK):
            candidate = str(path.resolve())
    if candidate is None:
        raise LittleBitError(f"Python interpreter not found or not executable: {requested}")
    return str(Path(candidate).resolve())


def probe_python(python: str, mode: str) -> dict[str, Any]:
    """Probe the selected environment without installing or changing packages."""
    modules = {
        "train": ["torch", "transformers", "datasets", "deepspeed", "accelerate", "safetensors", "sentencepiece", "tensorboardX"],
        "evaluate": ["torch", "transformers", "datasets", "lm_eval", "tqdm", "safetensors", "accelerate", "sentencepiece"],
    }[mode]
    code = r"""
import importlib.util, json, sys
result = {"python": sys.version.split()[0], "modules": {}}
for name in MODULES:
    result["modules"][name] = importlib.util.find_spec(name) is not None
try:
    import torch
    result["torch"] = torch.__version__
    result["cuda_available"] = bool(torch.cuda.is_available())
    result["device_count"] = int(torch.cuda.device_count()) if torch.cuda.is_available() else 0
    try:
        result["bf16_supported"] = bool(torch.cuda.is_bf16_supported())
    except Exception as exc:
        result["bf16_supported"] = False
        result["bf16_probe_error"] = str(exc)
except Exception as exc:
    result["torch_error"] = str(exc)
print(json.dumps(result))
""".replace("MODULES", repr(modules))
    result = _run([python, "-c", code])
    if result.returncode != 0:
        raise LittleBitError(
            f"environment probe failed for {python}: {result.stderr.strip() or result.stdout.strip()}"
        )
    try:
        return json.loads(result.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError) as exc:
        raise LittleBitError(f"environment probe returned invalid JSON: {result.stdout[-1000:]}") from exc


def check_environment(python: str, mode: str) -> dict[str, Any]:
    report = probe_python(python, mode)
    missing = [name for name, present in report.get("modules", {}).items() if not present]
    if missing:
        raise LittleBitError(
            f"{mode} environment is missing packages: {', '.join(missing)}. "
            "Use a dedicated environment following the upstream setup instructions."
        )
    if "torch_error" in report:
        raise LittleBitError(f"could not import PyTorch in {python}: {report['torch_error']}")
    if mode == "train":
        # Upstream main.py currently sets TrainingArguments(bf16=True), loads
        # both student and teacher in bfloat16, and saves the trained model as
        # bfloat16. Do not let an unsupported GPU fail much later in training.
        if not report.get("cuda_available"):
            raise LittleBitError("upstream LittleBit training currently requires a CUDA/ROCm PyTorch device")
        if not report.get("bf16_supported"):
            raise LittleBitError(
                "upstream LittleBit main.py currently hard-codes BF16 training and BF16 checkpoint saving; "
                "the selected accelerator does not report BF16 support. This blocks MI50/gfx906 training "
                "until an explicitly validated FP16/FP32 upstream training path is implemented."
            )
    return report


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while True:
            chunk = stream.read(8 * 1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def fingerprint_directory(directory: str | os.PathLike[str]) -> dict[str, Any]:
    """Hash every file in a model snapshot or prepared dataset tree.

    File symlinks (as used by Hugging Face snapshot caches) are hashed by
    their content. Symlinked directories and broken links are refused.
    """
    root = Path(directory).expanduser().resolve()
    if not root.is_dir():
        raise LittleBitError(f"provenance directory does not exist: {root}")
    entries: list[dict[str, Any]] = []
    total_bytes = 0
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root)
        if ".git" in relative.parts:
            continue
        if path.is_symlink() and path.is_dir():
            raise LittleBitError(f"refusing to fingerprint symlinked directory: {path}")
        if path.is_symlink() and not path.is_file():
            raise LittleBitError(f"broken or unsupported symlink in provenance directory: {path}")
        if not path.is_file():
            continue
        size = path.stat().st_size
        entries.append({
            "path": relative.as_posix(),
            "size_bytes": size,
            "sha256": _sha256(path),
            "symlink": path.is_symlink(),
        })
        total_bytes += size
    if not entries:
        raise LittleBitError(f"provenance directory contains no regular files: {root}")
    canonical = json.dumps(entries, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return {
        "path": str(root),
        "file_count": len(entries),
        "total_bytes": total_bytes,
        "tree_sha256": hashlib.sha256(canonical).hexdigest(),
        "files": entries,
    }


def _json_command_result(result: subprocess.CompletedProcess[str], description: str) -> dict[str, Any]:
    if result.returncode != 0:
        detail = result.stderr.strip() or result.stdout.strip()
        raise LittleBitError(f"{description} failed: {detail[-2000:]}")
    for line in reversed(result.stdout.splitlines()):
        try:
            value = json.loads(line)
        except ValueError:
            continue
        if isinstance(value, dict):
            return value
    raise LittleBitError(f"{description} returned no JSON object: {result.stdout[-1000:]}")


def resolve_training_model_source(
    python: str,
    model_id: str,
    model_revision: str | None,
    upstream_path: str | os.PathLike[str],
) -> dict[str, Any]:
    """Resolve a Hub model ID to an immutable snapshot and hash the exact files."""
    candidate = Path(model_id).expanduser()
    if candidate.exists():
        if not candidate.is_dir():
            raise LittleBitError(f"local model path is not a directory: {candidate}")
        if model_revision:
            raise LittleBitError("--model-revision applies to Hugging Face model IDs, not local model directories")
        root = candidate.resolve()
        if not (root / "config.json").is_file():
            raise LittleBitError(f"local model directory is missing config.json: {root}")
        content = fingerprint_directory(root)
        return {
            "source": "local-directory",
            "requested_identifier": model_id,
            "path": str(root),
            "resolved_revision": None,
            "content": content,
        }

    requested_revision = model_revision or "main"
    code = r'''
import json, re, sys
from huggingface_hub import HfApi, snapshot_download
repo_id, requested_revision = sys.argv[1], sys.argv[2]
info = HfApi().model_info(repo_id, revision=requested_revision)
revision = getattr(info, "sha", None)
if not isinstance(revision, str) or not re.fullmatch(r"[0-9a-f]{40}", revision):
    raise RuntimeError("Hugging Face Hub did not return an immutable 40-character commit SHA")
snapshot = snapshot_download(repo_id=repo_id, revision=revision)
print(json.dumps({"repository": repo_id, "requested_revision": requested_revision,
                  "resolved_revision": revision, "snapshot_path": snapshot}))
'''
    result = _run(
        [python, "-c", code, model_id, requested_revision],
        cwd=Path(upstream_path),
    )
    resolved = _json_command_result(result, "Hugging Face model revision resolution")
    snapshot = Path(str(resolved.get("snapshot_path", ""))).expanduser().resolve()
    if not snapshot.is_dir() or not (snapshot / "config.json").is_file():
        raise LittleBitError("Hugging Face snapshot download did not produce a model directory with config.json")
    revision = resolved.get("resolved_revision")
    if not isinstance(revision, str) or len(revision) != 40:
        raise LittleBitError("Hugging Face model revision was not resolved to an immutable commit SHA")
    return {
        "source": "huggingface-hub",
        "repository": model_id,
        "requested_revision": requested_revision,
        "resolved_revision": revision,
        "path": str(snapshot),
        "content": fingerprint_directory(snapshot),
    }


def resolve_training_dataset_cache(
    python: str,
    upstream_path: str | os.PathLike[str],
    model_path: str | os.PathLike[str],
    data_root: str | os.PathLike[str],
    dataset_name: str,
) -> dict[str, Any]:
    """Ask the pinned upstream tokenizer code for its exact dataset-cache key."""
    code = r'''
import hashlib, json, re, sys
from pathlib import Path
from transformers import AutoTokenizer
from utils.datautils import load_tokenizer
model_path, data_root, dataset_name = sys.argv[1:4]
tokenizer = load_tokenizer(model_path)
try:
    if tokenizer.is_fast:
        hash_tokenizer = AutoTokenizer.from_pretrained(
            tokenizer.name_or_path, use_fast=False, trust_remote_code=True
        )
        text = hash_tokenizer.__repr__()
    else:
        text = tokenizer.__repr__()
except Exception:
    text = tokenizer.__repr__()
    text = re.sub(r"TokenizerFast", "Tokenizer", text)
    text = re.sub(r"use_fast=True", "use_fast=False", text)
hash_key = re.sub(r"name_or_path=[^,]+,?\s*", "", text)
cache_key = hashlib.sha256(hash_key.encode()).hexdigest()[:7]
cache_path = Path(data_root) / dataset_name / cache_key
print(json.dumps({"cache_path": str(cache_path.resolve()), "tokenizer_cache_key": cache_key,
                  "tokenizer_hash_input_sha256": hashlib.sha256(hash_key.encode()).hexdigest()}))
'''
    result = _run(
        [python, "-c", code, str(Path(model_path).resolve()),
         str(Path(data_root).expanduser().resolve()), dataset_name],
        cwd=Path(upstream_path),
    )
    info = _json_command_result(result, "LittleBit training dataset-cache resolution")
    cache_path = Path(str(info.get("cache_path", ""))).resolve()
    expected_parent = (Path(data_root).expanduser().resolve() / dataset_name).resolve()
    if expected_parent not in cache_path.parents:
        raise LittleBitError("upstream dataset-cache resolver returned a path outside --data-root")
    info["cache_path"] = str(cache_path)
    return info


def _safetensors_keys(path: Path) -> list[str]:
    """Read the JSON header only; never deserialize tensor payloads."""
    with path.open("rb") as stream:
        raw_size = stream.read(8)
        if len(raw_size) != 8:
            raise LittleBitError(f"invalid safetensors header in {path.name}: missing 8-byte header length")
        header_size = struct.unpack("<Q", raw_size)[0]
        if header_size <= 1 or header_size > SAFETENSORS_HEADER_LIMIT:
            raise LittleBitError(f"invalid safetensors header length in {path.name}: {header_size}")
        header = stream.read(header_size)
        if len(header) != header_size:
            raise LittleBitError(f"truncated safetensors header in {path.name}")
    try:
        value = json.loads(header)
    except ValueError as exc:
        raise LittleBitError(f"invalid safetensors JSON header in {path.name}: {exc}") from exc
    if not isinstance(value, dict):
        raise LittleBitError(f"invalid safetensors header object in {path.name}")
    return [key for key in value if key != "__metadata__"]


def _checkpoint_keys(root: Path) -> tuple[list[str], list[Path]]:
    index_path = root / "model.safetensors.index.json"
    if index_path.is_file():
        try:
            index = json.loads(index_path.read_text(encoding="utf-8"))
            weight_map = index["weight_map"]
        except (OSError, ValueError, KeyError, TypeError) as exc:
            raise LittleBitError(f"invalid model.safetensors.index.json: {exc}") from exc
        if not isinstance(weight_map, dict) or not weight_map:
            raise LittleBitError("model.safetensors.index.json has no weight_map entries")
        files = sorted({str(name) for name in weight_map.values()})
        resolved: list[Path] = []
        actual_keys: set[str] = set()
        for name in files:
            candidate = (root / name).resolve()
            if root.resolve() not in candidate.parents or not candidate.is_file():
                raise LittleBitError(f"invalid or missing checkpoint shard in weight_map: {name}")
            shard_keys = set(_safetensors_keys(candidate))
            expected = {str(key) for key, shard in weight_map.items() if str(shard) == name}
            missing = expected - shard_keys
            if missing:
                raise LittleBitError(
                    f"checkpoint index references keys absent from {name}: {', '.join(sorted(missing)[:8])}"
                )
            actual_keys.update(shard_keys)
            resolved.append(candidate)
        return sorted(actual_keys), resolved

    shards = sorted(root.glob("model*.safetensors"))
    if not shards:
        raise LittleBitError(
            "no model.safetensors or model.safetensors.index.json found; "
            "the upstream loader's pickle fallback is deliberately not used"
        )
    keys: list[str] = []
    for shard in shards:
        keys.extend(_safetensors_keys(shard))
    return sorted(keys), shards


def inspect_checkpoint(
    checkpoint: str | os.PathLike[str],
    *,
    hash_weights: bool = False,
) -> dict[str, Any]:
    """Validate checkpoint metadata and packed-key structure without loading weights."""
    root = Path(checkpoint).expanduser().resolve()
    if not root.is_dir():
        raise LittleBitError(f"LittleBit checkpoint directory does not exist: {root}")

    config_path = root / "littlebit_config.json"
    model_config_path = root / "config.json"
    if not config_path.is_file() or not model_config_path.is_file():
        raise LittleBitError(
            "checkpoint must contain both littlebit_config.json and config.json; "
            "this does not look like an upstream LittleBit output"
        )
    try:
        quant_config = json.loads(config_path.read_text(encoding="utf-8"))
        model_config = json.loads(model_config_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise LittleBitError(f"cannot read LittleBit checkpoint config: {exc}") from exc
    if not isinstance(quant_config, dict) or not isinstance(model_config, dict):
        raise LittleBitError("LittleBit config files must contain JSON objects")

    model_type = model_config.get("model_type")
    if not isinstance(model_type, str) or not model_type.strip():
        raise LittleBitError("config.json does not identify a Transformers model_type")

    defaults = {
        "quant_func": "STEBinary",
        "eff_bit": 1.0,
        "split_dim": 1024,
        "residual": False,
        "kv_factor": 1.0,
        "min_split_dim": 8,
        "use_itq": False,
        "itq_n_iter": 50,
    }
    resolved_config = dict(defaults)
    for key in defaults:
        if key in model_config:
            resolved_config[key] = model_config[key]
        if key in quant_config:
            resolved_config[key] = quant_config[key]

    try:
        eff_bit = (
            None if resolved_config["eff_bit"] is None
            else float(resolved_config["eff_bit"])
        )
        split_dim = (
            None if resolved_config["split_dim"] is None
            else int(resolved_config["split_dim"])
        )
        min_split_dim = int(resolved_config["min_split_dim"])
        itq_n_iter = int(resolved_config["itq_n_iter"])
        kv_factor = float(resolved_config["kv_factor"])
    except (TypeError, ValueError) as exc:
        raise LittleBitError(f"invalid LittleBit quantization parameters: {exc}") from exc
    # The pinned upstream LittleBitLinear explicitly accepts eff_bit=None
    # (disable target-based split estimation) and split_dim=None (derive/fall
    # back through min_split_dim). Keep those serialized values intact.
    if eff_bit is not None and (not math.isfinite(eff_bit) or eff_bit <= 0):
        raise LittleBitError("LittleBit eff_bit must be null or a finite positive number")
    if split_dim is not None and split_dim <= 0:
        raise LittleBitError("LittleBit split_dim must be null or positive")
    if min_split_dim <= 0 or itq_n_iter <= 0:
        raise LittleBitError("LittleBit min_split_dim and itq_n_iter must be positive")
    if not math.isfinite(kv_factor) or kv_factor <= 0:
        raise LittleBitError("LittleBit kv_factor must be finite and positive")
    if not isinstance(resolved_config["residual"], bool) or not isinstance(resolved_config["use_itq"], bool):
        raise LittleBitError("LittleBit residual and use_itq settings must be JSON booleans")

    keys, shards = _checkpoint_keys(root)
    key_set = set(keys)
    packed_keys = [key for key in keys if key.endswith("_packed")]
    missing_shapes = [
        key[:-len("_packed")] + "_shape"
        for key in packed_keys
        if key[:-len("_packed")] + "_shape" not in key_set
    ]
    if not packed_keys:
        raise LittleBitError("checkpoint has no packed LittleBit factor tensors (*_packed)")
    if missing_shapes:
        raise LittleBitError(
            "checkpoint has packed tensors without matching shape metadata: " + ", ".join(missing_shapes[:8])
        )

    base_info = {}
    base_path = root / "base_model.json"
    if base_path.is_file():
        try:
            base_info = json.loads(base_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise LittleBitError(f"invalid base_model.json: {exc}") from exc
        if not isinstance(base_info, dict):
            raise LittleBitError("base_model.json must contain a JSON object")

    files: list[dict[str, Any]] = []
    for path in [config_path, model_config_path, *([base_path] if base_path.is_file() else []), *shards]:
        entry = {"path": path.name, "size_bytes": path.stat().st_size}
        if hash_weights or path in (config_path, model_config_path, base_path):
            entry["sha256"] = _sha256(path)
        files.append(entry)

    return {
        "format": "littlebit-hf-packed",
        "checkpoint": str(root),
        "model_type": model_type,
        "base_model": base_info.get("model_id") or model_config.get("_name_or_path"),
        "quantization": resolved_config,
        "packed_factor_tensor_count": len(packed_keys),
        "safetensors_shards": [p.name for p in shards],
        "packed_format_valid": True,
        "files": files,
    }


def write_manifest(
    checkpoint: str | os.PathLike[str],
    inspection: dict[str, Any],
    *,
    training: dict[str, Any] | None = None,
    provenance: dict[str, Any] | None = None,
) -> Path:
    root = Path(checkpoint).expanduser().resolve()
    manifest_path = root / MANIFEST_NAME
    manifest = {
        "schema_version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "upstream": {
            "repository": UPSTREAM_REPOSITORY,
            "commit": UPSTREAM_COMMIT,
        },
        "format": inspection["format"],
        "model_type": inspection["model_type"],
        "base_model": inspection.get("base_model"),
        "quantization": inspection["quantization"],
        "packed_factor_tensor_count": inspection["packed_factor_tensor_count"],
        "files": inspection["files"],
        "training": training or {},
        "provenance": provenance or {},
        "notes": [
            "This manifest records checkpoint provenance and file hashes; it does not certify model quality.",
            "The LittleBit upstream revision is pinned by OmniCortex and must be reviewed before updating.",
        ],
    }
    tmp_path = manifest_path.with_suffix(manifest_path.suffix + ".tmp")
    tmp_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(tmp_path, manifest_path)
    return manifest_path


def _add_option(argv: list[str], flag: str, value: Any) -> None:
    if value is None:
        return
    argv.extend([flag, str(value)])


def build_train_command(args: argparse.Namespace, upstream: dict[str, str], python: str) -> tuple[list[str], Path]:
    root = Path(upstream["path"])
    save_dir = Path(args.save_dir).expanduser().resolve()
    data_root = Path(args.data_root).expanduser().resolve()
    output_name = args.f_name or "littlebit-model"
    if output_name in (".", "..") or Path(output_name).name != output_name or "/" in output_name or "\\" in output_name:
        raise LittleBitError("--f-name must be a single directory name, not a path")
    output = save_dir / output_name
    ds_config = Path(args.ds_config_path).expanduser().resolve() if args.ds_config_path else None

    if save_dir.exists() and not save_dir.is_dir():
        raise LittleBitError(f"--save-dir is not a directory: {save_dir}")
    if ds_config is not None and not ds_config.is_file():
        raise LittleBitError(f"DeepSpeed config file does not exist: {ds_config}")
    if output.is_symlink() or (output.exists() and (not output.is_dir() or any(output.iterdir()))):
        raise LittleBitError(f"refusing to overwrite non-empty or symlinked training output: {output}")

    argv = [
        python, "-m", "deepspeed.launcher.runner", f"--num_gpus={args.num_gpus}",
        str(root / "main.py"),
        "--model_id", _resolve_model_identifier(args.model_id),
        "--seed", str(args.seed),
        "--data_root", str(data_root),
        "--dataset", args.dataset,
        "--save_dir", str(save_dir),
        "--f_name", args.f_name or "littlebit-model",
        "--num_train_epochs", str(args.num_train_epochs),
        "--per_device_train_batch_size", str(args.per_device_train_batch_size),
        "--gradient_accumulation_steps", str(args.gradient_accumulation_steps),
        "--warmup_ratio", str(args.warmup_ratio),
        "--lr", str(args.lr),
        "--l2l_loss_scale", str(args.l2l_loss_scale),
        "--report", args.report,
        "--quant_func", args.quant_func,
        "--quant_mod", "LittleBitLinear",
        "--residual", str(args.residual).lower(),
        "--split_dim", str(args.split_dim),
        "--eff_bit", str(args.eff_bit),
        "--kv_factor", str(args.kv_factor),
        "--min_split_dim", str(args.min_split_dim),
        "--use_itq", str(args.use_itq).lower(),
        "--itq_n_iter", str(args.itq_n_iter),
    ]
    if ds_config:
        _add_option(argv, "--ds_config_path", ds_config)
    return argv, output


def build_eval_command(args: argparse.Namespace, upstream: dict[str, str], python: str) -> list[str]:
    root = Path(upstream["path"])
    argv = [python, str(root / "eval.py"), "--model_id", _resolve_model_identifier(args.model_id)]
    for flag, value in (
        ("--ppl_task", args.ppl_task),
        ("--zeroshot_task", args.zeroshot_task),
        ("--seqlen", args.seqlen),
        ("--batch_size", args.batch_size),
        ("--num_fewshot", args.num_fewshot),
        ("--limit", args.limit),
    ):
        _add_option(argv, flag, value)
    if args.use_accelerator:
        argv.extend(["--use_accelerator", "true"])
    if args.fp_eval:
        argv.extend(["--fp_eval", "true"])
    return argv


def command_preflight(args: argparse.Namespace) -> int:
    upstream = validate_upstream(args.upstream)
    python = resolve_python(args.python)
    environment = check_environment(python, args.mode)
    result = {"upstream": upstream, "environment": environment, "mode": args.mode}
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


def command_inspect(args: argparse.Namespace) -> int:
    # A written provenance manifest is expected to identify the model shards,
    # not merely the small JSON files. Hash them when a manifest is requested.
    report = inspect_checkpoint(args.checkpoint, hash_weights=(args.hash_weights or args.write_manifest))
    if args.write_manifest:
        path = write_manifest(args.checkpoint, report)
        report["manifest"] = str(path)
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print(f"Checkpoint: {report['checkpoint']}")
        print(f"Format: {report['format']}")
        print(f"Model type: {report['model_type']}")
        print(f"Base model: {report.get('base_model') or 'not recorded'}")
        print(f"Effective bits (configured): {report['quantization']['eff_bit']}")
        print(f"LittleBit-2 Joint-ITQ: {'enabled' if report['quantization']['use_itq'] else 'disabled'}")
        print(f"Packed factor tensors: {report['packed_factor_tensor_count']}")
        print(f"Packed format: {'valid' if report['packed_format_valid'] else 'invalid'}")
        if args.write_manifest:
            print(f"Manifest: {path}")
    return 0


def _require_remote_code_opt_in(args: argparse.Namespace, operation: str) -> None:
    """Fail closed before calling pinned upstream code that enables trust_remote_code."""
    if not getattr(args, "trust_remote_code", False):
        raise LittleBitError(
            f"pinned LittleBit upstream {operation} can execute Python supplied by the model "
            "repository because it hard-codes Transformers trust_remote_code=True. Review the "
            "model and tokenizer code, then pass --trust-remote-code to acknowledge execution "
            "in this process. A dedicated environment is not a sandbox."
        )


def command_train(args: argparse.Namespace) -> int:
    _require_remote_code_opt_in(args, "training")
    upstream = validate_upstream(args.upstream)
    python = resolve_python(args.python)
    command, output = build_train_command(args, upstream, python)
    if args.dry_run:
        print(json.dumps({"argv": command, "cwd": upstream["path"], "output": str(output),
                          "model_revision": args.model_revision or "main (resolved at launch)"}, indent=2))
        return 0

    environment = check_environment(python, "train")
    if environment.get("device_count", 0) < args.num_gpus:
        raise LittleBitError(
            f"--num-gpus={args.num_gpus} exceeds the {environment.get('device_count', 0)} visible CUDA/ROCm devices"
        )

    model_source = resolve_training_model_source(
        python, args.model_id, args.model_revision, upstream["path"]
    )
    model_path = Path(model_source["path"])
    model_before = model_source["content"]
    command[command.index("--model_id") + 1] = str(model_path)

    dataset_cache = resolve_training_dataset_cache(
        python, upstream["path"], model_path, args.data_root, args.dataset
    )
    dataset_cache_path = Path(dataset_cache["cache_path"])
    dataset_before = (
        fingerprint_directory(dataset_cache_path) if dataset_cache_path.is_dir() else None
    )

    print(f"LittleBit upstream: {upstream['commit']}")
    print(f"PyTorch: {environment.get('torch')} on {environment.get('device_count')} accelerator(s)")
    if model_source["source"] == "huggingface-hub":
        print(f"Resolved model revision: {model_source['repository']}@{model_source['resolved_revision']}")
    print(f"Input model content SHA-256: {model_before['tree_sha256']}")
    print(f"Training dataset cache: {dataset_cache_path}")
    print("Model-code execution: explicitly acknowledged with --trust-remote-code")
    print("Starting upstream DeepSpeed training. Upstream output will be retained below.")
    returncode = _stream(command, cwd=Path(upstream["path"]))
    if returncode != 0:
        raise LittleBitError(f"upstream LittleBit training exited with status {returncode}")

    # main.py currently catches and logs save errors rather than returning failure.
    # Validate the expected artifact and the exact input trees before writing provenance.
    report = inspect_checkpoint(output, hash_weights=True)
    model_after = fingerprint_directory(model_path)
    if model_after["tree_sha256"] != model_before["tree_sha256"]:
        raise LittleBitError("input model snapshot changed during training; refusing to write a reproducibility manifest")
    if not dataset_cache_path.is_dir():
        raise LittleBitError(
            f"upstream training completed without the expected tokenized dataset cache: {dataset_cache_path}"
        )
    dataset_after = fingerprint_directory(dataset_cache_path)
    if dataset_before and dataset_before["tree_sha256"] != dataset_after["tree_sha256"]:
        raise LittleBitError("prepared dataset cache changed during training; refusing to write a reproducibility manifest")

    training = {
        "model_id": args.model_id,
        "model_revision_requested": args.model_revision,
        "seed": args.seed,
        "dataset": args.dataset,
        "data_root": str(Path(args.data_root).expanduser().resolve()),
        "num_gpus": args.num_gpus,
        "num_train_epochs": args.num_train_epochs,
        "per_device_train_batch_size": args.per_device_train_batch_size,
        "gradient_accumulation_steps": args.gradient_accumulation_steps,
        "learning_rate": args.lr,
        "warmup_ratio": args.warmup_ratio,
        "l2l_loss_scale": args.l2l_loss_scale,
        "quant_func": args.quant_func,
        "quant_mod": "LittleBitLinear",
        "eff_bit_target": args.eff_bit,
        "split_dim": args.split_dim,
        "residual": args.residual,
        "kv_factor": args.kv_factor,
        "min_split_dim": args.min_split_dim,
        "use_itq": args.use_itq,
        "itq_n_iter": args.itq_n_iter,
        "deepspeed_config": str(Path(args.ds_config_path).expanduser().resolve()) if args.ds_config_path else None,
        "report": args.report,
        "upstream_training_precision": "bfloat16 (hard-coded by upstream main.py)",
        "trust_remote_code_opt_in": bool(args.trust_remote_code),
    }
    provenance = {
        "model_source": model_source,
        "training_dataset": {
            **dataset_cache,
            "content": dataset_after,
            "content_before_sha256": dataset_before["tree_sha256"] if dataset_before else None,
        },
    }
    manifest_path = write_manifest(output, report, training=training, provenance=provenance)
    print(f"Validated LittleBit checkpoint: {output}")
    print(f"Input model tree SHA-256: {model_before['tree_sha256']}")
    print(f"Prepared dataset tree SHA-256: {dataset_after['tree_sha256']}")
    print(f"Provenance manifest: {manifest_path}")
    return 0


def command_evaluate(args: argparse.Namespace) -> int:
    _require_remote_code_opt_in(args, "evaluation")
    upstream = validate_upstream(args.upstream)
    python = resolve_python(args.python)
    local_model = Path(args.model_id).expanduser()
    if local_model.is_dir():
        inspect_checkpoint(local_model, hash_weights=False)
    command = build_eval_command(args, upstream, python)
    if args.dry_run:
        print(json.dumps({"argv": command, "cwd": upstream["path"]}, indent=2))
        return 0

    environment = check_environment(python, "evaluate")
    print(f"LittleBit upstream: {upstream['commit']}")
    print(f"PyTorch: {environment.get('torch')}")
    print("Model-code execution: explicitly acknowledged with --trust-remote-code")
    returncode = _stream(command, cwd=Path(upstream["path"]))
    if returncode != 0:
        raise LittleBitError(f"upstream LittleBit evaluation exited with status {returncode}")
    return 0


def _bool(value: str) -> bool:
    lowered = value.lower()
    if lowered in ("1", "true", "yes", "on"):
        return True
    if lowered in ("0", "false", "no", "off"):
        return False
    raise argparse.ArgumentTypeError(f"expected true or false, got {value!r}")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)

    preflight = commands.add_parser("preflight", help="check the pinned upstream checkout and Python environment")
    preflight.add_argument("--upstream", required=True, help="clean LittleBit Git checkout at the pinned commit")
    preflight.add_argument("--python", help="Python executable for the dedicated upstream environment")
    preflight.add_argument("--mode", choices=["train", "evaluate"], default="evaluate")
    preflight.set_defaults(func=command_preflight)

    train = commands.add_parser("train", help="launch upstream LittleBit quantization-aware training")
    train.add_argument("--upstream", required=True, help="clean LittleBit Git checkout at the pinned commit")
    train.add_argument("--python", help="Python executable for the dedicated upstream environment")
    train.add_argument("--model-id", required=True, help="Hugging Face model ID or local Transformers checkpoint")
    train.add_argument("--model-revision", help="Hub branch, tag or commit; resolved to an immutable commit SHA before training (omit for local model directories)")
    train.add_argument("--dataset", choices=["c4", "wikitext2", "c4_wiki"], default="c4_wiki")
    train.add_argument("--data-root", default=".")
    train.add_argument("--save-dir", required=True, help="parent directory for the LittleBit output")
    train.add_argument("--f-name", default="littlebit-model", help="output subdirectory name")
    train.add_argument("--num-gpus", type=int, default=1)
    train.add_argument("--ds-config-path", help="DeepSpeed config; omit for the upstream single-GPU setup")
    train.add_argument("--seed", type=int, default=42)
    train.add_argument("--num-train-epochs", type=float, default=3.0)
    train.add_argument("--per-device-train-batch-size", type=int, default=1)
    train.add_argument("--gradient-accumulation-steps", type=int, default=1)
    train.add_argument("--warmup-ratio", type=float, default=0.03)
    train.add_argument("--lr", type=float, default=2e-5)
    train.add_argument("--l2l-loss-scale", type=float, default=10.0)
    train.add_argument("--report", choices=["wandb", "tensorboard"], default="tensorboard")
    train.add_argument("--quant-func", choices=["STEBinary", "SmoothSign"], default="SmoothSign")
    train.add_argument("--residual", type=_bool, default=False)
    train.add_argument("--split-dim", type=int, default=1024)
    train.add_argument("--eff-bit", type=float, default=1.0)
    train.add_argument("--kv-factor", type=float, default=1.0)
    train.add_argument("--min-split-dim", type=int, default=8)
    train.add_argument("--use-itq", type=_bool, default=False, help="enable LittleBit-2 Joint-ITQ initialization")
    train.add_argument("--itq-n-iter", type=int, default=50)
    train.add_argument("--trust-remote-code", action="store_true", help="allow reviewed model/tokenizer Python code to execute; required by the pinned upstream trainer")
    train.add_argument("--dry-run", action="store_true", help="print argv without importing model dependencies or training")
    train.set_defaults(func=command_train)

    evaluate = commands.add_parser("evaluate", help="run upstream LittleBit perplexity and zero-shot evaluation")
    evaluate.add_argument("--upstream", required=True, help="clean LittleBit Git checkout at the pinned commit")
    evaluate.add_argument("--python", help="Python executable for the dedicated upstream environment")
    evaluate.add_argument("--model-id", required=True, help="local LittleBit checkpoint or Hugging Face model ID")
    evaluate.add_argument("--ppl-task", help="comma-separated lm-eval perplexity datasets")
    evaluate.add_argument("--zeroshot-task", help="comma-separated lm-eval tasks")
    evaluate.add_argument("--seqlen", type=int)
    evaluate.add_argument("--batch-size", type=int, default=1)
    evaluate.add_argument("--num-fewshot", type=int, default=0)
    evaluate.add_argument("--limit", type=int, default=-1)
    evaluate.add_argument("--use-accelerator", action="store_true")
    evaluate.add_argument("--fp-eval", action="store_true", help="evaluate an unquantized Transformers baseline")
    evaluate.add_argument("--trust-remote-code", action="store_true", help="allow reviewed model/tokenizer Python code to execute; required by the pinned upstream loader")
    evaluate.add_argument("--dry-run", action="store_true")
    evaluate.set_defaults(func=command_evaluate)

    inspect = commands.add_parser("inspect", help="validate a packed LittleBit checkpoint without loading weights")
    inspect.add_argument("--checkpoint", required=True)
    inspect.add_argument("--hash-weights", action="store_true", help="hash every model shard (can read many GiB)")
    inspect.add_argument("--write-manifest", action="store_true")
    inspect.add_argument("--json", action="store_true", help="print the full inspection result as JSON")
    inspect.set_defaults(func=command_inspect)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        if getattr(args, "num_gpus", 1) < 1:
            raise LittleBitError("--num-gpus must be at least 1")
        if getattr(args, "batch_size", 1) < 1:
            raise LittleBitError("--batch-size must be at least 1")
        if args.command == "train":
            finite_positive = {
                "--eff-bit": args.eff_bit,
                "--kv-factor": args.kv_factor,
                "--lr": args.lr,
                "--l2l-loss-scale": args.l2l_loss_scale,
                "--num-train-epochs": args.num_train_epochs,
            }
            for flag, value in finite_positive.items():
                if not math.isfinite(value) or value <= 0:
                    raise LittleBitError(f"{flag} must be a finite positive number")
            if args.per_device_train_batch_size < 1 or args.gradient_accumulation_steps < 1:
                raise LittleBitError("training batch size and gradient accumulation steps must be positive")
            if args.split_dim < 1 or args.min_split_dim < 1 or args.itq_n_iter < 1:
                raise LittleBitError("split dimensions and ITQ iterations must be positive")
            if not 0 <= args.warmup_ratio <= 1:
                raise LittleBitError("--warmup-ratio must be between 0 and 1")
        if args.command == "evaluate" and args.seqlen is not None and args.seqlen < 1:
            raise LittleBitError("--seqlen must be positive")
        return int(args.func(args))
    except LittleBitError as exc:
        print(f"littlebit: error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
