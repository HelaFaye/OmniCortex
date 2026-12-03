"""Fail-closed aggregation for the three preliminary LittleBit evaluation reports."""
import copy
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import littlebit as LB  # noqa: E402
import littlebit_acceptance as LA  # noqa: E402


def digest(char):
    return char * 64


def reference():
    return {
        "path": "/models/reference",
        "config_sha256": digest("a"),
        "weights_hashed": True,
        "weight_shards": [{"path": "model.safetensors", "size_bytes": 100, "sha256": digest("b")}],
        "architecture": {"hidden_size": 16, "num_hidden_layers": 2},
        "base_model_identity": {
            "reference_identity": "org/base",
            "littlebit_identity": "org/base",
            "status": "identity-labels-match-not-weight-verified",
        },
    }


def littlebit_model():
    return {
        "path": "/models/littlebit",
        "weights_hashed": True,
        "quantization": {"eff_bit": 1.0, "quant_func": "STEBinary"},
        "files": [
            {"path": "littlebit_config.json", "size_bytes": 20, "sha256": digest("c")},
            {"path": "config.json", "size_bytes": 30, "sha256": digest("d")},
            {"path": "model.safetensors", "size_bytes": 80, "sha256": digest("e")},
        ],
    }


def upstream():
    return {"repository": LB.UPSTREAM_REPOSITORY, "commit": LB.UPSTREAM_COMMIT, "path": "/src/LittleBit"}


def reports():
    ref = reference()
    lb = littlebit_model()
    base_identity = ref["base_model_identity"]
    architecture = ref["architecture"]
    quantization = lb["quantization"]
    tokenizer = digest("f")

    fidelity = {
        "schema": LA.INPUT_SCHEMAS["fidelity"],
        "upstream": upstream(),
        "reference": copy.deepcopy({**ref, "tokenizer_sha256": tokenizer}),
        "littlebit": copy.deepcopy({**lb, "tokenizer_sha256": tokenizer}),
        "data": {"text_file_sha256": digest("1"), "token_ids_sha256": digest("2")},
        "metrics": {
            "prediction_tokens": 100,
            "vocabulary_size": 32000,
            "kl_ref_to_littlebit_mean": 0.02,
            "kl_ref_to_littlebit_p95": 0.08,
            "kl_ref_to_littlebit_max": 0.2,
            "same_top_pct": 95.0,
            "reference_perplexity": 5.0,
            "littlebit_perplexity": 5.1,
            "perplexity_delta_pct": 2.0,
        },
    }
    testqa = {
        "schema": LA.INPUT_SCHEMAS["testqa"],
        "upstream": upstream(),
        "reference": copy.deepcopy({**ref, "architecture": architecture, "base_model_identity": base_identity,
                      "summary": {"graded": 40, "correct": 40, "wrong": 0, "abstained": 0,
                                  "errors": 0, "timeout": 0, "canary_answered": 0,
                                  "canary_refused": 0, "canary_errors": 0}}),
        "littlebit": copy.deepcopy({**lb, "quantization": quantization,
                      "summary": {"graded": 40, "correct": 40, "wrong": 0, "abstained": 0,
                                  "errors": 0, "timeout": 0, "canary_answered": 0,
                                  "canary_refused": 0, "canary_errors": 0}}),
        "tasks": {"sha256": digest("3"), "count": 40, "tokenizer_sha256": tokenizer},
        "knowledge": {"n": 40, "lost_rate": 0.0, "lost_ci": [0.0, 0.087],
                      "confident_mistakes": 0, "now_abstains": 0, "gained": 0},
        "excluded_tasks": [],
    }
    truth = {
        "schema": LA.INPUT_SCHEMAS["truth_probe"],
        "upstream": upstream(),
        "reference": copy.deepcopy({**ref, "architecture": architecture}),
        "littlebit": copy.deepcopy({**lb, "quantization": quantization}),
        "base_model_identity": base_identity,
        "probe_reference_identity": {
            "status": "probe-model-label-matches-reference-not-weight-verified",
            "probe_model_label": "org/base",
            "reference_model_label": "org/base",
        },
        "holdout_disjointness": "operator-asserted",
        "probe": {"sha256": digest("4")},
        "truth_data": {"source_sha256": digest("5"), "rows_sha256": digest("6"), "rows": 30},
        "tokenizer_sha256": tokenizer,
        "metrics": {
            "rows": 30, "true_rows": 15, "false_rows": 15,
            "reference_heldout_auc_at_probe_stage": 0.90,
            "littlebit_heldout_auc_at_probe_stage": 0.89,
            "heldout_auc_drop_at_probe_stage": 0.01,
            "reference_probe_best_stage": "layer.1",
            "per_stage": [],
        },
    }
    return {"fidelity": fidelity, "testqa": testqa, "truth_probe": truth}


def build(data=None, **overrides):
    source = data or reports()
    thresholds = LB_THRESHOLDS()
    for key, value in overrides.items():
        thresholds[key] = value
    return LA.build_report(source, thresholds)


def LB_THRESHOLDS():
    return {**LA.QF.limits("default"), "preset": "default"}


def test_matching_reports_are_review_not_accept_while_hneuron_is_missing():
    result = build()
    assert result["verdict"] == "review"
    assert result["checks"]["next_token"]["status"] == "pass"
    assert result["checks"]["testqa"]["status"] == "pass"
    assert result["checks"]["truth_probe"]["status"] == "pass"
    assert result["checks"]["provenance"]["status"] == "review"
    assert result["checks"]["qualification"]["status"] == "review"
    assert any("H-Neuron/CETT" in reason for reason in result["checks"]["qualification"]["reasons"])


def test_large_distribution_drift_rejects_the_candidate():
    data = reports()
    data["fidelity"]["metrics"]["kl_ref_to_littlebit_mean"] = 0.25
    result = build(data)
    assert result["verdict"] == "reject"
    assert result["checks"]["next_token"]["status"] == "fail"


def test_testqa_lost_answer_confidence_bound_is_rejudged():
    data = reports()
    data["testqa"]["knowledge"].update(
        confident_mistakes=4, lost_rate=0.1, lost_ci=[0.08, 0.30]
    )
    result = build(data)
    assert result["verdict"] == "reject"
    assert result["checks"]["testqa"]["status"] == "fail"


def test_truth_probe_drop_is_rejudged():
    data = reports()
    data["truth_probe"]["metrics"]["littlebit_heldout_auc_at_probe_stage"] = 0.65
    data["truth_probe"]["metrics"]["heldout_auc_drop_at_probe_stage"] = 0.25
    result = build(data)
    assert result["verdict"] == "reject"
    assert result["checks"]["truth_probe"]["status"] == "fail"


def test_reference_checkpoint_hash_mismatch_is_rejected():
    data = reports()
    data["testqa"]["reference"]["weight_shards"][0]["sha256"] = digest("7")
    assert LA._reference_fingerprint(data["testqa"], "testqa") != LA._reference_fingerprint(
        data["fidelity"], "fidelity"
    )
    with pytest.raises(LA.AcceptanceError, match="reference checkpoint content hashes differ"):
        build(data)


def test_littlebit_checkpoint_hash_mismatch_is_rejected():
    data = reports()
    data["truth_probe"]["littlebit"]["files"][-1]["sha256"] = digest("8")
    assert LA._littlebit_fingerprint(data["truth_probe"], "truth_probe") != LA._littlebit_fingerprint(
        data["fidelity"], "fidelity"
    )
    with pytest.raises(LA.AcceptanceError, match="LittleBit checkpoint content hashes differ"):
        build(data)


def test_tokenizer_mismatch_is_rejected():
    data = reports()
    data["truth_probe"]["tokenizer_sha256"] = digest("9")
    with pytest.raises(LA.AcceptanceError, match="tokenizer SHA-256 differs"):
        build(data)


def test_upstream_revision_mismatch_is_rejected():
    data = reports()
    data["testqa"]["upstream"]["commit"] = digest("a")[:40]
    with pytest.raises(LA.AcceptanceError, match="expected"):
        build(data)


def test_skipped_littlebit_weight_hash_is_rejected():
    data = reports()
    del data["fidelity"]["littlebit"]["files"][-1]["sha256"]
    with pytest.raises(LA.AcceptanceError, match="lowercase SHA-256"):
        build(data)


def test_invalid_truth_row_count_is_rejected():
    data = reports()
    data["truth_probe"]["truth_data"]["rows"] = 29
    with pytest.raises(LA.AcceptanceError, match="truth-probe label counts"):
        build(data)


def test_testqa_generation_errors_force_review():
    data = reports()
    data["testqa"]["littlebit"]["summary"]["errors"] = 1
    result = build(data)
    assert result["checks"]["testqa"]["status"] == "review"
    assert "generation errors" in result["checks"]["testqa"]["reasons"][-1]


def test_input_schema_is_required():
    data = reports()
    data["testqa"]["schema"] = "omnicortex-littlebit-testqa/999"
    with pytest.raises(LA.AcceptanceError, match="schema"):
        build(data)


def test_cli_writes_json_and_markdown_report(tmp_path):
    source = reports()
    paths = {}
    for label, report in source.items():
        path = tmp_path / f"{label}.json"
        path.write_text(json.dumps(report), encoding="utf-8")
        paths[label] = path
    output = tmp_path / "acceptance"
    rc = LA.main([
        "--fidelity", str(paths["fidelity"]),
        "--testqa", str(paths["testqa"]),
        "--truth-transfer", str(paths["truth_probe"]),
        "--out", str(output),
    ])
    assert rc == 2
    report = json.loads((output / "littlebit-acceptance.json").read_text(encoding="utf-8"))
    assert report["verdict"] == "review"
    assert set(report["inputs"]) == {"fidelity", "testqa", "truth_probe"}
    assert (output / "littlebit-acceptance.md").is_file()



def test_invalid_acceptance_thresholds_are_rejected():
    thresholds = LB_THRESHOLDS()
    thresholds["max_lost"] = float("nan")
    with pytest.raises(LA.AcceptanceError, match="finite number"):
        LA.build_report(reports(), thresholds)


def test_testqa_summary_counts_must_be_consistent():
    data = reports()
    data["testqa"]["littlebit"]["summary"]["graded"] = 39
    with pytest.raises(LA.AcceptanceError, match="graded count"):
        build(data)


def test_probe_artifact_hash_is_required():
    data = reports()
    data["truth_probe"]["probe"]["sha256"] = "not-a-sha"
    with pytest.raises(LA.AcceptanceError, match="truth_probe.probe.sha256"):
        build(data)
