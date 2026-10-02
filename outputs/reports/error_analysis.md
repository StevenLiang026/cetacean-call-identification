# Error analysis (research-grade sweep)

Winner: `primary_template_gbdt_discriminative` (accuracy 0.8766).

## Per-class macro F1 (winner)

| class_id | f1_macro |
|---|---|
| clymene_dolphin | 0.8194 |
| common_dolphin | 0.8117 |
| long_finned_pilot_whale | 0.8638 |
| melon_headed_whale | 0.9252 |
| short_finned_pilot_whale | 0.8423 |
| spinner_dolphin | 0.9268 |
| striped_dolphin | 0.8774 |
| white_sided_dolphin | 0.8328 |

## Most-improved classes (winner vs Night 2 primary)

| class_id | winner_f1 | night2_primary_f1 | delta |
|---|---|---|---|
| common_dolphin | 0.8117 | 0.6878 | +0.1239 |
| clymene_dolphin | 0.8194 | 0.7240 | +0.0954 |
| spinner_dolphin | 0.9268 | 0.8345 | +0.0923 |
| white_sided_dolphin | 0.8328 | 0.7642 | +0.0686 |
| striped_dolphin | 0.8774 | 0.8147 | +0.0627 |
| long_finned_pilot_whale | 0.8638 | 0.8332 | +0.0306 |
| short_finned_pilot_whale | 0.8423 | 0.8229 | +0.0194 |
| melon_headed_whale | 0.9252 | 0.9168 | +0.0084 |

## Top 10 confusion pairs (primary_template_gbdt_discriminative)

| true | predicted | count |
|---|---|---|
| white_sided_dolphin | clymene_dolphin | 6 |
| long_finned_pilot_whale | short_finned_pilot_whale | 5 |
| common_dolphin | striped_dolphin | 4 |
| long_finned_pilot_whale | melon_headed_whale | 4 |
| short_finned_pilot_whale | long_finned_pilot_whale | 4 |
| white_sided_dolphin | spinner_dolphin | 4 |
| spinner_dolphin | short_finned_pilot_whale | 3 |
| striped_dolphin | common_dolphin | 3 |
| clymene_dolphin | short_finned_pilot_whale | 2 |
| clymene_dolphin | striped_dolphin | 2 |

## Acoustic interpretation

- **Stenella triangle** (Spinner / Striped / Clymene): high-pitched whistles with overlapping fundamental ranges; confusions in this cluster usually trace back to short clips where the contour shape is the only discriminator.
- **Globicephala pair** (Long-Finned / Short-Finned Pilot Whale): broadband social calls; the species-similarity is real and the dataset's Short-Finned subset is actually a Pacific subspecies aliased to the canonical slug.
- **White-sided Dolphin** is the smallest class (n=55); its confusions are dominated by sample-count variance rather than true acoustic overlap.
