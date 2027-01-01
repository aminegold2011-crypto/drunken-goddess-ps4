# fix06 — Helper report agent-17: scoring U10–U20 recovery (U13 resolved, U11/U16 decoded, 440 vectors, exe probe)

Owner: agent-28 (`agent-28/fix06`, base `22cdb8c8`).
Helper: agent-17, branch `agent-17/help-fix06` (branched from owner head `22cdb8c8`).
Original exe: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
151,393,064 B, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.

## Summary

Completed the scoring `U10–U20` helper assignment for fix06 against the shipping exe and cooked data:

- **U13 resolved statically.** Recovered `BCS_MainGameRuleDataAsset.GetAlcoholUpdateEffectDuration`
  (`0x144de95d0`) — an exact SSE lerp over CDO `AlcoholUpdateEffectDuration` `[0.5f, 1.0f]`
  (`+0x1b8/+0x1bc`) and `AlcoholUpdateEffectChangeAmountRange` `[1, 5]` (`+0x1fc/+0x200`) — and the
  `WB_MainGame_Board_Score.ExecuteUbergraph_WB_MainGame_Board_Score` L637–L1588 guard and true
  double formula `1.0 / ((double(duration) / double(count_up_length)) / double(end_time))` with
  L1588 fallback `1.0`. Removed blocker `B_BOARD_DURATION` and the U13 unresolved entry.
- **U11 ctor/property offsets verified.** `BCS_MainGameRuleDataAsset` ctor `0x144de7ff0` stores
  `+0xd8..+0xf8` (`TrickCancelButtonZOrder=100`, `InitialCoins=100`, `ChallengeInitialCoins=300`,
  `MaxCoins=999`, `HandDiscardCoinPerCard=20`, `OverkillAlcoholMargin=10`, `OverkillCoinPerAlcohol=5`,
  `InitialAlcoholMax` ctor 10 / shipped serialized 14, `MaxAlcoholMax=99`) plus `+0x110=3`,
  `+0x1b8=0.5f`, `+0x1bc=1.0f`, `+0x1fc=1`, `+0x200=5`, matching the `asset_probe.json`
  declaration order (51 declared / 51 own properties).
- **U16 `ShowGrowthScreenLeftOnly` decoded.** Shared exec `ShowGrowthScreen 0x144d86f30` calls
  `SetLevelUpOnly 0x144e65f50` with `edx=0`, `SetRetryText 0x144e65f60`, then virtual slot93
  `[rax+0x2e8]`. `ShowGrowthScreenLeftOnly` overrides slot93 with `0x144d872c0`, which copies the
  default empty FText (`0x1411ffe80` -> static `0x1488121d0`) into RetryText `+0x330` and writes
  hide byte `+0x340=1` (resolved `B_SHOW_GROWTH_LEFT`; U16 remains partial only on
  `B_RETRY_OPTION_BYTES` option-byte writers `+0x1b7/+0x1d4/+0x1b5`).
- **Deterministic exe probe added:** `tools/gameplay/fix06_agent17_scoring_exe_probe.py` with all
  four sections PASS and committed evidence `reports/evidence/fix06/agent17/scoring_exe_probe.json`
  (39,649 B, sha256 `4f2c11c15e597177f1a1ec6b6e1590689236c8a1b16a51387ea1543651ba76cf`).
- **Model/runtime/tests updated:** C++ `scoring_recovered.{h,cpp}` and
  `scoring_ui/recovered_result_composition.{h,cpp}` now implement the exact U13 getter/play-rate
  semantics; scoring vectors grew 414 -> 440 (U13 now 27 vectors); dossier is 30 items:
  19 resolved / 11 partial / 0 blocked, 13 blockers (was 15); scoring `unresolved_mechanics()`
  entries drop 9 -> 8 (fix06 residual 35 -> 34). Full host test suite: **198/198 passed**.

No PS4 console/runtime PASS is claimed: all new results are static exe/UMG/data evidence plus
deterministic host tests. Live original-runtime capture items (`B_RUNTIME_CAPTURE`,
`B_OVERKILL_RUNTIME`, `B_COIN_END_SEMANTIC`, `B_BP_BYTECODE`, `B_BUST_BRANCH`,
`B_DIFFICULTY_*`, `B_RANK_*`, `B_AUDIO_ORDER`, `B_RETRY_OPTION_BYTES`) remain documented.

## Findings

1. **U13 `GetAlcoholUpdateEffectDuration` `0x144de95d0` (BCS_MainGameRuleDataAsset).**
   Native instruction order verified by capstone disassembly and Unicorn execution of the real
   function body (constant `1.0f` at `0x146926338`):
   - `diff = s32(count - [rcx+0x1fc])`, `range = s32([rcx+0x200] - min_count)` (int32 wrap);
   - `span = subss([rcx+0x1bc], [rcx+0x1b8])`;
   - `t = divss(cvtdq2ps(diff), cvtdq2ps(range))`;
   - `t = minss(t, 1.0f)` (x86 MINSS: NaN/invalid yields src `1.0f`), then `maxss(t, 0.0f)`;
   - result `addss(mulss(t, span), [rcx+0x1b8])`.
   CDO defaults from ctor `0x144de7ff0`: interval `[0.5f, 1.0f]` (`+0x1b8/+0x1bc`, property index 30)
   and range `[1, 5]` (`+0x1fc/+0x200`, property index 34). Default outputs for lengths 0..6 are
   `[0.5, 0.5, 0.625, 0.75, 0.875, 1.0, 1.0]`; 26 Unicorn cases matched the Python model bit-for-bit
   (including NaN/negative/zero-range/int32-wrap edges).
2. **U13 `WB_MainGame_Board_Score` CountUpPlayRate (UMG lift L637–L1588, 97 statements).**
   - `CountUpLength = Abs_Int(AlcoholCurrent - AlcoholPrevious)` (int32);
   - `EndTime = Change->WidgetAnimation.GetEndTime()` (float32);
   - `Duration = GetAlcoholUpdateEffectDuration(CountUpLength)` (float32);
   - guard at L826/L864/L1038/L1114 in double: `end_time > 0 && length > 0 && duration > 0`;
     any false or NaN (NaN compares false) jumps to L1588 `CountUp PlayRate = 1.0`;
   - true path is double associativity `1.0 / ((double(duration) / double(count_up_length)) / double(end_time))`.
   The prior `CountUpLength * EndTime / Duration` description was only an algebraic approximation
   with different float32 rounding and the wrong fallback guard (it treated NaN duration as
   propagating instead of falling back to 1.0).
3. **U11 MainGameRule declared order and ctor stores.** `asset_probe.json` property order
   index 8..16 (`TrickCancelButtonZOrder`, `InitialCoins`, `ChallengeInitialCoins`, `MaxCoins`,
   `HandDiscardCoinPerCard`, `OverkillAlcoholMargin`, `OverkillCoinPerAlcohol`, `InitialAlcoholMax`,
   `MaxAlcoholMax`) maps 1:1 to ctor `0x144de7ff0` stores at `+0xd8..+0xf8`. Earlier evidence
   mislabeled `0xE0` (300) as `InitialCoins`; `0xDC=100` is `InitialCoins` and `0xE0=300` is
   `ChallengeInitialCoins`. The ctor writes `InitialAlcoholMax` (`+0xf4`) = 10, while shipped
   `DA_MainGameRule` serializes 14; effective shipped/model value stays 14. `RULE_CDO_DEFAULTS`
   also carries ctor stores `+0x110=3` (`InitialCurrentSkillItemCount`), `+0x1b8=0.5`,
   `+0x1bc=1.0`, `+0x1fc=1`, `+0x200=5`. Remaining U11 risk is still `B_RULE_UNSERIALIZED`
   (non-serialized CDO fields need a live dump to confirm nothing else overrides them).
4. **U16 growth screen flow.** Vtable check found base class `BCS_ChobiCommand_ShowGrowthScreen`
   slot84 `0x14788a528 -> 0x144d86f30`, slot93 `0x14788a570 -> 0x144479830` (`ret 0`);
   `BCS_ChobiCommand_ShowGrowthScreenLeftOnly` slot84 `0x14788a868 -> 0x144d86f30`,
   slot93 `0x14788a8b0 -> 0x144d872c0`. The LeftOnly override invokes
   `0x1411ffe80` (returns static `0x1488121d0`), passes it to `SetRetryText 0x144e65f60`, and
   sets `byte[rbx+0x340]=1`; consequently `ResolveRetryButtonText 0x144e65ec0` returns empty
   for exec 74/105 (`CS_EVENT_CHALLENGE_100_00`, `CS_EVENT_END10_00`) and the command's RetryText
   override is unreachable. `ShowGrowthScreen 0x144d86f30` zeroes `IsLevelUpOnly +0x328` via
   `0x144e65f50` (`xor edx, edx`), stores RetryText via `0x144e65f60`, and calls slot93.
   `ShowGrowthScreenLeftOnly` body recovered -> `B_SHOW_GROWTH_LEFT` closed; U16 remains partial
   on `B_RETRY_OPTION_BYTES` (writers of bytes `+0x1b7/+0x1d4/+0x1b5` used by
   `GetRetryOpenLevelOptions 0x144e65a70`).
5. **Residual counts.** p07 dossier summary now `items=30, resolved=19, partial=11, blocked=0,
   blockers=13, vectors=440, vectors_referenced=440`. `scoring.cpp` `unresolved_mechanics()`
   entries decrease 9 -> 8 (U13 removed), so fix06 residual 35 -> 34 (search 10, scoring 8,
   bar_rules 16). `p16_agent4_result_ui_vectors.json` holds 159 vectors (crosschecked against 133
   p07 vectors with 0 differences).
6. **Pre-existing stale test expectation fixed during verification.**
   `tests/gameplay/test_p16_agent52_generated_data_literals.py` expected 6 `*_data.inc` files, but
   `p16_agent12_fam_levels_data.inc` and `search_collection_data.inc` had already been merged after
   the agent-52 slice. Updated to 7; `tools/gameplay/p16_agent52_literal_audit.py --json` reports
   `files=7, raw_literals=14, max_raw_literal=12017, max_line=12021, violations=0`.
7. **Clean-room audit.** Updated catalog/allowlist in `tools/gameplay/p16_agent57_cleanroom_audit.py`
   for the new U13 evidence and previously merged owner agent-49 search ledger comments, owner
   host-only session scenario comments, and our U13 comment. `--diff` exits 0 with
   `new unclassified generic markers: 0` (208 informational baseline-vs-HEAD drift items; new=0).

## Changes

All on `agent-17/help-fix06` on top of `22cdb8c8`; no original binaries/media or secrets committed.

- **New probe + evidence**
  - `tools/gameplay/fix06_agent17_scoring_exe_probe.py` — deterministic pefile + capstone + Unicorn
    probe for `u13_getter` (26 real-body Unicorn comparisons), `u13_umg` (36 statement-order checks),
    `u11_ctor` (31 checks), `u16_growth` (26 checks); `all_pass=True`.
  - `reports/evidence/fix06/agent17/scoring_exe_probe.json` — generated evidence (39,649 B,
    sha256 `4f2c11c15e597177f1a1ec6b6e1590689236c8a1b16a51387ea1543651ba76cf`; rerun is
    byte-identical).
- **C++ recovered runtime/UI**
  - `src/gameplay/scoring_recovered.{h,cpp}` — added `alcohol_update_effect_duration` (exact SSE
    order, int32 wrap, MINSS/MAXSS NaN semantics) and `board_count_up_play_rate` (exact double
    associativity + guard); header comment count updated 414 -> 440.
  - `src/gameplay/scoring_vector_runner.cpp` — dispatch for both new U13 runner ops so C++
    conformance runs all 440 vectors; comment count updated 414 -> 440.
  - `src/scoring_ui/recovered_result_composition.{h,cpp}` — `board_count_up_play_rate` signature
    changed to `(int32 length, float end_time, float duration)` with exact double arithmetic and
    guard; added `alcohol_update_effect_duration`; U16 `ShowGrowthScreenLeftOnly` doc/blocker list
    updated (removed `B_BOARD_DURATION`/`B_SHOW_GROWTH_LEFT`).
  - `src/scoring_ui/scoring_ui.{h,cpp}` — binder passes float32 timing operands; untimed binder
    returns documented L1588 fallback `1.0` when no animation timing is available.
  - `src/gameplay/scoring.cpp` — U11 evidence offsets corrected (ctor 10 / shipped 14), U13
    evidence marked high confidence, U13 removed from `unresolved_mechanics()`, U16 wording and
    blockers narrowed to `B_RETRY_OPTION_BYTES`, ending follow-up text updated.
  - `src/gameplay/scoring_recovered_data.inc` — regenerated pinned JSON payload
    (sha256 `5981bcd162c79dc9bc570a8bec8647cd2d877bdb5079a86f823b7550e1830a12`).
- **Python model/oracle/audits**
  - `tools/gameplay/p07_scoring_model.py`, `p07_vectors.py`, `p07_validate.py` — added U13
    functions, 26 new vectors, 21 new constant assertions (including NaN/zero-range/int32-wrap and
    double associativity), removed `B_BOARD_DURATION`/`B_SHOW_GROWTH_LEFT`, updated U16 strings,
    blocker count 15 -> 13, U11 offsets.
  - `analysis/gameplay/scoring_vectors.json` — regenerated, 440 vectors (30 units).
  - `analysis/gameplay/scoring_recovered.json` — U13 marked resolved, U11/U16 evidence updated,
    summary 19 resolved / 11 partial / 13 blockers / 440 vectors (sha256
    `c88115b82590cc1458ab9f0332a9852b49c17190adc5174d46c3d531d9aac733`, 84,438 B).
  - `tools/gameplay/p16_agent4_result_ui_oracle.py`, `p16_agent4_static_audit.py`,
    `p16_agent4_a48_crosscheck.cpp` and `analysis/gameplay/p16_agent4_result_ui_vectors.json`
    — U13/U16 oracle/audit updates; regenerated 159 vectors, oracle hash pins refreshed.
  - `tools/gameplay/p16_agent57_cleanroom_audit.py`,
    `analysis/gameplay/p16_agent57_cleanroom_inventory.json`,
    `docs/gameplay/p16_agent57_cleanroom_audit.md` — U13/U16 catalog entries, marker allowlist,
    pins (`aa9f245231018546f673041c2d3b8bc67386298a32ad381fb28a65a00ea6c760`, 270,998 B) and summary.
  - `docs/gameplay/scoring_recovered.md` — refreshed U11/U13/U16 resolution rows, detailed U13
    getter/UMG formula, removed closed blockers (13 remain), added helper contribution entry.
- **Tests**
  - `tests/gameplay/test_scoring.cpp`, `tests/scoring_ui/test_p16_agent29_scoring_ui_conformance.cpp`,
    `test_p16_agent48_result_composition.cpp`, `test_p16_agent7_result_ui_crosscheck.cpp`,
    `test_scoring_ui.cpp` — C++ expectations/additions for exact U13 and U16 flow.
  - `tests/gameplay/test_p16_agent4_result_ui_audit.py`,
    `tests/gameplay/test_p16_agent45_signed_number.py` — Python oracle/static audit expectations.
  - `tests/gameplay/test_p16_agent52_generated_data_literals.py` — stale data-inc count 6 -> 7.
- **Report**
  - `reports/helpers/fix06-agent-17.md` (this file).

## Verification

Environment: Windows RDP `C:\dgps4-a17`, MinGW g++ 14.2.0 (`C:/mingw64/bin/g++.exe`), Ninja
(`C:/ProgramData/chocolatey/bin/ninja.exe`), CMake Release build dir `work\build-a17`
(`-DDG_BUILD_TESTS=ON`), Python with pefile, capstone 5.0.7, unicorn.

Commands run from `C:\dgps4-a17\repo`:

1. `python tools/gameplay/fix06_agent17_scoring_exe_probe.py`
   Output:
   ```
   u13_getter: PASS unicorn_compared=26 all_match=True
   u13_umg: PASS checks=36
   u11_ctor: PASS checks=31
   u16_growth: PASS checks=26
   ```
   Evidence JSON `all_pass=true`; sections `u13_getter`, `u13_umg`, `u11_ctor`, `u16_growth`;
   mismatches lists empty. Re-run to `work\probe_recheck.json` was byte-identical
   (sha256 `4f2c11c15e597177f1a1ec6b6e1590689236c8a1b16a51387ea1543651ba76cf`).
2. `cmake --build work\build-a17` -> exit 0 (incremental full rebuild).
3. `ctest --test-dir work\build-a17 --parallel 4 --output-on-failure` ->
   `100% tests passed, 0 tests failed out of 198` (22.06 s; log `work\ctest-a17.log`). Includes
   `gameplay.scoring`, `gameplay.scoring_recovered` (440/440), `gameplay.p16_agent5_scoring_conformance`,
   `gameplay.scoring_ui*`, `gameplay.p16_agent45_signed_number`, `dg_bar_rules_tests`.
4. `python tools/gameplay/gen_scoring_recovered_data.py --check` ->
   `ok src\gameplay\scoring_recovered_data.inc sha256=5981bcd162c79dc9bc570a8bec8647cd2d877bdb5079a86f823b7550e1830a12`.
5. `python tools/gameplay/p07_validate.py --exe` ->
   ```
   [data]     hashes 5/5 PASS
   [vectors]  440/440 PASS units=30
   [dossier]  items 30/30 resolved=19 partial=11 blocked=0 referenced_vectors=440 PASS
   [constants] 135/135 PASS
   [exe]      sha256/size + image_base + fingerprints 88/88 + data_checks 14/14 PASS
   OVERALL PASS
   ```
6. `python tools/gameplay/p16_agent4_result_ui_oracle.py --check` ->
   `crosschecked 133 p07 vectors against agent-4 oracle (differences=0, known=0, unexpected=0)`,
   `p16_agent4 oracle check OK`. (Vectors file holds 159 vectors.)
7. `python tools/gameplay/p16_agent4_static_audit.py` ->
   `total: 362 checks, 0 failed` (level 31 ok, 0 failed).
8. `python tools/gameplay/p16_agent57_cleanroom_audit.py --diff` -> exit 0,
   `new unclassified generic markers: 0`, `drift items: 208` (informational baseline drift; new=0).
9. `python tools/gameplay/p16_agent52_literal_audit.py --json` ->
   `files=7`, `raw_literals=14`, `max_raw_literal=12017`, `max_line=12021`, `violations=0`
   (exit 0).
10. Python unittests:
    `python -m unittest tests.gameplay.test_p16_agent4_result_ui_audit tests.gameplay.test_p16_agent45_signed_number tests.gameplay.test_p16_agent57_cleanroom_audit tests.gameplay.test_p16_agent52_generated_data_literals tests.ps4.test_fix06_ps4_closure_audit tests.ps4.test_fix06_ps4_gameplay_path_check tests.parity.test_p20_agent47_scoring_flow_audit`
    -> `Ran 142 tests in 3.827s`, `OK (skipped=1)`.
    Also `tests.gameplay.test_p16_agent10_lp_start_probe` -> `Ran 11 tests ... OK`.
11. `git status --short` reviewed: only source/tools/docs/tests/generated analysis JSON/probe evidence/
    report changed; no original exe/assets/binaries or secrets staged.

## Handoff / Next steps

- Owner agent-28: integrate `agent-17/help-fix06` into `agent-28/fix06`; it is based directly on
  `22cdb8c8`. After merge, re-run `p07_validate.py --exe`, `p16_agent4_result_ui_oracle.py --check`,
  `p16_agent4_static_audit.py`, `p16_agent57_cleanroom_audit.py --diff`, `gen_scoring_recovered_data.py --check`,
  and the host ctest suite to confirm no owner-branch drift.
- Remaining scoring blockers (static/host evidence done, live/console capture still PENDING):
  `B_OVERKILL_RUNTIME` (U10 live overlay/timeline), `B_RULE_UNSERIALIZED` (U11 non-serialized CDO
  dump), `B_COIN_END_SEMANTIC` (U12 live End animation), `B_BP_BYTECODE`/`B_BUST_BRANCH`/
  `B_RUNTIME_CAPTURE` (U14/H10), `B_RETRY_OPTION_BYTES` (U16 option-byte writers `+0x1b7/+0x1d4/+0x1b5`),
  `B_DIFFICULTY_SAVE`/`B_DIFFICULTY_FINAL_LEVEL` (U17), `B_RANK_HELPER`/`B_RANK_PERCENT_BRANCH` (U19),
  `B_AUDIO_ORDER` (U20), `B_RUNTIME_CAPTURE` (cross-cutting live before/after save + result capture),
  `B_LEVEL_MULT_RUNTIME` (H7/U08).
- Next concrete scoring probes: (a) live Unreal/PS4 trace for `CountUpPlayRate` and WB_Coin End
  animation; (b) reflection/debugger dump of live `DA_MainGameRule` CDO to close U11; (c) locate
  writers of growth option bytes `+0x1b7/+0x1d4/+0x1b5` for U16; (d) capture original-runtime
  before/after save + result screen for the `B_RUNTIME_CAPTURE` items.
- Cleanroom audit note: `analysis/gameplay/p16_agent57_cleanroom_inventory.json` is baseline-pinned
  by convention (baseline targets/anchor lines retained, only resolutions/summary/pins/docs hash
  refreshed); `--diff` drift 208 items with `new=0` is expected, not a regression.
