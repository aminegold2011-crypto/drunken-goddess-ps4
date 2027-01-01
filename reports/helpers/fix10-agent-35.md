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
