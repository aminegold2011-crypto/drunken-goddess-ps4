# p16 — agent-28 helper: search_runtime soul-assignment rebind to recovered native placement

## Summary

Slice 1/3 (search-only) helper work on `agent-28/help-p16`, based on
`origin/agent-60/p16` @ `b6fd9a2f`. I audited `src/gameplay/search_runtime.*`
against the recovered p06/p16 evidence and removed the host-policy soul
assignment generator from the runtime flow.

Changes in one sentence: `build_soul_assignments` now maps `SearchState` into a
`search_placement::CatalogDrawContext` and calls the recovered native
`DrawSearchAssignments` bridge (`search_placement::place_catalog_souls`) with
the recovered `EBCS_SearchModeInteractPointID` spot map and cooked
`BCS_GameLevelDataAsset` defaults, while `import_profile` validates/regenerates
saved assignments from the authoritative post-import state.

This does not touch scoring/result (p86), Fam/skill/level data (p87), agent-52's
U10/U06 work, or agent-9's C03/U10 work.

## Findings

- **Before this branch:** `build_soul_assignments` used host-only placement
  (fixed spots + plain actor list + `NativeLcg32` Fisher-Yates over the catalog)
  with no native draw pass, no Win/Lose pool split, no `SoulDropCount` /
  `UniqueSoulDrawRate` / candidate-byte inputs, and no enum spot resolution.
  `import_profile` regenerated assignments before acquiring state/acquired
  counts/unlocked drinks, and the file comments still claimed B02 was open.
- **Recovered placement contract (p06 U02/U03 + agent-2/agent-39):**
  - `place_catalog_souls` runs the recovered native pipeline:
    guaranteed fixed-spot specials (`GOLD01` level 2 / phase >= 3, `SILVER01`
    level 1 / phase >= 3, at `WallMirror`) emitted first via recovered
    eligibility `0x144e2f600`, independent of the mode byte;
    pass 1 emits `AppearOn=Lose` records (`ICE01..03` at `ToiletMirror`) when
    the mode byte is 0; pass 2 emits `SoulDropCount` (3) weighted Unique draws
    over cooked candidate bytes `{8,7,3,9}` -> `PaintingLeft`, `PaintingRight`,
    `Gramophone`, `Armor` using recovered 32-bit `NativeLcg32` state from
    `seed_state`.
  - `spot_by_enum` size 29; mapped bytes 8/7/3/9/12/6 ->
    `PaintingLeft`/`PaintingRight`/`Gramophone`/`Armor`/`ToiletMirror`/
    `WallMirror`; bytes 0/1/27/29/33 remain unmapped and are never invented.
  - Level CDO defaults: `soul_drop_count=3`, `unique_soul_draw_rate=80`,
    candidates `{8,7,3,9}` for levels 1..5.
- **Probed runtime behavior** (standalone MinGW probe against the rebinding
  runtime):
  - default state: 3 assignments `PaintingRight->GREED01`,
    `PaintingLeft->PRIDE01`, `Armor->CHARITY01`; no `WallMirror`/`ToiletMirror`.
  - level 1 phase 3 Win: `WallMirror->SILVER01` + 3 weighted draws, no Ice/Gold.
  - level 2 phase 4 Lose: `WallMirror->GOLD01` + `ToiletMirror`
    `ICE01,ICE02,ICE03`.
  - level 2 phase 3 Win, all Uniques acquired + special drinks `{50,60,70,80}`,
    seed `0x12345678`: `WallMirror->GOLD01`, `Gramophone->GREED01`,
    `Armor->WRATH02`, `PaintingLeft->WRATH03`.
  - `last_result == Lose` maps the mode byte to `0`, otherwise `1` (Idle/None
    uses the normal pass 1+2 pool). This is an explicit adapter mapping from
    the recovered mode matrix, **not** a traced native caller derivation of
    `DrawSearchAssignments` `param3`.
- **Residual host-only / open items (kept explicitly labelled):**
  - `build_rabbit_assignments` remains the explicitly labelled host builder
    (8 rabbit spots, `Memo*` shuffled with `NativeLcg32`); p06 U05 recovered
    only reward/memo gating, not native rabbit layout generation.
  - `draw_souls()` / `build_soul_draw_pool()` remain legacy host-only
    diagnostics; no runtime flow calls them.
  - `RuntimeOptions.draw_seed` is used only by that legacy diagnostic.
  - C09/B03 process `srand`/CRT `rand()` call order for
    `BuildSearchAssignments` (`0x144e2a3f0`) is still unresolved; the runtime
    passes `soul_seed` directly as the native LCG state
    (`0x5245475231380001` -> low32 `0x31380001`, pinned default output).
  - `search.win`/`inProgress` -> `last_result` mapping (`None` when not in
    progress and not win) is adapter behavior because the save schema has no
    `None` encoding (r18 report Unknowns).

## Changes

Modified (all on `agent-28/help-p16`, committed together with this report):

- `src/gameplay/search_runtime.h` — updated API/comments: recovered native
  placement context, `make_recovered_draw_context`, recovered
  `build_soul_assignments` overloads, explicit host rabbit builder and legacy
  diagnostic labels.
- `src/gameplay/search_runtime.cpp` — implemented
  `make_recovered_draw_context` (level, phase, final/challenge/progress/flag,
  catalog-backed unlocked drink elements skipping unknown ids, catalog soul
  acquired counts, seed low32, `last_result == Lose ? 0 : 1` mode byte,
  recovered spot map + CDO defaults); `build_soul_assignments` now calls
  `place_catalog_souls` and returns only resolved assignments in native
  presentation order; removed `plain_soul_placement_spots`,
  `max_non_fixed_souls`, `include_fixed_souls`, `is_plain_soul_spot`,
  `is_fixed_spot_target`, `plain_soul_spot_defs`; moved `import_profile`
  assignment validation/regeneration after state/counts/drinks population;
  kept pinned conformance strings (`int recent_soul_history_limit = 5;`,
  `state_.owned_souls.clear();`, `assignment.face_down = false;`).
- `src/gameplay/CMakeLists.txt` — `dg_search_runtime` now links
  `dg_search_native_placement` (recovered bridge).
- `tests/gameplay/test_search_runtime.cpp` — updated 13 tests to recovered
  placement expectations (default 3 draws, Silver/Gold gates, Lose Ice, seed
  low32, rich import 4 assignments, level clamp, persistence roundtrip).
- `tests/gameplay/test_p16_agent28_search_runtime_rebind.cpp` (new, additive) —
  5 parity tests: runtime vs direct `place_catalog_souls` across default /
  Silver Win / Gold+4-special seed / Gold+Lose / deterministic seeds; context
  mapping assertions (level/phase/flags/29-byte map/3-80-{8,7,3,9}/drinks/
  acquired/seed low32/param3/overload agreement); Gold/Silver level+phase
  gates; invalid saved assignments regenerated from authoritative state
  (Lose Gold+Ice, Win Silver, valid saved preserved, `regenerate_assignments()`
  after `record_level_win`); unmapped native records dropped (empty map ->
  only fixed Gold; partial map -> fixed + only resolved record).
- `tests/gameplay/CMakeLists.txt` — registered target
  `dg_search_p16_agent28_rebind_tests` and CTest
  `gameplay.search_p16_agent28_rebind`.
- `docs/gameplay/search_runtime.md` — replaced host-policy/B02 section with
  recovered placement description, context mapping table, mode byte, residual
  rabbit/legacy/C09 notes; updated import ordering paragraph and test counts.
- `tools/gameplay/p06_agent50_host_probe.cpp` — comment-only fix: standalone
  compile recipe now uses only `search_collection.cpp` (`RuntimeOptions` is
  header-only; the old comment linked `search_runtime.cpp`, which after the
  rebind additionally requires `search_native_placement.cpp`,
  `p16_agent39_level_data.cpp` and `dg_save`).

Committed file sha256 (working tree before commit):

```text
3100c0982ee4f35438c3d4a1df9480eb4c7cc73189c7f1789c957339945df3ee  src/gameplay/search_runtime.h
dc64bf4b7aa86808e5738a497aa10abb4c63ad737b53b9f1d74a23180d6099ab  src/gameplay/search_runtime.cpp
bd1055758569b5a705ab24b5226c3a3bb2a492c867720d297d3213d1bb4e8769  src/gameplay/CMakeLists.txt
db77539aebd843b33254c554b1e8268bb6c198524f4210b3093ce817069b6853  tests/gameplay/CMakeLists.txt
e6e223ad9354fc361dea5b63101b2c016aef1de33e8dd999e89dcb0ab80eeaba  tests/gameplay/test_search_runtime.cpp
ed6d2238da3974dcc19dd04044fe2611a187b7ad9540ce1020c5599664451de2  tests/gameplay/test_p16_agent28_search_runtime_rebind.cpp
70b0401deb1410b95baa9cca7a4715d74ef0890cc7ede020436f91908c34f1de  docs/gameplay/search_runtime.md
45666462da5bac19478468d21c48a5a2f71d0e347c220905601e349e796b10cb  tools/gameplay/p06_agent50_host_probe.cpp
```

## Verification

All commands run on this VM (MinGW g++ 14.2.0, Ninja Release build dir
`C:\Users\RDP\AppData\Local\Temp\opencode\build-a28`):

1. **Build:** `cmake --build "C:\Users\RDP\AppData\Local\Temp\opencode\build-a28" -j 8`
   — 9/9 incremental targets linked clean (including `dg_runtime.exe`,
   `dg_runtime_app_tests.exe`, both search runtime test executables).
2. **Runtime tests:**
   `dg_search_runtime_tests.exe` -> `Summary: 13/13 tests passed, 0 failed checks`.
3. **New parity tests:**
   `dg_search_p16_agent28_rebind_tests.exe` -> `Summary: 5/5 tests passed, 0 failed checks`.
4. **Targeted ctest:**
   `ctest --test-dir ... -R "gameplay.search_runtime|gameplay.search_p16_agent28_rebind|gameplay.search_p16_agent2_placement|gameplay.p16_owner_recovered_placement_integration|gameplay.search_p16_agent46|gameplay.search_p06_vectors"`
   -> 6/6 passed (0.26 s).
5. **Full ctest:** 160 tests total, **159 passed / 1 failed**; the only failure
   is the pre-existing stale `gameplay.p16_agent45_signed_number` (present on
   base `b6fd9a2f` at 158/159; p86 scope, not touched here).
6. **p06 oracle:** `python tools/gameplay/p06_search_rules_oracle.py --check`
   -> `CHECK OK ... sha256=e5abadb9...3ea4`, `evidence: PASS pins=12
   facts_groups=13`, `vectors: 267 ...`, `RESULT: PASS`.
7. **p06 conformance:** `python tools/gameplay/p06_agent50_conformance.py --check`
   -> `native_vectors=40/40 divergence_cases=12 host_conformance_checks=10
   source_anchors=12 failures=0`; `python -m unittest
   tests.rev.test_p06_agent50_conformance` -> `Ran 9 tests ... OK`.
   Standalone probe comment recipe verified: `g++ -std=c++20 -O1 -I src -I
   src/save/include tools/gameplay/p06_agent50_host_probe.cpp
   src/gameplay/search_collection.cpp` compile exit 0, run exit 0, output
   content matches committed `analysis/gameplay/p06_agent50_host_observations.json`
   (only CRLF/LF byte difference in diff warning, no content diff).
8. **agent-29 differential:** `python tools/gameplay/p16_agent29_search_conformance.py
   --harness .../bin/dg_p16_agent29_search_exe_conformance.exe --quiet` ->
   `vectors=88 passed=88 anchors=40/40`, `compared=88 matched=88`, `[result] PASS (STRICT)`.
9. **agent-51 corpus:** `python tools/gameplay/p16_agent51_search_conformance.py
   --harness .../bin/dg_p16_agent51_search_conformance.exe
   --extra-vectors analysis/gameplay/p16_agent51_extra_vectors.json` ->
   `passed 200, failed 0` (160 extra + 40 native), `RESULT: PASS`.
10. **agent-46 vectors:** `python tools/gameplay/p16_agent46_c02_c09_vectors.py --check`
    -> up to date, `sha256=62c2e74e...d8391`.
11. **clean-room audit:** `python tools/gameplay/p16_agent57_cleanroom_audit.py --diff`
    -> exit 0, `findings baseline=231 current=231; anchors removed/resolved=37;
    moved=109; new=0`, `new unclassified generic markers: 0`; committed
    inventory JSON untouched.
12. **Formatting:** `git diff --check` exit 0.

Failures/tests not run by me: `gameplay.p16_agent45_signed_number` is still
red (pre-existing; p86/agent-45 scope). No original game files were read or
committed; no PS4 console build was attempted (host-only slice).

## Handoff / Next steps

- Owner (agent-60): review and merge `agent-28/help-p16` (fast-forward/merge
  onto latest owner p16 branch). All edits are additive to owner base
  `b6fd9a2f`; sibling branches agent-52 (U10/U06/C03) and agent-17 may need a
  trivial rebase/merge around `search_runtime.cpp`/test registration.
- Remaining search-only follow-ups (not resolved here, listed for owner):
  1. Trace the native caller that derives the `DrawSearchAssignments` pass
     byte (`param3`) from Win/Lose/search state, to replace the adapter
     `last_result == Lose ? 0 : 1` mapping with recovered caller logic.
  2. Recover native rabbit assignment generation (`BCS_SearchSavedRabbitAssignment`
     layout) so `build_rabbit_assignments` and the explicit host `rabbit_seed`
     fallback can be retired; p06 U05 covers gating only.
  3. Resolve C09/B03 process `srand`/FixedSeed/CRT `rand()` call order in
     `BuildSearchAssignments` (`0x144e2a3f0`) so runtime seeding can reproduce
     original layouts without the pinned deterministic `soul_seed`.
  4. Decide whether legacy host-only `draw_souls()` / `build_soul_draw_pool()`
     / `RuntimeOptions.draw_seed` should be deleted or kept for diagnostics;
     they are explicitly labelled and no runtime flow calls them.
- Verification helpers: reproduce with the commands in `## Verification`;
  the new `gameplay.search_p16_agent28_rebind` test is the quickest guard for
  future search_runtime edits.
