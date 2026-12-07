"""Regression tests for stable emotion identities and versioned mapping provenance."""
from __future__ import annotations

import copy
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import emotion_registry as ER  # noqa: E402


def sample_mapping() -> dict:
    registry_sha = ER.sha256_file(ER.REGISTRY_PATH)
    return {
        "schema": ER.MAPPING_SCHEMA,
        "mapping_id": "tiny-model-emotions-v1",
        "version": 1,
        "title": "Tiny model emotion mapping",
        "registry": {
            "schema": ER.REGISTRY_SCHEMA,
            "version": ER.load_registry()["version"],
            "sha256": registry_sha,
        },
        "source": {
            "model": {
                "id": "example/tiny-model",
                "revision": "a" * 40,
                "architecture": "tiny-transformer",
                "checkpoint_sha256": "b" * 64,
            },
            "emotion_vectors": {
                "format": "omnicortex-emotions/1",
                "artifact_sha256": "c" * 64,
                "labels": ["calm", "model-specific-state"],
                "layers": [1, 2, 3],
                "selected_layer": 2,
            },
        },
        "measurement": {
            "source": "generated_stories",
            "method": "emotion-story-mean-difference-v1",
            "metric": "mean_activation_z",
            "unit": "z-score",
            "dataset_sha256": "d" * 64,
            "sample_count": 6,
            "sample_unit": "story",
            "train_count": 4,
            "held_out_count": 2,
        },
        "mappings": [
            {
                "source_label": "calm",
                "source_index": 0,
                "canonical_id": "oc:emotion:calmness",
                "relation": "equivalent",
                "confidence": 0.92,
                "evidence": {
                    "supporting": [{"sample_id": "story-01", "sha256": "e" * 64}],
                    "counterexamples": [{"sample_id": "story-04", "sha256": "f" * 64}],
                },
                "notes": "Synthetic validator fixture; not scientific evidence.",
            },
            {
                "source_label": "model-specific-state",
                "source_index": 1,
                "canonical_id": None,
                "relation": "unmapped",
                "confidence": 0.0,
                "evidence": {"supporting": [], "counterexamples": []},
            },
        ],
        "provenance": {
            "created_at": "2026-12-07T18:00:00Z",
            "tool": "OmniCortex test fixture",
            "tool_version": "0.0-test",
        },
        "verification": {"status": "unverified"},
        "community_review": {"status": "draft"},
    }


def test_seed_registry_has_stable_ids_unique_terms_and_identity_colors():
    registry = ER.load_registry()
    ER.validate_registry(registry)
    concepts = registry["concepts"]
    assert registry["status"] == "seed"
    assert len(concepts) >= 12
    assert len({item["id"] for item in concepts}) == len(concepts)
    assert len({item["identity_color"] for item in concepts}) == len(concepts)
    assert all(item["id"].startswith("oc:emotion:") for item in concepts)

    sys.path.insert(0, str(ROOT / "viz"))
    from emotion_palette import EMOTION_PALETTE

    identity_colors = {item["identity_color"].lower() for item in concepts}
    lane_colors = {color.lower() for color in EMOTION_PALETTE}
    assert identity_colors.isdisjoint(lane_colors)


def test_registry_term_lookup_is_exact_but_does_not_assign_vector_identity():
    joy = ER.lookup_term("  HAPPY  ")
    assert joy["id"] == "oc:emotion:joy"
    assert ER.lookup_term("joyfulness")["id"] == "oc:emotion:joy"
    assert ER.lookup_term("on edge")["id"] == "oc:emotion:anxiety"
    assert ER.lookup_term("happy!") is None
    assert ER.lookup_term("joyous") is None
    assert ER.lookup_term("anxious anger") is None
    assert ER.unmapped_identity("happy")["mapped"] is False


def test_unmapped_labels_keep_source_text_without_canonical_color():
    got = ER.unmapped_identity("model-specific activation")
    assert got == {
        "mapped": False,
        "canonical_id": None,
        "label": "model-specific activation",
        "identity_color": None,
    }


def test_only_explicit_community_accepted_mapping_assigns_identity_color():
    mapping = sample_mapping()
    proposed = ER.map_source_label("calm", 0, mapping)
    assert proposed["mapped"] is False
    assert proposed["canonical_id"] is None
    assert proposed["proposed_canonical_id"] == "oc:emotion:calmness"
    assert proposed["identity_color"] is None

    mapping["community_review"] = {
        "status": "accepted", "reviewer": "maintainer", "reviewed_at": "2026-12-07T19:00:00Z"
    }
    accepted = ER.map_source_label("calm", 0, mapping)
    assert accepted["mapped"] is True
    assert accepted["canonical_id"] == "oc:emotion:calmness"
    assert accepted["identity_color"] == ER.lookup_term("calm")["identity_color"]

    with pytest.raises(ValueError, match="exact mapped vector index"):
        ER.map_source_label("anxious", 0, mapping)


def test_registry_rejects_colliding_terms_and_dangling_relationships():
    registry = copy.deepcopy(ER.load_registry())
    registry["concepts"][1]["aliases"].append("happy")
    with pytest.raises(ValueError, match="term collision"):
        ER.validate_registry(registry)

    registry = copy.deepcopy(ER.load_registry())
    registry["concepts"][0]["relationships"].append(
        {"type": "related_to", "target_id": "oc:emotion:missing"}
    )
    with pytest.raises(ValueError, match="target does not exist"):
        ER.validate_registry(registry)


def test_mapping_covers_every_vector_label_and_pins_registry_revision():
    ER.validate_mapping(sample_mapping())
    mapping = sample_mapping()
    mapping["mappings"].pop()
    with pytest.raises(ValueError, match="cover every source"):
        ER.validate_mapping(mapping)

    mapping = sample_mapping()
    mapping["registry"]["sha256"] = "0" * 64
    with pytest.raises(ValueError, match="registry.sha256"):
        ER.validate_mapping(mapping)


@pytest.mark.parametrize(
    ("mutate", "message"),
    [
        (lambda m: m["source"]["model"].update(revision="main"), "full commit SHA"),
        (lambda m: m["source"]["model"].update(checkpoint_sha256="bad"), "checkpoint_sha256"),
        (lambda m: m["source"]["emotion_vectors"].update(artifact_sha256="bad"), "artifact_sha256"),
        (lambda m: m["mappings"][0].update(canonical_id="oc:emotion:unknown"), "not in the pinned registry"),
        (lambda m: m["mappings"][0].update(confidence=1.5), "confidence"),
        (lambda m: m["mappings"][0]["evidence"].update(supporting=[]), "supporting example"),
        (lambda m: m["measurement"].update(sample_count=7), "train_count"),
        (lambda m: m["provenance"].update(created_at="2026-12-07T18:00:00"), "with timezone"),
        (lambda m: m["verification"].update(status="independently_reproduced"), "checked_at"),
        (lambda m: m["community_review"].update(status="accepted"), "reviewer and reviewed_at"),
    ],
)
def test_mapping_rejects_missing_or_inconsistent_evidence(mutate, message):
    mapping = sample_mapping()
    mutate(mapping)
    with pytest.raises(ValueError, match=message):
        ER.validate_mapping(mapping)


def test_local_revision_must_match_checkpoint_tree_digest():
    mapping = sample_mapping()
    mapping["source"]["model"]["revision"] = "local:" + ("a" * 64)
    with pytest.raises(ValueError, match="must match"):
        ER.validate_mapping(mapping)


def test_optional_file_hash_checks_verify_actual_artifacts(tmp_path):
    vector_file = tmp_path / "emotions.pt"
    vector_file.write_bytes(b"synthetic vector artifact")
    dataset = tmp_path / "stories.jsonl"
    dataset.write_text('{"emotion":"calm","text":"synthetic sample"}\n', encoding="utf-8")
    checkpoint = tmp_path / "model"
    checkpoint.mkdir()
    (checkpoint / "config.json").write_text('{"model_type":"tiny"}', encoding="utf-8")
    (checkpoint / "weights.safetensors").write_bytes(b"synthetic weights")

    mapping = sample_mapping()
    mapping["source"]["emotion_vectors"]["artifact_sha256"] = ER.sha256_file(vector_file)
    mapping["source"]["model"]["checkpoint_sha256"] = ER.fingerprint_tree(checkpoint)
    mapping["source"]["model"]["revision"] = "local:" + mapping["source"]["model"]["checkpoint_sha256"]
    mapping["measurement"]["dataset_sha256"] = ER.fingerprint_path(dataset)
    ER.validate_mapping(mapping, vectors_path=vector_file, checkpoint_dir=checkpoint, dataset_path=dataset)

    wrong_vector_file = tmp_path / "does-not-match"
    wrong_vector_file.write_bytes(b"different vector artifact")
    with pytest.raises(ValueError, match="artifact SHA-256"):
        ER.validate_mapping(mapping, vectors_path=wrong_vector_file)


def test_fingerprint_tree_is_stable_and_rejects_symlinks(tmp_path):
    tree = tmp_path / "tree"
    tree.mkdir()
    (tree / "a").write_text("a", encoding="utf-8")
    first = ER.fingerprint_tree(tree)
    (tree / "b").write_text("b", encoding="utf-8")
    assert ER.fingerprint_tree(tree) != first
    link = tree / "link"
    try:
        link.symlink_to(tree / "a")
    except (OSError, NotImplementedError):
        pytest.skip("symlink creation unavailable")
    with pytest.raises(ValueError, match="symlinks"):
        ER.fingerprint_tree(tree)


def test_cli_term_lookup_mapping_application_and_validation(tmp_path):
    mapping_path = tmp_path / "mapping.json"
    mapping_path.write_text(json.dumps(sample_mapping()), encoding="utf-8")
    script = ROOT / "scripts" / "emotion_registry.py"
    result = subprocess.run(
        [sys.executable, str(script), "lookup-term", "unknown-lane"],
        capture_output=True, text=True, timeout=10,
    )
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["matched"] is False

    result = subprocess.run(
        [sys.executable, str(script), "map-label", "--mapping", str(mapping_path),
         "--source-label", "calm", "--source-index", "0"],
        capture_output=True, text=True, timeout=10,
    )
    assert result.returncode == 0, result.stderr
    applied = json.loads(result.stdout)
    assert applied["mapped"] is False and applied["proposed_canonical_id"] == "oc:emotion:calmness"

    result = subprocess.run(
        [sys.executable, str(script), "validate-mapping", str(mapping_path)],
        capture_output=True, text=True, timeout=10,
    )
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["valid"] is True
