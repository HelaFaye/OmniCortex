#!/usr/bin/env python3
"""Measure transfer of a reference-trained HF Truth Probe to a LittleBit checkpoint.

Uses the existing truth_probe.HFFeatures and Probe format. It never trains a
probe on the comparison rows. Both models score the same fixed labelled answers,
sequentially, with the reference probe held constant.
"""
from __future__ import annotations

import argparse
import gc
import json
import sys
from pathlib import Path
from typing import Any, Sequence

import numpy as np

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import littlebit
import littlebit_fidelity as LF
import truth_probe as TP

REPORT_SCHEMA = "omnicortex-littlebit-truth-transfer/1"


class TruthTransferError(RuntimeError):
    """Invalid probe, data, model or feature-stage compatibility."""


def truth_source_fingerprint(path: Path) -> dict[str, Any]:
    if path.is_file():
        files = [path]
    elif path.is_dir():
        files = sorted(path.glob("*.jsonl"))
    else:
        raise TruthTransferError(f"truth data path is neither a file nor a directory: {path}")
    if not files:
        raise TruthTransferError(f"no JSONL truth-data files found at {path}")
    entries = []
    for file_path in files:
        entries.append({
            "path": str(file_path.relative_to(path)) if path.is_dir() else file_path.name,
            "size_bytes": file_path.stat().st_size,
            "sha256": LF.sha256_file(file_path),
        })
    return {
        "path": str(path),
        "files": entries,
        "source_sha256": LF.canonical_sha256(entries),
    }


def _origin_status(probe, reference_config, assume_probe_reference):
    trained_model = probe.meta.get("model")
    reference_model = reference_config.get("_name_or_path")
    if trained_model and reference_model and str(trained_model) == str(reference_model):
        return {
            "status": "probe-model-label-matches-reference-not-weight-verified",
            "probe_model_label": str(trained_model),
            "reference_model_label": str(reference_model),
        }
    if not assume_probe_reference:
        raise TruthTransferError(
            "the probe metadata does not identify the supplied reference checkpoint; "
            "verify the probe was trained on this reference and pass --assume-probe-reference"
        )
    return {
        "status": "operator-asserted",
        "probe_model_label": str(trained_model) if trained_model else None,
        "reference_model_label": str(reference_model) if reference_model else None,
    }


def _scores(probe, features, labels):
    if len(features) != len(labels):
        raise TruthTransferError("feature rows and labels have different counts")
    if not features:
        raise TruthTransferError("no feature rows were extracted")
    stage_count = len(probe.stages)
    values = np.empty((len(features), stage_count), dtype=np.float64)
    for row_index, row in enumerate(features):
        if len(row) != stage_count:
            raise TruthTransferError(f"feature row {row_index} has {len(row)} stages, expected {stage_count}")
        for stage_index, vector in enumerate(row):
            values[row_index, stage_index] = probe.p(stage_index, vector)
    return values


def transfer_metrics(probe, reference_features, littlebit_features, labels):
    from sklearn.metrics import roc_auc_score

    labels = np.asarray(labels, dtype=np.int64)
    if labels.ndim != 1 or len(set(labels.tolist())) != 2:
        raise TruthTransferError("truth transfer needs both true and false labelled examples")
    ref = _scores(probe, reference_features, labels)
    quant = _scores(probe, littlebit_features, labels)
    reference_best = int(probe.best)
    if reference_best < 0 or reference_best >= len(probe.stages):
        raise TruthTransferError("probe best-stage index is outside its stage list")

    def aucs(matrix):
        return [float(roc_auc_score(labels, matrix[:, i])) for i in range(matrix.shape[1])]

    ref_auc, lb_auc = aucs(ref), aucs(quant)
    eligible = [i for i, value in enumerate(probe.auc) if float(value) >= 0.7]
    best_quant = max(eligible, key=lambda i: lb_auc[i]) if eligible else None
    return {
        "rows": int(len(labels)),
        "true_rows": int(labels.sum()),
        "false_rows": int(len(labels) - labels.sum()),
        "reference_probe_best_stage": probe.stages[reference_best],
        "reference_cv_auc_at_best_stage": float(probe.auc[reference_best]),
        "reference_heldout_auc_at_probe_stage": ref_auc[reference_best],
        "littlebit_heldout_auc_at_probe_stage": lb_auc[reference_best],
        "heldout_auc_drop_at_probe_stage": ref_auc[reference_best] - lb_auc[reference_best],
        "best_eligible_littlebit_stage": probe.stages[best_quant] if best_quant is not None else None,
        "best_eligible_littlebit_auc": lb_auc[best_quant] if best_quant is not None else None,
        "per_stage": [
            {
                "stage": probe.stages[i],
                "probe_train_cv_auc": float(probe.auc[i]),
                "reference_heldout_auc": ref_auc[i],
                "littlebit_heldout_auc": lb_auc[i],
                "heldout_auc_drop": ref_auc[i] - lb_auc[i],
            }
            for i in range(len(probe.stages))
        ],
    }


def _load_features(role, root, upstream, dtype, device, trust_remote_code):
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(
        str(root), local_files_only=True, trust_remote_code=trust_remote_code
    )
    if role == "reference":
        model = AutoModelForCausalLM.from_pretrained(
            str(root), torch_dtype=dtype, low_cpu_mem_usage=True, use_safetensors=True,
            local_files_only=True, trust_remote_code=trust_remote_code,
        )
        model.to(device)
    else:
        if upstream["path"] not in sys.path:
            sys.path.insert(0, upstream["path"])
        import quantization.hub as hub
        hub_path = Path(hub.__file__).resolve()
        if not hub_path.is_relative_to(Path(upstream["path"]).resolve()):
            raise TruthTransferError("LittleBit loader did not resolve from the pinned upstream checkout")
        wrapper = hub.LittleBitModel.from_pretrained(
            str(root), torch_dtype=dtype, device=str(device), fold=True
        )
        # HFFeatures uses the underlying Transformers architecture to identify
        # layer lists; the modules themselves remain LittleBit-patched.
        model = wrapper.model
    model.eval()
    feat = TP.HFFeatures(model=model, tok=tokenizer, model_id=str(root))
    return model, tokenizer, feat


def _extract(role, root, tasks, probe, upstream, dtype, device, trust_remote_code):
    model = tokenizer = feat = None
    try:
        print(f"Loading {role} for Truth Probe features on {device} ({dtype})", flush=True)
        model, tokenizer, feat = _load_features(
            role, root, upstream, dtype, device, trust_remote_code
        )
        stages, values, labels = TP.featurize(
            feat, tasks, probe.meta.get("pool", "last"),
            framing=probe.meta.get("framing", "answer"),
        )
        if list(stages) != list(probe.stages):
            raise TruthTransferError(
                f"{role} feature stages do not match the probe: found {len(stages)}, expected {len(probe.stages)}"
            )
        return values, labels
    finally:
        if model is not None:
            del model
        if tokenizer is not None:
            del tokenizer
        if feat is not None:
            del feat
        gc.collect()
        if device.type == "cuda":
            import torch
            torch.cuda.empty_cache()


def markdown_report(report):
    m = report["metrics"]
    lines = [
        "# LittleBit Truth Probe transfer",
        "",
        "This is a preliminary transfer measurement using a probe trained on the reference model.",
        "",
        f"- Reference held-out AUROC at the probe's best stage: {m['reference_heldout_auc_at_probe_stage']:.4f}",
        f"- LittleBit held-out AUROC at that same stage: {m['littlebit_heldout_auc_at_probe_stage']:.4f}",
        f"- AUROC drop: {m['heldout_auc_drop_at_probe_stage']:.4f}",
        f"- Rows: {m['rows']} ({m['true_rows']} true, {m['false_rows']} false)",
        f"- Probe stage: {m['reference_probe_best_stage']}",
        f"- Probe/reference identity: {report['probe_reference_identity']['status']}",
        f"- Holdout disjointness: {report['holdout_disjointness']}",
        "",
        "## Per-stage results",
        "",
        "| Stage | Probe CV AUROC | Reference held-out AUROC | LittleBit held-out AUROC | Drop |",
        "|---|---:|---:|---:|---:|",
    ]
    for row in m["per_stage"]:
        lines.append(
            f"| {row['stage']} | {row['probe_train_cv_auc']:.4f} | "
            f"{row['reference_heldout_auc']:.4f} | {row['littlebit_heldout_auc']:.4f} | "
            f"{row['heldout_auc_drop']:.4f} |"
        )
    lines.extend([
        "",
        "## Provenance",
        "",
        f"- Upstream: {report['upstream']['commit']}",
        f"- Probe file SHA-256: {report['probe']['sha256']}",
        f"- Truth-data source SHA-256: {report['truth_data']['source_sha256']}",
        f"- Canonical truth rows SHA-256: {report['truth_data']['rows_sha256']}",
        f"- Tokenizer SHA-256: {report['tokenizer_sha256']}",
        f"- Device / dtype: {report['runtime']['device']} / {report['runtime']['dtype']}",
        "",
        "This report does not train or recalibrate the probe on LittleBit. It does not measure H-Neuron/CETT drift, "
        "TestQA answer retention, serving quality or the full acceptance gate.",
        "",
    ])
    return "\n".join(lines)


def run(args):
    if not args.trust_remote_code:
        raise TruthTransferError(
            "the pinned LittleBit loader hard-codes Transformers trust_remote_code=True; "
            "review local model code and pass --trust-remote-code"
        )
    if not args.assume_holdout_disjoint:
        raise TruthTransferError(
            "the existing probe format does not store its training-row fingerprint; independently verify the "
            "supplied truth data is held out and pass --assume-holdout-disjoint"
        )

    upstream = littlebit.validate_upstream(args.upstream)
    reference_root = Path(args.reference).expanduser().resolve()
    littlebit_root = Path(args.littlebit).expanduser().resolve()
    if not reference_root.is_dir() or not littlebit_root.is_dir() or reference_root == littlebit_root:
        raise TruthTransferError("reference and LittleBit must be different local checkpoint directories")
    reference_config = LF.read_model_config(reference_root)
    littlebit_config = LF.read_model_config(littlebit_root)
    architecture = LF.check_architecture(reference_config, littlebit_config)
    base_identity = LF.check_base_model_identity(
        reference_config, littlebit_root, littlebit_config,
        assume_same=args.assume_same_base_model,
    )

    probe_path = Path(args.probe).expanduser().resolve()
    if not probe_path.is_file():
        raise TruthTransferError(f"probe file does not exist: {probe_path}")
    probe = TP.Probe.load(probe_path)
    if probe.meta.get("backend") != "hf":
        raise TruthTransferError("the supplied probe must have been trained with the Hugging Face backend")
    if not probe.stages or len(probe.stages) != len(probe.auc):
        raise TruthTransferError("probe has inconsistent or empty stages")
    if len(set(probe.stages)) != len(probe.stages):
        raise TruthTransferError("probe stage names are not unique")
    if len(probe.coef) != len(probe.stages) or len(probe.mean) != len(probe.stages) or len(probe.std) != len(probe.stages):
        raise TruthTransferError("probe parameter arrays do not match its stage list")
    probe_origin = _origin_status(probe, reference_config, args.assume_probe_reference)

    truth_path = Path(args.truth_data).expanduser().resolve()
    source_fingerprint = truth_source_fingerprint(truth_path)
    rows = TP.build_rows([str(truth_path)], seed=args.seed, borrow=False)
    if args.max_rows:
        rows = rows[:args.max_rows]
    if not rows or len({bool(r["label"]) for r in rows}) != 2:
        raise TruthTransferError("truth data must contain both true and false answers")
    data_hash = LF.canonical_sha256(rows)

    try:
        import torch
        from transformers import AutoTokenizer
    except Exception as exc:
        raise TruthTransferError(f"Truth Probe transfer needs PyTorch and Transformers: {exc}") from exc
    device = LF._resolve_device(torch, args.device)
    dtype = LF._resolve_dtype(torch, args.dtype, device)
    ref_tok = AutoTokenizer.from_pretrained(
        str(reference_root), local_files_only=True, trust_remote_code=args.trust_remote_code
    )
    lb_tok = AutoTokenizer.from_pretrained(
        str(littlebit_root), local_files_only=True, trust_remote_code=args.trust_remote_code
    )
    ref_hash, lb_hash = LF.tokenizer_fingerprint(ref_tok), LF.tokenizer_fingerprint(lb_tok)
    del ref_tok, lb_tok
    if ref_hash != lb_hash:
        raise TruthTransferError("reference and LittleBit tokenizers differ")

    reference_fingerprint = LF.fingerprint_model(
        reference_root, hash_weights=not args.skip_weight_hash
    )
    littlebit_fingerprint = littlebit.inspect_checkpoint(
        littlebit_root, hash_weights=not args.skip_weight_hash
    )
    ref_features, ref_labels = _extract(
        "reference", reference_root, rows, probe, upstream, dtype, device, args.trust_remote_code
    )
    lb_features, lb_labels = _extract(
        "littlebit", littlebit_root, rows, probe, upstream, dtype, device, args.trust_remote_code
    )
    if not np.array_equal(np.asarray(ref_labels), np.asarray(lb_labels)):
        raise TruthTransferError("reference and LittleBit feature extraction changed the truth labels")
    metrics = transfer_metrics(probe, ref_features, lb_features, ref_labels)
    report = {
        "schema": REPORT_SCHEMA,
        "scope": "preliminary-hf-truth-probe-transfer",
        "upstream": upstream,
        "reference": {
            **reference_fingerprint,
            "model_type": reference_config.get("model_type"),
            "architecture": architecture,
        },
        "littlebit": {
            "path": str(littlebit_root),
            "model_type": littlebit_config.get("model_type"),
            "quantization": littlebit_fingerprint["quantization"],
            "packed_factor_tensor_count": littlebit_fingerprint["packed_factor_tensor_count"],
            "files": littlebit_fingerprint["files"],
            "weights_hashed": not args.skip_weight_hash,
        },
        "base_model_identity": base_identity,
        "probe_reference_identity": probe_origin,
        "probe": {"path": str(probe_path), "sha256": LF.sha256_file(probe_path), "meta": probe.meta},
        "truth_data": {
            **source_fingerprint,
            "rows_sha256": data_hash,
            "rows": len(rows),
        },
        "tokenizer_sha256": ref_hash,
        "holdout_disjointness": "operator-asserted",
        "runtime": {"device": str(device), "dtype": str(dtype).replace("torch.", ""),
                    "trust_remote_code": True},
        "metrics": metrics,
        "limitations": [
            "The supplied truth data is assumed disjoint from probe training; existing probe files do not record a train-row hash.",
            "A matching model-ID label is not proof of identical base weights or immutable Hub revision.",
            "This is not the full model acceptance gate.",
        ],
    }
    out = Path(args.out).expanduser().resolve()
    out.mkdir(parents=True, exist_ok=True)
    (out / "littlebit-truth-transfer.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    (out / "littlebit-truth-transfer.md").write_text(markdown_report(report), encoding="utf-8")
    return report


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--upstream", required=True)
    parser.add_argument("--reference", required=True)
    parser.add_argument("--littlebit", required=True)
    parser.add_argument("--probe", required=True)
    parser.add_argument("--truth-data", required=True, help="local JSONL/file/folder with explicit true and false rows")
    parser.add_argument("--max-rows", type=int, default=200, help="maximum held-out truth rows (0: all)")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--out", default="runs/littlebit-truth-transfer")
    parser.add_argument("--device", default="auto")
    parser.add_argument("--dtype", choices=["auto", "float32", "float16", "bfloat16"], default="auto")
    parser.add_argument("--trust-remote-code", action="store_true")
    parser.add_argument("--assume-same-base-model", action="store_true")
    parser.add_argument("--assume-probe-reference", action="store_true")
    parser.add_argument("--assume-holdout-disjoint", action="store_true")
    parser.add_argument("--skip-weight-hash", action="store_true",
                        help="record shard sizes but omit full model weight SHA-256 hashes")
    args = parser.parse_args(argv)
    if args.max_rows < 0:
        parser.error("--max-rows must be nonnegative")
    try:
        report = run(args)
    except (TruthTransferError, littlebit.LittleBitError, LF.FidelityError, OSError, ValueError, RuntimeError) as exc:
        print(f"littlebit-truth-transfer: error: {exc}", file=sys.stderr)
        return 2
    print(markdown_report(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
