# Accuracy gap analysis (locked champion → 0.93 target)

## Setup

- Champion: `primary_template_gbdt_discriminative` — accuracy **0.8766**, F1 **0.8624**.
- Total test predictions across the 5 held-out folds: **565** (every
  recording appears once and only once on the test side).
- Correct: **496** (diagonal sum of the locked confusion matrix below).
- Errors: **69**.
- 0.93 target ⇒ at most ⌊565 × 0.07⌋ = **39** errors.
- **Errors to eliminate: ≥ 30.**

## Locked confusion matrix (rows = true, cols = pred)

| true \\ pred | clymene | common | long | melon | short | spinner | striped | white | row total |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| clymene_dolphin          | **54** | 1 | 0 | 1 | 2 | 1 | 2 | 2 | 63 |
| common_dolphin           | 2 | **43** | 1 | 0 | 0 | 2 | 4 | 0 | 52 |
| long_finned_pilot_whale  | 0 | 0 | **59** | 4 | 5 | 0 | 1 | 1 | 70 |
| melon_headed_whale       | 0 | 1 | 1 | **61** | 0 | 0 | 0 | 0 | 63 |
| short_finned_pilot_whale | 2 | 1 | 4 | 0 | **59** | 1 | 0 | 0 | 67 |
| spinner_dolphin          | 0 | 2 | 1 | 0 | 3 | **107** | 1 | 0 | 114 |
| striped_dolphin          | 2 | 3 | 0 | 2 | 0 | 1 | **71** | 2 | 81 |
| white_sided_dolphin      | 6 | 0 | 0 | 0 | 2 | 4 | 1 | **42** | 55 |
| **col total**            | 66 | 51 | 66 | 68 | 71 | 116 | 80 | 47 | **565** |

## Per-class error breakdown

| class | n | correct | errors | recall | comments |
|---|---:|---:|---:|---:|---|
| white_sided_dolphin     | 55 | 42 | **13** | 0.764 | hardest — bleeds into clymene (6), spinner (4), short (2), striped (1) |
| long_finned_pilot_whale | 70 | 59 | 11 | 0.843 | bleeds into short (5) and melon (4) |
| striped_dolphin         | 81 | 71 | 10 | 0.877 | bleeds into common (3), clymene (2), melon (2), white (2), spinner (1) |
| clymene_dolphin         | 63 | 54 |  9 | 0.857 | bleeds into white (2), striped (2), short (2) |
| common_dolphin          | 52 | 43 |  9 | 0.827 | bleeds into striped (4), clymene (2), spinner (2), long (1) |
| short_finned_pilot_whale| 67 | 59 |  8 | 0.881 | bleeds into long (4), clymene (2), common (1), spinner (1) |
| spinner_dolphin         | 114 | 107 |  7 | 0.939 | bleeds into short (3), common (2), long (1), striped (1) |
| melon_headed_whale      | 63 | 61 |  2 | 0.968 | already strong |
| **all**                 | 565 | **496** | **69** | 0.878 (micro) |  |

## Top confusion pairs (symmetric, sum of off-diagonal both directions)

| pair (A ↔ B) | A→B | B→A | total | category |
|---|---:|---:|---:|---|
| **long_finned ↔ short_finned**  | 5 | 4 | **9** | *Globicephala* pair |
| **white_sided ↔ clymene**       | 6 | 2 | **8** | cross-genus (high prior) |
| **common ↔ striped**            | 4 | 3 | **7** | *Stenella* / *Delphinus* mix |
| white_sided ↔ spinner           | 4 | 0 | 4 | cross-genus |
| long_finned ↔ melon_headed      | 4 | 1 | 5 | within "small toothed" cluster |
| short_finned ↔ clymene          | 2 | 2 | 4 | cross-genus |
| common ↔ spinner                | 2 | 2 | 4 | *Stenella / Delphinus* |
| white_sided ↔ short_finned      | 2 | 0 | 2 | minor |
| striped ↔ clymene               | 2 | 2 | 4 | *Stenella* triangle |
| striped ↔ melon_headed          | 2 | 0 | 2 | minor |
| striped ↔ white_sided           | 1 | 2 | 3 | minor |

## What it takes to hit 0.93

Eliminating the **top 5 pairs** entirely (long↔short 9, white↔clymene 8,
common↔striped 7, long↔melon 5, white↔spinner 4) removes 33 errors —
exactly enough to drop from 69 → 36 (= **0.9363 accuracy**).

That is the *optimistic* upper bound from solving pair confusions only.
Realistically each pair specialist will only fix a fraction; we will
also lose a small number to new errors a specialist might introduce.
A more conservative target per pair:

| pair | current errors | realistic specialist reduction | new errors |
|---|---:|---:|---:|
| long ↔ short    | 9 | ~5 (55%) | 4 |
| white ↔ clymene | 8 | ~4 (50%) | 4 |
| common ↔ striped| 7 | ~3 (45%) | 4 |
| long ↔ melon    | 5 | ~3 (60%) | 2 |
| white ↔ spinner | 4 | ~2 (50%) | 2 |
| **sum**         | **33** | **~17 errors removed** | **16 remain** |

With ~17 specialist-driven error reductions, total errors drop to
~52 → accuracy ≈ 0.908. **Specialists alone are unlikely to clear 0.93.**
We additionally need:
- ~4 errors from richer features (whistle-contour, band ratios) on
  border classes (white_sided / clymene).
- ~5 errors from ensembling (averaging primary + fused acoustic + MFCC-SVM
  to absorb the per-classifier variance).
- ~3 errors from training-fold augmentation on the rare classes
  (white_sided, common).

If all four levers work additively (rare), errors → ~40 → accuracy ≈ 0.929.
That is **just short of 0.93 even in the optimistic case**. The plan
therefore expects the sprint to plausibly reach **0.90–0.93** rather than
to guarantee 0.93; the acceptance check in Stage 8 will tell us where we
actually land.

## Categories the sprint must improve

1. **Stenella triangle** (spinner / striped / clymene): 7 internal errors
   + 4 with common + 4 with white. Specialist on these three classes
   triggered by primary uncertainty.
2. **Globicephala pair** (long ↔ short pilot whales): 9 internal errors.
   Specialist binary classifier; could even use spectrogram template
   distance specifically tuned for the Pacific-subspecies aliasing.
3. **White-sided dolphin** (n=55): 13 errors total, the smallest class.
   Augmentation + class-aware threshold + specialist help here.
4. **Common ↔ striped**: 7 cross-genus errors. Same specialist pattern
   as the Stenella triangle.

These four areas hold the bulk of remaining errors. The sprint will
target them in this order.
