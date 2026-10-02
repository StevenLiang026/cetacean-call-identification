"""Spectrogram template library and matching features.

Research-optimization revision (2026-05-16):
- ``build_class_templates`` supports two selection strategies:
    * ``"greedy"`` (original default) — closest-to-class-mean then iteratively
      farthest-from-already-selected.
    * ``"discriminative"`` — score = intra_sim_to_class_center
                                       - max_inter_sim_to_other_class_centers
                                       + diversity_bonus
      and pick top-K per class deterministically.
- ``template_match_features`` keeps its original 1-D-shift signature.
- ``aligned_template_match_features`` adds 2-D (time + freq) shift search with a
  vectorised inner loop so the wall-clock stays bounded.
- A small batch helper (``template_match_features_batch``) lets the experiment
  driver compute features for many samples in one numpy call, avoiding the
  Python-level per-sample overhead of the original implementation.

Templates remain **fold-local** (the caller passes only training spectrograms)
and the public API has not added any back-door to the test set — this is
checked behaviourally by ``tests/test_leakage.py``.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Sequence

import numpy as np


# ----------------------------------------------------------------------------
# Low-level helpers
# ----------------------------------------------------------------------------

def _resize_2d(x: np.ndarray, n_freq: int, n_time: int) -> np.ndarray:
    """Cheap nearest-neighbor resize. No scipy.ndimage dependency."""
    nf, nt = x.shape
    if nf == 0 or nt == 0:
        return np.zeros((n_freq, n_time), dtype=np.float32)
    fi = np.linspace(0, nf - 1, n_freq).astype(int)
    ti = np.linspace(0, nt - 1, n_time).astype(int)
    return x[fi, :][:, ti].astype(np.float32, copy=False)


def _l2_normalize_flat(v: np.ndarray, eps: float = 1e-8) -> np.ndarray:
    n = float(np.linalg.norm(v)) + eps
    return (v / n).astype(np.float32, copy=False)


def _prepare_unit_vectors(specs: list[np.ndarray], n_freq: int, n_time: int) -> np.ndarray:
    if not specs:
        return np.zeros((0, n_freq * n_time), dtype=np.float32)
    rows = [_l2_normalize_flat(_resize_2d(s, n_freq, n_time).flatten()) for s in specs]
    return np.stack(rows, axis=0)


def _greedy_template_indices(unit_vecs: np.ndarray, k: int) -> list[int]:
    """Closest-to-mean then iteratively farthest-from-selected. Deterministic."""
    n = unit_vecs.shape[0]
    if n == 0:
        return []
    k = max(1, min(k, n))

    mean = unit_vecs.mean(axis=0)
    mean = _l2_normalize_flat(mean)
    sims_to_mean = unit_vecs @ mean
    first = int(np.flatnonzero(sims_to_mean == sims_to_mean.max())[0])
    chosen = [first]

    while len(chosen) < k:
        chosen_mat = unit_vecs[chosen]
        sim_to_chosen = unit_vecs @ chosen_mat.T
        max_sim = sim_to_chosen.max(axis=1)
        max_sim[chosen] = np.inf
        min_val = float(max_sim.min())
        candidates = np.flatnonzero(max_sim == min_val)
        chosen.append(int(candidates[0]))
    return chosen


def _discriminative_template_indices(
    unit_vecs: np.ndarray,
    own_center: np.ndarray,
    other_centers: np.ndarray,
    k: int,
    diversity_weight: float = 0.5,
) -> list[int]:
    """Greedy top-K with per-template discriminative score.

    Per candidate i:
        intra      = cos(sample_i, own_center)
        inter_max  = max cos(sample_i, other_center_c) for c != own_class
        diversity  = - max cos(sample_i, chosen_template_j) for j in chosen
                     (0 when nothing chosen yet)
        score(i)   = intra - inter_max + diversity_weight * diversity

    All inputs must be L2-normalised row-wise so cosine == dot product.
    Returns the indices of the selected templates, deterministically.
    """
    n = unit_vecs.shape[0]
    if n == 0:
        return []
    k = max(1, min(k, n))

    intra = unit_vecs @ own_center                          # (n,)
    if other_centers.size > 0:
        inter = (unit_vecs @ other_centers.T).max(axis=1)   # (n,)
    else:
        inter = np.zeros(n, dtype=np.float32)
    base_score = intra - inter                              # (n,)

    chosen: list[int] = []
    while len(chosen) < k:
        if chosen:
            sim_to_chosen = (unit_vecs @ unit_vecs[chosen].T).max(axis=1)
            div = -sim_to_chosen
        else:
            div = np.zeros(n, dtype=np.float32)
        scores = base_score + diversity_weight * div
        scores[chosen] = -np.inf
        top = float(scores.max())
        candidates = np.flatnonzero(scores == top)
        chosen.append(int(candidates[0]))
    return chosen


def build_class_templates(
    spectrograms_by_label: Mapping[str, list[np.ndarray]],
    n_freq: int = 64,
    n_time: int = 64,
    k_per_class: int = 3,
    strategy: str = "greedy",
    diversity_weight: float = 0.5,
) -> dict[str, list[np.ndarray]]:
    """Build up to ``k_per_class`` L2-normalised templates per class.

    Templates are reshaped (n_freq, n_time) arrays.  Class order in the
    returned dict matches ``sorted(spectrograms_by_label)``; within a class
    the selected templates appear in the order they were chosen (greedy /
    discriminative).
    """
    if strategy not in {"greedy", "discriminative"}:
        raise ValueError(f"unknown template strategy: {strategy}")

    labels = sorted(spectrograms_by_label.keys())
    unit_vecs_by_label: dict[str, np.ndarray] = {}
    centers_by_label: dict[str, np.ndarray] = {}
    for label in labels:
        specs = [s for s in spectrograms_by_label[label] if s.size > 0]
        uv = _prepare_unit_vectors(specs, n_freq, n_time)
        unit_vecs_by_label[label] = uv
        if uv.shape[0] > 0:
            centers_by_label[label] = _l2_normalize_flat(uv.mean(axis=0))

    templates: dict[str, list[np.ndarray]] = {}
    for label in labels:
        uv = unit_vecs_by_label[label]
        if uv.shape[0] == 0:
            continue
        if strategy == "greedy":
            idx = _greedy_template_indices(uv, k_per_class)
        else:  # discriminative
            other_centers = np.stack(
                [centers_by_label[L] for L in labels if L != label and L in centers_by_label],
                axis=0,
            ) if any(L != label and L in centers_by_label for L in labels) else np.zeros((0, uv.shape[1]), dtype=np.float32)
            idx = _discriminative_template_indices(
                uv, centers_by_label[label], other_centers,
                k=k_per_class, diversity_weight=diversity_weight,
            )
        templates[label] = [uv[i].reshape(n_freq, n_time) for i in idx]
    return templates


# ----------------------------------------------------------------------------
# Matching features
# ----------------------------------------------------------------------------

def _spectrogram_summary_stats(spec: np.ndarray) -> np.ndarray:
    """Five robust spectrogram summary stats."""
    if spec.size == 0:
        return np.zeros(5, dtype=np.float32)
    mean = float(spec.mean())
    std = float(spec.std())
    maxv = float(spec.max())
    energy = float(np.sum(spec * spec))
    peak_bin = int(np.argmax(spec.sum(axis=1))) / max(spec.shape[0] - 1, 1)
    return np.array([mean, std, maxv, energy, float(peak_bin)], dtype=np.float32)


def _flatten_templates(
    templates_by_class: Mapping[str, list[np.ndarray]],
) -> tuple[list[str], list[int], np.ndarray]:
    """Return ordered classes, [class_index_per_template], and (T, D) matrix."""
    classes = list(templates_by_class.keys())
    rows: list[np.ndarray] = []
    cls_idx: list[int] = []
    for c_idx, cls in enumerate(classes):
        for tmpl in templates_by_class[cls]:
            rows.append(tmpl.flatten().astype(np.float32, copy=False))
            cls_idx.append(c_idx)
    if not rows:
        D = 64 * 64
        return classes, cls_idx, np.zeros((0, D), dtype=np.float32)
    return classes, cls_idx, np.stack(rows, axis=0)


def _prep_spec_unit(spec: np.ndarray, n_freq: int, n_time: int) -> np.ndarray:
    spec_r = _resize_2d(spec, n_freq, n_time)
    return _l2_normalize_flat(spec_r.flatten()).reshape(n_freq, n_time)


def _aggregate_per_template_sims(
    per_template: np.ndarray, cls_idx: Sequence[int], n_classes: int,
) -> tuple[np.ndarray, np.ndarray, float, float, float]:
    """Reduce a per-template similarity vector to per-class max+mean and top-1/2 stats."""
    per_class_max = np.full(n_classes, -np.inf, dtype=np.float32)
    per_class_sum = np.zeros(n_classes, dtype=np.float32)
    per_class_count = np.zeros(n_classes, dtype=np.int64)
    for i, c in enumerate(cls_idx):
        per_class_sum[c] += per_template[i]
        per_class_count[c] += 1
        if per_template[i] > per_class_max[c]:
            per_class_max[c] = per_template[i]
    per_class_max[per_class_count == 0] = 0.0
    per_class_mean = np.where(per_class_count > 0, per_class_sum / np.maximum(per_class_count, 1), 0.0)
    sorted_max = np.sort(per_class_max)[::-1]
    top1 = float(sorted_max[0]) if sorted_max.size else 0.0
    top2 = float(sorted_max[1]) if sorted_max.size > 1 else 0.0
    return per_class_max.astype(np.float32), per_class_mean.astype(np.float32), top1, top2, top1 - top2


def template_match_features(
    spec: np.ndarray,
    templates_by_class: Mapping[str, list[np.ndarray]],
    n_freq: int = 64,
    n_time: int = 64,
    shifts: tuple[int, ...] = (-8, -4, -2, 0, 2, 4, 8),
) -> np.ndarray:
    """Per-template similarity + per-class aggregates + global stats (1-D shifts)."""
    summary = _spectrogram_summary_stats(spec)
    if not templates_by_class:
        return summary
    classes, cls_idx, tmpl_mat = _flatten_templates(templates_by_class)
    n_classes = len(classes)
    if tmpl_mat.shape[0] == 0:
        return summary
    spec_n = _prep_spec_unit(spec, n_freq, n_time)
    sims_per_shift = []
    for s in shifts:
        shifted = np.roll(spec_n, s, axis=1).flatten()
        sims_per_shift.append(tmpl_mat @ shifted)
    per_template = np.max(np.stack(sims_per_shift, axis=0), axis=0)  # (T,)
    per_class_max, per_class_mean, top1, top2, margin = _aggregate_per_template_sims(
        per_template, cls_idx, n_classes
    )
    return np.concatenate([
        per_template.astype(np.float32),
        per_class_max,
        per_class_mean,
        np.array([top1, top2, margin], dtype=np.float32),
        summary,
    ])


def aligned_template_match_features(
    spec: np.ndarray,
    templates_by_class: Mapping[str, list[np.ndarray]],
    n_freq: int = 64,
    n_time: int = 64,
    time_shifts: tuple[int, ...] = (-8, -4, 0, 4, 8),
    freq_shifts: tuple[int, ...] = (-4, 0, 4),
) -> np.ndarray:
    """2-D-shift aligned matching. Returns:
       per_template best sim + per_template best time shift / freq shift
       + per-class max + per-class mean + top1/top2 margin + 5 summary stats.
    """
    summary = _spectrogram_summary_stats(spec)
    if not templates_by_class:
        return summary
    classes, cls_idx, tmpl_mat = _flatten_templates(templates_by_class)
    n_classes = len(classes)
    if tmpl_mat.shape[0] == 0:
        return summary

    spec_n = _prep_spec_unit(spec, n_freq, n_time)
    n_t = len(time_shifts)
    n_f = len(freq_shifts)
    n_shifts = n_t * n_f
    T = tmpl_mat.shape[0]
    sims_per_shift = np.empty((n_shifts, T), dtype=np.float32)
    shift_labels: list[tuple[int, int]] = []
    k = 0
    for ts in time_shifts:
        shifted_t = np.roll(spec_n, ts, axis=1)
        for fs in freq_shifts:
            shifted = np.roll(shifted_t, fs, axis=0).flatten()
            sims_per_shift[k] = tmpl_mat @ shifted
            shift_labels.append((ts, fs))
            k += 1
    best_shift_idx = sims_per_shift.argmax(axis=0)
    per_template_best = sims_per_shift[best_shift_idx, np.arange(T)]
    best_time = np.array([shift_labels[i][0] for i in best_shift_idx], dtype=np.float32)
    best_freq = np.array([shift_labels[i][1] for i in best_shift_idx], dtype=np.float32)
    per_class_max, per_class_mean, top1, top2, margin = _aggregate_per_template_sims(
        per_template_best, cls_idx, n_classes
    )
    # Normalise shifts to [-1, 1] so the GBDT sees a tidy scale.
    if time_shifts:
        ts_norm = max(abs(min(time_shifts)), abs(max(time_shifts)), 1)
        best_time = best_time / ts_norm
    if freq_shifts:
        fs_norm = max(abs(min(freq_shifts)), abs(max(freq_shifts)), 1)
        best_freq = best_freq / fs_norm
    return np.concatenate([
        per_template_best.astype(np.float32),
        best_time,
        best_freq,
        per_class_max,
        per_class_mean,
        np.array([top1, top2, margin], dtype=np.float32),
        summary,
    ])


# ----------------------------------------------------------------------------
# Batch matching (used by the experiment driver for speed)
# ----------------------------------------------------------------------------

def template_match_features_batch(
    specs: list[np.ndarray],
    templates_by_class: Mapping[str, list[np.ndarray]],
    n_freq: int = 64,
    n_time: int = 64,
    aligned: bool = False,
    shifts: tuple[int, ...] = (-8, -4, -2, 0, 2, 4, 8),
    time_shifts: tuple[int, ...] = (-8, -4, 0, 4, 8),
    freq_shifts: tuple[int, ...] = (-4, 0, 4),
) -> np.ndarray:
    """Compute the per-sample feature vector for a list of spectrograms in one
    numpy call.  Returns ``(N_samples, feature_dim)``.

    Loop-free in the hot path:
      1. Resize + L2-normalise all specs -> ``X`` of shape ``(N, D)``.
      2. For each shift, ``X @ T.T`` gives an ``(N, num_templates)`` matrix in
         one matmul; the per-shift maximum is taken across shifts.
    """
    if not specs:
        return np.zeros((0, 0), dtype=np.float32)
    classes, cls_idx, tmpl_mat = _flatten_templates(templates_by_class)
    T = tmpl_mat.shape[0]
    n_classes = len(classes)
    D = n_freq * n_time

    # Stack specs as (N, n_freq, n_time)
    X_2d = np.stack([_prep_spec_unit(s, n_freq, n_time) for s in specs], axis=0)
    N = X_2d.shape[0]

    out_per_sample: list[np.ndarray] = []
    # Summary stats (computed once per spec, not per shift)
    summary_block = np.stack([_spectrogram_summary_stats(s) for s in specs], axis=0)  # (N, 5)

    if T == 0:
        return summary_block.astype(np.float32, copy=False)

    if aligned:
        n_t = len(time_shifts)
        n_f = len(freq_shifts)
        all_sims = np.empty((n_t * n_f, N, T), dtype=np.float32)
        shift_labels: list[tuple[int, int]] = []
        k = 0
        for ts in time_shifts:
            Xt = np.roll(X_2d, ts, axis=2)
            for fs in freq_shifts:
                Xtf = np.roll(Xt, fs, axis=1).reshape(N, D)
                all_sims[k] = Xtf @ tmpl_mat.T
                shift_labels.append((ts, fs))
                k += 1
        best_idx = all_sims.argmax(axis=0)             # (N, T)
        per_template = np.take_along_axis(all_sims, best_idx[None, :, :], axis=0)[0]  # (N, T)
        # Offset arrays (N, T)
        ts_arr = np.array([sl[0] for sl in shift_labels], dtype=np.float32)
        fs_arr = np.array([sl[1] for sl in shift_labels], dtype=np.float32)
        best_time = ts_arr[best_idx]
        best_freq = fs_arr[best_idx]
        ts_norm = max(abs(min(time_shifts)), abs(max(time_shifts)), 1)
        fs_norm = max(abs(min(freq_shifts)), abs(max(freq_shifts)), 1)
        best_time = best_time / ts_norm
        best_freq = best_freq / fs_norm
    else:
        all_sims = np.empty((len(shifts), N, T), dtype=np.float32)
        for k, s in enumerate(shifts):
            X_shift = np.roll(X_2d, s, axis=2).reshape(N, D)
            all_sims[k] = X_shift @ tmpl_mat.T
        per_template = all_sims.max(axis=0)
        best_time = None
        best_freq = None

    # Aggregate per-class max / mean
    cls_idx_arr = np.asarray(cls_idx, dtype=np.int64)
    per_class_max = np.full((N, n_classes), -np.inf, dtype=np.float32)
    per_class_sum = np.zeros((N, n_classes), dtype=np.float32)
    per_class_count = np.zeros(n_classes, dtype=np.int64)
    for c in range(n_classes):
        mask = (cls_idx_arr == c)
        if not mask.any():
            continue
        per_class_max[:, c] = per_template[:, mask].max(axis=1)
        per_class_sum[:, c] = per_template[:, mask].sum(axis=1)
        per_class_count[c] = int(mask.sum())
    per_class_max = np.where(per_class_max == -np.inf, 0.0, per_class_max)
    per_class_mean = np.where(
        per_class_count[None, :] > 0,
        per_class_sum / np.maximum(per_class_count[None, :], 1),
        0.0,
    )
    sorted_max = -np.sort(-per_class_max, axis=1)
    top1 = sorted_max[:, 0:1]
    top2 = sorted_max[:, 1:2] if sorted_max.shape[1] > 1 else np.zeros_like(top1)
    margin = top1 - top2

    parts = [per_template.astype(np.float32)]
    if aligned and best_time is not None:
        parts.append(best_time.astype(np.float32))
        parts.append(best_freq.astype(np.float32))
    parts.append(per_class_max)
    parts.append(per_class_mean)
    parts.append(np.concatenate([top1, top2, margin], axis=1))
    parts.append(summary_block.astype(np.float32))
    return np.concatenate(parts, axis=1)


def best_template_per_class(
    spec: np.ndarray,
    templates_by_class: Mapping[str, list[np.ndarray]],
    n_freq: int = 64,
    n_time: int = 64,
    shifts: tuple[int, ...] = (-8, -4, -2, 0, 2, 4, 8),
) -> dict[str, dict]:
    """Return per-class best-template info for visualization (F8). Unchanged."""
    spec_n = _prep_spec_unit(spec, n_freq, n_time)
    out: dict[str, dict] = {}
    for cls, tmpls in templates_by_class.items():
        best_score = -1.0
        best_idx = 0
        best_shift = 0
        for i, tmpl in enumerate(tmpls):
            for s in shifts:
                v = float((np.roll(spec_n, s, axis=1) * tmpl).sum())
                if v > best_score:
                    best_score = v
                    best_idx = i
                    best_shift = s
        out[cls] = {
            "template_index": best_idx,
            "template": tmpls[best_idx],
            "similarity": best_score,
            "shift": best_shift,
        }
    return out
