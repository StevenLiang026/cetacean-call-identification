# Data inventory

- Mirror source: https://huggingface.co/datasets/confit/wmms-parquet
- HF parquet root: `data\raw\watkins\hf_parquet`
- Local extracted root: `data\raw\watkins\extracted`
- Parquet files: 4
- Total labels in mirror: 32
- Total rows in mirror: 1697
- Total extracted: 565  (across 8 selected classes)
- Sample rates seen: {80000: 127, 81920: 141, 60600: 70, 40000: 25, 81600: 84, 40960: 14, 166600: 53, 43900: 11, 30000: 26, 148100: 6, 42100: 1, 41600: 6, 44100: 1}
- Duration min/median/max (s): 0.05 / 1.43 / 1260.00
- Source formats: {'WAV': 565}

## All labels in mirror (by count, desc)

| label | count | mapped slug | selected |
|---|---:|---|:---:|
| `Spinner_Dolphin` | 114 | `spinner_dolphin` | yes |
| `Frasers_Dolphin` | 87 | `frasers_dolphin` |  |
| `Striped_Dolphin` | 81 | `striped_dolphin` | yes |
| `Sperm_Whale` | 75 | `sperm_whale` |  |
| `Long-Finned_Pilot_Whale` | 70 | `long_finned_pilot_whale` | yes |
| `Grampus,_Rissos_Dolphin` | 67 | `grampus_rissos_dolphin` |  |
| `Short-Finned_Pacific_Pilot_Whale` | 67 | `short_finned_pilot_whale` | yes |
| `Pantropical_Spotted_Dolphin` | 66 | `pantropical_spotted_dolphin` |  |
| `Humpback_Whale` | 64 | `humpback_whale` |  |
| `Melon_Headed_Whale` | 63 | `melon_headed_whale` | yes |
| `Clymene_Dolphin` | 63 | `clymene_dolphin` | yes |
| `Bowhead_Whale` | 60 | `bowhead_whale` |  |
| `False_Killer_Whale` | 59 | `false_killer_whale` |  |
| `Atlantic_Spotted_Dolphin` | 58 | `atlantic_spotted_dolphin` |  |
| `White-beaked_Dolphin` | 57 | `white_beaked_dolphin` |  |
| `White-sided_Dolphin` | 55 | `white_sided_dolphin` | yes |
| `Northern_Right_Whale` | 54 | `northern_right_whale` |  |
| `Common_Dolphin` | 52 | `common_dolphin` | yes |
| `Rough-Toothed_Dolphin` | 50 | `rough_toothed_dolphin` |  |
| `Ross_Seal` | 50 | `ross_seal` |  |
| `Beluga,_White_Whale` | 50 | `beluga_white_whale` |  |
| `Fin,_Finback_Whale` | 50 | `fin_whale` |  |
| `Narwhal` | 50 | `narwhal` |  |
| `Harp_Seal` | 47 | `harp_seal` |  |
| `Walrus` | 38 | `walrus` |  |
| `Bearded_Seal` | 37 | `bearded_seal` |  |
| `Killer_Whale` | 35 | `killer_whale` |  |
| `Southern_Right_Whale` | 25 | `southern_right_whale` |  |
| `Bottlenose_Dolphin` | 24 | `bottlenose_dolphin` |  |
| `Minke_Whale` | 17 | `minke_whale` |  |
| `Leopard_Seal` | 10 | `leopard_seal` |  |
| `Weddell_Seal` | 2 | `weddell_seal` |  |

## Selected classes summary

| class_id | watkins_code | mirror count | extracted | role |
|---|---|---:|---:|---|
| spinner_dolphin | BD15L | 114 | 114 | primary |
| striped_dolphin | BD15C | 81 | 81 | primary |
| long_finned_pilot_whale | BE3C | 70 | 70 | primary |
| short_finned_pilot_whale | BE3D | 67 | 67 | primary |
| clymene_dolphin | BD15B | 63 | 63 | primary |
| melon_headed_whale | BD10A | 63 | 63 | primary |
| white_sided_dolphin | BD6A | 55 | 55 | primary |
| common_dolphin | BD3B | 52 | 52 | primary |
