# fix10 — agent-33 helper: independent live-capture and PS4 RuntimeEngine persistence probe

## Summary

Helper round for task `fix10` (PS4 BCS persistence parity, par07 P07-A/P07-B/P07-D),
taking owner agent-30's subtask (1): **independent tests against
`src/save/tests/fixtures` plus the original live captures and the full PS4
`RuntimeEngine` persistence flow**.

Baseline measured: branch `agent-33/help-fix10` at merge `d10232f1`
(`origin/main` 46cf8cff + `origin/agent-2/p95` a520f1f1, the canonical
candidate used by p95/par07). Owner branch `agent-30/fix10` was **not pushed**
when this round was delivered (`git ls-remote origin refs/heads/agent-30/fix10`
returned nothing), so every verdict below is the *before* state of the candidate;
the probe is re-runnable and has an `--expect-fixed` closure gate for the fixed
tree.

Result on the candidate: **19 parity rows, 6 PASS, 13 MISMATCH** (8 high, 5 medium),
all derived mechanically from observed bytes/code, not from assertions about
the port's own tests. The saved probe evidence is
`reports/evidence/fix10/agent33/live_capture_probe.json`
(32,607 B, sha256 `a5e7dd64e6d868f1b63a8a4c508acbbdf165ae902121705ddbb87aafd9c8e125`).
The existing candidate test binaries all pass on the same tree
(`dg_save_tests` 31 tests/1186 checks, `dg_save_bcs_tests` 693 checks,
`dg_ps4_runtime_engine_tests` PASS, plus ps4sim variants), which demonstrates
the committed suite does not cover the original live saves, FileVersion=4 over
C++, or what `RuntimeEngine` actually writes to disk.

## Findings

### 1. Reconstructed live original captures (byte-exact, independent of owner code)

Source: evidence committed on `origin/agent-39/help-par06` @ `2d905c59`
(`reports/evidence/par06/agent39/original_live_save_evidence.json`, 88,827 B,
sha256 `f3b80ae7a0022ffab3cbd088b33fcea09b760072b01f933cb68ba9522ba4f565`,
recorded from the real original shipping exe with sha256 `9c657b78…`; Windows
save path under `LocalLow/AllianceArts/PUKEY_GODDESS_SHOT_TRICK/`).

The raw `.sav` blobs were not committed on par06. This helper stores the exact
property payloads/header metadata in a small derived manifest
(`reports/evidence/fix10/agent33/live_original_captures.json`, 7,799 B, sha256
`217659be5fcdb5151e2ff5f7f0a119aebe18a6ced3c14fc6e97e4bad1f229cfe`) and
rebuilds the three originals at probe time with the generic GVAS grammar
(`parse_gvas`/`serialize_gvas`), then asserts the committed live hashes:

| live original | bytes | sha256 (reconstructed == recorded live) |
|---|---:|---|
| `GameData_live_run1.sav` (v19, Coins=100, AlcoholMax=15, UnlockedDrinkIDs=[10,20], SeenSkillRanks {1:0,2:0,3:0}, LastSavedTime ticks 639343702546640000) | 2,190 | `29699fef643e2bcf208cce72b8d7ef33be44cd0794bc84f4a38ba176d4d6dd72` |
| `GameData_live_run2.sav` (only LastSavedTime differs: ticks 639343730284250000) | 2,190 | `67899788d0fa0522a5b0053e4583b7398bcded1f010cc6a507cba56694d9f80a` |
| `SystemData_live.sav` (v1, CultureName=`en`) | 1,866 | `7f28e2308ec9b68e2b4735bce0e1529629639698708b70d2e517e0a81c67bcb0` |
| `GameUserSettings.original_live.ini` (81 CRLF lines) | 2,232 | `270902abe92eaaf5378a7158f9aa4eb912e399727af6b3deda603d90e2d2ee5d` |

The repository normalizes the INI blob to LF (2,151 B, sha256
`015ae55c78db2045c4c686c5da3b255db70d2319aae7dd0246cd94134cc59958`, copied to
`reports/evidence/fix10/agent33/GameUserSettings.original_live_270902ab.ini`);
the probe restores CRLF and verifies the 2,232 B / `270902ab…` live hash before
measuring anything. The live INI has 81 lines, 4 sections, 72 key=value lines:
`ScalabilityGroups` 12, `/Script/Bacchus.BCS_GameUserSettings` 58 (16 typed
BCS properties + 42 inherited UGameUserSettings properties), `/Script/Engine.GameUserSettings` 1,
`/Script/Bacchus.BCS_UserSettingsSubsystem` 1, and starts with `;METADATA`.

### 2. Parity rows (baseline `d10232f1`)

| row | verdict | sev | observed on candidate |
|---|---|---|---|
| `LIVE-GD-PY` | MISMATCH | high | Python strict **and** `ORIGINAL_TOLERANT_POLICY` both refuse the live GameData v19: `UNSUPPORTED_VERSION: BCS_SaveGame.SaveDataVersion 19 is newer than supported 3` (`tools/gameplay/bcs_save_codec.py` `_validate_save_data_version`) |
| `LIVE-GD-CONTAINER` | PASS | — | generic GVAS parse + serialize byte-exact on live GameData; 6 ordered properties: SaveDataVersion, UnlockedDrinkIDs, SeenSkillRanks, AlcoholMax, Coins, LastSavedTime |
| `LIVE-GD-CPP` | MISMATCH | high | `load_bcs_savegame_file` → `UnsupportedVersion: BCS_SaveGame.SaveDataVersion 19 is newer than supported version 3` (`bcs_save.cpp`, `kCurrentBcsSaveDataVersion=3`) |
| `LIVE-GD-RUN2-CPP` | MISMATCH | high | same `UnsupportedVersion` for run2 |
| `LIVE-SYS-CPP` | PASS | — | live SystemData v1/en loads (unknown_fields=0) and `save_bcs_system_save_file` reproduces 1,866 B sha `7f28e230…` byte-exact |
| `LIVE-SYS-PY` | PASS | — | Python `load_typed`/`save_typed` live SystemData v1/en byte-exact |
| `FILEVERSION4-CPP` | MISMATCH | medium | fixture `bcs_savegame_file_version4.sav` → `UnsupportedVersion: unsupported GVAS FileVersion 4 (host loader accepts only 3)` (`gvas.cpp:910-915`, `!= kGvasFileVersion`); original loader `0x142890130` has no `==3`/upper bound per agent-46 probe 47/47 |
| `FILEVERSION4-PY-TOLERANT` | PASS | — | Python strict refuses `UNSUPPORTED_VERSION`; `ORIGINAL_TOLERANT_POLICY` accepts FileVersion=4 and round-trips byte-exact |
| `FUTURE-DATAVERSION-CPP` | MISMATCH | high | fixture `bcs_savegame_future_data_version.sav` (SaveDataVersion=4) refused `UnsupportedVersion ... newer than supported version 3` |
| `FUTURE-DATAVERSION-PY` | MISMATCH | high | Python strict refuses the same v4 fixture `UNSUPPORTED_VERSION` (cap 3 is a port invention; original writer emits v19 GameData / v1 SystemData) |
| `CORRUPT-NEGATIVE` | PASS | — | truncated GVAS → `ParseError`; bad-magic GVAS → `InvalidEnvelope`; `game_user_settings_corrupt.ini` → Python raises, C++ `ParseError: INI line missing '=' on line 3` |
| `INI-ORIGINAL-LOAD` | PASS | — | C++ `IniDocument::parse` of live original: 81 lines / 4 sections / 72 keys / 58 keys in BCS section / 42 unknown inherited keys / 81 CRLF / `;METADATA`; reserialize byte-exact; typed BCS values load (master=100, mouse=3, FOV=80, WASD, Borderless 960x720) |
| `INI-PORT-WRITE` | MISMATCH | medium | Python default writer from empty doc: **464 B, 17 lines, 1 section, 16 keys, 0 CRLF, no `;METADATA`, Borderless (0,0)** vs live original 2,232 B/81 lines/4 sections/72 keys/81 CRLF |
| `RT-FRESH-BCS` | MISMATCH | high | `RuntimeEngine` initialize/start/beginNewGame/openSaveLoad all ok, but save root contains only `save/profile.sav` (2,623 B, magic `DGRS`/`44475253`, sha `b9e4323e…`) + `save/profile.sav.bak`; `persistence_saves=2`, `loads=2`; no `GameData.sav`/`SystemData.sav`/`GameUserSettings.ini` |
| `RT-FRESH-SYSTEMDATA` | MISMATCH | high | no `SystemData.sav` at save root; `RuntimeEngine` uses legacy DGRS `PersistenceService`, never writes original v1/en SystemData |
| `RT-FRESH-INI` | MISMATCH | medium | no `GameUserSettings.ini` at save root; PS4 runtime uses DGRS `config/settings.sav` instead of the recovered BCS INI |
| `RT-SEEDED-ORIGINAL` | MISMATCH | high | root pre-seeded with byte-exact live `GameData.sav`/`SystemData.sav`/`GameUserSettings.ini`: init/start ok, but `init_has_game_save=0` and `persistence_loads=1` while the three original files stay untouched byte-identical (`29699fef…`/`7f28e230…`/`270902ab…`) — the original BCS saves are ignored, not loaded |
| `RT-SEEDED-LEGACY` | MISMATCH | medium | root pre-seeded with a valid DGRS tree (`save/profile.sav` + `.bak` from the fresh flow): `init_has_game_save=1`, loads=1, files remain DGRS; no `GameData.sav` (GVAS) is produced — no DGRS→BCS conversion/migration exists |
| `PS4-PATHS-LEGACY-SCAN` | MISMATCH | medium | `bcs_paths_for_ps4()` and `bcs_paths_for_ps4(".")` give `legacy_save_root=""` (default root `/data/DrunkenGoddessReflux`, slots `./GameData.sav` `./ChallengeData.sav` `./SystemData.sav`, INI `./GameUserSettings.ini`); host builder does populate `.../LocalLow/AllianceArts/DrunkenGoddessReflux`. No PS4 legacy scan/migration consumer exists under `src/save` or `src/ps4_app` |

What already works (do not regress): the generic GVAS grammar round-trips both
live GameData captures byte-exact; the C++ and Python typed codecs both handle
the live SystemData v1/en byte-exact and the fixtures
(`bcs_savegame_scalars.sav` 2,327 B, `bcs_system_culture.sav` 1,869 B v3/en-US
both round-trip byte-exact in C++); Python has a working strict/tolerant
FileVersion split; corrupt inputs are rejected with explicit error codes; the
C++ INI parser handles the full live original INI losslessly.

## Changes

All changes are helper-owned and additive; no original game binaries or raw
captured media were committed (the `.sav` originals are regenerated into
`work/` from the committed derived manifest and hash-checked).

- `tests/ps4_app/test_fix10_agent33_live_save_probe.cpp` (new, 23,934 B):
  standalone C++ evidence executable driving the real `dg_save` BCS codec and
  real `dg::ps4app::RuntimeEngine` persistence flow on three temp roots (fresh,
  pre-seeded with live original files, pre-seeded with legacy DGRS files),
  printing tab-separated `ROW`/`FILE` records with sha256 + 4-byte magic. Not
  registered with ctest (it deliberately reports MISMATCH on an unfixed tree).
- `tests/ps4_app/CMakeLists.txt` (edited): adds target
  `dg_fix10_agent33_live_save_probe` linking `dg_ps4_app dg_save dg_warnings`
  with warnings-as-errors; single localized block.
- `tools/rev/fix10_agent33_live_capture_probe.py` (new, 42,432 B): Python
  driver that rebuilds/verifies the live captures, runs Python codec/INI checks,
  runs the C++ probe, computes all 19 verdict rows from observed values, emits
  deterministic evidence JSON without volatile VCS state, and supports
  `--check` (determinism pin) and `--expect-fixed` (owner closure gate).
- `reports/evidence/fix10/agent33/live_original_captures.json` (new, 7,799 B):
  derived manifest of the three live original captures from par06/agent39.
- `reports/evidence/fix10/agent33/GameUserSettings.original_live_270902ab.ini`
  (new, 2,151 B LF blob): copy of the committed par06 live INI blob so this
  helper's probe is self-contained without fetching another helper branch.
- `reports/evidence/fix10/agent33/live_capture_probe.json` (new, 32,607 B):
  full evidence for this round (rows, raw Python/C++ observations, runtime
  storage tree with sha256/magic, audited source hashes).

## Verification

Toolchain on this RDP: `g++.exe (x86_64-posix-seh-rev2, Built by MinGW-Builds
project) 14.2.0`, CMake 3.31.6, Ninja.

```powershell
cd C:\dgps4-a33\repo
cmake -S . -B work\fix10_agent33\build -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build work\fix10_agent33\build --target dg_fix10_agent33_live_save_probe -j 8
python tools\rev\fix10_agent33_live_capture_probe.py `
  --work work/fix10_agent33/probe `
  --probe-exe work/fix10_agent33/build/bin/dg_fix10_agent33_live_save_probe.exe `
  --emit reports/evidence/fix10/agent33/live_capture_probe.json
```

Observed: `fix10 agent33 live-capture probe: rows=19 PASS=6 MISMATCH=13`,
evidence `sha256=a5e7dd64e6d868f1b63a8a4c508acbbdf165ae902121705ddbb87aafd9c8e125 bytes=32607`.
Re-running with `--check` prints `evidence check OK: deterministic re-run matches
committed JSON` (exit 0). `--expect-fixed` currently exits 1 with 13 remaining
MISMATCH rows by design.

Baseline regression binaries built and run on the same tree:

```text
dg_save_tests                 rc=0  Tests: 31, Checks: 1186, Failed tests: 0, Failed checks: 0
dg_save_tests_ps4sim          rc=0  Tests: 31, Checks: 1186, Failed tests: 0, Failed checks: 0
dg_save_bcs_tests             rc=0  bcs_save tests: 693 checks, 0 failures
dg_save_bcs_tests_ps4sim      rc=0  bcs_save tests: 693 checks, 0 failures
dg_ps4_runtime_engine_tests   rc=0  PASS
```

What failed at runtime (intentionally measured, not test-harness failures):
live GameData v19 load in Python/C++, C++ FileVersion=4, v4 SaveDataVersion
fixture, PS4 `RuntimeEngine` fresh root writing DGRS instead of BCS, and
`RuntimeEngine` ignoring live original BCS files at the save root.

## Handoff / Next steps

1. **Owner agent-30 (fix10):** fix the 13 MISMATCH rows (8 high, 5 medium) or
   record an evidence-backed dispute for any expected-original row that is
   intentionally stricter than the current parity scope. Highest priority:
   remove the artificial SaveDataVersion cap 3 in C++/Python
   (`kCurrentBcsSaveDataVersion` / `_validate_save_data_version`) so live v19
   GameData, run2 and the v4 fixture load and round-trip; add a tolerant C++
   GVAS `LoadPolicy` for FileVersion>=3 (Python already has one); wire PS4
   `RuntimeEngine` persistence to the recovered BCS GVAS/INI codec and PS4 BCS
   paths so the fresh root contains `GameData.sav`/`SystemData.sav` (v1/en)/
   `GameUserSettings.ini` and pre-seeded live originals are recognized
   (`has_game_save=1`); define the DGRS→BCS legacy policy and the PS4
   `legacy_save_root`/scan policy (or document console-dependent parts as
   console-PENDING with the exact path mapping).
2. **Closure gate:** once `agent-30/fix10` is pushed, fetch it into
   `agent-33/help-fix10`, rebuild `dg_fix10_agent33_live_save_probe`, and run
   the same Python command with `--expect-fixed` (re-emit the JSON and update
   this report with the after state / new sha256). If a row is disputed,
   re-derive the expectation from the original capture or agent-46 probe
   evidence rather than weakening the probe.
3. **Cross-review:** agent-46 delivered the original-exe policy probe (47/47)
   and field-mapping audit (16/16, 10 high rows) on `agent-46/help-fix10`;
   my rows `LIVE-SYS-*`, `INI-ORIGINAL-LOAD`, `CORRUPT-NEGATIVE` and
   `FILEVERSION4-PY-TOLERANT` confirm pieces that already work, so the owner
   should preserve them. `INI-PORT-WRITE`/`RT-FRESH-INI` compare against the
   2,232 B Windows live INI structure; if the PS4 settings file is intentionally
   smaller, record the structural deviation and the reason with evidence.
4. **Console status:** PS4 hardware mount of `/data/DrunkenGoddessReflux`,
   `/data` write persistence and legacy scan under the PS4 sandbox remain
   **console-PENDING** (no console run was possible from this RDP); all claims
   above are host-build observations only.
