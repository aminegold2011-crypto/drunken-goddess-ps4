# fix10 helper agent-37 — P07-D recovered legacy save scan (C++) + host wiring + owner d4901f48 review

Branch: `agent-37/help-fix10` (base `origin/agent-30/fix10` @ `d4901f48`).
Scope: P07-D legacy `LocalLow/AllianceArts/DrunkenGoddessReflux/*.sav` migration
(original exe `0x1461b0cf0`) on the save layer, host `BcsBootSaveStore`, and the
PS4 `BcsPersistence` path. PS4 hardware is console-PENDING (host-tested only).

## Summary
Implemented the recovered original legacy-save scan once in `dg::save`
(`scan_and_copy_legacy_saves` + once-per-process `run_legacy_save_scan_once`),
grounded in an independent disassembly of the shipping exe (`0x1461b0cf0`,
sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`),
added host + PS4-sim unit tests and a `BcsPersistence` regression test, and wired
it into the host `BcsBootSaveStore::load()` (which still had no legacy scan on
owner `d4901f48`). Also fixed a real divergence in owner `d4901f48`'s
`BcsPersistence::legacy_scan()`: a directory named `*.sav` in the legacy root was
treated as a failed copy and rolled back the scan, while the original enumerates
files only (`bDirectories=false`) and ignores it. `BcsPersistence::legacy_scan()`
now delegates to the same shared module.

Before/after host runtime probe (`dg_runtime --local-app-data`):
owner `d4901f48` baseline **3/7 PASS → MISMATCH** (legacy-only seed copies
nothing), fixed branch **7/7 PASS** (`GameData.sav`/`SystemData.sav` migrated
byte-identically; trace hash equals a pre-seeded active root). Owner `d4901f48`
fails a scratch run of the new `BcsPersistence` test with **7 checks failing**
in `sibling_legacy_migration_ignores_sav_directory`; fixed branch **45/45 checks
PASS**. Full host ctest **201/201**, agent-43 gate **26/26**, agent-33 probe
**19/19 ALL_PASS**.

## Findings
### Original exe semantics (independently re-verified)
Probe: `tools/rev/fix10_agent37_legacy_scan_disasm_probe.py` (read-only capstone/
pefile over `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`); captured
output `reports/evidence/fix10/agent37/original_legacy_scan_disasm.txt` (sha256
`35c40a75cd677da66f4cc19a117564003bf3ffbd553f6d59983fc1c4652b5905`,
deterministic re-run identical).

* Scan `0x1461b0cf0`; single caller in slot path builder `0x1461b1090` at
  `0x1461b1246`, guarded once per process by globals `0x148b37c84`/`0x148b37c88`.
* Step 1: active root exists (`vtable +0x118` = `0x1413190c0` DirectoryExists) ->
  immediate return `al=1` (`jne 0x1461b106d`). No scan/merge.
* Step 2: legacy root built via `0x1412c6290` (LOCALAPPDATA, `..`, LocalLow,
  AllianceArts, DrunkenGoddessReflux); missing -> return `al=1`.
* Step 3: active root CreateDirectoryTree (`vtable +0x200` = `0x1411906c0`); on
  failure return true.
* Step 4: enumerate `*.sav` literal at `0x14705fad0` via `0x141319680`, files only
  (`bDirectories=false`). No GVAS/content validation.
* Step 5: copy each entry with `vtable +0x208` = `0x14118f3c0` (OpenRead `+0xe8`,
  OpenWrite `+0x110`, loop `0x100000` chunks until remaining==0). Copy only, no
  rename/delete; source files remain.
* Step 6: failure counter: `lea r13d,[rdi+1]; test al,al; cmovne r13d,edi`; after
  the loop `test r13d,r13d; jle skip`; if any copy failed, delete the ACTIVE root
  via `vtable +0x1f8` = `0x141190710` (enumerate `+0x140`, RemoveDirectoryW
  `0x141318af0`). Legacy dir is never touched.
* Always returns `al=1` (`0x1461b106d`). No `DGRS` ASCII/UTF-16 strings in exe
  (0/0 occurrences); the original is not a DGRS converter.

### Owner `d4901f48` review findings
1. **Host `BcsBootSaveStore` had no legacy scan.** `src/runtime/bcs_runtime.cpp`
   on `d4901f48` probes the active slots directly; a fake `%LOCALAPPDATA%` with
   only `LocalLow/AllianceArts/DrunkenGoddessReflux/{SystemData,GameData}.sav`
   boots with fresh files and no legacy copy (probe C1/C2/C4/C7 fail; see
   `runtime_probe_baseline_owner_d4901f48.json`). Fixed by calling
   `run_legacy_save_scan_once(paths_)` at the top of `load()`.
2. **`BcsPersistence::legacy_scan()` treated a directory named `*.sav` as a failed
   copy.** Owner code called `read_file(src)` on every `*.sav` name; on Windows
   opening a directory as a file fails -> rollback (and stopped at first failure;
   rollback deleted only already-copied files plus a single empty
   `remove_directory`, not recursive active-root removal). Original FindFiles is
   files-only, so a `nested.sav/` directory must be ignored. Reproduced on `d49`
   with the new test binary built against owner `libdg_ps4_app`: `[FAIL]
   sibling_legacy_migration_ignores_sav_directory (19 checks, 7 failures)` — no
   `GameData.sav` copied, `SystemData` replaced by fresh `en/v1`, detail not
   "copied 2 ...". Log: `owner_d4901f48_review_probe_failures.txt`.
   `BcsPersistence::legacy_scan()` now delegates to the shared
   `dg::save::scan_and_copy_legacy_saves` (regular-file-only wildcard match,
   active-root creation, all-failures count, recursive active-root rollback).
3. **PS4 nested layout remains a faithful no-op (not a bug fixed here).**
   `bcs_paths_for_ps4` sets `legacy_save_root = <save_root>/save`, which can only
   exist after the active root exists, so the active-exists gate always wins.
   Both new test suites pin this truthful behavior; real DGRS->BCS migration on
   PS4 is console-PENDING / not wired (consistent with a30 report and a35
   migrator on `agent-35/help-fix10`).

## Changes
* `src/save/include/dg/save/bcs_legacy_scan.hpp`,
  `src/save/src/bcs_legacy_scan.cpp` (new): `LegacyScanOutcome`,
  `LegacyScanResult`, `legacy_scan_outcome_name`, pure
  `scan_and_copy_legacy_saves(active_root, legacy_root)` implementing steps 1-7
  (active exists -> skip; legacy missing -> skip; `create_directories(active)`;
  sorted top-level directory listing; case-insensitive `.sav` suffix; skip
  directories; 64 KiB streaming copy direct to destination; any failed copy ->
  recursive best-effort removal of active root and `RolledBack`; always `ok=true`),
  once-per-process `run_legacy_save_scan_once(const BcsPaths&)` + reset hook.
* `src/save/include/dg/save/save_io.hpp`, `src/save/src/save_io.cpp`: added
  `create_directories` wrapper over `ensure_directory_tree`.
* `src/save/CMakeLists.txt`: added `src/bcs_legacy_scan.cpp`; added
  `dg_save_legacy_scan_tests` (host) and `dg_save_legacy_scan_tests_ps4sim`
  (`DG_PLATFORM_PS4=1`, linked against `dg_save_ps4sim`), registered with ctest.
* `src/save/tests/test_bcs_legacy_scan.cpp` (new, 9 tests / 81 checks): active
  exists skip, legacy missing skip, top-level `.sav` copy + legacy untouched +
  non-`.sav`/dir/subdir ignored, case-insensitive suffix, empty legacy dir
  creates active root, copy-failure rollback removes active root (locked file),
  once-per-process guard caches result, host `bcs_paths_for_host` sibling layout
  migrates fixture `SystemData.sav` (`en-US`, v3) + `GameData.sav`, PS4 nested
  layout is no-op.
* `src/runtime/bcs_runtime.h`, `src/runtime/bcs_runtime.cpp`: `load()` calls
  `ds::run_legacy_save_scan_once(paths_)` before probing BCS slots; exposes
  `legacy_scan()` result. (Owner version policy untouched.)
* `src/ps4_app/bcs_persistence.cpp`: `legacy_scan()` delegates to
  `dg::save::scan_and_copy_legacy_saves`; removed local `ends_with_sav`; keeps
  `legacy_scan_detail_` strings for copied/rolled-back/skipped cases.
* `tests/ps4_app/test_fix10_agent37_legacy_scan.cpp` (new, 4 tests / 45 checks)
  + target `dg_fix10_agent37_legacy_scan_tests` in `tests/ps4_app/CMakeLists.txt`
  (ctest): sibling migration ignores a `nested.sav/` directory and loads migrated
  fixtures (`en-US`, `has_game_save=true`), failed copy rollback before recovery
  (`A.sav` not left behind; fresh SystemData `en`), existing active root skips
  scan, PS4 nested layout no-op.
* `tools/rev/fix10_agent37_legacy_scan_probe.py`: build-agnostic 7-check runtime
  probe for `dg_runtime --local-app-data` (legacy-only, control active,
  active+legacy, fresh, empty legacy) writing JSON evidence.
* `tools/rev/fix10_agent37_legacy_scan_disasm_probe.py`: original-exe
  disassembly evidence generator.
* Evidence under `reports/evidence/fix10/agent37/`: baseline probes
  (`runtime_probe_baseline_owner_5f5762f.json`,
  `runtime_probe_baseline_owner_d4901f48.json`), fixed probe
  (`runtime_probe_fixed.json`), original disasm (`original_legacy_scan_disasm.txt`),
  test logs (`legacy_scan_unit_tests*_fixed.txt`,
  `bcspersistence_legacy_scan_tests_fixed.txt`,
  `owner_d4901f48_review_probe_failures.txt`, `ctest_fixed.txt`,
  `bcs_save_tests_*_fixed.txt`, `runtime_app_tests_fixed.txt`), and independent
  rerun outputs of helper gates (`a43_acceptance_verify.json` sha256
  `2f81cda583dde66df09e2c2649f650eaa14bb1792af4ff21f102d6ef808920e7`,
  `a33_live_probe_verify.json`, 19 rows 19 PASS 0 MISMATCH `ALL_PASS`).

## Verification
All commands run on Windows host (MinGW g++ 14.2.0, CMake 3.31.6, Ninja 1.13.2,
Python 3.12.10); build dir `C:\dgps4-a37\work\a37\build-fix10` configured from
`C:\dgps4-a37\repo` with `-G Ninja -DCMAKE_BUILD_TYPE=Release
-DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe -DDG_BUILD_TESTS=ON`.

* `dg_save_legacy_scan_tests.exe` -> `9 tests, 81 checks, 0 failures`
  (`legacy_scan_unit_tests_fixed.txt`).
* `dg_save_legacy_scan_tests_ps4sim.exe` -> `81 checks, 0 failures`
  (`legacy_scan_unit_tests_ps4sim_fixed.txt`).
* `dg_fix10_agent37_legacy_scan_tests.exe` -> `45 checks, 0 failures`
  (4/4 tests; `bcspersistence_legacy_scan_tests_fixed.txt`). Same source built
  against owner `d4901f48` in scratch worktree `work\a37\wt-fix10-d49` ->
  `45 checks, 7 failures` in `sibling_legacy_migration_ignores_sav_directory`
  (`owner_d4901f48_review_probe_failures.txt`, built with target
  `dg_agent37_probe_on_d49` on a detached scratch worktree only).
* `dg_save_bcs_tests.exe` / `dg_save_bcs_tests_ps4sim.exe` -> `708 checks, 0
  failures` each.
* `dg_runtime_app_tests.exe` -> `26/26 tests passed, 0 failed checks`.
* `ctest --test-dir C:\dgps4-a37\work\a37\build-fix10 --output-on-failure` ->
  `100% tests passed, 0 tests failed out of 201` (log `ctest_fixed.txt`).
* `python tools/rev/fix10_agent43_runtime_bcs_acceptance.py --work
  C:\dgps4-a37\work\a37\a43_work --probe-exe
  C:\dgps4-a37\work\a37\build-fix10\bin\dg_fix10_agent43_runtime_bcs.exe --emit
  C:\dgps4-a37\work\a37\a43_fixed_after.json --gate` -> `rows=26 PASS=26
  MISMATCH=0`, emitted sha256 `2f81cda5...` identical to owner evidence
  (copied to `a43_acceptance_verify.json`).
* `python tools/rev/fix10_agent33_live_capture_probe.py --work
  C:\dgps4-a37\work\a37\a33_work --probe-exe
  C:\dgps4-a37\work\a37\build-fix10\bin\dg_fix10_agent33_live_save_probe.exe
  --emit reports/evidence/fix10/agent37/a33_live_probe_verify.json
  --expect-fixed` -> exit 0, summary `rows=19 pass=19 mismatch=0 verdict=ALL_PASS`.
* `python tests/gameplay/test_bcs_save_codec.py` -> `Ran 76 tests ... OK`.
* `python tools/save/gen_bcs_fixtures.py --check` -> `14 fixtures (checked), 0
  failure(s)`.
* Runtime before/after (`python tools/rev/fix10_agent37_legacy_scan_probe.py
  --bin <dg_runtime.exe> --label <label> --out <json>`):
  * owner `5f5762fb` (pre-wiring): `3/7 PASS -> MISMATCH`; legacy-only active
    entries `[]`.
  * owner `d4901f48` (delivered): `3/7 PASS -> MISMATCH`; legacy-only active
    entries `[]`; trace `de6427b6...` vs control `ad6a86c5...`
    (`runtime_probe_baseline_owner_d4901f48.json`).
  * fixed branch: `7/7 PASS -> PASS`; legacy-only active entries
    `['GameData.sav', 'SystemData.sav']`; legacy-only trace `ad6a86c5...`
    identical to pre-seeded active-root control; legacy sources byte-unchanged
    (`runtime_probe_fixed.json`).
* Original-exe probe rerun: `python
  tools/rev/fix10_agent37_legacy_scan_disasm_probe.py` output sha256
  `35c40a75cd677da66f4cc19a117564003bf3ffbd553f6d59983fc1c4652b5905`, exe sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.

Console-PENDING: no PS4 hardware run was performed; `dg_save_legacy_scan_tests_ps4sim`
only compiles/links the POSIX/PS4 path configuration on host. No original game
binaries or cooked data were committed.

## Handoff / Next steps
* Owner agent-30: review/cherry-pick the two commits on `agent-37/help-fix10`
  (base `d4901f48`) or merge the branch. Touch points beyond new files:
  `src/runtime/bcs_runtime.{h,cpp}`, `src/ps4_app/bcs_persistence.cpp`,
  `tests/ps4_app/CMakeLists.txt`. Owner report/evidence facts are unchanged;
  a43/a33 gates still pass byte-identically after the change.
* PS4 console verification of save-root permissions and legacy-root behavior
  remains PENDING (no hardware). Real DGRS->BCS migration for the nested PS4
  layout (`<save_root>/save`) is still console-PENDING/not wired; the shared
  scan is faithful to the Windows original only (top-level sibling `*.sav`).
* Optional follow-up: wire a host/PS4 `--local-app-data` legacy-migration test
  into `tests/runtime_app` (currently covered by subprocess probe + save tests).
