# Other dataset probes (2026-05-17)

Quick probes of the remaining candidates listed in the alternative
dataset pack.

## DCLDE 2027 challenges

Per `https://www.dclde.org/challenges-and-data-sets` and the bucket
`gs://noaa-passive-bioacoustic/dclde/2027/`:

| challenge | species | data type | DOI |
|---|---|---|---|
| Detection & Classification | **Killer whales** (`Orcinus orca`) | per-clip audio | 10.25921/15ey-mh50 |
| Localization | **Fin whales** (baleen) | Distributed Acoustic Sensing (DAS) | 10.25921/v2vh-8w16 |
| Density Estimation | **North Atlantic right whales** (baleen) | Fixed PAM + aerial visual | 10.25921/ab3a-c842 / x68p-cj94 |

The bucket sub-prefix `dclde2027_acoustic_monitoring_in_cape_cod_bay/`
holds ~200 FLAC files (294 KB–10.3 MB each, 15-min intervals over
2019-02-15..17) — this is the Right-Whale Density Estimation challenge
data.

**Overlap with our 8 delphinid targets:** zero. Killer whales, fin
whales, and right whales are all non-overlapping species.

**Verdict**: not useful for the 8-class accuracy target. Could be a
distant second benchmark for "method generalises to a single-class
non-delphinid detection task", but that is a much weaker comparison
than DCLDE 2011 or DCLDE 2022.

## DCLDE 2018

Per the bucket `gs://noaa-passive-bioacoustic/dclde/2018/`:

- 27 FLAC files (~290–320 MB each) from `GofMX_DT08_141006` — Gulf of
  Mexico, High-frequency Acoustic Recording Package (HARP) deployment
  DT08, recorded 2014-10-06.
- Calibration files (`*HARP.csv`, `*HARP.tf`, `*HARP_TF.pdf`).
- **No annotation files** visible in the top 30 keys (truncated
  listing).

Likely focus: **beaked whales + sperm whales** (typical Gulf of Mexico
HARP target). No delphinid overlap expected. Smaller than DCLDE 2022 but
still narrow.

**Verdict**: not useful for our 8-class delphinid target. Possible
pretraining pool only.

## DCLDE 2015

Per the bucket `gs://noaa-passive-bioacoustic/dclde/2015/`:

- `audio/` + `products/` subfolders.
- `products/CINMS-B.csv` and `CINMS-C.csv` plus JSON + XML metadata.
  CINMS = Channel Islands National Marine Sanctuary (Southern
  California Bight). The HF/LF labelling suggests baleen-and-beaked
  separation per typical CINMS HARP analysis.
- Folder structure suggests detector outputs rather than per-species
  annotations.

**Verdict**: marginal. Likely useful for clicks/baleen, not delphinid
classification. Not pursued further.

## DCLDE 2013

- Single folder `nefsc_sbnms_200903_nopp6_ch10/` —
  NEFSC (Northeast Fisheries Science Center) at Stellwagen Bank NMS,
  2009-03 recording, channel 10. Likely **right-whale + baleen
  focus** for NOPP-6 (NEFSC's right whale early-warning program).

**Verdict**: not useful for delphinids.

## NOAA NCEI Passive Acoustic Data Archive

- Portal: <https://www.ncei.noaa.gov/products/passive-acoustic-data>
- Description: free, globally accessible passive acoustic data archive.
  Search/filter by SanctSound, ADEON, Ocean Noise Reference Station
  Network, and others.
- Examples mentioned: humpback whales, fin whales, blue whales,
  **dolphins**, red grouper, North Atlantic right whales.
- File naming convention example:
  `SanctSound_MB01_04_bluewhaleAcall_20200124T031012Z_8xSpeed.wav` —
  encodes deployment, timestamp, and species/call in filename.
- Discovery: interactive **Passive Acoustic Data Map** at
  <https://www.ncei.noaa.gov/maps/passive-acoustic-data/>, or
  contact `pad.info@noaa.gov`.

**Verdict**: **strong pretraining + second-benchmark candidate** *for
the dolphin subset*, but the per-species enumeration requires
interactive portal use, which is outside autonomous-pack capability.
Recommend a human-driven scoped follow-up: pick the SanctSound
sanctuaries with dolphin presence (Channel Islands, Hawaiian Islands,
Florida Keys) and request the per-species clipped products from the
PAD team.

## Orcasound (AWS Open Data)

- Registry: <https://registry.opendata.aws/orcasound/>
- Curator: Orcasound (community-driven)
- License: **CC BY-NC-SA 4.0**
- Three S3 buckets in us-west-2 (no auth needed):
  - `streaming-orcasound-net` (live HLS streams — not labelled)
  - `archive-orcasound-net` (lossless FLAC audio archive ~2018→
    present)
  - `acoustic-sandbox` (labelled ML training data)
- Species focus: **Southern Resident killer whales** (no delphinid
  beyond *Orcinus orca*).

**Verdict**: zero delphinid overlap. Not useful for our 8-class
accuracy target. Could be a pretraining pool for "underwater bioacoustic
pretext task" but the CC BY-NC-SA license restricts commercial reuse;
academic reuse is fine.

## MobySound

- `https://www.mobysound.org/` and the workshops sub-page were
  **unreachable** from this probe (socket closed). Wayback Machine
  proxy also blocked.
- Historical role: hosted DCLDE 2003/2005/2007/2011 workshop datasets.
  Since the DCLDE 2011 corpus is now mirrored on the NOAA bucket
  (`gs://noaa-passive-bioacoustic/dclde/2011/`), MobySound itself is
  no longer needed as a download route for that dataset.

**Verdict**: superseded by the NOAA bucket; no longer needed.

## Hugging Face dataset hub

Search `https://huggingface.co/datasets?search=cetacean` returns
7 hits, none of which are bioacoustic dolphin datasets. `confit/wmms-parquet`
(our existing source) does not appear in that search — it was found by
direct knowledge in the original pack. No new HF candidates surfaced.

## Summary

The only candidate with non-trivial overlap to our 8 delphinid classes
**and** small enough to action in scoped follow-up packs is **DCLDE
2011**. DCLDE 2022 is a credible second-benchmark target but the 4 TB
FLAC corpus needs a dedicated scoping pack. All other probed datasets
(DCLDE 2013/2015/2018/2027, Orcasound, MobySound, generic NCEI) are
non-delphinid or non-actionable.
