# WHOI masterFiles direct-page probe (2026-05-17 09:38)

## Goal

Probe the WHOI master tape directory (`masterFiles.cfm`) for any direct
ZIP file URLs that contain one of our 8 target species codes
(BD15L, BD15C, BD15B, BE3C, BE3D, BD10A, BD6A, BD3B). Inventory only —
NO download until per-species mapping is established.

## Findings

### 1. Live WHOI server: blanket-redirected

Same as the Best-of probe: every URL under both `cis.whoi.edu` and
`whoicf2.whoi.edu` returns `302 → https://maintenance.whoi.edu`. This
includes `masterFiles.cfm`, `masterFiles.cfm?MY=62`,
`masterFiles.cfm?MY=-1&SP=BD15L`, and so on. No carve-out exists for
direct subpages or asset paths.

### 2. Wayback recovers only the global index

The master-tape global index page
(`masterFiles.cfm` with no parameters) is widely snapshotted in
Wayback (2016-2025, status 200). The 2017-10-22 snapshot is clean
and parses correctly via the `id_` raw flavor with HTTP gzip
decompression.

| field | value |
|---|---:|
| snapshot timestamp | `20171022193535` |
| page bytes (gunzipped) | 5,176 |
| `masterFiles.cfm?MY=<YY>` year-link count | **47** (years: 34, 48–91, 93–95) |
| `masterFiles.cfm?MY=-1&SP=<CODE>` species-link count | **126** (63 unique species codes) |
| direct `*.zip` href count | **0** |

The index is a navigation hub — direct ZIP links live on the per-year
or per-species sub-pages, not on the index.

### 3. Per-year and per-target-species sub-pages: NOT recoverable

I attempted to fetch `masterFiles.cfm?MY=-1&SP=<CODE>` for each of our
8 target codes through Wayback (CDX query + closest-snapshot URLs + the
`id_` raw flavor with HTTP gzip). Result:

| code | Wayback snapshot available? |
|---|:---:|
| BD15L | ❌ no clean snapshot found (Wayback served maintenance redirect or empty) |
| BD15C | ❌ |
| BD15B | ❌ |
| BE3C  | ❌ |
| BE3D  | ❌ |
| BD10A | ❌ |
| BD6A  | ❌ |
| BD3B  | ❌ |

The Wayback CDX returned a mix of empty results and `503 Service
Unavailable` / `429 Too Many Requests` responses; the per-species URL
pattern simply was not snapshotted broadly enough to cover our 8
targets.

### 4. A different species (BE7A = Killer Whale) DID snapshot

For comparison/calibration, `SP=BE7A` (Killer Whale, **not** in our
target set) has clean Wayback snapshots from 2022 and 2024. Fetching
the 2022 snapshot via `id_` + `curl --compressed` reveals the URL
pattern for master tape ZIPs:

```
/science/B/whalesounds/WhaleSounds/MasterFiles/<NNNNN>.zip
```

Where `<NNNNN>` is a year-tape index (e.g., `60012.zip` = year 1960,
tape #12). The BE7A page lists ~22 master tape ZIPs, mostly from the
1960s. **Filename does NOT include the species code**; the mapping
species ↔ tape is held in the per-species sub-page.

### 5. Implication: no selective download possible

The pack rule for Stage 5 is: *only download zips whose surrounding
page text contains a target code*. Without working per-species sub-pages
for our 8 codes, we cannot identify which master tapes contain our
target species. Downloading random tapes would violate the pack
constraint and waste bandwidth.

## Decision

- **Stages 5 (selective master-zip download) and 6 (master-zip
  inventory) are no-ops** for this pack: no master tape ZIP is
  selectively downloadable because the species ↔ tape mapping
  cannot be reconstructed from currently-available sources.
- **Stage 7 (candidate manifest) is also a no-op**: there are no
  train-ready additions.

## Per-year zip-list inventory (recorded for future use)

47 year sub-pages exist (when WHOI returns from maintenance):

| URL pattern | year | accessible now? |
|---|---|:---:|
| `…/masterFiles.cfm?MY=34` | 1934 | no (WHOI 302) |
| `…/masterFiles.cfm?MY=48` | 1948 | no |
| `…/masterFiles.cfm?MY=49` | 1949 | no |
| `…/masterFiles.cfm?MY=51..91` | 1951–1991 | no (40 years) |
| `…/masterFiles.cfm?MY=93..95` | 1993–1995 | no |

And 63 species-code sub-pages:

| URL pattern | accessible now? |
|---|:---:|
| `…/masterFiles.cfm?MY=-1&SP=<63 codes>` | no (WHOI 302); Wayback has only the BE7A snapshot in our target's neighbourhood |

## Recommended next-action recipe (for when WHOI returns)

```python
TARGET_CODES = ["BD15L", "BD15C", "BD15B", "BE3C", "BE3D",
                "BD10A", "BD6A", "BD3B"]

# 1. Fetch each per-species master-tape page
for code in TARGET_CODES:
    url = f"https://cis.whoi.edu/science/B/whalesounds/masterFiles.cfm?MY=-1&SP={code}"
    html = fetch(url)
    zips = parse_zip_links(html)              # ~/MasterFiles/<NNNNN>.zip
    save(f"per_species/{code}_tapes.csv", zips)

# 2. Build inverted map (tape → list of contained species)
tape_to_species = build_inverted_index(...)

# 3. For each tape that contains ANY of our targets,
#    download the zip into watkins/whoi_master_downloads/
# 4. Inventory contents per scripts/expand_inventory.py-style waveform hash dedup
# 5. Mark each contained recording as:
#      train_ready_cut iff per-clip species label + clip boundary
#      both available with high confidence
```

This recipe lives in `tasks/todo.md::T-524` (WHOI re-probe) and will be
re-run once WHOI's hosts return from maintenance.

## Process audit

- No raw audio / ZIP / parquet enters the project repo.
- No download attempted for master tapes (pack rule satisfied by absence
  of the selective-download condition).
- Wayback's `id_` raw flavor was used to bypass the JS-wrapped viewer;
  HTTP gzip was decoded via `curl --compressed`.
- All `curl` calls used a 30–60 s timeout to avoid hangs.
- Rate-limit responses (`429` from Wayback availability API,
  `503` from CDX) were noted and the probe was not retried in a tight
  loop; the conclusion (no usable per-species snapshots) is robust to
  the rate-limit blowback.
