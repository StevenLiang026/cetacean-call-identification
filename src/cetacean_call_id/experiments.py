"""Run primary, baseline, ablation, and accuracy-sprint experiments end-to-end.

Accuracy-sprint revision (2026-05-17):
- ``RunConfig`` gains ``use_strong_features``, ``use_specialist``,
  ``ensemble_components``, ``ensemble_mode``, ``augment_n_extra``,
  ``hgbdt_params`` so the new sprint variants can be expressed declaratively.
- ``RunCache`` is unchanged.
- Featurization adds a ``stronger_acoustic_features`` block when
  ``use_strong_features`` is on.
- Training-fold augmentation runs **only** on the training subset of each
  fold; templates are still built from the un-augmented training spectrograms
  so the discriminative-template signal is not diluted.
- Soft-voting ensembles combine probabilities from several fold-local base
  classifiers.  Equal weights or inner-fold tuned weights are supported.
- Pairwise specialists override the primary top-1 prediction only when the
  primary is uncertain in a known confusion group.
"""
from __future__ import annotations

import csv
import hashlib
import json
import time
from dataclasses import asdict, dataclass, field

import numpy as np
from sklearn.ensemble import (
    ExtraTreesClassifier,
    GradientBoostingClassifier,
    HistGradientBoostingClassifier,
    RandomForestClassifier,
)
from sklearn.metrics import accuracy_score, confusion_matrix, precision_recall_fscore_support
from sklearn.model_selection import StratifiedKFold
from sklearn.preprocessing import LabelEncoder, StandardScaler
from sklearn.svm import SVC

from . import audio as A
from . import features as F
from . import templates as T
from . import specialists as SP


# ----------------------------------------------------------------------------
# RunConfig + PRESETS
# ----------------------------------------------------------------------------

@dataclass
class RunConfig:
    run_id: str
    use_denoise: bool
    use_stft: bool
    use_cwt: bool
    use_template: bool
    classifier: str  # gbdt | hgbdt | svm | rf | et | gbdt_classic
    template_strategy: str = "greedy"
    k_per_class: int = 3
    use_aligned: bool = False
    use_fused: bool = False

    # Accuracy-sprint extensions
    use_strong_features: bool = False
    use_specialist: bool = False
    ensemble_components: tuple[str, ...] = ()       # empty = no ensemble
    ensemble_mode: str = "equal"                    # equal | tuned
    augment_n_extra: int = 0
    hgbdt_params: dict | None = field(default=None)


# Presets locked during the May 2026 sprint sessions (unchanged).
PRESETS: dict[str, RunConfig] = {
    "primary_template_gbdt": RunConfig(
        "primary_template_gbdt", True, True, True, True, "hgbdt",
    ),
    "baseline_mfcc_svm": RunConfig(
        "baseline_mfcc_svm", True, True, False, False, "svm",
    ),
    "baseline_mfcc_rf": RunConfig(
        "baseline_mfcc_rf", True, True, False, False, "rf",
    ),
    "ablation_no_denoise": RunConfig(
        "ablation_no_denoise", False, True, True, True, "hgbdt",
    ),
    "ablation_stft_only": RunConfig(
        "ablation_stft_only", True, True, False, True, "hgbdt",
    ),
    "ablation_no_template_features": RunConfig(
        "ablation_no_template_features", True, True, False, False, "hgbdt",
    ),

    "primary_template_gbdt_no_denoise": RunConfig(
        "primary_template_gbdt_no_denoise", False, True, True, True, "hgbdt",
    ),
    "primary_template_gbdt_discriminative": RunConfig(
        "primary_template_gbdt_discriminative", False, True, True, True, "hgbdt",
        template_strategy="discriminative",
    ),
    "primary_template_gbdt_aligned": RunConfig(
        "primary_template_gbdt_aligned", False, True, True, True, "hgbdt",
        use_aligned=True,
    ),
    "primary_template_gbdt_fused": RunConfig(
        "primary_template_gbdt_fused", False, True, True, True, "hgbdt",
        template_strategy="discriminative", use_fused=True,
    ),
    "primary_template_gbdt_fused_aligned": RunConfig(
        "primary_template_gbdt_fused_aligned", False, True, True, True, "hgbdt",
        template_strategy="discriminative", use_aligned=True, use_fused=True,
    ),

    # ---- Accuracy-sprint presets (2026-05-17) -------------------------------
    "primary_template_gbdt_strong": RunConfig(
        "primary_template_gbdt_strong", False, True, True, True, "hgbdt",
        template_strategy="discriminative", use_strong_features=True,
    ),
    "primary_template_gbdt_specialist": RunConfig(
        "primary_template_gbdt_specialist", False, True, True, True, "hgbdt",
        template_strategy="discriminative", use_strong_features=True,
        use_specialist=True,
    ),
    "primary_template_gbdt_augmented": RunConfig(
        "primary_template_gbdt_augmented", False, True, True, True, "hgbdt",
        template_strategy="discriminative", use_strong_features=True,
        augment_n_extra=2,
    ),
    "primary_template_gbdt_ensemble_equal": RunConfig(
        "primary_template_gbdt_ensemble_equal", False, True, True, True, "hgbdt",
        template_strategy="discriminative", use_strong_features=True,
        ensemble_components=("template_hgbdt", "fused_hgbdt", "mfcc_svm", "extratrees"),
        ensemble_mode="equal",
    ),
    "primary_template_gbdt_ensemble_tuned": RunConfig(
        "primary_template_gbdt_ensemble_tuned", False, True, True, True, "hgbdt",
        template_strategy="discriminative", use_strong_features=True,
        ensemble_components=("template_hgbdt", "fused_hgbdt", "mfcc_svm", "extratrees"),
        ensemble_mode="tuned",
    ),
    "primary_template_gbdt_full_stack": RunConfig(
        "primary_template_gbdt_full_stack", False, True, True, True, "hgbdt",
        template_strategy="discriminative", use_strong_features=True,
        use_specialist=True,
        ensemble_components=("template_hgbdt", "fused_hgbdt", "mfcc_svm", "extratrees"),
        ensemble_mode="tuned",
        augment_n_extra=2,
    ),
}


TEMPLATES_PER_CLASS_DEFAULT = 3
SEED = 20260515


def _config_hash(cfg: RunConfig) -> str:
    d = asdict(cfg)
    # `hgbdt_params` is a dict; ensure JSON-serialisable.
    if d.get("hgbdt_params") is None:
        d["hgbdt_params"] = {}
    s = json.dumps(d, sort_keys=True, default=str)
    return hashlib.sha1(s.encode("utf-8")).hexdigest()[:8]


# ----------------------------------------------------------------------------
# Cache: prep + STFT + CWT keyed by (path, use_denoise)
# ----------------------------------------------------------------------------

class RunCache:
    """In-memory cache shared across folds and runs.

    Keyed by ``(path, use_denoise)`` so two runs that differ only in
    classifier or template strategy reuse the same prepped audio and the
    same spectrograms.
    """

    def __init__(self, target_sr: int = 22050, clip_s: float = 4.0) -> None:
        self.target_sr = target_sr
        self.clip_s = clip_s
        self.prep: dict[tuple[str, bool], tuple[np.ndarray, int]] = {}
        self.stft: dict[tuple[str, bool], np.ndarray] = {}
        self.cwt: dict[tuple[str, bool], np.ndarray] = {}

    def get_prep(self, path: str, denoise: bool) -> tuple[np.ndarray, int]:
        key = (path, denoise)
        if key not in self.prep:
            raw, sr = A.load_audio_mono(path)
            self.prep[key] = A.prep(
                raw, sr,
                target_sr=self.target_sr, clip_seconds=self.clip_s, denoise=denoise,
            )
        return self.prep[key]

    def get_stft(self, path: str, denoise: bool) -> np.ndarray:
        key = (path, denoise)
        if key not in self.stft:
            x, sr = self.get_prep(path, denoise)
            self.stft[key] = F.stft_spectrogram(x, sr)
        return self.stft[key]

    def get_cwt(self, path: str, denoise: bool) -> np.ndarray:
        key = (path, denoise)
        if key not in self.cwt:
            x, sr = self.get_prep(path, denoise)
            self.cwt[key] = F.cwt_spectrogram(x, sr)
        return self.cwt[key]


# ----------------------------------------------------------------------------
# Feature builders
# ----------------------------------------------------------------------------

def _classical_block(x: np.ndarray, sr: int) -> np.ndarray:
    mfcc = F.mfcc_features(x, sr)
    out = np.concatenate([
        F.spectral_summary(x, sr),
        mfcc.mean(axis=1),
        mfcc.std(axis=1),
    ])
    return np.where(np.isfinite(out), out, 0.0).astype(np.float32, copy=False)


def _featurize_audio(
    x: np.ndarray,
    sr: int,
    cfg: RunConfig,
    templates_map: dict[str, list[np.ndarray]] | None,
    stft: np.ndarray | None,
    cwt: np.ndarray | None,
) -> np.ndarray:
    """Per-sample featurization. Used for augmented training samples (no cache)."""
    parts: list[np.ndarray] = []
    if cfg.use_strong_features:
        parts.append(F.stronger_acoustic_features(x, sr))
    elif cfg.use_fused:
        parts.append(F.fused_acoustic_features(x, sr))
    else:
        parts.append(_classical_block(x, sr))
    if cfg.use_template and templates_map:
        stft_use = stft if stft is not None else F.stft_spectrogram(x, sr)
        parts.append(T.template_match_features_batch(
            [stft_use], templates_map, aligned=cfg.use_aligned,
        )[0])
        if cfg.use_cwt:
            cwt_use = cwt if cwt is not None else F.cwt_spectrogram(x, sr)
            parts.append(T.template_match_features_batch(
                [cwt_use], templates_map, aligned=cfg.use_aligned,
            )[0])
    out = np.concatenate(parts).astype(np.float32, copy=False)
    return np.where(np.isfinite(out), out, 0.0)


def _build_features_for_split(
    items: list[tuple[str, str, str]],
    cfg: RunConfig,
    cache: RunCache,
    templates_map: dict[str, list[np.ndarray]] | None,
) -> tuple[np.ndarray, list[np.ndarray], int]:
    """Return (X, prepped_xs, sr) for a list of (class_id, recording_id, path)."""
    if not items:
        return np.zeros((0, 0), dtype=np.float32), [], 22050

    preps = [cache.get_prep(p, cfg.use_denoise) for (_c, _r, p) in items]
    xs = [x for x, _sr in preps]
    sr = preps[0][1]

    parts: list[np.ndarray] = []
    if cfg.use_strong_features:
        parts.append(np.stack([F.stronger_acoustic_features(x, sr) for x in xs], axis=0))
    elif cfg.use_fused:
        parts.append(np.stack([F.fused_acoustic_features(x, sr) for x in xs], axis=0))
    else:
        parts.append(np.stack([_classical_block(x, sr) for x in xs], axis=0))

    if cfg.use_template and templates_map:
        stfts = [cache.get_stft(p, cfg.use_denoise) for (_c, _r, p) in items]
        parts.append(T.template_match_features_batch(
            stfts, templates_map, aligned=cfg.use_aligned,
        ))
        if cfg.use_cwt:
            cwts = [cache.get_cwt(p, cfg.use_denoise) for (_c, _r, p) in items]
            parts.append(T.template_match_features_batch(
                cwts, templates_map, aligned=cfg.use_aligned,
            ))

    feats = np.concatenate(parts, axis=1).astype(np.float32, copy=False)
    feats = np.where(np.isfinite(feats), feats, 0.0)
    return feats, xs, sr


def _make_classifier(cfg: RunConfig, seed: int):
    name = cfg.classifier
    if name in {"gbdt", "hgbdt"}:
        params = dict(max_iter=200, learning_rate=0.08, random_state=seed)
        if cfg.hgbdt_params:
            params.update(cfg.hgbdt_params)
        return HistGradientBoostingClassifier(**params)
    if name == "gbdt_classic":
        return GradientBoostingClassifier(n_estimators=200, learning_rate=0.08, random_state=seed)
    if name == "svm":
        # NOTE: probability=False preserves the locked baseline
        # definition (predict() uses the raw decision function, not Platt-
        # scaled probabilities). Ensemble components that need probabilities
        # use a separately constructed SVC with probability=True in
        # `_train_base_components`.
        return SVC(kernel="rbf", C=2.0, gamma="scale", random_state=seed)
    if name == "rf":
        return RandomForestClassifier(n_estimators=300, n_jobs=-1, random_state=seed)
    if name == "et":
        return ExtraTreesClassifier(n_estimators=400, n_jobs=-1, random_state=seed)
    raise ValueError(f"unknown classifier: {name}")


# ----------------------------------------------------------------------------
# Ensemble helpers (fold-local)
# ----------------------------------------------------------------------------

def _train_base_components(
    cfg: RunConfig,
    component_ids: tuple[str, ...],
    X_tmpl: np.ndarray,
    X_fused: np.ndarray | None,
    X_mfcc: np.ndarray,
    y_train_i: np.ndarray,
    seed: int,
) -> dict[str, dict]:
    """Train one classifier per requested ensemble component on the training fold."""
    out: dict[str, dict] = {}
    for cid in component_ids:
        if cid == "template_hgbdt":
            scaler = StandardScaler().fit(X_tmpl)
            X_s = scaler.transform(X_tmpl)
            clf = HistGradientBoostingClassifier(max_iter=200, learning_rate=0.08, random_state=seed)
            clf.fit(X_s, y_train_i)
            out[cid] = {"scaler": scaler, "clf": clf, "X_kind": "tmpl"}
        elif cid == "fused_hgbdt":
            # Use strong/fused features alone (no template features).
            X = X_fused if X_fused is not None else X_mfcc
            scaler = StandardScaler().fit(X)
            X_s = scaler.transform(X)
            clf = HistGradientBoostingClassifier(max_iter=200, learning_rate=0.08, random_state=seed)
            clf.fit(X_s, y_train_i)
            out[cid] = {"scaler": scaler, "clf": clf, "X_kind": "fused"}
        elif cid == "mfcc_svm":
            scaler = StandardScaler().fit(X_mfcc)
            X_s = scaler.transform(X_mfcc)
            clf = SVC(kernel="rbf", C=2.0, gamma="scale",
                      probability=True, random_state=seed)
            clf.fit(X_s, y_train_i)
            out[cid] = {"scaler": scaler, "clf": clf, "X_kind": "mfcc"}
        elif cid == "extratrees":
            X = X_fused if X_fused is not None else X_mfcc
            scaler = StandardScaler().fit(X)
            X_s = scaler.transform(X)
            clf = ExtraTreesClassifier(n_estimators=400, n_jobs=-1, random_state=seed)
            clf.fit(X_s, y_train_i)
            out[cid] = {"scaler": scaler, "clf": clf, "X_kind": "fused"}
        else:
            raise ValueError(f"unknown ensemble component: {cid}")
    return out


def _predict_proba_components(
    components: dict[str, dict],
    X_tmpl: np.ndarray,
    X_fused: np.ndarray | None,
    X_mfcc: np.ndarray,
    n_classes: int,
) -> dict[str, np.ndarray]:
    out: dict[str, np.ndarray] = {}
    for cid, comp in components.items():
        kind = comp["X_kind"]
        if kind == "tmpl":
            X = X_tmpl
        elif kind == "fused":
            X = X_fused if X_fused is not None else X_mfcc
        else:
            X = X_mfcc
        Xs = comp["scaler"].transform(X)
        probs = comp["clf"].predict_proba(Xs)
        # Pad / re-align if classifier saw fewer classes.
        if probs.shape[1] != n_classes:
            # sklearn always emits in sorted class order; we trust that
            # the component was trained on the full set, so this should
            # not trigger. Keep as a safety net.
            full = np.zeros((probs.shape[0], n_classes), dtype=np.float32)
            classes_used = comp["clf"].classes_
            for j, c in enumerate(classes_used):
                full[:, int(c)] = probs[:, j]
            probs = full
        out[cid] = probs.astype(np.float32, copy=False)
    return out


def _tune_ensemble_weights(
    component_ids: tuple[str, ...],
    X_tmpl_train: np.ndarray,
    X_fused_train: np.ndarray | None,
    X_mfcc_train: np.ndarray,
    y_train_i: np.ndarray,
    n_classes: int,
    seed: int,
    inner_splits: int = 3,
) -> dict[str, float]:
    """Inner-CV weight tuning. Picks the convex weights (sum to 1) over a small
    grid that maximises inner-validation accuracy of the soft-voted prediction.

    Critically uses **only** the training fold; the outer test fold is untouched.
    """
    skf = StratifiedKFold(n_splits=inner_splits, shuffle=True, random_state=seed)
    # Aggregate per-component proba on inner-val samples.
    n = X_tmpl_train.shape[0]
    proba_acc: dict[str, np.ndarray] = {cid: np.zeros((n, n_classes), dtype=np.float32) for cid in component_ids}
    seen = np.zeros(n, dtype=bool)
    for inner_tr, inner_val in skf.split(X_tmpl_train, y_train_i):
        comps = _train_base_components(
            None, component_ids,
            X_tmpl_train[inner_tr],
            None if X_fused_train is None else X_fused_train[inner_tr],
            X_mfcc_train[inner_tr],
            y_train_i[inner_tr],
            seed,
        )
        probs = _predict_proba_components(
            comps,
            X_tmpl_train[inner_val],
            None if X_fused_train is None else X_fused_train[inner_val],
            X_mfcc_train[inner_val],
            n_classes,
        )
        for cid in component_ids:
            proba_acc[cid][inner_val] = probs[cid]
        seen[inner_val] = True

    # Coarse grid over weights (only positive, sum to 1)
    candidates: list[tuple[float, ...]] = []
    grid = (0.0, 0.2, 0.4, 0.6, 0.8, 1.0)
    n_comp = len(component_ids)
    if n_comp == 2:
        for a in grid:
            candidates.append((a, 1.0 - a))
    elif n_comp == 3:
        for a in grid:
            for b in grid:
                if a + b > 1.0 + 1e-6:
                    continue
                c = 1.0 - a - b
                if c < -1e-6:
                    continue
                candidates.append((a, b, max(0.0, c)))
    else:
        # n_comp == 4: Sample a manageable grid by tying pairs.
        for a in (0.0, 0.2, 0.4):
            for b in (0.0, 0.2, 0.4):
                for c in (0.0, 0.2, 0.4):
                    d = 1.0 - a - b - c
                    if d < 0 or d > 1.0:
                        continue
                    candidates.append((a, b, c, d))
        # Plus equal weights.
        candidates.append(tuple([1.0 / n_comp] * n_comp))
        # Drop duplicates.
        candidates = sorted(set(candidates))

    if not candidates:
        return {cid: 1.0 / n_comp for cid in component_ids}

    best_w = candidates[0]
    best_acc = -1.0
    valid_mask = seen
    y_val = y_train_i[valid_mask]
    for w in candidates:
        agg = np.zeros((int(valid_mask.sum()), n_classes), dtype=np.float32)
        for k, cid in enumerate(component_ids):
            agg += w[k] * proba_acc[cid][valid_mask]
        pred = agg.argmax(axis=1)
        acc = float((pred == y_val).mean())
        if acc > best_acc:
            best_acc = acc
            best_w = w
    return {cid: float(w) for cid, w in zip(component_ids, best_w)}


# ----------------------------------------------------------------------------
# Augmentation
# ----------------------------------------------------------------------------

def _augment_training_set(
    train_items: list[tuple[str, str, str]],
    cache: RunCache,
    cfg: RunConfig,
    templates_map: dict[str, list[np.ndarray]] | None,
) -> tuple[np.ndarray, np.ndarray]:
    """Return (X_aug, y_aug) for augmented training samples only.

    Augmentation never touches templates (already built from clean training
    spectrograms) and never touches the test fold.
    """
    if cfg.augment_n_extra <= 0 or not train_items:
        return np.zeros((0, 0), dtype=np.float32), np.array([], dtype=object)
    sr = cache.target_sr
    X_aug: list[np.ndarray] = []
    y_aug: list[str] = []
    seed_local = SEED
    for (cid, rid, p) in train_items:
        x, _ = cache.get_prep(p, cfg.use_denoise)
        for variant in A.make_train_augmentations(
            x, sr, seed=seed_local, n_extra=cfg.augment_n_extra,
        ):
            # Spectrograms computed on the augmented signal.
            stft = F.stft_spectrogram(variant, sr)
            cwt = F.cwt_spectrogram(variant, sr) if cfg.use_cwt else None
            X_aug.append(_featurize_audio(variant, sr, cfg, templates_map, stft, cwt))
            y_aug.append(cid)
        seed_local += 1  # deterministic but distinct per source recording
    if not X_aug:
        return np.zeros((0, 0), dtype=np.float32), np.array([], dtype=object)
    return np.stack(X_aug, axis=0), np.array(y_aug)


# ----------------------------------------------------------------------------
# Main entry point
# ----------------------------------------------------------------------------

def run_one(
    cfg: RunConfig,
    recordings_per_class: dict[str, list[tuple[str, str]]],
    fold_assignments: dict[str, int],
    k_folds: int,
    target_sr: int,
    clip_s: float,
    seed: int = SEED,
    return_fold_details: bool = False,
    cache: RunCache | None = None,
    selected_templates_path: str | None = None,
) -> dict:
    cfg_hash = _config_hash(cfg)
    classes = sorted(recordings_per_class.keys())
    le = LabelEncoder().fit(classes)
    cm_total = np.zeros((len(classes), len(classes)), dtype=int)
    summary: list[dict] = []
    per_class_rows: list[dict] = []
    fold_details: list[dict] = []
    selected_template_rows: list[dict] = []
    fire_counts_total: dict[str, int] = {}
    ensemble_weights_per_fold: list[dict[str, float]] = []
    now = lambda: time.strftime("%Y-%m-%dT%H:%M:%S")
    if cache is None:
        cache = RunCache(target_sr=target_sr, clip_s=clip_s)

    for fold in range(k_folds):
        train_items, test_items = [], []
        for cid, items in recordings_per_class.items():
            for rid, p in items:
                bucket = test_items if fold_assignments.get(rid, -1) == fold else train_items
                bucket.append((cid, rid, p))
        if not train_items or not test_items:
            continue

        # ---- Templates from training fold only -------------------------------
        templates_map: dict[str, list[np.ndarray]] | None = None
        if cfg.use_template:
            spec_by_label: dict[str, list[np.ndarray]] = {c: [] for c in classes}
            train_rid_by_label: dict[str, list[str]] = {c: [] for c in classes}
            for cid, rid, p in train_items:
                spec_by_label[cid].append(cache.get_stft(p, cfg.use_denoise))
                train_rid_by_label[cid].append(rid)
            templates_map = T.build_class_templates(
                spec_by_label,
                k_per_class=cfg.k_per_class,
                strategy=cfg.template_strategy,
            )
            for cid in classes:
                tmpls = templates_map.get(cid, [])
                if not tmpls:
                    continue
                uv = T._prepare_unit_vectors(spec_by_label[cid], n_freq=64, n_time=64)
                if uv.shape[0] == 0:
                    continue
                used_indices: list[int] = []
                for tmpl in tmpls:
                    diffs = np.linalg.norm(uv - tmpl.flatten(), axis=1)
                    used_indices.append(int(diffs.argmin()))
                for slot, idx in enumerate(used_indices):
                    selected_template_rows.append({
                        "run_id": cfg.run_id, "fold": fold, "class_id": cid,
                        "template_slot": slot,
                        "source_recording_id": train_rid_by_label[cid][idx],
                    })

        # ---- Featurize train + test (cached) --------------------------------
        X_train, train_xs, sr = _build_features_for_split(train_items, cfg, cache, templates_map)
        y_train = np.array([cid for (cid, _r, _p) in train_items])
        X_test, _test_xs, _ = _build_features_for_split(test_items, cfg, cache, templates_map)
        y_test = np.array([cid for (cid, _r, _p) in test_items])

        # Augmentation: training fold only.
        X_aug, y_aug = _augment_training_set(train_items, cache, cfg, templates_map)
        if X_aug.shape[0] > 0 and X_aug.shape[1] == X_train.shape[1]:
            X_train = np.concatenate([X_train, X_aug], axis=0)
            y_train = np.concatenate([y_train, y_aug], axis=0)

        y_train_i = le.transform(y_train)
        y_test_i = le.transform(y_test)
        n_classes = len(classes)

        # ---- Predict (single classifier or ensemble) -------------------------
        if cfg.ensemble_components:
            # Build auxiliary feature views for ensemble components.
            X_mfcc_train = np.stack([_classical_block(x, sr) for x in train_xs], axis=0)
            test_xs = [cache.get_prep(p, cfg.use_denoise)[0] for (_c, _r, p) in test_items]
            X_mfcc_test = np.stack([_classical_block(x, sr) for x in test_xs], axis=0)
            # Re-use the (already-built) X_train / X_test as the template view.
            X_tmpl_train = X_train
            X_tmpl_test = X_test
            # Fused / strong feature view (without template features).
            X_fused_train = np.stack([F.stronger_acoustic_features(x, sr) for x in train_xs], axis=0)
            X_fused_test = np.stack([F.stronger_acoustic_features(x, sr) for x in test_xs], axis=0)
            # If augmentation was applied above, replicate fused/mfcc rows too.
            if y_aug.size > 0:
                aug_xs = []
                seed_local = SEED
                for (cid, rid, p) in train_items:
                    x_clean, _ = cache.get_prep(p, cfg.use_denoise)
                    aug_xs.extend(A.make_train_augmentations(
                        x_clean, sr, seed=seed_local, n_extra=cfg.augment_n_extra,
                    ))
                    seed_local += 1
                if aug_xs:
                    X_mfcc_train_aug = np.stack([_classical_block(x, sr) for x in aug_xs], axis=0)
                    X_fused_train_aug = np.stack([F.stronger_acoustic_features(x, sr) for x in aug_xs], axis=0)
                    X_mfcc_train = np.concatenate([X_mfcc_train, X_mfcc_train_aug], axis=0)
                    X_fused_train = np.concatenate([X_fused_train, X_fused_train_aug], axis=0)

            if cfg.ensemble_mode == "tuned":
                weights = _tune_ensemble_weights(
                    cfg.ensemble_components,
                    X_tmpl_train, X_fused_train, X_mfcc_train,
                    y_train_i, n_classes, seed,
                )
            else:
                weights = {cid: 1.0 / len(cfg.ensemble_components) for cid in cfg.ensemble_components}
            ensemble_weights_per_fold.append(weights)
            components = _train_base_components(
                cfg, cfg.ensemble_components,
                X_tmpl_train, X_fused_train, X_mfcc_train, y_train_i, seed,
            )
            probs_test = _predict_proba_components(
                components, X_tmpl_test, X_fused_test, X_mfcc_test, n_classes,
            )
            agg = np.zeros((X_test.shape[0], n_classes), dtype=np.float32)
            for cid in cfg.ensemble_components:
                agg += weights[cid] * probs_test[cid]
            primary_probs = agg
            y_pred_i = agg.argmax(axis=1)
        else:
            scaler = StandardScaler().fit(X_train)
            X_train_s = scaler.transform(X_train)
            X_test_s = scaler.transform(X_test)
            clf = _make_classifier(cfg, seed=seed)
            clf.fit(X_train_s, y_train_i)
            if hasattr(clf, "predict_proba"):
                primary_probs = clf.predict_proba(X_test_s)
                if primary_probs.shape[1] != n_classes:
                    full = np.zeros((primary_probs.shape[0], n_classes), dtype=np.float32)
                    for j, c in enumerate(clf.classes_):
                        full[:, int(c)] = primary_probs[:, j]
                    primary_probs = full
            else:
                # Fallback: one-hot over predicted class.
                preds_only = clf.predict(X_test_s)
                primary_probs = np.zeros((preds_only.shape[0], n_classes), dtype=np.float32)
                primary_probs[np.arange(preds_only.shape[0]), preds_only] = 1.0
            y_pred_i = primary_probs.argmax(axis=1)

        # ---- Optional specialists override -----------------------------------
        if cfg.use_specialist:
            # Train specialists on the **same** training data we used above.
            sp_X_train = X_train  # template feature view, not standardised
            # Specialists internally StandardScaler-fit on the training set.
            specs = SP.train_specialists(
                sp_X_train, y_train, seed=seed,
            )
            new_labels, fire_counts = SP.apply_specialists(
                primary_probs, classes, X_test, specs,
            )
            for k, v in fire_counts.items():
                fire_counts_total[k] = fire_counts_total.get(k, 0) + v
            # Re-encode to integer labels.
            y_pred_i = le.transform(new_labels)

        # ---- Metrics ---------------------------------------------------------
        acc = accuracy_score(y_test_i, y_pred_i)
        p_macro, r_macro, f_macro, _ = precision_recall_fscore_support(
            y_test_i, y_pred_i, average="macro", zero_division=0
        )
        cm_total += confusion_matrix(y_test_i, y_pred_i, labels=list(range(len(classes))))

        summary.append({
            "run_id": cfg.run_id, "fold": fold,
            "accuracy": float(acc),
            "precision_macro": float(p_macro),
            "recall_macro": float(r_macro),
            "f1_macro": float(f_macro),
            "n_samples": int(len(y_test_i)),
            "seed": seed, "config_hash": cfg_hash, "created_at": now(),
        })
        p_c, r_c, f_c, sup_c = precision_recall_fscore_support(
            y_test_i, y_pred_i, labels=list(range(len(classes))), zero_division=0
        )
        for i, cid in enumerate(classes):
            per_class_rows.append({
                "run_id": cfg.run_id, "fold": fold, "class_id": cid,
                "precision": float(p_c[i]), "recall": float(r_c[i]),
                "f1": float(f_c[i]), "support": int(sup_c[i]),
            })

        if return_fold_details:
            test_audio = [
                (cid, rid, *cache.get_prep(p, cfg.use_denoise)) for (cid, rid, p) in test_items
            ]
            fold_details.append({
                "fold": fold, "classes": classes, "templates_map": templates_map,
                "test_records": [{"class_id": cid, "recording_id": rid, "path": p}
                                  for (cid, rid, p) in test_items],
                "test_audio": test_audio,
                "y_test_label": [classes[int(i)] for i in y_test_i],
                "y_pred_label": [classes[int(i)] for i in y_pred_i],
                "y_pred_proba": np.asarray(primary_probs, dtype=np.float64),
            })

    if summary:
        summary.append({
            "run_id": cfg.run_id, "fold": "macro",
            "accuracy": float(np.mean([r["accuracy"] for r in summary])),
            "precision_macro": float(np.mean([r["precision_macro"] for r in summary])),
            "recall_macro": float(np.mean([r["recall_macro"] for r in summary])),
            "f1_macro": float(np.mean([r["f1_macro"] for r in summary])),
            "n_samples": int(sum(r["n_samples"] for r in summary)),
            "seed": seed, "config_hash": cfg_hash, "created_at": now(),
        })

    if selected_templates_path and selected_template_rows:
        from pathlib import Path
        out = Path(selected_templates_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=[
                "run_id", "fold", "class_id", "template_slot", "source_recording_id",
            ])
            w.writeheader()
            for r in selected_template_rows:
                w.writerow(r)

    return {
        "summary": summary,
        "per_class": per_class_rows,
        "confusion_matrix": cm_total.tolist(),
        "classes": classes,
        "config_hash": cfg_hash,
        "fold_details": fold_details if return_fold_details else None,
        "specialist_fire_counts": fire_counts_total,
        "ensemble_weights_per_fold": ensemble_weights_per_fold,
    }
