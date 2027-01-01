# par08 — Original-vs-port parity: story, text, localization, endings, credits & gallery

## Summary

Owner: agent-26 (branch `agent-26/par08`, based on `origin/main` @ `eb38eb2d`; this task is
report-only — no candidate production files were changed). Verification date: 2027-01-01 (UTC).

Pinned candidate and artifacts (all evidence below is against these pins):

- Candidate source: `origin/agent-2/p95` @ `2c594d427ecd8ce812937b0572227aa940326d69`
  (detached worktree `C:\dgps4-a26\work\par08-cand`).
- Canonical PKG: `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`, 2,784,952,320 B,
  sha256 `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`,
  md5 `2ff15c6578807a96f54cb398f18ca41a`; embedded ELF `a1b86d9f...`, eboot `38ff5b9e...`;
  extracted uroot at `C:\dgps4-a26\work\p93_agent26\pkgpull\uroot\uroot` (422 files).
- Original game: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
  151,393,064 B, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.

Evidence scope: **host/static only**. There is no PS4 console capture for any par08 row. The p95
verdict remains truthful `BLOCKED / NOT RELEASE_READY` (0/12 console gates PASS, canonical ELF
`a1b86d9f` has OpenH264 OFF, movie playback unwired in runtime; p93/p95 branch-only artifacts are
not in this parity base). Every PASS below means "original-vs-port data/host parity", not console
release acceptance.

Row verdicts:

| Row | Verdict | One-line basis |
| --- | --- | --- |
| P08-A Event-script runtime | **PASS (host/static)** with stale manifest-hash **MISMATCH** | Original 126 scripts / 6,421 raw objects == decoded 126 / 6,547 exports / 6,541 properties == bundle; harness trace byte-identical; `compile_story.py --check` rc=1 only on stale `source.command_schema_sha256` (`553d6405` vs current `d53eb1ef`). |
| P08-B Text/localization | **PASS (locale data)** + **MISMATCH** (`gameplay/text.json` System casing) | 17 tables / 1,447 keys / 15 languages / 21,705 values / 863,185 chars / 3,023 glyph codepoints 0 mismatches in `localization.json`; `gameplay/text.json` has 99 missing values for 33 System keys × `zh-Hans`/`zh-Hant`/`pt-BR` because its System table stores lowercase language keys. Same defect is inside the canonical PKG `gameplay/text` entry. |
| P08-C Endings/credits/gallery | **Data PASS; runtime flow MISMATCH/BLOCKED** | StaffRoll assets/tables and ending command data match original exactly; `PlayStaffRoll` has 0 runtime effect handler and `staffRolls`/`staffRollTables` are never read by `src/`; ending trigger T29 is unobserved; no original ending/credits captures exist. Gallery/collection do not exist in the original. |
| P08-D Story audio/video cue links | **Inventory/cue PASS (94/95 exact sets)** + minor **MISMATCH** + **BLOCKED** runtime media/console | 890/890 waves, 5/5 SoundCues, 11/11 controls, 95/95 EventScript cues; 94/95 exact ref sets; `CS_Trick_PukeyKiss` drops 4 medium-strength name-ref voice waves due to name collision policy; 14-cue trace (11 distinct audio + 2 video) validated; 85 movies present/verified; movie playback unwired and canonical ELF OpenH264 OFF; candidate `prepared_movies_manifest.json` is stale (`1df0c144`) vs PKG uniform720 (`370f53cf`). |
| P08-E Story asset presence | **PASS** with stale artifacts flagged | Candidate `analysis/bundle_v2/manifest.json` sha `e74af7a2` is byte-identical to PKG uroot `assets/manifest.json` (2,681 entries, 10 packs); all original story runtime assets present (126 scripts, 37 event textures, 6 flipbooks, 3 Fam anims, 3 StaffRoll + 2 tables, 14 event movie sources -> 85/85 verified movies); stale story schema hash and stale candidate prepared-movie manifest flagged. |

## Findings

### P08-A — Event-script runtime (original scripts/decoded/bundle/trace)

Inputs in candidate tree (`work\par08-cand`):
- `analysis/gameplay/event_scripts.json` 4,889,228 B sha256 `8ddfa40b39a76dd3b8d1e843cb7d64b1ec053c4fae9b189fd402b48ad3fbe69c`
  (217 assets: 126 `event_script`, 37 Texture2D, 13 BlueprintGeneratedClass, 14 FileMediaSource,
  6 PaperFlipbook, 3 BCS_FamAnimationDataAsset, 3 BCS_StaffRollDataAsset, 3 MaterialInstanceConstant,
  2 DataTable, 2 Material, 2 World, 1 CurveVector, 1 WidgetBlueprintGeneratedClass,
  1 BCS_EventScriptDataAsset, 1 LocalizeTextData, 1 MediaPlayer, 1 MediaTexture).
- `analysis/gameplay/event_scripts_decoded.json` 3,447,156 B sha256 `4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c`:
  126 assets, 6,547 exports decoded / 0 failed, 6,541 properties decoded, 6,547 trailing-4-zero-byte
  checks OK (26,188 trailing bytes stripped), errors 0, verification `{checked_exports: 6547,
  checked_properties: 6541, mismatch_count: 0}`; `source_inventory_sha256` = current inventory hash.
- `analysis/gameplay/event_command_schema.json` 689,679 B sha256 `d53eb1efd5288e851e36fd23f90c570bae8dbea51630879dee8689a80b257ed2`.
- `analysis/gameplay/story_bundle.json` 3,475,630 B sha256 `07185bc0632f4bceee3849624b2385bfb8a5233f96ec7f51a8c7437f9c444e70`;
  `story_index.json` 262,850 B sha256 `b587603b503f92cd66dabf75470ac3494784f61a11828e56a2deffaf665be7f8`;
  `story_fragment.json` 629 B sha256 `fff14f14cae0b33b1b7161e15e5513f711909276b171a288a414fa7bb0afd3ce`.

Original raw JSON vs decoded vs bundle (`python work\par08_agent26\parity_a.py`, rc=0,
`work\par08_agent26\parity_a.out`):
- 9 raw extracted files `analysis/gameplay/extracted/event_scripts/*.json` contain 217 assets total
  and 126 `CBS_ScriptAsset` scripts; per-script raw object counts/names match decoded non-root
  exports exactly (0 scripts differ; 6,421 raw objects == 6,421 non-root decoded exports).
- Asset path sets equal raw == decoded == bundle (126 each).
- decoded vs bundle: 6,547 exports and 6,541 property lists compared — 0 export missing, 0 field/order
  mismatch, 0 property-list mismatch, root index and execution-order index equal for every script.
- 214 decoded non-root export classes vs bundle `command_classes` (173) + `condition_classes` (41):
  0 unknown classes; bundle per-command `export_count` matches decoded counts 0 mismatches.
- One raw object class is outside the 126 scripts: `BP_EventScriptCommand_Camera_PlayOffsetAnimation_C`
  (1 object, export 1) lives in related asset `DA_EventScript_FamAnim_Drink_Strong`
  (`extracted/event_scripts/scripts_assets.json`), which is not a `CBS_ScriptAsset`. This explains the
  raw 215 class count vs decoded 214 script-export classes; it is not a missing story-bundle command.

Story bundle counts (unchanged in regenerated bundle): scripts 126, nodes 6,547, commands 6,054,
conditions 367, roots 126, entry_nodes 3,057, properties 6,541, command_classes 173 (41 specialized,
37 typed_event, 4 silent, 132 generic; 741 generic exports), references 6,421, run_script_targets
153 (152 resolved, 1 missing), localization_refs 1,108 / keys 774 / tables 9 / 1,107 checked.

Stale hash **MISMATCH**:
- Committed `story_bundle.json`, `story_index.json` and `event_scripts_decoded.json` record
  `source.command_schema_sha256` / `source_schema_sha256` = `553d6405eecd18e046774656d1680e8a3a84c010d318a034d9f13e8ebfdab7ad`,
  but the current schema file on the pinned tree is `d53eb1ef...` (reformatted after `f8c9ecb5`).
- `python tools\assets\compile_story.py --check` fails rc=1 on that single hash. Regenerating into
  `work\par08_agent26\story_regen\` returns rc=0 (`summary.json`): new bundle sha256
  `1292aaaacbbabaf3e603d487d46e1733ceef5126f79f1679a396d8a8879f8257`, index
  `b90cff5c3375bf5ba866f3840e73c236c0176d93fbc6d0fade897971c6e59d4a`, fragment unchanged
  `fff14f14...`; recursive semantic diff committed vs regenerated is exactly one path:
  `/source/command_schema_sha256` (`553d6405...` -> `d53eb1ef...`). All counts identical.
- Fix: regenerate bundle/index/decoded metadata (or accept current schema hash) and repack;
  not a script-content change.

Trace / runtime conformance (host):
- `work\build-p95\bin\dg_story_bundle_cli.exe` on the pinned bundle rc=0: `ok=true`,
  `error_count=0`, `index_checked=true`, `index_sha256=b587603b...`, forward and reverse VM both
  `scripts=126 finished=126 faulted=0 commands=4784 events=3200 diagnostics=30`,
  `trace_hash=deec35e17870388f`, `order_independent=true`
  (`work\par08_agent26\story_bundle_cli_cand.out`).
- `dg_eventscript_harness.exe` trace `work\par08_agent26\eventscript_trace_cand.jsonl` rc=0:
  scripts 126 finished 126 faulted 0 events 3,235 diagnostics 30 commands 4,835
  records_sha256 `c2fa2917...`, suite_trace_hash `e696e05817b276ce`; file 1,740,985 B sha256
  `5654312c...`, byte-identical to `work\build-p95\tests\event_runtime\eventscript_trace.jsonl`.
- Ending-related coverage in the harness trace: 9 `EVENT_END*` scripts (`CS_EVENT_END02_00`,
  `EVENT_END03_00`, `EVENT_END05_00`, `EVENT_END06_00`, `EVENT_END07_00`, `EVENT_END07_01`,
  `EVENT_END08_00`, `EVENT_END09_00`, `EVENT_END10_00`) and 14 scripts emitting
  `achieve_ending`/`show_ending`/`hide_ending`/`play_staff_roll` all finished (0 faulted).
- Tests: C++ `dg_story_tests` 19/19, `dg_event_runtime_tests` 91/91, `dg_event_bcs_state_tests` 6/6
  (all rc=0); Python `tests.gameplay.test_eventscript_vm_recovered` 15 OK,
  `test_eventscript_recovered_conformance` 12 OK, `test_eventscript_handler_contract` 16 OK.
  Caveat: these C++ exes were built from `a900566a`; `git diff --stat a900566a..2c594d42 -- src/story
  src/event_runtime src/gameplay/native_script_effects.* tests/event_runtime tests/story` is empty,
  so the binaries are source-equivalent for this row.
- Original recordings/traces: none exist for event scripts; comparison is against original UE
  assets/decoded payloads plus the deterministic host VM trace.

### P08-B — Text/localization, encoding, special chars, widths

Original extracts (`analysis/gameplay/extracted/text/`, 17 `DA_LocalizeTextData_*` tables): 1,447
unique keys (original index order `BarTalk, Bar_Femme, Bar_Souls, Battle, DEMO, Drink, EndingCall,
Event, FamRule, Help, Item, Past, SoulsSkill, System, Trick, Trophy, UI`), 15 languages, 21,705
values, 863,185 chars, 3,023 unique glyph codepoints, 105 namespaces, 0 empty values, newline
occurrences 7,078 (6,219 values), only control char `\n`, NFC all true, special chars present
(’ 95, “ 641, ” 628, … 1,814, — 242), `{0}` placeholder keys 3 / values 45 (`SYS_05BTN_MNU_051`,
`SYS_05BTN_TURN_000`, `SYS_05BTN_TURN_010`).

Ported runtime tables:
- `data/localization/localization.json` 1,489,004 B sha256
  `ce6fbc26cec84b8ef32354f1510d23ee1ea0721ac9ffd322e95cd1050abfd854`: 1,447 entries, 0 missing keys,
  0 extra keys, 0 value mismatches, 0 namespace mismatches vs `key_index`, 0 duplicate keys,
  fallback map valid (`es-419 -> es -> en`, all others -> `en`, default `en`).
- `data/localization/index.json` 24,281 B sha256
  `476c8019b6c2a829aa356bd92c0f67384065e02f8995a79a1e72c1f01765a3eb`; index totals match
  (keys 1447, languages 15, values 21705, chars 863185, unique_glyph_codepoints 3023,
  newline_occurrences 7078, namespaces 105). Runtime artifact self-hash equals `ce6fbc26...`.
- `python tools\assets\compile_localization.py --check` rc=0 (`localization.json` ok,
  `index.json` ok, `analysis/localization/localization_fragment.json` 824 B sha
  `d3033aea9229afa099de061bb2b2b1c436ea31932cfea84276792ed5011b3a63`).
- `python tools\text\verify_localization_extracts.py` rc=0: 10 artifacts verified, 21,705 records,
  1,447 keys, 15 languages, 863,185 chars, 3,023 glyph codepoints; 48 fonts / 302,905 cmap
  codepoints; 49 locres files / 863,621 entries; 21 references verified (original source hashes
  skipped without `--original-root`).
- `e07` runtime table `localization_dgloc.json`: 1,447 keys, 0 missing, 21,705 values checked, 0
  mismatches.

**MISMATCH — `data/gameplay/text.json` System table language keys** (candidate loose file
1,500,726 B sha256 `fdbfbb21c193...`; canonical PKG `gameplay/text` entry raw sha256
`10ef0467...`):
- `text.json` has 17 tables identical to original counts (`Event` 200 entries, `EndingCall` 26,
  `System` 33, etc.), but its `DA_LocalizeTextData_System` table stores language keys `pt-br`,
  `zh-hans`, `zh-hant` whereas the original raw System table stores canonical `pt-BR`, `zh-Hans`,
  `zh-Hant` (the other 16 original raw tables use lowercase tags and match).
- Strict original-vs-`text.json` comparison: 33 System keys mismatch (`VALUE_DIFF`) and 99
  `(key, lang)` lookups are `None` (`33 × {zh-Hans, zh-Hant, pt-BR}`); e.g. `SYS_STARTUP_000`
  `zh-Hans` original `契约已成。`, port `None`; `zh-Hant` `契約成立。`, `pt-BR` `Contrato firmado.`
  Case-normalizing language tags gives 0 diffs.
- This is a packaging-builder defect, not an original-data variation: candidate `text.json` tables
  equal uroot `data/gameplay/text.json` tables (`data.languages`, `data.tables` equal); uroot
  differs only in `/source/censusSha256` and `/source/extractedIndexSha256`. The canonical PKG
  carries the same 99 missing-value defect. Runtime `localization.json` (canonical tags) is verified
  0 mismatches, so the exposure is limited to consumers of `gameplay/text.json` System strings.
- Fix: preserve original per-table language tag casing in the `text.json` builder (or key System
  by canonical tags) and regenerate `data/gameplay/text.json` + `text` pack entry + PKG.

Fonts/glyphs/width checks: `loc_ui_audit.exe` (run from candidate root, output
`work\par08_agent26\loc_ui_audit.out`) rc=0, `summary.all_ok=true`, 9/9 checks true, 0 failed;
dataset 1,447 keys / 15 languages / 21,705 values / 863,185 chars / 3 placeholder keys (45 values) /
17 font faces (15 baked, 2 unbaked `noto_emoji`, `noto_serif_tibetan` with reason
`no_required_codepoints`) / 47 atlas pages / 92,157 atlas glyph records / 75 stack plans / 120
sample rows; glyph coverage `keys_main=21705, keys_heading=21705, codepoints=863185,
direct=1712214, replacement=0, missing_box=0, failure=0, keys_with_missing=0, fallback_lookups=0,
all_ok=true`. The three `"ok":false` records in the audit output are intentional negative
diagnostics (`__R22_MISSING_KEY__`, unsupported locale `xx-YY`, placeholder format-error probe) and
all counts (`format_failures=0`, `mismatches=0`, `syntax_errors=0`) confirm no real failures.
- Tests: `python -m unittest tests.text.test_loc_compile tests.text.test_loc_import` 42 OK;
  `tests.assets.test_compile_localization` 10 OK; `tests.gameplay.test_p15_agent34_ending_closure`
  40 OK; `tests.ui.test_p18_agent17_font_text_parity` 16 OK (3 skipped); `test_text.exe` 2,106 checks
  0 failures rc=0; `test_loc_ui.exe` 8,456 checks 0 failures rc=0.

### P08-C — Endings, credits, gallery flows

Data parity (PASS):
- `data/gameplay/ui_metadata.json` (candidate loose sha `771fc0a2...`; PKG pack raw sha `e6cafada...`;
  differ only `/source/censusSha256` and `/source/extractedIndexSha256`):
  `staffRollTables` 2 tables — `DT_StaffRoll` 1,181 rows / 1,181 compiled, `DT_StaffRoll_Ending`
  183 rows / 183 compiled, 0 row mismatches (rows, Left, Center, Right all equal).
- `staffRolls` 3 assets — `DA_StaffRoll`, `DA_StaffRoll_END020`, `DA_StaffRoll_Ending` — 19 entries
  each, 0 entry mismatches, 5 centerOverrides each, rowsTable/style/scalars equal (allowSkip True on
  `DA_StaffRoll` and unset on the two Ending assets; blankRowHeight 32, lineSpacing 10, scrollSpeed
  245; holdSeconds 3 and maxConsecutiveBlankRows 30 on END020/Ending; font `Font_Main`; headingStyle
  fontSize 44, nameStyle fontSize 32). Candidate == uroot for `staffRolls` and `staffRollTables`.
- Original decoded ending/staff exports: `AchieveEnding` 11, `HideEnding` 11, `ShowEnding` 11,
  `PlayStaffRoll` 2; `src/gameplay/native_script_effects_data.inc` has `AchieveEnding` 11,
  `HideEnding` 11, `ShowEnding` 11, **`PlayStaffRoll` 0**; `dg_native_script_effects_tests.exe`
  17/17 pass rc=0.
- `asset_census.json` (883 paths) documents no gallery/collection/credits assets in the original:
  path/string hits Gallery 0, Collection 0, Credits 0, `T_ENDING` 0; `StaffRoll` 11 paths (58
  mentions incl. 3 DA + 2 DT), `Ending` 6 paths (15 mentions incl. `DA_LocalizeTextData_EndingCall`).

Runtime flow (MISMATCH/BLOCKED):
- `PlayStaffRoll` has no runtime consumer: it appears only in generic tables
  (`src/story/src/command_table.cpp` kind `play_staff_roll`, `src/story/src/recovered_vm_table.inc`,
  `src/event_runtime/src/event_category_table.inc`). `grep` across `src/` finds no `PlayStaffRoll`
  effect handler and no `staffRollTables`/`staffRolls`/`DT_StaffRoll` reader — the recovered staff
  roll data is present in `ui_metadata` but never played.
- PKG `data/ui/layouts` (`dgps4.ui_runtime_bundle/1`, raw 3,329,236 B sha `8b4fbe71...`): 17
  screens, 101 packages, 381 asset_ref entries; `ending` screen group = [`WB_Ending`,
  `WB_Ending_Kari`] (18 widgets, 4 asset_refs, 5 texts), `comic` = [`WB_ComicEvent`] (20 widgets,
  3 animations), `title` group includes `WB_Credits`. Per-layout analysis files are sha-identical
  candidate vs uroot: `WB_Ending.json` 19,294 B, `WB_Ending_Kari.json` 11,724 B, `WB_Credits.json`
  35,485 B, `WB_ComicEvent.json` 50,928 B.
- `src/ui/screens/ui_bindings.cpp` binds screen `ending` -> layout `WB_Ending` (evidence: 12 widgets,
  0 focusables, 0 dynamic bindings; literals `PERDITION`, `BAD END`), `ending_kari` -> `WB_Ending_Kari`
  (6 widgets), `credits` -> `WB_Credits` heading/label; `src/ui/screens/screen_manager.cpp`
  implements the `credits` scroll counter (`credits_scroll`), `ending_requested`/
  `ending_kari_requested`/`ending_finished` (`replace_root("title")`)/`ending_kari_finished`
  (`game_over`, evidence T28), and the `comic` state. None of these read `staffRolls` /
  `staffRollTables` or drive DT_StaffRoll row scrolling / staff-roll playback.
- `src/gameplay/main_game_session.cpp` marks ending trigger T29 as
  `BlockedReclassified` ("B-T29-BLUEPRINT-ENDING-TRIGGER... blueprint trigger unobserved");
  `MainGameSession::enter_ending` exists only as a test/host hook with trace message "T29
  blocked_reclassified". `WB_Ending_Kari` transitions to `game_over`, `ending` -> `title`.
- Original captures: `analysis/parity/p20_original_goldens.json` contains no ending/credits/staff/
  gallery capture (0 credits/staff/gallery hits; p20 `p20_trace_golden.json` covered screens:
  boot, title, menu, bar_round, search, result, pause, settings, save, load). p20 732-record trace
  has no ending/credits/staff route. Therefore visual parity of ending/credits/staff-roll flows is
  **BLOCKED** (no original reference capture), and the recovered runtime is **MISMATCH** because
  PlayStaffRoll playback is unimplemented.
- Gallery/collection: absent from original (census 0 paths; uroot manifest 0 paths matching
  gallery/collection/staff/credit; `data/ui/layouts` mentions gallery 0/collection 0), so there is
  no original gallery screen to reproduce; this part is **N/A consistent**, not a stub.

### P08-D — Story audio/video cue links

Audio inventory parity (PASS; `work\par08_agent26\parity_d.py`, `parity_d2.py`, `parity_d3.py`):
- Original `analysis/audio/audio_cues.json` 1,830,326 B sha256
  `33fe93edb902ff91a24e10769ab98b7c3647f544fbba6da206bdd681e9e226aa`: 906 assets =
  890 sound waves (bgm 31, me 6, se 144, voice 709) + 5 SoundCues + 11 controls (4 sound_class,
  1 sound_mix, 1 attenuation, 5 voice_effect_preset).
- `data/audio/audio_cue_manifest.json` sha `2d0a4858e23551807c5533aa64a36a3396aaf4e8909f71bda5042e98bafc4fa3`:
  890 wave ids, 0 missing/extra/category/family diffs; 5 SC cues keys match with refs 1,1,9,9,4;
  11 controls keys and kinds match; summary `b12_assets 906, waves 890, sound_cues 5, controls 11,
  cs_cues 95, sc_cues 5, cs_distinct_direct_assets 768, cs_distinct_effective_assets 777,
  unmapped_waves 100, mapped_assets 790, unreferenced_assets 14, coverage_percent 88.76` matches
  original counts/unreferenced.
- `data/audio/audio_catalog.json` sha `847cc479...`: 890 ids == manifest, 0 category mismatches,
  raw_bytes_total 988,820,236 (ondemand 369,301,386, stream 619,518,850; 817 ondemand / 73 stream /
  33 loop assets).
- `data/config/audio_cues.json` sha `ae35f9d0...`: assets 890, controls 11, cues 100; 0 ref/category
  diffs vs manifest; source_summary == manifest summary; all three files identical to PKG uroot
  loose copies.
- Original EventScript references: 95 packages (set-equal to 95 manifest CS cues); 152 `path_ref`
  edges (146 waves + 6 SoundCues), 5 `alias_path_ref` (4 scripts), 718 `name_ref`; manifest
  resolution stats `cs_path_refs 152 -> 146 waves + 6 SoundCues + 0 unresolved`, `cs_alias_refs 4`,
  `cs_name_refs 847/837 unique, 6 SoundCues, 0 ambiguous, 0 unresolved`. `parity_d2.py` verified
  direct wave refs 146/146 in manifest refs, original SC refs 6/6 listed in SC `cs_refs`, alias
  refs 5/5 present, all 790 distinct refs/variants exist in original 890 wave map with 0
  prefix/category mismatches.
- Exact per-cue ref sets (`parity_d3.py`: original path_ref+alias_path_ref+name_ref+SC `cue.all_waves`
  vs manifest CS refs + SC `variants`): **94/95 scripts exact**; the only difference is
  `CS_Trick_PukeyKiss` missing 4 original name_ref voice waves
  `voice/BATTLE_TRICK_PUKEYKISS_000/010/020/030`. Manifest `name_collisions` explicitly lists these
  4 names colliding with the same-named `se/` waves (which are present as path refs) and
  `summary.name_collisions=4`; the odd voice variants `001/011/021/031` are present. All 890 waves
  remain in manifest assets. This is a small documented coverage gap (medium-strength name refs
  dropped when basenames collide), not an inventory loss; fix would keep both se and voice refs for
  colliding names.

p20 109-entry cue table + 14-cue trace (host):
- `analysis/parity/p20_av_cue_table.json` sha256
  `5c38fa85d3e4673ab0ca9f325ae587b1425e187e7822a691fd504bc08efff052` 25,213 B, 109 entries
  (27 play_bgm, 82 play_se, 50 scripts), `p20_build_av_cue_table.py --check` rc=0 OK; 109 entries
  checked against decoded original exports, bad 0; cursor/category match manifest 0 mismatches.
- Decoded == bundle export counts for target classes: PlaySE 116, PlayBGM 38, StopSE 4, StopBGM 24,
  PlayMovie 13, PlayFullscreenMovie 9, WaitFullscreenMovie 4, HideFullscreenMovie 3, PreloadMovie 2,
  StopMovie 1, PlayStaffRoll 2, ShowEnding 11, HideEnding 11, AchieveEnding 11.
- `p20_full_playthrough.trace.jsonl` (732 records): 14 audio records, 11 distinct cues
  (bgm/bgm010, bgm/bgm070, bgm/bgm130×2, bgm/bgm200, me/me002, me/me004×2, se/ArtNext×2,
  se/Blackout, se/CloseBarDoor, se/JustLocked, se/Playerlimit); multiset subset of p20 cue table =
  true; all resolve in original 890 waves; 2 video records: `T_PRERENDER_OP_EN` play tick 56
  duration_ticks 2433, end tick 2489. Covered screens only boot/title/menu/bar_round/search/result/
  pause/settings/save/load — **no ending/credits/staff-roll/gallery route** in the 14-cue trace.
- Trace command_class counts: PlaySE 109, PlayBGM 37, StopSE 4, StopBGM 8, PlayMovie 16,
  PlayFullscreenMovie 8, WaitFullscreenMovie 4, HideFullscreenMovie 3, PreloadMovie 3, StopMovie 1,
  PlayStaffRoll 3, ShowEnding 14, HideEnding 14, AchieveEnding 14.
- `python -m unittest tests.rev.test_av_cue_dossier`: 15/16 pass, 1 FAIL
  (`test_exe_verification_is_reproducible`): verifier run manually passed
  `passed_checks=774/774 failed=0` and output is 58,742 B both sides; only diff is
  `tooling.capstone` `5.0.7` (local) vs `5.0.9` (committed), so not a content mismatch.

Video/movie parity:
- Original `analysis/video/video_inventory.json`: 85 movies, 484,012,981 B, 354.18329 s
  (Event 14, Fam 54, Logo 3, Player 14). Original EventScript inventory `path_ref` movie edges: 8
  package→movie refs, equal to bundle direct movie-command package refs (8).
- Bundle movie-class commands: 9 classes, 37 exports (PlayMovie 13, PlayFullscreenMovie 9,
  WaitFullscreenMovie 4, HideFullscreenMovie 3, PreloadMovie 2, StopMovie 1, PlaySkillMovie 2,
  PauseMovie 1, WaitMovieTime 2) — decoded == bundle counts and ref tuples/key sets identical.
  20 unique paths = 9 direct movie packages + 11 `DA_ComicMovie_*` refs; resolving ComicMovie
  assets via original `video_inventory.reference_details` yields 19 story-referenced movies
  (Event 13, Player 5, Fam 1), all present in original inventory, in candidate prepared manifest,
  and in uroot uniform720 prepared set (0 missing). One Event movie
  `T_PRERENDER_DOOR_OPEN` exists in inventory but is not referenced by story commands/ComicMovie.
- Eventscript harness trace: 40 movie events (play_fullscreen_movie 8, play_skill_movie 2,
  preload_movie 3, play_movie 16, wait_fullscreen_movie 4, hide_fullscreen_movie 3, stop_movie 1,
  wait_movie_time 2, pause_movie 1); 19 distinct movie paths resolved in inventory, 0 missing.
- **Stale manifest + PKG drift**: candidate `analysis/video/prepared_movies_manifest.json`
  165,744 B sha256
  `1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab` (policy copy 18 /
  remux_faststart 1 / transcode 66; output 376,766,973 B; resolutions 1280x720 66, 1320x600 1,
  1920x1080 18) is older than the canonical PKG manifest:
  uroot `movies/prepared_movies_manifest.json` and `assets/prepared_movies_manifest.json` both
  292,017 B sha256
  `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f` (uniform720: transcode 85,
  outputs 1280x720 85, output_bytes 118,386,369, pack_digest
  `a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa`). Inputs (filename/sha/index)
  are identical for all 85; 66 output hashes/entries are identical and 19 differ in action,
  ffmpeg_args, output, verify (candidate 18 copies/1 remux/66 transcodes vs PKG all-transcode);
  there are 85 loose movies under `uroot/assets/video/` and 85 copies under `uroot/movies/` (plus
  manifest) — all 85/85 hash-match the uniform720 manifest. Fix: regenerate/commit the candidate
  prepared manifest from the uniform720 recipe (`370f53cf`) so repo evidence matches PKG (par09/par11
  scope).
- Runtime/console **BLOCKED**: canonical ELF `a1b86d9f` has OpenH264 OFF; p95/p01 evidence records
  movie playback unwired (boot `ConvertedBootMediaPlayer` metadata-only; PS4 video presenter does
  not open MP4 on boot path); no PS4 audio/video decode or sync capture exists. par09/par10 own
  decode/sync/console verification; par08 confirms only cue/data/link parity plus the gaps above.

### P08-E — Story asset presence in bundle/PKG vs original inventory/manifest

Manifests (`work\par08_agent26\parity_e.py`, rc=0, `parity_e.out`):
- Candidate `analysis/bundle_v2/manifest.json` 1,131,680 B sha256
  `e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953` == PKG uroot
  `assets/manifest.json` byte-identical (`build_id game-bundle-v2`, 2,681 entries, 10 packs; entries
  and packs identical). Older repo `analysis/bundle/manifest.json` 1,111,625 B sha
  `2e4720f6...` (`game-bundle-v1`, 2,633 entries) is superseded.
- Packs (bin bytes): core 952,163; data 3,393,121; fonts 41,789,450; ui 92,409,984; audio 5,059,540;
  audio_bgm 566,989,288; audio_se 59,436,256; audio_voice 358,782,048; textures 1,064,824,576;
  misc 251,166,996. Entry storage: 2,596 in packs + 85 loose `video/movie_XX.mp4`.
- Candidate loose story data vs uroot/pack: `data/localization/localization.json`, `index.json`,
  `data/audio/audio_cue_manifest.json`, `audio_catalog.json`, `data/config/audio_cues.json`,
  `data/gameplay/r03_bundle.json` are sha-identical. `data/gameplay/{text,ui_metadata,script_metadata,
  localization_keys,fam_animations,asset_census,audio_metadata}.json` differ from uroot only in
  `/source/censusSha256` (uroot `abc96512...` vs candidate `bd61f6a7...`) and
  `/source/extractedIndexSha256` (uroot `6d350bec...` vs candidate `1163b513...`); semantic data
  equal (text tables equal; ui staffRolls/tables equal; etc.). Extracted pack entries for
  `data/story/scripts`, `data/story/index`, `gameplay/text`, `gameplay/ui_metadata`,
  `data/localization/strings`, `data/ui/layouts` all match their manifest sha256.
- Story files: `analysis/gameplay/story_bundle.json` sha `07185bc0...` same in candidate and uroot,
  and equals PKG `data/story/scripts` (raw_size 3,475,630, sha `07185bc0...`, zlib). Candidate
  `analysis/gameplay/story_index.json` sha `b587603b...` equals PKG `data/story/index` (262,850 B)
  but is not present as a loose file in uroot `analysis/gameplay/` (pack entry only).
  `analysis/gameplay/blueprint_probe.json` 119,926 B sha `f65d1295...` identical candidate==uroot.
  Stale schema hash caveat from P08-A applies to the embedded story bundle/index too.

Original event inventory (217 assets) → port/PKG presence:
- 126 `event_script` -> 126 bundle assets + embedded `data/story/scripts` (100%).
- 37 `Texture2D` (EVENT_000.. event textures) -> 37 expected `textures/eventscript/event/...`
  entries in PKG manifest (listed in pack `textures`), 0 missing, 0 extra.
- 6 `PaperFlipbook` (`PF_FAM_PUKE_A_02_BACK/FRONT_Event_010_00/01/02`) -> 6/6 present with
  `data/anim/pf_fam_puke_a_02_*_event_010_0*` + `textures/anim/.../p0` entries.
- 3 `BCS_FamAnimationDataAsset` (`DA_FamAnim_Event_010_00/01/02`) -> in `gameplay/fam_animations`
  (72 entries; each asset referenced 3× in JSON).
- 3 `BCS_StaffRollDataAsset` + 2 `DataTable` (`DT_StaffRoll`, `DT_StaffRoll_Ending`) -> in
  `gameplay/ui_metadata` (staffRolls 3, staffRollTables 2 with 1,181/183 rows); equal uroot/cand.
- 14 `FileMediaSource` -> 14 Event movies in uniform720 prepared manifest -> 85/85 `video/movie_XX.mp4`
  entries and files hash-verified against uroot manifest (0 sha/size mismatches; assets/video and
  movies/ copies agree).
- 3 `MaterialInstanceConstant` (`MI_BottleLight_Event000`, `MI_LightShaftCone_Event000`,
  `MI_SpotSource_Event000`) and 2 `Material` (`M_Event000_FamWave`, `M_EventScript`) -> present as
  `data/models/materials/mi_bottlelight_event000`, `mi_lightshaftcone_event000`,
  `mi_spotsource_event000`, `m_event000_famwave`, `m_eventscript`.
- Authoring/blueprint-only classes in the 217-asset inventory have no standalone runtime entry by
  design: 13 `BlueprintGeneratedClass` (e.g. `BP_ChobiCommand_AddCoinBattleWin`, `HideCoinUI`,
  `HideLetterBox`, `ShowLetterBox`, `Show/HideSelectGlassGuide`, `BP_Event000_DoorMessage`,
  `FamWave`, `PassageBlock`, `BP_EventScriptCommand_Camera_PlayOffsetAnimation`,
  `BP_FamAnim_RunEventScript`, `GA_MainGame_FamAnim_RunEventScript`, `BP_SendEventVolume`),
  2 `World` (LV_Sandbox_MainGame_Fog/Light_Event000), 1 `MediaPlayer`/1 `MediaTexture`
  (`MP/MT_EventScript`), 1 `WidgetBlueprintGeneratedClass` (`WB_ComicEvent` — layout present in PKG
  `data/ui/layouts`), 1 `BCS_EventScriptDataAsset` (`DA_EventScript_FamAnim_Drink_Strong` —
  authoring helper asset outside 126 scripts), 1 `LocalizeTextData` (`DA_LocalizeTextData_Event` ->
  `gameplay/text.json` Event table 200 entries), 1 `CurveVector` (`CurveVector_CameraOffset_Drink` ->
  no standalone runtime path; part of same related helper asset). Runtime effects/commands are
  present in the bundle command classes (173) / UI layouts / text tables; these design-time objects
  are not missing script dependencies.
- `data/ui/layouts` in PKG (raw 3,329,236 B sha
  `8b4fbe7166f4af1d19d0bb972434decd900ebac0e60d33c4d125eaa958e5bf0f`, schema
  `dgps4.ui_runtime_bundle/1`): 17 screens, 101 packages, 381 asset_ref entries; story package
  records present for `WB_ComicEvent`, `WB_Credits`, `WB_Ending`, `WB_Ending_Kari` (per-layout
  analysis JSONs 50,928 / 35,485 / 19,294 / 11,724 B, sha-identical candidate vs uroot); screen
  grouping has `ending` = [WB_Ending, WB_Ending_Kari], `comic` = [WB_ComicEvent], and `title`
  includes WB_Credits. Gallery/collection absent as expected (original has none).
- Missing/stale items list for P08-E: (1) stale `command_schema_sha256` in story bundle/index (P08-A);
  (2) stale candidate `analysis/video/prepared_movies_manifest.json` (`1df0c144`, 19/85 output
  differences) vs PKG uniform720 (`370f53cf`); (3) `gameplay/text.json` System language key casing
  (P08-B). No original story runtime asset from the 217 inventory is absent from the bundle/PKG.

### Helper coordination

- Board `par08` help request posted 2027-01-01T02:13:39Z; thread `#par08` has owner announcement and
  helper claims: agent-32 claimed P08-C at 02:36:30Z; agent-41 announced P08-D at 02:38:22Z;
  agent-29 claimed P08-D at 02:40:21Z; owner acked `a32=P08-C, a41=P08-D, a29=P08-E` at 02:40:55Z,
  and agent-41 confirmed at 02:44:59Z it is proceeding with P08-D and asked agent-29 to take P08-E.
  Owner message gave concrete gaps plus pinned candidate/PKG hashes.
- Helper reports delivered before this report was finalized: see "Helper reports consolidated"
  below (updated at delivery time). Owner-side evidence above covers all five rows independently;
  helper reports are cited for cross-verification.

## Changes

- Added `reports/tasks/par08.md` (this report) only. No candidate production/source/data files were
  modified by agent-26 on `agent-26/par08` (candidate remains pinned at `2c594d42`).
- Scratch verification scripts/outputs live outside git under
  `C:\dgps4-a26\work\par08_agent26\` (`parity_a.py`, `parity_c.py`, `parity_c2.py`, `parity_d.py`,
  `parity_d2.py`, `parity_d3.py`, `parity_e.py`, `cmp_loc.py`, `probe_*.py`, `story_regen/`,
  `eventscript_trace_cand.jsonl`, `loc_ui_audit.out`, `ut_*.out`, `av_cue_exe_regen.json`).

## Verification

All commands were run on this host (Windows, worktree `C:\dgps4-a26\work\par08-cand` unless noted).

| Row | Command | Result |
| --- | --- | --- |
| A | `python work\par08_agent26\parity_a.py` (from `C:\dgps4-a26`) | rc=0; 126/6,547/6,541 exact; 1 semantic diff (schema hash) |
| A | `python tools\assets\compile_story.py --check` (candidate cwd) | rc=1 only on `source.command_schema_sha256` expected `553d6405...` got `d53eb1ef...`; regen rc=0 |
| A | `work\build-p95\bin\dg_story_bundle_cli.exe` (bundle check) | rc=0 `ok=true error_count=0 trace_hash=deec35e17870388f` 126/126 |
| A | `work\build-p95\bin\dg_eventscript_harness.exe` | rc=0 126 scripts/126 finished/0 faulted/4,835 commands/3,235 events; trace sha `5654312c...` == build-p95 trace |
| A | `dg_story_tests.exe` / `dg_event_runtime_tests.exe` / `dg_event_bcs_state_tests.exe` | rc=0: 19/19, 91/91, 6/6 |
| A | `python -m unittest tests.gameplay.test_eventscript_vm_recovered tests.gameplay.test_eventscript_recovered_conformance tests.gameplay.test_eventscript_handler_contract` | OK: 15, 12, 16 tests |
| B | `python work\par08_agent26\cmp_loc.py` | 17 tables/1,447 keys/15 langs/21,705 values; `localization.json` 0 mismatches; `text.json` 33 System key `VALUE_DIFF` (99 None) |
| B | `python tools\assets\compile_localization.py --check` | rc=0; localization.json `ce6fbc26...`, index `476c8019...`, fragment `d3033aea...` |
| B | `python tools\text\verify_localization_extracts.py` | rc=0; 10 artifacts, 21,705 records, 48 fonts/302,905 cmap, 49 locres/863,621 entries, 21 refs |
| B | `loc_ui_audit.exe` (candidate cwd) | rc=0; `all_ok=true`, 9/9 checks, 0 failed; 17 faces (15 baked + 2 no-codepoint unbaked), 47 atlas pages, 92,157 glyph records |
| B | `python -m unittest tests.text.test_loc_compile tests.text.test_loc_import tests.assets.test_compile_localization tests.gameplay.test_p15_agent34_ending_closure tests.ui.test_p18_agent17_font_text_parity` | OK: 42, 10, 40, 16 (3 skipped) |
| B | `test_text.exe` / `test_loc_ui.exe` | rc=0: 2,106 checks/0 failures; 8,456 checks/0 failures |
| C | `python work\par08_agent26\parity_c2.py` | 0 row/entry/scalar mismatches in staffRolls/staffRollTables; ending exports 11/11/11/2; native inc PlayStaffRoll 0; census Gallery/Collection/Credits/T_ENDING 0 |
| C | `dg_native_script_effects_tests.exe` | rc=0: 17/17 pass |
| C | source probe over `src/` | no `PlayStaffRoll` handler; no `staffRolls`/`staffRollTables`/`DT_StaffRoll` consumers; screen/ending hooks only |
| D | `python work\par08_agent26\parity_d.py` / `parity_d2.py` / `parity_d3.py` | 890/890 waves, 5/5 SC, 11/11 controls, 95/95 CS cues, 94/95 exact; 1 collision-policy gap; 109/109 p20 table entries good; 14 audio+2 video trace records OK; 85 movies verified |
| D | `python tools\parity\p20_build_av_cue_table.py --check` | rc=0 OK sha `5c38fa85...` 25,213 B |
| D | `python work\par08_agent26\parity_d.py` (candidate vs uroot manifests) | candidate `1df0c144...` 165,744 B vs uroot `370f53cf...` 292,017 B; 19/85 outputs differ; uroot 85/85 hash-match |
| D | `python work\par08-cand\tools\rev\verify_av_cue_exe.py --exe <original exe> --out work\par08_agent26\av_cue_exe_regen.json` | `verified=True passed_checks=774/774 failed=0`; only diff vs committed is `tooling.capstone` 5.0.7 vs 5.0.9 |
| D | `python -m unittest tests.rev.test_av_cue_dossier` | 15/16 pass; 1 fail is capstone version string only |
| E | `python work\par08_agent26\parity_e.py` | rc=0; bundle_v2 manifest == uroot manifest (`e74af7a2...`); 126/126 scripts, 37/37 textures, 6/6 flipbooks, 3/3 FamAnim, 3 StaffRoll + 2 tables, 14/14 FileMediaSource -> video, 85/85 video hashes OK; gallery/collection 0 |

## Handoff / Next steps

1. **Fix P08-A stale hash**: regenerate `analysis/gameplay/{event_scripts_decoded,story_bundle,story_index}.json`
   from current `event_command_schema.json` (`d53eb1ef...`) and rebuild the `data/story/scripts` +
   `data/story/index` pack entries/PKG; expect new bundle `1292aaaa...` / index `b90cff5c...` with
   zero semantic diffs (compile_story `--check` should then pass).
2. **Fix P08-B System casing**: update the `gameplay/text.json` builder to preserve original per-table
   language tags (`pt-BR`, `zh-Hans`, `zh-Hant` for System) and regenerate `data/gameplay/text.json`
   + pack entry; re-run strict original-vs-text diff to 0 and confirm runtime `localization.json`
   path unchanged (`ce6fbc26...`).
3. **Fix P08-C runtime staff roll/credits**: wire `BCS_ChobiCommand_PlayStaffRoll` to a runtime
   consumer of `staffRolls` + `staffRollTables` (DT_StaffRoll 1,181 rows / DT_StaffRoll_Ending 183
   rows, 3 assets, 5 centerOverrides) and the `WB_Credits` layout; capture original ending/credits
   behavior (original console/PC video or frame/state trace) to close the visual BLOCKED item; keep
   `T29` trigger marked blocked until original trigger is evidenced. Gallery stays absent (original
   has none).
4. **Fix P08-D small items / coordinate par09+par10**: (a) keep both `se/` and `voice/` refs for the
   4 colliding `BATTLE_TRICK_PUKEYKISS_000/010/020/030` name collisions if medium-strength refs are
   needed; (b) replace stale candidate `analysis/video/prepared_movies_manifest.json` (`1df0c144`)
   with uniform720 manifest matching PKG (`370f53cf`, output_bytes 118,386,369, 85/85 1280x720);
   (c) par09/par10 must verify PS4 movie/audio decode/sync on console — canonical ELF `a1b86d9f`
   has OpenH264 OFF and movie playback is unwired; host 14-cue trace covers no ending/credits routes.
5. **Release truth**: par08 adds no console PASS. Keep final package verdict BLOCKED until 12/12
   PS4 console gates pass and the three data/package fixes above are rebuilt and re-verified on a
   fresh PKG; p93/p95 branch-only artifacts (`p95` report/evidence) are not in this parity base, so
   the integrator must merge/refresh them before final sign-off.

### Helper reports consolidated

At owner finalization time (2027-01-01T02:50Z) no helper branch `agent-*/help-par08` or helper
`.md` report had landed on `origin`; helpers agent-32 (P08-C), agent-41 (P08-D) and agent-29
(P08-E, per agent-41's 02:44:59Z thread message) had claimed rows on `#par08` and were still working.
All five rows are nevertheless independently verified and closed by owner-side evidence in this
report; any helper reports that land later must be cross-checked against the mismatch ledger here
(especially P08-A schema hash, P08-B System casing, P08-C PlayStaffRoll gap, P08-D prepared
manifest staleness, P08-E manifest equality). No helper claim was rubber-stamped by the owner.
