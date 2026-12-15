# cetacean-call-identification

Species identification of eight acoustically similar delphinids from short passive-acoustic clips: a locked,
reproducible cross-validation benchmark on the Watkins Marine Mammal Sound Database, with a template-matching +
gradient-boosting pipeline, a classical baseline, single-factor ablations, neural probes, behavioural leakage tests,
and a written account of what the numbers do and do not show.

> **中文摘要** 基于被动声学片段的 8 种声学相似海豚科物种识别,这是项目结题阶段的基准实现:Watkins 库 565 段录音,
> 5 折交叉验证,折为逐段随机分配的固定文件。特征为 MFCC 与谱统计量,加上用判别式选出的 STFT 模板分别与 STFT、CWT
> 对数幅度谱做平移余弦匹配得到的相似度与谱图统计量,共 127 维,分类器为梯度提升树;附基线、单因素消融、神经网络对照、
> 行为式泄漏测试与复现审计。
> 第 5 节如实列出局限:物种与原始录音设备高度相关,只用原始采样率就能达到 0.57 的准确率,先验只有 0.20;基线开着去噪而
> 规范模型关着;加入 DCLDE 片段的实验存在录音级泄漏,只作记录,不作性能声明。项目前期的探索阶段见文末 Project history。

| Watkins only · 565 recordings · 5 folds | Accuracy | Macro F1 |
|---|---:|---:|
| MFCC + SVM baseline (its preset has denoising on; see section 5) | 0.8233 | 0.8067 |
| **`primary_template_gbdt_discriminative`** (canonical, locked) | **0.8766** | **0.8624** |
| `primary_template_gbdt_ensemble_equal` (best of six sprint variants, same folds) | 0.9037 | 0.8919 |

Accuracy and macro F1 are computed on each test fold and averaged over the five folds. In the CSVs and reports,
rows labelled `macro` and the label "Accuracy (macro)" mean this fold average, not a class-balanced accuracy.
Section 5 explains why these cross-validated numbers are likely optimistic for new recordings.

![Confusion matrix of the canonical model, summed over the five test folds](outputs/figures/final_confusion_matrix.png)

## 1. Problem

Passive acoustic monitoring produces short clips of whistles and clicks whose species of origin is often ambiguous.
The benchmark is a **closed-set, 8-class** problem chosen to be hard: the classes are delphinids, including two pilot
whales and the melon-headed whale, whose whistle frequency ranges overlap.

| class_id | species | recordings |
|---|---|---:|
| `spinner_dolphin` | Spinner dolphin | 114 |
| `striped_dolphin` | Striped dolphin | 81 |
| `long_finned_pilot_whale` | Long-finned pilot whale | 70 |
| `short_finned_pilot_whale` | Short-finned pilot whale | 67 |
| `clymene_dolphin` | Clymene dolphin | 63 |
| `melon_headed_whale` | Melon-headed whale | 63 |
| `white_sided_dolphin` | White-sided dolphin | 55 |
| `common_dolphin` | Common dolphin | 52 |
| | **total** | **565** |

Protocol: clips are resampled to 22 050 Hz, peak-normalised and padded or truncated to 4.0 s. Evaluation is 5-fold
cross-validation with a fixed fold file (`data/splits/seed_20260515_fold_assignments.csv`, seed 20260515). The folds
were drawn uniformly at random per recording, **not stratified by species**, so class counts per fold vary; clymene
dolphin, for example, has between 6 and 18 clips per fold. Everything fitted inside a fold sees the training fold
only; `tests/test_leakage.py` tests this behaviourally (section 4). The most frequent confusions are white-sided →
clymene dolphin (6 clips) and long-finned → short-finned pilot whale (5), followed by four pairs at 4 clips each,
among them common → striped dolphin (`outputs/reports/error_analysis.md`).

## 2. Method

```
clip ─▶ resample to 22 050 Hz ─▶ [spectral-subtraction denoise: off in the canonical model]
     ─▶ peak-normalise ─▶ pad or truncate to 4.0 s
     ├─▶ MFCC (13) mean and std + 5 spectral statistics ─────────────────────── 31 features
     ├─▶ STFT log-magnitude (nperseg 512, hop 256) ─▶ template matching ──────── 48 features
     └─▶ CWT log-magnitude (cmor1.5-1.0, 32 scales) ─▶ template matching ─────── 48 features
     ─▶ StandardScaler ─▶ HistGradientBoostingClassifier (200 iterations, learning rate 0.08)
```

127 features in total.

* **Template selection.** Inside each training fold, K = 3 templates per class are chosen from the training clips'
  STFT spectrograms, resized to 64 × 64 by nearest-neighbour sampling and L2-normalised. Each candidate is scored by
  `cos(clip, own class centre) − max cos(clip, other class centre) + 0.5 · diversity`, where diversity is the
  negative of the largest similarity to templates already chosen; the selection is deterministic.
* **Template-match features.** A clip's STFT spectrogram, resized and normalised the same way, is compared with all
  24 templates by cosine similarity under circular time shifts of 0, ±2, ±4 and ±8 bins. The block keeps the best
  similarity per template (24), the per-class maximum and mean (8 + 8), the top-two class scores and their margin
  (3), and five spectrogram summary statistics (5).
* **The CWT block reuses the STFT templates.** The CWT scalogram has its rows ordered from high to low frequency on
  a logarithmic scale, so after the same resizing its axes do not correspond to those of the STFT templates it is
  scored against. The block is an empirical extra view that the classifier may or may not use, not a matched CWT
  template bank.
* **Classifier.** `HistGradientBoostingClassifier` on standardised features with a fixed seed.
* **Accuracy-sprint ensemble.** An equal-weight soft vote of four components trained on the same training fold:
  HistGBDT on the template features combined with a 64-feature acoustic block (in place of the 31 classical
  features), HistGBDT on the 64-feature block alone, an RBF SVM on the 31 classical features, and extra trees
  (400 trees) on the 64-feature block.
* **Locked results.** Final numbers are frozen in lock files (`outputs/reports/final_result_lock.md`,
  `outputs/reports/expanded_result_lock.md`); the CLI refuses to overwrite them. Each run records a `config_hash`,
  the first eight hex digits of a SHA-1 over the model recipe (`RunConfig`, which includes the run id, so renamed
  copies of one recipe hash differently). The hash does not cover the manifest, fold file or seed, so a run is
  identified by the hash together with those files.

Design decisions and their rationale are in `docs/decisions.md`, the experiment matrix in `docs/experiments.md`,
and pipeline internals in `docs/architecture.md`; these are development records (section "Development notes").

## 3. Results

All rows use the 565 Watkins recordings and the locked fold file; numbers are fold-averaged. The baseline preset runs
with spectral-subtraction denoising on; every other row has it off.

| run_id | accuracy | macro F1 | what it is |
|---|---:|---:|---|
| `baseline_mfcc_svm` | 0.8233 | 0.8067 | 31 classical features, RBF SVM with C = 2.0 and gamma = "scale", not tuned |
| `primary_template_gbdt_no_denoise` | 0.8719 | 0.8609 | canonical pipeline with greedy template selection |
| **`primary_template_gbdt_discriminative`** | **0.8766** | **0.8624** | **canonical locked model** |
| `primary_template_gbdt_ensemble_equal` | 0.9037 | 0.8919 | four-component ensemble, best of six sprint variants |
| `mlp_wide` (probe) | 0.8510 | 0.8346 | MLP on templates + the 64-feature acoustic block |
| PyTorch CNN (probe) | 0.6076 | 0.5692 | small CNN trained from scratch on 64 × 128 STFT images |

Because all models share the same folds, comparisons are made fold by fold. Against the baseline the canonical model
gains 5.3 accuracy points on average, with per-fold differences of +1.7, +3.6, +8.7, 0.0 and +12.6 points: better
on four folds, tied on one. The ensemble adds a further 2.7, with per-fold differences of +3.5, +3.6, +0.9, +4.8
and +0.8: better on all five. Per-fold accuracies of the canonical model range from 0.8190 to 0.9130. The
accuracy sprint ran eight configurations on the same folds: the canonical model, the baseline and six variants, of
which the ensemble scored highest.

An earlier lock that capped each class at 80 clips (530 recordings) recorded 0.8135 / 0.8038 for the baseline and
0.8482 / 0.8379 for a greedy-template model (`outputs/metrics/summary_metrics.csv`). Those rows are kept for the
record and are not comparable with the table above; the gains quoted in the lock file and several reports
(+6.31 and +9.02 points) are measured against that 0.8135.

### Single-factor ablations

| factor | setting | accuracy | folds better / worse / tied |
|---|---|---|---|
| template selection (no denoise, 1-D matching) | greedy → discriminative | 0.8719 → **0.8766** | 3 / 2 / 0 |
| 2-D aligned matching (greedy templates) | off → on | 0.8719 → 0.8650 | 1 / 3 / 1 |
| 48-feature fused block in place of the 31 classical features | off → on | 0.8766 → 0.8765 | 1 / 3 / 1 |
| spectral-subtraction denoise (discriminative) | off → on | 0.8766 → 0.8270 | 0 / 5 / 0 |
| templates per class K (discriminative) | 3 → 5 / 3 → 7 | **0.8766** → 0.8641 / 0.8625 | 0 / 4 / 1 and 1 / 4 / 0 |
| classifier on the canonical features | HistGBDT → random forest / classic GBDT | **0.8766** → 0.8505 / 0.8256 | 0 / 4 / 1 and 0 / 5 / 0 |

Each row changes one setting, and the last column counts the folds on which the variant is better, worse or tied
against the setting on the left. Denoising and the choice of classifier have consistent effects. The discriminative
template selection that defines the canonical model is not consistently better than greedy selection: better on
three folds, worse on two. Explanations such as "denoising removes broadband structure that the templates rely on"
are hypotheses that were not tested here.

Per-class F1 of the canonical model: spinner 0.927 · melon-headed 0.925 · striped 0.877 · long-finned pilot 0.864 ·
short-finned pilot 0.842 · white-sided 0.833 · clymene 0.819 · common 0.812 (`outputs/metrics/research_per_class.csv`;
`outputs/figures/per_class_f1_bars.png` plots the same values, although its axis label reads "macro F1").

`outputs/README.md` maps the output directories and lists every confusion-matrix CSV with its data set. Some files that
later DCLDE runs had overwritten under Watkins run-id names were moved to `outputs/dclde2011/`, and the Watkins
versions were restored from the re-run directories.

### DCLDE 2011 runs: not performance estimates

The repository also records two runs that use DCLDE 2011 data: an expanded 8-class run that adds 889 development
clips for three classes (1,454 recordings, 0.9574 / 0.9252, `configs/expanded_dclde_locked.yaml`; it re-draws the
folds of the Watkins clips too) and a 3-class DCLDE-only benchmark (1,125 clips: 889 development, 236 evaluation). **Neither number is a valid generalisation estimate.** The DCLDE clips are 4 s
windows cut from long source recordings, and folds were assigned per window: all 15 source recordings in the
expanded run, and all 30 in the 3-class benchmark, have windows in several folds, so the classifier is tested on
windows from recordings it was trained on. The original audit (`outputs/reports/leakage_audit_dclde2011_t531.md`)
checked recording-ID uniqueness only and missed this. Correction notes were added to that audit, to the DCLDE
reports, to the config and to every document under `docs/`; the citation template inside
`outputs/reports/expanded_result_lock.md`, which is locked, is superseded by this section. `cetacean_call_id audit`
now checks whether clips of one source recording span folds and fails for the expanded config. A valid version would
group folds by source recording and re-run; that has not been done.

## 4. Reproduce

Run everything from the repository root, inside the virtual environment created here.

```bash
python -m venv .venv && . .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pip install -e . --no-deps
python -m pytest tests/                               # runs without audio; the 2 end-to-end audit tests skip
```

`requirements-verified.txt` lists the package versions with which the tests and CLI checks below were last run; the
versions used for the original May 2026 runs were not recorded beyond Python 3.14.4. The behavioural leakage tests
in `tests/test_leakage.py` take about two minutes on a laptop CPU. On synthetic audio, for six presets, they check that
changing one test clip's audio or label leaves every fit-time input (scaler, templates, augmentation, ensemble
components and weights, specialists, and every classifier's `fit`) and the other test clips' probabilities and labels
unchanged, while changing a training clip changes them. Four leaks injected into a copy of `experiments.py` must each
be reported (`test_detector_catches_injected_leaks`). The tests do not check how folds are built, and a leak that
acts only through a selection that one test clip does not change can escape them.

Audio is not distributed with this repository (license and size). The clips used here come from a community
parquet mirror on Hugging Face (four shards, 1,697 rows in all, about 1.2 GB), used because the official WHOI hosts
were under maintenance; the curators' terms (academic and personal use only; see the reposting caveat in
`docs/data.md`) apply to anything downloaded from it. Download the mirror and extract the clips of the eight
classes (565 recordings) with

```bash
hf download confit/wmms-parquet --repo-type dataset --local-dir data/raw/watkins/hf_parquet
python scripts/inventory_extract.py --hf-root data/raw/watkins/hf_parquet \
  --extract-root data/raw/watkins/extracted --project-root /tmp/scratch-project
```

The script also writes a manifest, a fold file, `outputs/reports/data_inventory.md` and
`outputs/metrics/class_sample_counts.csv` under `--project-root`, so point that option at a scratch directory: with
`--project-root .` it would overwrite those tracked files, including the locked `data/manifest.yaml` and fold file.
The clips must end up as

```
data/raw/watkins/extracted/<class_id>/<recording_id>.wav      # Watkins
data/raw/dclde2011/clips/development/<class_id>/...wav        # optional DCLDE 2011 data
data/raw/dclde2011/clips/evaluation/<class_id>/...wav         # optional, 3-class DCLDE benchmark only
```

Then, with one config per locked result:

```bash
python -m cetacean_call_id doctor    --config configs/watkins_only_locked.yaml   # environment, manifest, lock files
python -m cetacean_call_id report    --config configs/watkins_only_locked.yaml   # locked metrics + caveats
python -m cetacean_call_id audit     --config configs/watkins_only_locked.yaml   # manifest, split and audio checks
python -m cetacean_call_id reproduce --config configs/watkins_only_locked.yaml   # full 5-fold re-run
python -m cetacean_call_id demo-predict --config configs/watkins_only_locked.yaml --audio path/to/clip.wav
```

* `doctor` checks the config's own lock file by size and SHA-256 and the other lock file by presence; it expects to
  run inside a virtual environment.
* On a fresh checkout without audio, `doctor` passes all 15 checks. `audit` passes 7 of 8 for the Watkins config and
  7 of 9 for the expanded config, and exits with status 1: the sampled-audio check fails until the audio is in
  place, and for the expanded config the source-recording check fails by design.
* `report` also writes `outputs/reports/report_<config>.md`, which is git-ignored.
* `reproduce` re-runs the locked experiment into the config's `output_subtree` (for example
  `outputs/reproduce_watkins_only/`), appends to the summary CSV there, compares the row written by this run with
  the locked values (tolerance ±0.001) and rewrites `outputs/reports/reproduce_<config>.md`. It took about five
  minutes on the original laptop; the CLI prints an estimate of up to an hour and sets no time limit.

The equivalent direct command for the canonical model, writing to a fresh directory so that tracked outputs are not
touched:

```bash
python scripts/run_experiment.py --manifest data/manifest.yaml \
  --splits data/splits/seed_20260515_fold_assignments.csv \
  --runs primary_template_gbdt_discriminative --folds 5 --max-per-class 120 \
  --outputs-root outputs/rerun \
  --summary-csv-name research_method_summary.csv --per-class-csv-name research_per_class.csv
```

`python scripts/metadata_confound_probe.py` regenerates the metadata probe of section 5 from the manifest and the
locked fold file, without audio.

## 5. Known limitations

* **Species is confounded with recording setup.** The mirror used here keeps no tape or cut identifiers, so folds
  cannot be grouped by recording session. Metadata alone predicts the species well above the 0.2028 prior under the
  locked folds: the original sample rate gives 0.5682 and clip duration 0.3035
  (`outputs/reports/metadata_confound_probe.md`). Resampling to 22.05 kHz and padding to 4 s remove neither the
  channel characteristics of a recording setup nor all duration cues, so part of what any model here learns may be
  the recording setup rather than the animal. The cross-validated accuracies are likely optimistic for recordings
  from new setups.
* **The baseline is not a matched comparison.** The baseline preset runs with spectral-subtraction denoising on and
  the canonical model with it off. Denoising costs the canonical model 5.0 points; its effect on the baseline was not
  measured. Neither model was tuned. The 5.3-point gain therefore mixes features, classifier and preprocessing.
* **Model selection used the evaluation folds.** There is no untouched hold-out set. The canonical model was chosen
  among the variants of one sweep, and the ensemble among six sprint variants, by accuracy on the same five folds;
  both estimates carry selection bias, the ensemble's more.
* **Folds are random, not stratified.** Per-class counts per fold vary, which adds to the fold-to-fold spread of
  about nine points.
* **Small data.** 565 recordings, and the smallest class has 52 (common dolphin). The CNN result means "not at this
  data scale", not "CNNs do not work".
* **Closed set.** There is no rejection of unknown species, noise-only clips or multi-species clips.
* **Reproducibility scope.** Re-runs reproduced the full-precision metrics exactly on the original Windows machine
  with Python 3.14.4. The package versions of that environment were not recorded, and other platforms, BLAS builds
  and thread counts are untested.
* **Data provenance.** The Watkins audio came from a community parquet mirror while the official WHOI hosts were
  under maintenance; the curators allow academic and personal use only.
* **DCLDE runs** leak across folds; see section 3.

## Project history

The work ran in two phases under a university student research training programme (SRTP, October 2024 to
May 2026).

* **Phase 1, from October 2024: exploratory work.** A four-person team led by the author explored classifiers on a
  smaller 6-class dataset. That code base and dataset are **not** in this repository, and no result from that
  phase is reported here.
* **Phase 2, May 2026, this repository: locked benchmark.** The problem was re-posed as a closed-set benchmark on
  the Watkins database with a fixed fold file, a classical baseline, ablations, neural probes and a reproducibility
  audit, so that every number in the result tables has a run id behind it, and the canonical model and the baseline
  were re-run (`outputs/reproduce_watkins_only/`, `outputs/reproducibility_check/`, `outputs/baseline_recheck/`).

## Repository layout

```
src/cetacean_call_id/   audio I/O, features, template selection, experiments, CLI, lock guard
tests/                  unit tests and behavioural leakage tests (test_leakage.py)
configs/                one YAML per locked result: recipe, expected metrics, caveats
data/                   manifests and the locked fold files (no audio)
scripts/                run_experiment.py, sweeps, analysis, data extraction, CNN probes, metadata probe
outputs/                metrics, figures and reports; outputs/README.md maps them
docs/                   development-time design, data and experiment records
```

## Development notes

The phase-2 code and documentation were written in May 2026 in short, time-boxed sprint sessions. The research
question, benchmark protocol, method choices, ablation design, result-locking rules and reported numbers were set
and reviewed by the author.

Reading the development records under `docs/` and `outputs/reports/`:

* "Night 1", "Night 2" and "Night 3" are the sprint sessions of 15, 16 and 17 May 2026. A "pack" is the task brief
  of one time-boxed session, "T-5xx" numbers are its task ids, and "autonomous" refers to those
  unattended sessions. "Defense" and "thesis" refer to the programme's final defense in May 2026.
* The records describe the folds as species-stratified; the generating function, despite its name, assigns folds
  uniformly at random (`scripts/inventory_extract.py`).
* `outputs/archive/` and `tasks/`, which these records and the lock files cite, were working directories and are not
  included; the earlier-lock rows they point to are in `outputs/metrics/summary_metrics.csv`. The records also name
  planned or relocated outputs that do not exist here, such as `outputs/reports/run_summary.md` and
  `outputs/metrics/confusion_matrix.csv`; `outputs/README.md` lists what does exist.
* Adding six fields to the run configuration on 17 May changed the `config_hash` of the canonical run from
  `fc30f1d6`, recorded in the lock file, to `fcc02543`, produced by the current code and used in `configs/`; the
  metrics are identical (`outputs/metrics/research_method_summary.csv` and `accuracy_sprint_summary.csv`).
* Status banners at the top of some documents describe the state at the time of writing; each document under `docs/`
  now starts with a note listing where the README supersedes it.

Publication pass, October 2026. Changes relative to the development repository:

1. Absolute local paths were replaced by repository-relative ones in manifests, configs, scripts, documents,
   reports and the two lock files. The lock files' sizes and SHA-256 hashes in `configs/` were updated, and lock
   verification moved from modification time to content hash. `.gitattributes` stops Git from converting the
   lock files' LF line ends on checkout (as `core.autocrlf=true` would on Windows), so the hashes hold on any clone.
2. Removed: administrative documents of the research programme, presentation slides and figures, the
   `outputs/archive/` tree, task notes, the task briefs (`*_goal.md`) and scripts that generated defense documents.
3. Privacy: a local directory reference, the name of an unrelated local project and the account names of individual
   uploaders of third-party mirrors were removed from `docs/`; dataset URLs keep their namespaces as sources.
4. Wording: package metadata, code comments, docstrings, CLI help texts and the configs' result names, caveats,
   source summaries and forbidden claims were reworded or extended, and the canonical config's
   `config_hash_expected` was updated as described above. A few records and probe scripts were reworded, and a demo
   report notes that its clip was in the training data.
5. Tests: signature-only "leakage" checks were replaced by the behavioural tests of section 4; citations of the old
   checks in the records now point to them. A report test no longer writes into the repository, an argparse test
   exercises the real parser, the end-to-end audit tests that need audio skip without it, and two audit tests cover
   the new source-recording check.
6. CLI fixes: `reproduce` compares the summary row written by its own run instead of the first row in the file, so
   the comparison can fail; the lock-file modification time is no longer required when a hash is recorded; `audit`
   checks whether clips of one source recording span folds. `run_one` also returns the test-fold probabilities in
   its fold details, which the leakage tests use: the primary model's probabilities before any specialist
   override, or one-hot rows for a model without `predict_proba`. None of these changes how models are fitted.
7. Outputs: artefacts overwritten by later DCLDE runs were moved to `outputs/dclde2011/`, the Watkins versions were
   restored, and `outputs/README.md` was added.
8. Added: `scripts/metadata_confound_probe.py` with its outputs, `requirements-verified.txt`, and correction notes on
   the DCLDE leakage and on the 0.8135 baseline in the affected reports, the config and `docs/`.
9. `scikit-learn` is capped below 1.11, where `SVC(probability=True)` is removed; `torch`, needed only by the CNN
   probe, and `pyarrow` and `huggingface_hub`, needed only to download and extract the data, are optional extras of
   the package (`requirements.txt` still installs the latter two).
10. Revision of December 2026: `huggingface_hub` is now required at 0.34 or later, the first release that provides
    the `hf` command used in section 4, and that section gained the download command; the license metadata is an
    SPDX expression with `license-files`, built with setuptools 77 or later, because setuptools has deprecated the
    table form and announced the end of its support for February 2027; the two `doctor` tests no longer depend on
    being started inside a virtual environment; `requirements-verified.txt` was regenerated with Python 3.15.3;
    correction notes dated December 2026 were added where records misquote the MLP probe, describe the mirror
    check as byte-identical or infer a complete copy from equal file counts, and the docstring of
    `scripts/cnn_probe.py` now names the feature set the probe uses; and this README's project dates, first-phase
    description and sentence on re-runs were corrected.

Apart from the path rewriting in item 1, no manifest record, label, fold assignment, model code path or locked
metric was changed.

## Data citation

Watkins Marine Mammal Sound Database, Woods Hole Oceanographic Institution and the New Bedford Whaling Museum.
DCLDE 2011 workshop development and evaluation data (NOAA) for the optional DCLDE runs; see `docs/data.md`.

## License

Code: MIT (see `LICENSE`). Audio data: not included; subject to the terms of its curators.
