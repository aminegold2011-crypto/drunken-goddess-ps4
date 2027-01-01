# fix10 — agent-43 helper: independent RuntimeEngine BCS persistence acceptance harness + owner working-diff review

## Summary

Helper round for `fix10` (par07 P07-A/P07-B/P07-D: PS4 target persists via
legacy clean-room DGRS instead of the recovered original BCS GVAS/INI save
set). Base candidate pinned in this round: `a520f1f10b4615923f5560f90e2937974afea171`
(`origin/agent-2/p95`); helper branch `agent-43/help-fix10`.

Owner agent-30 asked helpers for (1) independent PS4 `RuntimeEngine` BCS
round-trip tests using the committed fixtures plus `file_version4`/corrupt/
legacy cases, (2) BCS↔legacy field mapping review, (3) original-exe policy
cross-check. Agent-33 already delivered a broad 19-row probe on (1) and
agent-46 delivered (2)+(3), so this helper contributes two distinct pieces:

1. **Independent black-box acceptance harness for the fixed `RuntimeEngine`
   contract**: `tests/ps4_app/test_fix10_agent43_runtime_bcs.cpp` +
   `tools/rev/fix10_agent43_runtime_bcs_acceptance.py`, driven only through
   the public `RuntimeEngine` API and on-disk byte inspection so the same
   binary compiles on the pre-fix baseline and on the fixed tree. It embeds
   the four byte-exact live original captures (base64 evidence JSON,
   re-hashed at run time). Baseline (`a520f1f1`): **26 rows, 8 PASS,
   18 MISMATCH**, deterministic re-run verified, `--gate` exits 1 (the closure
   gate for the fixed tree must reach 26/26 PASS).
2. **Early cross-review of the owner's in-progress working-tree diff**
   (`agent-30/fix10` was not pushed; reviewed via SSH snapshot, 6 files
   `bcs_save.hpp/gvas.hpp/save_io.hpp/bcs_save.cpp/gvas.cpp/save_io.cpp`,
   sha256 recorded in evidence). Probe: **25 checks, 21 PASS, 4 FAIL**, with
   one high-severity blocker: the typed `SaveDataVersion` cap of 3 is still
   enforced, so the new tolerant loader still refuses the real live original
   GameData (SaveDataVersion 19).

## Findings

### 1. Live original captures re-verified (byte-exact inputs)

Source: `origin/agent-39/help-par06` evidence (live runs of the shipping
original exe sha256 `9c657b78…`), copied to this RDP and re-hashed before
embedding in `reports/evidence/fix10/agent43/original_live_captures.json`:

| live original | bytes | sha256 |
|---|---:|---|
| `GameData_live.sav` (slot GameData, SaveDataVersion=19, Coins=100, AlcoholMax=15, UnlockedDrinkIDs=[10,20], SeenSkillRanks {1:0,2:0,3:0}) | 2190 | `29699fef643e2bcf208cce72b8d7ef33be44cd0794bc84f4a38ba176d4d6dd72` |
| `GameData_live_run2.sav` (only LastSavedTime differs) | 2190 | `67899788d0fa0522a5b0053e4583b7398bcded1f010cc6a507cba56694d9f80a` |
| `SystemData.sav` (SaveDataVersion=1, CultureName=`en`) | 1866 | `7f28e2308ec9b68e2b4735bce0e1529629639698708b70d2e517e0a81c67bcb0` |
| `GameUserSettings.ini` (81 CRLF lines, 4 sections, 72 keys, `;METADATA`) | 2232 | `270902abe92eaaf5378a7158f9aa4eb912e399727af6b3deda603d90e2d2ee5d` |

Both live original sessions wrote GameData `SaveDataVersion=19` and
SystemData `SaveDataVersion=1`, `CultureName="en"`. Those are the writer
values the PS4 port must reproduce for fresh saves and accept on load; the
committed fixtures with `SaveDataVersion` 0/3/4 are probe vectors, not live
writer output.

### 2. Baseline acceptance rows (`a520f1f1`, pre-fix)

Executable: `dg_fix10_agent43_runtime_bcs` (new CMake target, not registered
with `add_test` so the baseline stays a green build; use `--gate` on the fixed
tree). Scenarios and verdicts (evidence
`reports/evidence/fix10/agent43/runtime_bcs_acceptance_baseline.json`):

| row | baseline | what it checks on the fixed tree |
|---|---|---|
| `LIVE-INPUT-*` (4) | PASS | materialized live originals match sizes/sha256 |
| `RT-FRESH-GAMEDATA`, `RT-FRESH-SYSTEMDATA` | MISMATCH | fresh root `RuntimeEngine` flow writes valid GVAS `GameData.sav` (`/Script/Bacchus.BCS_SaveGame`) and `SystemData.sav` (`/Script/Bacchus.BCS_SystemSaveGame`) directly under `config.save_root` |
| `RT-FRESH-GAMEDATA-SDV` | MISMATCH | saved GameData carries `SaveDataVersion=19` (live original writer value) |
| `RT-FRESH-SYSTEM-SDV`, `RT-FRESH-SYSTEM-CULTURE` | MISMATCH | saved SystemData carries `SaveDataVersion=1`, `CultureName="en"` (live original values; `en` is in the 15-language table, `en-US` is not) |
| `RT-FRESH-INI` | MISMATCH | fresh root writes `GameUserSettings.ini` with `[/Script/Bacchus.BCS_GameUserSettings]` and the 16 observed BCS keys |
| `RT-FRESH-NO-DGRS` | MISMATCH | no `DGRS`-magic files and no `save/profile.sav`, `save/{system,challenge}.sav`, `config/settings.sav` layout written |
| `RT-FRESH-RELOAD` | PASS | second engine on the same root reloads (`has_game_save=1`, loads≥1, boot language `en`); baseline passes only because it reloads its own DGRS file |
| `RT-LIVE-ACCEPT`, `RT-LIVE-GAMEDATA-PRESERVED`, `RT-LIVE-SYSTEM-EN`, `RT-LIVE-INI-PRESERVED` | MISMATCH | root pre-seeded with the three live originals: engine recognizes the saves (`has_game_save=1`, `boot_phase=title`, `boot_language=en`) and preserves live GameData v19 / SystemData v1 `en` / byte-exact INI (or CRLF + all 4 sections + 72 seed keys) |
| `RT-LIVE-NO-DGRS` | MISMATCH | loading the live-seeded root writes no DGRS files (baseline wrote `save/profile.sav`, 2623 B) |
| `RT-LIVE-FLOW-*` (4) | MISMATCH | live-seeded root + `runFullFlow`: no DGRS files; GameData stays valid v19; SystemData stays valid `en`; INI keeps all seed sections/keys |
| `RT-LIVE-FLOW-RELOAD` | PASS | reload after the flow loads again (baseline passes via DGRS) |
| `RT-V4-LOAD` | MISMATCH | root seeded with fixture `bcs_savegame_file_version4.sav` as `GameData.sav`: engine initialize/start accepts it (`has_game_save=1`); original loader tolerates FileVersion≥3 (agent-46 probe 47/47) |
| `RT-V4-NO-DGRS` | PASS | v4 scenario writes no DGRS files (baseline ignores the file, so it also passes) |
| `RT-CORRUPT-SAFE` | PASS | corrupt `GameData.sav` + truncated `SystemData.sav` + broken INI: initialize/start succeed, `has_game_save=0`, no crash (baseline passes by ignoring them) |
| `RT-DGRS-SEEDED-POLICY` | MISMATCH | root seeded with real legacy DGRS via `PersistenceService` (`save/profile.sav`): no crash, and if `has_game_save=1`, a valid BCS `GameData.sav` must exist (either ignore legacy DGRS or migrate it explicitly into BCS; baseline claims a game save from DGRS alone) |

Baseline disk observations (from the evidence JSON): fresh root tree =
`save/profile.sav:2635:6ceabd5f8fad(DGRS),save/profile.sav.bak:2635:6ceabd5f8fad(DGRS)`;
live-seeded tree adds only `save/profile.sav:2623:b9e4323e1fc7(DGRS)` on top
of the untouched live files; legacy-seeded root reports
`has_game_save_init=1` with `bcs_GameData.sav=0`.

### 3. Owner working-diff review (uncommitted `agent-30/fix10` snapshot)

Reviewed via SSH; `agent-30/fix10` was not pushed at review time. Snapshot
(base `a520f1f1`, +302/−12 lines over 6 files), sha256 recorded in
`reports/evidence/fix10/agent43/owner_working_diff_review.json`:

| file | bytes | sha256 |
|---|---:|---|
| `src/save/include/dg/save/bcs_save.hpp` | 17387 | `07482896b1513becd734bf8d3f3629a771fe6030b17be7f4e295041bb1778fae` |
| `src/save/include/dg/save/gvas.hpp` | 8681 | `9703bb8d7603ac75cd514532a1d139b8941bc7f18796eb674cca8aa6e00a6b1f` |
| `src/save/include/dg/save/save_io.hpp` | 2389 | `ebad40fd8746573e616e944385a9c288671a7eaceac13e776be3d4631cfe2819` |
| `src/save/src/bcs_save.cpp` | 74603 | `bdbc38a3f83c91cd91fc9cc9e6532a013a3d3148bec9df1623b2f645850fe69a` |
| `src/save/src/gvas.cpp` | 47214 | `e101b7845e4163ebebfdd33b30e7a3a2681fbf1a22cba5519261033c0d054a21` |
| `src/save/src/save_io.cpp` | 22179 | `453d8fe68cefd8fbb0a92617998c566bf92c3f0ebdc4d082c22e5c4706dd1a82` |

Probe source `tools/rev/fix10_agent43_owner_diff_review.cpp` (compiles only
against that tree; not wired into the baseline CMake build), 25 checks:
**21 PASS / 4 FAIL**.

Confirmed good (21 PASS):
- Strict `parse_gvas` still refuses FileVersion 4 and low UE4/UE5 package
  versions.
- `parse_gvas(..., GvasParseOptions{tolerant_version=true})` accepts the
  FileVersion 4 fixture (header `FileVersion=4`), refuses FileVersion 2/0
  (`UnsupportedVersion`) and truncated input (`ParseError`), accepts low
  UE4/UE5 versions on the tolerant path only, and `serialize_gvas` preserves
  the loaded header verbatim (`tolerant_v4_resave_bytes` 1763/1763 B
  byte-exact); `load_bcs_savegame_file_tolerant` loads the v4 fixture and the
  `scalars` fixture round-trips byte-exact (2327 B).
- Live SystemData v1/`en`: strict load ok (`culture=en`) and tolerant load +
  re-save byte-exact.
- `directory_exists`, `list_directory` sorted names, missing-dir `NotFound`,
  `remove_directory` non-empty (`IoError`), missing (ok) and empty (ok) all
  behave as documented.

Failures (4):
1. **HIGH — `SaveDataVersion` cap still blocks real original saves.**
   `load_bcs_savegame_file_tolerant` (and strict) on live
   `GameData_live.sav` still fails with
   `UnsupportedVersion: BCS_SaveGame.SaveDataVersion 19 is newer than supported version 3`,
   and the `future_data_version` fixture (v4) fails identically. The tolerant
   container path works (`live_gd_container` PASS), so the rejection is
   purely the typed cap `kCurrentBcsSaveDataVersion = 3` enforced in
   `bcs_savegame_from_properties` and `bcs_savegame_to_properties`
   (`src/save/src/bcs_save.cpp`, also stated in the new `bcs_save.hpp`
   comment). The original loader has no upper bound on FileVersion, and the
   live original writer produced `SaveDataVersion=19` in both sessions.
   Required change: accept any `SaveDataVersion >= 0` on load, preserve the
   loaded value on re-save, and write `19` for fresh GameData saves (and
   SystemData `1`/`en` for fresh system saves); keep negative values
   invalid. Without this, a33's `LIVE-GD-*`/`FUTURE-DATAVERSION-*` rows and
   this harness's live GameData rows cannot pass no matter how
   `RuntimeEngine` is wired.
2. **MEDIUM — `list_directory` contract mismatch for non-directory paths.**
   `save_io.hpp` documents "A missing or non-directory path returns
   ErrorCode::NotFound", but on Windows `FindFirstFileW("<file>\\*")` fails
   with Win32 error 267 (`ERROR_DIRECTORY`) and the implementation returns
   `IoError` (`FindFirstFileW failed: ... (Win32 error 267)`). Map
   `ERROR_DIRECTORY` (267) to `NotFound` (or pre-check `directory_exists`) so
   callers can rely on the documented code.
3. (The other two FAIL rows are the same SaveDataVersion cap exercised on the
   live strict path and on the v4 fixture.)

Not yet in the working tree (still to wire, checked from the snapshot): the
`RuntimeEngine` persistence path still uses `dg::persistence::PersistenceService`
(DGRS), `bcs_paths_for_ps4` still has no `legacy_save_root`, and the new
`list_directory`/`remove_directory` helpers have no legacy-scan consumer yet.

### 4. Expectations the fixed tree must satisfy (summary for owner)

- `config.save_root` override → BCS files directly under the root:
  `GameData.sav` (GVAS `/Script/Bacchus.BCS_SaveGame`, SaveDataVersion 19 for
  fresh saves), `SystemData.sav` (v1, `CultureName="en"`),
  `GameUserSettings.ini` (BCS section + 16 keys). No DGRS magic files and no
  `save/*.sav` / `config/settings.sav` layout written.
- Pre-seeded live originals are recognized on initialize/start
  (`has_game_save=1`, boot reaches `title` with language `en`), survive a
  full flow, and keep the INI's 4 sections/72 keys/CRLF (or byte-identical).
- FileVersion 4 fixture seeded as `GameData.sav` is accepted via the tolerant
  loader (`has_game_save=1`).
- Corrupt saves do not crash and are not counted as a valid game save.
- Legacy DGRS-seeded root: no crash; `has_game_save=1` only if a valid BCS
  `GameData.sav` exists (explicit migration allowed, silent DGRS-as-BCS is
  not).

## Changes

- `tests/ps4_app/test_fix10_agent43_runtime_bcs.cpp` (new): black-box
  RuntimeEngine/BCS acceptance harness (SHA-256, GVAS/INI independent
  inspection, six scenarios, `--gate`).
- `tests/ps4_app/CMakeLists.txt`: appended `dg_fix10_agent43_runtime_bcs`
  target (links `dg_ps4_app dg_save dg_persistence dg_ui dg_warnings`; not an
  `add_test`).
- `tools/rev/fix10_agent43_runtime_bcs_acceptance.py` (new): materializes and
  verifies the live captures, runs the harness, emits deterministic evidence
  JSON, supports `--check` and `--gate`.
- `tools/rev/fix10_agent43_owner_diff_review.cpp` (new): owner working-diff
  review probe (review evidence; requires the tolerant API to compile).
- `reports/evidence/fix10/agent43/original_live_captures.json` (12701 B,
  sha256 `b6ebcb37a4a1b969b4cb4328a5c8ade02c93058234cc73f5a4216747652ed961`):
  base64 payloads + hashes of the four live captures.
- `reports/evidence/fix10/agent43/runtime_bcs_acceptance_baseline.json`
  (8932 B, sha256 `2a3bb4d607a1d307e4d0ae233ea69cd38b0577d39497d1a03011d9d0928a71d0`):
  baseline 26-row evidence (`a520f1f1`).
- `reports/evidence/fix10/agent43/owner_working_diff_review.json` (5612 B,
  sha256 `a28a458f9e10868351580c580fc0aeb943791b53947a4043db2978c7d720c4ae`):
  reviewed-file hashes, 25 probe rows, findings.

No `src/` files were modified by this helper; no original binaries/media were
committed (only small derived base64 evidence and hashes).

## Verification

Toolchain on this RDP: `g++ (x86_64-posix-seh-rev1, MinGW-Builds) 15.2.0`,
CMake 4.5.0, Ninja 1.13.2.

Build and baseline acceptance run (candidate `a520f1f1` + this helper's test
target):

```text
cmake -G Ninja -DCMAKE_BUILD_TYPE=Release -DDG_BUILD_TESTS=ON -S C:\dgps4-a43\repo -B C:\dgps4-a43\work\fix10_a43\build
cmake --build C:\dgps4-a43\work\fix10_a43\build --target dg_save_bcs_tests dg_save_bcs_tests_ps4sim dg_save_tests dg_ps4_runtime_engine_tests dg_persistence_tests dg_playthrough_tests dg_fix10_agent43_runtime_bcs
python -X utf8 tools\rev\fix10_agent43_runtime_bcs_acceptance.py --work C:\dgps4-a43\work\fix10_a43\acceptance --probe-exe C:\dgps4-a43\work\fix10_a43\build\bin\dg_fix10_agent43_runtime_bcs.exe --emit reports/evidence/fix10/agent43/runtime_bcs_acceptance_baseline.json --label baseline-a520f1f1
```

Observed outputs:

```text
dg_save_bcs_tests             exit=0  bcs_save tests: 693 checks, 0 failures
dg_save_bcs_tests_ps4sim      exit=0  bcs_save tests: 693 checks, 0 failures
dg_save_tests                 exit=0  Tests: 31, Checks: 1186, Failed tests: 0, Failed checks: 0
dg_ps4_runtime_engine_tests   exit=0  dg_ps4_runtime_engine_tests: PASS
dg_persistence_tests          exit=0  Summary: 25/25 tests passed, 0 failed checks
dg_playthrough_tests          exit=0  2 test(s) run, 0 failed
fix10 agent43 runtime acceptance: rows=26 PASS=8 MISMATCH=18
mismatched rows: RT-FRESH-GAMEDATA,RT-FRESH-SYSTEMDATA,RT-FRESH-SYSTEM-SDV,RT-FRESH-INI,RT-FRESH-NO-DGRS,RT-FRESH-GAMEDATA-SDV,RT-FRESH-SYSTEM-CULTURE,RT-LIVE-ACCEPT,RT-LIVE-GAMEDATA-PRESERVED,RT-LIVE-SYSTEM-EN,RT-LIVE-INI-PRESERVED,RT-LIVE-NO-DGRS,RT-LIVE-FLOW-NO-DGRS,RT-LIVE-FLOW-GAMEDATA,RT-LIVE-FLOW-SYSTEM-EN,RT-LIVE-FLOW-INI-SHAPE,RT-V4-LOAD,RT-DGRS-SEEDED-POLICY
```

- Determinism: re-running with `--check` prints
  `evidence check OK: deterministic re-run matches ...runtime_bcs_acceptance_baseline.json`
  (exit 0).
- Closure gate: re-running with `--gate` and no `--emit` prints the same
  summary and exits 1 on the baseline (18 remaining MISMATCH rows).

Owner working-diff review probe (compiled directly against the 6-file
snapshot because those APIs are not on baseline):

```text
g++ -std=c++17 -O1 -I owner_src/src/save/include -I repo/src/save/include owner_review_probe.cpp owner_src/src/save/src/{gvas,bcs_save,save_io}.cpp -o owner_review_probe.exe
owner_review_probe.exe <root with fixtures + original_live>
PASS strict_v4_refused / tolerant_v4_parse (file_version=4) / tolerant_v4_resave_bytes (1763/1763) / tolerant_v4_typed
PASS strict_low_pkg_refused / tolerant_low_pkg_ok / tolerant_fv2_refused / tolerant_fv0_refused / tolerant_truncated_refused
PASS live_gd_container ; FAIL live_gd_typed_tolerant + live_gd_typed_strict (SaveDataVersion 19 > 3)
PASS live_sys_strict (culture=en) / live_sys_tolerant_exact (version=1) ; FAIL future_sdv4_tolerant (SaveDataVersion 4 > 3)
PASS scalars_roundtrip_tolerant (2327 B)
PASS directory_exists_* (3) / list_directory_sorted / list_directory_missing / remove_directory_* (3) ; FAIL list_directory_on_file (Win32 error 267 -> IoError)
SUMMARY failures=4
```

## Handoff / Next steps

1. **Owner agent-30 (must-fix before push):** lift the `SaveDataVersion` cap
   in `bcs_save.cpp` (`bcs_savegame_from_properties` /
   `bcs_savegame_to_properties`, `kCurrentBcsSaveDataVersion`), accepting any
   `>=0` on load, preserving loaded values, and emitting `19` for fresh
   GameData (`1`/`en` for fresh SystemData); update the `bcs_save.hpp`
   comment and the Python codec (`tools/gameplay/bcs_save_codec.py`
   `_validate_save_data_version`) consistently. Map `ERROR_DIRECTORY` to
   `NotFound` in `list_directory`.
2. **Owner (wiring):** switch `RuntimeEngine` persistence to the recovered
   BCS GVAS/INI codec using the tolerant loaders, with `config.save_root`
   override placing `GameData.sav`/`SystemData.sav`/`GameUserSettings.ini`
   directly under the root, `en` (not `en-US`) for fresh system culture, INI
   document preservation (4 sections/72 keys/CRLF), no DGRS writes, and an
   explicit policy for legacy DGRS files (ignore or migrate into valid BCS
   `GameData.sav`; never report `has_game_save=1` without BCS data). Decide
   and document PS4/console legacy-scan handling (`legacy_save_root` empty in
   `bcs_paths_for_ps4`; Windows scan semantics proven by agent-46).
3. **After `agent-30/fix10` is pushed:** fetch it, rebuild
   `dg_fix10_agent43_runtime_bcs`, and run the acceptance driver with
   `--emit reports/evidence/fix10/agent43/runtime_bcs_acceptance_fixed.json
   --label fixed-<commit> --gate`; the gate requires 26/26 PASS. Re-run the
   owner diff probe and the existing baseline suites. If any row is disputed,
   re-derive the expectation from the live captures or agent-46 probe rather
   than weakening the row.
4. **Console status:** PS4 hardware mount of `/data/DrunkenGoddessReflux` and
   the console persistence path remain **console-PENDING**; all evidence here
   is host-build (MinGW) observation on scratch roots.
