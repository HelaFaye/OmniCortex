"""Tests for LittleBit Truth Probe transfer without model downloads."""

import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import littlebit_truth_transfer as LT  # noqa: E402


class FakeProbe:
    stages = ["layer.0", "layer.1"]
    auc = [0.95, 0.80]
    best = 0
    meta = {"model": "org/reference", "backend": "hf"}

    coef = [np.array([1.0], dtype=np.float32), np.array([1.0], dtype=np.float32)]
    mean = [np.array([0.0], dtype=np.float32), np.array([0.0], dtype=np.float32)]
    std = [np.array([1.0], dtype=np.float32), np.array([1.0], dtype=np.float32)]

    def p(self, index, vector):
        value = float(np.asarray(vector).reshape(-1)[0])
        return 1.0 / (1.0 + np.exp(-value))


def test_transfer_metrics_keeps_reference_probe_fixed_and_measures_auc_drop():
    probe = FakeProbe()
    labels = np.array([0, 0, 1, 1], dtype=np.int64)
    reference = [
        [np.array([-2.0]), np.array([-1.0])],
        [np.array([-1.0]), np.array([-0.5])],
        [np.array([1.0]), np.array([0.5])],
        [np.array([2.0]), np.array([1.0])],
    ]
    littlebit = [
        [np.array([2.0]), np.array([-1.0])],
        [np.array([1.0]), np.array([-0.5])],
        [np.array([-1.0]), np.array([0.5])],
        [np.array([-2.0]), np.array([1.0])],
    ]
    result = LT.transfer_metrics(probe, reference, littlebit, labels)

    assert result["rows"] == 4
    assert result["reference_heldout_auc_at_probe_stage"] == 1.0
    assert result["littlebit_heldout_auc_at_probe_stage"] == 0.0
    assert result["heldout_auc_drop_at_probe_stage"] == 1.0
    assert result["best_eligible_littlebit_stage"] == "layer.1"
    assert [row["stage"] for row in result["per_stage"]] == probe.stages


@pytest.mark.parametrize(
    "reference,littlebit,labels",
    [
        ([], [], np.array([], dtype=int)),
        ([[np.array([1.0])]], [], np.array([1])),
        ([[np.array([1.0])]], [[np.array([1.0])]], np.array([1])),
    ],
)
def test_transfer_metrics_rejects_empty_or_one_class_data(reference, littlebit, labels):
    with pytest.raises(LT.TruthTransferError):
        LT.transfer_metrics(FakeProbe(), reference, littlebit, labels)


def test_scores_rejects_feature_stage_count_mismatch():
    with pytest.raises(LT.TruthTransferError, match="stages"):
        LT._scores(FakeProbe(), [[np.array([1.0])]], np.array([1]))


def test_probe_reference_label_match_is_not_weight_verification():
    result = LT._origin_status(FakeProbe(), {"_name_or_path": "org/reference"}, False)
    assert result["status"] == "probe-model-label-matches-reference-not-weight-verified"


def test_probe_reference_requires_operator_assertion_when_labels_differ():
    with pytest.raises(LT.TruthTransferError, match="assume-probe-reference"):
        LT._origin_status(FakeProbe(), {"_name_or_path": "org/other"}, False)
    result = LT._origin_status(FakeProbe(), {"_name_or_path": "org/other"}, True)
    assert result["status"] == "operator-asserted"


def test_truth_source_fingerprint_hashes_every_jsonl_in_folder(tmp_path):
    (tmp_path / "b.jsonl").write_text('{"statement":"b","label":true}\n')
    (tmp_path / "a.jsonl").write_text('{"statement":"a","label":false}\n')
    (tmp_path / "ignore.txt").write_text("not a JSONL file")
    report = LT.truth_source_fingerprint(tmp_path)
    assert [entry["path"] for entry in report["files"]] == ["a.jsonl", "b.jsonl"]
    assert len(report["source_sha256"]) == 64
    assert all(len(entry["sha256"]) == 64 for entry in report["files"])


def test_truth_source_fingerprint_rejects_empty_directory(tmp_path):
    with pytest.raises(LT.TruthTransferError, match="no JSONL"):
        LT.truth_source_fingerprint(tmp_path)
