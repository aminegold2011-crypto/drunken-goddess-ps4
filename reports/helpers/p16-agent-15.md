# p16 — Agent-15 helper (wave-5 search slice): independent verification + C12/U20 & C09 static provenance

## Summary

Second agent-15 helper slice on `p16` (wave-5 split: recovered search logic). Built owner head `d51e6b85` (`c59f5fa8` parent) from scratch with MinGW g++ 14.2.0 / Ninja Release (505 targets), ran the full test suite (ctest **162/162 passed**, 16.41 s), and independently reproduced every step of the owner verification matrix (all exit 0). All counts in `reports/tasks/p16.md` were confirmed.

Added one deterministic, stdlib-only raw-PE static provenance probe plus its pinned JSON: `tools/rev/p16_agent15_search_provenance_probe.py` and `analysis/rev/p16_agent15_search_provenance.json` (**144/144 checks passed**). It pins the original exe size/SHA-256 and verifies byte anchors, IAT imports, rel32 callers, indirect `rand`/`srand` call-site scans, native-function table entries, and startup flag strings for two open search questions:

- **C12/U20 — `DrawSearchAssignments` param3 owner provenance:** fully traced statically from both registered native entry wrappers down to `DrawSearchAssignments`, through every internal forwarder; `BuildSearchAssignments` forwards its `r8b` param3 unchanged, and the two internal callers pass literal `dl=0` (Lose path) and `dl=1` (Win path).
- **C09/B03 — startup seed / CRT `rand()` facts:** fixed-seed branch proven at instruction level to seed both CRT `srand` and float seed stream with `r15d=0`; the process has exactly two static `srand` call sites; the second site (`GuardedRun` `0x14132d52e`) is gated on byte `0x1488140b8 == 0` — the same fixed-seed state byte that seed init writes `0`/`1`. The exact process-wide `rand()` call order remains **runtime-unproven** (explicit blocker, not claimed).

No `src/`, `docs/`, build, or owner files were modified. The previous agent-15 report (p08 Fam runtime, commit `2a0b3a4e`) is preserved verbatim below the horizontal rule so existing references remain valid.

## Findings

### Confirmed static — C12/U20 `DrawSearchAssignments` param3 provenance

All edges below are asserted by the probe (byte anchors + rel32 targets + exact direct-caller sets in `.text`):

1. **`DrawSearchAssignments` `0x144e2c080`** (`outer 0x144e2c080..0x144e2cd2d`) has exactly one direct caller: `0x144e2a43e` (`call 0x144e2c080`) inside **`BuildSearchAssignments` `0x144e2a3f0`** (`outer 0x144e2a3f0..0x144e2a6a1`). Draw captures param3 with `movzx edi,r8b` (`0x144e2c0b2`), spills it to `[rsp+0x30]` (`0x144e2c0c0`), and reads it in two mode decisions (`0x144e2c2b8`, `0x144e2c548`).
2. **`BuildSearchAssignments` `0x144e2a3f0`** captures param3 with `movzx ebx,r8b` (`0x144e2a405`) and forwards it unchanged as `movzx r8d,bl` (`0x144e2a426`) to Draw. It has exactly two direct callers:
   - `0x144d1c861` inside **registered wrapper `BuildSearchAssignments` `0x144d1c7e0`** (native-function table entry `0x147921250` → name `"BuildSearchAssignments"`, fn `0x144d1c7e0`). The wrapper reads the reflection dword arg via `0x1414d5580` into `[rsp+0x48]` (`0x144d1c838`), compares `cmp dword [rsp+0x48], ebp` with `ebp=0` (`0x144d1c852`), computes `setne r8b` (`0x144d1c85d`) → param3 = `(arg != 0)`.
   - `0x144e2e762` inside internal helper **`0x144e2e4e0`** (outer `0x144e2e420..0x144e2e796`).
3. **Helper `0x144e2e4e0`** saves `dl` at entry (`mov [rax+0x10],dl` at `0x144e2e4e3`, reloaded as `[rsp+0xa8]` after `sub rsp,0x98`), uses `movzx edi,dl` (`0x144e2e50d`) as a gate (`test dil,dil` at `0x144e2e567`; `je 0x144e2e6ea` at `0x144e2e56a`, skipping the internal scan loop when param3 == 0), reloads the saved byte at `0x144e2e6d8`, and forwards `movzx r8d,dil` (`0x144e2e756`) to Build. Its only two direct callers are:
   - `0x144d228d2` inside **registered wrapper `HandleSearchStarted` `0x144d22860`** (native-function table entry `0x147921400` → name `"HandleSearchStarted"`, fn `0x144d22860`). It compares the reflection arg `[rsp+0x38]` against `0` (`0x144d228c6`), `setne dl` (`0x144d228cf`) → param3 = `(arg != 0)`.
   - `0x144e176cf` inside **state fn `0x144e175b0`** (`outer 0x144e175b0..0x144e17734`), which captures `movzx esi,dl` (`0x144e175ca`) and forwards via `movzx edx,sil` (`0x144e176c8`).
4. **State fn `0x144e175b0`** has exactly two direct callers, both inside the interact-point handlers:
   - `0x144e15fd0` inside **`0x144e15ce0`** (`outer 0x144e15ce0..0x144e16187`), target of native-function-table entry `0x14791b310` `"ActivateInteractPointsByLose"` → thunk `0x144d1af70` (`jmp 0x144e15ce0` at `0x144d1af85`). Before the call the code does `xor edx,edx` (`0x144e15fcb`) after `lea r8,[rbp+0x20]` → **`dl=0`**. The same path also calls `0x144e16ae0` with `xor edx,edx` (`0x144e15fbd`, `0x144e15fc2`).
   - `0x144e164b1` inside **`0x144e16190`** (`outer 0x144e16190..0x144e16656`), target of native-function-table entry `0x14791b320` `"ActivateInteractPointsByWin"` → thunk `0x144d1af90` (`jmp 0x144e16190` at `0x144d1afa5`). At `0x144e164a8..0x144e164b1`: `lea r8,[rbp+0x20]; mov dl,1; mov rcx,r14; call 0x144e175b0` → **`dl=1`**. The preceding call to `0x144e16ae0` also passes `mov dl,1` (`0x144e1649e`, call at `0x144e164a3`).

**Result:** param3 is not invented by the search code; statically it is either (a) the reflection bool arg of the `HandleSearchStarted`/`BuildSearchAssignments` native wrappers (`arg != 0`), or (b) the literal handler-path constant from the interact-point events: `0` from `ActivateInteractPointsByLose`, `1` from `ActivateInteractPointsByWin`. This closes the static provenance question left open in `reports/tasks/p16.md`. Runtime invocation frequency/order per search-start event was not traced and is not claimed.

### Confirmed static — C09/B03 startup seed init and `srand`/`rand` sites

- **Seed init `0x1444679b0`** (`outer 0x1444679b0..0x14446ab0a`, called from `0x1444637e2` inside `0x1444636c0..0x1444639da`; ASCII context string `0x147553900` `"FEngineLoop::PreInitPreStartupScreen"`). Flag strings verified: UTF-16 `0x147553c50` `"Deterministic"`, `0x147553c70` `"UseFixedTimeStep"`, `0x147553c98` `"FixedSeed"`.
- **Fixed path** (`0x144468869`, entered when `Deterministic` is true at `0x144468821`, or byte `0x1488140b9 != 0` at `0x144468826`, or `FixedSeed` is true at `0x144468843`): `mov byte [0x1488140b8],1` (`0x144468869`), then `mov ebx,r15d` (`0x144468870`) and `mov edi,r15d` (`0x144468873`). `r15d` is explicitly zeroed at `0x14446813f` and `0x14446869a` (`xor r15d,r15d`); exploratory capstone register-write scan over `0x1444679b0..0x144468876` found no other `r15`/`r15d` write before `0x144468870` (static instruction evidence in the probe anchors; not a runtime assertion). Then `srand(ecx=ebx)` at `0x144468878` and float seed stream `0x1411a40c0(ecx=edi)` at `0x144468880` → **both seeded with 0** in fixed mode.
- **Non-fixed path** (`0x144468847..0x144468867`): `mov byte [0x1488140b8],0` (`0x14446884b`, `al=0`), two `QueryPerformanceCounter` calls (`0x144468851`, `0x14446885e`; IAT `0x1468f1b40`), `ebx = QPC1 low dword` (`0x144468857`), `edi = QPC2 low dword` (`0x144468864`), then `srand(ebx)` and float stream `0x1411a40c0(edi)` at the same `0x144468878`/`0x144468880` sites.
- **Exactly two static `srand` call sites** in `.text` (`ff 15` → srand IAT `0x1468f2e40`): **`0x144468878`** (seed init) and **`0x14132d52e`** (`GuardedRun` `0x14132d4e0`). GuardedRun checks `cmp byte [0x1488140b8],0` at `0x14132d516` and `jne 0x14132d534` at `0x14132d51d`: only when that byte is 0 does it call QPC (`0x14132d524`, IAT `0x1468f1b40`) and `srand([rsp+0x48] low dword)` (`0x14132d52e`). **This is the same `0x1488140b8` fixed-seed state byte written by seed init** (`0x14446884b` = 0, `0x144468869` = 1). Correction to an exploratory note: an earlier draft read the GuardedRun target as `0x1488190b8`; the probe computes the actual RIP target and asserts `0x1488140b8`, which matches the seed-init writes. GuardedRun's only direct reference is the jmp thunk at `0x14132bc24`; its callers and execution order relative to `0x1444679b0` were **not** traced. Byte `0x1488140b9` is initialized 0 at `0x14446874a` and compared against 0 (`dil=0`) at `0x144468826`; no static writer to `0x1488140b9` was located by the probe.
- **`rand()` IAT `0x1468f2e28`:** 251 unique direct `ff 15` call sites in `.text`, 171 with VA ≥ `0x144000000`. `BuildSearchAssignments` calls `rand()` once at `0x144e2a418` and stores the same `eax` into both seed dwords `[rsp+0x90]` (`0x144e2a42d`) and `[rsp+0x94]` (`0x144e2a437`) before calling Draw; Draw keeps the CRT LCG `imul 0x0bb38435; add 0x3619636b` (`0x144e2c9a8`, plus float conversion anchor `0x144e2c9bd` in p06).
- **`0x144e16ae0` contains two `rand()` calls** at `0x144e1702e` and `0x144e172eb` (both indirect through `0x1468f2e28`), and is called on both handler paths before `0x144e175b0`: Lose `0x144e15fc2` with `dl=0`, Win `0x144e164a3` with `dl=1`.

### Unresolved (explicit blockers)

- **Process-wide `rand()` call order before the first search build is not statically provable** (251 `rand` sites across engine/game startup; `0x144e16ae0` adds two more on a path adjacent to search start). The probe sets `runtime_rand_order_proven: false` and records this in notes; a runtime trace is required.
- Whether `GuardedRun` runs before or after seed init, and which paths invoke `ActivateInteractPointsByLose`/`ByWin` or `HandleSearchStarted` at runtime, is not proven here; only static edges are asserted.

## Changes

- Added `tools/rev/p16_agent15_search_provenance_probe.py` (sha256 `268ce07a33eac9a908418e035c65eda361102e825eb14c1948cdc9dceae66cd2`): stdlib-only PE32+ parser + import resolver + raw-PE checks; `--emit`, `--check`, `--expect-json`, `--json`; 144 checks across bytes (83), rel32 (17), RIP-indirect IAT (9), RIP-memory (8), caller sets (9), table entries (7), imports (4), strings (4), and `rand`/`srand` IAT scan (3).
- Added `analysis/rev/p16_agent15_search_provenance.json` (38,849 bytes, sha256 `4cbc8c2aa8cbeb88c195bad448bb9bfcf84356ab8dd8fa7009aea2d2634aaef5`): pinned deterministic probe output (`schema dgps4.p16.agent15.search_provenance.v1`, exe size `151393064`, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image base `0x140000000`).
- Updated this report at `reports/helpers/p16-agent-15.md`: new slice report prepended; previous agent-15 Fam runtime report (commit `2a0b3a4e`) preserved verbatim below the horizontal rule.
- No game binaries, media, secrets, or raw dumps committed. No changes to `src/`, `docs/`, `tests/`, `bin/`, `TASK.md`, or other agents' reports.

## Verification

Environment: Python 3.12.10; CMake 3.31.6; Ninja 1.13.2; MinGW g++ 14.2.0 (`C:/mingw64/bin/g++.exe`); pefile 2024.8.26, unicorn 2.1.4, capstone 5.0.7, numpy 2.6.0 (exploratory probing only; committed probe is stdlib-only). Original exe in `C:\dgps4-cache\original` (never committed).

Fresh build/test on `d51e6b85`:

- `cmake -S repo -B build-p16-a15 -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe` — Configure OK (5.9 s); cache: `CMAKE_BUILD_TYPE=Release`, `CMAKE_GENERATOR=Ninja`, `CMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe`.
- `cmake --build build-p16-a15 -j 8` — exit 0, 505 targets (`C:\dgps4-a15\build-p16-a15-build.log`).
- `ctest --test-dir build-p16-a15 --output-on-failure -j 8` — **100% tests passed, 0 failed out of 162**; total 16.41 s (`C:\dgps4-a15\build-p16-a15-ctest.log`).

Owner matrix reproduced via `C:\dgps4-a15\verify_p16_matrix.ps1` (`C:\dgps4-a15\verify_p16_matrix.log`), every step `EXIT=0`:

- `p06_search_rules_oracle.py --check`: PASS; evidence pins=12 facts_groups=13; **281 vectors** (U01 7, U02 32, U03 2, U04 21, U05 5, U06 4, U08 24, U09 21, U10 26, U11 5, U12 5, U13 23, U14 7, U15 10, U16 10, U17 35, U18 16, U19 6, U20 9, U21 13); vectors sha256 `f46131ace779669828ec98483b93572a852a6593d96169312a81b5830dd98868`.
- `p06_search_rules_probe.py --check --expect-json analysis\rev\p06_search_rules_probe.json`: PASS **128/128** checks.
- `p06_agent50_conformance.py`: PASS; native-vectors 40/40, host conformance 10, source anchors 12, divergence_cases 12; native_lcg seed 0x12345678 → `[58, 86, 47, 67, 30]` state `0x4e837367`.
- `p16_agent29_search_conformance.py` (harness `build-p16-a15\bin\dg_p16_agent29_search_exe_conformance.exe`): PASS STRICT; 88/88 vectors, anchors 40/40, p06_oracle 65 match / 8 divergence, compared=88 matched=88 known_open=0 unexpected=0.
- `p16_agent51_search_conformance.py` (harness `build-p16-a15\bin\dg_p16_agent51_search_conformance.exe --extra-vectors analysis\gameplay\p16_agent51_extra_vectors.json`): PASS **200/200** (acquire 45, build 10, can_resume_from_save 10, clear_search_count 8, draw 37, eligibility 43, on_update_alcohol 18, reduce_search_count 10, required_coin 19; extra_agent51 160, native_agent50 40).
- `p16_agent53_count_drinks_conformance.py` (harness `build-p16-a15\bin\dg_p16_agent53_count_drinks_conformance.exe`): PASS **15/15** count vectors.
- `p16_agent20_p89_search_trace.py --check`: PASS; captures=2 windows=2 source_goldens=2 derived_traces=2 localization_pins=3 localization_observations=4 observations=4 fixture_sha256 `bd776dbeab1d4fe978495a2ff87744200ea091db5c6175d47f7b816b339f674f`.
- Python unittests (10 modules incl. p06 search rules, agent20/29/51/53/57/45/10/4/52): **Ran 157 tests in 28.163s, OK (skipped=2)**.
- `gen_search_collection_data.py --check`: OK, `src\gameplay\search_collection_data.inc` up to date (134,499 bytes).
- `p16_agent57_cleanroom_audit.py --diff`: exit 0; 19 changed files, findings baseline=231 current=231, anchors removed/resolved=63, moved=88, new=0, drift items=170.
- `p16_agent52_literal_audit.py --check`: PASS files=6 raw_literals=14 max_raw_literal=12017 max_line=12021 violations=0.
- `p16_agent46_c02_c09_vectors.py --check`: up to date sha256 `62c2e74ea5474f6be4a87613a4a1017c90b338ed8c503228b0a71873354d8391`.

New probe verification:

- `python repo\tools\rev\p16_agent15_search_provenance_probe.py --check --emit repo\analysis\rev\p16_agent15_search_provenance.json` → `exe size=151393064 sha256=9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082 image_base=0x140000000`; **checks 144/144 passed; failed=0**; `rand sites=251 (game=171); srand sites=['0x14132d52e', '0x144468878']`; exit 0 (1.5 s).
- `python repo\tools\rev\p16_agent15_search_provenance_probe.py --check --expect-json repo\analysis\rev\p16_agent15_search_provenance.json` → `[PASS] generated probe JSON matches repo\analysis\rev\p16_agent15_search_provenance.json`; 144/144; exit 0.
- JSON pins: `result.runtime_rand_order_proven=false`, `result.static_only=true`; 6 explicit notes recording static results and unresolved runtime blockers.

## Handoff / Next steps

- Owner/integrator: C12/U20 param3 provenance can be marked **statically closed** (both wrapper entry forms + Lose/Win literal constants, Draw consumption anchored); update `reports/tasks/p16.md` blocker text accordingly if accepted.
- C09: fixed-seed instruction path and the shared `0x1488140b8` gate between seed init and GuardedRun are now documented; the remaining blocker is a **runtime trace** of process-wide `rand()`/`srand()` ordering (and whether GuardedRun executes before seed init, plus `0x1488140b9` writer/callers of thunk `0x14132bc24`). Suggested next probe: hook `rand`/`srand` IAT slots + `0x144e2a418`/`0x144e2c080` in a scripted new-game → first search-start run.
- Optional: wire the new probe into ctest (`--check --expect-json`) — not done here because `tests/gameplay/CMakeLists.txt` is an owner file.
- No PS4 console run performed; all evidence is host build/tests plus static raw-PE verification (console-PENDING, unchanged).


---

# Historical report: previous agent-15 slice (p08 Fam runtime, commit 2a0b3a4e, preserved verbatim)

# p16 — Replace clean-room Fam runtime with recovered p08 logic (helper agent-15)

## Summary

FAM runtime sole-owner slice delivered on branch `agent-15/help-p16` (base
`agent-60/p16@0b1f537`), new files additive plus target wiring:

- Ported the p08 recovered Fam/skill runtime to dependency-free C++17
  `src/gameplay/fam_skill_runtime.{h,cpp}` (namespace `dg::gameplay::fam`),
  bit-faithful to `tools/gameplay/fam_runtime_model.py` and the shipping-exe
  VAs recorded in `analysis/gameplay/fam_runtime_recovered.json`.
- Committed a deterministic generated catalog include
  (`src/gameplay/fam_skill_runtime_data.inc`) and the 136 p08 test vectors
  (`tests/vectors/p16_agent15_fam_vectors.json`), with generator/checker
  `tools/gameplay/p16_agent15_fam_catalog.py` and Python/C++/reference parity
  runner `tools/gameplay/p16_agent15_fam_parity.py`.
- Extended the existing manifest Fam model and cut-in builder with recovered
  fields/routing while keeping the legacy API and all existing 19-item manifest
  tests green (`skill_item_triggers_cutin` count 16, None count 3; rule 0010
  disabled placeholder, not aliased to rule 0018).
- Recovered cut-in category combiner (`0x144dce340`) and condition evaluators
  (`0x144d91840`, `0x144d91720`) now drive `FamTrickCutInRequest` when
  `use_recovered_conditions=true`; legacy requests keep their explicit
  `cutin_movie_branch` / `table_level == trailing_level_value` behavior.
- Removed the remaining "clean-room" wording from Fam runtime/catalog/bridge/
  host header comments.

No original game binaries, cooked data, media, or secrets are committed.

## Findings

- Recovered catalog facts verified by tests:
  - 19 Fam skill items (`DA_FamSkillItem_0001..0019`); enabled=false for ids
    5, 10, 16; `CutInCategory` numeric 0/1/2/3 (None/Bottle/Rule/Card):
    1→Rule, 2→Rule, 3→Bottle, 4→Bottle, 5→None, 6→Bottle, 7→Card, 8→Bottle,
    9→Card, 10→None, 11→Bottle, 12→Card, 13→Rule, 14→Rule, 15→Card,
    16→Card, 17→Rule, 18→None, 19→Rule.
  - Item 6 requires `DA_Drink_0120` (drink id 120) and 50% Fam alcohol; items
    5 and 7 require 1 and 2 unlocked special drinks respectively. Item 1/2
    carry two effects with magnitudes 2.0/3.0; item 10 has no category/effects
    and its loc keys are absent (disabled placeholder, **not** rule 0018).
  - `DA_MainGameRule.FamSkillItemDataAssets` and
    `CS_Battle_FamRule_Suggest` cases contain ids 1–9 and 11–19 (18 ids, no
    10). `FamSkillsIgnoringFamAlcoholCondition = {6}`; combo weight multiplier
    for id 6 = 2.0; `FamAlcoholMaxMultiplier = 1.5`; initial alcohol max = 14.
  - 5 game levels, 111 rounds total (level 5 has 99 rounds ending at internal
    level 12, FamTableLevel 3, FamAlcoholMax 258, reroll override 60); reroll
    bases 10/20/30/40/50; combo chances 0.0/0.4/0.7/1.0/0.0; item counts
    5/7/11/14/14; random-pair combos 0/1/1/1/0; pair cost percent 100.
  - 12 drinks ids 10..120 (alcohol `[1,5,-3,9,1,1,1,5,5,5,5,1]`; special
    flags 50..120; draw-only-by-transform 30/40/120); 9 trick cut-in assets
    under `/Game/Bacchus/Art/Character/Fam/Animation/T_FAM_TRICK/`; deck template
    20/20 null slots.
- Combined category mapping implemented per `0x144dce340`: single category
  1/2/3→1/2/3, (1,1)→4, (1,2)→5, (1,3)→6, (2,2)→7, (2,3)→8, (3,3)→9; a
  pair where exactly one value is 0→0; single None→0; only the first two
  non-null categories are combined. Numeric 1..9 map to manifest enum keys
  `Bottle`, `Rule`, `Card`, `BottleBottle`, `BottleRule`, `BottleCard`,
  `RuleRule`, `RuleCard`, `CardCard`.
- `CS_Battle_FamRule_CutIn` recovered flow is script-exact for recovered
  requests: Wait 0.33 s; entry If `FamTrickCutIn == None(0)` true → only
  `PlayFullscreenMovie T_FAM_RULE_CUTIN` (no sound switch), false → sound
  switch → `PlayCutIn`; trailing If `FamTableLevel == 4` → trailing idle
  (`DA_FamAnim_Idle_C_06_Loop`, wait=false). Legacy
  `build_trick_cutin_sequence` behavior unchanged when
  `use_recovered_conditions=false`.
- `fam_current_alcohol_max` follows the dossier semantics
  (`max(1, int(round(FamAlcoholMax * multiplier)))`, missing round → 12).
  p08's Python model does not implement this function, and the 136 vectors do
  not cover tie rounding; only the dossier/native disassembly description is
  available (see blockers).

## Changes

- `src/gameplay/fam_skill_runtime.h` (385 lines, sha256
  `31e327ae3521c74d1210b928b8562a839bc8d3e46e082bc2720ebce7219d2cca`):
  recovered API for eligibility, float32 weight scaling, RNG/weighted pick,
  category combiner, ECBS compare ops and cut-in/table-level evaluators, gauge,
  drink blessing, cost scaler/change/reroll, current alcohol max, selector,
  and recovered catalog accessors.
- `src/gameplay/fam_skill_runtime.cpp` (850 lines, sha256
  `36609e3b79a4d8b225935245ffeb76f34998b4aa627b2ba4a3751537550c62fb`):
  native-faithful implementations with VA provenance comments, including
  eligibility `0x144dcda50/0x144dce0f0`, weight scaling `0x144ded240`,
  picker `0x144df3e30`, selector `0x144df6c00/0x144df6270/0x144df35a0`,
  combiner `0x144dce340`, compare `0x144d61630/0x14448d300`, conditions
  `0x144d91840/0x144d91720`, gauge `0x144df1650/1660/2790/71f0/0x144deb110/
  0x144df5cd0`, blessing `0x144df1060/0x144df0bb0/0x144dec630`, costs
  `0x144decd20/0x144df1400/0x144df0c30`, alcohol max `0x144df0df0`.
- `src/gameplay/fam_skill_runtime_data.inc` (23,692 B, sha256
  `b781076b3722e5c7ef20ba518d1282423e907b55ccec9cd65c8fdc1bcfc00634`):
  generated catalog (19 skills, main rule, 5 levels/111 rounds, 12 drinks,
  9 cut-in assets, 20/20 null deck).
- `tests/vectors/p16_agent15_fam_vectors.json` (28,629 B, sha256
  `9fb0dca014faaaa0e41b265e352478481e17521fda0e0b22618b6b72dafdaef3`):
  136 vectors in 14 groups with source SHA-256
  `5d908cc6e22194e0b23206c1ae44cdd335c1ac5e1c55424189bef103108e196a`.
- `tools/gameplay/p16_agent15_fam_catalog.py` (404 lines, sha256
  `596f1d94bd7d9e93a6b563cc06f22dcc37d3b482531c9f4f1c352a9be4b3907b`):
  stdlib-only deterministic generator; default mode verifies committed include
  and vector file byte-for-byte, `--write` regenerates.
- `tools/gameplay/p16_agent15_fam_parity.py` (260 lines, sha256
  `566c24edb827b82f5b31bb94847ddeae68aea05dc91e97f6f96bb3814f014c90`):
  pins p08 dossier/model/probe hashes, runs catalog check, executes all 136
  vectors via the p08 Python reference model + canonical probe vector runner,
  and optionally runs the compiled C++ test binary to assert 136/136.
- `tests/test_fam_skill_runtime.cpp` (1,421 lines): 3 CTest cases:
  `fam.skill_runtime_p08_vectors_json_parity` (136/136 vectors across 14
  groups), `fam.skill_runtime_recovered_catalog_and_rule_0010` (catalog,
  rule 0010/0018 separation, levels, drinks, cut-ins, deck), and
  `fam.skill_runtime_manifest_and_cutin_integration` (manifest recovered
  defaults/overrides, combined category/key, eligibility, disabled selector
  gate, gauge broadcast payloads, recovered cut-in branch/trailing routing,
  script-exact step order, derived keys, mismatch errors, alcohol max).
- `src/gameplay/fam_runtime.h`: extended `FamSkillItem` with recovered fields
  (`cutin_category_value`, `enabled`, `required_unlocked_special_drink_count`,
  `required_unlocked_drink_ids`, `required_fam_alcohol_percent`,
  `item_name_key`), added `skill_item_eligibility/eligible`, added
  `FamTrickFlow::combined_cutin_category/key`, added recovered condition fields
  to `FamTrickCutInRequest`; updated comments.
- `src/gameplay/fam_manifest.cpp`: optional recovered field parsing with
  recovered-catalog defaults; `read_int_array`; combined cut-in helpers.
- `src/gameplay/fam_runtime.cpp`: recovered-condition routing in
  `build_trick_cutin_sequence` (script-exact movie vs sound+cutin branches,
  derived enum key, optional trailing predicate override); legacy path
  preserved.
- `src/gameplay/fam_runtime_host.cpp`: trace `movie_branch` reports the
  evaluated branch and `cutin` reports the derived key for recovered requests.
- `src/gameplay/CMakeLists.txt`: added `fam_skill_runtime.cpp` to
  `dg_fam_runtime`.
- `tests/CMakeLists.txt`: added `test_fam_skill_runtime.cpp` and
  `DG_FAM_VECTORS_PATH` to `dg_fam_runtime_tests`.
- Clean-room comment cleanup: `src/gameplay/fam_runtime.h`,
  `fam_asset_catalog.h`, `fam_render_bridge.h`, `fam_runtime_host.h`.

## Verification

Commands run in `C:\dgps4-a15\repo`:

```powershell
python tools\gameplay\p16_agent15_fam_catalog.py
# ok tests/vectors/p16_agent15_fam_vectors.json bytes=28629 sha256=9fb0dca014faaaa0e41b265e352478481e17521fda0e0b22618b6b72dafdaef3
# ok src/gameplay/fam_skill_runtime_data.inc bytes=23692 sha256=b781076b3722e5c7ef20ba518d1282423e907b55ccec9cd65c8fdc1bcfc00634
# catalog: skills=19 levels=5 rounds=111 drinks=12 cutins=9 vectors=136 groups=14

python -X utf8 tools\gameplay\p16_agent15_fam_parity.py --cpp-exe build\host\bin\dg_fam_runtime_tests.exe
# ok python-model vectors=136/136 groups=14 failed=0
# ok cpp-runtime vectors=136/136 groups=14 tests=3 failed=0 exe=build/host/bin/dg_fam_runtime_tests.exe
# parity ok: p16 agent-15 FAM runtime matches p08 reference model (136/136 vectors, 14 groups)

cmake -S . -B build/host -G Ninja -DCMAKE_BUILD_TYPE=Release -DDG_BUILD_TESTS=ON
cmake --build build/host --parallel          # all 357 host targets built
.\build\host\bin\dg_fam_runtime_tests.exe    # 18 test(s) run, 0 failed
.\build\host\bin\dg_fam_integration_tests.exe # 16 test(s) run, 0 failed
ctest --test-dir build/host -R fam --output-on-failure
# 2/2 passed: dg_fam_runtime_tests, dg_fam_integration_tests

# -Werror -fsyntax-only -Wall -Wextra -Wpedantic -std=c++20 checks passed for:
# src/gameplay/fam_skill_runtime.cpp, fam_runtime.cpp, fam_manifest.cpp,
# fam_runtime_host.cpp, tests/test_fam_skill_runtime.cpp
git diff --check   # clean
```

Test-harness issues found and fixed while bringing up the vector runner:
`jint64` truncated through `int` (so JSON `rng_state` 3735928559 became
`INT32_MIN`, breaking `weighted_pick[3]`; fixed by parsing 64-bit integers
before the 32-bit bit-pattern conversion), out-of-bounds `expected_keys[10]`
in an integration test (caused `std::bad_alloc`; fixed loop bound and added
category 10/255 checks), and an incorrect gauge overflow expectation in the
test (native `add` accumulates `gauge + overflow + delta`; fixed expectations
to match the model). Final runs: 136/136 vectors, 18/18 runtime tests, 16/16
integration tests, 0 failures.

## Handoff / Next steps

- Branch `agent-15/help-p16` is ready for owner review/merge; report and code
  commit will be pushed via `python bin\ps4-git.py deliver 15 p16 ...`.
- Public APIs for @agent-38 parity hooks:
  - Header `src/gameplay/fam_skill_runtime.h` (namespace
    `dg::gameplay::fam`), one callable per subsystem:
    `fam_skill_item_eligible`, `fam_weight_scaling`, `fam_weighted_pick`,
    `select_fam_skill`, `combine_cutin_categories`,
    `fam_trick_cutin_evaluate`, `fam_table_level_evaluate`, `FamRuleGauge`,
    `fam_bless_drink_by_id`, `fam_blessed_alcohol`, `fam_cost_scaler`,
    `fam_rule_change_cost`, `fam_reroll_cost`, `fam_current_alcohol_max`,
    plus `recovered_fam_skill_items()` / `recovered_main_game_rule()` /
    `recovered_game_levels()` / `recovered_drinks()` /
    `recovered_trick_cutins()` accessors. Link target `dg_fam_runtime`.
  - Existing manifest integration in `src/gameplay/fam_runtime.h`:
    `FamSkillItem`, `skill_item_eligible`, `FamTrickFlow::combined_cutin_key`,
    `FamTrickCutInRequest::use_recovered_conditions`, and
    `build_trick_cutin_sequence`.
- Remaining p08 blockers (documented in
  `analysis/gameplay/fam_runtime_recovered.json` `open_blockers`, not resolved
  by this slice): cooked Blueprint bodies / effect dispatch, engine
  media/PaperZD/PaperFlipbook execution, chooser runtime execution, audio
  voice/payloads, deck population source (20 null template slots), cut-in
  request caller/save wiring, periodic media loop/curve evaluation, fullscreen
  movie layer handler/chroma-key ownership, rig/lip-sync, and blocking/async
  timing of `PlayFamTrickCutIn`.
- `fam_current_alcohol_max` has no Python-model counterpart and no
  vector coverage for tie rounding; C++ tests cover fallback 12,
  14×1.5=21, 10×1.5=15, 14×1.0=14 and floor-at-1 clamping. Any tie-rounding
  divergence remains an explicit probe item.
- PS4 hardware execution remains PENDING; verification above is host-only
  (MinGW g++ 14.2.0, CMake 3.31.6, Ninja). Pre-existing
  `-Wdangling-reference` warnings in `src/gameplay/fam_asset_catalog.cpp`
  lines 334/524 were observed during the full host build and were not
  introduced by this slice.
