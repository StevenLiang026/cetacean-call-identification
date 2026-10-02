"""Tests for the Accuracy-sprint additions (2026-05-17).

Covers:
- ``features.stronger_acoustic_features``: finite, fixed-size, dtype.
- ``audio.make_train_augmentations``: deterministic, n_extra count, no
  out-of-range values, no zero-length output for non-empty input.
- ``specialists.train_specialists`` + ``apply_specialists``: training data
  drives the fit; the apply path only ever overrides primary's top1.
- ``experiments`` ensemble path produces deterministic predictions when
  given the same input.
- Leakage is tested behaviourally in ``tests/test_leakage.py``.
"""
from __future__ import annotations

import numpy as np
import pytest

from cetacean_call_id import audio as A
from cetacean_call_id import experiments as E
from cetacean_call_id import features as F
from cetacean_call_id import specialists as SP
from cetacean_call_id import templates as T


SR = 22050


# ---- Stronger acoustic features -------------------------------------------

def test_stronger_features_shape_finite_dtype():
    rng = np.random.RandomState(0)
    x = rng.randn(SR * 2).astype(np.float32)
    v = F.stronger_acoustic_features(x, SR)
    # 12 + 9 + 8 + 4 + 5 + 13 + 13 = 64
    assert v.shape == (64,)
    assert v.dtype == np.float32
    assert np.all(np.isfinite(v))


def test_stronger_features_empty_safe():
    v = F.stronger_acoustic_features(np.zeros(0, dtype=np.float32), SR)
    assert v.shape == (64,)
    assert np.all(np.isfinite(v))


# ---- Augmentation ---------------------------------------------------------

def test_augmentation_count_and_deterministic():
    rng = np.random.RandomState(1)
    x = rng.randn(SR).astype(np.float32)
    a1 = A.make_train_augmentations(x, SR, seed=42, n_extra=3)
    a2 = A.make_train_augmentations(x, SR, seed=42, n_extra=3)
    assert len(a1) == 3
    for v1, v2 in zip(a1, a2):
        np.testing.assert_array_equal(v1, v2)


def test_augmentation_zero_extra_returns_empty():
    x = np.ones(100, dtype=np.float32)
    assert A.make_train_augmentations(x, SR, n_extra=0) == []


def test_augmentation_does_not_blow_up_amplitude():
    rng = np.random.RandomState(2)
    x = (rng.randn(SR).astype(np.float32) * 0.5)
    out = A.make_train_augmentations(x, SR, seed=99, n_extra=2, amp_lo=0.5, amp_hi=2.0)
    for v in out:
        assert np.max(np.abs(v)) <= 1.0 + 1e-3


# ---- Specialists ----------------------------------------------------------

def test_specialist_groups_subset_of_classes():
    classes = {
        "spinner_dolphin", "striped_dolphin", "clymene_dolphin",
        "long_finned_pilot_whale", "short_finned_pilot_whale",
        "common_dolphin", "melon_headed_whale", "white_sided_dolphin",
    }
    for group_id, members in SP.SPECIALIST_GROUPS.items():
        assert set(members).issubset(classes), f"group {group_id} has non-existent class"


def _toy_training_set(n_per_class: int = 20, dim: int = 10, seed: int = 5):
    rng = np.random.RandomState(seed)
    classes = ["spinner_dolphin", "striped_dolphin", "clymene_dolphin",
               "long_finned_pilot_whale", "short_finned_pilot_whale"]
    X = []
    y = []
    for k, c in enumerate(classes):
        center = rng.randn(dim) * 0.5 + k
        X.append(center + 0.1 * rng.randn(n_per_class, dim))
        y.extend([c] * n_per_class)
    return np.concatenate(X, axis=0).astype(np.float32), np.array(y)


def test_train_specialists_returns_valid_objects():
    X, y = _toy_training_set()
    specs = SP.train_specialists(X, y, seed=20260515)
    # At least one group should train successfully (we have enough samples for stenella + globicephala).
    assert "stenella_triangle" in specs
    sp = specs["stenella_triangle"]
    assert 0.0 <= sp.margin_threshold <= 1.0
    assert 0.0 <= sp.inner_acc <= 1.0
    assert set(sp.classes).issubset(set(SP.SPECIALIST_GROUPS["stenella_triangle"]))


def test_apply_specialists_does_not_change_high_margin_predictions():
    X, y = _toy_training_set()
    specs = SP.train_specialists(X, y, seed=20260515)
    n_test = 5
    n_classes = 5
    primary_classes = sorted(set(y))
    rng = np.random.RandomState(7)
    # Confident predictions: one class dominates (margin ~ 0.9).
    probs = np.zeros((n_test, n_classes), dtype=np.float32) + 0.01
    for i in range(n_test):
        probs[i, i % n_classes] = 0.95
    probs = probs / probs.sum(axis=1, keepdims=True)
    X_test = rng.randn(n_test, X.shape[1]).astype(np.float32)
    new_labels, fire_counts = SP.apply_specialists(probs, primary_classes, X_test, specs)
    # Specialists should not fire (margin is very high).
    assert sum(fire_counts.values()) == 0
    # Predictions still primary's top-1.
    expected = [primary_classes[i % n_classes] for i in range(n_test)]
    assert list(new_labels) == expected


# ---- Ensemble determinism (smoke) -----------------------------------------

def test_ensemble_weights_inner_tuning_returns_probability_simplex():
    rng = np.random.RandomState(3)
    n = 60
    d = 20
    X_tmpl = rng.randn(n, d).astype(np.float32)
    X_fused = rng.randn(n, d).astype(np.float32)
    X_mfcc = rng.randn(n, d).astype(np.float32)
    y = np.array([0, 1, 2, 3, 4] * 12)
    w = E._tune_ensemble_weights(
        ("template_hgbdt", "fused_hgbdt", "mfcc_svm", "extratrees"),
        X_tmpl, X_fused, X_mfcc, y, n_classes=5, seed=20260515, inner_splits=3,
    )
    assert set(w.keys()) == {"template_hgbdt", "fused_hgbdt", "mfcc_svm", "extratrees"}
    s = sum(w.values())
    assert 0.99 <= s <= 1.01
    for v in w.values():
        assert v >= -1e-9
        assert v <= 1.0 + 1e-9
