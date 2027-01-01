# par11 — P11-E independent asset-family sample audit (agent-51 helper)

## Summary

Independent helper audit for parity row **P11-E** (assets, cooked data, bundle & staging), executed against the ORIGINAL game cache (`C:\dgps4-cache\original`), the canonical port package extract (`work\par11_a51\uroot\uroot`: 422 files / 2,762,823,233 B, `assets/manifest.json` `e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953`, 1,131,680 B, 2,681 entries, 10 packs), and the reference trees `work\par11_a51\trees\{p95tip,p93,src5ad3}` plus owner evidence (`work\par11_a51\owner_p11e.json`, schema `dgps4.par11.agent46.p11e/1`, generated 2027-01-01T02:43:18Z).

Verdicts from the independent script:

| Family | Verdict | Basis |
|---|---|---|
| `packs_manifest_payloads` | **PASS** | 10/10 packs size+sha ok; 2,596/2,596 packed + 85/85 loose payloads re-hashed (3,944,558,840 B); 89 glb magic, 375 json parsed; 85 `movies/` copies identical |
| `movies` | **PASS** (policy note) | 85 originals freshly carved from original pak (484,012,981 B) match extracted + prepared inputs 85/85; 85 outputs (118,386,369 B) match manifest and parse as 1280x720 H.264 High@L4.0 faststart; 1280x720 is the declared `uniform720` transcode of original 1440p/1080p/1320x600 |
| `fonts` | **PASS** | 17/17 fonts match `font_fragment` and original `font_inventory` sha/bytes; 47/47 atlas pages 1,048,576 B (49,283,072 B total); 15 baked / 2 unbaked; coverage 16,064/16,064 required resolutions, 92,157 glyph records, 11,595 kerning pairs, 0 unexplained misses |
| `ui` | **PASS** (provenance note) | 101 packages = 101 widget JSON (all parse) = 101 inventory widgets; 17 screens; `data/ui/layouts` raw 3,329,236 B `8b4fbe71…` matches manifest/p95/ui_fragment; 91 loc keys resolve; 93/93 texture refs resolved; reference_integrity 0 missing / 0 unexplained (124 resolved, 9 external_dataset, 16 not_converted, 4 runtime_owned, 1 engine_internal) |
| `localization_config` | **PASS** | 1,447 keys, 15 languages, 21,705 non-empty values, 0 empty/missing/NFC; staged `localization.json` `ce6fbc26…`; config 5/5 datasets match index pins and bundle entries |
| `gameplay_data` | **PASS** | 25/25 bundle gameplay entries match staged `data/gameplay/*.json` (26 files incl. generated `index.json`, 25/25 datasets resolved by sha); 26/26 byte-identical to p93; p95 differs in 25 JSONs only in allowed provenance/derived pins (77 leaf diffs, 0 non-allowed) |
| `textures_models_flipbooks` | **PASS** | 1,225 textures = 1,101 `texture_fragment` + 77 flipbook (64 `textures/anim` + 13 `textures/ui/anim`) + 47 font atlas (exact partition); full mip-chain `raw_size` formula 1,225/1,225; models 354/354 (265 data + 89 raw glb); flipbooks 152/152 (77 texture + 75 `data/anim`) |
| `shaders` | **PASS** | 7/7 `assets/shaders/*.sb` match p92 manifest sizes/sha; LF manifest `456d857f…`, declared pin `8cfd506e…` is its CRLF variant; shaders are not in the bundle manifest |
| `staged_tree` | **PASS** | 422 files / 2,762,823,233 B grouped as expected; shared files equal to p95/p93 except the provenance-only gameplay files |
| `audio` | **MISMATCH** | 890/890 payload/sha/metadata match, but shipped `audio_fragment`/`audio_catalog`/`audio_cue_manifest`/`data/config/audio_cues.json` have 33 loop flags vs 37 in original `audio_metadata.json` and bundle manifest; 4 SE loops disabled; mutation of those 4 flags in the fragment reproduces lock x02 `002a1f52…` / 509,100 B byte-exactly |
| `bundle_lock` | **MISMATCH** | manifest (sha/bytes/entries), 10/10 packs, 85/85 loose, totals, aux `sha256_index`+`SHA256SUMS` all ok; fragment hashes stale in p95 tree: **x02** lock `002a1f52…`/509,100 vs actual `aa328659…`/509,104 (p95/p93/src5ad3) and **x05** lock `d1ce65b0…`/9,607 vs p95 actual `75ca8457…`/9,607 (matches p93/src5ad3) |
| `fragment_chain` | **MISMATCH** | 12 lock fragments cover 2,681/2,681 bundle entries exactly (0 missing/extra/dup); 28 field mismatches = x02 `meta` 4 (loop) + x05 `sha256` 24; x06 story fragment's 2 entries carry no `sha256`/`raw_size` (bundle `data/story/scripts` matches staged `story_bundle.json` `07185bc0…`/3,475,630 B; no staged copy of `data/story/index`) |

Evidence JSON (committed): `reports/evidence/par11/agent51/p11e.json`, 474,332 B, sha256 `a9fe826b5e5fa6d140caedd5f86f5c71598afcc36084d845e2ee331bc923f898`.

No original-side mismatch was found in movies, fonts, textures/models/flipbooks, UI, localization/config, or gameplay data. The two actionable candidate defects are the 4 dropped audio loop flags (with stale lock x02 hash) and the stale p95 `gameplay_fragment.json` / lock x05 hash.

## Findings

### 1. Audio loop flags (MISMATCH, confirmed root cause)

- Original `data/gameplay/audio_metadata.json` (890 cues; BGM 31, ME 6, SE 144, Voice 709): 37 cues with `looping=true`, 853 false. Bundle `assets/manifest.json` `meta.loop` has the same 37.
- Shipped `analysis/audio/audio_fragment.json` (`aa328659…`, 509,104 B), `data/audio/audio_catalog.json` (`847cc479…`, 532,255 B), `data/audio/audio_cue_manifest.json` (`2d0a4858…`, 125,487 B) and `data/config/audio_cues.json` (`ae35f9d0…`, 416,091 B) all have **33** loop flags.
- Keys in catalog/cue_manifest/audio_cues preserve original cue casing (853 case-variant keys; loop case variants `se/ExpGauge_Loop`, `se/SoulAura_Loop` normalize to manifest loops). After case normalization the missing flags are exactly four SE entries:
  - `se/eve_end09_se_noise`
  - `se/footstep_outside`
  - `se/t_prerender_painful`
  - `se/texttype_soul`
- `audio_catalog.json` and `audio_fragment.json` report those 4 entries as `loop=false` / `meta.loop=false` while manifest and original are `loop=true` (duration/sample_rate/channels/sample_format match).
- Mutation proof: flipping exactly those 4 `meta.loop` values to `true` in the fragment (round-trip exact for unmodified bytes) yields 509,100 B, sha256 `002a1f52d32f5721a4206d771f04b0b3eaff4c8e80314a74d294c9319fc34d2e`, identical to `analysis/bundle_v2/bundle_lock.json` x02 (`matches_lock_x02=true`).
- Runtime impact confirmed in p95 source: `src/ps4_app/runtime_engine.cpp:491` loads `data/audio/audio_cue_manifest.json`; `src/audio/src/cue_manifest.cpp:805-811` maps flag `"loop"` to `info.defaultLoop=true`; `src/audio/src/cue_controller.cpp:95-107` `resolveLoop(LoopMode::Auto)` returns `asset.defaultLoop`. The shipped runtime therefore runs with 33 loops, not the original 37.
- Metadata parity after normalizing the 4 UE subfolder keys (`/Game/Bacchus/Audio/SE/Footstep/Footstep_*` → `audio/se/footstep_*`) and using half-up rounding (`ms = floor(durationSeconds*1000+0.5)`; PCM bytes = `round_half_up(totalSamples)*channels*2`): 890/890 cues mapped, 890/890 match manifest `raw_size`/`meta` with 0 mismatches; catalog entries 890/890 match on `registry_path` and meta (4 loop/meta differences only).

### 2. Bundle lock & fragment hashes (MISMATCH, owner missed x05)

- Lock manifest section matches actual `uroot/assets/manifest.json`: `e74af7a2…`, 1,131,680 B, 2,681 entries, 85 loose, 10 packs.
- 10/10 packs match lock size+sha (`lock_entries` = 2,596; `stored_entries + zlib_entries` = 2,596; `zlib_entries` vs manifest zlib pack flags agree); 85/85 loose entries match; totals: 2,681 entries, 2,596 packed, 85 loose, pack bytes 2,444,803,422, loose bytes 118,386,369, total 2,563,189,791 — all ok. `gaps` empty (no budget overage, missing fragments, missing payloads).
- Aux files match lock: `analysis/bundle_v2/sha256_index.json` (`aa97b981…`, 15,061 B), `analysis/bundle_v2/SHA256SUMS` (`294a0307…`, 8,165 B).
- Fragment file hashes vs p95 tree (lock `analysis/bundle_v2/bundle_lock.json`, sha256 `f5ca5af289f41f8de6fe01d42ed9aab4cc57afa0f137ca62e98798b58aaf6e43`):
  - **x02 audio**: lock `002a1f52d32f5721a4206d771f04b0b3eaff4c8e80314a74d294c9319fc34d2e` / 509,100 B; p95, p93 and src5ad3 actual `aa328659d8e1ac15a6a9f4680ef2da583080b86c3c8ad52bcb6b4e8c870b9c85` / 509,104 B. Reproduced byte-exactly by the 4-loop mutation above.
  - **x05 gameplay**: lock `d1ce65b07b69cfc6784a85b2e95c20de10abccadc02fa6ae2a9a504e4720415c` / 9,607 B; p95 actual `75ca8457adcf32e06b1794930dfa8e55057b66b631db1f74af3395ae40aa0dc2` / 9,607 B; p93 and src5ad3 actual equal the lock (`d1ce65b0…`). Owner evidence only flagged x02; x05 is an additional lock mismatch introduced by p95's provenance-regenerated gameplay fragment.
  - x01, x03, x04, x06, x07–x11 (and `extra0:font_atlas_fragment`) match lock in p95.
- Legacy `analysis/bundle/bundle_lock.json` (game-bundle-v1, 2,633 entries / 2,548 packed, lock sha `21a572d8…`) is stale and not used by the current v2 manifest.

### 3. Fragment chain coverage vs field values (MISMATCH, correction to owner claim)

- 12 lock fragments + font atlas fragment cover all 2,681 bundle entries with 0 missing, 0 extra, 0 duplicates.
- Field-by-field comparison of fields present in each fragment (`codec: "auto"` skipped) found **28** mismatches, all confined to x02 and x05:
  - x02 (`analysis/audio/audio_fragment.json`, 890 entries): 4 `meta` mismatches (the loop flags above).
  - x05 (`analysis/gameplay/gameplay_fragment.json`, 25 entries): 24 `sha256` mismatches vs bundle; fields present are type/format/sha256/raw_size/meta/residency/priority/codec/deps. Raw sizes match; only hashes differ because p95 regenerated 25 gameplay JSONs with provenance changes (`source.censusSha256`, `source.extractedIndexSha256`, `data.census.bytes/sha256`, `data.e08Index.extractedIndexSha256`, `datasets[*].sha256`). p95's fragment matches its own 25 files 25/25, p93 and src5ad3 match the bundled 25/25.
  - x06 (`analysis/gameplay/story_fragment.json`, 2 entries): only 2 entries carry type/format/meta/residency/priority — **no `sha256` or `raw_size`**. Bundle `data/story/scripts` (`07185bc0632f4bceee3849624b2385bfb8a5233f96ec7f51a8c7437f9c444e70`, 3,475,630 B) verified equal to staged `analysis/gameplay/story_bundle.json`; `data/story/index` (`b587603b…`, 262,850 B) has no staged copy to verify against.
- Therefore the owner's statement "path/type/format/sha256/raw_size match for 2,681/2,681" is true only for coverage and for the subset of fields actually present; x06 omits sha256/raw_size on 2 entries and x02/x05 have 28 mismatched field values.

### 4. Gameplay data (PASS, provenance difference only)

- Staged `data/gameplay` has 26 files: 25 bundle entries (`data/gameplay/*.json` datasets) + generated `index.json`; `index.json` resolves 25/25 datasets by sha; all 26 files byte-identical to p93.
- vs p95 tree, 43 shared files → 18 equal, 25 differ. All 25 differing files are gameplay JSONs whose only differences are allowed provenance/derived paths: 77 leaf diffs — `/source/censusSha256` 25, `/source/extractedIndexSha256` 25, `/data/census/bytes` 1, `/data/census/sha256` 1, `/data/e08Index/extractedIndexSha256` 1, `/datasets[*]/sha256` 24; **0 non-allowed**. No content/mechanic data differs.

### 5. Movies (PASS with policy note and tooling limitation)

- Fresh carve from the original `PUKEY_GODDESS_SHOT_TRICK-Windows.pak/.ucas` produced 85 MP4s, 484,012,981 B total; resolutions 2560x1440 ×66, 1920x1080 ×18, 1320x600 ×1. All 85 match the original-derived `extracted_manifest.json` and the prepared-movie inputs 85/85.
- 85 prepared outputs (118,386,369 B) match bundle manifest sha/bytes. Pure-Python MP4 box parser confirms 1280x720, H.264 High@L4.0, faststart (`moov` before `mdat`) and matching frame counts/audio presence for 85/85.
- `pack_digest` recomputed `a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa`; prepared manifest sha `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`; 3 in-package copies (`movies/`, `assets/`, `analysis/video/`) match.
- In-tree `analysis/video/prepared_movies_manifest.json` copies in p95/p93 are stale: `1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab`, 165,744 B (not shipped).
- Policy note: original resolutions vary (66×1440p, 18×1080p, 1×1320x600); 1280x720 is the declared uniform720 transcode policy, not a lossless copy.
- Limitation: `ffprobe`/`ffmpeg` were not installed on this RDP, so verification is structural (box/frame/audio parsing), not a decode/render check. `tools/video/extract_videos.py --no-ffprobe` currently crashes in `build_summary` when `probe` is None; the fresh carve was done by importing `PakV12Reader` and `parse_mp4_boxes` directly.

### 6. Fonts, textures/models/flipbooks, UI, localization/config, shaders, staged tree (PASS)

- Fonts: 17 bundle fonts match `analysis/fonts/font_fragment.json` (17 entries) and `font_inventory.json` (sha + font_bytes); 47 atlas pages `analysis/fonts/atlas/font_atlas_*.r8`, each 1,048,576 B, total 49,283,072 B, match `font_atlas_manifest.json` and `font_atlas_fragment.json` (48 entries incl. metadata); `font_atlas_coverage.json` all_ok: 15 baked / 2 unbaked faces, 16,064/16,064 required resolutions, 92,157 glyph records, 11,595 kerning pairs.
- Textures: 1,225 bundle texture entries partitioned exactly as 1,101 `texture_fragment` + 77 flipbook textures (64 `textures/anim` + 13 `textures/ui/anim`) + 47 font atlas pages; full mip-chain `raw_size` recomputed 1,225/1,225 ok (block formats sum `ceil(max(1,w>>i)/4)*ceil(max(1,h>>i)/4)*block_bytes`; uncompressed `sum max(1,pitch>>i)*max(1,h>>i)`). Note: font atlas fragment entries use `codec: "auto"` and were skipped for raw_size formula.
- Models: 354/354 match `model_fragment` (265 data + 89 raw glb; all 89 raw glb magic/length valid; 354 raw_size/sha match bundle). Flipbooks: 152/152 (77 texture + 75 data/anim; 74 deps). All fragment fields (type/format/sha/raw_size/meta/residency/priority/codec/deps) match bundle.
- UI: 101 layout packages in `data/ui/layouts` parse and equal 101 widget JSON files under `analysis/ui/layouts/widgets/` and 101 widgets in `analysis/ui/widget_inventory.json` (`737f6649…`); 17 screens match `screens.json` `screen_order`; bundle raw layouts sha `8b4fbe7166f4af1d19d0bb972434decd900ebac0e60d33c4d125eaa958e5bf0f` / 3,329,236 B matches manifest, p95 `analysis/ui/runtime/ui_bundle.json` and `ui_fragment.json`. 91 localization text keys resolve; 93/93 layout texture references resolve via `ui_texture_index.json` `pack_path`; 10/10 sound refs and 23/23 widget refs resolve. `analysis/ui/runtime/reference_integrity.json` (sha256 `ed840035bc1f89a59b32b0e48d8e075a07ca8fe049215fbcb562a9806a6ac7be`, 156,246 B) reports `missing_runtime_assets` 0 / `unexplained_unresolved_refs` 0 and its `bundle_artifact` sha/bytes match the current bundle.
  - Observed provenance note: the report's 9 `external_dataset` sha pins (build-time `analysis/gameplay/extracted/*` inputs) match 0/9 current p95/p93/repo/staged copies; these are analysis inputs, not shipped package files. 2/5 bundle font references are composite font stacks absent from manifest; 4 video references are `runtime_owned`.
- Localization/config: `dg-loc v1`, 15 languages, 1,447 keys, 21,705 non-empty values, 0 empty/missing/unnormalized; bundle `data/localization.json` equals staged `localization.json` (`ce6fbc26cec84b8e…`). Config 5/5 datasets match data index pins and bundle entries.
- Shaders: 7/7 `assets/shaders/*.sb` (clear.frag, dg_2d.frag/vert, dg_scene3d.frag/vert, tri_static.frag/vert) match p92 shader manifest bytes/sha; manifest LF sha `456d857f33c8ecf94d6d97a78d4cf45446190c566bc592d74c337e83b5811073`, CRLF variant `8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2` (the declared pin); shaders are not in the bundle manifest.
- Staged tree: 422 files / 2,762,823,233 B; groups: `analysis/fonts` 53 (54,371,527 B), `analysis/gameplay` 21 (5,107,031 B), `analysis/ui` 108 (4,788,263 B), `analysis/video` 2, `assets/manifest.json` 1, `assets/packs` 10 (2,444,803,422 B), `assets/prepared_movies_manifest.json` 1, `assets/shaders` 7, `assets/video` 85 (118,386,369 B), `data` 43 (7,366,096 B), `eboot.bin` 1 (6,904,240 B, sha `38ff5b9e…`), `movies` 86 (118,678,386 B), `sce_module/libSceFios2.prx`, `libc.prx`, `sce_sys/about`, `sce_sys/keystone`. Shared file comparisons: vs p95 `data` 43 shared / 18 equal / 25 differ (provenance gameplay only), `analysis/fonts` 6 equal (+47 atlas pages package-only), `analysis/ui` 108 equal (+34 tree-only), `analysis/gameplay` 21 equal (+122 tree-only), `movies` 86 package-only; vs p93 `data` 42 equal (+1 package-only `config/boot_harness_scenarios.json`), `analysis/fonts` 6 equal, `analysis/ui` 105 equal (+3 package-only / 3 tree-only runtime/input files), `analysis/gameplay` 21 equal.

### 7. Owner cross-check corrections

- Owner: 4 audio loop flag mismatches and x02 lock reproduction — **confirmed** (and missing list confirmed as exactly 4 after original-case key normalization).
- Owner: only x02 fragment hash mismatch — **missed x05**: p95 `gameplay_fragment.json` `75ca8457…` vs lock `d1ce65b0…` (p93/src5ad3 match lock).
- Owner: "path/type/format/sha256/raw_size match for 2,681/2,681" — **correction**: coverage exact, but x06 story fragment (2 entries) has no sha256/raw_size, x05 has 24 sha256 mismatches and x02 has 4 meta mismatches (28 field mismatches total).
- Owner movies/fonts/ui/shaders verdicts agree with independent numbers (85 movies/484,012,981 B originals/118,386,369 B outputs, `a670e088…` pack digest, `370f53cf…` prepared manifest; 17 fonts; 101 widgets; 7 shader files).

## Changes

- Added `tools/ps4/par11/agent51/audit_p11e.py` (complete standalone audit; CLI args `--uroot --original --p95 --p93 --src5ad3 --repo --carve-dir --owner-p11e --out`; ~20 s runtime; read-only except carving original movies into `--carve-dir`; writes one JSON evidence file).
- Added `reports/evidence/par11/agent51/p11e.json` (474,332 B, sha256 `a9fe826b5e5fa6d140caedd5f86f5c71598afcc36084d845e2ee331bc923f898`; schema `dgps4.par11.agent51.p11e/1`).
- Added this report `reports/helpers/par11-agent-51.md`.
- No changes to `main`, `bin/**`, `board/tasks.json`, `.agent/**`, or other agents' reports; no original game binaries or media are committed. Work tree `work\par11_a51\` and fresh original movie carve in `C:\dgps4-cache\analysis\video` remain outside the repo.

## Verification

Commands run from `C:\dgps4-a51`:

```powershell
python -m py_compile repo\tools\ps4\par11\agent51\audit_p11e.py
python -X utf8 repo\tools\ps4\par11\agent51\audit_p11e.py `
  --uroot work\par11_a51\uroot\uroot `
  --original C:\dgps4-cache\original `
  --p95 work\par11_a51\trees\p95tip `
  --p93 work\par11_a51\trees\p93 `
  --src5ad3 work\par11_a51\trees\src5ad3 `
  --repo repo `
  --carve-dir C:\dgps4-cache\analysis\video `
  --owner-p11e work\par11_a51\owner_p11e.json `
  --out work\par11_a51\p11e_agent51.json
```

Observed output (final run, 20.1 s, exit 0):

```text
[p11e] manifest work\par11_a51\uroot\uroot\assets\manifest.json 1131680 B sha256=e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953 entries=2681
[p11e] wrote work\par11_a51\p11e_agent51.json (474332 B) in 20.1s
[p11e] verdict audio                        MISMATCH
[p11e] verdict bundle_lock                  MISMATCH
[p11e] verdict fonts                        PASS
[p11e] verdict fragment_chain               MISMATCH
[p11e] verdict gameplay_data                PASS
[p11e] verdict localization_config          PASS
[p11e] verdict movies                       PASS
[p11e] verdict packs_manifest_payloads      PASS
[p11e] verdict shaders                      PASS
[p11e] verdict staged_tree                  PASS
[p11e] verdict textures_models_flipbooks    PASS
[p11e] verdict ui                           PASS
```

- Script syntax check `py_compile` returned `COMPILE_OK`; script was re-run to completion multiple times with identical verdicts and section counts.
- Evidence copy hash verified: `(Get-FileHash repo\reports\evidence\par11\agent51\p11e.json -Algorithm SHA256)` → `a9fe826b5e5fa6d140caedd5f86f5c71598afcc36084d845e2ee331bc923f898`, 474,332 B.
- Original cache inputs hashed during the run: `PUKEY_GODDESS_SHOT_TRICK.exe` `dfbaba08…` (736,048 B), shipping exe `9c657b78…` (151,393,064 B), pak `5ce71aed…` (592,471,391 B), ucas `03a5b87e…` (390,163,568 B), utoc `6a4290fe…` (849,459 B), `global.ucas` `40c9c3bb…` (3,485,872 B), `global.utoc` `df13f8e8…` (842 B).
- Blocked/limitations recorded in the evidence JSON: original `.pak/.ucas` payloads are Oodle-compressed and no Oodle DLL is available locally, so original-side checks rely on original-derived committed inventories/fragments (`extracted_manifest.json`, `font_inventory.json`, `audio_metadata.json`, etc.) plus the fresh pak movie carve, not a fresh extraction of every original payload; no canonical `.pkg` exists on this RDP, so the canonical package is represented by the complete 422-file extract `work\par11_a51\uroot\uroot`; `ffprobe`/`ffmpeg` absent, so movies were checked structurally with a pure-Python MP4 parser rather than decoded.

## Handoff / Next steps

1. **Fix audio loop flags (x02):** regenerate `analysis/audio/audio_fragment.json`, `data/audio/audio_catalog.json`, `data/audio/audio_cue_manifest.json`, and `data/config/audio_cues.json` with loop flags following original `audio_metadata.json` (37 loops; add `se/eve_end09_se_noise`, `se/footstep_outside`, `se/t_prerender_painful`, `se/texttype_soul`), then update lock x02 to the 509,100 B `002a1f52d32f5721a4206d771f04b0b3eaff4c8e80314a74d294c9319fc34d2e` output. The audit's mutation already proves this exact hash is reproducible.
2. **Fix gameplay fragment (x05):** regenerate `analysis/gameplay/gameplay_fragment.json` from the canonical bundled gameplay JSONs (p93/src5ad3 fragment `d1ce65b0…`/9,607 B matches lock and bundle 25/25) so it no longer carries p95's provenance-derived hashes; alternatively regenerate bundle data, lock, and the game pack from the provenance-churned data, but that would also change the bundle manifest and pack hash. The non-churning option is strongly preferred.
3. **Hygiene (not shipped):** refresh stale in-tree `analysis/video/prepared_movies_manifest.json` (`1df0c144…`, 165,744 B) to the shipped `370f53cf…` copy in p95/p93; optionally add `sha256`/`raw_size` to x06 story fragment entries and stage `data/story/index` if lock coverage should include those fields.
4. Re-run the audit command above after fixes; expected verdicts: `audio`, `bundle_lock`, `fragment_chain` turn PASS (fragment chain once x02/x05 field mismatches and lock hashes are resolved and x06 coverage is documented).
5. Owner/integrator should treat the owner's "2,681/2,681 fields match" and "x02 only" claims as superseded by the 28 field mismatches and the additional x05 lock mismatch documented here.
