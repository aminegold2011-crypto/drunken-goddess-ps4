# par08 — Helper report agent-29 (row P08-D: story cue/media links)

## Summary

Independent original-vs-port verification of **P08-D** ("Story cue/media links: verify story audio/video cue links match original cue tables (14-cue trace etc.); coordinate with par09/par10").

Pinned inputs:
- Candidate worktree: `2c594d427ecd8ce812937b0572227aa940326d69` (matches the p95/canonical candidate pin).
- Canonical PS4 PKG: sha256 `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`, 2,784,952,320 B (re-hashed from `D:\par02_a29\canonical_c1d9a22a.pkg`).
- Original Windows UE 5.8 shipping exe: sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, 151,393,064 B (`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`).

Deterministic verifier (run twice, byte-identical output):
`tools/parity/agent29/verify_p08d_cue_media_links.py` (85,744 B, sha256 `0296adf3b617e375c62bb3372164b72cbb3e4f0f9d155e7008878a1e7c94d963`) produced `reports/evidence/par08/agent29/verify_p08d_cue_media_links.json` (170,304 B, sha256 `25a5f09ea5e7b2949a42a238e5ccad91943099c0f3adddc1228f370bb9b220df`).

Verdicts from the evidence JSON:
- **PASS** — raw event-script extraction; raw→p20 cue-table recompute (exact); `story_bundle.json` media-link set (exact 184/184); 14-cue trace projection; audio asset links (67 cue targets → 66 wave assets, all pack slices hash-match); dispatch no-table exclusion; movie/staff/flipbook link resolution; boot logo/fam media; PKG movie files (85+85) and video manifest entries; PKG eboot static runtime strings; PKG-vs-candidate core shared inputs.
- **MISMATCH** — audio metadata consistency (4 SE `loop` flags differ between candidate `audio_cue_manifest.json`/`data/config/audio_cues.json` and PKG `assets/manifest.json` `meta.loop`); prepared movie manifest candidate vs PKG (policy `action` vs shipped `uniform720`; 19/85 output sha256 differ); committed p20 trace/golden vs freshly built host trace (stale: 732/99102 B `8b579471…` vs 733/99258 B `47417b66…`, fresh golden check fails 6 fields).
- **console-PENDING** — PS4 runtime playback. No PS4 hardware was available in this helper session.

Independent corroboration of original exe semantics: `tools/gameplay/verify_av_cues_exe.py` PASS (42/42 commands, 386 checks, 0 failed, 130 ctor fields, `matches_generator_source_exe=true`), `tools/rev/verify_av_cue_exe.py` `verified=True passed_checks=774/774 failed=0`, `tests/rev/test_av_cue_dossier.py` 16 tests OK, `tools/rev/build_av_cue_dossier.py --check` OK (147 functions, 23 commands, 1328 events, 755 assets, 107 vectors).

Note on timing: the board shows the owner closed `par08` at `2027-01-01T02:53:39Z` with the note "helpers a32/a41/a29 claimed, no helper reports landed at owner close". This report and branch `agent-29/help-par08` are delivered after that close; they should be consolidated into the par08 report/fix queue rather than discarded.

## Findings

### 1. Raw original event scripts (source of truth)
- 9 files under `analysis/gameplay/extracted/event_scripts/` contain 127 assets: 126 `CBS_ScriptAsset` scripts plus 1 non-script `BCS_EventScriptDataAsset` (`DA_EventScript_FamAnim_Drink_Strong`).
- Audio cue commands in raw scripts: `PlaySE` 116 + `PlayBGM` 38 = **154**. Top-level direct commands (the p20 cue-table rule): 82 PlaySE + 27 PlayBGM = **109**. Nested/branch-only commands (excluded by the p20 rule): 34 PlaySE + 11 PlayBGM = **45**.
- Raw media commands: `PlayMovie` 13, `PlayFullscreenMovie` 9, `PlaySkillMovie` 2, `PreloadMovie` 2, `StopMovie` 1, `PlayStaffRoll` 2, `PlayFullscreenFlipbook` 1 (plus non-cue audio commands StopSE 4, StopBGM 24, SetBGMVolume 59).
- Raw raw-asset structure confirmed: root asset list is not in `objects`, `oid` equals `export_index`, top-level order equals index in root `Commands`.

### 2. p20 AV cue table recompute — PASS (exact)
- Recomputing the table from raw scripts + candidate cue manifest produced **50 scripts / 109 entries** (27 PlayBGM, 82 PlaySE), scripts sha256 `ee5cf7d0a07d922bae88602ef88aa357a847849cb6c01eb6400dd9c892adb529`.
- This equals the committed `analysis/parity/p20_av_cue_table.json` (25,213 B, sha256 `5c38fa85d3e4673ab0ca9f325ae587b1425e187e7822a691fd504bc08efff052`): same scripts sha256, 0 diffs, 0 skipped/unresolved. `p20_build_av_cue_table.py --check` rc=0.
- Table entries with `loop:true`: **29** (26 BGM + 3 SE: `se/T_PRERENDER_PAINFUL` CS_EVENT_200_00 id28, `se/EVE_END09_SE_NOISE` CS_EVENT_END09_00 id20/id24). Raw `PlaySE` objects with `Loop=true` are 4 (those three plus nested `se/Footstep_Outside` CS_EVENT_END02_00 id47).
- Table source exe hash matches the original exe sha256 above.

### 3. `story_bundle.json` media links — PASS (exact)
- 126/126 script basenames present, no missing/extra assets.
- Extracted normalized link tuples `(script, export_index, class, prop, normalized_path)` from raw assets and from candidate `analysis/gameplay/story_bundle.json` (3,475,630 B, sha256 `07185bc0632f4bceee3849624b2385bfb8a5233f96ec7f51a8c7437f9c444e70`): both sides have **184** links, 0 only-in-raw, 0 only-in-bundle.
- Per-class counts identical: PlaySE 116, PlayBGM 38, PlayMovie 13, PlayFullscreenMovie 9, PlaySkillMovie 3 (Movie x2 + Script x1), PreloadMovie 2, PlayStaffRoll 2, PlayFullscreenFlipbook 1.

### 4. 14-cue trace projection — PASS; committed trace/golden — MISMATCH (stale)
- Committed `analysis/parity/p20_full_playthrough.trace.jsonl`: 732 lines, 99,102 B, sha256 `8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8`; fresh host run: 733 lines, 99,258 B, sha256 `47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58`.
- Fresh run 1 and run 2 are **byte-identical** (733 lines each, 99,258 B, sha256 `47417b66…`). `p20_trace_tool.py determinism` PASS; `validate` PASS; `run_parity.py validate` VALID (733 records, 12 screens).
- Projection from raw-recomputed table × 57 script dispatches across 17 distinct scripts: 5 table-covered scripts (`CS_Battle_Lose`, `CS_Battle_Win`, `CS_EVENT_000_00`, `CS_EVENT_010_00`, `CS_EVENT_020_00`) cover 14 table entries → expected 5 BGM plays + 9 one-shot SE = 14 audio records, matching actual trace audio records **exactly** (same tick/action/cue/channel/loop/volume).
- 12 other dispatched scripts have no table rows; all 12 have 0 raw direct top-level audio objects (nested audio exists only in `CS_Battle_FamRule_CutIn` 5, `CS_Battle_Start` 1, `CS_Battle_Lose` 3, `CS_Battle_Win` 5), proving the no-table exclusion is consistent.
- Committed and fresh traces have **identical audio (14) and video (2) records** (video: `T_PRERENDER_OP_EN` play tick 56, duration_ticks 2433, end tick 2489, loop false). The 14-cue trace evidence holds in both.
- Golden `analysis/parity/p20_trace_golden.json` (2,595 B, sha256 `48d7869389cc875c0ee6634ab586535c903063040b4636927e3c3acf165bee76`): `p20_trace_tool.py check-golden` PASS on committed trace (rc=0), **FAIL on fresh trace (rc=1, 6 fields)**: trace_sha256 `8b579471…`→`47417b66…`, bytes 99102→99258, records 732→733, event records 557→558, save_load GameData 5752 B `7a3a1ba2acc03c40b250a6670efb455377340b18541ae2462eab9732247961e7` → 4623 B `7d65aa3294a208b114342350c57565373368253fcd4cdf74525b248445e5d851`.
- Fresh trace differs from committed by +1 event: `level_runtime` at tick 2571 (`data.seq=10, state=Start`, detail `level=1 round=1 fam_alcohol_max=6 round_cost_base=10 hard=false`), plus session counter drift (`session_entries` 560 vs 559; `session_trace_hash` `be9a6e1aeb039f74` vs `f142f4eacaa64e57`; body records 731 vs 730). Settings (464 B `e57b3c0a…`) and SystemData (1869 B `d007c2b8…`) are unchanged. Therefore the committed trace/golden is **stale against candidate `2c594d42`** and must be regenerated/explained by the p20 owner.

### 5. Audio asset resolution and pack integrity — PASS
- Table has 67 distinct cue targets: 66 manifest assets + 1 SoundCue `SC_bgm210_Once` (mode once, variants `["bgm/bgm210"]`, category bgm) → **66 distinct wave assets**. Every wave asset exists in candidate `data/audio/audio_cue_manifest.json`, candidate `data/config/audio_cues.json`, PKG `data/audio/audio_catalog.json`, and PKG `assets/manifest.json`.
- All layers agree on counts: 890 assets (manifest/config/fragment/catalog/PKG audio manifest), 100 cues (manifest/config). PKG `data/audio/audio_cue_manifest.json` sha256 `2d0a4858…` equals candidate (`manifest_equals_pkg_manifest=true`; candidate input files: manifest 125,487 B `2d0a4858…`, config 416,091 B `ae35f9d0…`, fragment 509,104 B `aa328659…`, PKG catalog 532,255 B `847cc479…`, PKG assets manifest 1,131,680 B `e74af7a2…`).
- Catalog↔fragment 0 field mismatches (paths, sha256, raw_size, residency, priority, format, codec, meta); candidate config↔manifest 0 asset mismatches and 0 cue mismatches; PKG audio manifest↔catalog 0 field mismatches. Analysis `sound_cues` (5) all present in manifest cues.
- PKG audio packs (4): `packs/audio.dgpack` 5,059,540 B `cb812ca7…`; `packs/audio_bgm.dgpack` 566,989,288 B `c3efdc89…`; `packs/audio_se.dgpack` 59,436,256 B `c742602e…`; `packs/audio_voice.dgpack` 358,782,048 B `fa7deddf…` — all match PKG `assets/manifest.json` packs and file hashes.
- All **890/890** audio pack slices were read and hashed against catalog/manifest (size + sha256): **0 failures**, 988,820,236 bytes total. All 66 table wave assets are among them.

### 6. Audio metadata mismatch — MISMATCH (4 SE loop flags; 3 have raw evidence)
- PKG `assets/manifest.json` audio metadata differs from candidate `audio_catalog.json` (and candidate manifest/config) on exactly 4 SE assets, all only on `meta.loop` (catalog false vs PKG manifest true):
  - `se/EVE_END09_SE_NOISE` — raw `PlaySE Loop=true` at CS_EVENT_END09_00 id20/id24; in table (loop true).
  - `se/T_PRERENDER_PAINFUL` — raw `PlaySE Loop=true` at CS_EVENT_200_00 id28; in table (loop true).
  - `se/Footstep_Outside` — raw `PlaySE Loop=true` at CS_EVENT_END02_00 id47 (nested, not in table).
  - `se/TextType_SOUL` — no raw `PlaySE` command references it (appears only in Dialogue/AcceptDialogue/ChoiceDialogue objects); PKG manifest says `meta.loop=true`, catalog/config/manifest say false.
- So 3 of 4 PKG loop flags are corroborated by raw `Loop=true` properties while candidate layers say false; `se/TextType_SOUL` needs a decision from its original asset metadata. No table wave asset differs on sha256/size/path, so links PASS while metadata is MISMATCH.

### 7. Movie, staff-roll and flipbook link resolution — PASS
- 26 raw movie command links (13 PlayMovie, 9 PlayFullscreenMovie, 2 PlaySkillMovie, 2 PreloadMovie) all resolve: 11 direct movie assets + 15 via 11 `DA_ComicMovie_*` → `FamAnimationData.MediaSource.asset` chains. 0 unresolved; 19 distinct linked videos; 0 missing inventory referrer entries.
- `PlayFullscreenFlipbook` PF_TRICKEFFECT_CONFUSE_A (CS_Trick_MadnessBell_Reaction id5) is not a video asset (not in 85-movie inventory); `StopMovie` 1; `PlaySkillMovie` Script target `CS_Trick_PukeyKiss` exists in raw scripts.
- All 11 comic movie assets map into `video_inventory.json`; `PlayStaffRoll` 2 commands resolve to `DA_StaffRoll_END020` (CS_EVENT_END02_00 id52 → DT_StaffRoll_Ending) and `DA_StaffRoll_Ending` (CS_EVENT_END10_00 id33 → DT_StaffRoll_Ending); staff-roll assets (3) contain no movie/video link (UI table-only).
- Video inventory: 85 movies (summary from `analysis/video/video_inventory.json`). All raw movie referrers present in inventory.
- Boot media (`data/config/boot_config.json`, identical in PKG): EN/JP/SC `Logo/T_PRERENDER_OP_{EN,JP,SC}.mp4`, inputs/config/inventory hashes and bytes match; default language `en`→`EN`; `ceil(40.541667*60)=2433` ticks matches trace video records; fam clip `Fam/T_FAM_STANDBY_A_TYPEC_07.mp4` matches inventory/manifest/PKG file.

### 8. Prepared movie manifests candidate vs PKG — MISMATCH
- Candidate `analysis/video/prepared_movies_manifest.json`: 165,744 B, sha256 `1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab`, policy `action` (copy 18, remux_faststart 1, transcode 66), generated 2026-12-29T10:55:40Z, output_bytes 376,766,973, resolutions 1280x720 x66 / 1320x600 x1 / 1920x1080 x18, profiles High@L4.0 66, High@L4.2 17, Main@L3.1 1, Main@L4.2 1, pack digest `0ad3fad8a731d331870ed1767a65951b3fc2c88a9c6440ac1854c9df4f1b918d` (recomputed matches).
- Shipped PKG `movies/prepared_movies_manifest.json` (also identical in `analysis/video/prepared_movies_manifest.json` and `assets/prepared_movies_manifest.json`): 292,017 B, sha256 `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`, policy `uniform720` (85 transcode, all 1280x720 High@L4.0), generated 2026-12-31T23:57:58Z, output_bytes 118,386,369, pack digest `a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa` (recomputed matches).
- Mapping fields 85/85 identical, inputs 85/85 identical (input_bytes 484,012,981), **output sha256 equal 66/85, differ 19/85**; 15 of 19 distinct linked story videos differ (`T_EVENT_010_090`, `T_FAM_RULE_CUTIN`, `T_PRERENDER_CORRIDO`, `T_PRERENDER_CRIME`, `T_PRERENDER_PAINFUL`, `T_PRERENDER_PUKEY`, `T_PRERENDER_PUKEY_CORRIDO`, `T_PRERENDER_PUNISHMENT`, `T_PRERENDER_TITLE`, `T_PRERENDER_TOILET_STAIRS`, `T_PRERENDER_TOILET_STAIRS_DEATH`, `T_SPECIALART_000/010/020/030`; plus OP_EN/JP/SC and DOOR_OPEN among the 19). Example `T_PRERENDER_OP_EN.mp4`: candidate copy 83,715,183 B sha `3fa30081…` vs PKG transcode 20,567,661 B sha `6badd1ba…` (1280x720).
- PKG shipped outputs are internally consistent: 85/85 `movies/movie_XX.mp4` and 85/85 `assets/video/movie_XX.mp4` hash-match the PKG manifest, and 85/85 PKG `assets/manifest.json` video entries match sha/size/meta (width/height/fps/duration_ms/has_audio/codecs).
- Conclusion: candidate analysis manifest is stale relative to shipped PKG and should be regenerated under `uniform720` (or marked as old policy); any parity check comparing candidate manifest output hashes to the PKG will see 19 mismatches.

### 9. PKG vs candidate shared inputs, static eboot, missing recovery artifact
- Equal files (sha256): `data/audio/audio_cue_manifest.json` `2d0a4858…`, `data/audio/audio_catalog.json` `847cc479…`, `data/config/audio_cues.json` `ae35f9d0…`, `data/config/boot_config.json`, `analysis/gameplay/story_bundle.json` `07185bc0…`, `analysis/video/video_inventory.json`, `data/gameplay/r03_bundle.json`.
- Differing gameplay files are provenance-only: `script_metadata.json` (`d61284d3…` vs `95829a6a…`), `audio_metadata.json` (`3a7a1f46…` vs `c2f3c9e6…`), `fam_animations.json` (`36dde134…` vs `ac551a13…`) differ only in `/source/censusSha256` and `/source/extractedIndexSha256`; `index.json` (`ce1c8587…` vs `7599992a…`) differs in source census/extractedIndex and dataset sha256 entries (24 of 25 datasets).
- PKG `eboot.bin` (6,904,240 B, sha256 `38ff5b9e…`): static strings contain `/app0/movies/prepared_movies_manifest.json`, `/app0/assets/prepared_movies_manifest.json`, `/app0/prepared_movies_manifest.json`, `/analysis/video/prepared_movies_manifest.json`, `data/audio/audio_cue_manifest.json`, `dgps4.audio_cue_manifest/v1`, `analysis/gameplay/story_bundle.json`, `BCS_ChobiCommand_PlaySE`, `PlayBGM`, `PlayFullscreenMovie`, `PlayMovie`, `PlayStaffRoll`; absent: `p20_av_cue_table`, `audio_catalog`, `script_metadata`, `movies/movie_`, `assets/video`, `audio_bgm.dgpack`. This is static evidence only and does **not** prove runtime playback (PS4 console-PENDING).
- `analysis/gameplay/av_cues_recovered.json` is absent in both candidate and PKG; `tools/gameplay/recover_av_cues.py --check` exits 1 `MISSING …av_cues_recovered.json`. `build_av_cue_dossier.py --check` passes using committed `analysis/rev` artifacts (functions JSON 4,610,601 B sha `0d83ccd0…`; doc 1,380,734 B sha `9db82c31…`).

## Changes

Added on branch `agent-29/help-par08` (new files only; no candidate/original files modified, no original binaries/media committed):
- `tools/parity/agent29/verify_p08d_cue_media_links.py` — deterministic verifier (raw extraction → table recompute → story bundle compare → trace projection/golden → audio asset/pack slice verification → movie/staff/boot resolution → prepared manifest comparison → PKG file/eboot checks → exe verifier ingestion).
- `reports/evidence/par08/agent29/verify_p08d_cue_media_links.json` — full machine-readable evidence (verdicts, counts, mismatch lists, hashes).
- `reports/evidence/par08/agent29/validator_commands.json` and `.txt` — exact candidate validator commands, rcs and outputs.
- `reports/evidence/par08/agent29/verify_av_cues_exe.json` — original-exe verifier output.
- `reports/helpers/par08-agent-29.md` — this report.

## Verification

Exact commands (candidate commands run with cwd `C:\dgps4-a29\work\cand_2c594d42`; pinned checkout `2c594d427ecd8ce812937b0572227aa940326d69`):
- `python tools/gameplay/verify_av_cues_exe.py --exe C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe --json C:\dgps4-a29\work\verify_av_cues_exe_2c594d42_rerun.json --quiet` → rc 0; JSON `passed=true`, 42/42 commands, 386 checks, 0 failed, 130 ctor fields.
- `python tools/rev/verify_av_cue_exe.py --exe <same exe> --out C:\dgps4-a29\work\verify_av_cue_exe_2c594d42.json` → rc 0, `verified=True passed_checks=774/774 failed=0`.
- `python tests/rev/test_av_cue_dossier.py` → rc 0, 16 tests OK.
- `python tools/rev/build_av_cue_dossier.py --check` → rc 0, 147 functions / 23 commands / 1328 events / 755 assets / 107 vectors.
- `python tools/parity/p20_build_av_cue_table.py --check` → rc 0 `OK …p20_av_cue_table.json sha256=5c38fa85… bytes=25213`.
- `python tools/parity/p20_trace_tool.py validate --trace analysis/parity/p20_full_playthrough.trace.jsonl` → PASS 732 records sha `8b579471…`.
- `python tools/parity/p20_trace_tool.py validate --trace C:\dgps4-a29\work\run1\trace.jsonl` → PASS 733 records sha `47417b66…`.
- `python tools/parity/p20_trace_tool.py check-golden --trace analysis/parity/p20_full_playthrough.trace.jsonl --golden analysis/parity/p20_trace_golden.json` → PASS rc 0.
- `python tools/parity/p20_trace_tool.py check-golden --trace C:\dgps4-a29\work\run1\trace.jsonl --golden analysis/parity/p20_trace_golden.json` → FAIL rc 1 (6 mismatched fields listed above).
- `python tools/parity/p20_trace_tool.py determinism --trace C:\dgps4-a29\work\run1\trace.jsonl --trace C:\dgps4-a29\work\run2\trace.jsonl` → PASS `runs=2 identical=true sha256=47417b66…`.
- `python tools/parity/run_parity.py validate --trace C:\dgps4-a29\work\run1\trace.jsonl` → VALID 733 records, 12 screens, sha `47417b66…`.
- `python tools/gameplay/recover_av_cues.py --check` → rc 1 `MISSING …analysis\gameplay\av_cues_recovered.json`.

Host trace binary: freshly built `C:\dgps4-a29\work\build_2c594d42\bin\dg_playthrough.exe` from candidate `2c594d42` (g++ 14.2.0, CMake 3.31.6, Ninja Release); run1/run2 traces generated separately and byte-identical (sha `47417b66…`).

Main verifier command (run from `C:\dgps4-a29\repo`; rerun to `C:\dgps4-a29\work\verify_p08d_rerun.json` yielded identical sha256):
```
python tools/parity/agent29/verify_p08d_cue_media_links.py
  --candidate C:\dgps4-a29\work\cand_2c594d42
  --pkg-root D:\par02_a29\extract_c1d9a22a\uroot
  --trace-fresh C:\dgps4-a29\work\run1\trace.jsonl
  --trace-fresh-2 C:\dgps4-a29\work\run2\trace.jsonl
  --candidate-commit 2c594d427ecd8ce812937b0572227aa940326d69
  --exe C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe
  --verify-json C:\dgps4-a29\work\verify_av_cues_exe_2c594d42.json
  --out reports\evidence\par08\agent29\verify_p08d_cue_media_links.json
```
Output: `WROTE … bytes=170304 sha256=25a5f09e…; overall=MISMATCH; mismatch_keys=['audio_metadata_consistency','prepared_movie_manifest_candidate_vs_pkg','committed_trace_golden_vs_fresh']`.

Limitations: no PS4 console/hardware, so runtime playback is `console-PENDING`. No ffmpeg/ffprobe was on PATH, so movie metadata was verified from existing committed inventory/manifests and actual PKG file byte hashes rather than new decode probes. The branch checkout was clean; `__pycache__` is ignored and was not committed.

## Handoff / Next steps

1. **p20 owner (stale trace/golden):** regenerate `analysis/parity/p20_full_playthrough.trace.jsonl` and `analysis/parity/p20_trace_golden.json` from the current candidate build (fresh deterministic 733-record trace sha `47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58`, GameData 4623 B sha `7d65aa32…`), or document why committed 732-record/GameData-5752 trace is authoritative; update the golden so `check-golden` passes fresh traces.
2. **Audio owner (4 SE loop flags):** decide canonical `loop` for `se/EVE_END09_SE_NOISE`, `se/T_PRERENDER_PAINFUL`, `se/Footstep_Outside` (all raw `PlaySE Loop=true`) and `se/TextType_SOUL`; make candidate `audio_cue_manifest.json`/`audio_catalog.json`/`audio_cues.json` and PKG `assets/manifest.json`/pack manifest agree. If PKG loop=true is intended, add matching flags to candidate audio assets and rebuild pack manifest.
3. **Video owner (prepared manifest drift):** regenerate candidate `analysis/video/prepared_movies_manifest.json` with the shipped `uniform720` outputs (85 videos, output_bytes 118,386,369, digest `a670e088…`) or clearly mark the old `action` manifest as superseded; do not use it for PKG output comparison. Also verify the 15 linked story videos (OP logos, comics, cut-in) visually on PS4 once runtime playback is wired.
4. **Recovery pipeline:** run `tools/gameplay/recover_av_cues.py` (without `--check`) to materialize `analysis/gameplay/av_cues_recovered.json` or record that it is intentionally build-only; `build_av_cue_dossier.py` already verifies from committed analysis artifacts.
5. **PS4 runtime:** static eboot strings and PKG manifests do not prove playback; verify play/stop of audio cues and movie files (including boot OP 2433 ticks and comic chains) on PS4 hardware, then close `ps4_runtime_playback` with console evidence.
6. **Consolidation:** owner closed `par08` at `02:53:39Z` before this helper report landed; merge these P08-D findings into `reports/tasks/par08.md` or the fix queue, tagging the three MISMATCH items and the console-PENDING gap.
