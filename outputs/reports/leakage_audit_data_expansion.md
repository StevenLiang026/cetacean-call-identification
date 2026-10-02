# Leakage audit — data expansion pack (2026-05-17)

## TL;DR

**No new data was added** (the IA Best-Of expansion was a 0-recording
no-op after waveform-hash dedup against the HF mirror). Therefore the
locked manifest, splits, and final-result lock files were **not
touched**; there is no expanded-split experiment to audit for fold
leakage. The optional MLP probe used the *same locked split* and the
*same fold-local feature pipeline* as the champion, so the audit reduces
to verifying those properties.

## What this audit covers

1. **Source dedup** — every IA Best-Of recording was hashed and compared
   to the HF mirror; only unique ones would have been kept. None were
   unique. So no overlap was introduced.
2. **Locked artefacts unchanged.**
3. **MLP probe respects fold-local training**.

## 1. Source dedup (no overlap can sneak in)

`scripts/expand_inventory.py::_decimated_waveform_hash`:

```python
idx = np.linspace(0, x.size - 1, 64).astype(int)
decim = x[idx]
quant = np.round(decim * 1000).astype(np.int32)
h = hashlib.sha1()
h.update(quant.tobytes())
h.update(f"{x.size}|{int(np.round(np.sum(x ** 2) * 100))}".encode("utf-8"))
```

The hash combines a decimated waveform fingerprint + duration + energy
bucket. Two byte-identical recordings (even with different headers)
collide; two genuinely different recordings of similar length do not.
The script first builds the HF hash set, then for each IA file refuses
to keep it if its hash is already in the HF set.

Result for this run:

| class | IA files | kept_unique | duplicate_of_hf |
|---|---:|---:|---:|
| long_finned_pilot_whale | 70 | 0 | 70 |
| short_finned_pilot_whale | 67 | 0 | 67 |
| melon_headed_whale | 63 | 0 | 63 |
| **total** | **200** | **0** | **200** |

Because no IA recording was kept, `data/raw/watkins/extracted_v2/`
is empty (the script created class subdirs but wrote no files), and no
new entry could possibly land in the locked manifest, the locked split,
or any sprint CSV. There is no train/test recording-id overlap *that
could exist*.

## 2. Locked artefacts untouched

Files that **must** be unchanged after this pack:

- `outputs/reports/final_result_lock.md`
- `outputs/reports/reproducibility_audit.md`
- `outputs/reports/research_baseline_state.md`
- `data/manifest.yaml`
- `data/splits/seed_20260515_fold_assignments.csv`
- `outputs/metrics/research_method_summary.csv`
- `outputs/metrics/research_per_class.csv`
- `outputs/metrics/accuracy_sprint_summary.csv`
- `outputs/archive/night3_final_20260517/`
- `outputs/archive/pre_accuracy_sprint_20260517/`

None of the scripts run by this pack write to any of those paths.
`scripts/expand_inventory.py` only writes to
`outputs/reports/data_expansion_inventory.md` and
`outputs/metrics/data_expansion_class_counts.csv`. `scripts/cnn_probe.py`
writes only to `outputs/reports/cnn_probe_report.md` and
`outputs/metrics/cnn_probe_summary.csv`.

## 3. MLP probe fold-local

`scripts/cnn_probe.py` builds the discriminative templates and the
`StandardScaler` from each outer-training fold only:

```python
spec_by_label = {c: [] for c in classes}
for cid, rid, p in train_items:                  # train_items, NOT test
    spec_by_label[cid].append(cache.get_stft(p, CFG.use_denoise))
templates_map = T.build_class_templates(
    spec_by_label, k_per_class=CFG.k_per_class,
    strategy=CFG.template_strategy,
)
...
X_train, _, _ = E._build_features_for_split(train_items, CFG, cache, templates_map)
X_test, _, _ = E._build_features_for_split(test_items,  CFG, cache, templates_map)
scaler = StandardScaler().fit(X_train)           # train only
```

The MLPClassifier uses `early_stopping=True, validation_fraction=0.15`
which carves the *training* fold further into train + inner-validation;
the outer test fold is touched only at prediction time. Same contract
as the locked champion.

## 4. No raw audio in repo

`Glob` for `**/*.{wav,mp3,flac,parquet,zip,tar,gz}` under
`<workspace>/cetacean-call-identification/` returns no files
(verified at the end of every pack since Night 1).

## Verdict

**Audit clean.** The data-expansion pack did not introduce any new
recordings, did not modify any locked artefact, and the optional MLP
probe was trained per the same fold-local contract as the locked
champion. The 0.93 target was not reached; the locked numbers stand.
