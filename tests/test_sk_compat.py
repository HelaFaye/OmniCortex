"""LogisticRegression arguments across scikit-learn versions (audit finding:
scikit-learn 1.10 removed penalty=, which broke the sparse classifier)."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import sk_compat  # noqa: E402


def test_old_api_keeps_penalty_and_C():
    assert sk_compat.lr_kwargs({"self", "penalty", "C", "l1_ratio"}, "l1", 2.0) == {
        "penalty": "l1", "C": 2.0}


def test_api_without_penalty_uses_l1_ratio():
    assert sk_compat.lr_kwargs({"self", "C", "l1_ratio"}, "l1", 2.0) == {
        "l1_ratio": 1.0, "C": 2.0}
    assert sk_compat.lr_kwargs({"self", "C", "l1_ratio"}, "l2", 2.0) == {
        "l1_ratio": 0.0, "C": 2.0}


def test_api_without_C_uses_alpha():
    assert sk_compat.lr_kwargs({"self", "alpha", "l1_ratio"}, "l1", 4.0) == {
        "l1_ratio": 1.0, "alpha": 0.25}


@pytest.mark.parametrize("penalty,C", [("elasticnet", 1.0), ("l1", 0.0)])
def test_bad_values_are_refused(penalty, C):
    with pytest.raises(ValueError):
        sk_compat.lr_kwargs({"penalty", "C"}, penalty, C)


def test_installed_sklearn_fits_a_sparse_model():
    pytest.importorskip("sklearn")
    import numpy as np
    rng = np.random.default_rng(0)
    X = rng.normal(size=(200, 20))
    y = (X[:, 0] + 0.1 * rng.normal(size=200) > 0).astype(int)
    clf = sk_compat.logistic_regression("l1", 0.1, solver="liblinear",
                                        max_iter=2000).fit(X, y)
    nonzero = int((clf.coef_ != 0).sum())
    assert 1 <= nonzero < 20
