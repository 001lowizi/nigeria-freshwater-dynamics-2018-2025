"""Baseline supervised model for the pilot classification (Task 24).

A single, fully documented Random Forest configuration - one fit, one seed,
no tuning loop - so the pilot result is reproducible byte-for-byte on the
same inputs. The model is only ever reached through
``pilot.classification.adequacy``, which refuses to permit a fit when the
independent reference evidence or the per-class dry-window evidence is
missing; nothing in this module may be used to manufacture labels.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Sequence

import numpy as np

from pilot.processing.errors import ProcessingError

#: Fixed seed for every stochastic step (window end date, 2018-03-31).
RANDOM_SEED = 20180331

#: Minimum samples a single class must contribute to the training split
#: before a fit is attempted at all (mirrors the sampling requirements).
MIN_TRAIN_SAMPLES_PER_CLASS = 30


@dataclass(frozen=True)
class RandomForestConfig:
    """Frozen baseline hyperparameters - documented, never tuned here."""

    n_estimators: int = 500
    criterion: str = "gini"
    max_depth: int | None = None
    min_samples_leaf: int = 1
    max_features: str = "sqrt"
    bootstrap: bool = True
    n_jobs: int = 1
    random_state: int = RANDOM_SEED

    def to_dict(self) -> dict:
        return asdict(self)


def fit_random_forest(
    x_train: np.ndarray,
    y_train: np.ndarray,
    *,
    feature_names: Sequence[str],
    config: RandomForestConfig | None = None,
):
    """Fit the frozen baseline Random Forest; raises on unusable input.

    ``x_train`` must be (n_samples, n_features) finite float64 and
    ``y_train`` (n_samples,) integer class codes. At least two classes and
    ``MIN_TRAIN_SAMPLES_PER_CLASS`` samples for every class are required -
    below that the fit is refused rather than reported as a result.
    """
    config = config or RandomForestConfig()
    x_train = np.asarray(x_train, dtype=np.float64)
    y_train = np.asarray(y_train)
    if x_train.ndim != 2 or y_train.ndim != 1:
        raise ProcessingError(
            f"Expected a 2-D feature matrix and 1-D label vector, got "
            f"{x_train.shape} and {y_train.shape}."
        )
    if x_train.shape[0] != y_train.shape[0]:
        raise ProcessingError(
            f"Feature rows ({x_train.shape[0]}) and labels ({y_train.shape[0]}) "
            "disagree."
        )
    if x_train.shape[1] != len(feature_names):
        raise ProcessingError(
            f"Feature matrix has {x_train.shape[1]} columns but "
            f"{len(feature_names)} names were declared."
        )
    if not np.isfinite(x_train).all():
        raise ProcessingError("Feature matrix contains non-finite values.")
    classes, counts = np.unique(y_train, return_counts=True)
    if classes.size < 2:
        raise ProcessingError(
            f"Only one class {classes.tolist()} present; a supervised fit "
            "needs at least two."
        )
    short = {
        int(code): int(count)
        for code, count in zip(classes, counts)
        if count < MIN_TRAIN_SAMPLES_PER_CLASS
    }
    if short:
        raise ProcessingError(
            "Classes below the minimum training sample count "
            f"({MIN_TRAIN_SAMPLES_PER_CLASS}): {short}. Refusing to fit."
        )

    from sklearn.ensemble import RandomForestClassifier

    model = RandomForestClassifier(
        n_estimators=config.n_estimators,
        criterion=config.criterion,
        max_depth=config.max_depth,
        min_samples_leaf=config.min_samples_leaf,
        max_features=config.max_features,
        bootstrap=config.bootstrap,
        n_jobs=config.n_jobs,
        random_state=config.random_state,
    )
    model.fit(x_train, y_train)
    return model


def predict_block(model, x: np.ndarray, *, chunk: int = 65_536) -> tuple[np.ndarray, np.ndarray]:
    """Predict class codes and per-pixel probability for a feature matrix.

    Returns ``(codes, probability)`` as float64 arrays of shape (n,) where
    ``probability`` is the forest's mean class probability for the predicted
    class (documented as an uncalibrated impurity-based importance output,
    not a calibrated confidence).
    """
    x = np.asarray(x, dtype=np.float64)
    codes = np.empty(x.shape[0], dtype=np.int64)
    probability = np.empty(x.shape[0], dtype=np.float64)
    for start in range(0, x.shape[0], chunk):
        stop = min(start + chunk, x.shape[0])
        block = x[start:stop]
        pred = model.predict(block)
        proba = model.predict_proba(block)
        chosen = np.argmax(proba, axis=1)
        codes[start:stop] = pred
        probability[start:stop] = proba[np.arange(stop - start), chosen]
    return codes, probability


def model_manifest(model, config: RandomForestConfig, feature_names: Sequence[str]) -> dict:
    """Serializable description of a fitted forest for provenance records."""
    import sklearn

    return {
        "estimator": "sklearn.ensemble.RandomForestClassifier",
        "sklearn_version": sklearn.__version__,
        "parameters": config.to_dict(),
        "feature_names": list(feature_names),
        "classes": [int(code) for code in model.classes_],
        "n_estimators_fitted": int(model.n_estimators),
        "random_state": config.random_state,
        "note": (
            "Fitted only after pilot.classification.adequacy permitted the "
            "fit; probabilities are uncalibrated impurity-based outputs."
        ),
    }
