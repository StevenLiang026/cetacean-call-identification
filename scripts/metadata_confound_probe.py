"""Metadata confound probe: how much of the species label is predictable from clip metadata alone?

Reads only ``data/manifest.yaml`` and the locked fold file (no audio). For each locked
fold it fits trivial classifiers on the training fold and scores the test fold:

* majority class of the training fold (the prior);
* duration only: k-nearest neighbours (k = 7) on log clip duration;
* sample rate only: most frequent training class for each original sample rate
  (an unseen rate falls back to the training majority class);
* duration + sample rate: k-nearest neighbours (k = 7) on standardised
  [log duration, log sample rate].

Accuracy is computed per fold and averaged over folds, the same convention as the
locked results. Outputs:

* ``outputs/reports/metadata_confound_probe.md``  (human-readable)
* ``outputs/metrics/metadata_confound_probe.json`` (machine-readable)

Run from the repository root:  python scripts/metadata_confound_probe.py
"""
from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import yaml
from sklearn.neighbors import KNeighborsClassifier
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "data" / "manifest.yaml"
SPLITS = ROOT / "data" / "splits" / "seed_20260515_fold_assignments.csv"
OUT_MD = ROOT / "outputs" / "reports" / "metadata_confound_probe.md"
OUT_JSON = ROOT / "outputs" / "metrics" / "metadata_confound_probe.json"
K = 7


def load() -> list[dict]:
    manifest = yaml.safe_load(MANIFEST.read_text(encoding="utf-8"))
    by_rid = {r["recording_id"]: r for r in manifest["recordings"]}
    rows = []
    with SPLITS.open(encoding="utf-8", newline="") as fh:
        for s in csv.DictReader(fh):
            rec = by_rid[s["recording_id"]]
            assert rec["class_id"] == s["class_id"], s["recording_id"]
            rows.append({
                "recording_id": s["recording_id"],
                "class_id": s["class_id"],
                "fold": int(s["fold"]),
                "duration_s": float(rec["duration_s"]),
                "sample_rate_hz": int(rec["sample_rate_hz"]),
            })
    return rows


def fold_scores(rows: list[dict]) -> dict[str, list[float]]:
    folds = sorted({r["fold"] for r in rows})
    scores: dict[str, list[float]] = defaultdict(list)
    for f in folds:
        tr = [r for r in rows if r["fold"] != f]
        te = [r for r in rows if r["fold"] == f]
        y_tr = np.array([r["class_id"] for r in tr])
        y_te = np.array([r["class_id"] for r in te])
        majority = Counter(y_tr).most_common(1)[0][0]

        scores["majority_prior"].append(float(np.mean(y_te == majority)))

        d_tr = np.log([[r["duration_s"]] for r in tr])
        d_te = np.log([[r["duration_s"]] for r in te])
        knn = KNeighborsClassifier(n_neighbors=K).fit(d_tr, y_tr)
        scores["duration_only_knn7"].append(float(np.mean(knn.predict(d_te) == y_te)))

        by_rate: dict[int, Counter] = defaultdict(Counter)
        for r in tr:
            by_rate[r["sample_rate_hz"]][r["class_id"]] += 1
        pred = [by_rate[r["sample_rate_hz"]].most_common(1)[0][0] if r["sample_rate_hz"] in by_rate else majority
                for r in te]
        scores["sample_rate_only_lookup"].append(float(np.mean(np.array(pred) == y_te)))

        b_tr = np.log([[r["duration_s"], r["sample_rate_hz"]] for r in tr])
        b_te = np.log([[r["duration_s"], r["sample_rate_hz"]] for r in te])
        sc = StandardScaler().fit(b_tr)
        knn2 = KNeighborsClassifier(n_neighbors=K).fit(sc.transform(b_tr), y_tr)
        scores["duration_plus_rate_knn7"].append(float(np.mean(knn2.predict(sc.transform(b_te)) == y_te)))
    return scores


def per_class_table(rows: list[dict]) -> list[dict]:
    out = []
    for cid in sorted({r["class_id"] for r in rows}):
        rs = [r for r in rows if r["class_id"] == cid]
        dur = np.array([r["duration_s"] for r in rs])
        rates = Counter(r["sample_rate_hz"] for r in rs)
        top_rate, top_n = rates.most_common(1)[0]
        out.append({
            "class_id": cid,
            "n": len(rs),
            "median_duration_s": round(float(np.median(dur)), 2),
            "share_under_1s": round(float(np.mean(dur < 1.0)), 2),
            "distinct_sample_rates": len(rates),
            "top_sample_rate_hz": top_rate,
            "top_rate_share": round(top_n / len(rs), 2),
        })
    return out


def main() -> None:
    rows = load()
    scores = fold_scores(rows)
    table = per_class_table(rows)
    summary = {k: round(float(np.mean(v)), 4) for k, v in scores.items()}
    result = {
        "n_recordings": len(rows),
        "n_folds": len({r["fold"] for r in rows}),
        "k_neighbours": K,
        "mean_accuracy_over_folds": summary,
        "per_fold_accuracy": {k: [round(x, 4) for x in v] for k, v in scores.items()},
        "per_class": table,
    }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")

    lines = [
        "# Metadata confound probe",
        "",
        "Can the species label be predicted from clip metadata alone, without listening to the audio?",
        "Inputs are `data/manifest.yaml` and the locked fold file; no audio is read.",
        f"Accuracy is per fold, averaged over the {result['n_folds']} locked folds ({len(rows)} recordings).",
        "Generated by `scripts/metadata_confound_probe.py`.",
        "",
        "| probe | mean accuracy |",
        "|---|---:|",
        f"| majority class of the training fold (prior) | {summary['majority_prior']:.4f} |",
        f"| clip duration only (k-NN, k = {K}, log duration) | {summary['duration_only_knn7']:.4f} |",
        f"| original sample rate only (most frequent class per rate) | {summary['sample_rate_only_lookup']:.4f} |",
        f"| duration + sample rate (k-NN, k = {K}) | {summary['duration_plus_rate_knn7']:.4f} |",
        "",
        "Per-class metadata:",
        "",
        "| class_id | n | median duration (s) | share under 1 s | distinct original sample rates | most common rate (Hz) | its share |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for t in table:
        lines.append(
            f"| `{t['class_id']}` | {t['n']} | {t['median_duration_s']:.2f} | {t['share_under_1s']:.2f} | "
            f"{t['distinct_sample_rates']} | {t['top_sample_rate_hz']} | {t['top_rate_share']:.2f} |"
        )
    lines += [
        "",
        "Reading: metadata that says nothing about the animal still separates the species well above the prior.",
        "Original sample rates are concentrated per species, which suggests that each species' clips come from",
        "a small number of recording setups; the mirror used here does not keep tape or cut identifiers, so",
        "folds cannot be grouped by recording session. All clips are resampled to 22.05 kHz and zero-padded to",
        "4 s before feature extraction, but duration can still reach the features through energy and spectral",
        "statistics. Cross-validated accuracies in this repository should be read with this in mind.",
        "",
    ]
    OUT_MD.write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps(result["mean_accuracy_over_folds"], indent=2))
    print(f"wrote {OUT_MD.relative_to(ROOT)} and {OUT_JSON.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
