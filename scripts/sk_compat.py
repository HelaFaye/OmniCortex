"""scikit-learn compatibility for the sparse (L1) classifiers.

scikit-learn 1.8 deprecated ``LogisticRegression(penalty=...)`` and 1.10
removed it: L1 versus L2 is now chosen with ``l1_ratio`` (1.0 = L1, 0.0 = L2).
The same releases deprecate ``C`` in favour of ``alpha`` (``alpha = 1 / C``),
with ``C`` going away in 1.14. ``logistic_regression`` builds the estimator
with whichever arguments the installed version accepts, so classifier.py,
cv.py and task_neurons.py keep their ``--penalty`` and ``--C`` flags on every
scikit-learn from 1.4 on.
"""
from __future__ import annotations

import inspect
import warnings

PENALTY_L1_RATIO = {"l1": 1.0, "l2": 0.0}


def lr_kwargs(params, penalty: str, C: float) -> dict:
    """The keyword arguments for ``penalty`` and ``C``, given the names that
    the installed ``LogisticRegression.__init__`` accepts."""
    if penalty not in PENALTY_L1_RATIO:
        raise ValueError(f"penalty must be l1 or l2, not {penalty!r}")
    if C <= 0:
        raise ValueError(f"C must be positive, not {C!r}")
    params = set(params)
    if "penalty" in params:
        kw = {"penalty": penalty}
    else:
        kw = {"l1_ratio": PENALTY_L1_RATIO[penalty]}
    if "C" in params:
        kw["C"] = C
    elif "alpha" in params:
        kw["alpha"] = 1.0 / C
    else:
        raise RuntimeError("this scikit-learn's LogisticRegression takes "
                           "neither C nor alpha")
    return kw


def logistic_regression(penalty: str = "l1", C: float = 1.0, **kwargs):
    from sklearn.linear_model import LogisticRegression
    params = inspect.signature(LogisticRegression.__init__).parameters
    kw = lr_kwargs(params, penalty, C)
    kw.update(kwargs)
    with warnings.catch_warnings():
        # 1.8-1.13 warn that penalty is deprecated or that C will go; the
        # arguments above are the ones those versions document.
        warnings.filterwarnings("ignore", category=FutureWarning,
                                module=r"sklearn\.")
        return LogisticRegression(**kw)
