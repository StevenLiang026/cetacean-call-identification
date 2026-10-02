"""Minimal feature-shape and finiteness tests."""
from __future__ import annotations

import numpy as np

from cetacean_call_id import features as F
from cetacean_call_id import templates as T


def test_stft_shape():
    sr = 22050
    x = np.random.RandomState(0).randn(sr * 2).astype(np.float32)
    spec = F.stft_spectrogram(x, sr)
    assert spec.ndim == 2
    assert spec.shape[0] > 0 and spec.shape[1] > 0


def test_mfcc_shape():
    sr = 22050
    x = np.random.RandomState(0).randn(sr * 2).astype(np.float32)
    mfcc = F.mfcc_features(x, sr, n_mfcc=13)
    assert mfcc.shape[0] == 13


def test_classical_features_finite_and_sized():
    sr = 22050
    x = np.random.RandomState(0).randn(sr * 2).astype(np.float32)
    v = F.classical_features(x, sr)
    assert np.all(np.isfinite(v))
    assert v.shape[0] == 13 + 13 + 5


def test_template_match_features_finite_and_typed():
    sr = 22050
    rng = np.random.RandomState(0)
    xs = [rng.randn(sr * 2).astype(np.float32) for _ in range(4)]
    specs = [F.stft_spectrogram(x, sr) for x in xs]
    tmpl = T.build_class_templates({"a": specs[:2], "b": specs[2:]}, k_per_class=2)
    feats = T.template_match_features(specs[0], tmpl)
    # 4 templates total + 2 per-class max + 2 per-class mean + 3 top stats + 5 summary
    assert feats.shape == (4 + 2 + 2 + 3 + 5,)
    assert np.all(np.isfinite(feats))
    assert feats.dtype == np.float32
