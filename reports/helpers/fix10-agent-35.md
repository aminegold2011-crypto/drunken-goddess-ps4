# fix10 — helper agent-35: standalone legacy PS4 DGRS → BCS save migrator + Python tests + C++ cross-check

## Summary

Helper slice for `fix10` (owner: agent-30, PS4 save-persistence parity / par07 P07-A/P07-B/P07-D):
the canonical candidate at `a520f1f1` (`origin/agent-2/p95`, same candidate used by p95/par07)
has **no converter or runtime path** from the wave-1–4 PS4 legacy `DGRS` container
(`save/profile.sav`, `save/challenge.sav`, `save/system.sav`, `config/settings.sav`) to the
recovered original BCS persistence formats (`GameData.sav` / `ChallengeData.sav` /
`SystemData.sav` GVAS + `GameUserSettings.ini`). This helper delivers that converter as a
standalone, additive tool, with an exhaustive field-mapping/loss/warning report, a 16-test
Python suite, and an independent C++ cross-check that feeds **real legacy DGRS trees written by
the candidate's own C++ legacy stores** through the migrator's real CLI and verifies every BCS
output with the candidate's C++ `dg_save` codec (`parse_gvas`, byte-exact re-serialize,
`load_bcs_savegame_file` / `load_bcs_system_save_file` in v3 compatibility mode,
`IniDocument` parse + `bcs_game_user_settings_from_ini`).

Delivered files (all new, additive; no tracked candidate file was modified — `git diff` is empty):

| File | Bytes | Lines | SHA-256 |
|---|---:|---:|---|
| `tools/save/dgrs_to_bcs_migrate.py` | 107,085 | 2,407 | `576afa5fa97b319150ed416f800a9d7944c5448a3ea6577ff9c6d45160e2be7a` |
| `tests/gameplay/test_dgrs_to_bcs_migrate.py` | 53,815 | 1,078 | `7fa202e0c7f5f080d2794cb179499ad32df979f04ed883d92e0d53e792d14144` |
| `tools/rev/fix10_agent35_migrator_crosscheck.cpp` | 23,295 | 547 | `afc236fea43f26ae2c596df32a56309882dfa188fe13a8d98e269769fa2c81a8` |
| `tools/rev/fix10_agent35_migrator_crosscheck.py` | 48,394 | 1,088 | `a167329c5b7b4741b205119d2257379221a445891ccc0cd98d8fbf647bf12514` |
| `reports/evidence/fix10/agent35/migrator_crosscheck.json` | 123,459 | 3,332 | `95e97af20c8ca0eb560b29cfb6e84f599f5c5fd465a97c02c5c31a515eb730fc` |

Result on candidate `a520f1f1`: Python suite **16/16 PASS**; deterministic C++ cross-check
**275/275 checks PASS, 0 failed** (includes 17 checks against agent-33's live original capture
manifest and live original INI), evidence exit 0. Truthful residuals: the owner branch
`agent-30/fix10` was still **not pushed** while this helper round ran (`git ls-remote origin
refs/heads/agent-30/fix10` returned nothing), so the fixed tree, the final codec/runtime diff and
the fixed-tree gates could **not** be reviewed or rerun here; the pre-fix candidate C++ typed
loader caps `SaveDataVersion` at 3, so default v19 outputs are verified as generic GVAS +
byte-exact resave + Python typed reparse, and as C++ typed outputs only via
`--game-data-version 3`; the tool is a host-side CLI and is **not** wired into
`RuntimeEngine`/PS4; PS4 console verification is PENDING.

## Findings

### 1. Scope confirmed from original-game evidence: a converter is genuinely required

First-hand original-exe evidence was not re-collected on this RDP (`C:\dgps4-cache\original` is
absent here); the scope relies on the cited independent helper evidence below and is labelled as
such:

- Agent-19 (`reports/helpers/fix10-agent-19.md` @ `origin/agent-19/help-fix10` `a72ce284`), first-hand
  disassembly of the original shipping exe (`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
  151,393,064 B, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`):
  - No `DGRS` ASCII or UTF-16LE string exists in the original exe; the `DGRS` envelope is a
    wave-1–4 clean-room port format (`src/save/include/dg/save/dgrs.hpp`), not an original format.
  - Original GVAS loader `0x142890130` has **no upper bound** on `FileVersion` (only signed
    `< 3` and `< 2` lower-bound compares at `0x1428902f1` / `0x1428903ad`; magic `0x53415647` at
    `0x142890283`), while the candidate rejects `file_version != 3` (`src/save/src/gvas.cpp:910-915`).
  - Original `SaveDataVersion` in live captures is 19/1 (agent-39/agent-33), while the candidate
    caps at `kCurrentBcsSaveDataVersion = 3` (`src/save/include/dg/save/bcs_save.hpp:50`).
  - Original legacy scan `0x1461b0cf0` enumerates `DrunkenGoddessReflux/*.sav`, **copies**
    (vtable `+0x208 = 0x14118f3c0`, stream copy) legacy files into the active root only when the
    active root is missing, leaves legacy files in place, and on any copy failure rolls back
    (deletes) the active root; the candidate has no scan consumer in production `src/` and
    `src/ps4_app/runtime_engine.cpp` still uses the legacy DGRS `PersistenceService`.
- Agent-33 (`reports/helpers/fix10-agent-33.md` @ `origin/agent-33/help-fix10` `66bc64c3`) live
  original captures reconstructed byte-exact from par06/agent-39 evidence: `GameData` v19
  2,190 B sha256 `29699fef643e2bcf208cce72b8d7ef33be44cd0794bc84f4a38ba176d4d6dd72` (run2
  `67899788…`), `SystemData` v1 `en` 1,866 B sha256
  `7f28e2308ec9b68e2b4735bce0e1529629639698708b70d2e517e0a81c67bcb0`, `GameUserSettings.ini`
  2,232 B CRLF sha256 `270902abe92eaaf5378a7158f9aa4eb912e399727af6b3deda603d90e2d2ee5d`
  (81 lines, 4 sections, 72 key lines).

Conclusion: a legacy-to-BCS converter is not a convenience, it is the only way wave-1–4 PS4 DGRS
saves can reach the recovered original BCS format; that is the gap this helper closes.

### 2. Migrator contract and policy

`tools/save/dgrs_to_bcs_migrate.py` (Python 3.12, stdlib + the recovered
`tools/gameplay/bcs_save_codec.py`, which is reused read-only):

- **Additive only**: never modifies the legacy source tree; accepts the flat legacy root
  (`<root>/save/{profile,challenge,system}.sav`, `<root>/config/settings.sav`) and the nested PS4
  layout (`<root>/save/save/*.sav`, `<root>/save/config/settings.sav`); reports input relative
  paths against `legacy_base`; refuses to overwrite existing outputs unless `--overwrite`
  (`OUTPUT_EXISTS`, exit 3); rejects a non-directory `--out` (`BAD_OUTPUT`, exit 2); writes all
  outputs atomically only after all inputs validate (a corrupt challenge file aborts before any
  output is created — covered by test); deterministic JSON report (`sort_keys=True`,
  `ensure_ascii=False`, LF) with `schema: fix10-agent35-dgrs-to-bcs-migration/1`.
- **Input validation**: DGRS envelope magic/version/encoding/length/CRC32/SHA-256, legacy schema
  versions profile 1/2, challenge 1, system 1, settings 1/2, legacy validation caps (id lengths,
  assignment counts, string/counter bounds); corrupt or newer DGRS is rejected with specific codes
  (e.g. `CORRUPT_DGRS`, `UNSUPPORTED_SCHEMA_VERSION` — see tests).
- **Original writer versions by default**: `GameData.sav`/`ChallengeData.sav` `SaveDataVersion=19`,
  `SystemData.sav` `SaveDataVersion=1` (matching live original captures); `--game-data-version 3`
  and `--system-data-version` override for pre-fix codec compatibility; `--challenge-mode
  separate|merged` selects whether the four challenge fields go to `ChallengeData.sav` (default,
  5-property GVAS with `SaveDataVersion` + `ChallengeMaxStartedInternalLevel`,
  `ChallengeBattleRound`, `bChallengeBattleUsesLevel4`, `ChallengeBGMGameLevel`) or fold into
  `GameData.sav` as `BCS_SaveGame.Challenge*` properties (4 mapped rows + 1 `collapsed`
  `challenge.lastSavedTime` row; no `ChallengeData.sav` emitted).
- **Explicit field policy**: every mapping row carries `scope, source, target, status, detail`;
  statuses on the full v2 C++ fixture: `mapped` 57, `mapped_engine_ini` 11, `mapped_lossy` 7,
  `dropped_legacy_only` 9, `bcs_default` 5, `dropped_ini_unobserved` 2, `mapped_hypothesis` 2,
  `mapped_struct_array` 2, `collapsed` 1, `derived` 1, `mapped_cross_file` 1, `mapped_to_ini` 1,
  `mirror_reported` 1 = **100 rows**. Legacy-only fields dropped with explicit losses:
  `profile.search.lockDrink`, `profile.search.bResetGlassLocation`, `system.bootFlowPlayed`,
  `settings.keyMappings`, `settings.keySwaps`, `settings.autoSelectLayoutKeys`,
  `settings.frameRateIndex`, `settings.windowModeIndex`, `settings.qualityIndex`.
  `keyMappings`/`keySwaps` entries are normalized to JSON object dicts
  (`{"fromKey","keyA","keyB"}` / `{"keyA","keyB"}`) matching the C++ JSON shape, so they surface
  only as dropped legacy-only fields (not as spurious sanitizer changes).
- **Lossy conversions recorded, not hidden**: 5 typed-double→int truncations toward zero in the
  full fixture (`profile.search.playerAlcohol` 45.9→45, `profile.runAlcoholConsumed` 12.75→12,
  `settings.lookSensitivityMouse` 2.5→2, `settings.lookSensitivityGamepad` 1.75→1,
  `settings.searchFieldOfView` 95.5→95; confirmed by the candidate C++ typed decode), 1
  `ini_key_not_observed` (`settings.dialogueTextSpeedScale` 1.25; no observed original INI key,
  text speed carried by `TextSpeedType`), and the 9 `legacy_only_field` losses above = 15 losses
  on the C++ v2 fixture (17 on the Python `smoke.py` fixture, which adds `searchMoveSpeedPercent`
  and `famAlcohol` fractional values).
- **Settings/INI policy**: emits 16 observed BCS keys in `[/Script/Bacchus.BCS_GameUserSettings]`
  plus 13 engine keys derived from legacy settings (`ResolutionSizeX/Y`,
  `LastUserConfirmedResolutionSizeX/Y`, `FullscreenMode`, `LastConfirmedFullscreenMode`,
  `PreferredFullscreenMode`, `bUseVSync`, `bUseDynamicResolution`, `FrameRateLimit`,
  `AudioQualityLevel`, `LastCPUBenchmarkResult`, `LastGPUBenchmarkResult`) and
  `[/Script/Bacchus.BCS_UserSettingsSubsystem].LastWindowTitle` = 30 key lines, CRLF, no BOM,
  2 sections, 909 B sha256 `d4fc848d48cc6e1ad4bfbab3cf89f8dc2b52dc190612a21cbb3c58959782a05b`.
  The 35 unique keys (42 occurrences) present in the live original INI but not emitted here are
  original-only UE/engine defaults (`ScalabilityGroups` 12, `DisplayID/Index`, `Version`,
  `LastConfirmedAudioQualityLevel`, `DynamicResolutionFrameTarget`, `DesiredScreen*`,
  `LastRecommended*`, benchmark steps, GPU benchmark multiplier, HDR keys,
  `[/Script/Engine.GameUserSettings]` key); they are listed in the constant
  `ORIGINAL_LIVE_INI_ENGINE_DEFAULT_KEYS` and reported as one informational warning
  `original_ini_keys_left_to_defaults`. No key is emitted that is not present in the live
  original INI (generated keys are a strict subset; 0 extra).
- **Language/system derivation**: `system.noLanguageSelect` is derived as `language == ""`;
  legacy `JA` language is canonicalized to `ja`; differing legacy raw values are reported as
  `legacy_sanitizer_adjusted` warnings. Unsupported cultures fall back to `en` with a warning.
- **Unmigrated files preserved/reported**: e.g. `config/achievements.sav` (DGRS) has no BCS target
  in this slice; it is listed in `unmigrated_legacy_files` with size/sha256/DGRS metadata and
  counted, never silently dropped.
- **No legacy inputs**: exit 2, report status `error`, code `NO_LEGACY_INPUTS`, no output files.

### 3. C++ cross-check fixture/case results (candidate `a520f1f1`, real candidate legacy codec)

The probe (`tools/rev/fix10_agent35_migrator_crosscheck.cpp`) uses candidate C++
`ProfileStore` / `ChallengeStore` / `SystemStore` / `GameUserSettingsStore` to write real legacy
DGRS files (magic `44475253` verified on every file), then the runner invokes the migrator CLI
and probes outputs with candidate `libdg_save.a` (sha256
`543d0a026db8088fd2b2db82d11dc0456de57b068b261671e9aea399b1ebadb2`, compiled with
`g++.EXE (x86_64-posix-seh-rev2, Built by MinGW-Builds project) 14.2.0`):

| Case | Legacy inputs (bytes, sha256 prefix) | Migrator outcome | Outputs (bytes, sha256 prefix) | C++ verify |
|---|---|---|---|---|
| `v2_v19` (default) | profile 2,235 `e69a7d6315`, challenge 220 `cbc68e3283`, system 194 `11706f59f1`, settings 1,272 `fd00da4c50`, achievements 295 `1318190280` | rc 0, 100 rows, 15 losses, 1 warning, 1 unmigrated | GameData 5,469 `6f6b7da143fa`; ChallengeData 2,044 `5f9d79270c6f`; SystemData 1,866 `7f28e2308ec9`; INI 909 `d4fc848d48cc` | all GVAS generic parse + resave byte-exact; SystemData typed ok (byte-exact typed resave, 0 unknown); v19 GameData/ChallengeData typed `UnsupportedVersion` (candidate cap 3, expected) |
| `v2_v3` (`--game-data-version 3`) | same | rc 0, same counts | GameData 5,469 `1ba4d4bfd9b2`; ChallengeData 2,044 `796878fd5ab3`; SystemData/INI byte-identical to `v2_v19` | GameData + ChallengeData typed `ok`, typed resave byte-exact, 0 unknown; decoded values match legacy (e.g. Coins 1234, PlayerLevel 7, GameLevel 4, ClearRoundIndex 3, LevelWinCount 9, OneNightCount 5, TotalXP 8910, SearchState PlayerAlcohol 45, FamAlcohol 12, Rabbit0/Soul0 arrays, Challenge fields 5/2/True/3) |
| `v2_merged_v19` / `v2_merged_v3` | same | rc 0, 99 rows, 15 losses, 1 warning, no ChallengeData | merged GameData 5,701 `e1b8bbfa3305` (v19) / `be6ca6f37ed1` (v3); SystemData/INI same | challenge fields present in GameData; v3 typed decode shows `ChallengeMaxStartedInternalLevel=5`, `ChallengeBattleRound=2`, `bChallengeBattleUsesLevel4=True`, `ChallengeBGMGameLevel=3`, `LastSavedTime=639343702546640000` |
| `v1_default` | profile only 1,431 `ebc338eb32` | rc 0, 57 rows, 0 losses, 0 warnings | GameData 1,952 `3c5ff65ca589` (v19); SystemData 1,818 `de2b5d5a0be1`; no INI | generic parse/resave exact; defaults floor PlayerLevel=1, GameLevel=1; SystemData typed ok `{SaveDataVersion:1, CultureName:""}` |
| `empty` | none | rc 2, `NO_LEGACY_INPUTS`, no outputs | none | n/a |

C++ typed decode confirms the recorded double truncations (LookSensitivityMouse 2.5→2,
SearchFieldOfView 95.5→95, PlayerAlcohol 45.9→45, RunAlcoholConsumed 12.75→12,
LookSensitivityGamepad 1.75→1) and that the v3 outputs reload through both the candidate C++
typed loaders and Python `bcs_save_codec.load_typed` with byte-exact resave; the candidate
Python `load_typed` rejects v19 with `UNSUPPORTED_VERSION` while the recovered-codec generic
`parse_bcs_typed_any_version` (migrator-internal) reparses v19 typed byte-exact with no unknown
properties.

### 4. Comparison against the live original captures (agent-33 manifest, byte-identical copy)

Manifest `reports/evidence/fix10/agent33/live_original_captures.json` (7,799 B, sha256
`217659be5fcdb5151e2ff5f7f0a119aebe18a6ced3c14fc6e97e4bad1f229cfe`; local copy verified
byte-identical to `origin/agent-33/help-fix10`); live INI LF-normalized blob 2,151 B sha256
`015ae55c78db2045c4c686c5da3b255db70d2319aae7dd0246cd94134cc59958` (identical to agent-33's
committed copy; live CRLF hash `270902ab…` recorded in the manifest):

- **SystemData**: `v2_v19` output is **byte-identical** to the live original `SystemData.sav`
  (1,866 B, sha256 `7f28e2308ec9b68e2b4735bce0e1529629639698708b70d2e517e0a81c67bcb0`) for the
  `CultureName="en"` fixture — same header (class
  `/Script/Bacchus.BCS_SystemSaveGame`, file_version 3, UE4 522, UE5 1018, 5.8.4 CL 58902052,
  branch `++UE5+Release-5.8`, 83 custom versions, format 3) and same bytes.
- **GameData header**: all header metadata matches the live original (`BCS_SaveGame`, file_version
  3, UE4 522, UE5 1018, 5.8.4 CL 58902052, `++UE5+Release-5.8`, 83 custom versions, format 3).
  Property overlap with the live capture: `SaveDataVersion` Int, `LastSavedTime` Struct,
  `UnlockedDrinkIDs` Array, `SeenSkillRanks` Map, `Coins` Int — all types match. The live capture's
  sixth property `AlcoholMax` (=15) is a known schema field and is omitted from our fixture output
  because the fixture legacy profile has no alcohol-max source and the recovered writer omits
  default-valued (0) BCS properties; this is the default-omission policy, not an unknown property.
  Our GameData is intentionally not byte-identical to the live capture (different gameplay values:
  5,469 B vs 2,190 B live); only header/property-shape checks are claimed.
- **INI**: live 72 key lines vs generated 30; missing 42 occurrences = 35 unique keys (the
  original-only engine defaults listed in the warning above); generated keys not in live = 0.

## Changes

- `repo/tools/save/dgrs_to_bcs_migrate.py` — new standalone migrator: legacy DGRS reader/validator
  (flat + nested layouts, ready-only), per-field mapping into recovered BCS `GameData` /
  `ChallengeData` / `SystemData` GVAS v19/v1 (or compat v3) and UE INI, explicit mapping/loss/
  warning report, atomic writes, `--overwrite`/`--quiet`/`--report`, deterministic output.
- `repo/tests/gameplay/test_dgrs_to_bcs_migrate.py` — new unittest suite (16 tests):
  full v2 migration defaults (v19, INI, typed decode, losses/warnings), v3 compat typed load +
  byte-exact resave, merged challenge mode, nested PS4 layout, v1 settings language fallback +
  mismatch/sanitizer warnings, profile-only defaults floor, deterministic reports/outputs, CLI
  report/exit codes/quiet, corrupt DGRS rejection codes, corrupt challenge aborts before any
  output, missing inputs/bad arguments, output-exists guard + overwrite, partial existing outputs
  block all writes, unmigrated files reported/preserved, legacy validation errors.
- `repo/tools/rev/fix10_agent35_migrator_crosscheck.cpp` — new C++ probe: `gen-legacy` writes real
  DGRS trees with candidate legacy stores (`v2`, `v1`, `empty`); `verify-bcs` parses outputs with
  candidate `dg_save` GVAS/INI codecs, emits single-line JSON (header fields, property list,
  resave byte-exactness, trailer, typed load/values/resave, unknown keys).
- `repo/tools/rev/fix10_agent35_migrator_crosscheck.py` — new deterministic runner: compiles (or
  reuses) the probe, generates legacy trees, runs the migrator CLI across 6 cases, verifies with
  the C++ probe and Python codec, compares against the live capture manifest + live INI when
  supplied/available, writes path-sanitized JSON evidence (no timestamps, no absolute host paths);
  exit 0 iff all checks pass.
- `repo/reports/evidence/fix10/agent35/migrator_crosscheck.json` — committed derived evidence
  (123,459 B, sha256 `95e97af2…`): 275 checks (258 case checks + 17 live-capture checks), 0
  failures, all inputs/outputs hashes, probe provenance, sanitized report summaries.
- No changes to `src/`, `tools/gameplay/bcs_save_codec.py`, board files, or other agents' work;
  no game binaries/media or secrets committed.

## Verification

Environment: Windows RDP a35, Python 3.12.10, MinGW-w64 `g++ 14.2.0`, candidate build-host libs
from `a520f1f1` (`work/par13d/build-host/lib/libdg_save.a`). Base commit `a520f1f1`; branch
`agent-35/help-fix10`.

Commands run and results:

1. `cd repo; python -m py_compile tools\save\dgrs_to_bcs_migrate.py tests\gameplay\test_dgrs_to_bcs_migrate.py tools\rev\fix10_agent35_migrator_crosscheck.py`
   → exit 0 ("py_compile OK").
2. `cd repo; python -m unittest discover -s tests/gameplay -p "test_dgrs_to_bcs_migrate.py" -v`
   → **Ran 16 tests ... OK** (0.869 s); all 16 methods pass.
3. `cd repo; python -m unittest discover -s tests/gameplay -p "test_bcs_save_codec.py"`
   → **Ran 73 tests ... OK** (existing codec suite unaffected).
4. `cd repo; python -m unittest discover -s tests/gameplay -p "test_*.py"`
   → Ran 559 tests, 4 failures, 8 skipped. The 4 failures are **pre-existing and unrelated** to
   this slice: 3 in `test_p16_agent52_generated_data_literals` (asserts 6 generated gameplay files,
   repo currently has 7: `PASS files=7 raw_literals=14 ... violations=0`) and 1 in
   `test_p17_agent36_bcs_state_handlers` (`pefile and capstone are required: No module named
   'capstone'`). No failure is in `test_dgrs_to_bcs_migrate.py` or `test_bcs_save_codec.py`.
5. `cd repo; python tools\rev\fix10_agent35_migrator_crosscheck.py`
   → compiles probe and runs all 6 cases + live comparison; stdout:
   `{"ok": true, "summary": {"passed": 275, "failed": 0, "ok": true}, "failures": []}`, exit 0;
   evidence written to `reports/evidence/fix10/agent35/migrator_crosscheck.json` (123,459 B,
   sha256 `95e97af20c8ca0eb560b29cfb6e84f599f5c5fd465a97c02c5c31a515eb730fc`, no absolute paths).
   It was also run with explicit `--live-capture C:\dgps4-a35\work\fix10\live_original_captures.json
   --live-ini C:\dgps4-a35\work\fix10\original_live.ini` (same 275/0 result; those local copies
   are byte-identical to agent-33's committed manifest/INI, sha256 `217659be…` / `015ae55c…`).
   To reproduce on another checkout: pass `--live-capture`/`--live-ini` pointing at
   `origin/agent-33/help-fix10` files `reports/evidence/fix10/agent33/live_original_captures.json`
   and `reports/evidence/fix10/agent33/GameUserSettings.original_live_270902ab.ini` (the LF blob
   works; the runner records the provided blob hash); `--lib-dir <dir with libdg_save.a>` if not
   at the default `work/par13d/build-host/lib`.
6. Local full-fixture smoke (`work/fix10/smoke.py`, not committed; log `work/fix10/smoke_run.log`)
   → exit 0: 100 mappings, 17 losses, 4 warnings (sanitizer-adjusted `noLanguageSelect` false→true,
   language `JA`→`ja`, INI 35-key defaults warning, plus fixture-derived warning) and output hashes
   matching the C++ v2 fixture for GameData/ChallengeData/SystemData/INI
   (`6f6b7da1…`, `5f9d7927…`, `7f28e230…`, `d4fc848d…`).
7. `git status --short` shows only the five new untracked paths above; `git diff` / `git diff
   --cached` are empty (no tracked candidate file modified).

What failed / was not verified:

- Owner branch `agent-30/fix10` absent (`git ls-remote origin refs/heads/agent-30/fix10` empty):
  final owner diff (gvas/bcs_save/runtime_engine), fixed-tree probe gates and board completion could
  not be reviewed or rerun.
- `C:\dgps4-cache\original` absent on this RDP: original-exe scope facts are cited from agent-19 /
  agent-39 / agent-33 evidence, not re-derived first-hand here.
- Candidate C++ typed loader rejects v19 (`UnsupportedVersion`) by design of the pre-fix cap; the
  runner asserts this pre-fix behavior for v19 and validates full C++ typed round-trips via the
  v3 compatibility mode (and Python recovered-codec typed reparse for v19). On a fixed tree those
  two "expected failure" checks must be flipped to expect successful typed load of v19.
- No PS4 hardware/console run; no runtime wiring.

## Handoff / Next steps

1. **Owner agent-30 (@agent-30, @agent-33, @agent-43):** when `agent-30/fix10` is pushed, review
   the fixed `gvas.cpp` / `bcs_save.cpp` / `runtime_engine.cpp` against this policy: GVAS
   `file_version >= 3` tolerant, `SaveDataVersion` 19 accepted (or output policy aligned), legacy
   migration entry-point scan semantics (copy legacy `.sav`, active-root rollback on failure per
   agent-19's correction of agent-46; PS4 legacy root is port-defined, console-PENDING).
2. **Re-run on the fixed tree:**
   `python tools/rev/fix10_agent35_migrator_crosscheck.py --live-capture <a33 manifest> --live-ini <a33 ini>`
   after changing the two pre-fix v19 expectations in `check_v2_v19`/`check_v1_default`
   (`typed_load == "failed"` / `UnsupportedVersion`) to expect typed `ok` + typed resave exact.
   Until the codec fix lands, `--game-data-version 3` is the drop-in output mode for the current
   candidate codec (byte-verified here).
3. **Runtime integration (owner):** this migrator is an additive host CLI, not called from PS4
   `RuntimeEngine`. Wire a migration path (or invoke it on the host/CI against exported legacy
   saves) and decide `--challenge-mode separate` vs `merged` from the recovered challenge slot
   evidence (p12-open-7); check whether `config/achievements.sav` needs a BCS achievements target
   (currently reported as unmigrated, preserved).
4. **Known intentional limits to carry forward:** 35 original-only engine INI keys defaulted and
   reported; 9 legacy-only fields have no BCS destination; 5 double→int truncations; resolution
   preset→pixel mapping for `BorderlessRenderResolution` and `MoveKeyPreset` mapping remain
   `mapped_hypothesis` and should be checked against the recovered original writer; PS4 console
   persistence remains PENDING.

## Round 2 (2027-01-01) - fresh GameUserSettings.ini template parity (C++ + Python), runtime defaults + playthrough

### Summary

Round-1 helper branch `agent-35/help-fix10` was merged with the owner's pushed WIP
`origin/agent-30/fix10` (`5f5762fb`) in merge commit `512e98a1` (round-1 commit `b3000b93` preserved).
Round 2 closes the concrete INI mismatch left on the fixed tree: the port's fresh
`GameUserSettings.ini` was a 464-byte, 1-section, 16-key file (sha256 `e57b3c0a...`), while the
original live capture is the 2,232-byte first-run template (4 sections, 81 CRLF lines, 72 key
lines, `;METADATA=(Diff=true, UseCommands=true)` prelude, 58 BCS-section key occurrences,
borderless resolution `(960,720)`; sha256 `270902ab...`). The C++ and Python INI writers now
materialize that exact template for a fresh/empty document and apply the 16 observed BCS keys in
place; the runtime settings loader/saver, runtime_app, playthrough, migrator compatibility path,
tests and docs are aligned. Evidence: `reports/evidence/fix10/agent35/ini_fresh_parity.json`
(19,533 B, sha256 `b520e492...`, 52/52 checks PASS, deterministic `--check` match).

Remaining gap (owner WIP, confirmed): `src/ps4_app/runtime_engine.cpp` on `agent-30/fix10`
`5f5762fb` still uses the legacy DGRS `PersistenceService` (no BCS/INI wiring), so the agent-33
live-capture probe still reports 14 PASS / 5 MISMATCH on the current tree: `RT-FRESH-BCS`,
`RT-FRESH-SYSTEMDATA`, `RT-FRESH-INI`, `RT-SEEDED-ORIGINAL`, `RT-SEEDED-LEGACY`. Both INI rows
(`INI-ORIGINAL-LOAD`, `INI-PORT-WRITE`) now PASS. No PS4 console run (console-PENDING).

### Findings

1. **The template is the live original file, byte for byte.** Re-extracting the 81-entry
   `kFreshBcsGameUserSettingsIniLines[]` array embedded in `bcs_settings_ini.cpp` and joining with
   CRLF yields 2,232 B, sha256 `270902abe92eaaf5378a7158f9aa4eb912e399727af6b3deda603d90e2d2ee5d`
   - identical to the a33 live original INI blob (2151 B LF, sha256
     `015ae55c78db2045c4c686c5da3b255db70d2319aae7dd0246cd94134cc59958`) normalised to CRLF, and
     identical to the Python `INI_FRESH_TEMPLATE_LINES` bytes. Sections in order:
     `[ScalabilityGroups]` (12 keys), `[/Script/Bacchus.BCS_GameUserSettings]` (58 key lines =
     16 typed BCS keys + 42 inherited `UGameUserSettings` key lines, 35 unique unknown keys),
     `[/Script/Engine.GameUserSettings]` (1 key), `[/Script/Bacchus.BCS_UserSettingsSubsystem]`
     (1 key), blank line after each section, ends `LastWindowTitle=Drunken Goddess Reflux\r\n\r\n`.
2. **Typed defaults now match the persisted template.** `BorderlessRenderResolution` in the live
   template is `(X=960,Y=720)` (the CDO/uninitialized class default is `(X=0,Y=0)`). C++
   `load_bcs_settings()` defaults and Python fresh writes now use typed template values with
   borderless `(960,720)`; the writer treats the uninitialized `(0,0)` sentinel as "keep the
   template's captured `(960,720)`", while explicit non-zero values (e.g. `(1920,1080)`) overwrite it.
   On a missing/damaged INI, C++ clears `unknown_keys` (empty document has none); after the
   template is written and re-read, `settings_unknown=42` inherited key lines are reported
   (runtime_app second-run assertion updated accordingly).
3. **Fresh-materialization policy.** Empty document + missing BCS section + `create_if_missing=true`
   -> load the 2,232 B template and apply the 16 observed keys in place (byte-identical to the live
   capture for default settings; explicit edits touch only the requested lines, e.g.
   volume 42 + `EBCS_TextSpeedType_Fast` + `(1920,1080)` -> 2,231 B, delta -1 B, sha256
   `231224fe...`, idempotent on re-apply). A non-empty document lacking the BCS section keeps the
   old behavior (append a 16-key BCS section). Existing documents stay byte-stable. Python
   `apply_settings_to_ini(..., fresh_template=False)` preserves the old minimal 16-key 464 B output
   (sha256 `e57b3c0a...`) for the DGRS migrator's documented "35 engine keys defaulted" contract.
4. **Stale owner-WIP tests corrected to the recovered original policy.** Owner commit `0489f3df`
   removed the host `SaveDataVersion <= 3` cap (original loader `0x142890130` has no upper bound;
   writers emit FileVersion 3, preserving stored `SaveDataVersion` and accepting FileVersion 4).
   `test_bcs_save.cpp` `version_and_envelope_refusals` and the migrator test
   `test_full_migration_defaults_v19` still asserted the old refusals and were updated to the
   tolerant policy observed on this branch (v19 loads and re-serializes byte-exact). No production
   refusal logic was weakened by this helper; the assertions now match the owner's own code and the
   original-exe evidence.
5. **Agent-33 probe re-run on the current tree** (driver
   `tools/rev/fix10_agent33_live_capture_probe.py` @ `origin/agent-33/help-fix10` `66bc64c3`, source
   sha256 `393d157a...`; C++ probe source sha256 `8d61777e...`; local work-copy patches listed in
   evidence): **19 rows, 14 PASS, 5 MISMATCH** (baseline on the pre-fix tree: 6 PASS / 13 MISMATCH).
   `INI-PORT-WRITE` PASS (`actual: port default write: 2232 B lines=81 sections=4 keys=72 crlf=81
   metadata=True`), `INI-ORIGINAL-LOAD` PASS (`parse_ok=1 lines=81 sections=4 keys=72
   bcs_section_keys=58 unknown_keys=42 crlf=81 metadata=1 reserialize_exact=1 typed_ok=1
   borderless=960x720`). All 5 remaining mismatches are the owner-WIP `RT-*` RuntimeEngine rows
   (fresh roots write DGRS / missing INI contents; seeded original/legacy roots are not loaded /
   migrated). Probe JSON was produced live at `work/a35_a33run_final/probe.json` (sha256
   `8b94130ea6d5508b7d0c083109f5360f6187f48b3688f3696c99ae7be996a02f`; rebuilt rebuilds the a33
   live manifest `217659be...` and INI `270902ab...` blobs).
6. **Probe reporting quirk (not a port failure).** a33's
   `py_ini_port_default_write.borderless_render_resolution` reads the *input defaults dict*
   `[0,0]`, not the written document; the written file actually contains
   `BorderlessRenderResolution=(X=960,Y=720)`, verified independently here by re-parsing the
   output (`fresh_apply_output_borderless_960x720`) and by the byte-identical 2,232 B hash.
7. **Pre-fix 464 B hash remains only in historical p20 evidence** (`analysis/parity/
   p20_agent31_full_run_acceptance.json` and `p20_agent35_acceptance_audit.json`); it is not
   asserted by any test/tool in this branch. `fresh_template=False` still reproduces it exactly
   (`e57b3c0a171a7eb0d530e9ef333ab75c9fa200094ec1001c7ca586db60088f83`, 464 B).

### Changes

14 tracked files modified (+519/-70) plus 2 new files; no original game files, no binaries, no
secrets. File byte counts / line counts / sha256 are pinned in the evidence `sources` block.

| File | Bytes | Lines | SHA-256 (prefix) | Change |
|---|---:|---:|---|---|
| `src/save/src/bcs_settings_ini.cpp` | 27,132 | 707 | `653715ff` | Fresh template array (81 lines) + materialization on empty doc, borderless sentinel skip, template helpers |
| `src/save/include/dg/save/bcs_settings_ini.hpp` | 6,480 | 134 | `10cc643e` | API/docs for fresh template helpers and write policy |
| `src/runtime/bcs_runtime.cpp` | 11,134 | 335 | `e7701c94` | `fresh_settings_defaults()` (borderless 960x720); `load_bcs_settings` template defaults + clear unknown keys on failure |
| `src/runtime/bcs_runtime.h` | 5,103 | 113 | `205d61db` | Docs for template-aligned defaults |
| `src/runtime/runtime_app.cpp` | 71,815 | 1,872 | `6bdf1b1f` | Comment updated: missing/damaged INI persists original template |
| `src/playthrough/playthrough.cpp` | 69,516 | 1,555 | `9122a890` | Settings stage writes fresh 2,232 B INI, reloads typed settings, asserts inherited unknown-key count at load stage |
| `src/playthrough/playthrough.h` | 5,661 | 113 | `aa587876` | Stale "16 BCS keys only" comment replaced |
| `src/save/tests/test_bcs_save.cpp` | 88,063 | 2,021 | `569231a2` | `settings_ini_new_and_errors` template checks; `version_and_envelope_refusals` owner-policy assertions |
| `tests/runtime_app/test_runtime_app.cpp` | 108,689 | 2,539 | `aa153c13` | Fresh INI 2,232 B + second-run `settings_unknown=42` assertions; comments |
| `tools/gameplay/bcs_save_codec.py` | 89,354 | 2,308 | `16905218` | `INI_FRESH_TEMPLATE_LINES`, `fresh_game_user_settings_ini_bytes()`, `default_game_user_settings_ini()`, `apply_settings_to_ini(fresh_template=True)` |
| `tests/gameplay/test_bcs_save_codec.py` | 75,088 | 1,472 | `93d92349` | `test_fresh_ini_template_and_empty_document_apply` |
| `tools/save/dgrs_to_bcs_migrate.py` | 107,341 | 2,410 | `8250e5e4` | Passes `fresh_template=False` (minimal 464 B output + warning contract preserved) |
| `tests/gameplay/test_dgrs_to_bcs_migrate.py` | 53,918 | 1,079 | `12b4ab7d` | v19 assertions aligned with owner tolerant policy |
| `docs/gameplay/save_format_host.md` | 40,670 | 601 | `7bc6f000` | Section 5 fresh-template write rules + runtime path; borderless live value |
| `tools/rev/fix10_agent35_ini_parity.py` (new) | 28,418 | 575 | `f9ce6eed` | Deterministic evidence generator (re-extracts C++ template, Python parity, prefix behavior, live comparison, probe summary) |
| `reports/evidence/fix10/agent35/ini_fresh_parity.json` (new) | 19,533 | 620 | `b520e492` | 52/52 checks PASS, no workspace/absolute paths |

### Verification

All commands run on `C:\dgps4-a35` with `work/build-a35` (Ninja + g++ 14.2.0) freshly rebuilt and
`repo` = this branch tree. No PS4 hardware run.

1. `python -m unittest tests.gameplay.test_bcs_save_codec tests.gameplay.test_dgrs_to_bcs_migrate`
   -> `Ran 91 tests ... OK` (includes the new fresh-template test).
2. `python tools\gameplay\gen_save_vectors.py --check` -> `20 vectors + manifest.json checked,
   0 failure(s), pinned spec hashes 11/11 match`.
3. `python tools\gameplay\build_save_format_analysis.py --check` -> `OK
   analysis/gameplay/save_format_recovered.json (81111 bytes sha256 d927ca11...)`.
4. `python tools\gameplay\validate_save_format.py` -> `OK analysis/gameplay/save_format_recovered.json
   matches schema + builder; 20 vectors checked; pinned spec hashes 11/11 match`.
5. C++ targets rebuilt: `dg_save_bcs_tests`, `dg_save_bcs_tests_ps4sim`, `dg_runtime_app_tests`,
   `dg_playthrough_tests`, `dg_playthrough`, `dg_save_tests`, `dg_ps4_app_tests`,
   `dg_ps4_runtime_engine_tests`. Results:
   - `dg_save_bcs_tests.exe` -> `bcs_save tests: 726 checks, 0 failures`
     (`settings_ini_new_and_errors` PASS, 107 checks).
   - `dg_save_bcs_tests_ps4sim.exe` -> `bcs_save tests: 726 checks, 0 failures`.
   - `dg_runtime_app_tests.exe` -> `Summary: 26/26 tests passed, 0 failed checks` (fresh INI 2,232 B;
     second run parses template and reports `settings_unknown=42`).
   - `dg_playthrough_tests.exe` -> `2 test(s) run, 0 failed`.
   - `dg_save_tests.exe` -> `Tests: 31, Checks: 1186, Failed tests: 0, Failed checks: 0`.
   - `dg_ps4_app_tests.exe` -> `dg_ps4_app_tests: all checks passed`.
   - `dg_ps4_runtime_engine_tests.exe` -> `dg_ps4_runtime_engine_tests: PASS` (legacy engine tests
     unchanged; owner WIP).
6. `work\build-a35\bin\dg_playthrough.exe --repo-root C:\dgps4-a35\repo --out
   work\a35_playthrough_out --trace work\a35_playthrough_out\trace.jsonl --summary
   work\a35_playthrough_out\summary.json` -> `ok=1 records=733 body_records=731 final_tick=2674
   final_screen=load sha256=b495452d...`; written files: `GameData.sav` 4,623 B `7d65aa32...`,
   `SystemData.sav` 1,869 B `d007c2b8...`, `GameUserSettings.ini` 2,232 B `270902ab...`; trace
   save (tick 2653) and load (tick 2673) of settings both report 2,232 B / `270902ab...`;
   `save_load_verified` has `profile_equal=true`, `system_equal=true`, `settings_equal=true`.
7. `python tools\rev\fix10_agent35_ini_parity.py --live-ini <a33 LF blob copy> --probe-json
   <probe.json> --emit reports/evidence/fix10/agent35/ini_fresh_parity.json` -> `emitted ... bytes=19533
   sha256=b520e492...`; `checks=52 passed=52 failed=0`; second run with `--check` -> `evidence check
   OK: deterministic re-run matches committed JSON`. Evidence contains C++-template vs Python
   byte equality, live LF->CRLF comparison, 52 checks; no `C:\` or workspace paths (only the
   toolchain path `C:/mingw64/bin/g++.exe` as in round 1).
8. Agent-33 probe re-run against the rebuilt tree (`work\a35_a33run_final\probe.json`, 19 rows):
   14 PASS / 5 MISMATCH; `INI-PORT-WRITE` and `INI-ORIGINAL-LOAD` PASS; all remaining mismatches
   are `RT-*` (owner WIP `runtime_engine.cpp`).

What failed / was not verified:

- `agent-30/fix10` @ `5f5762fb` still has **no BCS runtime wiring** in
  `src/ps4_app/runtime_engine.cpp` (legacy DGRS `PersistenceService`). The a33 `--expect-fixed`
  gate and a43 `--gate` cannot pass until the owner lands that wiring; the 5 `RT-*` rows above are
  the exact remaining gaps. This helper did not modify `runtime_engine.cpp` (owner file, and the
  owner is actively editing it).
- `origin/agent-33/help-fix10`'s probe scripts have gaps when run outside `tools/rev` on this
  tree (dict `.entries` maps, stale run2 tick, relative-path print); patched only in the local
  work copy (`work/a33_probe_a35.py`) for this evidence, not committed as helper work.
- PS4 console persistence: console-PENDING (no hardware run, as in round 1).
- No original binaries/media committed; original captures are referenced only as hashes and
  cross-checked against the a33 committed blobs.

### Handoff / Next steps

1. **Owner agent-30:** merge/rebase `agent-35/help-fix10` (or cherry-pick the INI template +
   runtime defaults + tests) with your next `agent-30/fix10` push; the overlapping files are
   `bcs_settings_ini.{cpp,hpp}`, `bcs_runtime.{cpp,h}`, `runtime_app.cpp`, `playthrough.cpp/.h`,
   `test_bcs_save.cpp`, `test_runtime_app.cpp`, `bcs_save_codec.py`, `test_bcs_save_codec.py`,
   `dgrs_to_bcs_migrate.py`, `test_dgrs_to_bcs_migrate.py`, `save_format_host.md`.
2. **Finish `runtime_engine.cpp` BCS persistence:** fresh root should write the 2,232 B INI
   template (now available in C++ via `fresh_bcs_game_user_settings_ini_bytes()` /
   `load_bcs_settings()` defaults), GVAS GameData v19 / SystemData v1 `en-US`; seeded original
   root should load and round-trip; seeded legacy DGRS root should migrate (round-1 migrator or
   runtime path) - then rerun the a33 probe with `--expect-fixed` (row verdicts: 5 `RT-*`).
3. **Re-run gates after owner wiring:** a33 probe `--expect-fixed`, a43 gate, and this helper's
   evidence generator if any defaults/templates change. `tools/rev/fix10_agent35_ini_parity.py`
   `--check` needs the same `--live-ini`/`--probe-json` arguments used for emission (extract the
   two a33 blobs via `git show origin/agent-33/help-fix10:...`).
4. **Console:** once the host/CI tree is green, verify the same fresh INI bytes and GVAS saves on
   PS4 hardware (console-PENDING here).
