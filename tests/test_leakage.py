"""Behavioural leakage tests for the cross-validation loop (``experiments.run_one``).

Checked on synthetic audio, without the real recordings, for six presets:

1. Changing the audio of one test-fold clip, or moving it to another class (label
   only), leaves unchanged
   * every fit-time input seen by spies: ``StandardScaler.fit``, template selection,
     training-fold augmentation, ensemble components and weights, specialists, and the
     ``fit`` of every HistGradientBoosting, SVC and ExtraTrees model; and
   * the final test-fold probabilities and labels of all other test clips.
2. Changing the audio of one training-fold clip changes those fit-time inputs and the
   test-fold probabilities (positive control: the checks are sensitive).
3. The detector is tested too: four leaks injected into a copy of ``experiments.py``
   (scaler fitted on test rows, templates built from test clips, classifier fitted on
   test rows, class prior taken from test labels) must each be reported.

Not covered: how folds are constructed (clips cut from one recording landing in several
folds; ``cetacean_call_id audit`` checks that where the recording ids allow it), and
leaks that act only through a selection, such as a threshold or ensemble weight, that a
single test clip does not change.

In these tests HistGradientBoosting is built with ``min_samples_leaf=2`` so that the
tiny synthetic training fold yields real trees instead of a constant model, and with
30 iterations (extra trees with 50 trees, single-threaded) to keep the run short. These
settings change the models only inside the tests.
"""
from __future__ import annotations

import hashlib
import sys
import types
from pathlib import Path

import numpy as np
import pytest
from sklearn.ensemble import ExtraTreesClassifier, HistGradientBoostingClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

from cetacean_call_id import experiments as E

SR = 8000
CLIP_S = 0.25
# Real class ids, so that the specialist groups in specialists.py apply.
CLASSES = (
    "spinner_dolphin", "striped_dolphin", "clymene_dolphin",
    "long_finned_pilot_whale", "short_finned_pilot_whale",
)
N_TEST, N_TRAIN = 2, 4                       # per class; fold 0 = test, fold 1 = training
VICTIM = f"{CLASSES[0]}__00"                 # a test-fold clip
TRAIN_CLIP = f"{CLASSES[0]}__{N_TEST:02d}"   # a training-fold clip
PRESETS = (
    "primary_template_gbdt_discriminative",  # canonical locked model
    "primary_template_gbdt_ensemble_equal",  # best accuracy-sprint variant
    "primary_template_gbdt_ensemble_tuned",  # inner-CV tuned ensemble weights
    "primary_template_gbdt_specialist",      # specialist override
    "primary_template_gbdt_augmented",       # training-fold augmentation
    "primary_template_gbdt_full_stack",      # specialists + tuned ensemble + augmentation
)

# Spies each preset must reach, and those that must react to a training-fold change.
_CORE = {"build_class_templates", "StandardScaler.fit", "HistGradientBoosting.fit", "_augment_training_set"}
_ENSEMBLE = {"_train_base_components", "SVC.fit", "ExtraTrees.fit"}
REACHED = {
    "primary_template_gbdt_discriminative": _CORE,
    "primary_template_gbdt_ensemble_equal": _CORE | _ENSEMBLE,
    "primary_template_gbdt_ensemble_tuned": _CORE | _ENSEMBLE | {"_tune_ensemble_weights"},
    "primary_template_gbdt_specialist": _CORE | {"train_specialists"},
    "primary_template_gbdt_augmented": _CORE,
    "primary_template_gbdt_full_stack": _CORE | _ENSEMBLE | {"_tune_ensemble_weights", "train_specialists"},
}
_AUGMENTING = {"primary_template_gbdt_augmented", "primary_template_gbdt_full_stack"}
# The augmentation spy only sees a change for presets that actually augment.
SENSITIVE = {p: s if p in _AUGMENTING else s - {"_augment_training_set"} for p, s in REACHED.items()}


def _signal(class_idx: int, seed: int) -> np.ndarray:
    """A class-dependent harmonic sweep with random envelope and noise."""
    rng = np.random.default_rng(seed)
    t = np.arange(int(SR * CLIP_S)) / SR
    f0 = 300.0 + 100.0 * class_idx + rng.uniform(-20.0, 20.0)
    sweep = 1.0 + 0.1 * class_idx * t
    x = np.sin(2 * np.pi * f0 * sweep * t) + 0.5 * np.sin(4 * np.pi * f0 * sweep * t)
    x = x * np.hanning(t.size) ** rng.uniform(0.5, 2.0)
    x = x + 0.3 * rng.standard_normal(t.size)
    return x.astype(np.float32)


def _signals() -> dict[str, np.ndarray]:
    return {f"synthetic/{cid}__{k:02d}.wav": _signal(ci, seed=1000 * ci + k)
            for ci, cid in enumerate(CLASSES) for k in range(N_TEST + N_TRAIN)}


def _dataset(relabel_victim_to: str | None = None):
    recordings: dict[str, list] = {cid: [] for cid in CLASSES}
    folds: dict[str, int] = {}
    for cid in CLASSES:
        for k in range(N_TEST + N_TRAIN):
            rid = f"{cid}__{k:02d}"
            target = relabel_victim_to if (rid == VICTIM and relabel_victim_to) else cid
            recordings[target].append((rid, f"synthetic/{rid}.wav"))
            folds[rid] = 0 if k < N_TEST else 1
    return recordings, folds


def _fp(obj) -> str:
    h = hashlib.sha256()

    def feed(o):
        if isinstance(o, np.ndarray):
            h.update(repr((o.dtype.str, o.shape)).encode())
            h.update(np.ascontiguousarray(o).tobytes())
        elif isinstance(o, dict):
            h.update(b"{")
            for key in sorted(o, key=str):
                feed(key)
                feed(o[key])
            h.update(b"}")
        elif isinstance(o, (list, tuple)):
            h.update(b"[")
            for item in o:
                feed(item)
            h.update(b"]")
        else:
            h.update(repr(o).encode())

    feed(obj)
    return h.hexdigest()


def _run(mod, preset: str, recordings, folds, signals, monkeypatch):
    """Run fold 0 of ``mod.run_one`` on synthetic audio.

    Returns (spy log, test-fold probabilities by recording id, labels by recording id).
    """
    log: list[tuple[str, str]] = []
    with monkeypatch.context() as m:
        m.setattr(mod.A, "load_audio_mono", lambda path: (signals[str(path)].copy(), SR))

        def spy(owner, name):
            real = getattr(owner, name)

            def wrapper(*args, **kwargs):
                log.append((name, _fp((args, kwargs))))
                return real(*args, **kwargs)

            m.setattr(owner, name, wrapper)

        spy(mod.T, "build_class_templates")
        spy(mod, "_train_base_components")
        spy(mod, "_tune_ensemble_weights")
        spy(mod.SP, "train_specialists")

        real_aug = mod._augment_training_set

        def augment(train_items, cache, cfg, templates_map):
            X, y = real_aug(train_items, cache, cfg, templates_map)
            # The cache argument has no stable repr; fingerprint the items and the output.
            log.append(("_augment_training_set", _fp((train_items, cfg, X, y))))
            return X, y

        m.setattr(mod, "_augment_training_set", augment)

        class SpyScaler(StandardScaler):
            def fit(self, X, y=None, sample_weight=None):
                log.append(("StandardScaler.fit", _fp(np.asarray(X))))
                return super().fit(X, y, sample_weight=sample_weight)

        m.setattr(mod, "StandardScaler", SpyScaler)

        def observed(cls, name, defaults=None, overrides=None):
            def factory(*args, **kwargs):
                for key, value in (defaults or {}).items():
                    kwargs.setdefault(key, value)
                kwargs.update(overrides or {})
                est = cls(*args, **kwargs)
                real_fit = est.fit

                def fit(X, y, *fargs, **fkwargs):
                    log.append((f"{name}.fit", _fp((np.asarray(X), np.asarray(y)))))
                    return real_fit(X, y, *fargs, **fkwargs)

                est.fit = fit
                return est

            return factory

        hgb = observed(HistGradientBoostingClassifier, "HistGradientBoosting",
                       defaults={"min_samples_leaf": 2}, overrides={"max_iter": 30})
        m.setattr(mod, "HistGradientBoostingClassifier", hgb)
        m.setattr(mod.SP, "HistGradientBoostingClassifier", hgb)
        m.setattr(mod, "SVC", observed(SVC, "SVC"))
        m.setattr(mod, "ExtraTreesClassifier", observed(ExtraTreesClassifier, "ExtraTrees",
                                                        overrides={"n_estimators": 50, "n_jobs": 1}))

        out = mod.run_one(
            mod.PRESETS[preset], recordings, folds, k_folds=1,
            target_sr=SR, clip_s=CLIP_S, return_fold_details=True,
        )
    detail = out["fold_details"][0]
    rids = [r["recording_id"] for r in detail["test_records"]]
    proba = {rid: np.asarray(p, dtype=np.float64) for rid, p in zip(rids, detail["y_pred_proba"])}
    labels = dict(zip(rids, detail["y_pred_label"]))
    return log, proba, labels


def _same_predictions(base_p, base_l, p, l, exclude: str, what: str) -> None:
    for rid in base_p:
        if rid == exclude:
            continue
        assert np.allclose(p[rid], base_p[rid], rtol=0.0, atol=1e-9), \
            f"LEAK: test probabilities of {rid} depend on {what}"
        assert l[rid] == base_l[rid], f"LEAK: prediction for {rid} depends on {what}"


def _check(mod, preset: str, monkeypatch) -> None:
    signals = _signals()
    recordings, folds = _dataset()
    base_log, base_p, base_l = _run(mod, preset, recordings, folds, signals, monkeypatch)
    names = {name for name, _ in base_log}
    assert REACHED[preset] <= names, f"spies not reached: {sorted(REACHED[preset] - names)}"

    # 1a. One test clip's audio changes (it now sounds like another class).
    changed_audio = dict(signals)
    changed_audio[f"synthetic/{VICTIM}.wav"] = _signal(3, seed=99_999)
    log, p, l = _run(mod, preset, recordings, folds, changed_audio, monkeypatch)
    assert log == base_log, "LEAK: a test-fold clip's audio changed a fit-time input"
    _same_predictions(base_p, base_l, p, l, VICTIM, "another test clip's audio")

    # 1b. One test clip's label changes (same audio, other class).
    relabelled, relabelled_folds = _dataset(relabel_victim_to=CLASSES[1])
    log, p, l = _run(mod, preset, relabelled, relabelled_folds, signals, monkeypatch)
    assert log == base_log, "LEAK: a test-fold label changed a fit-time input"
    _same_predictions(base_p, base_l, p, l, VICTIM, "another test clip's label")

    # 2. Positive control: a training clip's audio changes.
    changed_train = dict(signals)
    changed_train[f"synthetic/{TRAIN_CLIP}.wav"] = _signal(3, seed=99_999)
    log, p, _ = _run(mod, preset, recordings, folds, changed_train, monkeypatch)
    if len(log) == len(base_log):
        reacted = {a[0] for a, b in zip(log, base_log) if a != b}
    else:
        reacted = {name for name, _ in log}
    assert SENSITIVE[preset] <= reacted, \
        f"spies did not react to a training-fold change: {sorted(SENSITIVE[preset] - reacted)}"
    assert any(not np.allclose(p[r], base_p[r], rtol=0.0, atol=1e-9) for r in base_p), \
        "test probabilities did not react to a training-fold change"


@pytest.mark.parametrize("preset", PRESETS)
def test_fitting_and_predictions_see_training_fold_only(preset, monkeypatch):
    _check(E, preset, monkeypatch)


MUTATIONS = {
    "scaler_fit_on_test_rows": (
        "            scaler = StandardScaler().fit(X_train)\n",
        "            scaler = StandardScaler().fit(np.concatenate([X_train, X_test], axis=0))\n",
    ),
    "templates_from_test_clips": (
        "            for cid, rid, p in train_items:\n                spec_by_label[cid].append(",
        "            for cid, rid, p in train_items + test_items:\n                spec_by_label[cid].append(",
    ),
    "classifier_fit_on_test_rows": (
        "            clf.fit(X_train_s, y_train_i)\n",
        "            clf.fit(np.concatenate([X_train_s, X_test_s]), np.concatenate([y_train_i, y_test_i]))\n",
    ),
    "class_prior_from_test_labels": (
        "            y_pred_i = primary_probs.argmax(axis=1)\n",
        "            primary_probs = primary_probs * (np.bincount(y_test_i, minlength=n_classes) + 1.0)[None, :]\n"
        "            y_pred_i = primary_probs.argmax(axis=1)\n",
    ),
}


def _mutant(old: str, new: str, monkeypatch):
    """Load a copy of experiments.py with one textual change, as a sibling module."""
    src = Path(E.__file__).read_text(encoding="utf-8")
    assert src.count(old) == 1, f"mutation anchor is not unique: {old!r}"
    name = "cetacean_call_id._leak_mutant"
    mod = types.ModuleType(name)
    mod.__file__ = E.__file__
    mod.__package__ = "cetacean_call_id"
    monkeypatch.setitem(sys.modules, name, mod)
    exec(compile(src.replace(old, new), E.__file__, "exec"), mod.__dict__)
    return mod


@pytest.mark.parametrize("mutation", sorted(MUTATIONS))
def test_detector_catches_injected_leaks(mutation, monkeypatch):
    old, new = MUTATIONS[mutation]
    mod = _mutant(old, new, monkeypatch)
    with pytest.raises(AssertionError, match="LEAK"):
        _check(mod, "primary_template_gbdt_discriminative", monkeypatch)
