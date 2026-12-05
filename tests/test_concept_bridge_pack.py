"""Round-trip, provenance, compatibility and community-board tests for Concept Translation bridges."""
import io
import json
import sys
import zipfile
import hashlib
import importlib.util
import subprocess
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
VIZ = ROOT / "viz"
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(VIZ))
pytest.importorskip("cryptography")

import concept_bridge_pack as cb  # noqa: E402
import github_board as gb  # noqa: E402
import littlebit  # noqa: E402
import plugins as plugin_runtime  # noqa: E402

PLUGIN_DIR = ROOT / "plugins" / "concept-translation"


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


concept_fit = _load_module("oc_concept_translation_fit", PLUGIN_DIR / "bridge.py")
concept_translate = _load_module("oc_concept_translation_translate", PLUGIN_DIR / "translate.py")


def _snapshot(root: Path, name: str, hidden_width: int = 4) -> Path:
    path = root / name
    path.mkdir(parents=True)
    (path / "config.json").write_text(json.dumps({
        "model_type": "tiny", "hidden_size": hidden_width, "num_hidden_layers": 2
    }))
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
            "train_texts_sha256": "c" * 64,
            "held_out_texts_sha256": "d" * 64,
            "split_encoding": "canonical-json-array-of-trimmed-nonempty-lines-v1",
            "text_count": 20,
            "train_count": 16,
            "held_out_count": 4,
            "pooling": {"method": "mean_resid_post", "max_tokens_per_text": 512},
        },
        "storage_dtype": "float64",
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
    source = _snapshot(tmp_path, "source", width_a)
    target = _snapshot(tmp_path, "target", width_b)
    return cb.build(_fit_npz(source, target, width_a, width_b), "tiny-bridge", "Tiny bridge"), source, target



def test_fit_records_provenance_and_float32_translation_round_trip(tmp_path, monkeypatch):
    source = _snapshot(tmp_path, "fit-source", 5)
    target = _snapshot(tmp_path, "fit-target", 3)
    raw_texts = ("calibration passage %02d\n" % i for i in range(20))
    raw = "".join(raw_texts).encode("utf-8")
    texts_path = tmp_path / "calibration.txt"
    texts_path.write_bytes(raw)

    rng = np.random.default_rng(23)
    A = rng.normal(size=(20, 5)).astype(np.float32)
    B = (A @ rng.normal(size=(5, 3)) + 0.01 * rng.normal(size=(20, 3))).astype(np.float32)

    def fake_pooled(model_id, layer, texts, device):
        values = A if model_id == "source-model" else B
        return values, {
            "requested_name": model_id, "resolved_name": model_id,
            "n_layers": 2, "d_model": values.shape[1], "architecture": "tiny",
        }

    monkeypatch.setattr(concept_fit, "pooled", fake_pooled)
    fit_path = tmp_path / "fitted.npz"
    result = concept_fit.main([
        "--model-a", "source-model", "--layer-a", "0",
        "--model-b", "target-model", "--layer-b", "1",
        "--texts", str(texts_path), "--alpha", "0.01", "--seed", "11",
        "--model-a-fingerprint-dir", str(source),
        "--model-b-fingerprint-dir", str(target),
        "--storage-dtype", "float32", "--out", str(fit_path),
    ])
    assert result == 0

    with np.load(fit_path, allow_pickle=False) as fitted:
        assert {fitted[key].dtype for key in ("W", "mu_a", "mu_b")} == {np.dtype("float32")}
        metadata = json.loads(str(fitted["meta"]))
    assert metadata["schema"] == cb.FIT_SCHEMA
    assert metadata["storage_dtype"] == "float32"
    assert metadata["calibration"]["dataset_sha256"] == hashlib.sha256(raw).hexdigest()
    split_order = np.random.default_rng(11).permutation(20)
    train_indices = split_order[4:]
    held_out_indices = split_order[:4]
    assert metadata["calibration"]["train_texts_sha256"] == concept_fit._text_subset_sha256(
        [line.strip() for line in raw.decode().splitlines() if line.strip()], train_indices
    )
    assert metadata["calibration"]["held_out_texts_sha256"] == concept_fit._text_subset_sha256(
        [line.strip() for line in raw.decode().splitlines() if line.strip()], held_out_indices
    )
    assert metadata["calibration"]["split_encoding"] == "canonical-json-array-of-trimmed-nonempty-lines-v1"
    assert metadata["calibration"]["text_count"] == 20
    assert metadata["calibration"]["train_count"] == 16
    assert metadata["calibration"]["held_out_count"] == 4
    assert metadata["calibration"]["pooling"] == {"method": "mean_resid_post", "max_tokens_per_text": 512}
    assert metadata["source"]["weight_tree_sha256"] == littlebit.fingerprint_directory(source)["tree_sha256"]
    assert metadata["target"]["weight_tree_sha256"] == littlebit.fingerprint_directory(target)["tree_sha256"]

    vector_path = tmp_path / "source-direction.npy"
    np.save(vector_path, np.ones(5, dtype=np.float32), allow_pickle=False)
    output_path = tmp_path / "target-direction.npy"
    assert concept_translate.main([
        "--bridge", str(fit_path), "--vector", str(vector_path), "--out", str(output_path)
    ]) == 0
    translated = np.load(output_path, allow_pickle=False)
    assert translated.shape == (3,)
    assert np.linalg.norm(translated) == pytest.approx(1.0, abs=1e-6)



def test_fitter_checks_snapshot_config_and_requires_immutable_revisions(tmp_path):
    snapshot = _snapshot(tmp_path, "wrong-loaded-model", 4)
    with pytest.raises(ValueError, match="does not match loaded model"):
        concept_fit._model_fingerprint(
            {"architecture": "tiny", "d_model": 8, "n_layers": 2}, str(snapshot)
        )
    with pytest.raises(ValueError, match="immutable 40-character"):
        concept_fit._validate_revision("main", "--model-a-revision")
    assert concept_fit._validate_revision("A" * 40, "--model-a-revision") == "a" * 40


def test_read_rejects_non_utf8_manifest_as_controlled_artifact_error():
    invalid = io.BytesIO()
    with zipfile.ZipFile(invalid, "w", compression=zipfile.ZIP_STORED) as archive:
        archive.writestr("manifest.json", b"\xff")
        archive.writestr("bridge.npz", b"not reached")
    with pytest.raises(cb.BridgePackError, match="invalid .ocbridge ZIP"):
        cb.read(invalid.getvalue())



def test_studio_registers_and_runs_bridge_package_and_install_jobs(tmp_path):
    manager = plugin_runtime.Plugins(
        [ROOT / "plugins"], tmp_path / "plugin-state.json",
        bundled=[ROOT / "plugins"],
    )
    specs = manager.job_specs()
    package = specs["plugin:concept-translation:package-bridge"]
    install = specs["plugin:concept-translation:install-bridge"]
    assert package["group"] == "Plugins: concept-translation"
    assert Path(package["argv"][0]).name == "package_bridge.py"
    assert Path(install["argv"][0]).name == "install_bridge.py"
    assert [field["name"] for field in package["fields"]] == [
        "bridge", "id", "title", "description", "out"
    ]
    assert [field["name"] for field in install["fields"]] == [
        "artifact", "source_model_dir", "target_model_dir", "root"
    ]

    fitted = tmp_path / "fitted.npz"
    source, target = _snapshot(tmp_path, "studio-source", 3), _snapshot(tmp_path, "studio-target", 4)
    fitted.write_bytes(_fit_npz(source, target))
    artifact = tmp_path / "studio-bridge.ocbridge"
    packaged = subprocess.run([
        sys.executable, package["argv"][0], "--bridge", str(fitted),
        "--id", "studio-bridge", "--title", "Studio bridge", "--out", str(artifact),
    ], capture_output=True, text=True, timeout=30)
    assert packaged.returncode == 0, packaged.stderr
    assert artifact.is_file()
    assert json.loads(packaged.stdout)["sha256"] == cb.sha256(artifact.read_bytes())

    install_root = tmp_path / "installed-bridges"
    installed = subprocess.run([
        sys.executable, install["argv"][0], "--artifact", str(artifact),
        "--source-model-dir", str(source), "--target-model-dir", str(target),
        "--root", str(install_root),
    ], capture_output=True, text=True, timeout=30)
    assert installed.returncode == 0, installed.stderr
    result = json.loads(installed.stdout)
    assert Path(result["bridge"]).is_file()
    assert Path(result["dir"]).parent == install_root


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
    source = _snapshot(tmp_path, "source", 3)
    target = _snapshot(tmp_path, "target", 4)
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



def test_install_rejects_snapshot_config_that_disagrees_with_bridge_dimensions(tmp_path):
    source = _snapshot(tmp_path, "source", 5)
    target = _snapshot(tmp_path, "target", 4)
    artifact = cb.build(_fit_npz(source, target, 4, 4), "wrong-config")
    with pytest.raises(cb.BridgePackError, match="hidden width mismatch"):
        cb.install(artifact, source, target, tmp_path / "installed")


def test_read_rejects_nonfinite_and_object_arrays(tmp_path):
    source = _snapshot(tmp_path, "source", 3)
    target = _snapshot(tmp_path, "target", 4)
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



def test_update_board_workflow_does_not_rotate_keys(tmp_path):
    board_info = gb.init(tmp_path / "existing-board", "example/omnicortex")
    board = Path(board_info["board"])
    public_key = (board / "board.pub").read_text()
    private_key = (board / "board.key").read_text()
    workflow = board / ".github" / "workflows" / "accept.yml"
    workflow.write_text("old workflow without bridge marker")
    result = gb.update_workflow(board, "HelaFaye/OmniCortex", "c" * 40)
    assert result["keys_unchanged"] is True
    assert (board / "board.pub").read_text() == public_key
    assert (board / "board.key").read_text() == private_key
    assert gb.MARK_BRIDGE in workflow.read_text()
    assert f"ref: {'c' * 40}" in workflow.read_text()
    assert "github.actor != 'github-actions[bot]'" in workflow.read_text()


def test_update_board_workflow_rejects_unsafe_source_ref(tmp_path):
    board_info = gb.init(tmp_path / "bad-ref-board", "example/omnicortex")
    with pytest.raises(ValueError, match="immutable full 40-character commit SHA"):
        gb.update_workflow(Path(board_info["board"]), "example/omnicortex", "main")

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
