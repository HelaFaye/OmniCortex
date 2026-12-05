"""Round-trip, provenance, compatibility and community-board tests for Concept Translation bridges."""
import io
import json
import sys
import zipfile
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))
pytest.importorskip("cryptography")

import concept_bridge_pack as cb  # noqa: E402
import github_board as gb  # noqa: E402
import littlebit  # noqa: E402


def _snapshot(root: Path, name: str) -> Path:
    path = root / name
    path.mkdir(parents=True)
    (path / "config.json").write_text(json.dumps({"model_type": "tiny", "hidden_size": 4}))
    (path / "model.safetensors").write_bytes((name + "-weights").encode())
    return path


def _metadata(source: Path, target: Path, width_a: int, width_b: int) -> dict:
    def model(path: Path, layer: int, width: int) -> dict:
        return {
            "model_id": path.name,
            "revision": "a" * 40,
            "architecture": "tiny",
            "layer": layer,
            "n_layers": 2,
            "hidden_width": width,
            "weight_tree_sha256": littlebit.fingerprint_directory(path)["tree_sha256"],
            "fingerprint_file_count": 2,
            "fingerprint_bytes": sum(p.stat().st_size for p in path.iterdir()),
            "fingerprint_source": "operator-supplied",
        }

    return {
        "schema": cb.FIT_SCHEMA,
        "method": "ridge",
        "source": model(source, 0, width_a),
        "target": model(target, 1, width_b),
        "calibration": {
            "dataset_sha256": "b" * 64,
            "text_count": 20,
            "train_count": 16,
            "held_out_count": 4,
        },
        "validation": {"metric": "held_out_r2", "score": 0.82, "alpha": 10.0, "seed": 7},
    }


def _fit_npz(source: Path, target: Path, width_a: int = 3, width_b: int = 4) -> bytes:
    rng = np.random.default_rng(17)
    metadata = _metadata(source, target, width_a, width_b)
    buffer = io.BytesIO()
    np.savez(
        buffer,
        W=rng.normal(size=(width_b, width_a)).astype(np.float64),
        mu_a=np.zeros(width_a, dtype=np.float64),
        mu_b=np.zeros(width_b, dtype=np.float64),
        meta=np.asarray(json.dumps(metadata, sort_keys=True)),
    )
    return buffer.getvalue()


def _artifact(tmp_path: Path, width_a: int = 3, width_b: int = 4) -> tuple[bytes, Path, Path]:
    source = _snapshot(tmp_path, "source")
    target = _snapshot(tmp_path, "target")
    return cb.build(_fit_npz(source, target, width_a, width_b), "tiny-bridge", "Tiny bridge"), source, target


def test_bridge_artifact_round_trip_and_exact_pair_install(tmp_path):
    artifact, source, target = _artifact(tmp_path)
    manifest, npz_data = cb.read(artifact)
    assert manifest["schema"] == cb.SCHEMA
    assert manifest["bridge"]["source"]["layer"] == 0
    assert manifest["bridge"]["target"]["layer"] == 1
    assert manifest["bridge"]["calibration"]["dataset_sha256"] == "b" * 64
    assert manifest["bridge"]["validation"]["score"] == pytest.approx(0.82)
    with np.load(io.BytesIO(npz_data), allow_pickle=False) as fitted:
        assert fitted["W"].shape == (4, 3)
        assert json.loads(str(fitted["meta"]))["source"]["weight_tree_sha256"] == manifest["bridge"]["source"]["weight_tree_sha256"]

    installed = cb.install(artifact, source, target, tmp_path / "installed")
    assert Path(installed["bridge"]).is_file()
    assert Path(installed["dir"], "manifest.json").is_file()
    assert installed["verified_source_sha256"] == manifest["bridge"]["source"]["weight_tree_sha256"]

    (target / "model.safetensors").write_bytes(b"changed checkpoint")
    with pytest.raises(cb.BridgePackError, match="fingerprint mismatch"):
        cb.install(artifact, source, target, tmp_path / "rejected")


def test_pack_rejects_unfingerprinted_or_dimensionally_inconsistent_fit(tmp_path):
    source = _snapshot(tmp_path, "source")
    target = _snapshot(tmp_path, "target")
    metadata = _metadata(source, target, 3, 4)
    metadata["target"]["weight_tree_sha256"] = None
    buffer = io.BytesIO()
    np.savez(buffer, W=np.zeros((4, 3)), mu_a=np.zeros(3), mu_b=np.zeros(4),
             meta=np.asarray(json.dumps(metadata)))
    with pytest.raises(cb.BridgePackError, match="weight_tree_sha256"):
        cb.build(buffer.getvalue(), "missing-fingerprint")

    metadata = _metadata(source, target, 3, 4)
    metadata["source"]["hidden_width"] = 99
    buffer = io.BytesIO()
    np.savez(buffer, W=np.zeros((4, 3)), mu_a=np.zeros(3), mu_b=np.zeros(4),
             meta=np.asarray(json.dumps(metadata)))
    with pytest.raises(cb.BridgePackError, match="hidden_width"):
        cb.build(buffer.getvalue(), "bad-dimensions")


def test_read_rejects_nonfinite_and_object_arrays(tmp_path):
    source = _snapshot(tmp_path, "source")
    target = _snapshot(tmp_path, "target")
    metadata = _metadata(source, target, 3, 4)
    buffer = io.BytesIO()
    W = np.zeros((4, 3))
    W[0, 0] = np.nan
    np.savez(buffer, W=W, mu_a=np.zeros(3), mu_b=np.zeros(4),
             meta=np.asarray(json.dumps(metadata)))
    with pytest.raises(cb.BridgePackError, match="finite"):
        cb.build(buffer.getvalue(), "nan-bridge")

    buffer = io.BytesIO()
    np.savez(buffer, W=np.zeros((4, 3)), mu_a=np.zeros(3), mu_b=np.zeros(4),
             meta=np.asarray({"unsafe": True}, dtype=object))
    with pytest.raises(cb.BridgePackError):
        cb.build(buffer.getvalue(), "object-meta")


def test_read_rejects_modified_or_unsafe_containers(tmp_path):
    artifact, _, _ = _artifact(tmp_path)
    manifest, npz_data = cb.read(artifact)
    altered = bytearray(npz_data)
    altered[-1] ^= 1
    bad = io.BytesIO()
    with zipfile.ZipFile(bad, "w", compression=zipfile.ZIP_STORED) as archive:
        archive.writestr("manifest.json", json.dumps(manifest))
        archive.writestr("bridge.npz", altered)
    with pytest.raises(cb.BridgePackError, match="SHA-256"):
        cb.read(bad.getvalue())

    unsafe = io.BytesIO()
    with zipfile.ZipFile(unsafe, "w") as archive:
        archive.writestr("manifest.json", "{}")
        archive.writestr("../bridge.npz", b"not a bridge")
    with pytest.raises(cb.BridgePackError, match="only manifest"):
        cb.read(unsafe.getvalue())


def test_github_board_inline_bridge_review_and_index(tmp_path, monkeypatch):
    artifact, _, _ = _artifact(tmp_path)
    board_info = gb.init(tmp_path / "board-inline", "example/omnicortex")
    board = Path(board_info["board"])
    captured = {}

    def open_issue(repo, title, body, token):
        captured.update(repo=repo, title=title, body=body, token=token)
        return {"status": "submitted", "number": 41}

    monkeypatch.setattr(gb, "_open", open_issue)
    result = gb.submit_bridge("example/community", artifact, "token")
    assert result["number"] == 41
    assert gb.MARK_BRIDGE in captured["body"]
    accepted = gb.accept_bridge(board, 41, captured["body"])
    assert accepted["status"] == "verified", accepted
    assert Path(board, accepted["path"]).is_file()
    assert list((board / "features" / "bridges" / "pending").glob("*.ocbridge"))
    index = json.loads((board / "board.json").read_text())
    assert index["concept_bridges"]["pending"][0]["artifact_sha256"] == cb.sha256(artifact)


def test_large_github_bridge_uses_release_asset_url_and_commits_metadata_only(tmp_path, monkeypatch):
    artifact, _, _ = _artifact(tmp_path, width_a=80, width_b=64)
    assert len(artifact) > gb.BRIDGE_INLINE_MAX
    asset_url = "https://github.com/example/bridges/releases/download/v1.0/large.ocbridge"
    monkeypatch.setattr(gb, "download_release_asset", lambda url: artifact)
    board_info = gb.init(tmp_path / "board-external", "example/omnicortex")
    board = Path(board_info["board"])
    captured = {}

    def open_issue(repo, title, body, token):
        captured["body"] = body
        return {"status": "submitted", "number": 42}

    monkeypatch.setattr(gb, "_open", open_issue)
    result = gb.submit_bridge("example/community", artifact, "token", asset_url)
    assert result["number"] == 42
    doc = gb.parse_plain(captured["body"], gb.MARK_BRIDGE)
    assert doc["artifact_url"] == asset_url and "artifact_b64" not in doc
    accepted = gb.accept_bridge(board, 42, captured["body"])
    assert accepted["status"] == "verified", accepted
    pending = board / "features" / "bridges" / "pending"
    assert not list(pending.glob("*.ocbridge"))  # never commit the large release asset into the board git tree
    record = json.loads(Path(board, accepted["path"]).read_text())
    assert record["artifact_url"] == asset_url
    assert record["artifact_sha256"] == cb.sha256(artifact)


def test_release_asset_url_rejects_non_github_and_path_traversal():
    for url in (
        "http://github.com/example/bridges/releases/download/v1/map.ocbridge",
        "https://evil.example/example/bridges/releases/download/v1/map.ocbridge",
        "https://github.com/example/bridges/releases/download/v1/../map.ocbridge",
        "https://github.com/example/bridges/releases/download/v1/map.ocbridge?token=secret",
        "https://github.com/example/bridges/releases/download/v1/map.zip",
    ):
        with pytest.raises(ValueError):
            gb._validate_release_asset_url(url)
