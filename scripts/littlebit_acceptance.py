#!/usr/bin/env python3
"""Combine the three preliminary LittleBit quality reports into one fail-closed assessment.

This is intentionally a read-only aggregator: it never loads a model, changes a
checkpoint, or promotes an artifact. H-Neuron/CETT drift is not yet measured on
the Hugging Face LittleBit path, so a clean three-lane result remains review.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import littlebit
import littlebit_fidelity as LF
import quant_fidelity as QF

REPORT_SCHEMA = "omnicortex-littlebit-acceptance/1"
INPUT_SCHEMAS = {
    "fidelity": "omnicortex-littlebit-fidelity/1",
    "testqa": "omnicortex-littlebit-testqa/1",
    "truth_probe": "omnicortex-littlebit-truth-transfer/1",
}
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
CHECK_ORDER = {"pass": 0, "review": 1, "fail": 2}
UNMEASURED = [
    "H-Neuron/CETT activation drift and classifier flag flips for the Hugging Face LittleBit path.",
    "Serving latency, memory, GGUF conversion, and deployment behavior.",
    "Numerical correctness and performance on CUDA, ROCm, MI50/gfx906, ARM, or other target hardware.",
    "Coverage across the supported LittleBit model families and larger representative task banks.",
]


class AcceptanceError(RuntimeError):
    """Invalid, incompatible, or insufficiently fingerprinted component reports."""


def _reject_constant(value: str):
    raise ValueError(f"non-finite JSON number {value!r} is not permitted")


def load_report(path: str | Path, expected_schema: str) -> tuple[dict[str, Any], Path]:
    source = Path(path).expanduser().resolve()
    if not source.is_file():
        raise AcceptanceError(f"report does not exist: {source}")
    try:
        report = json.loads(source.read_text(encoding="utf-8"), parse_constant=_reject_constant)
    except (OSError, UnicodeError, ValueError) as exc:
        raise AcceptanceError(f"cannot read {source}: {exc}") from exc
    if not isinstance(report, dict):
        raise AcceptanceError(f"{source} must contain a JSON object")
    if report.get("schema") != expected_schema:
        raise AcceptanceError(
            f"{source} has schema {report.get('schema')!r}; expected {expected_schema!r}"
        )
    return report, source


def _object(value: Any, field: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise AcceptanceError(f"{field} must be an object")
    return value


def _sha(value: Any, field: str) -> str:
    if not isinstance(value, str) or not SHA256_RE.fullmatch(value):
        raise AcceptanceError(f"{field} must be a lowercase SHA-256 digest")
    return value


def _number(value: Any, field: str, *, minimum: float | None = None,
            maximum: float | None = None) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise AcceptanceError(f"{field} must be a finite number")
    result = float(value)
    if minimum is not None and result < minimum:
        raise AcceptanceError(f"{field} must be at least {minimum}")
    if maximum is not None and result > maximum:
        raise AcceptanceError(f"{field} must be at most {maximum}")
    return result


def _integer(value: Any, field: str, *, minimum: int = 0) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise AcceptanceError(f"{field} must be an integer >= {minimum}")
    return value


def _validate_thresholds(thresholds: dict[str, Any]) -> None:
    bounds = {
        "max_kld": (0, None),
        "min_same_top": (0, 100),
        "min_agreement": (0, 1),
        "max_lost": (0, 1),
        "min_cett_cos": (-1, 1),
        "max_flag_flips": (0, 1),
        "max_auc_drop": (0, 1),
    }
    for key, (minimum, maximum) in bounds.items():
        _number(thresholds.get(key), f"thresholds.{key}", minimum=minimum, maximum=maximum)


def _reference_fingerprint(report: dict[str, Any], label: str) -> dict[str, Any]:
    reference = _object(report.get("reference"), f"{label}.reference")
    config_hash = _sha(reference.get("config_sha256"), f"{label}.reference.config_sha256")
    if reference.get("weights_hashed") is not True:
        raise AcceptanceError(f"{label} did not hash all reference weight shards; rerun without --skip-weight-hash")
    shards = reference.get("weight_shards")
    if not isinstance(shards, list) or not shards:
        raise AcceptanceError(f"{label}.reference.weight_shards must be a non-empty list")
    normalized = []
    seen = set()
    for index, raw in enumerate(shards):
        item = _object(raw, f"{label}.reference.weight_shards[{index}]")
        name = item.get("path")
        if not isinstance(name, str) or not name or name in seen:
            raise AcceptanceError(f"{label}.reference has a missing or duplicate weight-shard path")
        seen.add(name)
        size = _integer(item.get("size_bytes"), f"{label}.reference.weight_shards[{index}].size_bytes", minimum=1)
        digest = _sha(item.get("sha256"), f"{label}.reference.weight_shards[{index}].sha256")
        normalized.append({"path": name, "size_bytes": size, "sha256": digest})
    return {"config_sha256": config_hash, "weight_shards": sorted(normalized, key=lambda x: x["path"])}


def _littlebit_fingerprint(report: dict[str, Any], label: str) -> dict[str, Any]:
    model = _object(report.get("littlebit"), f"{label}.littlebit")
    if model.get("weights_hashed") is False:
        raise AcceptanceError(f"{label} skipped LittleBit weight hashing; rerun without --skip-weight-hash")
    files = model.get("files")
    if not isinstance(files, list) or not files:
        raise AcceptanceError(f"{label}.littlebit.files must be a non-empty list")
    normalized = []
    seen = set()
    has_safetensors = False
    for index, raw in enumerate(files):
        item = _object(raw, f"{label}.littlebit.files[{index}]")
        name = item.get("path")
        if not isinstance(name, str) or not name or name in seen:
            raise AcceptanceError(f"{label}.littlebit has a missing or duplicate file path")
        seen.add(name)
        size = _integer(item.get("size_bytes"), f"{label}.littlebit.files[{index}].size_bytes", minimum=1)
        digest = _sha(item.get("sha256"), f"{label}.littlebit.files[{index}].sha256")
        has_safetensors = has_safetensors or name.endswith(".safetensors")
        normalized.append({"path": name, "size_bytes": size, "sha256": digest})
    if not has_safetensors:
        raise AcceptanceError(f"{label}.littlebit contains no hashed safetensors shard")
    return {"files": sorted(normalized, key=lambda x: x["path"])}


def _base_identity(report: dict[str, Any], label: str) -> dict[str, Any]:
    if label == "truth_probe":
        identity = report.get("base_model_identity")
    else:
        reference = _object(report.get("reference"), f"{label}.reference")
        identity = reference.get("base_model_identity")
    identity = _object(identity, f"{label}.base_model_identity")
    status = identity.get("status")
    if status not in ("identity-labels-match-not-weight-verified", "operator-asserted"):
        raise AcceptanceError(f"{label} has an unsupported base-model identity status: {status!r}")
    return identity


def _validate_provenance(reports: dict[str, dict[str, Any]]) -> dict[str, Any]:
    for label, report in reports.items():
        upstream = _object(report.get("upstream"), f"{label}.upstream")
        if upstream.get("repository") != littlebit.UPSTREAM_REPOSITORY:
            raise AcceptanceError(f"{label} was not produced by the pinned HelaFaye/LittleBit maintained fork")
        if upstream.get("commit") != littlebit.UPSTREAM_COMMIT:
            raise AcceptanceError(
                f"{label} uses LittleBit commit {upstream.get('commit')!r}; expected {littlebit.UPSTREAM_COMMIT}"
            )

    # Compare every report with the fidelity report explicitly. The reference
    # and LittleBit fingerprints include the path, byte length and SHA-256 for
    # each shard; comparing only top-level labels or checkpoint paths would
    # allow a stale/mismatched report to pass this gate.
    reference_id = _reference_fingerprint(reports["fidelity"], "fidelity")
    littlebit_id = _littlebit_fingerprint(reports["fidelity"], "fidelity")
    for label in ("testqa", "truth_probe"):
        if _reference_fingerprint(reports[label], label) != reference_id:
            raise AcceptanceError(f"reference checkpoint content hashes differ between fidelity and {label} reports")
        if _littlebit_fingerprint(reports[label], label) != littlebit_id:
            raise AcceptanceError(f"LittleBit checkpoint content hashes differ between fidelity and {label} reports")
    tokenizer_ids = {}
    for label, report in reports.items():
        if label == "fidelity":
            ref = _object(report.get("reference"), "fidelity.reference")
            model = _object(report.get("littlebit"), "fidelity.littlebit")
            ref_hash = _sha(ref.get("tokenizer_sha256"), "fidelity.reference.tokenizer_sha256")
            lb_hash = _sha(model.get("tokenizer_sha256"), "fidelity.littlebit.tokenizer_sha256")
            if ref_hash != lb_hash:
                raise AcceptanceError("fidelity report contains different reference and LittleBit tokenizers")
            tokenizer_ids[label] = ref_hash
        elif label == "testqa":
            tasks = _object(report.get("tasks"), "testqa.tasks")
            tokenizer_ids[label] = _sha(tasks.get("tokenizer_sha256"), "testqa.tasks.tokenizer_sha256")
        else:
            tokenizer_ids[label] = _sha(report.get("tokenizer_sha256"), "truth_probe.tokenizer_sha256")

    base_ids = {label: _base_identity(report, label) for label, report in reports.items()}
    architectures = {
        label: _object(_object(report.get("reference"), f"{label}.reference").get("architecture"),
                       f"{label}.reference.architecture")
        for label, report in reports.items()
    }
    quantizations = {}
    for label, report in reports.items():
        quantization = _object(report.get("littlebit"), f"{label}.littlebit").get("quantization")
        if quantization is None:
            raise AcceptanceError(f"{label}.littlebit.quantization is missing")
        quantizations[label] = quantization

    def require_same(values: dict[str, Any], what: str) -> Any:
        first_label = next(iter(values))
        first = values[first_label]
        for label, value in values.items():
            if value != first:
                raise AcceptanceError(f"{what} differs between {first_label} and {label} reports")
        return first

    tokenizer_id = require_same(tokenizer_ids, "tokenizer SHA-256")
    base_identity = require_same(base_ids, "base-model identity assertion")
    architecture = require_same(architectures, "reference architecture")
    quantization = require_same(quantizations, "LittleBit quantization metadata")

    truth = reports["truth_probe"]
    probe_identity = _object(truth.get("probe_reference_identity"), "truth_probe.probe_reference_identity")
    probe_info = _object(truth.get("probe"), "truth_probe.probe")
    probe_sha256 = _sha(probe_info.get("sha256"), "truth_probe.probe.sha256")
    if probe_identity.get("status") not in (
        "probe-model-label-matches-reference-not-weight-verified", "operator-asserted"
    ):
        raise AcceptanceError("truth-probe reference identity is missing or unsupported")
    if truth.get("holdout_disjointness") != "operator-asserted":
        raise AcceptanceError("truth-probe holdout disjointness is not explicitly asserted")

    truth_data = _object(truth.get("truth_data"), "truth_probe.truth_data")
    tasks = _object(reports["testqa"].get("tasks"), "testqa.tasks")
    data = _object(reports["fidelity"].get("data"), "fidelity.data")
    return {
        "upstream": {"repository": littlebit.UPSTREAM_REPOSITORY, "commit": littlebit.UPSTREAM_COMMIT},
        "reference": {
            "config_sha256": reference_id["config_sha256"],
            "weight_shard_count": len(reference_id["weight_shards"]),
            "content_sha256": LF.canonical_sha256(reference_id),
        },
        "littlebit": {
            "file_count": len(littlebit_id["files"]),
            "safetensors_shard_count": sum(x["path"].endswith(".safetensors") for x in littlebit_id["files"]),
            "content_sha256": LF.canonical_sha256(littlebit_id),
            "quantization": quantization,
        },
        "tokenizer_sha256": tokenizer_id,
        "architecture": architecture,
        "base_model_identity": base_identity,
        "truth_probe_reference_identity": probe_identity,
        "truth_probe_sha256": probe_sha256,
        "truth_probe_holdout_disjointness": truth["holdout_disjointness"],
        "truth_data": {
            "source_sha256": _sha(truth_data.get("source_sha256"), "truth_probe.truth_data.source_sha256"),
            "rows_sha256": _sha(truth_data.get("rows_sha256"), "truth_probe.truth_data.rows_sha256"),
            "rows": _integer(truth_data.get("rows"), "truth_probe.truth_data.rows", minimum=1),
        },
        "testqa_task_set": {
            "sha256": _sha(tasks.get("sha256"), "testqa.tasks.sha256"),
            "count": _integer(tasks.get("count"), "testqa.tasks.count", minimum=1),
        },
        "fidelity_input": {
            "text_file_sha256": _sha(data.get("text_file_sha256"), "fidelity.data.text_file_sha256"),
            "token_ids_sha256": _sha(data.get("token_ids_sha256"), "fidelity.data.token_ids_sha256"),
        },
    }


def _validate_metrics(reports: dict[str, dict[str, Any]], provenance: dict[str, Any]) -> dict[str, Any]:
    fidelity_metrics = _object(reports["fidelity"].get("metrics"), "fidelity.metrics")
    prediction_tokens = _integer(fidelity_metrics.get("prediction_tokens"), "fidelity.metrics.prediction_tokens", minimum=1)
    vocabulary_size = _integer(fidelity_metrics.get("vocabulary_size"), "fidelity.metrics.vocabulary_size", minimum=1)
    kl_mean = _number(fidelity_metrics.get("kl_ref_to_littlebit_mean"),
                      "fidelity.metrics.kl_ref_to_littlebit_mean", minimum=0)
    kl_p95 = _number(fidelity_metrics.get("kl_ref_to_littlebit_p95"),
                     "fidelity.metrics.kl_ref_to_littlebit_p95", minimum=0)
    kl_max = _number(fidelity_metrics.get("kl_ref_to_littlebit_max"),
                     "fidelity.metrics.kl_ref_to_littlebit_max", minimum=0)
    same_top = _number(fidelity_metrics.get("same_top_pct"),
                       "fidelity.metrics.same_top_pct", minimum=0, maximum=100)

    qa = reports["testqa"]
    knowledge = _object(qa.get("knowledge"), "testqa.knowledge")
    qa_n = _integer(knowledge.get("n"), "testqa.knowledge.n", minimum=1)
    if qa_n > _integer(_object(qa.get("tasks"), "testqa.tasks").get("count"),
                       "testqa.tasks.count", minimum=1):
        raise AcceptanceError("TestQA paired item count exceeds its selected task-set size")
    lost_rate = _number(knowledge.get("lost_rate"), "testqa.knowledge.lost_rate", minimum=0, maximum=1)
    ci = knowledge.get("lost_ci")
    if not isinstance(ci, list) or len(ci) != 2:
        raise AcceptanceError("testqa.knowledge.lost_ci must contain the lower and upper confidence bounds")
    lost_ci = [
        _number(ci[0], "testqa.knowledge.lost_ci[0]", minimum=0, maximum=1),
        _number(ci[1], "testqa.knowledge.lost_ci[1]", minimum=0, maximum=1),
    ]
    if lost_ci[0] > lost_ci[1]:
        raise AcceptanceError("testqa lost-answer confidence interval is reversed")
    mistakes = _integer(knowledge.get("confident_mistakes"), "testqa.knowledge.confident_mistakes")
    abstains = _integer(knowledge.get("now_abstains"), "testqa.knowledge.now_abstains")
    gained = _integer(knowledge.get("gained"), "testqa.knowledge.gained")
    lost_count = mistakes + abstains
    if lost_count > qa_n:
        raise AcceptanceError("TestQA lost-answer counts exceed the paired comparable item count")
    if round(lost_count / qa_n, 4) != lost_rate:
        raise AcceptanceError("TestQA lost-answer rate does not match its confident-mistake and abstention counts")
    if not lost_ci[0] <= lost_rate <= lost_ci[1]:
        raise AcceptanceError("TestQA lost-answer confidence interval does not contain the observed lost-answer rate")
    summaries = {}
    for role in ("reference", "littlebit"):
        role_report = _object(qa.get(role), f"testqa.{role}")
        summary = _object(role_report.get("summary"), f"testqa.{role}.summary")
        summaries[role] = {
            key: _integer(summary.get(key, 0), f"testqa.{role}.summary.{key}")
            for key in ("graded", "correct", "wrong", "unparsable", "abstained", "errors", "timeout",
                        "canary_answered", "canary_refused", "canary_errors")
        }
        scored_total = sum(summaries[role][key] for key in
                           ("correct", "wrong", "unparsable", "abstained", "timeout"))
        if scored_total != summaries[role]["graded"]:
            raise AcceptanceError(f"TestQA {role} graded count does not equal its scored verdict counts")

    truth = reports["truth_probe"]
    truth_metrics = _object(truth.get("metrics"), "truth_probe.metrics")
    truth_rows = _integer(truth_metrics.get("rows"), "truth_probe.metrics.rows", minimum=2)
    true_rows = _integer(truth_metrics.get("true_rows"), "truth_probe.metrics.true_rows", minimum=1)
    false_rows = _integer(truth_metrics.get("false_rows"), "truth_probe.metrics.false_rows", minimum=1)
    if true_rows + false_rows != truth_rows or truth_rows != provenance["truth_data"]["rows"]:
        raise AcceptanceError("truth-probe label counts do not match the fingerprinted truth-row count")
    auc_ref = _number(truth_metrics.get("reference_heldout_auc_at_probe_stage"),
                      "truth_probe reference AUROC", minimum=0, maximum=1)
    auc_lb = _number(truth_metrics.get("littlebit_heldout_auc_at_probe_stage"),
                     "truth_probe LittleBit AUROC", minimum=0, maximum=1)
    auc_drop = _number(truth_metrics.get("heldout_auc_drop_at_probe_stage"),
                       "truth_probe AUROC drop")
    if not math.isclose(auc_drop, auc_ref - auc_lb, rel_tol=0, abs_tol=1e-8):
        raise AcceptanceError("truth-probe AUROC drop does not equal reference AUROC minus LittleBit AUROC")

    return {
        "next_token": {
            "prediction_tokens": prediction_tokens, "vocabulary_size": vocabulary_size,
            "kl_ref_to_littlebit_mean": kl_mean, "kl_ref_to_littlebit_p95": kl_p95,
            "kl_ref_to_littlebit_max": kl_max, "same_top_pct": same_top,
            "reference_perplexity": fidelity_metrics.get("reference_perplexity"),
            "littlebit_perplexity": fidelity_metrics.get("littlebit_perplexity"),
            "perplexity_delta_pct": fidelity_metrics.get("perplexity_delta_pct"),
        },
        "testqa": {
            "paired_items": qa_n, "lost_rate": lost_rate, "lost_ci": lost_ci,
            "confident_mistakes": mistakes, "now_abstains": abstains, "gained": gained,
            "reference": summaries["reference"], "littlebit": summaries["littlebit"],
            "excluded_tasks": qa.get("excluded_tasks", []),
        },
        "truth_probe": {
            "rows": truth_rows, "true_rows": true_rows, "false_rows": false_rows,
            "stage": truth_metrics.get("reference_probe_best_stage"),
            "reference_heldout_auc": auc_ref, "littlebit_heldout_auc": auc_lb,
            "heldout_auc_drop": auc_drop,
            "per_stage": truth_metrics.get("per_stage", []),
        },
    }


def _score(row: dict[str, Any], thresholds: dict[str, float]) -> dict[str, Any]:
    verdict, reasons = QF.verdict(row, thresholds)
    status = {"keeps": "pass", "check": "review", "loses": "fail"}[verdict]
    return {"status": status, "component_verdict": verdict, "reasons": reasons}


def decide(checks: dict[str, dict[str, Any]]) -> tuple[str, list[str]]:
    reasons = [
        f"{name}: {reason}"
        for name, result in checks.items()
        if result["status"] != "pass"
        for reason in result.get("reasons", [])
    ]
    worst = max((result["status"] for result in checks.values()), key=CHECK_ORDER.get)
    return {"pass": "accept", "review": "review", "fail": "reject"}[worst], reasons


def build_report(reports: dict[str, dict[str, Any]], thresholds: dict[str, float],
                 input_files: dict[str, Path] | None = None) -> dict[str, Any]:
    _validate_thresholds(thresholds)
    if set(reports) != set(INPUT_SCHEMAS):
        raise AcceptanceError("exactly the fidelity, TestQA and truth-probe reports are required")
    for label, expected in INPUT_SCHEMAS.items():
        if reports[label].get("schema") != expected:
            raise AcceptanceError(f"{label} report schema must be {expected!r}")

    provenance = _validate_provenance(reports)
    metrics = _validate_metrics(reports, provenance)
    checks = {
        "next_token": _score({"next_token": {
            "kld": metrics["next_token"]["kl_ref_to_littlebit_mean"],
            "same_top": metrics["next_token"]["same_top_pct"],
        }}, thresholds),
        "testqa": _score({"knowledge": {
            "n": metrics["testqa"]["paired_items"],
            "lost_rate": metrics["testqa"]["lost_rate"],
            "lost_ci": metrics["testqa"]["lost_ci"],
            "confident_mistakes": metrics["testqa"]["confident_mistakes"],
            "now_abstains": metrics["testqa"]["now_abstains"],
        }}, thresholds),
        "truth_probe": _score({"truth": {
            "auroc_ref": metrics["truth_probe"]["reference_heldout_auc"],
            "auroc_quant": metrics["truth_probe"]["littlebit_heldout_auc"],
            "auroc_drop": metrics["truth_probe"]["heldout_auc_drop"],
        }}, thresholds),
    }

    qa_errors = sum(
        metrics["testqa"][role]["errors"] + metrics["testqa"][role]["canary_errors"]
        for role in ("reference", "littlebit")
    )
    qa_timeouts = sum(metrics["testqa"][role]["timeout"] for role in ("reference", "littlebit"))
    if qa_errors or qa_timeouts:
        checks["testqa"]["reasons"].append(
            f"TestQA recorded {qa_errors} generation errors and {qa_timeouts} timeouts; review incomplete rows"
        )
        if checks["testqa"]["status"] == "pass":
            checks["testqa"]["status"] = "review"

    provenance_reasons = [
        "the reports record a model-label match or operator assertion, not cryptographic proof that the "
        "LittleBit checkpoint was trained from these exact reference weights",
        "the Truth Probe/reference relationship is label-matched or operator-asserted; the current probe "
        "format does not carry a reference-weight fingerprint",
        "Truth Probe holdout disjointness is an operator assertion because the probe artifact has no "
        "training-row fingerprint",
    ]
    checks["provenance"] = {"status": "review", "reasons": provenance_reasons}
    checks["qualification"] = {
        "status": "review",
        "reasons": [
            "H-Neuron/CETT activity drift and classifier flag flips are not measured by the current HF LittleBit "
            "tools; this report cannot issue an accept verdict without that lane.",
            "This evidence does not qualify serving, GGUF conversion, model-family breadth, accelerator "
            "numerical correctness, or target-hardware performance.",
        ],
    }

    verdict, reasons = decide(checks)
    inputs = {}
    if input_files:
        for label, path in input_files.items():
            inputs[label] = {"path": str(path), "sha256": LF.sha256_file(path)}
    return {
        "schema": REPORT_SCHEMA,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "scope": "three-lane LittleBit candidate-quality assessment; not full deployment acceptance",
        "verdict": verdict,
        "preset": thresholds.get("preset", "custom"),
        "thresholds": {key: value for key, value in thresholds.items() if key != "preset"},
        "reasons": reasons,
        "checks": checks,
        "provenance": provenance,
        "measurements": metrics,
        "inputs": inputs,
        "unmeasured": UNMEASURED,
        "limitations": [
            "All component reports must identify the same fully hashed reference checkpoint, LittleBit checkpoint, "
            "tokenizer and pinned upstream commit.",
            "Model identity labels and operator assertions do not prove identical base weights.",
            "Truth Probe holdout disjointness remains an operator assertion until probe training-row provenance is stored.",
            "H-Neuron/CETT is an explicit blocking measurement gap; a passing three-lane metric result is review, not accept.",
        ],
    }


def markdown_report(report: dict[str, Any]) -> str:
    lines = [
        f"# LittleBit candidate-quality assessment: {report['verdict']}",
        "",
        f"Preset: {report['preset']}. This is not deployment acceptance.",
        "",
        "| Lane | Status | Measurement | Reasons |",
        "|---|---|---|---|",
    ]
    values = {
        "next_token": (
            f"mean KL {report['measurements']['next_token']['kl_ref_to_littlebit_mean']:.6f}; "
            f"top-1 {report['measurements']['next_token']['same_top_pct']:.2f}%"
        ),
        "testqa": (
            f"lost-answer rate {report['measurements']['testqa']['lost_rate']:.4f}; "
            f"paired {report['measurements']['testqa']['paired_items']}"
        ),
        "truth_probe": (
            f"AUROC {report['measurements']['truth_probe']['reference_heldout_auc']:.4f} -> "
            f"{report['measurements']['truth_probe']['littlebit_heldout_auc']:.4f}"
        ),
        "provenance": "cross-report checkpoint, tokenizer and upstream identity",
        "qualification": "remaining acceptance and deployment gaps",
    }
    for name, result in report["checks"].items():
        lines.append(
            f"| {name} | {result['status']} | {values.get(name, '-')} | "
            f"{'; '.join(result.get('reasons', [])) or '-'} |"
        )
    lines.extend(["", "## Thresholds", ""])
    for key, value in report["thresholds"].items():
        lines.append(f"- {key}: {value}")
    lines.extend(["", "## Provenance", "", "~~~json",
                  json.dumps(report["provenance"], indent=2, sort_keys=True), "~~~", "",
                  "## Measurements not supplied", ""])
    lines.extend(f"- {item}" for item in report["unmeasured"])
    lines.extend(["", "## Input reports", "", "~~~json",
                  json.dumps(report["inputs"], indent=2, sort_keys=True), "~~~", ""])
    if report["reasons"]:
        lines.extend(["## Reasons", ""] + [f"- {reason}" for reason in report["reasons"]] + [""])
    return "\n".join(lines)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Combine matched LittleBit fidelity, TestQA and Truth Probe reports without loading models."
    )
    parser.add_argument("--fidelity", required=True, help="littlebit-fidelity.json")
    parser.add_argument("--testqa", required=True, help="littlebit-testqa.json")
    parser.add_argument("--truth-transfer", required=True, help="littlebit-truth-transfer.json")
    parser.add_argument("--preset", choices=list(QF.PRESETS), default="default")
    parser.add_argument("--max-kld", type=float)
    parser.add_argument("--min-same-top", type=float)
    parser.add_argument("--max-lost", type=float)
    parser.add_argument("--max-auc-drop", type=float)
    parser.add_argument("--out", default="runs/littlebit-acceptance")
    args = parser.parse_args(argv)

    thresholds = QF.limits(
        args.preset, max_kld=args.max_kld, min_same_top=args.min_same_top,
        max_lost=args.max_lost, max_auc_drop=args.max_auc_drop,
    )
    thresholds["preset"] = args.preset

    try:
        loaded = {}
        paths = {}
        for label, source, schema in (
            ("fidelity", args.fidelity, INPUT_SCHEMAS["fidelity"]),
            ("testqa", args.testqa, INPUT_SCHEMAS["testqa"]),
            ("truth_probe", args.truth_transfer, INPUT_SCHEMAS["truth_probe"]),
        ):
            loaded[label], paths[label] = load_report(source, schema)
        report = build_report(loaded, thresholds, paths)
    except (AcceptanceError, OSError, ValueError) as exc:
        print(f"LittleBit acceptance input rejected: {exc}", file=sys.stderr)
        return 1

    output = Path(args.out).expanduser().resolve()
    output.mkdir(parents=True, exist_ok=True)
    json_path = output / "littlebit-acceptance.json"
    markdown_path = output / "littlebit-acceptance.md"
    json_path.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    markdown_path.write_text(markdown_report(report), encoding="utf-8")
    print(markdown_report(report))
    return {"accept": 0, "reject": 1, "review": 2}[report["verdict"]]


if __name__ == "__main__":
    sys.exit(main())
