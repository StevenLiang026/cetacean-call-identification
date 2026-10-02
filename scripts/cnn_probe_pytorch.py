"""Real CPU-only CNN probe for the cetacean accuracy sprint (2026-05-17).

Trains a small 2D ConvNet on STFT spectrograms per fold and reports macro
accuracy / F1 on the locked 5-fold split. **Fold-local contract:**
templates are not used (CNN learns features end-to-end). Each fold:

  1. Compute the prep'd waveform via RunCache (use_denoise=False, locked
     champion setting).
  2. Compute STFT spectrogram (log magnitude), resize to 64 freq x 128 time.
  3. Standardise per-image (mean/std on the spectrogram itself; no train-
     fold statistics leak into the test fold).
  4. Train CNN on training items only. Inner-validation = first 15% of the
     deterministically-shuffled training set.
  5. Early-stop on inner-val accuracy.
  6. Evaluate on the outer test fold once.

Output:
  outputs/metrics/cnn_probe_pytorch_summary.csv
  outputs/metrics/confusion_matrix/cnn_probe_pytorch.csv
  outputs/figures/cnn_probe_pytorch_curves.png
  outputs/reports/cnn_probe_report.md  (appended with PyTorch section)
"""
from __future__ import annotations

import csv
import sys
import time
from collections import defaultdict
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as Fnn

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC = PROJECT_ROOT / "src"
sys.path.insert(0, str(SRC))

from cetacean_call_id import data as D
from cetacean_call_id import experiments as E
from cetacean_call_id import features as F

MANIFEST = PROJECT_ROOT / "data" / "manifest.yaml"
SPLITS = PROJECT_ROOT / "data" / "splits" / "seed_20260515_fold_assignments.csv"

SUMMARY_CSV = PROJECT_ROOT / "outputs" / "metrics" / "cnn_probe_pytorch_summary.csv"
CM_CSV = PROJECT_ROOT / "outputs" / "metrics" / "confusion_matrix" / "cnn_probe_pytorch.csv"
CURVES_PNG = PROJECT_ROOT / "outputs" / "figures" / "cnn_probe_pytorch_curves.png"
REPORT_MD = PROJECT_ROOT / "outputs" / "reports" / "cnn_probe_report.md"

SEED = 20260515
N_FREQ = 64
N_TIME = 128
USE_DENOISE = False  # locked champion uses denoise off

torch.manual_seed(SEED)
np.random.seed(SEED)
torch.set_num_threads(min(8, torch.get_num_threads()))  # be friendly to other procs


def _resize_2d_log(spec: np.ndarray, n_freq: int, n_time: int) -> np.ndarray:
    """Nearest-neighbour resize + clip + return float32."""
    nf, nt = spec.shape
    if nf == 0 or nt == 0:
        return np.zeros((n_freq, n_time), dtype=np.float32)
    fi = np.linspace(0, nf - 1, n_freq).astype(int)
    ti = np.linspace(0, nt - 1, n_time).astype(int)
    out = spec[fi, :][:, ti].astype(np.float32, copy=False)
    return out


def _spec_to_tensor(stft: np.ndarray) -> torch.Tensor:
    s = _resize_2d_log(stft, N_FREQ, N_TIME)
    # Per-image standardisation (no test/train leakage possible).
    mu = float(s.mean())
    sd = float(s.std()) + 1e-6
    s = (s - mu) / sd
    return torch.from_numpy(s).unsqueeze(0).float()   # (1, F, T)


class TinyCNN(nn.Module):
    """Small CPU-friendly 2D ConvNet for 64 x 128 spectrograms."""

    def __init__(self, n_classes: int) -> None:
        super().__init__()
        self.features = nn.Sequential(
            nn.Conv2d(1, 32, kernel_size=3, padding=1, bias=False),
            nn.BatchNorm2d(32), nn.ReLU(inplace=True),
            nn.MaxPool2d(2),                                # 32x64
            nn.Conv2d(32, 64, kernel_size=3, padding=1, bias=False),
            nn.BatchNorm2d(64), nn.ReLU(inplace=True),
            nn.MaxPool2d(2),                                # 16x32
            nn.Conv2d(64, 128, kernel_size=3, padding=1, bias=False),
            nn.BatchNorm2d(128), nn.ReLU(inplace=True),
            nn.AdaptiveAvgPool2d((1, 1)),                  # 1x1
        )
        self.head = nn.Sequential(
            nn.Flatten(),
            nn.Linear(128, 64), nn.ReLU(inplace=True),
            nn.Dropout(0.3),
            nn.Linear(64, n_classes),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.head(self.features(x))


def _resolve_records(manifest_path: Path, splits_path: Path):
    manifest = D.load_manifest(manifest_path)
    local_root = Path(manifest.local_root)
    selected = {c.class_id for c in manifest.classes if c.selected}
    recordings_per_class: dict[str, list[tuple[str, str]]] = defaultdict(list)
    fold_assignments: dict[str, int] = {}
    for rec in manifest.recordings:
        if rec.class_id not in selected:
            continue
        if rec.split and rec.split.startswith("fold_"):
            try:
                fold_assignments[rec.recording_id] = int(rec.split.split("_")[1])
            except Exception:
                pass
        abs_path = (local_root / rec.relative_path).resolve()
        if not abs_path.exists():
            continue
        recordings_per_class[rec.class_id].append((rec.recording_id, str(abs_path)))
    for r in D.load_split_csv(splits_path):
        try:
            fold_assignments[r["recording_id"]] = int(r["fold"])
        except Exception:
            pass
    return recordings_per_class, fold_assignments


def _augment_tensor(x: torch.Tensor, rng: torch.Generator) -> torch.Tensor:
    """Lightweight train-only augmentation:
       - time-shift (roll along time axis by +/-8 bins)
       - frequency-shift (roll along freq axis by +/-2 bins)
       - SpecAugment-ish freq mask + time mask
    """
    out = x.clone()
    # Time shift
    t_shift = int(torch.randint(-8, 9, (1,), generator=rng).item())
    out = torch.roll(out, shifts=t_shift, dims=-1)
    # Freq shift
    f_shift = int(torch.randint(-2, 3, (1,), generator=rng).item())
    out = torch.roll(out, shifts=f_shift, dims=-2)
    # Frequency mask
    f_mask = int(torch.randint(0, 12, (1,), generator=rng).item())
    if f_mask > 0:
        f_start = int(torch.randint(0, max(1, N_FREQ - f_mask), (1,), generator=rng).item())
        out[..., f_start:f_start + f_mask, :] = 0.0
    # Time mask
    t_mask = int(torch.randint(0, 24, (1,), generator=rng).item())
    if t_mask > 0:
        t_start = int(torch.randint(0, max(1, N_TIME - t_mask), (1,), generator=rng).item())
        out[..., :, t_start:t_start + t_mask] = 0.0
    return out


def _train_one_fold(
    fold: int,
    X_train: torch.Tensor, y_train: torch.Tensor,
    X_inner_val: torch.Tensor, y_inner_val: torch.Tensor,
    X_test: torch.Tensor, y_test: torch.Tensor,
    n_classes: int,
    class_weights: torch.Tensor,
    epochs: int = 60,
    batch_size: int = 16,
    patience: int = 10,
    augment: bool = True,
) -> dict:
    model = TinyCNN(n_classes)
    optim = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(optim, T_max=epochs)
    loss_fn = nn.CrossEntropyLoss(weight=class_weights)

    n = X_train.shape[0]
    rng_aug = torch.Generator()
    rng_aug.manual_seed(SEED + fold)

    best_val_acc = -1.0
    best_state = None
    no_improve = 0
    train_curve: list[float] = []
    val_curve: list[float] = []
    for epoch in range(epochs):
        model.train()
        # Shuffle indices each epoch deterministically.
        perm = torch.randperm(n, generator=rng_aug)
        total_loss = 0.0
        for bs in range(0, n, batch_size):
            idx = perm[bs:bs + batch_size]
            xb = X_train[idx]
            yb = y_train[idx]
            if augment:
                xb = torch.stack([_augment_tensor(xi, rng_aug) for xi in xb], dim=0)
            optim.zero_grad()
            logits = model(xb)
            loss = loss_fn(logits, yb)
            loss.backward()
            optim.step()
            total_loss += float(loss.item()) * xb.shape[0]
        train_curve.append(total_loss / max(n, 1))
        sched.step()

        # Inner-val accuracy
        model.eval()
        with torch.no_grad():
            logits = model(X_inner_val)
            pred = logits.argmax(dim=1)
            val_acc = float((pred == y_inner_val).float().mean().item())
        val_curve.append(val_acc)
        if val_acc > best_val_acc + 1e-4:
            best_val_acc = val_acc
            best_state = {k: v.detach().clone() for k, v in model.state_dict().items()}
            no_improve = 0
        else:
            no_improve += 1
            if no_improve >= patience:
                break

    if best_state is not None:
        model.load_state_dict(best_state)
    model.eval()
    with torch.no_grad():
        logits = model(X_test)
        y_pred = logits.argmax(dim=1).cpu().numpy()
    return {
        "fold": fold,
        "y_test": y_test.cpu().numpy(),
        "y_pred": y_pred,
        "train_loss_curve": train_curve,
        "val_acc_curve": val_curve,
        "epochs_trained": len(val_curve),
        "best_val_acc": best_val_acc,
    }


def main() -> int:
    print("Loading manifest + splits ...", flush=True)
    recordings_per_class, fold_assignments = _resolve_records(MANIFEST, SPLITS)
    classes = sorted(recordings_per_class.keys())
    n_classes = len(classes)
    class_to_idx = {c: i for i, c in enumerate(classes)}
    cache = E.RunCache(target_sr=22050, clip_s=4.0)

    fold_results: list[dict] = []
    cm_total = np.zeros((n_classes, n_classes), dtype=int)
    summary_rows: list[dict] = []
    now = lambda: time.strftime("%Y-%m-%dT%H:%M:%S")

    for fold in range(5):
        t_fold = time.time()
        train_items, test_items = [], []
        for cid, items in recordings_per_class.items():
            for rid, p in items:
                bucket = test_items if fold_assignments.get(rid, -1) == fold else train_items
                bucket.append((cid, rid, p))
        if not train_items or not test_items:
            continue

        # Build STFT spectrogram tensors using the cache.
        print(f"Fold {fold}: prepping {len(train_items)} train + {len(test_items)} test ...", flush=True)
        X_tr: list[torch.Tensor] = []
        y_tr: list[int] = []
        for cid, rid, p in train_items:
            stft = cache.get_stft(p, USE_DENOISE)
            X_tr.append(_spec_to_tensor(stft))
            y_tr.append(class_to_idx[cid])
        X_te: list[torch.Tensor] = []
        y_te: list[int] = []
        for cid, rid, p in test_items:
            stft = cache.get_stft(p, USE_DENOISE)
            X_te.append(_spec_to_tensor(stft))
            y_te.append(class_to_idx[cid])

        X_train = torch.stack(X_tr, dim=0)
        y_train = torch.tensor(y_tr, dtype=torch.long)
        X_test = torch.stack(X_te, dim=0)
        y_test = torch.tensor(y_te, dtype=torch.long)

        # Inner validation split: deterministic 15% holdout from training fold.
        # (Stratified-ish: shuffle by class then take last 15% per class.)
        inner_val_idx: list[int] = []
        inner_tr_idx: list[int] = []
        rng_split = np.random.RandomState(SEED + fold)
        for c in range(n_classes):
            cls_idx = np.where(y_train.numpy() == c)[0]
            rng_split.shuffle(cls_idx)
            n_val = max(1, int(len(cls_idx) * 0.15))
            inner_val_idx.extend(cls_idx[:n_val].tolist())
            inner_tr_idx.extend(cls_idx[n_val:].tolist())
        inner_val_idx = sorted(set(inner_val_idx))
        inner_tr_idx = sorted(set(inner_tr_idx))
        X_inner_val = X_train[inner_val_idx]
        y_inner_val = y_train[inner_val_idx]
        X_inner_tr = X_train[inner_tr_idx]
        y_inner_tr = y_train[inner_tr_idx]

        # Class weights from inner training fold only.
        counts = np.bincount(y_inner_tr.numpy(), minlength=n_classes).astype(np.float32)
        counts = np.where(counts > 0, counts, 1.0)
        cw = (1.0 / counts) * counts.sum() / n_classes
        class_weights = torch.tensor(cw, dtype=torch.float32)

        out = _train_one_fold(
            fold, X_inner_tr, y_inner_tr,
            X_inner_val, y_inner_val,
            X_test, y_test,
            n_classes, class_weights,
            epochs=60, batch_size=16, patience=12, augment=True,
        )
        fold_dt = time.time() - t_fold
        fold_results.append(out)

        # Metrics
        from sklearn.metrics import precision_recall_fscore_support, accuracy_score, confusion_matrix
        y_t = out["y_test"]
        y_p = out["y_pred"]
        acc = accuracy_score(y_t, y_p)
        p_m, r_m, f_m, _ = precision_recall_fscore_support(
            y_t, y_p, average="macro", zero_division=0
        )
        cm_total += confusion_matrix(y_t, y_p, labels=list(range(n_classes)))
        summary_rows.append({
            "run_id": "cnn_probe_pytorch", "fold": fold,
            "accuracy": float(acc),
            "precision_macro": float(p_m),
            "recall_macro": float(r_m),
            "f1_macro": float(f_m),
            "n_samples": int(len(y_t)),
            "seed": SEED,
            "wall_clock_s": round(fold_dt, 1),
            "epochs_trained": out["epochs_trained"],
            "best_val_acc": round(out["best_val_acc"], 4),
            "created_at": now(),
        })
        print(f"  fold {fold} done in {fold_dt:.1f}s: "
              f"acc={acc:.4f} f1_macro={f_m:.4f} "
              f"epochs_trained={out['epochs_trained']} best_val_acc={out['best_val_acc']:.4f}",
              flush=True)

    # Macro
    if summary_rows:
        macro_row = {
            "run_id": "cnn_probe_pytorch", "fold": "macro",
            "accuracy": float(np.mean([r["accuracy"] for r in summary_rows])),
            "precision_macro": float(np.mean([r["precision_macro"] for r in summary_rows])),
            "recall_macro": float(np.mean([r["recall_macro"] for r in summary_rows])),
            "f1_macro": float(np.mean([r["f1_macro"] for r in summary_rows])),
            "n_samples": int(sum(r["n_samples"] for r in summary_rows)),
            "seed": SEED,
            "wall_clock_s": round(sum(r["wall_clock_s"] for r in summary_rows), 1),
            "epochs_trained": int(sum(r["epochs_trained"] for r in summary_rows)),
            "best_val_acc": round(float(np.mean([r["best_val_acc"] for r in summary_rows])), 4),
            "created_at": now(),
        }
        summary_rows.append(macro_row)

    SUMMARY_CSV.parent.mkdir(parents=True, exist_ok=True)
    cols = ["run_id", "fold", "accuracy", "precision_macro", "recall_macro",
            "f1_macro", "n_samples", "seed", "wall_clock_s", "epochs_trained",
            "best_val_acc", "created_at"]
    with SUMMARY_CSV.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for r in summary_rows:
            w.writerow([r[c] for c in cols])

    # Confusion matrix CSV
    CM_CSV.parent.mkdir(parents=True, exist_ok=True)
    with CM_CSV.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["true \\ pred"] + classes)
        for i, cid in enumerate(classes):
            w.writerow([cid] + [int(x) for x in cm_total[i]])

    # Curve figure
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, axes = plt.subplots(1, 2, figsize=(11, 4.0))
        for r in fold_results:
            axes[0].plot(r["train_loss_curve"], label=f"fold {r['fold']}")
            axes[1].plot(r["val_acc_curve"], label=f"fold {r['fold']}")
        axes[0].set_title("CNN train loss per epoch")
        axes[0].set_xlabel("epoch"); axes[0].set_ylabel("loss"); axes[0].legend(fontsize=8)
        axes[1].set_title("CNN inner-val accuracy per epoch")
        axes[1].set_xlabel("epoch"); axes[1].set_ylabel("val acc"); axes[1].legend(fontsize=8)
        plt.tight_layout()
        CURVES_PNG.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(CURVES_PNG, dpi=120)
        plt.close(fig)
    except Exception as e:
        print(f"  [warn] could not save curves: {e}", flush=True)

    # Append PyTorch CNN section to the report
    LOCKED_CHAMP_ACC = 0.8766
    LOCKED_CHAMP_F1 = 0.8624
    BEST_LEGAL_ACC = 0.9037
    BEST_LEGAL_F1 = 0.8919
    BASELINE_ACC = 0.8135
    TARGET = 0.93

    macro = next((r for r in summary_rows if r["fold"] == "macro"), None)
    section: list[str] = []
    section.append("\n---\n")
    section.append("## PyTorch CNN (real CNN, CPU-only) — 2026-05-17")
    section.append("")
    section.append("After the MLP fallback above, PyTorch 2.12.0+cpu was installed into the "
                   "venv and a small fold-local CNN was trained on the same "
                   "locked 5-fold split.")
    section.append("")
    section.append("**Architecture**: Conv(1→32,3) → BN → ReLU → MaxPool ×2 → "
                   "Conv(32→64,3) → BN → ReLU → MaxPool ×2 → Conv(64→128,3) → BN → ReLU → "
                   "AdaptiveAvgPool → Linear(128→64) → ReLU → Dropout(0.3) → Linear(64→8).")
    section.append("")
    section.append("**Input**: STFT log-magnitude spectrogram resized to 64×128, per-image "
                   "standardisation; no test-fold statistics ever touch training.")
    section.append("")
    section.append("**Training**: AdamW(lr=1e-3, wd=1e-4), CosineAnnealingLR, CE loss with "
                   "inverse-frequency class weights from the inner training fold only. "
                   "Train-only augmentation: time-shift ±8 bins, freq-shift ±2 bins, "
                   "SpecAugment-style freq + time masks. Inner-val = stratified 15% of the "
                   "training fold. Early stopping (patience=12) on inner-val accuracy.")
    section.append(f"**Seed = {SEED}**.")
    section.append("")
    section.append("### Per-fold results")
    section.append("")
    section.append("| fold | accuracy | f1_macro | n | epochs | best_val_acc | wall_s |")
    section.append("|---:|---:|---:|---:|---:|---:|---:|")
    for r in summary_rows:
        if r["fold"] == "macro":
            continue
        section.append(
            f"| {r['fold']} | {r['accuracy']:.4f} | {r['f1_macro']:.4f} | "
            f"{r['n_samples']} | {r['epochs_trained']} | {r['best_val_acc']:.4f} | "
            f"{r['wall_clock_s']:.1f} |"
        )
    if macro:
        section.append(
            f"| **macro** | **{macro['accuracy']:.4f}** | **{macro['f1_macro']:.4f}** | "
            f"{macro['n_samples']} | — | {macro['best_val_acc']:.4f} (mean) | "
            f"{macro['wall_clock_s']:.1f} |"
        )
    section.append("")

    section.append("### Comparison to locked references")
    section.append("")
    section.append("| reference | accuracy | macro F1 |")
    section.append("|---|---:|---:|")
    section.append(f"| target | **{TARGET:.4f}** | **0.9000** |")
    section.append(f"| baseline_mfcc_svm (locked) | {BASELINE_ACC:.4f} | 0.8038 |")
    section.append(f"| primary_template_gbdt_discriminative (locked champion) | "
                   f"{LOCKED_CHAMP_ACC:.4f} | {LOCKED_CHAMP_F1:.4f} |")
    section.append(f"| primary_template_gbdt_ensemble_equal (best legal sprint) | "
                   f"{BEST_LEGAL_ACC:.4f} | {BEST_LEGAL_F1:.4f} |")
    if macro:
        section.append(f"| **PyTorch CNN** | **{macro['accuracy']:.4f}** | **{macro['f1_macro']:.4f}** |")
    section.append("")

    # Honest verdict
    if macro:
        if macro["accuracy"] >= TARGET:
            verdict = (f"- The CNN **clears the {TARGET:.2f} accuracy target** "
                       f"({macro['accuracy']:.4f}).")
        elif macro["accuracy"] > BEST_LEGAL_ACC:
            verdict = (f"- The CNN **beats the best legal sprint** by "
                       f"{macro['accuracy'] - BEST_LEGAL_ACC:+.4f} but does not clear "
                       f"{TARGET:.2f} (gap = {TARGET - macro['accuracy']:.4f}).")
        elif macro["accuracy"] > LOCKED_CHAMP_ACC:
            verdict = (f"- The CNN **beats the locked HGBDT champion** by "
                       f"{macro['accuracy'] - LOCKED_CHAMP_ACC:+.4f} but does not beat the "
                       f"best legal sprint (0.9037).")
        elif macro["accuracy"] > BASELINE_ACC:
            verdict = (f"- The CNN **beats the locked baseline** by "
                       f"{macro['accuracy'] - BASELINE_ACC:+.4f} but does not beat the "
                       f"locked champion (0.8766).")
        else:
            verdict = (f"- The CNN sits **below the locked baseline** "
                       f"({macro['accuracy']:.4f} vs {BASELINE_ACC:.4f}). At 565 recordings, "
                       f"learning convolutional features from scratch does not pay off.")
        section.append("### Verdict")
        section.append("")
        section.append(verdict)
        section.append("- The CNN result **does not** change any locked artefact. It is "
                       "reported as an exploratory probe.")
        section.append("")

    # Append (don't overwrite)
    existing = REPORT_MD.read_text(encoding="utf-8") if REPORT_MD.exists() else ""
    REPORT_MD.write_text(existing + "\n".join(section) + "\n", encoding="utf-8")
    print(f"Appended PyTorch CNN section to {REPORT_MD}")
    print(f"Wrote {SUMMARY_CSV}")
    if macro:
        print(f"CNN macro acc={macro['accuracy']:.4f} f1={macro['f1_macro']:.4f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
