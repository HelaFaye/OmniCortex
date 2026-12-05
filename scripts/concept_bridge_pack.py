#!/usr/bin/env python3
"""Package and install provenance-checked Concept Translation bridges.

An .ocbridge is a ZIP container with a manifest and the original fitted NPZ.
It is deliberately separate from small Feature packs: dense W matrices can be
hundreds of MiB and must be distributed as release assets, not Git blobs.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
import os
import re
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = "omnicortex-concept-bridge/1"
FIT_SCHEMA = "omnicortex-concept-translation/1"
MAX_BYTES = 768 * 2**20
_ID = re.compile(r"^[a-z0-9][a-z0-9._-]{1,63}$")
_SHA256 = re.compile(r"^[0-9a-f]{64}$")


class BridgePackError(ValueError):
    """Invalid, incompatible, or unsafe Concept Translation artifact."""


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _json_bytes(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def _validate_fit_metadata(meta: dict, shapes: tuple[tuple[int, ...], ...]) -> dict:
    if not isinstance(meta, dict) or meta.get("schema") != FIT_SCHEMA:
        raise BridgePackError(f"bridge NPZ must contain {FIT_SCHEMA!r} metadata")
    if len(shapes) != 3:
        raise BridgePackError("bridge arrays are incomplete")
    W_shape, mu_a_shape, mu_b_shape = shapes
    if len(W_shape) != 2 or len(mu_a_shape) != 1 or len(mu_b_shape) != 1:
        raise BridgePackError("W must be rank 2 and centering vectors must be rank 1")
    d_b, d_a = W_shape
    if mu_a_shape != (d_a,) or mu_b_shape != (d_b,):
        raise BridgePackError("W and centering-vector dimensions do not agree")

    for key, width in (("source", d_a), ("target", d_b)):
        model = meta.get(key)
        if not isinstance(model, dict):
            raise BridgePackError(f"missing {key} model identity")
        if not isinstance(model.get("model_id"), str) or not model["model_id"].strip():
            raise BridgePackError(f"{key}.model_id is required")
        if not isinstance(model.get("architecture"), str) or not model["architecture"].strip():
            raise BridgePackError(f"{key}.architecture is required")
        if not _SHA256.fullmatch(str(model.get("weight_tree_sha256") or "")):
            raise BridgePackError(f"{key}.weight_tree_sha256 must be a full SHA-256 model-tree fingerprint")
        for field in ("layer", "n_layers", "hidden_width"):
            value = model.get(field)
            if isinstance(value, bool) or not isinstance(value, int):
                raise BridgePackError(f"{key}.{field} must be an integer")
        if model["n_layers"] < 1 or not 0 <= model["layer"] < model["n_layers"]:
            raise BridgePackError(f"{key} layer must be within the declared layer count")
        if model["hidden_width"] != width:
            raise BridgePackError(f"{key}.hidden_width does not match the bridge matrix")
        if model.get("revision") is not None and (
                not isinstance(model["revision"], str) or
                not re.fullmatch(r"[0-9a-fA-F]{40}", model["revision"])):
            raise BridgePackError(f"{key}.revision must be an immutable 40-character commit SHA or null")
        count = model.get("fingerprint_file_count")
        total = model.get("fingerprint_bytes")
        if isinstance(count, bool) or not isinstance(count, int) or count < 1:
            raise BridgePackError(f"{key}.fingerprint_file_count must be a positive integer")
        if isinstance(total, bool) or not isinstance(total, int) or total < 1:
            raise BridgePackError(f"{key}.fingerprint_bytes must be a positive integer")
        if model.get("fingerprint_source") not in ("operator-supplied", "resolved-local-path"):
            raise BridgePackError(f"{key}.fingerprint_source is missing or unsupported")

    calibration = meta.get("calibration")
    if not isinstance(calibration, dict) or not _SHA256.fullmatch(str(calibration.get("dataset_sha256") or "")):
        raise BridgePackError("calibration.dataset_sha256 must be a full SHA-256 of the exact input file")
    for field in ("text_count", "train_count", "held_out_count"):
        value = calibration.get(field)
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            raise BridgePackError(f"calibration.{field} must be a positive integer")
    if calibration["text_count"] < 20 or calibration["train_count"] + calibration["held_out_count"] != calibration["text_count"]:
        raise BridgePackError("calibration sample counts are inconsistent")
    for field in ("train_texts_sha256", "held_out_texts_sha256"):
        if not _SHA256.fullmatch(str(calibration.get(field) or "")):
            raise BridgePackError(f"calibration.{field} must be a full SHA-256")
    if calibration.get("split_encoding") != "canonical-json-array-of-trimmed-nonempty-lines-v1":
        raise BridgePackError("calibration.split_encoding is missing or unsupported")
    pooling = calibration.get("pooling")
    if not isinstance(pooling, dict) or pooling.get("method") != "mean_resid_post" or pooling.get("max_tokens_per_text") != 512:
        raise BridgePackError("calibration.pooling must record the current mean-resid_post/512-token procedure")

    validation = meta.get("validation")
    if not isinstance(validation, dict) or validation.get("metric") != "held_out_r2":
        raise BridgePackError("validation.metric must be 'held_out_r2'")
    score = validation.get("score")
    alpha = validation.get("alpha")
    seed = validation.get("seed")
    if isinstance(score, bool) or not isinstance(score, (int, float)) or not math.isfinite(float(score)):
        raise BridgePackError("validation.score must be finite")
    if isinstance(alpha, bool) or not isinstance(alpha, (int, float)) or not math.isfinite(float(alpha)) or alpha <= 0:
        raise BridgePackError("validation.alpha must be finite and greater than zero")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise BridgePackError("validation.seed must be an integer")
    if meta.get("method") != "ridge":
        raise BridgePackError("only the recorded ridge bridge method is supported")
    if meta.get("storage_dtype") not in ("float32", "float64"):
        raise BridgePackError("storage_dtype must be float32 or float64")
    return meta


def _inspect_npz(data: bytes) -> tuple[dict, dict]:
    if not isinstance(data, bytes) or not data or len(data) > MAX_BYTES:
        raise BridgePackError("bridge.npz is empty or exceeds the 768 MiB artifact limit")
    required_members = {"W.npy", "mu_a.npy", "mu_b.npy", "meta.npy"}
    try:
        # NPZ is itself a ZIP. Bound its expanded size and member count before
        # NumPy sees it, so a tiny nested ZIP cannot expand without limit.
        with zipfile.ZipFile(io.BytesIO(data)) as nested:
            infos = nested.infolist()
            names = [item.filename for item in infos]
            if len(infos) != 4 or len(names) != len(set(names)) or set(names) != required_members:
                raise BridgePackError("bridge.npz must contain exactly W.npy, mu_a.npy, mu_b.npy and meta.npy")
            if any(item.is_dir() or item.flag_bits & 1 for item in infos):
                raise BridgePackError("directories and encrypted NPZ members are not allowed")
            if sum(item.file_size for item in infos) > MAX_BYTES:
                raise BridgePackError("expanded bridge.npz exceeds the 768 MiB limit")
            meta_info = next(item for item in infos if item.filename == "meta.npy")
            if meta_info.file_size > 1024 * 1024:
                raise BridgePackError("bridge metadata exceeds 1 MiB")
        import numpy as np
        with np.load(io.BytesIO(data), allow_pickle=False) as archive:
            arrays = [np.asarray(archive[name]) for name in ("W", "mu_a", "mu_b")]
            if any(x.dtype.kind != "f" or x.dtype.itemsize > 8 for x in arrays):
                raise BridgePackError("bridge arrays must use float16, float32 or float64")
            for array in arrays:
                if array.size == 0:
                    raise BridgePackError("bridge arrays cannot be empty")
                flat = array.reshape(-1)
                for offset in range(0, flat.size, 1_000_000):
                    if not np.isfinite(flat[offset:offset + 1_000_000]).all():
                        raise BridgePackError("bridge arrays must contain only finite values")
            raw_meta = np.asarray(archive["meta"])
            if raw_meta.shape != () or raw_meta.dtype.kind not in ("U", "S"):
                raise BridgePackError("bridge meta must be a scalar JSON string (object arrays are refused)")
            try:
                meta = json.loads(str(raw_meta.item()))
            except (TypeError, json.JSONDecodeError) as exc:
                raise BridgePackError(f"invalid bridge metadata JSON: {exc}") from exc
            shapes = tuple(tuple(int(d) for d in x.shape) for x in arrays)
            details = {
                name: {"shape": list(array.shape), "dtype": str(array.dtype)}
                for name, array in zip(("W", "mu_a", "mu_b"), arrays)
            }
            if {item["dtype"] for item in details.values()} != {meta.get("storage_dtype")}:
                raise BridgePackError("array dtypes do not match metadata.storage_dtype")
    except BridgePackError:
        raise
    except (zipfile.BadZipFile, OSError, ValueError, TypeError, MemoryError) as exc:
        raise BridgePackError(f"cannot safely read bridge.npz: {type(exc).__name__}: {exc}") from exc
    return _validate_fit_metadata(meta, shapes), details


def build(npz_data: bytes, artifact_id: str, title: str = "", description: str = "") -> bytes:
    if not _ID.fullmatch(str(artifact_id or "")):
        raise BridgePackError("id: use 2–64 lower-case letters, digits, dots, underscores or hyphens")
    meta, arrays = _inspect_npz(npz_data)
    manifest = {
        "schema": SCHEMA,
        "id": artifact_id,
        "title": str(title or artifact_id)[:120],
        "description": str(description or "")[:2000],
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "bridge": meta,
        "arrays": arrays,
        "files": [{"path": "bridge.npz", "sha256": sha256(npz_data), "bytes": len(npz_data)}],
    }
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_STORED) as archive:
        archive.writestr("manifest.json", json.dumps(manifest, indent=1, sort_keys=True))
        archive.writestr("bridge.npz", npz_data)
    result = buf.getvalue()
    if len(result) > MAX_BYTES:
        raise BridgePackError("the .ocbridge artifact exceeds the 768 MiB limit")
    return result


def read(data: bytes) -> tuple[dict, bytes]:
    if not isinstance(data, bytes) or not data or len(data) > MAX_BYTES:
        raise BridgePackError("artifact is empty or exceeds the 768 MiB limit")
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            infos = archive.infolist()
            names = [item.filename for item in infos]
            if len(names) != 2 or len(names) != len(set(names)) or set(names) != {"manifest.json", "bridge.npz"}:
                raise BridgePackError("an .ocbridge must contain only manifest.json and bridge.npz")
            if any(item.is_dir() or item.flag_bits & 1 for item in infos):
                raise BridgePackError("directories and encrypted ZIP members are not allowed")
            if sum(item.file_size for item in infos) > MAX_BYTES:
                raise BridgePackError("uncompressed artifact content exceeds the 768 MiB limit")
            manifest_info = next(item for item in infos if item.filename == "manifest.json")
            if manifest_info.file_size > 256 * 1024:
                raise BridgePackError("artifact manifest exceeds 256 KiB")
            manifest = json.loads(archive.read("manifest.json"))
            npz_data = archive.read("bridge.npz")
    except BridgePackError:
        raise
    except (zipfile.BadZipFile, KeyError, json.JSONDecodeError, UnicodeDecodeError, OSError) as exc:
        raise BridgePackError(f"invalid .ocbridge ZIP: {exc}") from exc

    if not isinstance(manifest, dict) or manifest.get("schema") != SCHEMA or not _ID.fullmatch(str(manifest.get("id") or "")):
        raise BridgePackError("unsupported .ocbridge manifest")
    files = manifest.get("files")
    if not isinstance(files, list) or len(files) != 1 or not isinstance(files[0], dict):
        raise BridgePackError("manifest must describe exactly one bridge.npz file")
    entry = files[0]
    if entry.get("path") != "bridge.npz" or entry.get("bytes") != len(npz_data) or entry.get("sha256") != sha256(npz_data):
        raise BridgePackError("bridge.npz size or SHA-256 does not match the manifest")
    fit_meta, arrays = _inspect_npz(npz_data)
    if _json_bytes(fit_meta) != _json_bytes(manifest.get("bridge")):
        raise BridgePackError("manifest bridge provenance differs from the metadata inside bridge.npz")
    if _json_bytes(arrays) != _json_bytes(manifest.get("arrays")):
        raise BridgePackError("manifest array dimensions or dtypes differ from bridge.npz")
    return manifest, npz_data


def _fingerprint_directory(path: str | os.PathLike[str], expected_model: dict | None = None) -> str:
    """Verify Hugging Face config identity/dimensions, then hash the complete checkpoint tree."""
    root = Path(path).expanduser().resolve()
    config_path = root / "config.json"
    if not root.is_dir() or not config_path.is_file():
        raise BridgePackError(f"not a Hugging Face model snapshot (missing config.json): {path!s}")
    if config_path.stat().st_size > 2 * 1024 * 1024:
        raise BridgePackError(f"model config is unexpectedly large: {config_path}")
    if not any(root.glob("*.safetensors")) and not any(root.glob("pytorch_model*.bin")):
        raise BridgePackError(f"model snapshot has no safetensors or PyTorch weight files: {path!s}")
    try:
        config = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise BridgePackError(f"cannot read model config {config_path}: {exc}") from exc
    if not isinstance(config, dict):
        raise BridgePackError("model config must be a JSON object")
    text_config = config.get("text_config")
    if isinstance(text_config, dict):
        config = text_config
    architecture = config.get("model_type")
    width = next((config.get(key) for key in ("hidden_size", "n_embd", "d_model")
                  if config.get(key) is not None), None)
    layers = next((config.get(key) for key in ("num_hidden_layers", "n_layer", "num_layers", "n_layers")
                  if config.get(key) is not None), None)
    if expected_model is not None:
        if not isinstance(architecture, str) or architecture != expected_model.get("architecture"):
            raise BridgePackError(f"model architecture mismatch: expected {expected_model.get('architecture')!r}, got {architecture!r}")
        try:
            width, layers = int(width), int(layers)
        except (TypeError, ValueError):
            raise BridgePackError("model config does not expose a recognised hidden width and layer count")
        if width != expected_model.get("hidden_width"):
            raise BridgePackError(f"model config hidden width mismatch: expected {expected_model.get('hidden_width')}, got {width}")
        if layers != expected_model.get("n_layers"):
            raise BridgePackError(f"model config layer count mismatch: expected {expected_model.get('n_layers')}, got {layers}")
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    try:
        from littlebit import fingerprint_directory
        return str(fingerprint_directory(root)["tree_sha256"])
    except Exception as exc:
        raise BridgePackError(f"cannot fingerprint model snapshot {path!s}: {exc}") from exc


def install(data: bytes, source_model_dir: str | os.PathLike[str], target_model_dir: str | os.PathLike[str],
            root: Path | None = None) -> dict:
    manifest, npz_data = read(data)
    bridge = manifest["bridge"]
    for label, path in (("source", source_model_dir), ("target", target_model_dir)):
        got = _fingerprint_directory(path, bridge[label])
        expected = bridge[label]["weight_tree_sha256"]
        if got != expected:
            raise BridgePackError(f"{label} model checkpoint fingerprint mismatch: expected {expected}, got {got}")
    base = root or (Path(os.environ.get("OC_HOME") or Path.home() / ".omnicortex") / "features" / "bridges")
    dest = base / manifest["id"]
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "bridge.npz").write_bytes(npz_data)
    (dest / "manifest.json").write_text(json.dumps(manifest, indent=1, sort_keys=True), encoding="utf-8")
    return {"id": manifest["id"], "dir": str(dest), "bridge": str(dest / "bridge.npz"),
            "verified_source_sha256": bridge["source"]["weight_tree_sha256"],
            "verified_target_sha256": bridge["target"]["weight_tree_sha256"]}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    pack = sub.add_parser("pack", help="wrap a fitted bridge NPZ in a provenance manifest")
    pack.add_argument("--bridge", required=True, help="fitted Concept Translation .npz")
    pack.add_argument("--id", required=True)
    pack.add_argument("--title", default="")
    pack.add_argument("--description", default="")
    pack.add_argument("--out", required=True, help="output .ocbridge file")
    inspect = sub.add_parser("inspect", help="validate and print the artifact manifest")
    inspect.add_argument("artifact")
    install_cmd = sub.add_parser("install", help="verify both exact model snapshots and install the bridge")
    install_cmd.add_argument("artifact")
    install_cmd.add_argument("--source-model-dir", required=True)
    install_cmd.add_argument("--target-model-dir", required=True)
    install_cmd.add_argument("--root")
    args = parser.parse_args(argv)
    try:
        if args.cmd == "pack":
            data = build(Path(args.bridge).read_bytes(), args.id, args.title, args.description)
            Path(args.out).write_bytes(data)
            print(json.dumps({"out": args.out, "bytes": len(data), "sha256": sha256(data)}, indent=1))
        elif args.cmd == "inspect":
            manifest, _ = read(Path(args.artifact).read_bytes())
            print(json.dumps(manifest, indent=1))
        else:
            result = install(Path(args.artifact).read_bytes(), args.source_model_dir, args.target_model_dir,
                             Path(args.root) if args.root else None)
            print(json.dumps(result, indent=1))
    except (BridgePackError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
