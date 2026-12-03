"""Deterministic tests for LittleBit next-token fidelity accounting."""

import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import littlebit_fidelity as LF  # noqa: E402


def _log_probs(rows):
    values = np.asarray(rows, dtype=np.float64)
    maxes = values.max(axis=-1, keepdims=True)
    shifted = values - maxes
    return shifted - np.log(np.exp(shifted).sum(axis=-1, keepdims=True))


def test_identical_distributions_have_zero_kl_and_full_top1_agreement():
    ref = _log_probs([[3.0, 1.0, -1.0], [0.0, 2.0, 1.0]])
    metrics = LF.compare_log_probabilities(ref, ref.copy(), np.array([0, 1]))
    assert metrics["prediction_tokens"] == 2
    assert metrics["vocabulary_size"] == 3
    assert metrics["kl_ref_to_littlebit_mean"] == pytest.approx(0.0, abs=1e-12)
    assert metrics["same_top_pct"] == 100.0
    assert metrics["reference_perplexity"] == pytest.approx(metrics["littlebit_perplexity"])


def test_distribution_change_reports_forward_kl_top1_and_ppl():
    ref = _log_probs([[5.0, 1.0, 0.0], [0.0, 5.0, 1.0]])
    quant = _log_probs([[1.0, 5.0, 0.0], [0.0, 1.0, 5.0]])
    metrics = LF.compare_log_probabilities(ref, quant, np.array([0, 1]))
    assert metrics["kl_ref_to_littlebit_mean"] > 0
    assert metrics["same_top_pct"] == 0
    assert metrics["littlebit_mean_nll"] > metrics["reference_mean_nll"]
    assert metrics["perplexity_delta_pct"] > 0


@pytest.mark.parametrize(
    "ref,quant,targets",
    [
        (np.ones((2, 3)), np.ones((2, 4)), np.array([0, 1])),
        (np.ones((2, 3)), np.ones((2, 3)), np.array([0])),
        (np.ones((0, 3)), np.ones((0, 3)), np.array([], dtype=int)),
        (np.array([[0.0, np.nan]]), np.array([[0.0, -1.0]]), np.array([0])),
        (np.zeros((1, 2)), np.zeros((1, 2)), np.array([2])),
    ],
)
def test_distribution_comparison_rejects_invalid_shapes_or_values(ref, quant, targets):
    with pytest.raises(ValueError):
        LF.compare_log_probabilities(ref, quant, targets)


def test_check_architecture_requires_the_same_model_family_and_dimensions():
    ref = {"model_type": "llama", "vocab_size": 32000, "hidden_size": 4096}
    good = {"model_type": "llama", "vocab_size": 32000, "hidden_size": 4096, "eff_bit": 0.5}
    assert LF.check_architecture(ref, good) == {
        "model_type": "llama", "vocab_size": 32000, "hidden_size": 4096,
    }
    with pytest.raises(LF.FidelityError, match="vocab_size"):
        LF.check_architecture(ref, {**good, "vocab_size": 151936})
    with pytest.raises(LF.FidelityError, match="model_type"):
        LF.check_architecture(ref, {**good, "model_type": "qwen2"})


def test_base_model_identity_matches_metadata_when_available(tmp_path):
    root = tmp_path / "littlebit"
    root.mkdir()
    reference = {"_name_or_path": "org/base-model"}
    quant = {"_name_or_path": "other-name"}
    (root / "base_model.json").write_text('{"model_id":"org/base-model"}')
    result = LF.check_base_model_identity(reference, root, quant, assume_same=False)
    assert result["status"] == "identity-labels-match-not-weight-verified"
    assert result["reference_identity"] == result["littlebit_identity"] == "org/base-model"


def test_base_model_identity_requires_explicit_assertion_when_unknown_or_mismatched(tmp_path):
    root = tmp_path / "littlebit"
    root.mkdir()
    with pytest.raises(LF.FidelityError, match="same base weights"):
        LF.check_base_model_identity({"model_type": "llama"}, root, {}, assume_same=False)
    result = LF.check_base_model_identity(
        {"_name_or_path": "org/base-a"}, root, {"_name_or_path": "org/base-b"}, assume_same=True
    )
    assert result["status"] == "operator-asserted"
    assert result["reference_identity"] == "org/base-a"
    assert result["littlebit_identity"] == "org/base-b"


def test_load_text_sequences_uses_a_stable_token_limit(tmp_path):
    class FakeTokenizer:
        def encode(self, text, **kwargs):
            return list(range(1, min(len(text.split()) + 1, kwargs["max_length"]) + 1))

    source = tmp_path / "texts.txt"
    source.write_text("one two three four\n\nfive six seven\n")
    sequences, info = LF.load_text_sequences(
        FakeTokenizer(), source, max_tokens=4, max_sequence_length=8
    )
    assert sequences == [[1, 2, 3, 4, 5]]
    assert info["prediction_tokens"] == 4
    assert info["sequences"] == 1
    assert len(info["text_file_sha256"]) == 64
    assert len(info["token_ids_sha256"]) == 64


def test_safe_tensor_shards_rejects_pickle_fallback(tmp_path):
    (tmp_path / "config.json").write_text('{"model_type":"llama"}')
    (tmp_path / "pytorch_model.bin").write_bytes(b"not loaded")
    with pytest.raises(LF.FidelityError, match="does not load pickle"):
        LF.safe_tensor_shards(tmp_path)


def test_remote_model_code_requires_explicit_operator_opt_in():
    with pytest.raises(LF.FidelityError, match="trust_remote_code=True"):
        LF.require_remote_code_opt_in(False)
    assert LF.require_remote_code_opt_in(True) is None


def test_fidelity_schema_is_marked_as_preliminary_not_acceptance_gate():
    assert LF.REPORT_SCHEMA == "omnicortex-littlebit-fidelity/1"
    assert LF.REPORT_SCHEMA != "omnicortex-quant-fidelity/1"
