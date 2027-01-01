# par01-agent-43 — P01-C: boot-file pins, 321-extra staging classification, and negative controls

## Summary

Row: **P01-C** of `docs/ps4/ORIGINAL_VS_PORT_PARITY_AUDIT.md` (par01 owner: agent-3; helper: agent-43).
Branch: `agent-43/help-par01` off `origin/main` `eb38eb2d`.

Candidate / artifacts pinned in this audit:
- Canonical package `IV0000-DG00001_00-DRUNKENGODDESS00.pkg` — **2,784,952,320 B**, sha256 `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755` (from `work\p93_pkg_a43\build-info.txt` / `SHA256SUMS.txt`; fresh download verified by agent-24/39/owner a3).
- Embedded ELF `drunken_goddess.elf` — 8,561,560 B, sha256 `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`; eboot `drunken_goddess.eboot.bin` — 6,904,240 B, sha256 `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70`.
- Canonical `/app0` extraction `work\p93_pkg_a43\extract\uroot` — **422 files / 2,762,823,233 B**.
- Canonical build report `work\p93_pkg_a43\package-report.json` (staging manifest: 423 `files` + 321 `extras` + 96 `assets` entries).
- Declared source commit `5ad3c14af19980e608cbaf7f840f82773c52d967`; retained source/build snapshot `work\p93_5ad3` (verified 2,821/2,821 tracked files byte-identical to that commit) containing host boot-slice binary `build-a43\bin\dg_boot_slice_cli.exe` (3,050,625 B, sha256 `b50e2d78f4249883a56833c54567c5f9412040dd2853e942ed0597ba95d34e72`).
- Original source of truth: `C:\dgps4-cache\original` (measured 108 files / 1,195,382,739 B incl. the 88 B `.dgps4-core-ready-v1` marker; shipping exe `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` 151,393,064 B sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`; pak `PUKEY_GODDESS_SHOT_TRICK-Windows.pak` 592,471,391 B sha256 `5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb`).

**Verdicts**
- **Boot pins in canonical PKG extraction: PASS** — 3/3 pins present with exact size + sha256 (`f65d1295…`, `f393fbe3…`, `a706f8b9…`).
- **Pin regeneration from original cache: PASS with one sub-item BLOCKED** — `blueprint_probe.json` and `title.json` regenerate **byte-identically** from the original cache; `video_inventory.json` is verified against the original pak at **payload/field level** (85/85 movies, 0 field diffs, 85/85 extracted payload hashes), but **full-document byte-identical regeneration is not reproducible with committed tools** (the enrichment builder for the 491,557 B inventory is not in the repo; raw `extract_video.py` output is a 494,440 B manifest).
- **321-extra staging: PASS** — 321/321 present, 191,388,946 B, 0 missing, 0 hash mismatches; surrounding staging verified 838/840 applicable entries hash-match (the 2 absent are `sce_sys/icon0.png` + `sce_sys/param.sfo`, which are PKG metadata outside `/app0`; `uroot` also contains `sce_sys/keystone`).
- **Source-tree freshness: MISMATCH** — tracked `analysis/video/prepared_movies_manifest.json` (branch base `eb38eb2d`, `origin/main`) is the stale action-policy manifest `1df0c144…` (165,744 B), while the canonical package ships 3 copies of uniform720 `370f53cf…` (292,017 B). A rebuild from the tracked tree would stage the stale manifest.
- **Negative controls: 11/11 behaved as expected**, with two notable runtime properties: the boot slice never reads `prepared_movies_manifest.json` (stale manifest does not break host boot; it is caught by the hash/contract layer), and appending whitespace to `title.json` still reaches the title with identical trace hash while its pin hash changes (the boot runtime does not sha256-enforce that pin; audit/golden layers do).
- **PS4 console boot/crash retest: BLOCKED** — host-only evidence; no console hardware run in this task.

## Findings

### 1. Boot pins present in canonical PKG extraction
| Pin path (under `/app0`) | Bytes | sha256 | Result |
|---|---:|---|---|
| `analysis/gameplay/blueprint_probe.json` | 119,926 | `f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9` | **PASS** |
| `analysis/gameplay/extracted/event_scripts/title.json` | 8,457 | `f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d` | **PASS** |
| `analysis/video/video_inventory.json` | 491,557 | `a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817` | **PASS** |

### 2. Independent regeneration from `C:\dgps4-cache\original`
- **`blueprint_probe.json`** regenerated from the original Paks via the CUE4Parse probe (`work\par01_a43\regen_blueprint_probe.json`): 119,926 B, sha256 `f65d1295…` = pin, JSON semantically equal; `packages_scanned=4201 packages_ok=4201 packages_failed=0`; `paks_dir=C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks`. **Byte-identical: PASS.**
- **`title.json`** regenerated from the original cache via GameplayExtractor (`work\par01_a43\extracted\event_scripts\title.json`): 8,457 B, sha256 `f393fbe3…` = pin. The whole regenerated set is 60 files; the **19 files overlapping the 321 extras are 19/19 byte-identical** (`title.json`, 17 `DA_LocalizeTextData_*.json`, `text/index.json`). **Byte-identical: PASS.**
- **`video_inventory.json`** vs fresh extraction of the original pak (`work\par01_a43\video_extract_regen.json`, `work\par01_a43\video_regen\`):
  - 85/85 movie names present in both; 85 `.mp4` extracted (484,012,981 B),
  - **1,105/1,105 compared payload fields identical** (0 diffs: `relative_path`, `pak_path_relative_to_mount`, offsets, `entry_header_offset`, `data_offset`, `data_size`, `compression`, `encrypted`, `sha256`, `ftyp_box`, `local_header_verified`, …),
  - **850/850 ffprobe video fields identical** (0 diffs), **252/252 audio fields identical** (0 diffs),
  - **85/85 extracted payloads re-hash to the inventory `sha256`/`data_size`** (0 mismatches).
  - **BLOCKED sub-item:** the pinned document is an enriched inventory (`schema=drunken-goddess-ps4/video-inventory/v1`, 491,557 B, including `companion_assets`, `reference_scan`, `playback`) while committed `tools/video/extract_video.py` emits the raw extraction manifest (`dgps4.video-extraction.v1`, 494,440 B, sha256 `1c0f6687…`). `origin/agent-30/a11` contains only `extract_video.py` + `analysis/video/video_inventory.json`; no enrichment builder script is committed. Full-document byte reproduction is therefore not demonstrated; payload/field parity against the original is.

### 3. Staging identity of canonical `/app0` tree
- `uroot`: 422 files / 2,762,823,233 B.
- `package-report.json` staging groups verified against `uroot`:
  - `files`: 423 entries → 421 present, 0 hash mismatches; missing `sce_sys/icon0.png`, `sce_sys/param.sfo` (PKG-level metadata, not under `/app0`).
  - `extras`: **321 entries → 321 present, 0 mismatch**, 191,388,946 B.
  - `assets`: 96 entries (incl. 10 `.dgpack` packs) → 96 present, 0 mismatch, 2,564,321,471 B.
  - Set difference: `uroot` has only `sce_sys/keystone` beyond staged paths; staged paths absent from `uroot` are only the two `sce_sys` metadata files.
- Note on provenance of this local tree: the four large packs (`audio_bgm`, `audio_voice`, `textures`, `misc.dgpack`) were restored from agent-24's agent-45 fresh-download canonical extract (the earlier local extraction was partial), then all 96 asset entries including all 10 packs were verified against `package-report.json` hashes (0 mismatches). The tree is hash-verified to the canonical build report; the PKG bytes themselves were not re-downloaded in this session.

### 4. 321-extra classification
Full per-file list (path, bytes, sha256, kind, method, group, source-tree presence, boot flag): `reports/evidence/par01/agent43/p01c_extras_321.tsv`.

| Group | Files | Bytes | In source tree 5ad3c14a | Byte-match source tree | Boot-required |
|---|---:|---:|---:|---:|---:|
| `analysis/fonts` (font atlas/inventory) | 53 | 54,371,527 | 6 | 6 | 0 |
| `analysis/gameplay` (extracted data/scripts) | 21 | 5,107,031 | 21 | 21 | 2 |
| `analysis/ui` (layout JSONs from original assets) | 108 | 4,788,263 | 108 | 108 | 5 |
| `analysis/video` (inventory + manifest) | 2 | 783,574 | 2 | **1** | 0 |
| `assets/prepared_movies_manifest.json` | 1 | 292,017 | 0 | 0 | 0 |
| `assets/shaders` (OpenGNM `.sb`) | 7 | 2,052 | 0 | 0 | 0 |
| `data/audio` | 2 | 657,742 | 2 | 2 | 0 |
| `data/config` (incl. `boot_config.json`) | 7 | 799,933 | 7 | 7 | 0* |
| `data/gameplay` | 26 | 4,010,315 | 26 | 26 | 0 |
| `data/input` | 1 | 19,354 | 1 | 1 | 0 |
| `data/localization` | 2 | 1,513,285 | 2 | 2 | 0 |
| `data/text` | 3 | 58,735 | 3 | 3 | 0 |
| `data/ui` | 2 | 306,732 | 2 | 2 | 0 |
| `movies/movie_00..84.mp4` (720p transcodes) | 85 | 118,386,369 | 0 | 0 | 0 |
| `movies/prepared_movies_manifest.json` | 1 | 292,017 | 0 | 0 | 0 |
| **Total** | **321** | **191,388,946** | **180** | **179** | **7 (+1)** |

\* `data/config/boot_config.json` is loaded at tick 0 before the asset list and is boot-critical (proved by the `minus_boot_config` control) even though it does not appear in the summary's 12 loaded assets.

Classification / provenance evidence:
- **Boot-required extras (8 files):** 7 are the `primary_source` of the 12 assets loaded by the canonical boot slice — `analysis/gameplay/blueprint_probe.json` (Boot.umap, BP_GameMode_Boot, BP_PlayerController_Boot), `analysis/gameplay/extracted/event_scripts/title.json` (CS_Title_NewGame/Continue/Settings/Exit), 5 layouts (`WB_Boot`, `WB_LanguageSelect`, `WB_Title`, `WB_Title_Logo`, `WB_Setting`); the 8th is `data/config/boot_config.json`.
- **In declared source tree:** 180/321 files exist in `work\p93_5ad3` (verified identical to commit `5ad3c14a`): **179/180 byte-identical**; the single mismatch is `analysis/video/prepared_movies_manifest.json` (tracked `1df0c144…` vs shipped `370f53cf…`).
- **Not in source tree (141 files, build-bundle generated):** 85 movie transcodes + `movies/prepared_movies_manifest.json` + `assets/prepared_movies_manifest.json` (2 more manifest copies, all `370f53cf…`), 47 font-atlas files (`.r8` pages + related), 7 OpenGNM shader binaries.
  - The 7 `.sb` pass `scripts/ps4/opengnm/validate_sb.py --sb-dir <uroot>\assets\shaders`: 7/7 valid for PS4 target=base (GNM target mode 1), with non-zero hashes/CRC.
  - All 85 movie transcodes are stdlib-derived 720p artifacts; the uniform720 manifest's 85 `input.sha256` values all match original-pak payload hashes (below).
- **Original-derived verified by direct reproduction:** `analysis/gameplay` (19/19 overlap with freshly regenerated GameplayExtractor output byte-identical; pin BP/title match), `analysis/video/video_inventory.json` (payload/field parity), and 85/85 movie inputs (original pak hashes).
- **Committed port artifacts (hash-identical to source commit 5ad3c14a):** `analysis/ui` 108, `data/*` 43, `analysis/gameplay` 21, `analysis/fonts` 6, `analysis/video` 2 — not independently re-derived in this slice beyond the subsets listed above.

### 5. Uniform720 manifest vs stale tracked manifest
- Shipped manifest (3 identical copies: `analysis/video/`, `assets/`, `movies/prepared_movies_manifest.json`): 292,017 B, sha256 `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`; `schema=dgps4.prepared-movies.v1`, `policy=uniform720`, 85 videos.
- Recomputed `pack_digest_sha256` = `a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa` = declared; 85/85 `input.sha256`+`input.bytes` match original-pak payloads; total output bytes 118,386,369.
- Tracked `analysis/video/prepared_movies_manifest.json` on this branch base (`origin/main` `eb38eb2d`): 165,744 B, sha256 `1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab`, `policy=action`, 85 videos, output bytes 376,766,973. **MISMATCH** (stale repo blob vs canonical shipped manifest). Peers agent-24/18 reported the same stale blob on `origin/main`, `origin/agent-2/p95`, `origin/agent-51/p93` and tag `ps4-fake-pkg-v2.1`.

### 6. Negative controls (hardlink clones of canonical `uroot`, host `dg_boot_slice_cli.exe`)
All mutations were applied to per-scenario hardlink clones with unlink-before-write; `source_pins_unchanged=true` after the full run. Full evidence: `reports/evidence/par01/agent43/p01c_negative_controls.json`.

| Scenario | rc | ok | ticks | trace_hash | Outcome / error | pin-contract |
|---|---:|---|---:|---|---|---|
| positive (canonical direct) | 0 | true | 2482 | `f476557f2ade1144` | title reached, 12/12 assets, golden 319, trace.txt `1e64558c…`, golden.txt `1f09f574…`, states boot_checks→loading→boot_notice→boot_logo→language_select→title | n/a |
| remove `blueprint_probe.json` | 1 | false | 1 | `8aa089cfd8f274bd` | `AssetMissing: missing asset: Boot.umap` (0/12 assets) | BP fail |
| remove `title.json` | 1 | false | 1 | `7a16c07247bdba74` | `AssetMissing: missing asset: CS_Title_NewGame` (0/12) | title fail |
| remove `video_inventory.json` | 1 | false | 48 | `4a5307ecb07c145b`* | `MediaPlaybackFailed: logo Movie/Logo/T_PRERENDER_OP_EN.mp4: load analysis/video/video_inventory.json: cannot open file: <clone path>` (12/12) | video fail |
| remove `boot_config.json` | 1 | false | 0 | `cbf29ce484222325` | `boot config: load data/config/boot_config.json: cannot open file: <clone path>` (0/0 assets) | all pins intact |
| remove `WB_Boot.json` layout | 1 | false | 1 | `7b5962f01915f97e` | `AssetMissing: missing asset: WB_Boot` | all pins intact |
| replace 3 manifest copies with stale `1df0c144` | 0 | true | 2482 | `f476557f2ade1144` | **boot slice passes unchanged** (runtime does not read `prepared_movies_manifest.json`); stale manifest detected only by hash/contract audit (`tracked_manifest_not_shipped_flagged`; shipped copies check fails if stale) | all pins intact |
| corrupt pin: truncate `blueprint_probe.json` to 4096 B | 1 | false | 1 | `1a4070f5c3e73f9c` | `AssetLoadFailed: asset Boot.umap: parse analysis/gameplay/blueprint_probe.json: offset 4096: unterminated string` | BP fail |
| tamper pin: append `\n` to `title.json` | 0 | true | 2482 | `f476557f2ade1144` | **still reaches title, same trace hash**, but golden.txt changes `97b634a9…` and pin sha != `f393fbe3…` | title fail |
| tamper pin: `BP_GameMode_Boot.parent=""` | 1 | false | 1 | `554b168866e9de1d` | `AssetLoadFailed: asset BP_GameMode_Boot: analysis/gameplay/blueprint_probe.json: invalid record for BP_GameMode_Boot (field 'parent' must not be empty)` (1/12) | BP fail |
| tamper pin: zero `T_PRERENDER_OP_EN.sha256` in `video_inventory.json` | 1 | false | 48 | `bf7a3fe5379a6979` | `MediaPlaybackFailed: logo Movie/Logo/T_PRERENDER_OP_EN.mp4: T_PRERENDER_OP_EN: boot_config sha256 mismatch` (12/12) | video fail |

\* `MediaPlaybackFailed`/load-error trace hashes embed the absolute tree path, so the `minus_video_inventory` trace differs from peers' runs at other paths (`a2de489d…`/`81ad93ab…`); error class/tick are identical. Error strings without paths (`8aa089cf…`, `7a16c072…`, `7b5962f0…`, `554b1688…`, `bf7a3fe5…`) are stable.

Interpretation of the two runtime gaps:
- `prepared_movies_manifest.json` is not read by the boot runtime; its freshness is enforced only if the package/audit layer checks hashes (as this audit does). Boot-slice `ok=true` alone cannot prove manifest freshness.
- `title.json` pin sha256 is not checked by the boot runtime: a whitespace-only tamper leaves the flow/trace identical. Pin integrity for title (and content hash recording in golden) must be enforced at build/audit time.

### 7. Original evidence verifier
`python repo\tools\verify_boot_evidence.py --original C:\dgps4-cache\original` → `PASS checks: 366` / `OK: all recorded evidence offsets/hashes verified against original artifacts`.

## Changes

- `tools/ps4/par01/agent43/verify_p01c.py` (new, stdlib-only): rerunnable fail-closed audit of staging/extras/assets against `package-report.json`, boot pins, regeneration artifacts (`--work`), manifest digest, source snapshot vs commit, plus hardlink-clone negative-control runner (`--boot-slice-cli`). Exit 0 only when all 19 audit checks pass and source pins stay unchanged.
- `reports/evidence/par01/agent43/p01c_audit.json` (45,984 B): full audit results (19/19 checks pass) incl. original cache identity, regeneration comparisons, classification groups.
- `reports/evidence/par01/agent43/p01c_negative_controls.json` (27,115 B): CLI hash, per-scenario rc/summary/trace/golden hashes/errors/pin-contract, source-pin before/after.
- `reports/evidence/par01/agent43/p01c_extras_321.tsv` (54,931 B): all 321 extras with bytes, sha256, kind, method, group, source-tree presence/match, boot flag.
- `reports/helpers/par01-agent-43.md` (this report).

## Verification

```powershell
# 1. canonical uroot totals / staging / pin / regeneration / manifest / snapshot audit + negative controls
python -X utf8 repo\tools\ps4\par01\agent43\verify_p01c.py `
  --uroot work\p93_pkg_a43\extract\uroot `
  --package-report work\p93_pkg_a43\package-report.json `
  --original C:\dgps4-cache\original `
  --work work\par01_a43 `
  --source-tree work\p93_5ad3 --repo repo `
  --tracked-manifest repo\analysis\video\prepared_movies_manifest.json `
  --pos-summary work\par01_a43\neg\pos\summary.json `
  --extras-tsv repo\reports\evidence\par01\agent43\p01c_extras_321.tsv `
  --boot-slice-cli work\p93_5ad3\build-a43\bin\dg_boot_slice_cli.exe `
  --neg-dir work\par01_a43\neg3 `
  --out repo\reports\evidence\par01\agent43\p01c_audit.json `
  --neg-out repo\reports\evidence\par01\agent43\p01c_negative_controls.json
# -> AUDIT checks=19 pass=19 fail=0
# -> NEG controls=11 source_pins_unchanged=True
# -> exit=0

# 2. fresh extraction of the original pak movies (used by the video-inventory parity check)
python repo\tools\video\extract_video.py `
  --pak C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks\PUKEY_GODDESS_SHOT_TRICK-Windows.pak `
  --out C:\dgps4-a43\work\par01_a43\video_regen `
  --json-out C:\dgps4-a43\work\par01_a43\video_extract_regen.json `
  --ffprobe C:\dgps4-a43\work\bin\ffprobe.exe
# -> extracted 85 mp4 files (484012981 bytes); entries=4633 footer_version=12; pak sha 5ce71aed...

# 3. original evidence verifier
python repo\tools\verify_boot_evidence.py --original C:\dgps4-cache\original
# -> PASS checks: 366 / OK

# 4. OpenGNM shader validation of the 7 staged .sb extras
python repo\scripts\ps4\opengnm\validate_sb.py --sb-dir work\p93_pkg_a43\extract\uroot\assets\shaders
# -> 7 shader binary(ies) valid for PS4 target=base (GNM target mode 1), rc=0
```

Key observed outputs: 19/19 audit checks PASS; 321/321 extras present/hash-match (191,388,946 B); 3/3 pins exact; `blueprint_probe` regen 119,926 B `f65d1295…` json_equal=true; `title.json` regen 8,457 B `f393fbe3…`; GameplayExtractor regen 60 files with 19/19 extra overlap byte-identical; video `payload_field_diffs=0/1105`, `ffprobe_video_diffs=0/850`, `audio_diffs=0/252`, 85 payloads 484,012,981 B 0 bad; uniform720 manifest 85/85 original inputs, digest `a670e088…`, outputs 118,386,369 B; source snapshot 2,821/2,821 match commit `5ad3c14a`; positive boot slice rc=0 ticks=2482 trace `f476557f2ade1144` 12/12.

Mismatch / blocked list:
1. **MISMATCH (repo tree):** tracked `analysis/video/prepared_movies_manifest.json` is stale `1df0c144…` (165,744 B, policy=action) instead of canonical `370f53cf…` (292,017 B, policy=uniform720). Canonical PKG itself is correct (3 copies `370f53cf…`).
2. **BLOCKED (reproduction scope):** full-document byte-identical regeneration of the enriched `analysis/video/video_inventory.json` is not possible with committed tools (enrichment builder absent); payload/field parity is verified instead.
3. **RUNTIME GAP (host observation):** boot runtime does not read `prepared_movies_manifest.json` and does not sha256-enforce `title.json` (whitespace tamper passes); integrity depends on audit/build verification.
4. **BLOCKED (console):** PS4 hardware boot/crash retest of canonical PKG `c1d9a22a…` not executed here (host-only evidence).

## Handoff / Next steps

- **Owner agent-3 / integrator:** carry the verdicts above into `reports/tasks/par01.md` for P01-C; flag the stale tracked `analysis/video/prepared_movies_manifest.json` (`1df0c144…` → replace with `370f53cf…` from `origin/agent-12/help-p93:reports/evidence/p93/agent12/prepared_movies_manifest.uniform720.json` or regenerate via `tools/ps4/prepare_movies.py --policy uniform720`) so a tree-level rebuild cannot stage the stale manifest.
- **Optional reproducibility improvement:** commit the script that enriches `extract_video.py` output into `analysis/video/video_inventory.json` (companion/reference/playback fields), so the third pin can be reproduced byte-identically like the other two.
- **Runtime hardening (optional):** if pin-hash enforcement at boot is desired for `title.json`/`blueprint_probe.json`, add a sha256 check in the host boot loader; currently only semantic validity and logo sha256 cross-check against `boot_config.json` are enforced.
- **Console:** canonical package still needs the PS4 hardware boot-to-title/crash retest (listed PENDING across fleet).
- **Re-run:** rerun `verify_p01c.py` on any recut package/extract; no local state is required beyond `--uroot`, `--package-report`, `--original`, `--work` regeneration artifacts and the boot-slice CLI.
