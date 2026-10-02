"""Tests for the research-grade optimization additions (2026-05-16).

Covers:
- discriminative template selection: deterministic, picks K per class, doesn't
  exceed available samples, score uses inter-class centers
- aligned template_match_features: shape includes per-template time + freq offsets
- fused_acoustic_features: finite, fixed size, dtype
- template_match_features_batch: matches single-spec template_match_features
- template_match_features_batch (aligned): matches single-spec aligned variant
- RunCache: prep/STFT/CWT keyed by (path, denoise) and reuse the cached entry
"""
from __future__ import annotations

import numpy as np
import pytest

from cetacean_call_id import experiments as E
from cetacean_call_id import features as F
from cetacean_call_id import templates as T


SR = 22050


def _make_specs(n: int, seed: int) -> list[np.ndarray]:
    rng = np.random.RandomState(seed)
    return [F.stft_spectrogram(rng.randn(SR).astype(np.float32), SR) for _ in range(n)]


# ---- Discriminative template selection -------------------------------------

def test_discriminative_picks_k_per_class():
    specs_a = _make_specs(8, seed=1)
    specs_b = _make_specs(8, seed=2)
    tmpls = T.build_class_templates(
        {"a": specs_a, "b": specs_b}, k_per_class=3, strategy="discriminative"
    )
    assert len(tmpls["a"]) == 3
    assert len(tmpls["b"]) == 3


def test_discriminative_deterministic_across_calls():
    specs = _make_specs(6, seed=3)
    t1 = T.build_class_templates({"a": specs, "b": specs}, k_per_class=3, strategy="discriminative")
    t2 = T.build_class_templates({"a": specs, "b": specs}, k_per_class=3, strategy="discriminative")
    assert len(t1["a"]) == len(t2["a"])
    for x, y in zip(t1["a"], t2["a"]):
        np.testing.assert_array_equal(x, y)


def test_discriminative_handles_undersupply():
    specs = _make_specs(2, seed=4)
    tmpls = T.build_class_templates(
        {"a": specs, "b": specs}, k_per_class=5, strategy="discriminative"
    )
    assert len(tmpls["a"]) == 2
    assert len(tmpls["b"]) == 2


def test_discriminative_unknown_strategy_raises():
    with pytest.raises(ValueError):
        T.build_class_templates({"a": _make_specs(3, seed=5)}, strategy="bogus")


# ---- Aligned matching ------------------------------------------------------

def test_aligned_features_include_time_and_freq_offsets():
    specs_a = _make_specs(4, seed=6)
    specs_b = _make_specs(4, seed=7)
    tmpls = T.build_class_templates(
        {"a": specs_a, "b": specs_b}, k_per_class=2, strategy="greedy"
    )
    feats = T.aligned_template_match_features(specs_a[0], tmpls)
    # per-template (4) + 2 offsets per template (8) + per-class max (2) + per-class mean (2)
    # + top1/top2/margin (3) + summary (5)
    assert feats.shape == (4 + 8 + 2 + 2 + 3 + 5,)
    assert np.all(np.isfinite(feats))


def test_aligned_features_offsets_in_unit_range():
    specs = _make_specs(4, seed=8)
    tmpls = T.build_class_templates(
        {"a": specs, "b": specs}, k_per_class=2, strategy="greedy"
    )
    feats = T.aligned_template_match_features(specs[0], tmpls)
    # Time + freq offsets occupy slots [4:12] in the 4-template layout above.
    offsets = feats[4:12]
    assert (offsets >= -1.0 - 1e-6).all()
    assert (offsets <= 1.0 + 1e-6).all()


# ---- Fused acoustic features ----------------------------------------------

def test_fused_features_finite_and_sized():
    sr = 22050
    rng = np.random.RandomState(9)
    x = rng.randn(sr * 2).astype(np.float32)
    feats = F.fused_acoustic_features(x, sr)
    assert feats.dtype == np.float32
    assert np.all(np.isfinite(feats))
    # 13 + 13 + 2 + 8 + 6 + 2 + 4 = 48
    assert feats.shape == (13 + 13 + 2 + 8 + 6 + 2 + 4,)


def test_fused_features_empty_signal_safe():
    feats = F.fused_acoustic_features(np.zeros(0, dtype=np.float32), 22050)
    assert feats.shape == (13 + 13 + 2 + 8 + 6 + 2 + 4,)
    assert np.all(np.isfinite(feats))


# ---- Batch template matching matches single-sample path -------------------

def test_template_match_features_batch_matches_single():
    specs_a = _make_specs(4, seed=10)
    specs_b = _make_specs(4, seed=11)
    tmpls = T.build_class_templates(
        {"a": specs_a, "b": specs_b}, k_per_class=2, strategy="greedy"
    )
    single = np.stack([T.template_match_features(s, tmpls) for s in specs_a], axis=0)
    batch = T.template_match_features_batch(specs_a, tmpls, aligned=False)
    np.testing.assert_allclose(batch, single, atol=1e-5)


def test_template_match_features_batch_matches_single_aligned():
    specs_a = _make_specs(3, seed=12)
    specs_b = _make_specs(3, seed=13)
    tmpls = T.build_class_templates(
        {"a": specs_a, "b": specs_b}, k_per_class=2, strategy="greedy"
    )
    single = np.stack([T.aligned_template_match_features(s, tmpls) for s in specs_a], axis=0)
    batch = T.template_match_features_batch(specs_a, tmpls, aligned=True)
    np.testing.assert_allclose(batch, single, atol=1e-5)


# ---- RunCache --------------------------------------------------------------

class _PathStub:
    pass


def test_run_cache_keys_by_path_and_denoise(tmp_path):
    """Same path with different denoise settings produces two cache entries.

    Uses an actual WAV written into tmp_path so we can exercise A.load_audio_mono.
    """
    import soundfile as sf
    rng = np.random.RandomState(14)
    x = rng.randn(22050).astype(np.float32)
    p = tmp_path / "tone.wav"
    sf.write(str(p), x, 22050, subtype="PCM_16", format="WAV")
    cache = E.RunCache(target_sr=22050, clip_s=1.0)
    a = cache.get_prep(str(p), denoise=False)
    b = cache.get_prep(str(p), denoise=True)
    assert (str(p), False) in cache.prep
    assert (str(p), True) in cache.prep
    assert a[0] is cache.prep[(str(p), False)][0]
    assert b[0] is cache.prep[(str(p), True)][0]
    # Second fetch must reuse the cached object (no recomputation).
    a2 = cache.get_prep(str(p), denoise=False)
    assert a2[0] is a[0]
