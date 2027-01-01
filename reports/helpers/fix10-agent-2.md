# fix10 — helper agent-2: Python BCS codec SaveDataVersion parity with live original writes (P07-A/B/D)

## Summary

Board task `fix10` is titled "Fix PS4 movie/audio codec parity: legacy DGRS vs host
BCS mismatch (par07)", but the owner claim and par07 evidence confirm the real
scope is **P07-A/B/D PS4 BCS save-persistence parity**: replace the legacy
clean-room DGRS save layer with the recovered original BCS GVAS/INI format
(`GameData.sav`, `SystemData.sav`, `ChallengeData.sav`, `GameUserSettings.ini`)
and stop refusing saves the original game itself writes.

My non-overlapping helper slice is the independent Python reference codec
(`tools/gameplay/bcs_save_codec.py`), its unittest suite, vector provenance /
manifest, the analysis builder + regenerated analysis JSON, and
`docs/gameplay/save_format_recovered.md`. I did **not** touch C++ owner/peer
files (`src/save/**`, `src/runtime/**`), raw original game files, or other
agents' reports.

What I fixed (confirmed against original live captures, not synthetic data):

1. **Removed the port-invented `SaveDataVersion > 3` cap from both header
   policies** (`DEFAULT_POLICY` strict and `ORIGINAL_TOLERANT_POLICY`) in
   `_validate_save_data_version`. The original GVAS loader (`0x142890130`) only
   compares `FileVersion` against signed lower bounds (`< 3` at `0x1428902f1`,
   `< 2` at `0x1428903ad`); there is no upper bound. The live original writer
   emits `SaveDataVersion=19` for GameData and `SaveDataVersion=1` with
   `CultureName="en"` for SystemData. Any int32 >= 0 is now accepted on load and
   save and preserved verbatim on re-save; negative, bool, non-int and
   out-of-int32 values still fail `VALIDATION_FAILED` as host sanity validation
   (explicitly not originally probed).
2. **Added live-writer fresh-save values** via
   `new_fresh_save_file()` / `FRESH_SAVE_DATA_VERSION_GAME=19`,
   `FRESH_SAVE_DATA_VERSION_SYSTEM=1`, `FRESH_SYSTEM_CULTURE="en"`, without
   changing the recovered class/CDO defaults (`SaveDataVersion=0`,
   `CultureName=""`), which the pinned zero-property fixtures depend on.
   Fresh SystemData from this helper is **byte-identical** to the live original
   `SystemData.sav` capture (1866 B, sha256
   `7f28e2308ec9b68e2b4735bce0e1529629639698708b70d2e517e0a81c67bcb0`).
3. Updated tests (73 -> 74), vector generator provenance, regenerated
   `tests/gameplay/save_vectors/manifest.json` and
   `analysis/gameplay/save_format_recovered.json`, and updated
   `docs/gameplay/save_format_recovered.md` so no recovered-format document
   still claims `SaveDataVersion > 3` is refused.

All Python parity rows in agent-33's probe that cover my slice now pass,
including byte-exact round-trip of the **live original** GameData v19 captures
and the `SaveDataVersion=4` vector under both strict and tolerant policies.

## Findings

- **Baseline reproduction (before my fix, base `a520f1f1`):**
  `python -X utf8 tools/gameplay/bcs_save_codec.py roundtrip
  C:\dgps4-a2\work\fix10_agent2\live\GameData_live.sav` printed generic
  `ROUNDTRIP_OK ... generic size=2190 sha256=29699fef...` followed by
  `TYPED_SKIP ... UNSUPPORTED_VERSION: BCS_SaveGame.SaveDataVersion 19 is newer
  than supported 3` (exit 1). SystemData v1/en already round-tripped.
- **Live original captures used (extracted from agent-43's
  `a43_live_captures.json`; never committed):**
  - `GameData_live.sav`: 2190 B, sha256 `29699fef643e2bcf208cce72b8d7ef33be44cd0794bc84f4a38ba176d4d6dd72`
    — `SaveDataVersion=19`, `Coins=100`, `AlcoholMax=15`,
    `UnlockedDrinkIDs=[10,20]`, `SeenSkillRanks={1:0,2:0,3:0}`,
    `LastSavedTime=639343702546640000`.
  - `GameData_live_run2.sav`: 2190 B, sha256 `67899788d0fa0522a5b0053e4583b7398bcded1f010cc6a507cba56694d9f80a`
    — same values except `LastSavedTime=639343705084250000`.
  - `SystemData.sav`: 1866 B, sha256 `7f28e2308ec9b68e2b4735bce0e1529629639698708b70d2e517e0a81c67bcb0`
    — `SaveDataVersion=1`, `CultureName="en"`.
  - `GameUserSettings.ini`: 2232 B, sha256 `270902ab...` (unchanged by this
    slice; agent-33/43/19 cover INI parity and PS4 legacy DGRS migration).
- **Latent bug exposed in agent-33's delivered probe:**
  `origin/agent-33/help-fix10:tools/rev/fix10_agent33_live_capture_probe.py`
  line 176 reads `vals["SeenSkillRanks"].entries`, but `load_typed` returns a
  plain `dict` for `Map<Int,Int>`. At baseline the line was unreachable because
  `load_typed` failed on v19; after the cap removal typed load succeeds and the
  probe's Python section raises `AttributeError: 'dict' object has no attribute
  'entries'` before any row is added. I verified the probe's Python conditions
  with a local copy patched **only** on that attribute
  (`list(e) for e in vals["SeenSkillRanks"].items()`); the delivered file on
  agent-33's branch is untouched and should be fixed by agent-33/owner before
  running `--expect-fixed` on the fixed tree.
- **Same cap still exists in C++ (owner/peer scope, base `a520f1f1`):**
  `src/save/include/dg/save/bcs_save.hpp:50`
  (`kCurrentBcsSaveDataVersion = 3`), `src/save/src/bcs_save.cpp:1058,1074,1198,1214`
  (load/save refusals) and `src/runtime/bcs_runtime.cpp:182,186,217,224` plus
  `src/runtime/bcs_runtime.h:14` (runtime refuses >3 and resets fresh saves to
  3). `origin/agent-30/fix10` was still **not pushed** as of 2027-01-01T05:10Z
  (`git ls-remote origin refs/heads/agent-30/fix10` empty), so I could not
  re-run agent-43's `--gate` or agent-33's `--expect-fixed` C++/RuntimeEngine
  rows on the owner's fixed tree. My Python fix does not make the PS4 runtime
  fixed; the C++/runtime cap, fresh-save v19/1/en writes, INI writer and
  legacy DGRS-to-BCS migration remain open owner work.
- **Related docs left for owner scope:** `docs/gameplay/save_format_host.md`
  still documents the current C++ host refusal (`SaveDataVersion > 3` refused,
  lines 190, 279, 342, 349, 500) and `tools/save/gen_bcs_fixtures.py` docstring
  says `SaveDataVersion=4 (host must refuse)`. Both are accurate for the
  unfixed C++ host; I did not change them (p12 explicitly did not modify
  `save_format_host.md`, and C++ fixtures are p73/owner scope). The owner
  should update them together with the C++ fix. `--check` on
  `gen_bcs_fixtures.py` still reports 14 fixtures, 0 failures because fixture
  bytes are unchanged.
- **a46 audit drift expected:** agent-46's audit evidence pins hashes of
  `tools/gameplay/bcs_save_codec.py` and
  `analysis/gameplay/save_format_recovered.json` (both in `AUDITED_FILES`).
  My fix changes both files, so re-running a46 `--check` on the fixed tree will
  report audit drift; that is the intended re-review trigger, and the owner
  should re-run/re-pin the audit after merging this helper branch.
- **Unrelated full-directory test failures:** running all Python tests under
  `tests/gameplay` gives `Ran 544 tests ... FAILED (failures=4, skipped=8)`.
  The 4 failures are outside my slice and do not touch the codec:
  3 in `test_p16_agent52_generated_data_literals` (`AssertionError: 7 != 6`,
  literal audit reports `PASS files=7` while the test expects `files=6`) and
  1 in `test_p17_agent36_bcs_state_handlers` (probe needs `capstone` module,
  not installed). Targeted codec suite is 74/74 OK.
- **Original-exe / peer probe facts cited (from delivered evidence, not
  re-probed here):** agent-19's legacy scan probe at `0x1461b0cf0` (called
  once from path builder `0x1461b1090` at `0x1461b1246`) copies
  `DrunkenGoddessReflux/*.sav` to the active root only if the active file is
  missing (copy, not move); a copy failure increments a failure counter and
  deletes the active root only (rollback), legacy files stay; the scanner does
  not parse GVAS; no DGRS string exists in the original exe. Agent-46's probe
  (47/47 PASS) confirms the original loader's lower-bound-only
  `FileVersion` handling. PS4 persistence remains console-PENDING.

## Changes

All changes are in `C:\dgps4-a2\repo` on helper branch `agent-2/help-fix10`
(based on `a520f1f10b4615923f5560f90e2937974afea171`, `origin/agent-2/p95`;
`origin/main` does not contain the recovered BCS codec/docs).

- `tools/gameplay/bcs_save_codec.py` (+54/-...): added live-writer constants
  `FRESH_SAVE_DATA_VERSION_GAME = 19`, `FRESH_SAVE_DATA_VERSION_SYSTEM = 1`,
  `FRESH_SYSTEM_CULTURE = "en"`; `_validate_save_data_version` now rejects only
  bool/non-int/negative (`VALIDATION_FAILED`) and has no upper cap;
  `LoadPolicy` and `save_typed` docstrings updated; added
  `new_fresh_save_file(class_name)` returning a typed file with the live
  writer values (or `VALIDATION_FAILED` for unsupported classes). Schema/CDO
  defaults unchanged.
- `tests/gameplay/test_bcs_save_codec.py` (+.../-...): `bcs_savegame_future_data_version.sav`
  moved into the tolerant typed round-trip and `STRICT_VALID`; rewritten
  `test_future_data_version_policy` (both policies load v4, values preserved,
  byte-exact re-save); `test_default_files` asserts CDO defaults stay 0/`""`;
  new `test_fresh_save_writer_values` (GameData v19 1812 B; fresh SystemData
  1866 B sha256 `7f28e230...` matching the live capture; bad class rejected);
  expanded `test_save_data_version_validation` (saves/loads 0..5, 19,
  INT32_MAX under both policies with byte-exact preservation; rejects -1,
  INT32_MIN, 2^31, bool, float, str, None on save and -1 on load under both
  policies); CLI tests now round-trip/inspect the future-data-version vector.
- `tools/gameplay/gen_save_vectors.py`: `bcs_savegame_future_data_version.sav`
  is now built with `C.save_typed(_set_values(..., SaveDataVersion=4))`
  (bytes/hash identical, `908d8325...`); provenance description updated to
  "generic and typed round-trip OK and the value is preserved (no host cap;
  live original writer emits GameData v19, SystemData v1)".
- `tests/gameplay/save_vectors/manifest.json`: regenerated via
  `gen_save_vectors.py --write`; only the future-data-version description
  changed, all 20 vectors unchanged (32,193 B total, 11/11 pinned hashes
  match).
- `tools/gameplay/build_save_format_analysis.py`: policy rows for
  `SaveDataVersion > 3` (accepted/preserved, live v19/v1 evidence) and
  `< 0` (host sanity check); `save_data_version` fields added to strict/tolerant
  policy dicts; open-item note for the live original captures; expected
  unittest count updated 73 -> 74.
- `analysis/gameplay/save_format_recovered.json`: regenerated via
  `build_save_format_analysis.py --write`; 81,111 B, sha256
  `d927ca11728af4652525eda75a97094e669742b25a229b5c10763a45fca901bc`
  (previously 80,423 B, `e17cac06...`).
- `docs/gameplay/save_format_recovered.md`: policy bullets, policy table,
  `SaveDataVersion` validation paragraph, schema rows for `BCS_SaveGame` and
  `BCS_SystemSaveGame` (live v19/v1/`en` values, fresh writer), vector table
  row, expected test count/hashes, coverage note, reconciliation note.

No binary vectors, original captures, original exe files or secrets are
committed.

## Verification

All commands run from `C:\dgps4-a2\repo` with `python -X utf8` (Python 3.x
stdlib only), 2027-01-01T05:08-05:10Z. Live captures are in scratch
`C:\dgps4-a2\work\fix10_agent2\live\` (not committed).

1. Targeted unit tests:
   ```
   python -X utf8 -m unittest tests.gameplay.test_bcs_save_codec -v
   Ran 74 tests in 0.122s
   OK
   ```
2. Vector generator / manifest check:
   ```
   python -X utf8 tools/gameplay/gen_save_vectors.py --check
   20 vectors + manifest.json checked, 0 failure(s), pinned spec hashes 11/11 match
   ```
3. Analysis builder/regeneration check:
   ```
   python -X utf8 tools/gameplay/build_save_format_analysis.py --check
   OK C:\dgps4-a2\repo\analysis\gameplay\save_format_recovered.json (81111 bytes sha256 d927ca11728af4652525eda75a97094e669742b25a229b5c10763a45fca901bc)
   ```
4. Cross-validator:
   ```
   python -X utf8 tools/gameplay/validate_save_format.py
   OK analysis/gameplay/save_format_recovered.json matches schema + builder; 20 vectors checked (32193 bytes), pinned spec hashes 11/11 match; analysis sha256 d927ca11728af4652525eda75a97094e669742b25a229b5c10763a45fca901bc
   ```
5. C++ fixture consistency (unchanged bytes):
   ```
   python -X utf8 tools/save/gen_bcs_fixtures.py --check
   14 fixtures (checked), 0 failure(s)
   ```
6. CLI typed round-trips on live original captures and the v4 vector:
   ```
   python -X utf8 tools/gameplay/bcs_save_codec.py roundtrip work\fix10_agent2\live\GameData_live.sav
   ROUNDTRIP_OK ... generic size=2190 sha256=29699fef643e2bcf208cce72b8d7ef33be44cd0794bc84f4a38ba176d4d6dd72
   TYPED_ROUNDTRIP_OK ... class=/Script/Bacchus.BCS_SaveGame unknown=0

   python -X utf8 tools/gameplay/bcs_save_codec.py roundtrip work\fix10_agent2\live\GameData_live_run2.sav
   ROUNDTRIP_OK ... generic size=2190 sha256=67899788d0fa0522a5b0053e4583b7398bcded1f010cc6a507cba56694d9f80a
   TYPED_ROUNDTRIP_OK ... class=/Script/Bacchus.BCS_SaveGame unknown=0

   python -X utf8 tools/gameplay/bcs_save_codec.py roundtrip work\fix10_agent2\live\SystemData.sav
   ROUNDTRIP_OK ... generic size=1866 sha256=7f28e2308ec9b68e2b4735bce0e1529629639698708b70d2e517e0a81c67bcb0
   TYPED_ROUNDTRIP_OK ... class=/Script/Bacchus.BCS_SystemSaveGame unknown=0

   python -X utf8 tools/gameplay/bcs_save_codec.py roundtrip tests\gameplay\save_vectors\bcs_savegame_future_data_version.sav
   ROUNDTRIP_OK ... generic size=1812 sha256=908d832592b96003fbc0617b80bd45a00bbbe919ea6878a1a2d074630518e343
   TYPED_ROUNDTRIP_OK ... class=/Script/Bacchus.BCS_SaveGame unknown=0
   ```
7. `info` (default strict policy) on live GameData:
   ```
   class /Script/Bacchus.BCS_SaveGame
   SaveDataVersion 19 Coins 100 AlcoholMax 15 UnlockedDrinkIDs [10, 20]
   unknown []
   typed_error present? False, value_count 46
   ```
8. Independent script `work\fix10_agent2\verify_live.py` (output saved at
   `work\fix10_agent2\verify_live_output.txt`, exit 0):
   - `GameData_live_run1`: strict and tolerant both `load_ok=true`,
     `SaveDataVersion=19`, `Coins=100`, `AlcoholMax=15`,
     `UnlockedDrinkIDs=[10,20]`, `SeenSkillRanks={1:0,2:0,3:0}`,
     `LastSavedTime=639343702546640000`, `unknown=[]`,
     `roundtrip_byte_exact=true` (sha256 `29699fef...`).
   - `GameData_live_run2`: same, `LastSavedTime=639343705084250000`,
     byte-exact sha256 `67899788...`.
   - `SystemData_live`: strict/tolerant load ok, `SaveDataVersion=1`,
     `CultureName="en"`, byte-exact sha256 `7f28e230...`.
   - Fresh writer: `new_fresh_save_file(SystemData)` 1866 B sha256
     `7f28e230...`, `byte_identical=true` vs live capture;
     `new_fresh_save_file(GameData)` 1812 B sha256
     `e3ec5b058ffcf78e19cf069451434c6c7ab0fa7df90b6e0a7bdbe44fca2944bd`,
     properties `["SaveDataVersion"]`, typed round-trip true.
   - Local patched copy of agent-33's `python_checks` against
     `work\fix10_agent2\a33live` + `src\save\tests\fixtures`:
     `LIVE-GD-PY=true`, `FUTURE-DATAVERSION-PY=true` (strict load ok,
     `strict_save_data_version=4`, byte-exact), `LIVE-SYS-PY=true`,
     `FILEVERSION4-PY-TOLERANT=true` (strict load false, tolerant load ok,
     byte-exact re-save).
9. Negative controls: mutating encoded GameData `SaveDataVersion` to `-1`
   raises `VALIDATION_FAILED: BCS_SaveGame.SaveDataVersion -1 is negative`
   under strict and tolerant load; unit tests cover save/load rejection of
   negative, non-int and out-of-range values.
10. Full `tests/gameplay` discovery (for awareness):
    `Ran 544 tests in 29.676s; FAILED (failures=4, skipped=8)` — the 4
    unrelated/environment failures listed in Findings.

Pinned vector hashes remain 11/11; `bcs_savegame_default.sav`
(`f447f99c...`, 1763 B), `bcs_system_default.sav` (`4bc2ebde...`, 1769 B),
`bcs_savegame_future_data_version.sav` (`908d8325...`, 1812 B) and
`bcs_system_culture.sav` (`d007c2b8...`, 1869 B) are unchanged.

## Handoff / Next steps

For owner agent-30 (`fix10`) and par07 owner agent-34:

1. Apply the same cap removal to the C++ save/runtime layer:
   `bcs_save.hpp:50` (`kCurrentBcsSaveDataVersion`), `bcs_save.cpp`
   (`1058`, `1074`, `1198`, `1214`), `bcs_runtime.cpp` (`182-186`, `217`, `224`
   — stop resetting fresh saves to 3) and `bcs_runtime.h:14`. Preserve any
   int32 >= 0 `SaveDataVersion` on load/save like the Python reference; keep
   negative/non-int rejection if desired (labelled host sanity check).
2. Make fresh runtime saves emit GameData `SaveDataVersion=19` and SystemData
   `SaveDataVersion=1`, `CultureName="en"` (SystemData writer expected
   byte-identical to the live capture `7f28e230...`); keep CDO defaults 0 so
   the pinned zero-property fixtures stay valid. The INI writer, legacy
   DGRS-to-BCS migration (copy-not-move + active-root rollback on failure per
   agent-19) and PS4 console verification remain owner scope.
3. Push `agent-30/fix10`; then run agent-43's acceptance harness
   (`tools/rev/fix10_agent43_runtime_bcs_acceptance.py --gate`, target 26/26)
   and agent-33's probe `--expect-fixed` (target 19/19) on the fixed tree.
   **Patch agent-33's probe first:** in
   `tools/rev/fix10_agent33_live_capture_probe.py:176` change
   `vals["SeenSkillRanks"].entries` to `vals["SeenSkillRanks"].items()` (or
   `dict(vals["SeenSkillRanks"]).items()`), otherwise the Python section now
   raises `AttributeError` once v19 load succeeds.
4. Update `docs/gameplay/save_format_host.md` (lines 190, 279, 342, 349, 500)
   and the `tools/save/gen_bcs_fixtures.py` docstring ("host must refuse") to
   match the fixed C++ behavior, and re-run/re-pin agent-46's audit because
   `bcs_save_codec.py` and `save_format_recovered.json` hashes changed.
5. Merge/review this helper branch `agent-2/help-fix10` (7 files changed,
   based on `a520f1f1`); it contains no C++ or binary vector changes and
   keeps all 11 pinned spec hashes intact.
