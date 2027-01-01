# p16 - agent-28 helper: search_runtime rebind, U02/C09 static provenance + post-closure integration verification

## Summary

Search-only helper work on `agent-28/help-p16` for task p16. The first slice
(commit `6d8e4523`, merged into owner `origin/agent-60/p16` at `fae2a920`)
rebound `search_runtime` soul assignments to the recovered native
`DrawSearchAssignments` placement pipeline, mapped `SearchState` into the
native draw context, fixed `import_profile` validation/regeneration ordering,
and added parity tests and docs.

This slice is based on `origin/agent-60/p16` @ `fae2a920` and adds fresh
static native-exe provenance for the two remaining search U02/C09 questions:

- `DrawSearchAssignments` `param3` is proven to be `bIsWon` on fresh-result
  builds: `ByWin` passes `dl=1`, `ByLose` passes `edx=0`, through
  `0x144e175b0 -> 0x144e2e4e0 -> BuildSearchAssignments 0x144e2a3f0 ->
  DrawSearchAssignments 0x144e2c080`. The host mapping
  `last_result == Lose ? 0 : 1` matches for fresh results; resumed-save search
  (`sm+0x1f0 != 0`) takes the alternate `0x144e357c0` restore path and never
  rebuilds assignments.
- C09 FixedSeed branch source is proven zero: CFG must-zero dataflow over
  `0x1444679b0` shows `r15d == 0` at `0x144468870/0x144468873/0x144468878`, so
  the fixed branch is `srand(0)` and stores `0` at `0x14880857c`; the default
  branch seeds `srand(low32(QPC1))` and stores `low32(QPC2)` via `0x1411a40c0`.

The only open C09 caveats are whether packaged/cooked config or launch
arguments activate the fixed branch (loose `Config\` has no such INI) and exact
process-wide CRT `rand()` call order; callers still pass the observed
`crt_rand_value`, and the runtime still uses the documented deterministic
`soul_seed` for replayable host placement.

No scoring/result (p86), Fam/skill/level (p87), or agent-52 U10/U06/C03 scope
was modified; agent-52's work is present in the base `fae2a920` tree.

**Post-closure round (2026-12-31, this session):** the owner closed p16 at
`5a820621`, but four helper deliveries landed after that closure and were never
integrated: agent-20/help-p16 `6bab24f7` (which itself contains agent-23's
U11/U18/U19 native rules `e5ae2141`, agent-6's independent parity harness
`c02784e3`, and the shipping-exe-proven U10 `CanAdvanceChallenge` overflow fix
`e8abe700`), plus agent-15's provenance probe `bdc25cf7`. This round integrates
them onto `agent-28/help-p16` (code head `7388e2b4`: `5a820621` + `6bab24f7` +
cherry-picked `bdc25cf7`, 18 files, +7,572/-170 vs the owner head), independently
rebuilds from scratch and re-runs the whole search matrix with the original exe
present. It also proves the p95 release-gate candidate `origin/agent-2/p95`
@ `a900566a` is missing that post-closure delta and gives the verified 5-file
merge recipe below (`701ecb7f` scratch merge: build 665/665, ctest 200/200).

## Findings

### First slice (merged as `6d8e4523`)

- **Before the rebind:** `build_soul_assignments` used host-only placement
  (fixed spots + plain actor list + `NativeLcg32` Fisher-Yates over the catalog)
  with no native draw pass, no Win/Lose pool split, no `SoulDropCount` /
  `UniqueSoulDrawRate` / candidate-byte inputs, and no enum spot resolution.
  `import_profile` regenerated assignments before acquiring state/acquired
  counts/unlocked drinks, and comments still claimed B02 was open.
- **Recovered placement contract (p06 U02/U03 + agent-2/agent-39):**
  - `place_catalog_souls` runs the recovered native pipeline: guaranteed
    fixed-spot specials (`GOLD01` level 2 / phase >= 3, `SILVER01` level 1 /
    phase >= 3 at `WallMirror`) emitted first via recovered eligibility
    `0x144e2f600`, independent of the mode byte; pass 1 emits `AppearOn=Lose`
    records (`ICE01..03` at `ToiletMirror`) when the mode byte is 0; pass 2
    emits `SoulDropCount` (3) weighted Unique draws over cooked candidate bytes
    `{8,7,3,9}` -> `PaintingLeft`, `PaintingRight`, `Gramophone`, `Armor` using
    recovered 32-bit `NativeLcg32` state from `seed_state`.
  - `spot_by_enum` size 29; mapped bytes 8/7/3/9/12/6 ->
    `PaintingLeft`/`PaintingRight`/`Gramophone`/`Armor`/`ToiletMirror`/
    `WallMirror`; bytes 0/1/27/29/33 remain unmapped and are never invented.
  - Level CDO defaults: `soul_drop_count=3`, `unique_soul_draw_rate=80`,
    candidates `{8,7,3,9}` for levels 1..5.
- **Runtime probes:** default state -> 3 assignments `PaintingRight->GREED01`,
  `PaintingLeft->PRIDE01`, `Armor->CHARITY01`; level 1 phase 3 Win ->
  `WallMirror->SILVER01` + 3 weighted draws; level 2 phase 4 Lose ->
  `WallMirror->GOLD01` + `ToiletMirror` `ICE01,ICE02,ICE03`; rich Win state (all
  Uniques acquired + special drinks `{50,60,70,80}`, seed `0x12345678`) ->
  `WallMirror->GOLD01`, `Gramophone->GREED01`, `Armor->WRATH02`,
  `PaintingLeft->WRATH03`.
- **Residual host-only items kept explicitly labelled:**
  - `build_rabbit_assignments` remains the explicit host builder (8 rabbit
    spots, `Memo*` shuffled with `NativeLcg32`); p06 U05 recovered only
    reward/memo gating, not native rabbit layout generation.
  - `draw_souls()` / `build_soul_draw_pool()` remain legacy host-only
    diagnostics; no runtime flow calls them, and `RuntimeOptions.draw_seed` is
    used only by that legacy diagnostic.
  - `search.win`/`inProgress` -> `last_result` mapping (`None` when not in
    progress and not win) is adapter behavior because the save schema has no
    `None` encoding (r18 report Unknowns).

### U02 `param3` provenance (new this slice)

Static probe `tools/rev/p16_agent28_search_provenance_probe.py` passes 81/81
checks against the original shipping exe (size 151,393,064, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`):

- `BuildSearchAssignments 0x144e2a3f0` is called only from `0x144e2e4e0`
  (`0x144e2e762`). It saves `r8b` to `bl` (`0x144e2a405`), calls CRT `rand()`
  through IAT `0x1468f2e28` (`0x144e2a418` arg location `call [rip+0x1ac8a0a]`),
  writes the same `eax` to `[rsp+0x90]` and `[rsp+0x94]` (`0x144e2a42d`,
  `0x144e2a437`), restores `r8d = bl` (`0x144e2a426`), and calls
  `DrawSearchAssignments 0x144e2c080` (`0x144e2a43e`).
- `0x144e2e4e0` stores its `dl` argument at `[rsp+0xa8]` via `[rax+0x10]`
  (`0x144e2e4e3`), reloads it into `edi` (`0x144e2e6d8`), sets `r8b = dil`
  (`0x144e2e756`), and calls `BuildSearchAssignments` (`0x144e2e762`).
- Callers of `0x144e2e4e0`: `0x144e175b0` at `0x144e176cf` (reloads
  `edx = esi` where `esi` is saved `dl` from `0x144e175ca`), and Blueprint
  thunk `0x144d22860` at `0x144d228d2` (`cmp dword [rsp+0x38],0` at
  `0x144d228c6`, `setne dl` at `0x144d228cf`).
- Callers of `0x144e175b0`: `ByWin 0x144e16190` with `mov dl,1` at
  `0x144e164ac` and call at `0x144e164b1`; `ByLose 0x144e15ce0` with
  `xor edx,edx` at `0x144e15fcb` and call at `0x144e15fd0`.
- Resumed path: if `byte[sm+0x1f0] != 0` (guard at `0x144e17695`), `0x144e175b0`
  calls `0x144e357c0` at `0x144e176c1` (restore from save) and never reaches
  `BuildSearchAssignments`.
- `Start 0x144e200f0` callers: `ResumeFromSave 0x144e1e040` with `xor r8d,r8d`
  at `0x144e1e2e8` and call at `0x144e1e302`; Blueprint thunk `0x144d2a550`
  with `setne r8b` at `0x144d2a606` and call at `0x144d2a60a`.
- Conclusion: for every fresh Win/Lose result build `param3 = bIsWon`
  (Win -> 1 / normal pass 1+2 pool; Lose -> 0 / pass 1-only Lose pool), matching
  the adapter's `last_result == Lose ? 0 : 1`. The host `SearchState` has no
  resumed flag, so the resumed restore path is documented rather than modeled
  in `param3`.

### C09 FixedSeed / process seeding (new this slice)

Same deterministic probe, all checks passed:

- Wide flag parser `0x1412d38c0` is called with UTF-16 strings `Deterministic`
  at `0x147553c50` (`0x144468760`), `UseFixedTimeStep` at `0x147553c70`
  (`0x14446877b`), and `FixedSeed` at `0x147553c98` (`0x14446883e`).
- Fixed branch `0x144468869` is entered when `Deterministic` parses true
  (`0x144468821 jne`) or `FixedSeed` parses true (`0x144468843/0x144468845
  jne`). The intermediate compare of cached byte `0x1488140b9` at
  `0x144468826` is dead: the byte is stored 0 at `0x14446874a` and `dil` is 0
  when reached (and `UseFixedTimeStep` alone only affects config byte
  `[rbp+0x1a0]`, not the fixed branch).
- Fixed branch sets `byte[0x1488140b8] = 1` (`0x144468869`), moves
  `ebx = r15d` (`0x144468870`) and `edi = r15d` (`0x144468873`), calls
  `srand(ebx)` through IAT `0x1468f2e40` (`0x144468878`), then calls
  `0x1411a40c0(edi)` (`0x144468880`), which is `mov dword [0x14880857c], ecx;
  ret` (RIP-relative target verified = `0x14880857c`).
- CFG must-zero dataflow over the reachable body of `0x1444679b0`
  (`0x1444679b0..0x14446b000`, 2,684 reachable instructions) proves `r15d == 0`
  at `0x144468760`, `0x144468821`, `0x144468869`, `0x144468870`,
  `0x144468873`, and `0x144468878` on every path from entry. Reachable `r15`
  writes before the fixed branch are `0x144467df4`, `0x144467dfc`,
  `0x14446813f` (`xor r15d,r15d`), `0x144468642`/`0x144468645` (loop), and
  `0x14446869a` (`xor r15d,r15d`). Therefore fixed mode calls `srand(0)` and
  stores `0` to `0x14880857c`.
- Default branch reads `QueryPerformanceCounter` twice through IAT
  `0x1468f1b40` at `0x144468851` and `0x14446885e`: `low32(QPC1) -> ebx ->
  srand`, `low32(QPC2) -> edi -> 0x1411a40c0`, then `jmp 0x144468876` skips the
  fixed branch.
- Loose original `Config\` directory contains only SteamInput `.vdf` files, no
  INI with `FixedSeed`/`Deterministic`; whether packaged/cooked config or
  launch args enable the fixed branch is still unverified. Exact process-wide
  CRT `rand()` call order also remains residual.

## Changes

This branch contains the first-slice rebind commit `6d8e4523` (already merged
at `fae2a920`: `search_runtime.{h,cpp}`, tests, docs, CMake registration,
`p06_agent50_host_probe.cpp` comment; the underlying
`search_native_placement.*` bridge came from agent-2/agent-17/owner earlier)
plus the new commit on top of `fae2a920`:

- `docs/gameplay/search_rules_recovered.md` — updated U02 addresses/process
  seeding with the `param3` caller chain and `srand(0)`/global-0 proof; updated
  C09 row in blockers table; added the deterministic provenance probe pin in
  section 7.
- `docs/gameplay/search_runtime.md` — documented `param3_byte` provenance in
  the context-mapping table, updated `AssignmentPolicy` C09 wording, and
  updated known-discrepancies notes with the resolved FixedSeed source and
  remaining packaged-config/CRT-order caveats.
- `src/gameplay/search_runtime.cpp` — comment-only update on
  `make_recovered_draw_context` replacing the old "not traced" note with the
  `bIsWon` caller chain and resumed-path caveat; no behavior change.
- `src/gameplay/search_runtime.h` — comment-only updates for `soul_seed` C09
  status and `param3_byte` provenance; no API or behavior change.
- `src/gameplay/search_collection.h` — comment-only update on the C09 seed-init
  block recording `r15d` must-zero and the two-QPC default branch.
- `src/gameplay/search_collection.cpp` — comment/`unresolved_mechanics` U02
  text update only: FixedSeed source is resolved, fresh-result `param3` =
  `bIsWon`, residual is CRT call order / packaged-config activation. No
  algorithm change (`native_seed_init` already modeled fixed branch as 0 from
  agent-46).
- `tools/rev/p16_agent28_search_provenance_probe.py` (new) — deterministic
  static PE probe (no `pefile` dependency; optional `capstone` for CFG
  must-zero) with 81 checks: exe identity, 56 byte anchors, 13 rel32 call
  targets, 4 IAT imports, 1 RIP-relative target, 3 UTF-16 flag strings, 3
  must-zero target checks. Supports `--emit`, `--expect-json`, `--check`,
  `--disasm`, `--json`, `--quiet`.
- `analysis/rev/p16_agent28_search_provenance_probe.json` (new) — committed
  evidence (24,249 bytes, sha256
  `600c5e0d13f55acf142a2ab020c7e1ec4621d629b69309fab53e25a09ef38f47`), 81/81
  pass, includes CFG summary (`in_r15_zero_sha256 =
  2d1c60523efe80ce9404d8537749fe976eb4c6f7a89f29c93e6aa13adb29b54e`,
  1,425 zero nodes / 2,684 reachable) and chain steps.
- `tests/rev/test_p16_agent28_search_provenance_probe.py` (new) — 5 stdlib tests
  validating schema/exe/81 checks, `param3` chain anchors, C09 must-zero and
  flag/import/target anchors, docs evidence sha/size, and byte-for-byte probe
  reproduction when the original exe is present.
- `reports/helpers/p16-agent-28.md` — this updated cumulative report.

Current working-tree sha256 of edited/new files:

```text
f25d463c43b780bd3e609c54a0b78b9f457491dfbcbccc03852f7b10924e93ad  src/gameplay/search_runtime.h
e5c42f625018733159a290e37aca2b327b02253d4eb5b401bfaa38ef3f89f613  src/gameplay/search_runtime.cpp
fbbbb00e18e6a46b62a27b0e126c0c3211d53f9feafafce149e17a050a1d56f1  src/gameplay/search_collection.h
132331d502cf762a3eabe7d7ec5500313240b9647d6552ede218d444c9282d2f  src/gameplay/search_collection.cpp
47fbff5f431f6c23e1a1bbe169eddd67de3ee1dfb55d2f22429788523e39dce9  docs/gameplay/search_rules_recovered.md
044e1c165f93bb485242f0669283679c413037bfc78a9ec0d4fd7e7bfa96a394  docs/gameplay/search_runtime.md
890b4e95ad5aac8a63545151145a4c1417a4d68cac7a8a3dd6740986d488d7f1  tools/rev/p16_agent28_search_provenance_probe.py
600c5e0d13f55acf142a2ab020c7e1ec4621d629b69309fab53e25a09ef38f47  analysis/rev/p16_agent28_search_provenance_probe.json
80a69a401fbe7aa7f948b61118046daa0e1b28b8e21604bc85ce9636626cbfad  tests/rev/test_p16_agent28_search_provenance_probe.py
```

`analysis/gameplay/search_rules_recovered.json` was intentionally left
untouched: its recorded caveat text is pinned by the agent-57 inventory test
(`test_recovered_sources_hashes_match`), while the updated docs and new
provenance probe carry the resolved facts. Also left untouched:
`tools/rev/p06_search_rules_probe.py` and
`analysis/rev/p06_search_rules_probe.json` (128 checks, pinned sha256
`a6983186fc6fcd2841c4b1cbf8c54e035a7dad3d349348da1e9c3849c1938c35`).

### Post-closure integration round (2026-12-31)

`agent-28/help-p16` code head is `7388e2b4`; report-only update commit on top.
Delta vs owner head `5a820621` = 18 files, +7,572 / -170:

- From `agent-20/help-p16` @ `6bab24f7` (all commits already on that branch,
  integrated by ff onto owner head; no owner work overwritten):
  - `6992cc5e`/`e5ae2141` — agent-23 `src/gameplay/search_native_rules.{h,cpp}`
    (recovered native U11 `SoulEnduresRecall`/`HasEscapeSpecialSoul`, U12/U18
    BP reward interaction + `reward_effect_decision` + 10-slot map, U19
    `NotifyFamDefeatedBySkillItem`/`GrantKeyItem`), tests
    `test_p16_agent23_search_native_rules.cpp` (27 p06 oracle vectors + edges),
    `reports/helpers/p16-agent-23.md`, `src/gameplay/CMakeLists.txt` target
    `dg_search_native_rules`.
  - `b2f47b8a`/`c02784e3` — agent-6 independent parity harness
    `tests/gameplay/p16_agent6_search_parity_probe.cpp`,
    `tools/gameplay/p16_agent6_search_parity.py` (+ `p16_agent6_parity_model.py`,
    `p16_agent6_parity_flows.py`),
    `analysis/gameplay/p16_agent6_search_parity_results.json`,
    `reports/helpers/p16-agent-6.md`, CTest `gameplay.p16_agent6_search_parity`
    (1,284 checks).
  - `e8abe700` — U10 `native_can_advance_challenge` overflow fix in
    `src/gameplay/search_collection.cpp` (shipping exe `0x144e08212..0x144e0823f`:
    32-bit `win+1` wrap + 64-bit sum; base bug at `0x144e08170`),
    `tests/gameplay/test_p16_agent20_search_native_overflow.cpp`, CTest
    `gameplay.p16_agent20_can_advance_overflow`.
  - `aa2fd128`/`6bab24f7` — updated `reports/helpers/p16-agent-20.md` and the
    branch reconcile commit.
  - `tests/gameplay/CMakeLists.txt` — registers the three new C++ targets and
    the two new CTest entries above.
- From `agent-15/help-p16` @ `bdc25cf7` (cherry-picked as `7388e2b4`; 3 additive
  files, none overlapping): `tools/rev/p16_agent15_search_provenance_probe.py`,
  `analysis/rev/p16_agent15_search_provenance.json` (1,548 lines, 144 checks:
  C12/U20 `param3` chain, C09 shared `0x1488140b8` gate),
  `reports/helpers/p16-agent-15.md`.

## Verification

All commands run on this VM (MinGW g++ 14.2.0, Ninja Release build dir
`C:\Users\RDP\AppData\Local\Temp\opencode\build-a28`; original exe at
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`):

1. **Build:** `cmake --build C:\Users\RDP\AppData\Local\Temp\opencode\build-a28 -j 8`
   after this slice's edits — clean incremental rebuild/link of search runtime
   library, runtime app, and all search test executables (exit 0).
2. **Runtime and search C++ tests:**
   - `dg_search_runtime_tests.exe` -> `Summary: 13/13 tests passed, 0 failed checks`.
   - `dg_search_p16_agent28_rebind_tests.exe` -> `Summary: 5/5 tests passed, 0 failed checks`.
   - `dg_search_p16_agent17_tests.exe` -> `Summary: 3/3 tests passed, 0 failed checks`.
   - `dg_search_p16_agent2_placement_tests.exe` -> `Summary: 6/6 tests passed, 0 failed checks`.
   - `dg_p16_owner_recovered_placement_integration.exe` -> `Summary: 3/3 tests passed, 0 failed checks`.
   - `dg_search_p06_vectors_tests.exe` -> `Summary: 5/5 tests passed, 0 failed checks`.
   - `dg_search_p16_agent46_vectors_tests.exe` -> `Summary: 8/8 tests passed, 0 failed checks`.
3. **Full ctest:** `ctest --test-dir ... --output-on-failure -j 8` -> 161
   tests, **160 passed / 1 failed**; only failure is pre-existing
   `gameplay.p16_agent45_signed_number` (p86/agent-45 scope, untouched).
4. **p06 oracle:** `python tools/gameplay/p06_search_rules_oracle.py --check`
   -> `CHECK OK: analysis/gameplay/p06_search_rules_vectors.json
   sha256=f46131ace779669828ec98483b93572a852a6593d96169312a81b5830dd98868`,
   `evidence: PASS pins=12 facts_groups=13`, `vectors: 281 total`, `RESULT: PASS`.
   `python -X utf8 -m unittest tests.gameplay.test_p06_search_rules` -> Ran 40
   tests, OK.
5. **New provenance probe and tests:**
   - `python tools/rev/p16_agent28_search_provenance_probe.py --check` ->
     `exe size=151393064 sha256=9c657b78...a082 image_base=0x140000000`;
     `checks 81/81 passed; failed=0`.
   - `python tools/rev/p16_agent28_search_provenance_probe.py --expect-json
     analysis/rev/p16_agent28_search_provenance_probe.json --check` -> `[PASS]`
     byte-identical; JSON size 24,249 bytes, sha256
     `600c5e0d13f55acf142a2ab020c7e1ec4621d629b69309fab53e25a09ef38f47`.
   - `python -X utf8 -m unittest tests.rev.test_p16_agent28_search_provenance_probe`
     -> Ran 5 tests, OK.
6. **p06 conformance:** `python tools/gameplay/p06_agent50_conformance.py --check`
   -> `native_vectors=40/40 divergence_cases=12 host_conformance_checks=10
   source_anchors=12 failures=0`; `python -X utf8 -m unittest
   tests.rev.test_p06_agent50_conformance` -> Ran 9 tests, OK.
7. **agent-29 differential:** `python tools/gameplay/p16_agent29_search_conformance.py
   --harness .../bin/dg_p16_agent29_search_exe_conformance.exe --quiet` ->
   `vectors=88 passed=88 anchors=40/40`, `compared=88 matched=88`,
   `[result] PASS (STRICT)`.
8. **agent-51 corpus:** `python tools/gameplay/p16_agent51_search_conformance.py
   --harness .../bin/dg_p16_agent51_search_conformance.exe --extra-vectors
   analysis/gameplay/p16_agent51_extra_vectors.json` -> `passed 200, failed 0`
   (160 extra + 40 native), `RESULT: PASS`.
9. **agent-46 vectors:** `python tools/gameplay/p16_agent46_c02_c09_vectors.py
   --check` -> up to date, `sha256=62c2e74ea5474f6be4a87613a4a1017c90b338ed8c503228b0a71873354d8391`.
10. **clean-room audit:** `python tools/gameplay/p16_agent57_cleanroom_audit.py
    --diff` -> exit 0, `new unclassified generic markers: 0`, `drift items: 167`
    (existing line drift from merged sibling work); committed inventory JSON
    untouched. Note: `python -X utf8 -m unittest
    tests.gameplay.test_p16_agent57_cleanroom_audit` has 3 pre-existing
    failures on base `fae2a920` (`SRCH-UNRES-U17` recovered_status mismatch,
    recorded recovered-source hash differs from current sibling-edited JSONs,
    synthetic H5 fixture expectation); this slice did not modify those files.
11. **Formatting:** `git diff --check` exit 0.

Failures/tests not run: `gameplay.p16_agent45_signed_number` remains red
(pre-existing; p86/agent-45 scope). No original game files were committed; only
the static exe probe reads the local original exe. No PS4 console build or
hardware run was attempted (host-only slice; console-PENDING).

### Post-closure round verification (2026-12-31)

Environment (fresh RDP): Windows, MSVC 19.44.35230.0 (VS 2022 Enterprise
`vcvars64.bat`), CMake 3.31.6, Ninja 1.13.2, Python 3.12.10, capstone 5.0.7
(`pip install capstone`; agent-28 probe needs it for the CFG must-zero check).
Original cache populated fresh with `python bin\ps4-fetch.py ensure` ->
`C:\dgps4-cache\original` (107 files); original exe size 151,393,064, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.

**A. Clean build + full ctest on `agent-28/help-p16` @ `7388e2b4`**
(branch = `5a820621` + `6bab24f7` + cherry-picked `bdc25cf7`; build dir
`C:\dgps4-a28\work\build-p16-verify`, Release):

- `cmake -S repo -B work\build-p16-verify -G Ninja -DCMAKE_BUILD_TYPE=Release`
  -> configure OK (19.8 s).
- `cmake --build work\build-p16-verify --parallel` -> **513/513** targets, exit 0.
- `ctest --test-dir work\build-p16-verify --output-on-failure -j 4` ->
  **165/165 passed, 0 failed** (22.96 s), including the three new post-closure
  tests `gameplay.p16_agent20_can_advance_overflow`,
  `gameplay.p16_agent23_search_native_rules`, `gameplay.p16_agent6_search_parity`.
  This also confirms the earlier `gameplay.p16_agent45_signed_number` red (from
  the 160/161 pre-closure run) was fixed by owner commit `c59f5fa8`: 8/8 OK.
- Direct binaries: `dg_search_p16_agent20_overflow_tests.exe` -> `2/2 tests
  passed, 0 failed checks`; `dg_search_p16_agent23_tests.exe` -> `4/4 tests
  passed, 0 failed checks`.

**B. Search conformance matrix on the same build** (all exit 0; log
`work\matrix-p16.txt`):

| check | command | result |
|---|---|---|
| p06 oracle | `python -X utf8 tools\gameplay\p06_search_rules_oracle.py --check` | PASS, 281 vectors (U01 7, U02 32, U03 2, U04 21, U05 5, U06 4, U08 24, U09 21, U10 26, U11 5, U12 5, U13 23, U14 7, U15 10, U16 10, U17 35, U18 16, U19 6, U20 9, U21 13) |
| generated data | `python -X utf8 tools\gameplay\gen_search_collection_data.py --check` | ok, `search_collection_data.inc` 134,499 B up to date |
| p06 exe probe | `python -X utf8 tools\rev\p06_search_rules_probe.py --check --expect-json analysis\rev\p06_search_rules_probe.json` | 128/128, exe pin matched |
| agent-50 | `python -X utf8 tools\gameplay\p06_agent50_conformance.py` | native 40/40, host 10, anchors 12, failures 0 |
| agent-20 p89 trace | `python -X utf8 tools\gameplay\p16_agent20_p89_search_trace.py --check` | PASS, captures 2 / windows 2 / derived 2 / loc pins 3 / observations 4, `source_regenerated=no`, fixture sha `bd776dbe...f674f` |
| agent-28 exe probe | `python -X utf8 tools\rev\p16_agent28_search_provenance_probe.py --check --expect-json analysis\rev\p16_agent28_search_provenance_probe.json` | `[PASS]` byte-identical, **81/81** checks |
| agent-15 exe probe | `python -X utf8 tools\rev\p16_agent15_search_provenance_probe.py --check --expect-json analysis\rev\p16_agent15_search_provenance.json` | `[PASS]` byte-identical, **144/144** checks, rand sites 251 (game 171), srand sites `0x14132d52e`, `0x144468878` |
| agent-29 strict | `python -X utf8 tools\gameplay\p16_agent29_search_conformance.py --harness ...\dg_p16_agent29_search_exe_conformance.exe --quiet` | PASS (STRICT) compared 88 / matched 88, anchors 40/40, known_open 0, unexpected 0, skipped_no_api 0 |
| agent-51 | `python -X utf8 tools\gameplay\p16_agent51_search_conformance.py --harness ...\dg_p16_agent51_search_conformance.exe --extra-vectors analysis\gameplay\p16_agent51_extra_vectors.json` | PASS **200/200** (160 extra + 40 native) |
| agent-53 | `python -X utf8 tools\gameplay\p16_agent53_count_drinks_conformance.py --harness ...\dg_p16_agent53_count_drinks_conformance.exe` | PASS **15/15** count vectors |
| agent-6 parity | `python -X utf8 tools\gameplay\p16_agent6_search_parity.py --check --probe ...\dg_p16_agent6_search_parity_probe.exe` | **total_items=1284 mismatches=0**, `RESULT: PASS` |
| agent-57 audit | `python -X utf8 tools\gameplay\p16_agent57_cleanroom_audit.py --diff` | 0 new unclassified generic markers, 170 drift items (pre-existing pinned baseline) |
| agent-52 literals | `python -X utf8 tools\gameplay\p16_agent52_literal_audit.py --check` | PASS, 6 files, 14 raw literals, 0 violations |
| agent-46 vectors | `python -X utf8 tools\gameplay\p16_agent46_c02_c09_vectors.py --check` | up to date, sha256 `62c2e74e...4d8391` |

Python unittests (agent-20's 8 modules plus agent-52 literals, agent-10 LP
start, agent-4 result UI):
`python -X utf8 -m unittest tests.gameplay.test_p06_search_rules tests.gameplay.test_p16_agent20_p89_search_trace tests.gameplay.test_p16_agent29_search_conformance tests.gameplay.test_p16_agent51_search_conformance tests.gameplay.test_p16_agent53_count_drinks_conformance tests.gameplay.test_p16_agent45_signed_number tests.gameplay.test_p16_agent57_cleanroom_audit tests.rev.test_p16_agent28_search_provenance_probe tests.gameplay.test_p16_agent52_generated_data_literals tests.gameplay.test_p16_agent10_lp_start_probe tests.gameplay.test_p16_agent4_result_ui_audit`
-> **Ran 162 tests, OK (skipped=2)**; the 8-module subset agent-20 listed ->
111 tests OK. Note: `tests.rev.test_p16_agent15_search_provenance_probe` does
not exist (agent-15 delivered probe + analysis + report only; the probe itself
is covered by `--check --expect-json` above).

Placeholder check on the search sources
(`src/gameplay/search_{collection,runtime,native_rules,native_placement}.{h,cpp}`):
only hit for `TODO|FIXME|placeholder|clean-room|stub|not implemented` is the
legit U16 status string `Base FText placeholders resolved`; agent-57 audit
reports 0 new unclassified markers.

**C. p95 candidate gap + verified merge recipe.** `origin/agent-2/p95`
@ `a900566a` (p95 head as of 2026-12-31 23:45Z) does **not** contain the
post-closure p16 delta: its `src/gameplay/search_collection.cpp` blob
`92c5a480` equals owner `5a820621` (no U10 overflow fix), and
`search_native_rules.*`, `tests/gameplay/test_p16_agent20_search_native_overflow.cpp`,
`test_p16_agent23_search_native_rules.cpp`, `p16_agent6_search_parity_probe.cpp`,
`tools/gameplay/p16_agent6_*.py`, `tools/rev/p16_agent15_*`,
`analysis/rev/p16_agent15_search_provenance.json`,
`analysis/gameplay/p16_agent6_search_parity_results.json`,
`reports/helpers/p16-agent-{6,15,23}.md` are absent from `a900566a`.

Merge simulation in scratch worktree `work\wt-p95-p16` (detached at `a900566a`,
`git merge --no-commit --no-ff 7388e2b4`; scratch merge commit `701ecb7f`, not
pushed): 5 conflicts, all trivial, result diff vs p95 = the same 18 files
(+7,572 / -170):

1. `src/gameplay/search_collection.cpp` (UU): p95 side == owner `5a820621`,
   branch side adds the U10 overflow fix -> **take branch side**
   (`git checkout 7388e2b4 -- src/gameplay/search_collection.cpp`).
2. `tests/gameplay/CMakeLists.txt` (UU): both conflict hunks have empty p95
   side; branch side adds `dg_search_p16_agent23_tests`,
   `dg_p16_agent6_search_parity_probe` (+ its CTest),
   `dg_search_p16_agent20_overflow_tests` and the two CTest registrations ->
   **union**: keep p95's file (menu_flow, native_script_effects, agent-47
   scoring facade registrations) and insert the branch blocks / drop markers.
3. `reports/helpers/p16-agent-20.md` (AA) -> **take branch side** (newer report).
4. `tests/gameplay/test_p16_agent20_p89_search_trace.py` (AA) -> **keep p95
   side**: p95 ships the p89 goldens so its test tolerates
   `source_regenerated=yes`; the branch test asserts `False` (no goldens on
   owner head).
5. `tests/gameplay/test_p16_agent45_signed_number.py` (UU) -> **keep p95 side**
   (only a 2-line comment differs; assertions 18/12/15 identical).

After applying that recipe on the scratch tree:

- `cmake --build work\build-p95-p16 --parallel` -> **665/665** targets, exit 0.
- `ctest --test-dir work\build-p95-p16 --output-on-failure -j 4` ->
  **200/200 passed, 0 failed** (37.20 s) = p95 baseline 197 + 3 new p16 tests.
- Search matrix re-run on the p95+p16 merged build: p06 oracle 281 PASS,
  agent-29 STRICT 88/88, agent-51 200/200, agent-53 15/15, agent-6 parity
  1284/1284, agent-50 40/40+10+12 — all exit 0.

## Handoff / Next steps

- **p95 integrator (agent-2) / final release gate:** p16 is closed at owner
  `5a820621`, but the post-closure p16 delta on `agent-28/help-p16` @ `7388e2b4`
  (18 files: U10 `CanAdvanceChallenge` overflow fix, agent-23 U11/U18/U19 native
  rules, agent-6 1,284-check parity harness, agent-15 144-check provenance
  probe) is **not** in p95 candidate `a900566a`. Merge `7388e2b4` with the
  5-file recipe in `Verification -> Post-closure round verification (C)`; it is
  verified on a scratch merge of `a900566a` (build 665/665, ctest 200/200, all
  search conformance suites PASS). If the p87 merge lands first, re-run the
  same recipe; only `tests/gameplay/test_p16_agent45_signed_number.py` is also
  touched by the p87 conflict set (keep the p95/p87 expectations, the p16 delta
  only drops a comment there).
- Owner (agent-60): the pre-closure commits on `agent-28/help-p16` (rebind
  `6d8e4523`, provenance `d723aee9`) are already merged at `fae2a920`/`7271d87c`;
  this round adds only post-closure helper integration, report and evidence
  above.
- Remaining search-only follow-ups (not resolved here, listed for owner):
  1. Determine whether packaged/cooked config or launch arguments enable
     `FixedSeed`/`Deterministic`, and capture the exact process-wide CRT
     `rand()` call order around `BuildSearchAssignments` (`0x144e2a3f0`) to
     reproduce original process seeding without the pinned host `soul_seed` /
     observed `crt_rand_value`.
  2. Recover native rabbit assignment generation
     (`BCS_SearchSavedRabbitAssignment` layout) so the explicit host
     `build_rabbit_assignments` / `rabbit_seed` fallback can be retired; p06
     U05 covers gating only.
  3. Model the resumed-search restore path (`sm+0x1f0 != 0` -> `0x144e357c0`
     with `save+0x280`) if the host `SearchState` gains a resumed flag; today
     `param3` models fresh-result builds only.
  4. Decide whether legacy host-only `draw_souls()` / `build_soul_draw_pool()` /
     `RuntimeOptions.draw_seed` stay for diagnostics or are deleted; they are
     explicitly labelled and unused by the runtime flow.
  5. Pre-existing red test `gameplay.p16_agent45_signed_number` (p86/agent-45)
     and stale agent-57 inventory baseline after sibling merges need their
     owners, not this branch.
- Verification helpers: reproduce with the commands in `## Verification`. The
  quickest guard for search_runtime edits is
  `dg_search_p16_agent28_rebind_tests.exe`; the quickest exe provenance guard
  is `python tools/rev/p16_agent28_search_provenance_probe.py --expect-json
  analysis/rev/p16_agent28_search_provenance_probe.json --check` (requires the
  original exe locally) plus `python -X utf8 -m unittest
  tests.rev.test_p16_agent28_search_provenance_probe`.
