#!/usr/bin/env python3
"""Validate OmniCortex's explicit emotion identities and versioned mapping artifacts.

Names are resolved exactly. Similar spelling, embeddings, and matching labels from
different models are never treated as evidence of shared meaning.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
import unicodedata
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGISTRY_PATH = ROOT / "data" / "emotions" / "registry.json"
MAPPING_SCHEMA = "omnicortex-emotion-mapping/1"
REGISTRY_SCHEMA = "omnicortex-emotion-registry/1"
REVISION_RE = re.compile(r"^(?:[0-9a-f]{40}|local:[0-9a-f]{64})$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
CONCEPT_ID_RE = re.compile(r"^oc:emotion:[a-z0-9][a-z0-9-]*$")
MAPPING_ID_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
RELATIONSHIPS = {"related_to", "contrasts_with", "near_synonym_of", "subconcept_of", "broader_than"}
MAPPING_RELATIONS = {"equivalent", "near_synonym", "related", "unmapped"}
VERIFICATION_STATES = {"unverified", "provenance_checked", "locally_reproduced", "independently_reproduced"}
REVIEW_STATES = {"draft", "pending", "accepted", "rejected", "superseded"}


def normalize_term(value: str) -> str:
    """Normalize Unicode and whitespace, but preserve punctuation and word order."""
    if not isinstance(value, str):
        return ""
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


def sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def fingerprint_tree(path: str | Path) -> str:
    """Hash sorted relative paths, sizes and file-content hashes (omnicortex-tree-sha256/1)."""
    root = Path(path).expanduser().resolve()
    if not root.is_dir():
        raise ValueError(f"not a directory: {root}")
    digest = hashlib.sha256()
    files = sorted(root.rglob("*"), key=lambda item: item.relative_to(root).as_posix())
    for item in files:
        if item.is_symlink():
            raise ValueError(f"symlinks are not permitted in a fingerprinted tree: {item}")
        if not item.is_file():
            continue
        relative = item.relative_to(root).as_posix().encode("utf-8")
        size = item.stat().st_size
        content_hash = bytes.fromhex(sha256_file(item))
        digest.update(len(relative).to_bytes(4, "big"))
        digest.update(relative)
        digest.update(size.to_bytes(8, "big"))
        digest.update(content_hash)
    return digest.hexdigest()


def fingerprint_path(path: str | Path) -> str:
    p = Path(path).expanduser()
    return fingerprint_tree(p) if p.is_dir() else sha256_file(p)


def _timestamp(value) -> bool:
    if not isinstance(value, str) or not value.strip():
        return False
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return False
    return parsed.tzinfo is not None and parsed.utcoffset() is not None


def _text(value, maximum=256) -> bool:
    return isinstance(value, str) and bool(value.strip()) and len(value) <= maximum


def validate_registry(registry: dict) -> None:
    errors = []
    if not isinstance(registry, dict):
        raise ValueError("registry must be a JSON object")
    if registry.get("schema") != REGISTRY_SCHEMA:
        errors.append(f"schema must be {REGISTRY_SCHEMA}")
    if not _text(registry.get("version"), 32):
        errors.append("version must be a non-empty string")
    if not isinstance(registry.get("status"), str) or registry.get("status") not in {"seed", "curated"}:
        errors.append("status must be seed or curated")
    if registry.get("color_semantics") != "identity_color identifies a registry concept; it is not a vector-lane index color.":
        errors.append("color_semantics must distinguish identity colors from vector-lane colors")
    concepts = registry.get("concepts")
    if not isinstance(concepts, list) or not concepts:
        errors.append("concepts must be a non-empty array")
        concepts = []
    ids = set()
    terms = {}
    colors = set()
    for index, concept in enumerate(concepts):
        prefix = f"concepts[{index}]"
        if not isinstance(concept, dict):
            errors.append(f"{prefix} must be an object")
            continue
        cid = concept.get("id")
        if not isinstance(cid, str) or not CONCEPT_ID_RE.fullmatch(cid):
            errors.append(f"{prefix}.id is not a stable oc:emotion:<slug> identifier")
        elif cid in ids:
            errors.append(f"duplicate concept id: {cid}")
        else:
            ids.add(cid)
        if not _text(concept.get("label"), 128):
            errors.append(f"{prefix}.label must be non-empty")
        if not isinstance(concept.get("curation_status"), str) or concept.get("curation_status") not in {"seed", "reviewed", "canonical", "deprecated"}:
            errors.append(f"{prefix}.curation_status is invalid")
        if not _text(concept.get("definition"), 1000):
            errors.append(f"{prefix}.definition must be non-empty")
        color = concept.get("identity_color")
        if not isinstance(color, str) or not re.fullmatch(r"#[0-9A-Fa-f]{6}", color):
            errors.append(f"{prefix}.identity_color must be a six-digit hex color")
        elif color.lower() in colors:
            errors.append(f"duplicate identity color: {color}")
        else:
            colors.add(color.lower())
        for field in ("aliases", "synonyms"):
            values = concept.get(field)
            if not isinstance(values, list):
                errors.append(f"{prefix}.{field} must be an array")
                continue
            for term in values:
                normalized = normalize_term(term)
                if not normalized:
                    errors.append(f"{prefix}.{field} contains an empty term")
                    continue
                if normalized in terms:
                    errors.append(f"term collision: {term!r} appears in {terms[normalized]} and {prefix}")
                else:
                    terms[normalized] = prefix
        label = normalize_term(concept.get("label", ""))
        if label:
            if label in terms:
                errors.append(f"term collision: label {concept.get('label')!r} appears in {terms[label]} and {prefix}")
            else:
                terms[label] = prefix
    for index, concept in enumerate(concepts):
        if not isinstance(concept, dict):
            continue
        relationships = concept.get("relationships", [])
        if not isinstance(relationships, list):
            errors.append(f"concepts[{index}].relationships must be an array")
            continue
        seen_edges = set()
        for edge in relationships:
            if not isinstance(edge, dict):
                errors.append(f"concepts[{index}] relationship must be an object")
                continue
            kind, target = edge.get("type"), edge.get("target_id")
            if not isinstance(kind, str) or kind not in RELATIONSHIPS:
                errors.append(f"concepts[{index}] has unsupported relationship type {kind!r}")
            if not isinstance(target, str) or target not in ids:
                errors.append(f"concepts[{index}] relationship target does not exist: {target!r}")
            if target == concept.get("id"):
                errors.append(f"concepts[{index}] cannot relate to itself")
            edge_key = (kind, target) if isinstance(kind, str) and isinstance(target, str) else None
            if edge_key is not None and edge_key in seen_edges:
                errors.append(f"concepts[{index}] repeats relationship {edge_key}")
            if edge_key is not None:
                seen_edges.add(edge_key)
    if errors:
        raise ValueError("; ".join(errors))


def load_registry(path: str | Path | None = None) -> dict:
    source = Path(path) if path else REGISTRY_PATH
    try:
        registry = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read emotion registry {source}: {exc}") from exc
    validate_registry(registry)
    return registry


def lookup_term(term: str, registry: dict | None = None) -> dict | None:
    """Find a registry vocabulary term; this does not map any model-local vector."""
    if not isinstance(term, str) or not term.strip():
        return None
    registry = registry if registry is not None else load_registry()
    validate_registry(registry)
    key = normalize_term(term)
    for concept in registry["concepts"]:
        terms = [concept["label"], *concept["aliases"], *concept["synonyms"]]
        if any(normalize_term(candidate) == key for candidate in terms):
            return concept
    return None


def unmapped_identity(label: str) -> dict:
    """Keep a model-local label visible without inferring a canonical identity from its spelling."""
    return {"mapped": False, "canonical_id": None, "label": str(label).strip(), "identity_color": None}


def map_source_label(label: str, source_index: int, mapping: dict,
                     registry_path: str | Path | None = None) -> dict:
    """Apply one explicit mapping; only community-accepted entries receive canonical identity colors."""
    validate_mapping(mapping, registry_path)
    labels = mapping["source"]["emotion_vectors"]["labels"]
    if type(source_index) is not int or not 0 <= source_index < len(labels):
        raise ValueError("source_index is outside the mapping's emotion-vector labels")
    item = mapping["mappings"][source_index]
    if label != item["source_label"] or label != labels[source_index]:
        raise ValueError("source label does not match the exact mapped vector index")
    if item["canonical_id"] is None:
        return {**unmapped_identity(label), "community_review": mapping["community_review"]["status"],
                "verification": mapping["verification"]["status"], "relation": "unmapped", "confidence": 0.0}
    review_status = mapping["community_review"]["status"]
    verification_status = mapping["verification"]["status"]
    if review_status != "accepted":
        return {"mapped": False, "canonical_id": None, "proposed_canonical_id": item["canonical_id"],
                "label": str(label).strip(), "identity_color": None, "community_review": review_status,
                "verification": verification_status, "relation": item["relation"],
                "confidence": item["confidence"]}
    concept = next(entry for entry in load_registry(registry_path)["concepts"]
                   if entry["id"] == item["canonical_id"])
    return {"mapped": True, "canonical_id": concept["id"], "label": concept["label"],
            "identity_color": concept["identity_color"], "community_review": review_status,
            "verification": verification_status, "relation": item["relation"],
            "confidence": item["confidence"]}


def _mapping_errors(mapping: dict, registry: dict, registry_sha256: str) -> list[str]:
    errors = []
    if not isinstance(mapping, dict):
        return ["mapping must be a JSON object"]
    if mapping.get("schema") != MAPPING_SCHEMA:
        errors.append(f"schema must be {MAPPING_SCHEMA}")
    if not isinstance(mapping.get("mapping_id"), str) or not MAPPING_ID_RE.fullmatch(mapping["mapping_id"]):
        errors.append("mapping_id must be a lowercase hyphenated slug")
    if type(mapping.get("version")) is not int or mapping["version"] < 1:
        errors.append("version must be a positive integer")
    if not _text(mapping.get("title"), 160):
        errors.append("title must be non-empty")
    registry_ref = mapping.get("registry")
    if not isinstance(registry_ref, dict):
        errors.append("registry must identify the exact registry revision")
    else:
        if registry_ref.get("schema") != REGISTRY_SCHEMA:
            errors.append("registry.schema does not match")
        if registry_ref.get("version") != registry.get("version"):
            errors.append("registry.version does not match the loaded registry")
        if registry_ref.get("sha256") != registry_sha256:
            errors.append("registry.sha256 does not match the loaded registry file")
    source = mapping.get("source")
    if not isinstance(source, dict):
        errors.append("source must be an object")
        source = {}
    model = source.get("model")
    if not isinstance(model, dict):
        errors.append("source.model must be an object")
        model = {}
    if not _text(model.get("id")):
        errors.append("source.model.id must be non-empty")
    revision = model.get("revision")
    if not isinstance(revision, str) or not REVISION_RE.fullmatch(revision):
        errors.append("source.model.revision must be a full commit SHA or local:<tree-sha256>")
    if not _text(model.get("architecture"), 128):
        errors.append("source.model.architecture must be non-empty")
    checkpoint_sha = model.get("checkpoint_sha256")
    if not isinstance(checkpoint_sha, str) or not SHA256_RE.fullmatch(checkpoint_sha):
        errors.append("source.model.checkpoint_sha256 must be a SHA-256 digest")
    if isinstance(revision, str) and revision.startswith("local:") and revision[6:] != checkpoint_sha:
        errors.append("a local revision digest must match source.model.checkpoint_sha256")
    vectors = source.get("emotion_vectors")
    if not isinstance(vectors, dict):
        errors.append("source.emotion_vectors must be an object")
        vectors = {}
    if vectors.get("format") != "omnicortex-emotions/1":
        errors.append("source.emotion_vectors.format must be omnicortex-emotions/1")
    vector_sha = vectors.get("artifact_sha256")
    if not isinstance(vector_sha, str) or not SHA256_RE.fullmatch(vector_sha):
        errors.append("source.emotion_vectors.artifact_sha256 must be a SHA-256 digest")
    labels = vectors.get("labels")
    if not isinstance(labels, list) or not labels or any(not _text(item, 128) for item in labels):
        errors.append("source.emotion_vectors.labels must be a non-empty array of labels")
        labels = []
    elif len({normalize_term(item) for item in labels}) != len(labels):
        errors.append("source.emotion_vectors.labels must be unique after normalization")
    layers = vectors.get("layers")
    if not isinstance(layers, list) or not layers or any(type(layer) is not int or layer < 0 for layer in layers):
        errors.append("source.emotion_vectors.layers must be a non-empty array of non-negative integers")
        layers = []
    elif len(set(layers)) != len(layers):
        errors.append("source.emotion_vectors.layers contains duplicates")
    selected_layer = vectors.get("selected_layer")
    if type(selected_layer) is not int or selected_layer not in layers:
        errors.append("source.emotion_vectors.selected_layer must appear in layers")
    measurement = mapping.get("measurement")
    if not isinstance(measurement, dict):
        errors.append("measurement must be an object")
        measurement = {}
    for field, maximum in (("source", 160), ("method", 160), ("metric", 96), ("unit", 64)):
        if not _text(measurement.get(field), maximum):
            errors.append(f"measurement.{field} must be non-empty")
    dataset_sha = measurement.get("dataset_sha256")
    if not isinstance(dataset_sha, str) or not SHA256_RE.fullmatch(dataset_sha):
        errors.append("measurement.dataset_sha256 must be a SHA-256 digest")
    sample_count, train_count, held_out_count = (measurement.get(name) for name in
                                                  ("sample_count", "train_count", "held_out_count"))
    counts_valid = all(type(value) is int and value > 0 for value in (sample_count, train_count, held_out_count))
    if not counts_valid or train_count + held_out_count != sample_count:
        errors.append("measurement counts must be positive integers and train_count + held_out_count must equal sample_count")
    if not isinstance(measurement.get("sample_unit"), str) or measurement.get("sample_unit") not in {"story", "dialogue", "prompt", "example", "document", "token", "other"}:
        errors.append("measurement.sample_unit is unsupported")
    raw_mappings = mapping.get("mappings")
    if not isinstance(raw_mappings, list) or not raw_mappings:
        errors.append("mappings must be a non-empty array")
        raw_mappings = []
    if labels and len(raw_mappings) != len(labels):
        errors.append("mappings must cover every source emotion-vector label exactly once")
    concept_ids = {item["id"] for item in registry["concepts"]}
    for index, item in enumerate(raw_mappings):
        prefix = f"mappings[{index}]"
        if not isinstance(item, dict):
            errors.append(f"{prefix} must be an object")
            continue
        if index >= len(labels) or item.get("source_label") != labels[index]:
            errors.append(f"{prefix}.source_label must match the vector label at this index")
        if type(item.get("source_index")) is not int or item["source_index"] != index:
            errors.append(f"{prefix}.source_index must equal its vector index")
        canonical_id = item.get("canonical_id")
        relation = item.get("relation")
        if not isinstance(relation, str) or relation not in MAPPING_RELATIONS:
            errors.append(f"{prefix}.relation is unsupported")
        if canonical_id is not None and (not isinstance(canonical_id, str) or canonical_id not in concept_ids):
            errors.append(f"{prefix}.canonical_id is not in the pinned registry")
        if canonical_id is None:
            if relation != "unmapped":
                errors.append(f"{prefix} with no canonical_id must use relation unmapped")
            if item.get("confidence") != 0:
                errors.append(f"{prefix} unmapped confidence must be 0")
        elif relation == "unmapped":
            errors.append(f"{prefix} with canonical_id cannot use relation unmapped")
        confidence = item.get("confidence")
        if type(confidence) not in (int, float) or not math.isfinite(confidence) or not 0 <= confidence <= 1:
            errors.append(f"{prefix}.confidence must be finite and between 0 and 1")
        evidence = item.get("evidence")
        if not isinstance(evidence, dict):
            errors.append(f"{prefix}.evidence must be an object")
            continue
        for field in ("supporting", "counterexamples"):
            refs = evidence.get(field)
            if not isinstance(refs, list):
                errors.append(f"{prefix}.evidence.{field} must be an array")
                continue
            for ref_index, ref in enumerate(refs):
                if not isinstance(ref, dict) or not _text(ref.get("sample_id"), 160) or not isinstance(ref.get("sha256"), str) or not SHA256_RE.fullmatch(ref["sha256"]):
                    errors.append(f"{prefix}.evidence.{field}[{ref_index}] needs sample_id and sha256")
        if canonical_id is not None and not evidence.get("supporting"):
            errors.append(f"{prefix} mapped concepts require at least one supporting example reference")
        if "notes" in item and (not isinstance(item["notes"], str) or len(item["notes"]) > 2000):
            errors.append(f"{prefix}.notes must be a string of at most 2000 characters")
    provenance = mapping.get("provenance")
    if not isinstance(provenance, dict):
        errors.append("provenance must be an object")
    else:
        if not _timestamp(provenance.get("created_at")):
            errors.append("provenance.created_at must be an ISO-8601 timestamp with timezone")
        if not _text(provenance.get("tool"), 160) or not _text(provenance.get("tool_version"), 80):
            errors.append("provenance.tool and tool_version must be non-empty")
    verification = mapping.get("verification")
    if not isinstance(verification, dict) or not isinstance(verification.get("status"), str) or verification.get("status") not in VERIFICATION_STATES:
        errors.append("verification.status is unsupported")
    elif verification["status"] != "unverified" and not _timestamp(verification.get("checked_at")):
        errors.append("verified mappings require verification.checked_at with timezone")
    review = mapping.get("community_review")
    if not isinstance(review, dict) or not isinstance(review.get("status"), str) or review.get("status") not in REVIEW_STATES:
        errors.append("community_review.status is unsupported")
    elif review["status"] in {"accepted", "rejected"}:
        if not _text(review.get("reviewer"), 160) or not _timestamp(review.get("reviewed_at")):
            errors.append("accepted/rejected community reviews require reviewer and reviewed_at")
    return errors


def validate_mapping(mapping: dict, registry_path: str | Path | None = None, *,
                     vectors_path: str | Path | None = None, checkpoint_dir: str | Path | None = None,
                     dataset_path: str | Path | None = None) -> None:
    path = Path(registry_path) if registry_path else REGISTRY_PATH
    registry = load_registry(path)
    registry_sha = sha256_file(path)
    errors = _mapping_errors(mapping, registry, registry_sha)
    source = mapping.get("source", {}) if isinstance(mapping, dict) else {}
    vectors = source.get("emotion_vectors", {}) if isinstance(source, dict) else {}
    model = source.get("model", {}) if isinstance(source, dict) else {}
    measurement = mapping.get("measurement", {}) if isinstance(mapping, dict) else {}
    if vectors_path:
        actual = sha256_file(vectors_path)
        if actual != vectors.get("artifact_sha256"):
            errors.append("emotion vector artifact SHA-256 does not match")
    if checkpoint_dir:
        actual = fingerprint_tree(checkpoint_dir)
        if actual != model.get("checkpoint_sha256"):
            errors.append("model checkpoint tree SHA-256 does not match")
    if dataset_path:
        actual = fingerprint_path(dataset_path)
        if actual != measurement.get("dataset_sha256"):
            errors.append("measurement dataset SHA-256 does not match")
    if errors:
        raise ValueError("; ".join(errors))


def _json(path: str | Path) -> dict:
    try:
        value = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read JSON file {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return value


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("validate-registry", help="validate the canonical emotion registry")
    check.add_argument("--registry")
    term = sub.add_parser("lookup-term", help="look up a registry vocabulary term; does not map a model vector")
    term.add_argument("term")
    term.add_argument("--registry")
    mapping = sub.add_parser("validate-mapping", help="validate a mapping against the exact local registry revision")
    mapping.add_argument("path")
    mapping.add_argument("--registry")
    mapping.add_argument("--vectors", help="optional emotions.pt file to hash and verify")
    mapping.add_argument("--checkpoint-dir", help="optional local model snapshot to fingerprint and verify")
    mapping.add_argument("--dataset", help="optional dataset file/directory to hash and verify")
    apply = sub.add_parser("map-label", help="apply an explicit mapping to one source vector label and index")
    apply.add_argument("--mapping", required=True)
    apply.add_argument("--source-label", required=True)
    apply.add_argument("--source-index", required=True, type=int)
    apply.add_argument("--registry")
    args = parser.parse_args(argv)
    try:
        if args.command == "validate-registry":
            registry = load_registry(args.registry)
            result = {"valid": True, "schema": registry["schema"], "version": registry["version"],
                      "concepts": len(registry["concepts"]), "status": registry["status"]}
        elif args.command == "lookup-term":
            concept = lookup_term(args.term, load_registry(args.registry))
            result = {"matched": concept is not None, "concept": concept,
                      "note": "registry vocabulary lookup only; it does not identify any model-local vector"}
        elif args.command == "map-label":
            result = map_source_label(args.source_label, args.source_index, _json(args.mapping), args.registry)
        elif args.command == "validate-mapping":
            validate_mapping(_json(args.path), args.registry, vectors_path=args.vectors,
                             checkpoint_dir=args.checkpoint_dir, dataset_path=args.dataset)
            result = {"valid": True, "mapping": args.path,
                      "file_hashes_checked": [name for name, value in
                                              (("vectors", args.vectors), ("checkpoint", args.checkpoint_dir),
                                               ("dataset", args.dataset)) if value]}
        print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        return 0
    except (ValueError, OSError) as exc:
        print(f"emotion registry: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
