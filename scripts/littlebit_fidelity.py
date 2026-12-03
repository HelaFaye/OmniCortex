#!/usr/bin/env python3
"""Compare a local full-precision Transformers checkpoint with a LittleBit checkpoint.

The models are loaded sequentially. Reference log-probabilities are written to a
temporary float32 memory map, so both complete models never occupy memory at once.
This is a next-token distribution measurement, not the full OmniCortex acceptance
gate (which also needs TestQA, H-Neuron and truth-probe evidence).
"""

from __future__ import annotations

import argparse
import gc
import hashlib
import json
import math
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any, Sequence

import numpy as np

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import littlebit  # noqa: E402
import quant_fidelity as QF  # noqa: E402

REPORT_SCHEMA = "omnicortex-littlebit-fidelity/1"
ARCHITECTURE_KEYS = (
    "model_type", "vocab_size", "hidden_size", "num_hidden_layers",
    "num_attention_heads", "intermediate_size",
)


class FidelityError(RuntimeError):
    """Invalid inputs, incompatible checkpoints, or a failed comparison."""


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def canonical_sha256(value: Any) -> str:
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def read_model_config(root: Path) -> dict[str, Any]:
    path = root / "config.json"
    if not path.is_file():
        raise FidelityError(f"model checkpoint is missing config.json: {root}")
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise FidelityError(f"cannot read {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise FidelityError(f"{path} must contain a JSON object")
    if not isinstance(value.get("model_type"), str):
        raise FidelityError(f"{path} has no Transformers model_type")
    return value


def check_architecture(reference: dict[str, Any], quant: dict[str, Any]) -> dict[str, Any]:
    compared: dict[str, Any] = {}
    mismatches = []
    for key in ARCHITECTURE_KEYS:
        left, right = reference.get(key), quant.get(key)
        if left is not None and right is not None:
            compared[key] = left
            if left != right:
                mismatches.append(f"{key}: reference={left!r}, LittleBit={right!r}")
    if mismatches:
        raise FidelityError("reference and LittleBit architectures do not match: " + "; ".join(mismatches))
    if reference.get("model_type") != quant.get("model_type"):
        raise FidelityError(
            f"model_type mismatch: reference={reference.get('model_type')!r}, "
            f"LittleBit={quant.get('model_type')!r}"
        )
    return compared


def safe_tensor_shards(root: Path) -> list[Path]:
    """Resolve only local safetensors shards; never fall back to pickle-based .bin weights."""
    index_path = root / "model.safetensors.index.json"
    if index_path.is_file():
        try:
            index = json.loads(index_path.read_text(encoding="utf-8"))
            weight_map = index["weight_map"]
        except (OSError, ValueError, KeyError, TypeError) as exc:
            raise FidelityError(f"invalid safetensors index in {root}: {exc}") from exc
        if not isinstance(weight_map, dict) or not weight_map:
            raise FidelityError(f"empty safetensors weight_map in {root}")
        names = sorted({str(name) for name in weight_map.values()})
    else:
        names = sorted(
            p.name for pattern in ("model.safetensors", "model-*.safetensors", "pytorch_model*.safetensors")
            for p in root.glob(pattern)
        )
    if not names:
        raise FidelityError(
            f"no safetensors weights found in {root}; this evaluator does not load pickle-based .bin weights"
        )
    resolved = []
    for name in names:
        candidate = (root / name).resolve()
        if root.resolve() not in candidate.parents or not candidate.is_file():
            raise FidelityError(f"invalid or missing safetensors shard {name!r} in {root}")
        resolved.append(candidate)
    return resolved


def fingerprint_model(root: Path, *, hash_weights: bool) -> dict[str, Any]:
    config_path = root / "config.json"
    shards = safe_tensor_shards(root)
    files = []
    for path in [config_path, *shards]:
        entry: dict[str, Any] = {"path": path.name, "size_bytes": path.stat().st_size}
        if path == config_path or hash_weights:
            entry["sha256"] = sha256_file(path)
        files.append(entry)
    return {
        "path": str(root.resolve()),
        "config_sha256": sha256_file(config_path),
        "weight_shards": files[1:],
        "weights_hashed": bool(hash_weights),
    }


def tokenizer_fingerprint(tokenizer) -> str:
    vocab = tokenizer.get_vocab()
    if not isinstance(vocab, dict) or not vocab:
        raise FidelityError("tokenizer returned an empty or invalid vocabulary")
    special_ids = {
        name: getattr(tokenizer, name, None)
        for name in (
            "bos_token_id", "eos_token_id", "unk_token_id", "pad_token_id",
            "sep_token_id", "cls_token_id", "mask_token_id",
        )
    }
    backend = getattr(tokenizer, "backend_tokenizer", None)
    backend_config = backend.to_str() if backend is not None else None
    return canonical_sha256({
        "class": tokenizer.__class__.__name__,
        "vocab": sorted(vocab.items()),
        "special_token_ids": special_ids,
        "backend_config": backend_config,
    })


def littlebit_base_model_identity(root: Path, config: dict[str, Any]) -> str | None:
    base_path = root / "base_model.json"
    if base_path.is_file():
        try:
            info = json.loads(base_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise FidelityError(f"invalid base_model.json: {exc}") from exc
        if not isinstance(info, dict):
            raise FidelityError("base_model.json must contain a JSON object")
        if info.get("model_id"):
            return str(info["model_id"])
    manifest_path = root / littlebit.MANIFEST_NAME
    if manifest_path.is_file():
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise FidelityError(f"invalid {manifest_path.name}: {exc}") from exc
        if not isinstance(manifest, dict):
            raise FidelityError(f"{manifest_path.name} must contain a JSON object")
        training = manifest.get("training") or {}
        if isinstance(training, dict) and training.get("model_id"):
            return str(training["model_id"])
    value = config.get("_name_or_path")
    return str(value) if value else None


def check_base_model_identity(
    reference_config: dict[str, Any],
    quant_root: Path,
    quant_config: dict[str, Any],
    *,
    assume_same: bool,
) -> dict[str, Any]:
    reference_id = reference_config.get("_name_or_path")
    quant_id = littlebit_base_model_identity(quant_root, quant_config)
    reference_id = str(reference_id) if reference_id else None
    matched = reference_id is not None and quant_id is not None and reference_id == quant_id
    if not matched and not assume_same:
        raise FidelityError(
            "cannot establish that the checkpoints share the same base weights "
            f"(reference identity={reference_id!r}, LittleBit identity={quant_id!r}); "
            "verify the base model and pass --assume-same-base-model to record that explicit assertion"
        )
    return {
        "reference_identity": reference_id,
        "littlebit_identity": quant_id,
        # A matching identifier is only a matching label: it does not establish that
        # a mutable Hub revision or two local snapshots contain identical base weights.
        "status": "identity-labels-match-not-weight-verified" if matched else "operator-asserted",
    }


def load_text_sequences(
    tokenizer,
    text_file: Path,
    *,
    max_tokens: int,
    max_sequence_length: int,
) -> tuple[list[list[int]], dict[str, Any]]:
    """Read one plain-text sample per line and cap the number of next-token positions."""
    if not text_file.is_file():
        raise FidelityError(f"evaluation text file does not exist: {text_file}")
    sequences: list[list[int]] = []
    source_lines = 0
    skipped_lines = 0
    prediction_tokens = 0
    with text_file.open("r", encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, 1):
            text = line.strip()
            if not text:
                skipped_lines += 1
                continue
            if prediction_tokens >= max_tokens:
                break
            source_lines += 1
            remaining = max_tokens - prediction_tokens
            token_limit = min(max_sequence_length, remaining + 1)
            try:
                ids = tokenizer.encode(
                    text, add_special_tokens=True, truncation=True, max_length=token_limit
                )
            except Exception as exc:
                raise FidelityError(f"tokenization failed on {text_file}:{line_number}: {exc}") from exc
            ids = [int(token) for token in ids[:token_limit]]
            if len(ids) < 2:
                skipped_lines += 1
                continue
            sequences.append(ids)
            prediction_tokens += len(ids) - 1
    if not sequences:
        raise FidelityError("no usable text samples produced at least one next-token prediction")
    token_digest = hashlib.sha256()
    for ids in sequences:
        token_digest.update(np.asarray(ids, dtype="<i4").tobytes())
        token_digest.update(b"\0")
    return sequences, {
        "text_file": str(text_file.resolve()),
        "text_file_sha256": sha256_file(text_file),
        "nonempty_source_lines_used": source_lines,
        "skipped_or_empty_lines": skipped_lines,
        "sequences": len(sequences),
        "prediction_tokens": prediction_tokens,
        "max_sequence_length": max(len(ids) for ids in sequences),
        "token_ids_sha256": token_digest.hexdigest(),
    }


def compare_log_probabilities(
    reference_log_probs: np.ndarray,
    littlebit_log_probs: np.ndarray,
    targets: np.ndarray,
) -> dict[str, Any]:
    """Compute exact full-vocabulary forward KL, top-1 agreement, and teacher-forced NLL."""
    ref = np.asarray(reference_log_probs, dtype=np.float64)
    quant = np.asarray(littlebit_log_probs, dtype=np.float64)
    target_ids = np.asarray(targets, dtype=np.int64)
    if ref.ndim != 2 or quant.ndim != 2 or ref.shape != quant.shape:
        raise ValueError("reference and LittleBit log-probabilities must have the same [tokens, vocabulary] shape")
    if target_ids.ndim != 1 or target_ids.shape[0] != ref.shape[0]:
        raise ValueError("targets must contain exactly one target token per log-probability row")
    if ref.shape[0] == 0 or ref.shape[1] == 0:
        raise ValueError("at least one prediction token and one vocabulary entry are required")
    if not np.isfinite(ref).all() or not np.isfinite(quant).all():
        raise ValueError("log-probabilities contain NaN or infinity")
    if (target_ids < 0).any() or (target_ids >= ref.shape[1]).any():
        raise ValueError("target token id is outside the model vocabulary")
    probabilities = np.exp(ref)
    per_token_kl = np.sum(probabilities * (ref - quant), axis=1, dtype=np.float64)
    per_token_kl = np.maximum(per_token_kl, 0.0)
    ref_nll = -ref[np.arange(len(target_ids)), target_ids]
    quant_nll = -quant[np.arange(len(target_ids)), target_ids]
    same_top = np.argmax(ref, axis=1) == np.argmax(quant, axis=1)
    return {
        "prediction_tokens": int(ref.shape[0]),
        "vocabulary_size": int(ref.shape[1]),
        "kl_ref_to_littlebit_mean": float(np.mean(per_token_kl)),
        "kl_ref_to_littlebit_p95": float(np.percentile(per_token_kl, 95)),
        "kl_ref_to_littlebit_max": float(np.max(per_token_kl)),
        "same_top_pct": float(np.mean(same_top) * 100.0),
        "reference_mean_nll": float(np.mean(ref_nll)),
        "littlebit_mean_nll": float(np.mean(quant_nll)),
        "reference_perplexity": _safe_exp(float(np.mean(ref_nll))),
        "littlebit_perplexity": _safe_exp(float(np.mean(quant_nll))),
        "perplexity_delta_pct": _perplexity_delta(float(np.mean(ref_nll)), float(np.mean(quant_nll))),
    }


def _safe_exp(value: float) -> float | None:
    try:
        result = math.exp(value)
    except OverflowError:
        return None
    return result if math.isfinite(result) else None


def _perplexity_delta(ref_nll: float, quant_nll: float) -> float | None:
    if not math.isfinite(ref_nll) or not math.isfinite(quant_nll):
        return None
    difference = quant_nll - ref_nll
    return (math.exp(difference) - 1.0) * 100.0 if difference < 700 else None


def _resolve_device(torch, requested: str):
    if requested == "auto":
        if torch.cuda.is_available():
            return torch.device("cuda")
        if getattr(torch.backends, "mps", None) is not None and torch.backends.mps.is_available():
            return torch.device("mps")
        return torch.device("cpu")
    device = torch.device(requested)
    if device.type == "cuda" and not torch.cuda.is_available():
        raise FidelityError(f"requested device {requested} but CUDA/ROCm is unavailable")
    if device.type == "mps" and (getattr(torch.backends, "mps", None) is None or not torch.backends.mps.is_available()):
        raise FidelityError("requested MPS device but PyTorch MPS is unavailable")
    if device.type not in ("cpu", "cuda", "mps"):
        raise FidelityError(f"unsupported device type {device.type!r}")
    return device


def _resolve_dtype(torch, requested: str, device):
    if requested == "auto":
        return torch.float16 if device.type in ("cuda", "mps") else torch.float32
    mapping = {"float32": torch.float32, "float16": torch.float16, "bfloat16": torch.bfloat16}
    dtype = mapping[requested]
    if device.type == "cpu" and dtype == torch.float16:
        raise FidelityError("CPU float16 is not supported by this evaluator; use --dtype float32 or bfloat16")
    if device.type == "cuda" and dtype == torch.bfloat16 and not torch.cuda.is_bf16_supported():
        raise FidelityError("the selected CUDA/ROCm device does not report BF16 support")
    return dtype


def _model_logits(model, input_ids, torch):
    output = model(input_ids=input_ids, use_cache=False)
    logits = getattr(output, "logits", None)
    if logits is None and isinstance(output, dict):
        logits = output.get("logits")
    if logits is None or logits.ndim != 3:
        raise FidelityError("model forward did not return [batch, sequence, vocabulary] logits")
    if logits.shape[0] != 1 or logits.shape[1] != input_ids.shape[1]:
        raise FidelityError(f"unexpected model logits shape {tuple(logits.shape)} for input {tuple(input_ids.shape)}")
    if logits.shape[1] < 2:
        raise FidelityError("model returned fewer than two token positions")
    log_probs = torch.log_softmax(logits[:, :-1, :].float(), dim=-1)[0]
    if not bool(torch.isfinite(log_probs).all().item()):
        raise FidelityError("model produced NaN or infinite next-token log-probabilities")
    return log_probs


def _run_littlebit(model, sequences, ref_store, device, torch) -> dict[str, Any]:
    cursor = 0
    kl_values: list[np.ndarray] = []
    same_top = 0
    reference_nll = 0.0
    littlebit_nll = 0.0
    vocab_size = int(ref_store.shape[1])
    with torch.inference_mode():
        for sequence in sequences:
            input_ids = torch.tensor([sequence], dtype=torch.long, device=device)
            log_probs = _model_logits(model, input_ids, torch)
            count = len(sequence) - 1
            if int(log_probs.shape[-1]) != vocab_size or int(log_probs.shape[0]) != count:
                raise FidelityError("LittleBit logits shape does not match the reference model")
            ref_array = np.array(ref_store[cursor:cursor + count, :], dtype=np.float32, copy=True)
            ref_log_probs = torch.from_numpy(ref_array).to(device=device)
            target_ids = input_ids[:, 1:].reshape(-1)
            kl = (ref_log_probs.exp() * (ref_log_probs - log_probs)).sum(dim=-1).clamp_min_(0.0)
            ref_top = ref_log_probs.argmax(dim=-1)
            quant_top = log_probs.argmax(dim=-1)
            same_top += int((ref_top == quant_top).sum().item())
            reference_nll += float((-ref_log_probs.gather(1, target_ids[:, None])).sum().item())
            littlebit_nll += float((-log_probs.gather(1, target_ids[:, None])).sum().item())
            kl_values.append(kl.cpu().numpy().astype(np.float64, copy=False))
            cursor += count
    expected = int(ref_store.shape[0])
    if cursor != expected:
        raise FidelityError(f"LittleBit pass compared {cursor} of {expected} prediction tokens")
    all_kl = np.concatenate(kl_values)
    return {
        "prediction_tokens": expected,
        "vocabulary_size": vocab_size,
        "kl_ref_to_littlebit_mean": float(np.mean(all_kl)),
        "kl_ref_to_littlebit_p95": float(np.percentile(all_kl, 95)),
        "kl_ref_to_littlebit_max": float(np.max(all_kl)),
        "same_top_pct": float(same_top / expected * 100.0),
        "reference_mean_nll": reference_nll / expected,
        "littlebit_mean_nll": littlebit_nll / expected,
        "reference_perplexity": _safe_exp(reference_nll / expected),
        "littlebit_perplexity": _safe_exp(littlebit_nll / expected),
        "perplexity_delta_pct": _perplexity_delta(reference_nll / expected, littlebit_nll / expected),
    }


def markdown_report(report: dict[str, Any]) -> str:
    metrics = report["metrics"]
    verdict = report["verdict"]
    lines = [
        "# LittleBit next-token fidelity",
        "",
        f"**Preliminary distribution result: {verdict['label']}**",
        "",
        "This is a distribution-only measurement. It is not the full OmniCortex model acceptance gate.",
        "",
        "| Measure | Result |",
        "|---|---:|",
        f"| Prediction tokens | {metrics['prediction_tokens']} |",
        f"| Vocabulary size | {metrics['vocabulary_size']} |",
        f"| Mean full-vocabulary KL (reference to LittleBit) | {metrics['kl_ref_to_littlebit_mean']:.6f} |",
        f"| 95th-percentile token KL | {metrics['kl_ref_to_littlebit_p95']:.6f} |",
        f"| Maximum token KL | {metrics['kl_ref_to_littlebit_max']:.6f} |",
        f"| Same top-1 token | {metrics['same_top_pct']:.2f}% |",
        f"| Reference perplexity | {metrics['reference_perplexity'] if metrics['reference_perplexity'] is not None else 'overflow'} |",
        f"| LittleBit perplexity | {metrics['littlebit_perplexity'] if metrics['littlebit_perplexity'] is not None else 'overflow'} |",
        f"| Perplexity delta | {metrics['perplexity_delta_pct'] if metrics['perplexity_delta_pct'] is not None else 'unavailable'}% |",
        "",
        f"Thresholds: KL at most {report['thresholds']['max_kld']}; same top-1 at least {report['thresholds']['min_same_top']}%.",
        "",
        "## Provenance",
        "",
        f"- LittleBit upstream commit: {report['upstream']['commit']}",
        f"- Reference checkpoint: {report['reference']['path']}",
        f"- LittleBit checkpoint: {report['littlebit']['path']}",
        f"- Base model identity: {report['reference']['base_model_identity']['status']}",
        f"- Token IDs SHA-256: {report['data']['token_ids_sha256']}",
        f"- Text input SHA-256: {report['data']['text_file_sha256']}",
        f"- Device: {report['runtime']['device']}; dtype: {report['runtime']['dtype']}",
        "",
        "## Not measured",
        "",
        "- TestQA answer retention and confident mistakes versus abstentions.",
        "- H-Neuron/CETT activity drift and classifier flag flips.",
        "- Truth-probe AUROC transfer.",
        "- Serving latency, memory consumption, GGUF conversion, or MI50/gfx906 training.",
        "",
        "Do not use this report alone to promote a checkpoint. Add the remaining measurements before applying the full acceptance gate.",
        "",
    ]
    if verdict["reasons"]:
        lines.extend(["Reasons:"] + [f"- {reason}" for reason in verdict["reasons"]] + [""])
    return "\n".join(lines)


def require_remote_code_opt_in(enabled: bool) -> None:
    # The pinned LittleBit loader hard-codes trust_remote_code=True internally.
    # Make that upstream behavior an explicit operator decision, not a hidden default.
    if not enabled:
        raise FidelityError(
            "the pinned upstream LittleBit loader hard-codes Transformers trust_remote_code=True; "
            "review the local model/tokenizer code and pass --trust-remote-code explicitly"
        )


def run(args: argparse.Namespace) -> dict[str, Any]:
    require_remote_code_opt_in(args.trust_remote_code)
    upstream = littlebit.validate_upstream(args.upstream)
    reference_root = Path(args.reference).expanduser().resolve()
    quant_root = Path(args.littlebit).expanduser().resolve()
    text_file = Path(args.texts).expanduser().resolve()
    output = Path(args.out).expanduser().resolve()
    if not reference_root.is_dir() or not quant_root.is_dir():
        raise FidelityError("--reference and --littlebit must be local checkpoint directories")
    if reference_root == quant_root:
        raise FidelityError("reference and LittleBit checkpoints must be different directories")
    reference_config = read_model_config(reference_root)
    quant_config = read_model_config(quant_root)
    architecture = check_architecture(reference_config, quant_config)
    base_identity = check_base_model_identity(
        reference_config, quant_root, quant_config, assume_same=args.assume_same_base_model
    )
    quant_inspection = littlebit.inspect_checkpoint(quant_root, hash_weights=not args.skip_weight_hash)
    reference_fingerprint = fingerprint_model(reference_root, hash_weights=not args.skip_weight_hash)

    output.mkdir(parents=True, exist_ok=True)
    temp_root = Path(args.temp_dir).expanduser().resolve() if args.temp_dir else output
    temp_root.mkdir(parents=True, exist_ok=True)

    try:
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer
    except Exception as exc:
        raise FidelityError(f"fidelity environment needs PyTorch and Transformers: {exc}") from exc

    device = _resolve_device(torch, args.device)
    dtype = _resolve_dtype(torch, args.dtype, device)
    tokenizer_reference = AutoTokenizer.from_pretrained(
        str(reference_root), local_files_only=True, trust_remote_code=args.trust_remote_code
    )
    tokenizer_quant = AutoTokenizer.from_pretrained(
        str(quant_root), local_files_only=True, trust_remote_code=args.trust_remote_code
    )
    reference_tokenizer_hash = tokenizer_fingerprint(tokenizer_reference)
    quant_tokenizer_hash = tokenizer_fingerprint(tokenizer_quant)
    if reference_tokenizer_hash != quant_tokenizer_hash:
        raise FidelityError("reference and LittleBit tokenizers differ; matched next-token comparison would be invalid")

    sequences, data_info = load_text_sequences(
        tokenizer_reference, text_file,
        max_tokens=args.max_tokens,
        max_sequence_length=args.max_sequence_length,
    )
    prediction_tokens = sum(len(seq) - 1 for seq in sequences)
    estimated_bytes = prediction_tokens * int(reference_config.get("vocab_size", 0)) * 4
    if estimated_bytes <= 0:
        raise FidelityError("reference config has no positive vocab_size for estimating temporary storage")
    estimated_gib = estimated_bytes / (1024 ** 3)
    if estimated_gib > args.max_temp_gib:
        raise FidelityError(
            f"reference log-probability cache needs approximately {estimated_gib:.3f} GiB, "
            f"above --max-temp-gib {args.max_temp_gib:.3f}; reduce --max-tokens or raise the limit"
        )
    available_bytes = shutil.disk_usage(temp_root).free
    if estimated_bytes > int(available_bytes * 0.9):
        raise FidelityError(
            f"not enough free space in {temp_root}: need about {estimated_gib:.3f} GiB, "
            f"have {available_bytes / (1024 ** 3):.3f} GiB"
        )

    output_report = None
    with tempfile.TemporaryDirectory(prefix="littlebit-fidelity-", dir=temp_root) as temp_dir:
        map_path = Path(temp_dir) / "reference-log-probs.f32"
        ref_store = None
        print(f"Loading reference checkpoint on {device} ({dtype})", flush=True)
        try:
            reference_model = AutoModelForCausalLM.from_pretrained(
                str(reference_root),
                torch_dtype=dtype,
                low_cpu_mem_usage=True,
                use_safetensors=True,
                local_files_only=True,
                trust_remote_code=args.trust_remote_code,
            )
            reference_model.to(device)
            reference_model.eval()
            with torch.inference_mode():
                probe_ids = torch.tensor([sequences[0]], dtype=torch.long, device=device)
                probe_logits = _model_logits(reference_model, probe_ids, torch)
            vocab_size = int(probe_logits.shape[-1])
            actual_cache_bytes = prediction_tokens * vocab_size * 4
            actual_cache_gib = actual_cache_bytes / (1024 ** 3)
            if actual_cache_gib > args.max_temp_gib:
                raise FidelityError(
                    f"actual reference log-probability cache needs {actual_cache_gib:.3f} GiB, "
                    f"above --max-temp-gib {args.max_temp_gib:.3f}"
                )
            if actual_cache_bytes > int(shutil.disk_usage(temp_root).free * 0.9):
                raise FidelityError(
                    f"not enough free space in {temp_root} for the actual vocabulary cache "
                    f"({actual_cache_gib:.3f} GiB required)"
                )
            reference_vocab = reference_config.get("vocab_size")
            quant_vocab = quant_config.get("vocab_size")
            if reference_vocab is not None and vocab_size != int(reference_vocab):
                raise FidelityError(
                    f"reference logits vocab_size {vocab_size} differs from reference config {reference_vocab}"
                )
            if quant_vocab is not None and vocab_size != int(quant_vocab):
                raise FidelityError(
                    f"reference logits vocab_size {vocab_size} differs from LittleBit config {quant_vocab}"
                )
            ref_store = np.memmap(map_path, dtype=np.float32, mode="w+", shape=(prediction_tokens, vocab_size))
            cursor = 0
            first_count = len(sequences[0]) - 1
            ref_store[:first_count, :] = probe_logits.cpu().numpy()
            cursor += first_count
            with torch.inference_mode():
                for sequence in sequences[1:]:
                    input_ids = torch.tensor([sequence], dtype=torch.long, device=device)
                    log_probs = _model_logits(reference_model, input_ids, torch)
                    count = len(sequence) - 1
                    if int(log_probs.shape[-1]) != vocab_size or int(log_probs.shape[0]) != count:
                        raise FidelityError("reference output shape changed between sequences")
                    ref_store[cursor:cursor + count, :] = log_probs.cpu().numpy()
                    cursor += count
            if cursor != prediction_tokens:
                raise FidelityError("reference pass did not cover all expected token positions")
            ref_store.flush()
        finally:
            if "reference_model" in locals():
                del reference_model
            if "probe_logits" in locals():
                del probe_logits
            gc.collect()
            if device.type == "cuda":
                torch.cuda.empty_cache()

        print(f"Loading LittleBit checkpoint on {device} ({dtype})", flush=True)
        try:
            if upstream["path"] not in sys.path:
                sys.path.insert(0, upstream["path"])
            import quantization.hub as littlebit_hub
            upstream_hub = Path(littlebit_hub.__file__).resolve()
            if not upstream_hub.is_relative_to(Path(upstream["path"]).resolve()):
                raise FidelityError(
                    f"imported LittleBit loader from {upstream_hub}, not the pinned checkout at {upstream['path']}"
                )
            LittleBitModel = littlebit_hub.LittleBitModel
            littlebit_model = LittleBitModel.from_pretrained(
                str(quant_root), torch_dtype=dtype, device=str(device), fold=True
            )
            littlebit_model.eval()
            metrics = _run_littlebit(littlebit_model, sequences, ref_store, device, torch)
        finally:
            if "littlebit_model" in locals():
                del littlebit_model
            gc.collect()
            if device.type == "cuda":
                torch.cuda.empty_cache()
            if ref_store is not None:
                ref_store.flush()
                del ref_store

        row = {"next_token": {"kld": metrics["kl_ref_to_littlebit_mean"], "same_top": metrics["same_top_pct"]}}
        thresholds = QF.limits(args.preset, max_kld=args.max_kld, min_same_top=args.min_same_top)
        label, reasons = QF.verdict(row, thresholds)
        output_report = {
            "schema": REPORT_SCHEMA,
            "scope": "preliminary-next-token-distribution-only",
            "upstream": upstream,
            "reference": {
                **reference_fingerprint,
                "model_type": reference_config.get("model_type"),
                "architecture": architecture,
                "base_model_identity": base_identity,
                "tokenizer_sha256": reference_tokenizer_hash,
            },
            "littlebit": {
                "path": str(quant_root),
                "model_type": quant_config.get("model_type"),
                "quantization": quant_inspection["quantization"],
                "packed_factor_tensor_count": quant_inspection["packed_factor_tensor_count"],
                "weights_hashed": not args.skip_weight_hash,
                "files": quant_inspection["files"],
                "tokenizer_sha256": quant_tokenizer_hash,
            },
            "data": data_info,
            "runtime": {
                "device": str(device),
                "dtype": str(dtype).replace("torch.", ""),
                "temporary_reference_cache_bytes": int(estimated_bytes),
                "temporary_cache_directory": str(temp_root),
                "remote_code_trusted": bool(args.trust_remote_code),
            },
            "metrics": metrics,
            "thresholds": thresholds,
            "verdict": {"label": label, "reasons": reasons},
            "limitations": [
                "This report measures next-token distribution fidelity only.",
                "TestQA, H-Neuron/CETT and truth-probe transfer have not been measured.",
                "This schema is deliberately not accepted by scripts/accept_gate.py.",
                "No serving, GGUF conversion, training, or hardware qualification is implied.",
            ],
        }

    report_path = output / "littlebit-fidelity.json"
    markdown_path = output / "littlebit-fidelity.md"
    report_path.write_text(json.dumps(output_report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    markdown_path.write_text(markdown_report(output_report), encoding="utf-8")
    return output_report


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--upstream", required=True, help="clean LittleBit checkout at the pinned revision")
    parser.add_argument("--reference", required=True, help="local full-precision Transformers checkpoint (safetensors)")
    parser.add_argument("--littlebit", required=True, help="local LittleBit checkpoint directory")
    parser.add_argument("--texts", required=True, help="UTF-8 text file: one fixed prompt/sample per line")
    parser.add_argument("--out", default="runs/littlebit-fidelity")
    parser.add_argument("--temp-dir", help="directory for temporary reference log-probabilities (default: --out)")
    parser.add_argument("--device", default="auto", help="cpu, cuda, cuda:0, mps, or auto")
    parser.add_argument("--dtype", choices=["auto", "float32", "float16", "bfloat16"], default="auto")
    parser.add_argument("--max-tokens", type=int, default=1024, help="maximum next-token positions across all lines")
    parser.add_argument("--max-sequence-length", type=int, default=256)
    parser.add_argument("--max-temp-gib", type=float, default=8.0, help="cap for temporary reference log-probabilities")
    parser.add_argument("--skip-weight-hash", action="store_true", help="record shard sizes but omit full weight hashes")
    parser.add_argument("--trust-remote-code", action="store_true",
                        help="allow reviewed local model/tokenizer Python code to execute")
    parser.add_argument("--assume-same-base-model", action="store_true",
                        help="assert that both local checkpoints originate from the same base weights when metadata cannot prove it")
    parser.add_argument("--preset", choices=list(QF.PRESETS), default="default")
    parser.add_argument("--max-kld", type=float)
    parser.add_argument("--min-same-top", type=float)
    args = parser.parse_args(argv)
    if args.max_tokens < 1 or args.max_sequence_length < 2:
        parser.error("--max-tokens must be positive and --max-sequence-length must be at least 2")
    if not math.isfinite(args.max_temp_gib) or args.max_temp_gib <= 0:
        parser.error("--max-temp-gib must be finite and positive")
    try:
        report = run(args)
    except (FidelityError, littlebit.LittleBitError, OSError, ValueError, RuntimeError) as exc:
        print(f"littlebit-fidelity: error: {exc}", file=sys.stderr)
        return 2
    print(markdown_report(report))
    print(f"wrote {Path(args.out) / 'littlebit-fidelity.json'} and littlebit-fidelity.md")
    return 0 if report["verdict"]["label"] != "loses" else 1


if __name__ == "__main__":
    raise SystemExit(main())
