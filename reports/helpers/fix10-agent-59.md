# fix10 — helper agent-59: independent fixed-tree verification + BcsBootSaveStore version-policy fix

## Summary

Independent verification of owner WIP `5f5762f` (`origin/agent-30/fix10`, base
`a520f1f`) for PS4 BCS save-persistence parity (par07 P07-A/P07-B/P07-D), with
real test runs, an independent original-exe/probe cross-check and a live-capture
comparison. Deliverable: review findings, a concrete fix on branch
`agent-59/help-fix10` for the runtime `BcsBootSaveStore` version policy that the
owner WIP had missed, updated tests, and a deterministic verification script
(`tools/rev/fix10_agent59_verify.py`) plus evidence JSON
(`reports/evidence/fix10/agent59/owner_5f5762f_a43_acceptance.json`).

Scope note: the task brief text for `fix10` mentions movie/audio codec parity,
but the confirmed `fix10` scope per the board claim (owner agent-30) and the
par07 report's fix queue is PS4 save persistence (BCS GVAS/INI vs legacy DGRS)
and P07-D legacy-scan policy. This helper worked that confirmed persistence
scope.

**Headline results on our verified tree (`5f5762f` + helper fix):**

- Owner codec changes in `5f5762f` are correct for the live originals:
  SaveDataVersion has no upper bound, `FileVersion >= 3` is accepted by the
  default loaders, the fresh `GameUserSettings.ini` template is byte-identical
  to the live original capture (2232 B, sha256 `270902ab...`).
- **Fixed on helper branch:** `BcsBootSaveStore` (`src/runtime/bcs_runtime.cpp`)
  still rejected `SaveDataVersion > 3` as Corrupt and rewrote fresh saves with
  `SaveDataVersion=3`. The original writes `1` for fresh SystemData (verified
  `mov dword ptr [rax+0x28], 1` at `0x144dbf86a`), never compares the property,
  and preserves a loaded value. Helper fix: accept any `SaveDataVersion >= 0`,
  preserve the loaded header/version/unknown properties on save, fresh save
  writes `1`, and only an unrecognised GVAS envelope (pre-v3 `FileVersion` or
  foreign `CustomVersionFormat`) sets the conservative overwrite refusal.
- **Still open (HIGH) on owner head:** PS4 `RuntimeEngine`
  (`src/ps4_app/runtime_engine.cpp`) is still on the legacy DGRS
  `PersistenceService` path; the independent agent-43 black-box acceptance
  harness reports **26 rows: 8 PASS / 18 MISMATCH** on our fixed tree (the
  RuntimeEngine rows target `src/ps4_app`, untouched by the helper fix).
- **Still open (MED) on owner head:** the legacy-save scan (P07-D) is documented
  in comments and has IO primitives, but there is no C++ implementation that
  scans/copies legacy `*.sav` files into the active root, and no test for it.

## Findings

### F1 — Owner codec/INI changes verified against originals (PASS)

- `src/save/src/bcs_save.cpp`: the `save_data_version > kCurrentBcsSaveDataVersion`
  refusals were removed in both directions for `BCS_SaveGame` and
  `BCS_SystemSaveGame`; negative values still return `ValidationFailed`.
  Live `GameData` v19 (`29699fef...`, 2190 B), live `SystemData` v1 (`7f28e230...`,
  1866 B, culture `en`) and fixtures `bcs_savegame_future_data_version.sav`
  (v4) / `bcs_savegame_file_version4.sav` (`FileVersion=4`, UE4=522, UE5=0) load
  and re-save byte-exact.
- `src/save/src/gvas.cpp`: `GvasParseOptions{tolerant_version}` mirrors the
  original loader `0x142890130` (`cmp dword ptr [rsp+0x54], 3; jl` at
  `0x1428902f1/0x1428902f6`, second lower-bound `cmp ..., 2; jl` at
  `0x1428903ad`, **no upper-bound compare** in the checked loader window).
  Default file loaders use tolerant mode; strict `parse_gvas(bytes)` still
  refuses `FileVersion != 3` and the package-version floors; `CustomVersionFormat`
  other than 3 is still refused in both modes.
- `src/save/src/bcs_settings_ini.cpp`: fresh template
  `kFreshBcsGameUserSettingsIniLines` has 81 lines joined with CRLF = 2232 bytes,
  sha256 `270902abe92eaaf5378a7158f9aa4eb912e399727af6b3deda603d90e2d2ee5d`,
  4 sections, 72 `key=value` lines — **byte-identical** to the live original
  capture (`reports/evidence/fix10/agent43/original_live_captures.json`).
- `src/save/src/save_io.cpp`: `list_directory` now maps missing path, regular
  file and `ERROR_DIRECTORY` to `ErrorCode::NotFound` (fixes the earlier
  medium bug), and `directory_exists`/`remove_directory` behave as documented.
- Minor doc nit: the header comment in `bcs_save.hpp` cites VA `0x144e0608a`
  for the GameData `SaveDataVersion=19` store; our disassembly of the original
  places that `mov dword ptr [rax+0x28], 0x13` at `0x144e06242` (also
  `0x144e06799`, `0x144e0fc19`, `0x144e10bb1`, `0x144e13740`; the `0x144e0608a`
  address itself decodes as `mov ecx, dword ptr [rbx + 0x258]`). Fix the
  comment address for traceability.

### F2 — HIGH (fixed on helper branch): stale SaveDataVersion policy in `BcsBootSaveStore`

`src/runtime/bcs_runtime.cpp` (used by `src/runtime/runtime_app.cpp` for the
headless/desktop runtime) still had the old behaviour on `5f5762f`:

- `load()` marked any `SaveDataVersion > 3` as `BootSaveStatus::Corrupt` and set
  `refuse_overwrite_newer_`, despite the codec now accepting any version.
- `save()` unconditionally wrote `file.data.save_data_version = 3`
  (`kCurrentBcsSaveDataVersion`), so even a freshly written file was v3 instead
  of the live original's v1, and a loaded higher version would have been
  clamped down to 3.

This contradicts the original exe facts (writer literal 1 at `0x144dbf86a` for
SystemData; 19 for GameData; no comparison on load) and the owner's own codec
change. Helper fix (commit on `agent-59/help-fix10`): no upper bound on load;
loaded header/version/unknown properties preserved on save; fresh save writes
`kFreshBcsSystemSaveDataVersion` (1); `UnsupportedVersion` parse failures (pre-v3
GVAS, foreign `CustomVersionFormat`) keep the conservative `Corrupt` +
refuse-overwrite policy with error text "unsupported BCS_SystemSaveGame header".
Tests updated/extended in `src/save/tests/test_bcs_save.cpp` and
`tests/runtime_app/test_runtime_app.cpp` (high SDV 7/9 accepted + byte-preserved,
FV4 accepted, FV2 refused without overwrite, fresh v1, corrupt recovery v1).

### F3 — HIGH (still open on owner head): PS4 RuntimeEngine not wired to BCS

`src/ps4_app/runtime_engine.cpp` still includes `dg/persistence/service.hpp`
(line 25), resolves `resolve_persistence_paths` and constructs
`PersistenceService` (lines 136, 323-339), saves/loads `Profile`/`Challenge`
via DGRS `save_profile`/`load_profile`/`load_challenge` (lines 452-478). Running
the independent agent-43 black-box harness on our tree (owner `5f5762f` + our
`bcs_runtime` fix) gives:

```
fix10 agent43 runtime acceptance: rows=26 PASS=8 MISMATCH=18
mismatched rows: RT-FRESH-GAMEDATA, RT-FRESH-SYSTEMDATA, RT-FRESH-SYSTEM-SDV,
RT-FRESH-INI, RT-FRESH-NO-DGRS, RT-FRESH-GAMEDATA-SDV, RT-FRESH-SYSTEM-CULTURE,
RT-LIVE-ACCEPT, RT-LIVE-GAMEDATA-PRESERVED, RT-LIVE-SYSTEM-EN,
RT-LIVE-INI-PRESERVED, RT-LIVE-NO-DGRS, RT-LIVE-FLOW-NO-DGRS,
RT-LIVE-FLOW-GAMEDATA, RT-LIVE-FLOW-SYSTEM-EN, RT-LIVE-FLOW-INI-SHAPE,
RT-V4-LOAD, RT-DGRS-SEEDED-POLICY
```

Example observations: fresh run creates no `GameData.sav`/`SystemData.sav`/
`GameUserSettings.ini` and leaves 2 DGRS legacy-layout files; live captures are
not loaded (`has_game_save=0`, `loaded=0`); `bcs_GameData.sav=0` on a DGRS-seeded
root. Evidence committed at
`reports/evidence/fix10/agent59/owner_5f5762f_a43_acceptance.json` (rows,
observations, labels; generated with agent-43's harness from
`origin/agent-43/help-fix10`, which we did not commit to avoid duplicate files
when both helper branches merge).

### F4 — MED (still open on owner head): legacy scan P07-D not implemented

`bcs_paths.hpp`/`bcs_paths.cpp` define `legacy_save_root` (host:
`.../LocalLow/AllianceArts/DrunkenGoddessReflux`; PS4: `<save_root>/save`) and
document the recovered policy from `0x1461b0cf0` (scan only when active root is
missing, copy top-level `*.sav` — never move/delete, roll back by deleting the
active root on copy failure; matching agent-19's correction of agent-46). But
a tree-wide grep shows no consumer: only `save_io.cpp` primitives
(`directory_exists`, `list_directory`, `remove_directory`, `rename_replace`)
were added, with unit tests only for `list_directory`/`paths`. No code performs
the scan/copy/rollback, and no test exercises it. The PS4 `<save_root>/save`
analogue is a port-specific mapping and remains console-PENDING.

### F5 — Independent original-exe check

Original file: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
151,393,064 B, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`
(capstone 5.0.7, pefile 2024.8.26). Re-verified:
`0x1428902f1 cmp dword ptr [rsp + 0x54], 3` / `0x1428902f6 jl 0x142890308`;
`0x1428903ad cmp dword ptr [rsp + 0x54], 2` / `0x1428903b2 jl 0x142890426`;
`0x144dbf86a mov dword ptr [rax + 0x28], 1`; literal 19 stores
`mov dword ptr [rax + 0x28], 0x13` at `0x144e06242` etc. This independently
agrees with agent-19/agent-46 probes and with the owner's policy changes.

## Changes

- `src/runtime/bcs_runtime.cpp` — removed `SaveDataVersion > 3` load refusal;
  preserve loaded `BcsSystemSaveFile` (header, version, unknown props); fresh
  save writes `SaveDataVersion=1`; keep conservative refusal only for
  `UnsupportedVersion` envelope errors; refreshed comments.
- `src/runtime/bcs_runtime.h` — updated recovered-facts comment block.
- `src/save/tests/test_bcs_save.cpp` — `version_and_envelope_refusals` updated
  to the original policy: SaveDataVersion 4/9/19 accepted and preserved,
  negative refused; strict vs tolerant FV4/FV2; package-version floors only in
  strict mode; foreign CustomVersionFormat refused in both modes.
- `tests/runtime_app/test_runtime_app.cpp` — expectations updated to fresh v1 /
  live writer values; high-SDV runtime flow reaches gameplay without rewriting
  the slot (byte-identical v7); new FV2 refusal + corrupt recovery v1 checks.
- `tools/rev/fix10_agent59_verify.py` — deterministic helper verification
  (INI template hash vs live capture; optional original-exe disassembly check).
- `reports/evidence/fix10/agent59/owner_5f5762f_a43_acceptance.json` — a43
  acceptance output on owner `5f5762f` + helper fix.
- `reports/helpers/fix10-agent-59.md` — this report.

Not committed: agent-43 harness files (`tests/ps4_app/test_fix10_agent43_runtime_bcs.cpp`,
`tools/rev/fix10_agent43_runtime_bcs_acceptance.py`, live captures JSON, CMake
entry) — used temporarily for verification only; they live on
`origin/agent-43/help-fix10`.

## Verification

Build (Windows host, MinGW g++ 14.2.0, cmake 3.31.6, ninja):

```
cmake -G Ninja -DCMAKE_BUILD_TYPE=Release -DDG_BUILD_TESTS=ON \
  -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe -S repo -B work/fix10_a59/build
cmake --build work/fix10_a59/build --target dg_save_bcs_tests \
  dg_save_bcs_tests_ps4sim dg_save_tests dg_ps4_runtime_engine_tests \
  dg_persistence_tests dg_playthrough_tests dg_runtime_app_tests \
  dg_ps4_runtime_real_flow_tests dg_ps4_entry_real_flow_tests dg_runtime
```

On owner head `5f5762f` before the helper fix, `dg_save_bcs_tests` failed 5
checks in `version_and_envelope_refusals` (stale tests) and the fresh runtime
wrote SystemData v3. After the helper fix:

| Test | Result |
| --- | --- |
| `dg_save_bcs_tests.exe` | `bcs_save tests: 720 checks, 0 failures` |
| `dg_save_bcs_tests_ps4sim.exe` | `bcs_save tests: 720 checks, 0 failures` |
| `dg_save_tests.exe` | `Tests: 31, Checks: 1186, Failed tests: 0, Failed checks: 0` |
| `dg_runtime_app_tests.exe` | `Summary: 26/26 tests passed, 0 failed checks` |
| `dg_persistence_tests.exe` | `Summary: 25/25 tests passed, 0 failed checks` |
| `dg_playthrough_tests.exe` | `2 test(s) run, 0 failed` |
| `dg_ps4_runtime_engine_tests.exe` | `dg_ps4_runtime_engine_tests: PASS` |
| `dg_ps4_runtime_real_flow_tests.exe` | `all checks passed` |
| `dg_ps4_entry_real_flow_tests.exe` | `dg_ps4_entry_real_flow_tests: PASS` |
| `python -m unittest tests.gameplay.test_bcs_save_codec` | `Ran 74 tests ... OK` |
| `tools/rev/fix10_agent43_runtime_bcs_acceptance.py` (owner tree) | `rows=26 PASS=8 MISMATCH=18` (RuntimeEngine gap) |
| `python tools/rev/fix10_agent59_verify.py` | INI template hash + exe facts PASS |

## Handoff / Next steps

1. Owner a30: merge/cherry-pick the helper fix for `src/runtime/bcs_runtime.{h,cpp}`
   and the updated tests; re-check that `runtime_app` fresh writes now produce
   `SystemData.sav` with `SaveDataVersion=1` and culture, and loaded live v1
   re-saves byte-exact.
2. Owner a30: finish the PS4 `RuntimeEngine` BCS wiring in
   `src/ps4_app/runtime_engine.cpp` (currently DGRS `PersistenceService`); the
   acceptance bar is agent-43's harness at 26/26 with `--gate` rows
   `RT-FRESH-*`, `RT-LIVE-*`, `RT-V4-LOAD`, `RT-DGRS-SEEDED-POLICY`.
3. Owner a30: implement the P07-D legacy scan consumer (active root missing +
   legacy root present, enumerate top-level `*.sav`, copy not move, rollback
   deletes active root on copy failure, legacy files untouched) with host tests;
   PS4 mount path remains console-PENDING.
4. Fix the minor VA annotation `0x144e0608a` -> `0x144e06242` in
   `bcs_save.hpp`, rerun the full suite plus a43 `--gate`, and record console
   verification as pending until tested on hardware.
