"""Accuracy assessment for the pilot classification (Task 24).

Pure-numpy confusion-matrix and per-class metrics so the numbers in the
report are computed by tested code, never by hand. Metrics are only ever
computed on a **held-out, spatially separated** validation split; the caller
is responsible for producing that split with
``pilot.classification.samples.spatial_partition``.
"""

from __future__ import annotations

from typing import Mapping, Sequence

import numpy as np


def confusion_matrix(
    y_true: Sequence[int], y_pred: Sequence[int], *, labels: Sequence[int]
) -> np.ndarray:
    """Square confusion matrix with rows = reference, columns = prediction."""
    labels = list(labels)
    index = {label: position for position, label in enumerate(labels)}
    matrix = np.zeros((len(labels), len(labels)), dtype=np.int64)
    true_array = np.asarray(y_true, dtype=np.int64)
    pred_array = np.asarray(y_pred, dtype=np.int64)
    if true_array.shape != pred_array.shape:
        raise ValueError(
            f"Reference ({true_array.shape}) and predicted ({pred_array.shape}) "
            "lengths differ."
        )
    for truth, prediction in zip(true_array, pred_array):
        if int(truth) not in index or int(prediction) not in index:
            raise ValueError(
                f"Class outside the declared labels: truth={truth}, "
                f"prediction={prediction}."
            )
        matrix[index[int(truth)], index[int(prediction)]] += 1
    return matrix


def per_class_metrics(matrix: np.ndarray, *, labels: Sequence[int]) -> list[dict]:
    """Producer's/user's accuracy, F1 and support for each label row."""
    labels = list(labels)
    if matrix.shape != (len(labels), len(labels)):
        raise ValueError("Matrix shape does not match the label list.")
    rows: list[dict] = []
    for position, label in enumerate(labels):
        reference_total = int(matrix[position].sum())
        predicted_total = int(matrix[:, position].sum())
        correct = int(matrix[position, position])
        precision = correct / predicted_total if predicted_total else None
        recall = correct / reference_total if reference_total else None
        f1 = (
            2 * precision * recall / (precision + recall)
            if precision and recall
            else None
        )
        rows.append(
            {
                "class_code": int(label),
                "support": reference_total,
                "correct": correct,
                "producer_accuracy_recall": recall,
                "user_accuracy_precision": precision,
                "f1": f1,
            }
        )
    return rows


def overall_accuracy(matrix: np.ndarray) -> float | None:
    total = int(matrix.sum())
    if not total:
        return None
    return float(np.trace(matrix)) / total


def accuracy_report(
    y_true: Sequence[int], y_pred: Sequence[int], *, labels: Sequence[int]
) -> Mapping[str, object]:
    """Confusion matrix plus per-class and overall accuracy as a dict."""
    matrix = confusion_matrix(y_true, y_pred, labels=labels)
    return {
        "labels": [int(label) for label in labels],
        "confusion_matrix": matrix.tolist(),
        "confusion_matrix_layout": "rows = reference, columns = predicted",
        "overall_accuracy": overall_accuracy(matrix),
        "n_validated": int(matrix.sum()),
        "per_class": per_class_metrics(matrix, labels=labels),
    }
