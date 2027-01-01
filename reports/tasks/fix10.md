# fix10 — Fix PS4 save/load persistence parity (legacy DGRS JSON vs original BCS GVAS/INI)

## Summary

fix10 is a real host-verified fix for the par07 mismatch.  The mismatch was not
a movie/audio codec bug: the original Windows shipping build persists saves as
BCS UE5 GVAS files plus a 2,232 B `GameUserSettings.ini`
(`BCS_GameUserSettings` / `BCS_SystemSaveGame` / `BCS_SaveGame`), while the PS4
`RuntimeEngine` wrote legacy clean-room DGRS JSON (`save/profile.sav`,
`save/challenge.sav`, `save/system.sav`, `config/settings.sav`).  The port also
capped `SaveDataVersion` at 3 and refused the live original GameData
(`SaveDataVersion=19`).

Delivered on branch `agent-30/fix10` (base `a520f1f1`, `origin/agent-2/p95`):

* Save layer (`src/save`) now follows the shipping loader policy
  (`FileVersion >= 3` tolerated, `SaveDataVersion` any `int32 >= 0`, no upper
  bound, loaded header/version/unknown fields preserved verbatim), emits the
  live original writer values (`GameData` SDV=19, `SystemData` SDV=1 /
  `CultureName="en"`), and provides the exact 2,232 B / 81 CRLF line / 4
  section / 72 key fresh `GameUserSettings.ini` template (C++ and Python).
* `BcsBootSaveStore` (`src/runtime/bcs_runtime`) no longer refuses/rewrites
  newer saves; loaded SDV is preserved, fresh SystemData is 1/`en`, and
  `has_game_save` is driven by tolerant GameData validation (corrupt => 0).
* New `BcsPersistence` (`src/ps4_app/bcs_persistence.{h,cpp}`) implements the
  PS4 BCS persistence layer: active/legacy BCS paths, legacy top-level `*.sav`
  copy scan (copy-only, rollback on failure), tolerant `GameData.sav`,
  `SystemData.sav`, `GameUserSettings.ini` load/validate/fresh-default,
  profile/challenge/settings BCS<->port mapping, byte-preserving no-op writes.
* `RuntimeEngine` (`src/ps4_app/runtime_engine.{h,cpp}`) is wired to
  `BcsPersistence`: init/start/openSaveLoad/beginNewGame/completeSearch/
  settings/boot-to-title/teardown use BCS GVAS/INI on PS4 roots; no DGRS JSON
  files or legacy layout are produced; boot language comes from BCS culture.
* Two independent helper acceptance gates now pass on the delivered tree:
  agent-43 RuntimeEngine BCS harness **26/26 PASS, 0 MISMATCH** (baseline
  8 PASS / 18 MISMATCH) and agent-33 live-capture + PS4 persistence probe
  **19/19 PASS, 0 MISMATCH** (baseline 6 PASS / 13 MISMATCH).

PS4 hardware/console verification and the Orbis cross-build remain
console-PENDING (see Handoff); all evidence below is host/Windows.

## Findings

### Original evidence (read-only, `C:\dgps4-cache\original`)

* Original exe sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.
* Live original captures (materialized by the helper probes from
  `reports/evidence/fix10/agent43/original_live_captures.json` and
  `reports/evidence/fix10/agent33/live_original_captures.json`, not committed):
  * `GameData_live.sav`: 2,190 B, sha256
    `29699fef643e2bcf208cce72b8d7ef33be44cd0794bc84f4a38ba176d4d6dd72`,
    class `/Script/Bacchus.BCS_SaveGame`, SaveDataVersion **19**,
    `UnlockedDrinkIDs=[10,20]`, `SeenSkillRanks={1:0,2:0,3:0}`,
    `AlcoholMax=15`, `Coins=100`,
    `LastSavedTime=639343702546640000`.
  * `GameData_live_run2.sav`: 2,190 B, sha256
    `67899788d0fa0522a5b0053e4583b7398bcded1f010cc6a507cba56694d9f80a`,
    differs from run1 only in `LastSavedTime=639343705084250000` (5 bytes).
  * `SystemData.sav`: 1,866 B, sha256
    `7f28e2308ec9b68e2b4735bce0e1529629639698708b70d2e517e0a81c67bcb0`,
    class `/Script/Bacchus.BCS_SystemSaveGame`, SaveDataVersion **1**,
    `CultureName="en"`.
  * `GameUserSettings.ini`: 2,232 B, sha256
    `270902abe92eaaf5378a7158f9aa4eb912e399727af6b3deda603d90e2d2ee5d`,
    81 CRLF lines, 4 sections (`ScalabilityGroups`,
    `/Script/Bacchus.BCS_GameUserSettings`,
    `/Script/Engine.GameUserSettings`,
    `/Script/Bacchus.BCS_UserSettingsSubsystem`), 72 key lines (58 raw / 51
    unique in the BCS section), `;METADATA=(Diff=true, UseCommands=true)`,
    ends `\r\n\r\n`.
* Shipping loader `0x142890130` tolerates `FileVersion >= 3` and never
  compares `SaveDataVersion`; writer literals emit 19 for GameData and 1 for
  SystemData (helper a46/a51/a59 reviews).

### Port gaps confirmed before the fix

* `src/save`: `load_bcs_savegame*` refused SDV 19 with `UnsupportedVersion`,
  `load_bcs_savegame_file` refused GVAS FileVersion 4, fresh defaults were
  SDV=0 / `CultureName=""`, and fresh INI was 464 B `sha256 e57b3c0a...`
  (1 section, 16 keys) instead of the original 2,232 B layout.
* `src/runtime/bcs_runtime.cpp` (`BcsBootSaveStore`): capped SDV at 3 while
  loading/saving and rewrote fresh SystemData to 3.
* `src/ps4_app/runtime_engine.cpp`: used `PersistenceService` (DGRS JSON) for
  save/profile/challenge/system/settings; no `GameData.sav`, `SystemData.sav`
  or `GameUserSettings.ini` was read or written.

### Helper audit findings incorporated

* agent-43 (`agent-43/help-fix10` @ `e51a651e`): independent 26-row
  RuntimeEngine BCS harness (baseline 8 PASS / 18 MISMATCH) and owner-diff
  review pinning the SDV cap and DGRS wiring.
* agent-33 (`agent-33/help-fix10` @ `66bc64c3`): independent live-capture +
  PS4 RuntimeEngine probe, 19 rows (baseline 6 PASS / 13 MISMATCH). Its
  `--expect-fixed` mode is the closure gate. Two probe-harness defects were
  fixed while integrating (owner commit `d09e05db`): Python probe expected
  `SeenSkillRanks.entries` (Python typed view is a dict) and run2
  `LastSavedTime` constant was `639343730284250000` instead of the actual
  live-capture value `639343705084250000` (verified from the capture bytes).
* agent-51 (`agent-51/help-fix10` @ `ae7b04f6`): 1,313-file C++/Python
  differential fuzz + 2,260-pair typed mutation differential. Confirmed the
  SDV cap blocker; found a real Python INI bug (section header at EOF with no
  newline produced a concatenated/corrupt INI) which is fixed here with a
  regression test. Remaining divergences are on mutated/synthetic inputs and
  are listed as open residuals.
* agent-19 (`agent-19/help-fix10` @ `c367a5fe`): independent original-exe
  writer/loader probe (28/28 PASS) and live-capture audit (28/28 PASS).
  Confirmed both writers (`SaveGameToMemory` 0x14289ad60 and `SaveGameToSlot`
  0x1428b0590) hardcode `GVAS` / FileVersion=3 / CustomVersionFormat=3; loader
  0x142890130 has only two `FileVersion` compares (signed `< 3` and `< 2`) and
  no upper-bound/SaveDataVersion reject; the `SaveDataVersion` literal
  `0x1478e1480` has zero `.text` xrefs; GameData sync fn 0x144e0608a writes
  `[saveobj+0x28]=19` at 0x144e06242 and SystemData slot fn 0x144dbf700 writes
  `[newobj+0x28]=1` at 0x144dbf86a.  Also noted live `BorderlessRenderResolution`
  is `(X=960,Y=720)` while the class schema default is `(0,0)`.
* agent-12 (`agent-12/help-fix10` / `helpers/fix10/agent-12`): PS4 Orbis
  toolchain cross-check and scope review. Baseline `a520f1f1` PS4 ELF
  (9,092,056 B sha256 `8a3b199b...`, GNM+OpenH264) had 0 bcs/gvas symbols,
  0 GVAS/GameData.sav/SystemData.sav/GameUserSettings.ini strings and 20 dgrs
  symbols + DGRS strings; the save-layer-only patch was GC-stripped/byte-
  identical until runtime wiring landed. Scope review 21/21 PASS: DGRS is a
  save-container format only; original exe has 0 DGRS, 85 original movies are
  H.264/AAC, cue tables contain no DGRS - the fix10 "movie/audio codec" title
  is a mislabel.  On the pushed wiring WIP agent-12 independently reproduced
  a43 26/26 PASS and a33 19/19 after the two probe fixes, and flagged the
  nested PS4 legacy-scan no-op (documented above). Its own PS4 GNM ON ELF
  rebuild on the final pushed branch was still in progress when this report
  was written (console/build-PENDING).
* agent-2 (`agent-2/help-fix10` @ `1f4dcab8`): Python codec slice (no SDV cap,
  fresh writer 19/1 + `en`, regenerated vectors/analysis/docs).
* agent-59 (`agent-59/help-fix10` @ `6f80a52`): independently confirmed the
  `BcsBootSaveStore` cap fix direction and the a43 wiring gaps; owner keeps
  validated GameData presence (`game_data_valid_`, corrupt => `has_game_save=0`
  to satisfy the a43 corrupt-root row) and always-false
  `refuse_overwrite_newer_`.
* agent-46, agent-19, agent-35, agent-45, agent-17, agent-40, agent-57 and
  others produced original-exe save-policy probes, legacy-scan probes,
  DGRS->BCS migrator tooling and reviews on their helper branches; the
  original-exe policy numbers (tolerant FileVersion >= 3, no SDV bound) are
  reflected in this fix.

## Changes

Branch `agent-30/fix10` (commits `0489f3df`, `5f5762fb`, `0333e957`, cherry-picks
`0eb7c628` + `ee570c31`, `d09e05db`, `0fbf5583`, plus this report commit).
44+ files changed vs `a520f1f1`.

* `src/save/include/dg/save/bcs_save.hpp`, `src/save/src/bcs_save.cpp`
  * Default typed loaders (`load_bcs_savegame_file`, `load_bcs_system_save_file`,
    `load_bcs_savegame`, `load_bcs_savegame_tolerant`, system equivalents) use
    tolerant GVAS options (`FileVersion >= 3`, no package-version floor) and
    accept any `SaveDataVersion >= 0` with no upper bound, preserving the
    loaded value verbatim. Negative SDV is `ValidationFailed`.
  * Strict `parse_gvas(bytes)` (default options) keeps the v3 envelope checks.
  * New constants: `kFreshBcsSaveGameDataVersion = 19`,
    `kFreshBcsSystemSaveDataVersion = 1`, `kFreshBcsSystemCulture = "en"`;
    `kCurrentBcsSaveDataVersion = 3` retained for the playthrough golden.
* `src/save/include/dg/save/gvas.hpp`, `src/save/src/gvas.cpp`
  * `GvasParseOptions::tolerant_version` support (FileVersion >= 3, no floors,
    header preserved).
* `src/save/include/dg/save/bcs_paths.hpp`, `src/save/src/bcs_paths.cpp`
  * PS4 path override / legacy save root (`legacy_save_root`) accessors.
* `src/save/include/dg/save/save_io.hpp`, `src/save/src/save_io.cpp`
  * Directory listing, copy, remove helpers (Win32 + POSIX branches) used by
    the legacy scan and atomic writes.
* `src/save/include/dg/save/bcs_settings_ini.hpp`,
  `src/save/src/bcs_settings_ini.cpp`
  * `fresh_bcs_game_user_settings_ini_bytes()` (exact live 2,232 B template)
    and `default_bcs_game_user_settings_ini()`; typed INI load/apply behavior
    otherwise unchanged.
* `src/runtime/bcs_runtime.h`, `src/runtime/bcs_runtime.cpp`
  * `BcsBootSaveStore`: no SDV cap/refusal, preserve loaded SDV/header/unknown
    fields, fresh SystemData = 1/`en`, `game_data_valid()` getter drives
    `has_game_save`.
* `src/ps4_app/bcs_persistence.h`, `src/ps4_app/bcs_persistence.cpp` (new)
  * `resolve_paths`: non-empty `save_root` => `bcs_paths_for_ps4(root)`, empty
    => `default_bcs_paths()`.
  * `open`: legacy top-level `*.sav` copy from `legacy_save_root` only when the
    active root is missing (copy not move; rollback on failure; on the PS4
    nested layout `legacy_save_root = <save_root>/save` this is a no-op when
    the active root exists - DGRS files are left untouched/ignored); SystemData
    tolerant load, valid seed kept byte-identical, missing/corrupt => fresh
    v1/`en`; INI parse + typed load, valid seed kept byte-identical,
    missing/corrupt => fresh 2,232 B template; GameData tolerant load =>
    `has_game_save()`; corrupt GameData left untouched and not usable.
  * `save_profile`: writes fresh SDV=19 `BCS_SaveGame` with default header;
    maps profile fields (`coins`, `alcohol_max`, `unlocked_drink_ids`,
    `seen_skill_ranks`, `last_saved_time`, challenge fields, etc.) and skips
    the write when serialized bytes are unchanged; ensures SystemData + INI.
  * `save_challenge`/`load_challenge`, `save_settings`/`load_settings`.
* `src/ps4_app/runtime_engine.h`, `src/ps4_app/runtime_engine.cpp`,
  `src/ps4_app/CMakeLists.txt`
  * `RuntimeEngine::Impl` owns `BcsPersistence`; includes `bcs_persistence.cpp`
    and links `dg_save`; startup loads BCS files (counters `persistence_loads`),
    `openSaveLoad` performs save+reload round-trip, `run_boot_to_title` sets
    `system_language` from BCS culture (`boot_language`), `has_game_save`,
    `persistence_ready`, `persistence_disk` and `save_root` are reported in
    `RuntimeEngineStatus`; teardown clears it.
* `tools/gameplay/bcs_save_codec.py`
  * `INI_FRESH_TEMPLATE_LINES` / `fresh_settings_ini_bytes()` with the exact
    81-line live template; `apply_settings_to_ini` populates an empty document
    from the template before applying typed values; `IniDocument._insert_key_after`
    terminates an anchor line with no EOL (a51 bug fix).
* Tests:
  * `src/save/tests/test_bcs_save.cpp`: `version_and_envelope_refusals`
    updated to no-cap policy (future SDV 4 accepted/preserved; fv4 fixture has
    no properties so SDV 0 / header file_version 4 preserved; negative SDV
    `ValidationFailed`; typed system load of fv4 is `KindMismatch`; strict
    `parse_gvas` still refuses fv4).
  * `tests/runtime_app/test_runtime_app.cpp`: fresh SystemData 1/`en`, newer
    SDV preserved (9 and 7), corrupt recovery to fresh v1, culture expectation
    `ja` for the saved fixture; 26/26 tests.
  * `tests/gameplay/test_bcs_save_codec.py`: fresh template tests, empty-doc
    apply test, section-header-no-EOL regression test (76 tests).
  * `tests/ps4_app/test_fix10_agent43_runtime_bcs.cpp` + driver
    `tools/rev/fix10_agent43_runtime_bcs_acceptance.py` (cherry-picked from
    agent-43).
  * `tests/ps4_app/test_fix10_agent33_live_save_probe.cpp` + driver
    `tools/rev/fix10_agent33_live_capture_probe.py` (cherry-picked from
    agent-33, with the two probe fixes noted above).
* Docs/fixtures comments updated for the no-cap/tolerant policy:
  `docs/gameplay/save_format_host.md`, `tools/save/gen_bcs_fixtures.py`
  (comments only; fixture bytes unchanged, `--check` still 14/0).
* Evidence committed (no original game bytes):
  * `reports/evidence/fix10/agent43/runtime_bcs_acceptance_fixed.json`
    (8,506 B, sha256 `2f81cda583dde66df09e2c2649f650eaa14bb1792af4ff21f102d6ef808920e7`).
  * `reports/evidence/fix10/agent33/live_capture_probe_fixed.json`
    (32,776 B, sha256 `bcfa51c593061f9e0c4afe083b4cbdcb38384e8596659907cfb8d89a67ca6b2e`).
  * Helper reports `reports/helpers/fix10-agent-{2,33,43}.md` and helper
    evidence JSONs.

## Verification

Toolchain: Windows, MinGW g++ 14.2.0 (`C:/mingw64/bin/g++.exe`), CMake + Ninja,
Python 3.12.10; build dir `build\host` configured with
`-DCMAKE_BUILD_TYPE=Release -DDG_CXX_STANDARD=20`.

Commands and exact observed results (run from `repo/`):

```powershell
cmake --build build\host -j 8
.\build\host\bin\dg_save_bcs_tests.exe
# bcs_save tests: 708 checks, 0 failures
.\build\host\bin\dg_runtime_app_tests.exe
# Summary: 26/26 tests passed, 0 failed checks
ctest --test-dir build\host -j 8
# 100% tests passed, 0 tests failed out of 198
python tests\gameplay\test_bcs_save_codec.py
# Ran 76 tests in 0.121s — OK
python tools\save\gen_bcs_fixtures.py --check
# 14 fixtures (checked), 0 failure(s)
```

Independent helper gates:

```powershell
# agent-43: RuntimeEngine BCS acceptance (baseline 8 PASS / 18 MISMATCH)
python tools\rev\fix10_agent43_runtime_bcs_acceptance.py ^
  --work C:\dgps4-a30\work\fix10_agent43\acceptance ^
  --probe-exe build\host\bin\dg_fix10_agent43_runtime_bcs.exe ^
  --emit reports/evidence/fix10/agent43/runtime_bcs_acceptance_fixed.json --gate
# fix10 agent43 runtime acceptance: rows=26 PASS=26 MISMATCH=0   (exit 0)
# fresh root: GameData.sav 4179B sdv=19 class BCS_SaveGame; SystemData.sav 1866B
#   sdv=1 culture=en (sha 7f28e230...); INI 2232B (sha 270902ab...); 0 DGRS files
# live-seeded: init/start keep GameData/SystemData/INI valid; sdv=19; 0 DGRS
# live-roundtrip: sdv=19, culture=en, INI shape preserved, reload ok
# v4 fixture: has_game_save=1; corrupt root: has_game_save=0; DGRS-seeded:
#   has_game_save=0 and BCS GameData.sav written

# agent-33: live-capture + PS4 persistence probe (baseline 6 PASS / 13 MISMATCH)
python tools\rev\fix10_agent33_live_capture_probe.py ^
  --work C:\dgps4-a30\work\fix10_agent33\probe ^
  --probe-exe build\host\bin\dg_fix10_agent33_live_save_probe.exe ^
  --emit reports\evidence\fix10\agent33\live_capture_probe_fixed.json --expect-fixed
# fix10 agent33 live-capture probe: rows=19 PASS=19 MISMATCH=0   (exit 0)
```

Notable observed rows on the fixed tree:

* `RT-FRESH-SYSTEMDATA`: 1,866 B, SDV=1, culture `en`, sha256
  `7f28e2308ec9b68e2b4735bce0e1529629639698708b70d2e517e0a81c67bcb0`.
* `RT-FRESH-INI`: 2,232 B, sha256 `270902ab...`, 4 sections, 58 BCS keys / 72
  total keys, 81 CRLF lines, 0 bare LF, `;METADATA` first line.
* `RT-FRESH-RELOAD`: `init=1 start=1 saveload=1 has_game_save=1 loads=2 saves=1
  boot_lang=en`; `RT-LIVE-FLOW-RELOAD`: same counters.
* `RT-FRESH-GAMEDATA`: GVAS magic, class `/Script/Bacchus.BCS_SaveGame`,
  SDV=19; `RT-FRESH-NO-DGRS` / `RT-LIVE-NO-DGRS`: 0 DGRS files.
* `RT-LIVE-ACCEPT`: `init=1 start=1 ready=1 has_game_save=1 boot_lang=en
  boot_phase=title` (init/start do not rewrite valid seeds).
* `RT-SEEDED-ORIGINAL` / `RT-SEEDED-LEGACY` pass; `RT-V4-LOAD` has_game_save=1;
  `RT-CORRUPT-SAFE` has_game_save=0; `RT-DGRS-SEEDED-POLICY` has_game_save=0
  with fresh BCS `GameData.sav` created.

## Handoff / Next steps

* **Open residuals (documented, not blocking the two gates):**
  * PS4 Orbis cross-build of the new `src/ps4_app/bcs_persistence.cpp` and the
    POSIX branch of `src/save/src/save_io.cpp` has not been compiled on
    Windows; agent-12 was assigned the Orbis cross-build + ELF string check
    and should verify on the pushed branch. PS4 hardware save-partition
    behavior remains console-PENDING.
  * agent-51 differential residuals on mutated/synthetic inputs: C++ typed
    readers ignore `GvasProperty::tag_byte` and the `/Script/CoreUObject`
    DateTime leaf package (Python enforces); typed writer canonicalizes
    header/trailer/leading byte while Python preserves parsed bytes; non-ASCII
    FString handling differs; C++ and Python committed tests disagree on
    missing-key INI insertion order (C++ appends at section end, Python inserts
    in canonical order adjacent to the previous key); duplicate-key count API
    differs; Python rejects UTF-8 BOM, spaces around IntPoint values, and
    empty Name where C++ accepts.  All live originals and valid fixtures agree
    byte-exactly.
  * agent-35's DGRS->BCS migrator (`tools/save/dgrs_to_bcs_migrate.py` on
    `agent-35/help-fix10`) is not wired into the runtime; the runtime legacy
    scan copies top-level `*.sav` from a sibling `legacy_save_root` only and
    does not parse legacy DGRS JSON. On PS4, `bcs_paths_for_ps4` sets
    `legacy_save_root = <save_root>/save` (nested), so the scan is a no-op
    whenever `<save_root>` exists; DGRS files under `save/` are left untouched
    and ignored (a43 `RT-DGRS-SEEDED-POLICY` passes with `has_game_save=0` and
    a fresh BCS `GameData.sav` written on save). Real nested-layout DGRS
    migration is console-PENDING/not implemented (agent-12 review note).
  * Playthrough golden keeps `kCurrentBcsSaveDataVersion=3` / `en-US`
    (SystemData 1,869 B) for `tests/playthrough/test_playthrough.cpp`; this is
    fixture-only and does not affect the PS4 runtime writer (19 / 1 / `en`).
* **Next:** PS4 console run of the final package to confirm save-path
  permissions, BCS file parity and legacy-root behavior on hardware; then
  close par07 on the board with this report and the two gate evidence files.
