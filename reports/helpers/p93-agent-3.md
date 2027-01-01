# p93-agent-3 — P93-08 Runtime-input completeness vs original game

## Summary

HELPER deliverable for **P93-08** (agent-3). I built a deterministic, fail-closed
verifier plus a derived 321-extra inventory, traced the real PS4 runtime file-load
graph in source (`5ad3c14a` p95+p87 lineage), and checked the staged `/app0` runtime
inputs (fonts, UI, gameplay/text, audio, movies, story, data, shaders, the 10-pack
`game-bundle-v2` asset bundle, and the packaged ELF/eboot) against the original game
(`C:\dgps4-cache\original`) and its recovered manifests.

Results (all CONFIRMED by executed commands in this session):

- **Canonical a44 build inputs + payload plan: 19/19 blocking checks PASS**, 0 blocking
  failures. One **advisory FAIL**: `elf_has_compiled_video_decode_hook` — canonical ELF
  `a1b86d9f…` has **both software video decode hooks compiled out** (OpenH264 and FFmpeg
  stubs return false / write nullptr). The 85 uniform720 movies are staged and
  manifest-correct but cannot preload/decode/play on PS4 with this ELF. Boot-to-title
  (catalog/manifest load) is unaffected.
- **6/6 negative controls FAIL as designed** (bad host-path ELF `be81fbd2`, stale
  prepared manifest `1df0c144`, interim 315-extra staging, 318-extra inventory missing
  the 3 boot files, build-info `extra_file_count=0`, one tampered extra SHA in
  package-report).
- **Direct read-only audit of the canonical a44 extracted payload** on agent-30
  (`p93_a44_final_p95p87\build\package-work\extract\uroot`, produced by that build's
  own `pkg_extract`): **321/321 extras byte+SHA-256 match**, 3 prepared-manifest copies
  byte-identical `370f53cf…` (uniform720), `assets/manifest.json` `e74af7a2…`, 10 packs
  and 85 loose videos verified, eboot `38ff5b9e…`; 422 files / 2,762,823,233 B.
- **Candidate OpenH264-ON ELF audited (agent-29's `8a3b199b…`, 9,092,056 B): 16/16
  blocking checks + 1/1 advisory PASS** — real `createPs4OpenH264DecodeHook` (322 B),
  `ps4OpenH264HookCompiledEv` returns true, `WelsCreateDecoder` ×2, 0 host tokens,
  1 `/app0/assets/shaders`. This is the ready replacement if the owner chooses Option B
  (rebuild eboot/PKG with this ELF). Evidence: `candidate_openh264_on_elf_audit.json`.
- **No missing, stale, or placeholder runtime input file** was found for the boot/title
  runtime graph on the canonical a44 payload. Remaining items are one advisory
  functional gap (video decoder not compiled in), original-side fidelity gaps, and
  console evidence (**CONSOLE-PENDING** — no PS4 hardware boot was run by me).

Provenance: canonical a44 metadata (`build-info.txt` sha256 `2f973fc0…`,
`package-report.json` sha256 `acecfb6f…`, ELF `a1b86d9f…` 8,561,560 B) was copied
read-only from agent-30 to `C:\dgps4-a3\work\incoming\a44\`; the extracted payload
audit ran read-only on agent-30 against the committed inventory. The canonical a44
PKG itself is `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`
(2,784,952,320 B) per build-info/package-report; independent PKG re-extraction and
console verification are owned by other helpers (agent-9/agent-12/agent-42/agent-15
reported in #p93; not re-executed by me).

## Findings

### 1. Staging inventory closure (321 = 313 TSV + 7 shaders + 1 env manifest)

- `tools/ps4/p93/agent3/runtime_inputs_321.json` (69,932 B, sha256 `2e3e77ee…`):
  321 unique paths — `repo` 179, `font_atlas_page` 47, `movie` 85, `shader` 7,
  `prepared_manifest` 3; `staged_by`: `tsv` 313, `shader_dir` 7, `prepared_env` 1;
  **total 191,388,946 B** (matches `extra_asset_total_bytes` in a44 build-info/report).
- `extra_files_313.agent12.tsv`: 313 rows, 313 unique destinations, exact set equality
  with inventory minus 7 shaders minus `assets/prepared_movies_manifest.json`
  (staged by `PS4_PREPARED_MOVIES_MANIFEST`). Only difference vs the other a30 TSV is
  the prepared-manifest source path (`.agent12-370f53cf.json` vs
  `prepared_movies_manifest.uniform720.json`), both mapping to the same destinations.
- 179 repo-source extras: 175 match the current `main` tree byte-for-byte; 4 are from
  the integration tree (not merged to `main` at 8a252bd/c695d93c):
  `analysis/ui/inputs/p44/ui_nav_rules.json`, `analysis/ui/runtime/p18_flow_bindings.json`,
  `analysis/ui/runtime/ui_texture_index.json`, `data/config/boot_harness_scenarios.json`
  — all 4 match the `ef7b95f4` working tree / `5ad3c14a` blobs (verified via
  `--source-tree C:\dgps4-a3\work\tree_src`).
- Boot pins (in inventory and repo): `blueprint_probe.json` `f65d1295…` 119,926 B;
  `event_scripts/title.json` `f393fbe3…` 8,457 B; `video_inventory.json` `a706f8b9…`
  491,557 B.
- The interim 318-extra staging (`work\staging\uroot`, 315 files) misses 6 extras:
  the 3 boot files + all 3 prepared-manifest copies; its one manifest copy is stale
  `1df0c144…` (165,744 B, `policy=action`).

### 2. What the PS4 runtime actually opens (source trace `5ad3c14a`)

- **Mount** (`src/assets`, `src/ps4_app/ps4_runtime_ports.cpp`):
  `/app0/assets/manifest.json` + 10 packs `/app0/assets/packs/*.dgpack` (pack SHA
  verified at mount).
- **GNM init** (`src/render/ps4/gnm_backend.cpp:281-283`,
  `ps4_gnm_device_ps4.cpp:425-427`, `gnm_scene3d_ps4.cpp:566-570`): 7 shaders loaded
  by bare name from `/app0/assets/shaders`: `clear.frag.sb`,
  `tri_static.vert.sb`, `tri_static.frag.sb`, `dg_2d.vert.sb`, `dg_2d.frag.sb`,
  `dg_scene3d.vert.sb`, `dg_scene3d.frag.sb`.
- **Boot** (`src/bootslice/boot_slice.cpp:58-61,255-275`):
  `data/config/boot_config.json`, `analysis/gameplay/blueprint_probe.json`,
  `analysis/gameplay/extracted/event_scripts/title.json`,
  `analysis/video/video_inventory.json`, plus mapped widget JSONs under
  `analysis/ui/layouts/widgets/...`.
- **RuntimeEngine** (`src/ps4_app/runtime_engine.cpp:344-529`, `repo_root=/app0`):
  `analysis/fonts/font_atlas_manifest.json`, `data/ui/font_manifest.json`,
  `analysis/fonts/atlas/*.r8`, `analysis/ui/runtime/ui_texture_index.json`,
  `WidgetCatalog::load_repo` (`analysis/ui/layouts/{index,screens}.json` + 101 widget
  files + `analysis/ui/widget_inventory.json` + 17 `DA_LocalizeTextData_*.json` +
  `data/localization/localization.json`), `analysis/ui/runtime/p18_flow_bindings.json`,
  `analysis/gameplay/story_bundle.json`, `data/audio/audio_cue_manifest.json`, and the
  movie manifest from `ps4_entry.cpp:173-183` + `ps4_runtime_ports.cpp:449-455`
  (`/app0/movies/prepared_movies_manifest.json` first; `/app0/assets/…`,
  `/app0/prepared_movies_manifest.json`, `/app0/analysis/video/…` fallbacks).
- All of these resolve inside the canonical a44 payload (verified by the 321-extra
  audit + asset bundle audit).

### 3. Category completeness vs original game

| Area | Confirmed evidence |
|---|---|
| **Original cache** | `C:\dgps4-cache\original`: 107 real files / 1,195,382,651 B (excluding the 88-byte `bin\ps4-fetch.py` marker `.dgps4-core-ready-v1`). All 8 key-file pins in `analysis/ps4/original_runtime_inputs.json` re-verified by SHA-256: root exe `dfbaba08…`, Shipping exe `9c657b78…`, pak `5ce71aed…`, ucas `03a5b87e…`, utoc `6a4290fe…`, global.ucas `40c9c3bb…`, global.utoc `df13f8e8…`, steam_api64 `36aacb0e…`. Video inventory confirms `all_mp4_entries_in_pak=true`. |
| **Fonts** | 47 atlas pages (49,283,072 B) match `font_atlas_manifest.json` bytes + 16-hex SHA prefix and `game-bundle-v2` `textures/ui/font_atlas/font_atlas_000..046` full SHA/raw_size. 15 baked faces, 92,157 glyph records, 11,595 kerning pairs, 145 size records; `data/ui/font_manifest.json` validation `all_language_smoke_tests_pass=true` (15 languages, 17 selected faces). 2 selected-but-unbaked faces (`noto_emoji`, `noto_serif_tibetan`, reason `no_required_codepoints`) are not needed: scan of 44,857 localization+DA strings (1,755,764 chars) found **0 astral emoji, 0 Tibetan** codepoints; coverage manifest `all_ok=true`, 16,064/16,064 glyph resolutions, 0 misses. |
| **UI** | `ui_texture_index.json`: 91 entries, 93/93 layout textures resolved, 0 unresolved (exact 62, inventory_fragment 10, trailing_underscore 6, ui_art_to_art 15); every entry's `pack_path` + SHA exists in the v2 manifest. Layouts: 101 packages, 0 failed, 0 skipped, 3,696 exports, 1,028 widgets, 16 screens (17 `screen_order` entries); 101 staged widget JSONs == 101 index `widget_output` paths == 101 repo files. Note: `ui_texture_index.sources.bundle_manifest.sha256` names an older host manifest (`03cb6a21…`), but all 91 entries still match the shipped v2 manifest by path+SHA. |
| **Audio** | `data/audio/audio_cue_manifest.json` (source sha `33fe93ed…` == repo `analysis/audio/audio_cues.json`): 890 assets, 100 cues. Lowercased asset IDs == all 890 `game-bundle-v2` `audio/*` entries exactly, 0 collisions (853 IDs differ only by case); runtime maps `"audio/" + lowercase(ID)` (`src/audio/include/dg/audio/audio_catalog.hpp:68`); 0 cue asset refs unresolved. `unresolved.pending_conversion` text is stale: the v2 bundle now packs 890 audio entries (packs audio/audio_bgm/audio_se/audio_voice = 990,266,144 B). |
| **Story/text** | `story_bundle.json`: 126 scripts/roots, 6,054 commands, 367 conditions, 3,057 entry nodes, 6,541 properties, 173 command classes, 65/65 jumps, 152/153 run-script targets, 774 distinct localization keys from 1,108 refs; 17 DA tables + combined `data/localization/localization.json` (1,447 entries × 15). 1,107/1,108 loc refs resolve in both; the 1 unresolved is not a key: `cs_search_bardrink#31` Text, `table_id=null`, `key=c4ca4238a0b923820dcc509a6f75849b`, `source_string="1"` (literal, benign). |
| **Video** | `video_inventory.json` (`a706f8b9…`, 491,557 B): 85 movies, 484,012,981 B, 354.18329 s, all 85 MP4s in the original pak (Event 14 / Fam 54 / Logo 3 / Player 14). Uniform720 manifests: canonical `370f53cf…` (292,017 B, wall 14.341) and earlier run `1251bc9d…` (292,017 B, wall 11.519) are **semantically equal** (only `generated_utc`, `summary.wall_seconds` differ): policy uniform720, 85 outputs 1280x720 High@L4.0, faststart, no ctts, input 484,012,981 B → output 118,386,369 B, `pack_digest_sha256` `a670e088…`, source manifest `5a3c8e2b…` == repo `analysis/video/extracted_manifest.json`. All 85 `movies/movie_XX.mp4` SHA/bytes match uniform720 outputs and the 85 loose `video/movie_XX.mp4` entries in the v2 bundle manifest. **Advisory:** decode hook absent in canonical ELF (Findings §4). |
| **Data extras** | 43 staged `data/*` extras: 30 map 1:1 to packed v2 manifest entries (`data/config` 5, `data/gameplay` 25 → `gameplay/*`) with identical SHA-256 and `raw_size` (pack record `size` is compressed size). 13 loose-only: 3 runtime-required (`data/ui/font_manifest.json`, `data/audio/audio_cue_manifest.json`, `data/localization/localization.json`), 1 optional loc_ui (`data/ui/font_cmap_ranges.json`), 6 tooling (`data/audio/audio_catalog.json`, `data/input/steaminput_manifest.json`, `data/config/boot_harness_scenarios.json`, `data/text/localization_extract_subset.{compact,coverage,manifest}.json`), 3 staging indexes (`data/{config,gameplay,localization}/index.json`). |
| **Shaders** | 7 `.sb` files (228–384 B), unique SHA-256, names == the union of names loaded by the 3 GNM source sites: `clear.frag.sb be391a2b…` 240 B, `dg_2d.frag.sb 411de9fa…` 340 B, `dg_2d.vert.sb 7a93aa8f…` 228 B, `dg_scene3d.frag.sb 3bde9545…` 384 B, `dg_scene3d.vert.sb 78423400…` 308 B, `tri_static.frag.sb a85b5ac8…` 248 B, `tri_static.vert.sb dbc2c7f4…` 304 B. Derived set digest (`name bytes sha256` per line, sorted by path) = `0bb6fa5c3794fd51ec18fcc566b3f0d657f0314f1314fe5b03efc02a6df56ebc`. The fleet label `8cfd506e` **is reproduced** by the verifier with the repo's own validator: `scripts/ps4/opengnm/validate_sb.py --sb-dir <7 .sb> --target base --manifest <tmp>` → exit 0, 7 `OK` lines, 3,059 B manifest sha256 `8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2` == pin (matches agent-35's independent run). |
| **Bundle v2** | `manifest.json` `e74af7a2…` (1,131,680 B), `game-bundle-v2`, asset_root `/app0/assets`: 2,681 entries = 2,596 packed + 85 loose; types texture 1,225 / audio 890 / data 375 / raw 89 / video 85 / font 17; 10 packs, pack bytes 2,444,803,422, loose 118,386,369, total 2,563,189,791 (headroom 121,164,769 under 2,684,354,560). `SHA256SUMS` `294a0307…` 96 rows == manifest + packs + loose videos; `sha256_index.json` `aa97b981…` 96 files / 2,564,321,471 B; `bundle_lock.json` `f5ca5af2…` complete, gaps empty; `bundle_report.json` verification passed (build_manifest 2,681; cpp_probe 2,596 entries/10 packs PASS; determinism; loose 85). |
| **Canonical a44 PKG metadata** | `build-info.txt` (`2f973fc0…`): ELF `a1b86d9f…` 8,561,560 B, eboot `38ff5b9e…` 6,904,240 B, PKG `c1d9a22a…` 2,784,952,320 B, `extra_file_count=321`, `extra_file_list_count=313`, `extra_asset_file_count=321`, `extra_asset_total_bytes=191388946`, manifest `370f53cf…`, bundle `e74af7a2…`, packaging ok, report_status ok, pkg_validate 28 ok/0 fail, listentries 14, pkg_extract 421/421. `package-report.json` (`acecfb6f…`): staging extras 321/321 paths match inventory, 318 byte+sha identical + 3 prepared copies all `370f53cf…`, 96 assets / 2,564,321,471 B (manifest + 10 pack SHAs + 85 loose video SHAs all match bundle/inventory), reference/budget/bundle-manifest validation pass. |
| **a44 extracted payload** | Read-only audit on agent-30 (`extract\uroot` from the a44 build): **321/321 extras matched**, 3 prepared copies identical `370f53cf…`, assets manifest `e74af7a2…` (1,131,680 B), 10 packs 0 bad, 85 loose videos 0 bad, eboot `38ff5b9e…`; 422 files / 2,762,823,233 B. Both `movies/movie_XX.mp4` (85) and `assets/video/movie_XX.mp4` (85) are present (see gap 6). |
| **ELF clean path** | `a1b86d9f…`: `C:/`=0, `C:\`=0, `D:/`=0, `Program Files`=0, `\Users\`=0, `/app0/assets/shaders`=1. Bad `be81fbd2…` (8,424,520 B): `C:/`=1, `Program Files`=1 → rejected. |

### 4. ADVISORY FAIL — canonical ELF has no compiled video decode hook (CONFIRMED)

The verifier parses the ELF `.symtab` and disassembles the two hook functions:

- `_ZN2dg5video23ps4OpenH264HookCompiledEv` @4951568, 8 bytes
  `55 48 89 e5 31 c0 5d c3` = `push rbp; mov rbp,rsp; xor eax,eax; pop rbp; ret`
  → returns **false**.
- `_ZN2dg5video27createPs4OpenH264DecodeHookEv` @4951584, 16 bytes
  `55 48 89 e5 48 89 f8 48 c7 07 00 00 00 00 5d c3` → writes nullptr to the sret slot
  and returns (stub unique_ptr).
- `_ZN2dg5video21ps4FfmpegHookCompiledEv` @4951536 and
  `_ZN2dg5video25createPs4FfmpegDecodeHookEv` @4951552 are the same two stubs.
- `WelsCreateDecoder` references in the ELF: **0**; backend name
  `ps4-openh264-software-decode`: **0**.
- Both banner strings are present in every build (`OpenH264 v2.6.0 … compiled in
  (DG_VIDEO_ENABLE_OPENH264=ON)` ×1 and `DG_VIDEO_ENABLE_OPENH264=OFF: …` ×1) because
  `queryPs4VideoBackendAvailability()` compiles both ternary branches
  (`src/video/ps4_decode_hook.cpp:78-84`); the stubbed function bodies are the proof.
- The earlier ef7-tree ELF `f5f288ed…` (8,424,520 B) has no OpenH264 symbols at all
  (`ps4OpenH264HookCompiledEv`/create absent) and the same FFmpeg stubs → also no
  decode hook. (Agent-29 reported this gap in #p93 at 00:31Z and built an
  `-DDG_VIDEO_ENABLE_OPENH264=ON` ELF `8a3b199b…`, audited below; I reproduced the gap
  independently from the ELF bytes and source.)
- Source consequence (`5ad3c14a`): `src/video/CMakeLists.txt:53-54` defaults
  `DG_VIDEO_ENABLE_OPENH264` OFF; `ps4_decode_hook.cpp:98-116` returns `nullptr` when
  neither hook is compiled; `ps4_runtime_ports.cpp:419-441` configures `VideoService`
  with the Ps4Decode backend; `src/runtime/video_service.cpp:322` fails with
  `"video preload failed: PS4 decode hook factory returned null"`. The engine still
  loads the uniform720 manifest catalog (boot/title path), so **the 85 staged movies
  are complete files but non-playable on PS4 with canonical ELF `a1b86d9f`**. Owner
  decision needed: ship an ON ELF (then re-run with `--elf <new> --expect-elf-sha256
  <new>` and expect the advisory to pass) or declare movie playback PENDING.

  **Candidate ON ELF verified (`8a3b199b44d062ad45c901a848828d5caa5d237df615eeab492f4c823650f7d4`,
  9,092,056 B, agent-29 build from `5ad3c14a`, copy at
  `C:\dgps4-a30\work\p93_a29\drunken_goddess_5ad3c14a_openh264_on.elf` and local
  `work\incoming\a29\`):** same verifier run → `RESULT: PASS (blocking 16/16 ok;
  advisory 1/1 ok)`, 0 failures. `ps4OpenH264HookCompiledEv` bytes
  `55 48 89 e5 b0 01 5d c3` (`mov al,1` — returns true), `createPs4OpenH264DecodeHookEv`
  is a real 322-byte function `55 48 89 e5 41 56 53 48 89 fb bf 00 02 00 00 e8 0c ac b8 ff …`,
  `WelsCreateDecoder` ×2, `ps4-openh264-software-decode` ×1, host tokens all 0,
  `/app0/assets/shaders` = 1. FFmpeg hook remains the expected stub (OpenH264 is the
  shipped decoder). Evidence: `analysis/ps4/p93/agent3/candidate_openh264_on_elf_audit.json`
  (18,894 B). This is the concrete Option B input for the owner: rebuild eboot + PKG
  from `5ad3c14a` sources with this ELF and regenerate build-info/package-report pins;
  the verifier's advisory check flips to PASS for the embedded ELF.

  **Agent-19 p16 candidate ELF `9f39fd066c4553e5cc008961f15a8ebc272d6c58aee6d993a38cbb9a347d6dd3`
  (8,561,560 B, `C:\\dgps4-a30\\work\\p93\\fixed_elf_a19_p95p87p16\\drunken_goddess.elf`)
  audited with the same ELF-only verifier command:** `RESULT: PASS (blocking 16/16 ok;
  advisory 0/1 ok)` — host tokens all 0, `/app0/assets/shaders` = 1, but OpenH264 and
  FFmpeg `hook_status` are both `stub_returns_false` and `WelsCreateDecoder` = 0, so it
  also has no video decoder. Evidence:
  `analysis/ps4/p93/agent3/candidate_a19_p16_elf_audit.json`. If the owner takes the
  agent-19 p16 parity rebuild, a combined p95+p87+p16 + `DG_VIDEO_ENABLE_OPENH264=ON`
  ELF would be needed to also clear the advisory.

### 5. Gaps / mismatches (none is a missing runtime input file)

1. **Video decoder not compiled in canonical ELF** — advisory FAIL above; needs owner
   decision/rebuild (agent-29 candidate). This is the one functional runtime gap.
2. **Story run-script target** (original-side): 1/153 unresolved —
   `Search/CS_Serach_ConfirmFinishSearch` (`cs_serach_confirmfinishsearch`, asset
   index 101, export 44 `CBS_Command_RunScript_0`) targets
   `/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00`, not among the 126 decoded
   scripts. Runtime skips that one command (fidelity gap only).
3. **2 unbaked font faces** (`noto_emoji`, `noto_serif_tibetan`): zero required
   codepoints in all shipped text (confirmed); no action needed unless text changes.
4. **4 integration-tree inputs not merged to `main`** at 8a252bd/c695d93c
   (`ui_nav_rules.json`, `p18_flow_bindings.json`, `ui_texture_index.json`,
   `boot_harness_scenarios.json`); the final release branch must carry them.
5. **`ui_texture_index` source pin** names older manifest `03cb6a21…`; harmless (all 91
   entries match v2 by path+SHA).
6. **Duplicate movie bytes in payload (size only):** extras include 85
   `movies/movie_XX.mp4` (118,386,369 B) byte-identical to the 85 bundle loose
   `assets/video/movie_XX.mp4`; the staging report marks all 417 assets+extras as
   hardlinks, but the extracted payload carries both sets (422 files, 2,762,823,233 B).
   Both paths are referenced by different consumers (movie manifest `app0_path` vs
   asset manifest loose entry), so this is redundancy, not a failure.
7. **CONSOLE-PENDING:** no PS4 hardware boot or movie playback was executed by me.
8. **Independent PKG re-extraction:** I audited the a44 build's own `pkg_extract`
   output on agent-30 plus build-info/package-report and the ELF; I did not re-download
   or re-extract the 2.78 GB PKG myself (peers agent-9/12/15/42 reported independent
   PkgTool runs in #p93).

## Changes

- `tools/ps4/p93/agent3/verify_runtime_input_completeness_agent3.py` (sha256
  `e80ea54c0c089a23cf0cd484cb9328450dac6a6bf26225c2d2d78bd010a1b6d0`, 77,079 B) — deterministic
  stdlib-only verifier: 19 blocking checks + 1 advisory check (the shader check also
  runs the repo's `scripts/ps4/opengnm/validate_sb.py --target base` in a temp dir and
  pins the resulting 3,059 B `shader-manifest.json` sha256 `8cfd506e…`); options `--bundle-dir`,
  `--uniform-manifest`, `--reference-uniform-manifest`, `--tsv`, `--elf
  [--expect-elf-sha256]`, `--shader-dir`, `--stage-dir`, `--original-root`,
  `--build-info`, `--package-report`, `--expect-pkg-sha256`, `--source-tree`,
  `--json-out`. Checks record `severity` (`blocking`/`advisory`); exit 0 only if all
  blocking checks pass; advisory failures are listed in `advisory_failures`.
- `tools/ps4/p93/agent3/runtime_inputs_321.json` (69,932 B, sha256 `2e3e77ee…`) —
  derived 321-extra inventory (path, bytes, sha256, class, staged_by; prepared copies
  pinned to canonical uniform720 `370f53cf…`, with note on `1251bc9d…` run variant).
- `tools/ps4/p93/agent3/audit_extract_payload_agent3.py` — stdlib-only read-only audit
  of an extracted `/app0` payload tree against the inventory + bundle manifest +
  eboot/loose/movies checks (used on agent-30).
- `analysis/ps4/p93/agent3/runtime_input_completeness_evidence.json` (24,285 B) — full
  evidence JSON of the PASS run (canonical a44 ELF/build-info/package-report).
- `analysis/ps4/p93/agent3/candidate_openh264_on_elf_audit.json` (18,894 B) — verifier
  evidence JSON for agent-29's OpenH264-ON ELF `8a3b199b…` (16/16 blocking + 1/1 advisory PASS).
- `analysis/ps4/p93/agent3/candidate_a19_p16_elf_audit.json` — verifier evidence JSON for
  agent-19's p16 merged-tree ELF `9f39fd06…` (16/16 blocking PASS, advisory FAIL: still no decode hook).
- `analysis/ps4/p93/agent3/runtime_completeness_negative_controls.json` (8,352 B) —
  6 negative controls with failed check names/details (all regenerated with the current
  verifier sha `e80ea54c…`).
- `analysis/ps4/p93/agent3/extract_payload_audit_a44.json` (1,668 B) — canonical a44
  extracted payload audit result.
- `reports/helpers/p93-agent-3.md` — this report.

## Verification

All commands ran from `C:\dgps4-a3\repo` on Windows (pwsh, Python 3.12) against
`work\incoming\a30` (bundle metadata), `work\incoming\a44` (canonical ELF/build-info/
package-report), `work\final_inputs`, `work\tree_src` (ef7b95f4/5ad3c14a worktree) and
`C:\dgps4-cache\original`.

Positive run:

```powershell
python -X utf8 tools\ps4\p93\agent3\verify_runtime_input_completeness_agent3.py `
  --source-tree C:\dgps4-a3\work\tree_src `
  --bundle-dir C:\dgps4-a3\work\incoming\a30 `
  --uniform-manifest C:\dgps4-a3\work\final_inputs\prepared_movies_manifest.uniform720.agent12-370f53cf.json `
  --reference-uniform-manifest C:\dgps4-a3\work\incoming\a30\prepared_movies_manifest.uniform720.json `
  --tsv C:\dgps4-a3\work\final_inputs\extra_files_313.agent12.tsv `
  --elf C:\dgps4-a3\work\incoming\a44\drunken_goddess.elf `
  --expect-elf-sha256 a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7 `
  --shader-dir C:\dgps4-a3\work\incoming\a30\shaders `
  --original-root C:\dgps4-cache\original `
  --build-info C:\dgps4-a3\work\incoming\a44\build-info.txt `
  --package-report C:\dgps4-a3\work\incoming\a44\package-report.json `
  --expect-pkg-sha256 c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755 `
  --json-out C:\dgps4-a3\work\evidence_agent3.json
```

Output: exit 0, `RESULT: PASS (blocking 19/19 ok; advisory 0/1 ok)`. Blocking PASS:
`inventory_shape_321`, `repo_source_179_files_match_inventory`,
`boot_pins_present_in_inventory_and_repo`, `asset_manifest_game_bundle_v2_available`,
`fonts_atlas_complete_and_unbaked_faces_unneeded`,
`audio_890_cue_assets_map_to_manifest_lowercase`,
`story_bundle_126_scripts_known_gaps_only`, `ui_texture_index_91_and_layouts_101`,
`video_inventory_85_matches_inventory_and_pins`,
`prepared_manifest_3_copies_identical_in_inventory`,
`uniform720_manifest_semantics_85_outputs_match_staged_movies`,
`shaders_7_match_runtime_loads`, `tsv_313_rows_cover_all_staged_by_tsv_paths`,
`bundle_v2_metadata_lock_sums_index_report_consistent`,
`elf_clean_shader_path_no_host_tokens`,
`pkg_build_info_321_closure_matches_inventory_and_bundle_pins`,
`pkg_package_report_extras_321_match_inventory_and_assets_96`,
`original_game_root_key_file_pins_match`,
`data_extras_43_30_match_pack_entries_13_loose_classified`.
Advisory FAIL: `elf_has_compiled_video_decode_hook` (hook_status openh264/ffmpeg =
`stub_returns_false`, `video_decode_hook_compiled=false`).
Uniform manifest comparison: primary file sha `370f53cf…` (wall 14.341), reference
`1251bc9d…` (wall 11.519), `semantic_equal_to_primary=true`, `semantic_diff_keys=[]`.
Shader manifest: the `shaders_7_match_runtime_loads` check ran
`scripts\ps4\opengnm\validate_sb.py --sb-dir work\incoming\a30\shaders --target base
--manifest <tmp>\shader-manifest.json` → exit 0, 7 `OK` lines, 3,059 B manifest sha256
`8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2`,
`matches_fleet_8cfd506e_pin=true`.

Candidate OpenH264-ON ELF run (agent-29 `8a3b199b…`):

```powershell
python -X utf8 tools\ps4\p93\agent3\verify_runtime_input_completeness_agent3.py `
  --source-tree C:\dgps4-a3\work\tree_src --bundle-dir C:\dgps4-a3\work\incoming\a30 `
  --uniform-manifest ...\uniform720.agent12-370f53cf.json `
  --tsv ...\extra_files_313.agent12.tsv `
  --elf C:\dgps4-a3\work\incoming\a29\drunken_goddess_5ad3c14a_openh264_on.elf `
  --expect-elf-sha256 8a3b199b44d062ad45c901a848828d5caa5d237df615eeab492f4c823650f7d4 `
  --shader-dir C:\dgps4-a3\work\incoming\a30\shaders `
  --json-out C:\dgps4-a3\work\evidence_on_elf.json
```

Output: exit 0, `RESULT: PASS (blocking 16/16 ok; advisory 1/1 ok)` (no
build-info/package-report/original-root args for this ELF-only candidate run);
`hook_status={"openh264": "compiled_flag_true", "ffmpeg": "stub_returns_false"}`;
`ps4OpenH264HookCompiledEv` bytes `554889e5b0015dc3`; `createPs4OpenH264DecodeHookEv`
size 322; `WelsCreateDecoder` count 2; `ps4-openh264-software-decode` count 1;
host tokens all 0; `/app0/assets/shaders` count 1. Committed as
`analysis/ps4/p93/agent3/candidate_openh264_on_elf_audit.json`.

Canonical a44 extracted payload audit (script + inventory copied to
`C:\dgps4-a30\work\agent3_p93_08\`, run read-only on agent-30, result copied back):

```powershell
python audit_extract_payload_agent3.py `
  C:\dgps4-a30\work\p93_a44_final_p95p87\build\package-work\extract\uroot `
  C:\dgps4-a30\work\agent3_p93_08\runtime_inputs_321.json ...\extract_audit.json
```

Output: `extras_matched=321/321`, `missing_count=0`, `prepared_manifests_identical=true`
(all three `370f53cf…`), `asset_info` manifest `e74af7a2…` 1,131,680 B, packs_checked 10
`packs_bad=[]`, loose_checked 85 `loose_bad=[]`, eboot `38ff5b9ef7352b13…` 6,904,240 B,
movies 85 extras + 85 assets/video, `extract_file_count=422`,
`extract_total_bytes=2762823233`, `passed=true`, exit 0. Inventory sha recorded in audit:
`2e3e77ee…`.

Negative controls (all executed with the current verifier; saved in `work\negctl\*.json`
and summarized in the committed negative-controls JSON):

| Control | Failed blocking check(s) | Observed detail |
|---|---|---|
| Bad ELF `be81fbd2` | `elf_clean_shader_path_no_host_tokens` | `C:/`=1, `Program Files`=1, anchor=1; sha `be81fbd2…` (15/16 blocking) |
| Stale manifest `1df0c144` | `uniform720_manifest_semantics_85_outputs_match_staged_movies` | `policy=action`, outputs not 1280x720, ≠ staged movies (15/16) |
| Interim staging `work\staging\uroot` | `stage_dir_contains_all_321_extras_identical` | missing 6 = 3 boot files + 3 prepared copies; copies not identical (16/17) |
| 318-extra inventory | `inventory_shape_321`, `repo_source_179_files_match_inventory`, `boot_pins_present_in_inventory_and_repo`, `video_inventory_85_matches_inventory_and_pins`, `tsv_313_rows_cover_all_staged_by_tsv_paths` | 318 ≠ 321, boot pins absent (11/16) |
| Tampered build-info `extra_file_count=0` | `pkg_build_info_321_closure_matches_inventory_and_bundle_pins` | 0 != 321 (17/18) |
| Tampered package-report (one extra sha → 0×64) | `pkg_package_report_extras_321_match_inventory_and_assets_96` | sha differs for `analysis/gameplay/story_bundle.json` (17/18) |

All six exited 1; each also recorded the advisory failure (canonical/ef7-family ELFs
used in the controls have no decode hook). Other executed checks: source trace greps
in `work\tree_src` at `5ad3c14a`; ELF symtab/hex dumps of `a1b86d9f` and `f5f288ed`;
`git fetch origin main`; local copies of a44 artifacts via `scp` from agent-30.

## Handoff / Next steps

1. **Decide on the video decode hook (owner/integrator):** Option A — ship canonical
   `a1b86d9f…`/PKG `c1d9a22a…` and record movie/cut-in playback as PENDING (boot/title
   unaffected); Option B — rebuild eboot/PKG with agent-29's OpenH264-ON ELF
   `8a3b199b…` (already audited: 16/16 blocking + 1/1 advisory PASS, see §4), then
   re-run this verifier with `--elf <new> --build-info <new> --package-report <new>
   --expect-pkg-sha256 <new>` and expect `elf_has_compiled_video_decode_hook` PASS.
2. **Packaging gate:** call the verifier after payload extraction
   (`--stage-dir <extracted-app0> --elf <embedded ELF> --build-info … --package-report …
   --bundle-dir … --uniform-manifest … --tsv … --shader-dir … --original-root …`) so
   stale manifests (`1df0c144`), 318-extra staging, host-path ELFs (`be81fbd2`),
   `extra_file_count=0` bugs, or a mismatched payload plan can never be sealed again.
   `--stage-dir` on the canonical a44 extracted payload now passes by construction
   (inventory prepared sha updated to `370f53cf…`).
3. **Merge the 4 integration-tree inputs** (`ui_nav_rules.json`,
   `p18_flow_bindings.json`, `ui_texture_index.json`, `boot_harness_scenarios.json`) to
   `main`/release branch; verifier reports them under
   `matched_in_source_tree_pending_main` when checking `main`.
4. **Independent PKG + gofile fresh-download + console:** peer helpers' independent
   re-extract of `c1d9a22a…` (or its successor) should confirm the same 421-file
   extracted tree; then PS4 hardware boot-to-title and (if decoder shipped) movie
   playback must be confirmed on console to close the user-reported crash.
5. **Fidelity follow-ups (non-blocking):** story missing run-script target
   `EVENT_060/CS_EVENT_060_00`; 2 unbaked font faces; `ui_texture_index` source pin;
   118 MB duplicate movie copies in payload. The shader manifest digest `8cfd506e` is
   now reproducible via `scripts/ps4/opengnm/validate_sb.py --target base` and is
   recomputed inside the verifier's `shaders_7_match_runtime_loads` check.
