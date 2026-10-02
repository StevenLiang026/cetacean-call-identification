"""Tests for the multi-template library.

Coverage:
- ``build_class_templates`` returns K templates per class (or fewer if N < K).
- Template selection is deterministic and reproducible.
- Class ordering follows ``sorted(labels)``.
- Templates are L2-normalized.
- Feature vector shape, finiteness, and dtype are stable.
- Fold-local use of the templates is tested behaviourally in ``tests/test_leakage.py``.
"""
from __future__ import annotations

import numpy as np

from cetacean_call_id import features as F
from cetacean_call_id import templates as T


SR = 22050


def _make_specs(n: int, seed: int) -> list[np.ndarray]:
    rng = np.random.RandomState(seed)
    return [F.stft_spectrogram(rng.randn(SR).astype(np.float32), SR) for _ in range(n)]


def test_templates_default_k_3():
    specs = _make_specs(5, seed=1)
    tmpls = T.build_class_templates({"a": specs}, k_per_class=3)
    assert "a" in tmpls
    assert len(tmpls["a"]) == 3


def test_templates_handle_undersupply():
    specs = _make_specs(2, seed=2)
    tmpls = T.build_class_templates({"a": specs}, k_per_class=5)
    assert len(tmpls["a"]) == 2


def test_templates_handle_single_sample():
    specs = _make_specs(1, seed=3)
    tmpls = T.build_class_templates({"a": specs}, k_per_class=3)
    assert len(tmpls["a"]) == 1


def test_templates_skip_empty_class():
    specs = _make_specs(2, seed=4)
    tmpls = T.build_class_templates({"a": specs, "b": []}, k_per_class=2)
    assert "a" in tmpls
    assert "b" not in tmpls


def test_templates_deterministic():
    specs = _make_specs(6, seed=5)
    t1 = T.build_class_templates({"a": specs}, k_per_class=3)
    t2 = T.build_class_templates({"a": specs}, k_per_class=3)
    assert len(t1["a"]) == len(t2["a"]) == 3
    for x, y in zip(t1["a"], t2["a"]):
        np.testing.assert_array_equal(x, y)


def test_templates_class_order_sorted():
    specs = _make_specs(2, seed=6)
    tmpls = T.build_class_templates({"z": specs, "a": specs, "m": specs}, k_per_class=1)
    assert list(tmpls.keys()) == ["a", "m", "z"]


def test_templates_are_l2_normalized():
    specs = _make_specs(4, seed=7)
    tmpls = T.build_class_templates({"a": specs}, k_per_class=2)
    for tmpl in tmpls["a"]:
        norm = float(np.linalg.norm(tmpl.flatten()))
        assert abs(norm - 1.0) < 1e-5


def test_template_match_features_shape_multi_class_multi_k():
    a_specs = _make_specs(4, seed=8)
    b_specs = _make_specs(4, seed=9)
    c_specs = _make_specs(2, seed=10)
    tmpls = T.build_class_templates(
        {"a": a_specs, "b": b_specs, "c": c_specs}, k_per_class=3
    )
    # Expected per-class K: a=3, b=3, c=2 -> total 8 templates, 3 classes
    feats = T.template_match_features(a_specs[0], tmpls)
    expected = 8 + 3 + 3 + 3 + 5
    assert feats.shape == (expected,)
    assert np.all(np.isfinite(feats))
    assert feats.dtype == np.float32


def test_template_match_features_empty_templates_safe():
    specs = _make_specs(1, seed=11)
    feats = T.template_match_features(specs[0], {})
    # No templates -> only the spectrogram summary stats
    assert feats.shape == (5,)
    assert np.all(np.isfinite(feats))


def test_best_template_per_class_returns_known_classes():
    a_specs = _make_specs(3, seed=12)
    b_specs = _make_specs(3, seed=13)
    tmpls = T.build_class_templates({"a": a_specs, "b": b_specs}, k_per_class=2)
    out = T.best_template_per_class(a_specs[0], tmpls)
    assert set(out.keys()) == {"a", "b"}
    for cls in out:
        assert "template" in out[cls]
        assert "similarity" in out[cls]