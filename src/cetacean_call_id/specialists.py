"""Pairwise / group specialists used to refine primary classifier predictions.

Each specialist is **fold-local**: it is trained on the training-fold subset
of one or more classes, and is only consulted at inference when the primary
classifier is uncertain about a known confusion group.

Trigger contract (enforced by ``apply_specialists``):

  - Specialist for group G fires on a test sample iff
      primary's top-1 class ∈ G
      AND primary's (top1_prob - top2_prob) < threshold[G]
    where ``threshold[G]`` was chosen on an **inner** validation split of
    the training fold (never on the test fold).

  - When fired, the specialist returns its own predicted class (restricted
    to G). That class replaces the primary's top-1 prediction.

Specialists are fitted on the training fold only. ``tests/test_leakage.py``
checks that the inputs of ``train_specialists`` and of every classifier fit
come from the training fold; a selection made on test data, such as a
threshold, is outside what that test can detect.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.model_selection import StratifiedKFold
from sklearn.preprocessing import LabelEncoder, StandardScaler


# Confusion groups derived from `outputs/reports/accuracy_gap_analysis.md`.
SPECIALIST_GROUPS: dict[str, list[str]] = {
    "stenella_triangle": ["clymene_dolphin", "spinner_dolphin", "striped_dolphin"],
    "globicephala_pair": ["long_finned_pilot_whale", "short_finned_pilot_whale"],
    "common_vs_striped": ["common_dolphin", "striped_dolphin"],
    "long_vs_melon":     ["long_finned_pilot_whale", "melon_headed_whale"],
    "white_vs_clymene":  ["white_sided_dolphin", "clymene_dolphin"],
    "white_vs_spinner":  ["white_sided_dolphin", "spinner_dolphin"],
}


@dataclass
class TrainedSpecialist:
    group_id: str
    classes: list[str]
    label_encoder: LabelEncoder
    scaler: StandardScaler
    classifier: HistGradientBoostingClassifier
    margin_threshold: float        # fired if (top1 - top2) < threshold
    inner_acc: float               # accuracy on inner-validation split


def _select_group_indices(y_train: np.ndarray, group_classes: list[str]) -> np.ndarray:
    return np.where(np.isin(y_train, group_classes))[0]


def train_specialists(
    X_train: np.ndarray,
    y_train: np.ndarray,
    primary_train_top1_probs: np.ndarray | None = None,
    *,
    seed: int = 20260515,
    inner_splits: int = 3,
    margin_candidates: tuple[float, ...] = (0.05, 0.10, 0.15, 0.20, 0.30, 0.50),
) -> dict[str, TrainedSpecialist]:
    """Train one specialist per group in ``SPECIALIST_GROUPS``.

    For each group:
      1. Restrict ``X_train``, ``y_train`` to samples in that group.
      2. Fit a `HistGradientBoostingClassifier(random_state=seed)` on the
         restricted training data (after `StandardScaler`).
      3. Run an inner 3-fold CV on the same restricted training data to
         estimate the specialist's accuracy AND to pick the margin threshold
         (the threshold under which the specialist should be preferred over
         the primary).

    No reference to test-fold data is allowed.
    """
    specialists: dict[str, TrainedSpecialist] = {}
    rng = np.random.default_rng(seed)
    for group_id, group_classes in SPECIALIST_GROUPS.items():
        idx = _select_group_indices(y_train, group_classes)
        # Need at least two classes and enough samples per class for inner CV.
        sub_X = X_train[idx]
        sub_y = y_train[idx]
        present = sorted(set(sub_y.tolist()))
        if len(present) < 2:
            continue
        min_per_class = min(int((sub_y == c).sum()) for c in present)
        if min_per_class < inner_splits + 1:
            continue
        le = LabelEncoder().fit(present)
        sub_y_i = le.transform(sub_y)
        # Inner-split based threshold pick (does NOT touch test fold)
        skf = StratifiedKFold(n_splits=inner_splits, shuffle=True, random_state=seed)
        # Aggregate margin / correctness statistics across inner folds.
        all_margins: list[float] = []
        all_correct: list[int] = []
        for inner_train_idx, inner_val_idx in skf.split(sub_X, sub_y_i):
            scaler = StandardScaler().fit(sub_X[inner_train_idx])
            X_it = scaler.transform(sub_X[inner_train_idx])
            X_iv = scaler.transform(sub_X[inner_val_idx])
            clf = HistGradientBoostingClassifier(
                max_iter=150, learning_rate=0.08, random_state=seed,
            )
            clf.fit(X_it, sub_y_i[inner_train_idx])
            probs = clf.predict_proba(X_iv)
            sorted_p = -np.sort(-probs, axis=1)
            top1 = sorted_p[:, 0]
            top2 = sorted_p[:, 1] if sorted_p.shape[1] > 1 else np.zeros_like(top1)
            margins = top1 - top2
            preds = clf.predict(X_iv)
            correct = (preds == sub_y_i[inner_val_idx]).astype(int)
            all_margins.extend(margins.tolist())
            all_correct.extend(correct.tolist())

        margins_arr = np.array(all_margins, dtype=np.float32)
        correct_arr = np.array(all_correct, dtype=np.int32)
        # Pick the margin threshold maximising specialist accuracy at fired
        # samples (i.e., for samples whose margin < threshold, the specialist's
        # accuracy on those samples is high). Bounded below by 0.05 to avoid
        # trivially firing on everything.
        best_thresh = float(margin_candidates[0])
        best_score = -1.0
        for thr in margin_candidates:
            fired = margins_arr < thr
            if fired.sum() < max(2, len(margin_candidates)):
                continue
            sub_acc = float(correct_arr[fired].mean())
            # Reward both accuracy and fire-rate (so the specialist is
            # actually useful), but accuracy dominates.
            score = sub_acc + 0.05 * (fired.mean())
            if score > best_score:
                best_score = score
                best_thresh = thr
        # If no threshold ever fired enough, default to the most permissive.
        if best_score < 0:
            best_thresh = float(max(margin_candidates))

        # Fit a single specialist on the FULL training subset (no inner split).
        full_scaler = StandardScaler().fit(sub_X)
        full_X = full_scaler.transform(sub_X)
        full_clf = HistGradientBoostingClassifier(
            max_iter=200, learning_rate=0.08, random_state=seed,
        )
        full_clf.fit(full_X, sub_y_i)
        inner_acc = float(np.mean(all_correct)) if all_correct else 0.0
        specialists[group_id] = TrainedSpecialist(
            group_id=group_id,
            classes=present,
            label_encoder=le,
            scaler=full_scaler,
            classifier=full_clf,
            margin_threshold=best_thresh,
            inner_acc=inner_acc,
        )
    return specialists


def apply_specialists(
    primary_probs: np.ndarray,
    primary_classes: list[str],
    X_test: np.ndarray,
    specialists: dict[str, TrainedSpecialist],
) -> tuple[np.ndarray, dict[str, int]]:
    """Refine primary predictions using specialists.

    For each test sample:
      - Get primary top-1, top-2, margin = top1_prob - top2_prob.
      - Find the first group whose set contains primary's top-1 class.
      - If margin < specialist[group].margin_threshold, ask the specialist
        for a prediction restricted to the group; use that class.
      - Otherwise keep the primary's top-1.

    Returns the new predicted-class labels and a dict counting how often
    each specialist fired.
    """
    sorted_idx = np.argsort(-primary_probs, axis=1)
    top1_idx = sorted_idx[:, 0]
    top2_idx = sorted_idx[:, 1] if sorted_idx.shape[1] > 1 else sorted_idx[:, 0]
    top1_prob = primary_probs[np.arange(primary_probs.shape[0]), top1_idx]
    top2_prob = primary_probs[np.arange(primary_probs.shape[0]), top2_idx]
    margins = top1_prob - top2_prob
    final_labels = np.array([primary_classes[i] for i in top1_idx])
    fire_counts: dict[str, int] = {g: 0 for g in specialists.keys()}

    for i in range(primary_probs.shape[0]):
        primary_pred = primary_classes[top1_idx[i]]
        primary_pred2 = primary_classes[top2_idx[i]]
        # First specialist whose group contains primary's top-1.
        chosen_group: str | None = None
        for group_id, sp in specialists.items():
            if primary_pred in sp.classes:
                chosen_group = group_id
                break
        if chosen_group is None:
            continue
        sp = specialists[chosen_group]
        if margins[i] >= sp.margin_threshold:
            continue
        # Also require that BOTH top1 and top2 lie within the group — this
        # is a stronger gate that avoids overriding when the primary's
        # alternate is from an unrelated class.
        if primary_pred2 not in sp.classes:
            continue
        # Specialist inference.
        x = X_test[i: i + 1]
        x_s = sp.scaler.transform(x)
        sp_pred_i = int(sp.classifier.predict(x_s)[0])
        sp_pred = sp.label_encoder.inverse_transform(np.array([sp_pred_i]))[0]
        final_labels[i] = sp_pred
        fire_counts[chosen_group] += 1
    return final_labels, fire_counts
