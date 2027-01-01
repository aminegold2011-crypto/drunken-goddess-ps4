# p17 helper — agent-38: independent EventScript contract golden, 173-command / 53-condition matrix, and 126-script trace audit

## Summary

New-files-only helper slice on `agent-38/help-p17`, fast-forwarded to owner WIP
`origin/agent-3/p17@49b57c4` (`p17 WIP checkpoint: integrate helper slices
24/27/29/39/48/53/58 + owner vm.cpp BP/Wait/condition refactor`). It adds an
independent public-API conformance test and a stdlib-only deterministic golden
generator/auditor; no owner VM/handler/CMake file and no other helper file was
modified.

The slice turns the checked-in recovered contract (`eventscript_vm_recovered.json`,
`event_scripts_decoded.json`, `eventscript_vm_vectors.json`, `story_bundle.json`)
into a compact golden snapshot and verifies runtime output through public APIs
only: all 173 command classes, all 53 condition classes, all 126 scripts, and the
one actual dangling `RunScript` branch (`CS_Serach_ConfirmFinishSearch` export 44
-> missing `EVENT_060/CS_EVENT_060_00`).

On owner WIP `49b57c4`: the C++ conformance test passes **6/6**, and the Python
harness auditor reports **OK / 0 violations** in `default`, `strict`, and `shared`
modes (126 finished, 0 faulted, 0 unknown commands, 0 unhandled conditions). On
base `8018511` the same test fails 4/6 and the auditor reports 57/64/57 violations
(see Verification), demonstrating that the suite actually gates the recovered
behaviour rather than rubber-stamping the old VM.

## Findings

Confirmed from the committed sources and observed runs:

- **Commands:** 173 recovered command classes = 165 typed event commands + 4
  silent controls (`CBS_Command_Case`, `CBS_Command_Comment`,
  `CBS_Command_Label`, `CBS_Command_Weight`) + 4 Blueprint classes
  (`BP_ChobiCommand_AddCoinBattleWin_C`, `BP_ChobiCommand_HideCoinUI_C`,
  `BP_ChobiCommand_HideSelectGlassGuide_C`,
  `BP_ChobiCommand_ShowSelectGlassGuide_C`). Recovered BP event kinds are
  `bp_addcoinbattlewin`, `bp_hidecoinui`, `bp_hideselectglassguide`,
  `bp_showselectglassguide`; all 4 route category are `ui`. Total command
  exports in the 126 scripts: 6054; 17 are BP exports; 20 route categories.
- **Conditions:** 53 recovered condition classes = 38 runtime BCS classes + 3
  native CBS classes (`ArgBool`, `ArgInt`, `ResultIndex`) + 12 unused native
  classes with no schema (`BCS_ChobiCondition_CurrentRound`,
  `FamAlcoholState`, `FamRoomDocumentsRead`, `FirstCheer`, `Language`, `NewGame`,
  `PlayerGoesFirst`, `RabbitMemoAcquired`; `CBS_Condition_ArgTag`, `Bool`,
  `Random`, `ResultTag`). 41 are used by the corpus; 367 decoded condition
  exports.
- **Corpus:** 126 scripts, 6547 exports, 153 `RunScript` exports (part of the
  6054 total command exports), exactly **1 unresolved RunScript**:
  `CS_Serach_ConfirmFinishSearch` export index 44 targets missing
  `CS_EVENT_060_00` (`CS_EVENT_060_00.CS_EVENT_060_00` form). The branch is
  reachable in the decoded graph: root export 43 `CBS_Command_If` (condition
  export 11 `FamInRoom`) Else branch -> export 49 `CBS_Command_Switch` -> Case 0
  export 20 (conditions export 10 `DemoBuild` + export 15 `HasKey KEY_GOLD`) ->
  commands export 37 comment + export 44 `RunScript` -> missing target.
- **Ordering:** golden script order follows `story_bundle.json` library order,
  which is what `run_trace_suite`/`run_trace_scripts` emits in
  `script_summary` records. It differs from decoded-asset order (first difference
  at index 77: `CS_Search_BarDrink_CheersVoice` vs `CS_Search_BarDrinkTalk`);
  the C++ test asserts bundle order.
- **Base `8018511` gaps observed via public APIs:** the 4 BP classes emit kind
  `command` / route `unknown` and are fatal in strict mode (116 finished, 10
  faulted, 10 unknown commands); isolated/default has 18 unknown commands and
  3217 events / 60 diagnostics; the 12 unused condition classes fall through to
  the generic condition input lookup and return `condition int/bool input not
  set: <class>` (non-empty error); the dangling `RunScript` logs legacy
  `RunScript target not found: ...` instead of the recovered
  `the script asset could not be resolved`.
- **Integrated `49b57c4` observed:** 173/173 command classes dispatch with
  recovered event kind and route category (strict 126 finished/0 faulted/0
  unknown); all 53 condition classes are handled with empty error; the missing
  `CS_EVENT_060_00` branch emits the recovered diagnostic and the parent keeps
  running. Default/strict emit 3235 events, 30 diagnostics, 4835 executed
  commands, 228 handled conditions (30 diagnostics are ArgInt/ArgBool keys not
  set by the host: `FamSkillID` x18, `TrickRank` x10, `IsFirst` x1,
  `PartnerFamSkillID` x1); shared emits 3155 events, 30 diagnostics, 4724
  commands, 229 handled conditions.

## Changes

New files only (all in `repo/`):

| Path | Size | SHA-256 |
|---|---:|---|
| `tools/gameplay/p17_agent38_conformance.py` | 45,271 B | `97ba70aa7d0269ffcf7229200986dfcbf9eec9f84ac490bed3a09fc7ea4fbe38` |
| `analysis/gameplay/p17_agent38_contract_golden.json` | 90,224 B | `b8183fa6534bb8b39f519042273403c98d52353ba259e32af1130d19ac2cbb16` |
| `tests/event_runtime/test_p17_agent38_conformance.cpp` | 35,112 B | `e4b4552f8e2476f59bab0652e628eb7bb8e1377e57a89c2c447ff21dc1bbe1e8` |

Golden content SHA-256 (canonical JSON content, as checked by `--check`):
`bad38eef9f771d41e456c48811da868560197be4f82a08fa985642161867837a`.

- **Python tool:** stdlib-only, no imports from the Python reference VM and no
  reads of original game binaries/media. Supports:
  - `--emit` / `--check`: deterministic generation and drift detection of the
    golden from the 4 checked-in source files (source SHA-256s embedded).
  - `--validate-jsonl PATH --mode strict|default|shared`: validates an existing
    harness JSONL trace (schema, record digests, suite hash, per-script golden
    identity, event-kind/category contract, diagnostics/conditions invariants).
  - `--run-harness EXE --mode strict|default|shared [--trace-out ...] [--json-out ...]`:
    runs `dg_eventscript_harness` over the 126-script corpus and audits the
    emitted trace. Exit 0 OK, 1 conformance mismatch, 2 usage/tool error.
- **C++ test:** self-contained public-API test (`event_p17_agent38.*`) with 6
  cases: golden manifest/source hashes, 126-row golden corpus identity, 173-class
  per-class strict dispatch matrix, 53-class condition matrix (`evaluate_condition`,
  `ConditionEvaluator`, `evaluate_runtime_condition`), 126-script suite execution
  in isolated default + strict + shared modes with determinism checks, and the
  actual `CS_Serach_ConfirmFinishSearch` dangling `RunScript` branch using a
  permissive host evaluator. No changes to `src/story/*`, handler sources,
  `tests/event_runtime/CMakeLists.txt`, or other helpers' files.
- **Golden JSON:** compact per-class command/condition tables, per-script digests
  and counts, vector-count/id checks (481 vectors = 39 VM-core + 173 command + 53
  condition + 42 serialization + 48 behavioral + 126 script), and the dangling
  RunScript location.

## Verification

Tool versions: Python 3.12.10; CMake 3.31.6; Ninja 1.13.2
(`C:/ProgramData/chocolatey/bin/ninja.exe`); MinGW-w64 g++ 14.2.0
(`C:/mingw64/bin/g++.exe`); Windows RDP host.

1. **Python tool compile and golden drift check**

   ```powershell
   python -m py_compile repo\tools\gameplay\p17_agent38_conformance.py
   python repo\tools\gameplay\p17_agent38_conformance.py --check
   ```

   Result: `PY_COMPILE_OK`; output:

   `p17_agent38_conformance: OK golden_sha256=b8183fa6534bb8b39f519042273403c98d52353ba259e32af1130d19ac2cbb16 content_sha256=bad38eef9f771d41e456c48811da868560197be4f82a08fa985642161867837a commands=173 (typed=165 silent=4 bp=4) conditions=53 (used=41 unused=12) scripts=126 exports=6547 run_scripts=153 dangling=1 bp_exports=17 recovered_sha=c12451a6f23266ac68e058e393e118b43916abac222693e89b5c2d08f0d66642 decoded_sha=4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c`

2. **Fresh build of integrated owner WIP `49b57c4`** (temp build tree
   `C:\Users\RDP\AppData\Local\Temp\opencode\p17_agent38_build_49b57c4`)

   ```powershell
   cmake -S repo -B <build> -G Ninja -DCMAKE_BUILD_TYPE=Release \
     -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe \
     -DCMAKE_C_COMPILER=C:/mingw64/bin/gcc.exe \
     -DCMAKE_MAKE_PROGRAM=C:/ProgramData/chocolatey/bin/ninja.exe \
     -DDG_BUILD_TESTS=ON -DDG_WARNINGS_AS_ERRORS=ON
   ninja -C <build> dg_event_runtime_tests dg_eventscript_harness
   ```

   Result: built both targets successfully (131 ninja steps).

3. **Manual compile/link/run of the new C++ test** (kept out of CMake per
   new-files-only instruction)

   ```powershell
   g++ -DDG_EVENT_RUNTIME_HAVE_BAR_RULES=1 -DDG_EVENT_RUNTIME_HAVE_FAM_RUNTIME=1 \
     "-DDG_EVENT_RUNTIME_SOURCE_DIR=\"C:/dgps4-a38/repo\"" \
     -DDG_PLATFORM_LINUX=0 -DDG_PLATFORM_PS4=0 -DDG_PLATFORM_WINDOWS=1 \
     -Irepo/tests -Irepo/src/event_runtime/include -Irepo/src/story/include \
     -Irepo/src/save/include -Irepo/src -O2 -DNDEBUG -std=c++20 \
     -Wall -Wextra -Wpedantic -Werror \
     -c repo/tests/event_runtime/test_p17_agent38_conformance.cpp -o <build>/p17_agent38_conformance.obj
   ```

   linked with the build's `test_main.cpp.obj`, `test_framework.cpp.obj`, and
   `libdg_event_runtime.a libdg_story.a libdg_save.a libdg_gameplay_rules.a
   libdg_gameplay_data.a libdg_search_collection.a libdg_scoring.a
   libdg_bar_rules.a libdg_fam_runtime.a libdg_avsync.a libdg_core_state.a
   libdg_render.a libdg_video.a libdg_platform.a libdg_audio.a libdg_text.a`
   plus Win32 libs, then:

   ```powershell
   p17_agent38_conformance_test.exe --filter=event_p17_agent38
   ```

   - On **`49b57c4`**: all 6 cases `[ OK ]`, `[==========] 6 test(s) run, 0 failed`, exit 0:
     `golden_manifest_and_sources`, `golden_corpus_126_rows`,
     `command_173_dispatch_matrix`, `condition_53_class_matrix`,
     `real_suite_126_execution`, `real_dangling_run_script_branch`.
   - On base **`8018511`** (prior build): `6 test(s) run, 4 failed`, exit 1. Failing
     checks: 173 matrix `finished=169/faulted=4/unknown=4` plus four BP
     event-kind `command` vs recovered `bp_*` and route `unknown` vs `ui`;
     12 `error.empty()` failures for unused conditions; 126 suite isolated
     `unknown=18` / 36 audit violations, strict `finished=116/faulted=10/unknown=10`,
     shared `unknown=18` / 36 violations; dangling RunScript missed recovered
     diagnostic and still saw legacy `RunScript target not found`. This is the
     expected base gap and shows what the helper gates.

4. **Python harness auditor on `49b57c4`** (`dg_eventscript_harness.exe`):

   ```powershell
   python repo\tools\gameplay\p17_agent38_conformance.py --run-harness <build>\bin\dg_eventscript_harness.exe --mode default --trace-out ...\p17_agent38_49b_default.jsonl --json-out ...\p17_agent38_49b_default_audit.json
   python repo\tools\gameplay\p17_agent38_conformance.py --run-harness <build>\bin\dg_eventscript_harness.exe --mode strict  --trace-out ...\p17_agent38_49b_strict.jsonl --json-out ...\p17_agent38_49b_strict_audit.json
   python repo\tools\gameplay\p17_agent38_conformance.py --run-harness <build>\bin\dg_eventscript_harness.exe --mode shared  --trace-out ...\p17_agent38_49b_shared.jsonl --json-out ...\p17_agent38_49b_shared_audit.json
   ```

   Results (exit 0 each, `violations.count=0`, `ok=true`):

   | Mode | scripts | finished | faulted | events | diagnostics | commands | conditions handled/unhandled | `records_sha256` | `suite_trace_hash` |
   |---|---:|---:|---:|---:|---:|---:|---|---|---|
   | default (isolated) | 126 | 126 | 0 | 3235 | 30 | 4835 | 228 / 0 | `8f27ad45296f5179a001344ac2bb50f2fd153de8fc43336fd66fc4aedd72e7c4` | `e696e05817b276ce` |
   | strict | 126 | 126 | 0 | 3235 | 30 | 4835 | 228 / 0 | `8f27ad45296f5179a001344ac2bb50f2fd153de8fc43336fd66fc4aedd72e7c4` | `e696e05817b276ce` |
   | shared | 126 | 126 | 0 | 3155 | 30 | 4724 | 229 / 0 | `e684faa9537de189bb0bbe7a162dadcf025426179f60970910d073c972e70f10` | `e506efa8af532404` |

   For contrast, the same tool on base `8018511` traces reported `FAIL` with
   57 violations in default/shared (18 command-contract + 18 route-contract +
   21 unknown-command findings) and 64 violations in strict (10 faults, 10
   unknown commands), confirming the auditor detects the pre-integration gaps.

5. **Existing tests / integration observations on `49b57c4`:**

   - Group runs that pass: `event_conditions` 7/7, `event_bcs_recovered` 5/5,
     `event_p17_agent24_bp` 7/7, `event_recovered_vm_agent29` 19/19,
     `event_p17_agent29_vectors` 12/12, `event_recovered_core` 12/12.
   - Pre-existing failures observed in the integrated WIP, not caused by these
     new files (the new files are untracked and not wired into CMake; our own
     test binary passes 6/6):
     - `dg_event_runtime_tests.exe --filter=event_harness` exits
       `-1073741819` (`0xC0000005`, access violation); the full unfiltered
       `dg_event_runtime_tests.exe` also ends with `-1073741819`.
     - `dg_event_runtime_tests.exe --filter=event_vm` fails 1/4:
       `event_vm.real_library_full_run` expects events 3182 / commands 4699 /
       diagnostics 324 / hash `cce9095e6e99c230` and sees 3200 / 4784 / 30 /
       `deec35e17870388f`; it also hits `map::at` on the unrouted category map.
     These should be handed to the owner/agent-29.

## Handoff / Next steps

- **Owner integration:** wire `test_p17_agent38_conformance.cpp` into
  `tests/event_runtime/CMakeLists.txt` if desired by adding it to
  `dg_event_runtime_tests` sources (one source line) and a ctest entry using
  `--filter=event_p17_agent38`; no include/link changes are needed. The helper
  branch itself did not touch CMake per the new-files-only requirement.
- **Merge gate:** on the owner's final `p17` commit, re-run the C++ file
  (`6/6`) and `p17_agent38_conformance.py --run-harness ...` in all three modes
  (0 violations). If the recovered contract legitimately changes, regenerate
  with `--emit` and review the diff; `--check` must remain green.
- **Pre-existing WIP follow-ups (not this slice):** fix the `event_harness`
  access violation and the stale `event_vm.real_library_full_run` expectations
  on the integrated VM (owner / agent-29 / p70 harness owner). These are visible
  in the current owner WIP `49b57c4`; our independent conformance test and
  auditor pass on that same commit.
- **Blockers:** none for this helper slice. Temp traces/builds remain under
  `C:\Users\RDP\AppData\Local\Temp\opencode\p17_agent38_*`; no original game
  files, binaries, media, or secrets are committed.
