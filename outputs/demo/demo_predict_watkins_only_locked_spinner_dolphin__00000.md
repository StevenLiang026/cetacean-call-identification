# DEMO prediction — Watkins-only canonical thesis result (2026-05-17 20:38:37)

- audio  : `data\raw\watkins\extracted\spinner_dolphin\spinner_dolphin__00000.wav`
- config : `configs/watkins_only_locked.yaml`
- run_id : `primary_template_gbdt_discriminative`

**This is a DEMO inference on a single clip, NOT a benchmark evaluation result.** Do not cite this number as a metric.

> Note (October 2026): `demo-predict` trains on all 565 recordings and this clip is one of them, so the
> probability says nothing about generalisation.

| rank | class_id | probability |
|---:|---|---:|
| 1 | spinner_dolphin | 1.0000 |
| 2 | striped_dolphin | 0.0000 |
| 3 | common_dolphin | 0.0000 |
