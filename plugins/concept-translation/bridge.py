"""Fit a linear map from model A's layer to model B's (ridge regression on mean-pooled residual streams).

Pooled per text, so the two tokenizers never have to agree on tokens. The map is centred:
W @ (h_a - mu_a) + mu_b. R² on a held-out fifth of the texts measures how much of B's
layer A's explains. The NPZ records a calibration-file hash and model snapshot fingerprints
when local snapshot directories are supplied; no calibration text is copied into the artifact.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))


def pooled(model_id, layer, texts, device="auto"):
    import interventions as IV
    M = IV.load(model_id, device, "float32")
    if isinstance(layer, bool) or not isinstance(layer, int) or not 0 <= layer < len(M.layers):
        raise ValueError(f"layer {layer!r} is outside the loaded model's 0..{len(M.layers) - 1} range")
    torch = M.torch
    out = []
    for text in texts:
        ids = M.encode(text)[:, :512]
        with IV.Hooks(M) as hooks:
            hooks.on("resid_post", layer, key="h")
            with torch.no_grad():
                M.m(ids)
            out.append(hooks.grab["h"][0].float().mean(0).cpu().numpy())
    description = M.describe()
    config = getattr(M.m.config, "text_config", M.m.config)
    description["architecture"] = str(getattr(config, "model_type", type(config).__name__))
    return np.stack(out), description


def fit(A, B, alpha=10.0, seed=0):
    if A.ndim != 2 or B.ndim != 2 or len(A) != len(B):
        raise ValueError("A and B must be rank-2 arrays with the same number of rows")
    if len(A) < 20 or A.shape[1] < 1 or B.shape[1] < 1:
        raise ValueError("at least 20 paired calibration texts and non-empty feature widths are required")
    if not np.isfinite(A).all() or not np.isfinite(B).all():
        raise ValueError("A and B activations must contain only finite values")
    if not np.isfinite(alpha) or alpha <= 0:
        raise ValueError("alpha must be finite and greater than zero")
    n = len(A)
    idx = np.random.default_rng(seed).permutation(n)
    test, train = idx[: max(1, n // 5)], idx[max(1, n // 5):]
    mu_a, mu_b = A[train].mean(0), B[train].mean(0)
    Xa, Xb = A[train] - mu_a, B[train] - mu_b
    W = np.linalg.solve(Xa.T @ Xa + alpha * np.eye(A.shape[1]), Xa.T @ Xb).T  # [d_b, d_a]
    pred = (A[test] - mu_a) @ W.T + mu_b
    ss_res = ((B[test] - pred) ** 2).sum()
    ss_tot = ((B[test] - B[test].mean(0)) ** 2).sum()
    return W, mu_a, mu_b, float(1 - ss_res / max(ss_tot, 1e-12))


def _text_subset_sha256(texts: list[str], indices) -> str:
    """Fingerprint the ordered non-empty, trimmed text rows in a deterministic calibration split."""
    payload = json.dumps([texts[int(i)] for i in sorted(indices)],
                         ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _model_fingerprint(model_info: dict, explicit_dir: str | None) -> dict:
    """Hash a local HF snapshot and cross-check it against the model that was measured."""
    if explicit_dir:
        directory = Path(explicit_dir).expanduser()
        if not directory.is_dir():
            raise ValueError(f"explicit model fingerprint directory does not exist: {explicit_dir}")
        source = "operator-supplied"
    else:
        candidates = [model_info.get("resolved_name"), model_info.get("requested_name")]
        directory = next((Path(p).expanduser() for p in candidates if p and Path(p).expanduser().is_dir()), None)
        source = "resolved-local-path"
    if directory is None:
        return {"weight_tree_sha256": None, "fingerprint_file_count": None, "fingerprint_bytes": None,
                "fingerprint_source": None}

    config_path = directory / "config.json"
    has_weights = any(directory.glob("*.safetensors")) or any(directory.glob("pytorch_model*.bin"))
    if not config_path.is_file() or not has_weights:
        if explicit_dir:
            raise ValueError(f"fingerprint directory is not a Hugging Face checkpoint with config.json and weights: {directory}")
        return {"weight_tree_sha256": None, "fingerprint_file_count": None, "fingerprint_bytes": None,
                "fingerprint_source": None}
    try:
        config = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read model config for fingerprinting: {exc}") from exc
    if not isinstance(config, dict):
        raise ValueError(f"checkpoint config must be a JSON object: {config_path}")
    if isinstance(config.get("text_config"), dict):
        config = config["text_config"]
    architecture = config.get("model_type")
    width = next((config.get(key) for key in ("hidden_size", "n_embd", "d_model")
                  if config.get(key) is not None), None)
    layers = next((config.get(key) for key in ("num_hidden_layers", "n_layer", "num_layers", "n_layers")
                   if config.get(key) is not None), None)
    try:
        width, layers = int(width), int(layers)
    except (TypeError, ValueError):
        raise ValueError(f"checkpoint config does not expose a recognised hidden width and layer count: {config_path}")
    if architecture != model_info.get("architecture"):
        raise ValueError(f"fingerprint checkpoint architecture {architecture!r} does not match loaded model "
                         f"{model_info.get('architecture')!r}")
    if width != int(model_info["d_model"]) or layers != int(model_info["n_layers"]):
        raise ValueError(
            f"fingerprint checkpoint shape ({layers} layers, width {width}) does not match loaded model "
            f"({model_info['n_layers']} layers, width {model_info['d_model']})"
        )
    import littlebit
    result = littlebit.fingerprint_directory(directory)
    return {"weight_tree_sha256": result["tree_sha256"], "fingerprint_file_count": result["file_count"],
            "fingerprint_bytes": result["total_bytes"], "fingerprint_source": source}


def _validate_revision(value: str | None, label: str) -> str | None:
    if value is not None and not re.fullmatch(r"[0-9a-fA-F]{40}", value):
        raise ValueError(f"{label} must be an immutable 40-character Hugging Face commit SHA")
    return value.lower() if value else None


def _display_model_id(model_id: str) -> str:
    path = Path(model_id).expanduser()
    return path.name if path.is_dir() else str(model_id)


def main(argv=None):
    parser = argparse.ArgumentParser()
    for key in ("model_a", "model_b", "texts", "out"):
        parser.add_argument("--" + key.replace("_", "-"), required=True)
    parser.add_argument("--layer-a", type=int, required=True)
    parser.add_argument("--layer-b", type=int, required=True)
    parser.add_argument("--alpha", type=float, default=10.0)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--storage-dtype", choices=("float32", "float64"), default="float64",
                        help="float32 halves the saved matrix size; float64 is the compatibility default")
    parser.add_argument("--model-a-revision", help="immutable model revision (for example a Hub commit SHA)")
    parser.add_argument("--model-b-revision", help="immutable model revision (for example a Hub commit SHA)")
    parser.add_argument("--model-a-fingerprint-dir", help="local snapshot directory for exact model-tree SHA-256")
    parser.add_argument("--model-b-fingerprint-dir", help="local snapshot directory for exact model-tree SHA-256")
    parser.add_argument("--device", default="auto")
    args = parser.parse_args(argv)
    try:
        args.model_a_revision = _validate_revision(args.model_a_revision, "--model-a-revision")
        args.model_b_revision = _validate_revision(args.model_b_revision, "--model-b-revision")
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc

    text_path = Path(args.texts)
    raw_texts = text_path.read_bytes()
    texts = [line.strip() for line in raw_texts.decode("utf-8").splitlines() if line.strip()]
    if len(texts) < 20:
        raise SystemExit("give at least 20 texts (a few hundred for a usable map)")
    A, info_a = pooled(args.model_a, args.layer_a, texts, args.device)
    B, info_b = pooled(args.model_b, args.layer_b, texts, args.device)
    if not 0 <= args.layer_a < int(info_a["n_layers"]):
        raise SystemExit(f"layer A {args.layer_a} is outside 0..{int(info_a['n_layers']) - 1}")
    if not 0 <= args.layer_b < int(info_b["n_layers"]):
        raise SystemExit(f"layer B {args.layer_b} is outside 0..{int(info_b['n_layers']) - 1}")
    if A.shape[1] != int(info_a["d_model"]) or B.shape[1] != int(info_b["d_model"]):
        raise SystemExit("captured residual widths do not match the loaded model descriptions")

    W, mu_a, mu_b, r2 = fit(A, B, args.alpha, args.seed)
    split_order = np.random.default_rng(args.seed).permutation(len(texts))
    held_out_indices = split_order[: max(1, len(texts) // 5)]
    train_indices = split_order[max(1, len(texts) // 5):]
    n_test = len(held_out_indices)
    n_train = len(train_indices)
    source = {
        "model_id": _display_model_id(args.model_a), "revision": args.model_a_revision,
        "architecture": info_a["architecture"], "layer": args.layer_a,
        "n_layers": int(info_a["n_layers"]), "hidden_width": int(A.shape[1]),
        **_model_fingerprint(info_a, args.model_a_fingerprint_dir),
    }
    target = {
        "model_id": _display_model_id(args.model_b), "revision": args.model_b_revision,
        "architecture": info_b["architecture"], "layer": args.layer_b,
        "n_layers": int(info_b["n_layers"]), "hidden_width": int(B.shape[1]),
        **_model_fingerprint(info_b, args.model_b_fingerprint_dir),
    }
    metadata = {
        "schema": "omnicortex-concept-translation/1",
        "method": "ridge",
        "storage_dtype": args.storage_dtype,
        "source": source,
        "target": target,
        "calibration": {
            "dataset_sha256": hashlib.sha256(raw_texts).hexdigest(),
            "train_texts_sha256": _text_subset_sha256(texts, train_indices),
            "held_out_texts_sha256": _text_subset_sha256(texts, held_out_indices),
            "split_encoding": "canonical-json-array-of-trimmed-nonempty-lines-v1",
            "text_count": len(texts), "train_count": n_train, "held_out_count": n_test,
            "pooling": {"method": "mean_resid_post", "max_tokens_per_text": 512},
        },
        "validation": {"metric": "held_out_r2", "score": r2, "alpha": args.alpha, "seed": args.seed},
    }
    storage_dtype = np.float32 if args.storage_dtype == "float32" else np.float64
    np.savez(args.out, W=W.astype(storage_dtype), mu_a=mu_a.astype(storage_dtype),
             mu_b=mu_b.astype(storage_dtype), meta=json.dumps(metadata, sort_keys=True))
    print(json.dumps({
        "r2_held_out": round(r2, 4), "d_a": A.shape[1], "d_b": B.shape[1],
        "out": args.out, "storage_dtype": args.storage_dtype,
        "source_weight_tree_sha256": source["weight_tree_sha256"],
        "target_weight_tree_sha256": target["weight_tree_sha256"],
        "shareable": bool(source["weight_tree_sha256"] and target["weight_tree_sha256"]),
        "verdict": "usable" if r2 >= 0.3 else "weak: more texts, closer layers, or a lower alpha",
        "next_step": "python scripts/concept_bridge_pack.py pack --bridge " + args.out +
                     " --id my-bridge --out my-bridge.ocbridge" if source["weight_tree_sha256"] and
                     target["weight_tree_sha256"] else
                     "supply both --model-*-fingerprint-dir values to create a shareable artifact",
    }))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
