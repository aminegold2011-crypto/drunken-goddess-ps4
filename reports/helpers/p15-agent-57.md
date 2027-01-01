# p15 helper (agent-57) — docs audit: stale clean-room/b05/g01 wording vs p04/p05 evidence

## Summary

Report-only audit of the p15 documentation slice requested by owner agent-20:
`docs/gameplay/bar_rules_refactor.md` plus the bar runtime, session-controller,
state-machine and (secondary) boot/core-loop docs. No source, doc, test or
other-agent report was modified. All proposed patches below are for the owner
to apply on the p15 branch.

Audited tree: branch `agent-57/help-p15` at
`edf747b46cec102fd370f1b6317740291dd8def6` (owner WIP `origin/agent-20/p15`),
working tree clean. Evidence baseline checked against `edf747b` source,
`analysis/gameplay/bar_rules_recovered.json` (p04) and
`analysis/gameplay/bar_state_machine_recovered.json` (p05).

**Headline drift (confirmed against `edf747b`):**

| Doc | Stale claim at `edf747b` | Actual evidence / source |
| --- | --- | --- |
| `bar_rules_refactor.md` | 22 unresolved mechanics; 12 `ActiveBlocked` + 3 `RemovedProven` hooks; U01/U15/U22/U23 listed as blockers; only p39 delivered; 159 vectors only | 18 unresolved, 11 active + 4 removed (`classify_drink` added); U01,U11,U13,U15,U22,U23 resolved (p04); p04 integrated at `edf747b` (442 vectors, 64 fns) |
| `bar_rules_refactor.md:58` | Femme wrappers `0x144cf92b0` / `0x144cf96d0` | p04 U11: wrappers `0x144dd5090` / `0x144dd50a0`, impl `0x144dd55f0` |
| `bar_runtime.md` | Step 2 requires `hooks.classify_drink`; without it `unresolved_id="U01"`; g01 naming | `RuleHooks` has no `classify_drink`; U01 resolved (`Alcohol >= 4`, `0x144df2217`); 11 active hooks listed below |
| `session_controller.md` | b05 clean-room source of truth; Q1-Q8 mostly unresolved/hypothesized; T06/T08/T10/T19/T23-T25/T27/G09/G13/T29 legacy labels; `bar::build_board_glasses` + `rule_hooks.classify_drink`; "missing classify hook U01" test | p05: 39 confirmed + T12 partial guard + G13 confirmed dev path + T29 blocked_reclassified; Q1,Q2,Q4,Q5,Q6,Q7,Q8 resolved, Q3 partial; actual code calls `bar::build_turn_glasses` (`main_game_session.cpp:722`) and `classify_drink` is absent from source/tests |
| `state_machine.md` | Legacy b05+b16 status/Q-table/mermaid/checklist; Q5/Q6/Q7/Q8 partial; `SYS_05BTN_END_000` not present; T27 C/h; T29 H | p05 resolves Q5/Q6/Q7/Q8; T27 resume chain recovered; T29 `blocked_reclassified` for inbound Blueprint trigger; `SYS_05BTN_END_000` in `DA_LocalizeTextData_UI` (ja タイトル / en "Title Screen"); file must stay parity-pinned to `analysis/gameplay/state_machine.json` until p15 migrates evidence tables |
| `boot_state_machine.md`, `boot_sequence.md`, `core_loop.md` | Clean-room/placeholder framing and pre-p05 boot hypotheses | Add wave-5 scope banners + p05 Q7/G13 correction (normal startup preloads `LV_Sandbox_MainGame` @216 then boot/language/logo -> title; `OpenLevelBySoftObjectPtr` @379 is dev-only Two-key path) |

Non-overlap: this report does not repeat agent-15's p05-vs-`main_game_session.cpp`
gap audit, agent-26's p14 parity corpus, or agent-38's independent test run; it
only cites them where the docs reference their results.

## Findings — exact file:line patch proposals

### P0 — `docs/gameplay/bar_rules_refactor.md`

File at `edf747b`: 233 lines, 19,488 bytes, SHA-256
`ff8a346175f888e0c562082ecb13f85ab4a64a124d090965624dba3f6599fd49`.
This is the p71 doc; p04 is now integrated in source, so the doc is stale.

1. **Lines 3-8 (status framing)** — replace:
   ```text
   Host-side bar/drink/skill rules for the wave-5 faithful port, covering
   `src/gameplay/bar_rules.{h,cpp}` and its runtime adapters. Status at `edf747b`
   (p04 integrated): **18 unresolved mechanics** (U02, U03, U04, U05, U06, U07,
   U08, U09, U10, U12, U14, U16, U17, U18, U19, U20, U21, U24) and **6 resolved**
   (U01, U11, U13, U15, U22, U23). `RuleHooks` retains 11 `ActiveBlocked`
   bindings; 4 historical hooks were removed as `RemovedProven`. Every proven
   formula is a free function with a shipping-exe/Blueprint citation, a named
   evidence key, and vector tests; every remaining unknown is listed in
   `unresolved_mechanics()` + `hook_registry()`.
   ```
   Remove the stale "Clean-room `RuleHooks` are kept only where ..." wording.

2. **After line 20 (sources)** — add the p04/p05 evidence bullets:
   ```text
   - p04 recovered rules and vectors (agent-3, branch `agent-3/p04`):
     `analysis/gameplay/bar_rules_recovered.json` (112,216 B, sha256
     `8019f1124a2e1c5cb1165f2bad913bdc174a11a91af0f3a8c08d647e3b1beb39`;
     24 units = 6 resolved, 14 partial, 4 blocked) and
     `analysis/gameplay/bar_rule_vectors.json` (119,659 B, sha256
     `35c0c9b18b29d355dc94f8d65fa897aa6f91c22598fd3a09b342ade4995673f8`;
     442 vectors = 159 p39 base + 283 p04 extension), 64 model functions,
     66 exe signatures, 38 Blueprints, 9 `DA_SkillItemV2` rank maps.
     Checked by `python tools\gameplay\verify_bar_rules_recovered.py --check`.
   - p05 recovered loop state machine (agent-16, task p05):
     `analysis/gameplay/bar_state_machine_recovered.json` (328,429 B, sha256
     `1608043810dbb0e3f57109af3b8605732d6ca0bdf855444eea49287619e34649`;
     22 states, 42 transitions, Q1-Q8, 46 trace vectors, 870 validator checks).
   ```

3. **Lines 26-30 ("only p39 had pushed")** — replace with:
   ```text
   - Delivered evidence integrated at `edf747b`: p39 (native base) and p04
     (`bar_rules_recovered.json`, 442 vectors) drive this module; p05
     (`bar_state_machine_recovered.json`) supersedes the legacy b05/b16 loop
     labels in `session_controller.md` / `state_machine.md`. p14 parity corpus
     (agent-26) pins the p04/p05 vectors. Chat-only address notes remain
     non-authoritative.
   ```

4. **Lines 42-50 (hook counts)** — replace:
   ```text
   - `ActiveBlocked` (11): still consulted at runtime because the full original
     behavior is not decoded. The binding names the owning `U` id and an evidence
     key that must be in that mechanic's `rule_ids`.
   - `RemovedProven` (4): historical clean-room hooks removed from `RuleHooks`;
     the binding records the confirmed evidence key and the free function(s) that
     replaced them.

   `unresolved_mechanics()` holds the blocker register: 18 entries (U02-U10, U12,
   U14, U16-U21, U24). U01, U11, U13, U15, U22 and U23 are resolved and removed
   from the register.
   ```
   Source proof: `src/gameplay/bar_rules.cpp` `unresolved_mechanics()` at line
   1843 returns the 18 ids; `hook_registry()` at line 2070 returns 15 bindings.

5. **Lines 52-58 (removed hooks table)** — title `### Removed hooks (3)` ->
   `(4)`; add row:
   ```markdown
   | `classify_drink` | `DRINK-CLASSIFY` | `drink_strength()`, `build_turn_glasses()`, `reference_resolve_transform()` | `InitDrinkDeckOption 0x144df1ff0`, predicate `0x144df2217` (`cmp dword [drink+0x4c],4; setge`); 12 drinks split 6 strong / 6 weak (p04 U01, 14 vectors) |
   ```
   Also in the existing `femme_blessing_triggers` row (line 58), correct the
   wrapper addresses from `0x144cf92b0` / `0x144cf96d0` to
   `0x144dd5090` / `0x144dd50a0` (p04 U11; impl `0x144dd55f0`).

6. **Lines 69-71 ("All formulas ... p39 ... 159 vectors")** — replace with:
   ```text
   All formulas below are transcribed from shipping-exe/Blueprint evidence in
   p39 (`bar_rules_functions.json`, 159 base vectors V001-V159) and p04
   (`bar_rules_recovered.json`, 442 vectors total across 64 functions), unless
   noted; p04 vectors W001-W283 extend the base set.
   ```

7. **After line 150 (resolved U01/U15/U22/U23)** — add a short resolved
   subsection before "Remaining blocker register":
   ```markdown
   ### Resolved drink classification, rank payloads and levels (U01/U15/U22/U23)

   | Unit | Proven behavior | Evidence | Vectors |
   |---|---|---|---:|
   | U01 | strong iff `Alcohol >= 4`; `drink_strength()` | `InitDrinkDeckOption 0x144df1ff0`, predicate `0x144df2217` | 14 |
   | U15 | ClearCards rank 0..3 = 0/1/2/3 Check (`DA_SkillItemV2_0001`) copies | `BP_SkillEffect_ClearCards_C` Kismet + localization | 6 |
   | U22 | 0004 ranks 0..3 = 2/3/4/5 (rank0 CDO 2); 0008 = 100/50/25/10 (rank0 CDO 100) | typed rank maps + Kismet | 18 |
   | U23 | `CalcLevelForXP 0x144e07fb0`, cumulative thresholds from 20-row `DT_PlayerLevelStatus` | native + typed table | 26 |

   `classify_drink` no longer exists in `RuleHooks` and `build_turn_glasses()`
   uses the recovered `drink_strength()` directly (U01).
   ```

8. **Lines 152-180 (blocker register)** — change heading to
   `## Remaining blocker register (18 unresolved mechanics)`; delete rows
   **U01 (line 159)**, **U15 (line 171)**, **U22 (line 178)**, **U23 (line 179)**.
   Add a `p04 status` column with: U02 blocked, U10 blocked, U16 blocked,
   U17 blocked; U03, U04, U05, U06, U07, U08, U09, U12, U14, U18, U19, U20,
   U21, U24 partial. Update stale probe cells with p04 recovered subsets:
   - U04: Double-Fist roll/multiply proven (`ReduceAlcoholResultRandom`,
     `BP_DrinkResultEffect_MultiplyAlco`); only Fam 0006 activation halving open.
   - U05: `delta = clamp(trunc(f32(alcohol)*f32(mult)), -99, 99)` at
     `0x144daa870`/`0x144da9b50`; effect hook payload semantics open.
   - U06: CanDrink/IsBustable/IsBusted/overflow/percent/WouldBust/state
     thresholds proven (`0x144cf6d30`, `0x144cf8d00`, `0x144cf8d30`,
     `0x144cf7770`, `0x144cf77a0`); effect hooks/TP mapping open.
   - U07: `FillRankRequiredAlcohol 0x144dcfc10`, `GetEffectiveTrickRank
     0x144dce5f0`, `GetEffectiveRequiredAlcohol 0x144dce860`; caller
     weights/rule 0009 writer open.
   - U08: Doping 0007 first-update unbind + `BCS_DrawCardEffect_Random`
     resolved; draw-decay formula/LastDrink reset range open.
   - U09: `FamWeightScale 0x144ded240` modes 0/1/2, chance gate `0x144df6558`,
     weighted picker `0x144df35a0`; selector construction/fallback open.
   - U12: listed formulas already proven (`fam_gauge_max/add`, blessing,
     `round_scaled_cost`); call sites/remains open.
   - U14: pattern filter/`RandRange 0x141ea8830`/strong-then-weak/cumulative
     pick/fallback; pool internals open.
   - U18: `InitDrinkDeckTemplates 0x144df22f0` copies templates to MS+0x1c8;
     selection/sampling reader open.
   - U19: `CanUseTrick 0x144ded680` reason ordering, `GetTrickUseCoinCost
     0x144df1b70`, `SetTrickUseRestriction 0x144df76a0`; helper `0x144deed80`
     open.
   - U20: `BaseAlcoholMax 0x144e0a180`/`0x144e07e80` sum/cap,
     `femme_max_down 0x144deb260`, `FindPlayerProgress 0x144df17e0`; rule 0017
     `+0x4e8` amount/writers open.
   - U21: `IsFamOverkill 0x144df26b0` conditions/threshold item `+0xec`, cost
     `0x144ded2b0`; Last Call comparator (`>= max+10`) and
     OverkillOnlyFinish/multiplier open.
   - U24: `LockRandomTrickType 0x144dd2a20` gate `0x1448810c0`, lock id MS+0x528,
     seal `0x144df74b0`, Dedup MS+0x518; helper internals open.
   - U02/U10/U16/U17 remain blocked per p04 (data-only facts; no formula
     claimed).

9. **Lines 182-191 ("Active hooks (12)")** — replace with `(11)` and:
   ```text
   `fam_alcohol_percent_condition` (U02, `FAM-ELIGIBILITY`),
   `resolve_transform` (U03, `TRANSFORM`), `fam_activation_halve` (U04,
   `FAM-ACTIVATE`), `resolve_alcohol_delta` (U05, `GLASS-DELTA`),
   `evaluate_bust` (U06/U21, `BUST`), `effective_rank_thresholds` (U07,
   `SKILL-REQUIREMENT`), `draw_weight` (U08, `SKILL-DRAW`), `fam_rule_weight`
   (U09, `FAM-SELECT`), `resolve_base_abv` (U10, `GLASS-ABV`), `fam_rule_trigger`
   (U12, `FAM-GAUGE`), `sample_drinks` (U14, `DECK-DRAW`).
   ```
   Delete `classify_drink` (line 184).

10. **Lines 198-210 (test coverage)** — replace stale counts and add p04/p14:
    ```markdown
    - `tests/test_bar_rules.cpp`: 18 `DG_TEST` functions at `edf747b`
      (`dg_bar_rules_tests`; agent-38 independently observed 19/19 test cases
      PASS in `reports/helpers/p15-agent-38.md`). Covers 159 p39 vectors, p04 442
      vectors across 64 functions, Femme state machine, blocker register
      (18 unresolved / 15 hook bindings = 11 active + 4 removed),
      removed-hook assertions (including `classify_drink`), U01 `Alcohol >= 4`
      classification, U15 ClearCards payloads, U22 defaults, U23 XP thresholds.
    - `tests/test_bar_runtime.cpp`: 7 `DG_TEST` functions (`dg_bar_runtime_tests`,
      7/7 per agent-38); hook pass-through uses remaining `fam_activation_halve`
      (U04); U08/U10/Femme runtime tests.
    - p14 parity corpus (agent-26): `tools/parity/goldens/p15/` and
      `tools/gameplay/p15_bar_parity.py` pin 442 bar-rule + 46 state-machine
      vectors; run `python tools\gameplay\p15_bar_parity.py check`.
    ```


11. **Lines 212-233 (handoff)** — replace items 5-6 and keep 1-4:
    - Item 5: p04/p05 are delivered and p04 is integrated at `edf747b`; do not
      ask them to publish. Track remaining bar blockers: 4 blocked (U02, U10,
      U16, U17) and 14 partial; p05 blockers
      `B-Q3-EXTERNAL-CALLERS`, `B-T29-BLUEPRINT-ENDING-TRIGGER`,
      `B-UFS-STARTSEARCHMODE-COMMAND`, `B-HELPER-SYMBOLS`. p14 parity and
      agent-15/38 reports are separate evidence, not chat-only leads.
    - Item 6: remove the machine-specific
      `C:\dgps4-a19\build\r21-full` path; use a reproducible host build dir:
      `cmake --build <build-dir> --target dg_bar_rules_tests dg_bar_runtime_tests`
      then run the two test executables.

### P1 — `docs/gameplay/bar_runtime.md`

File at `edf747b`: 114 lines, 6,337 bytes, SHA-256
`49c54985bf892442016a8c0f6fa5f686594590d99fca4d850d86933c21bfcb69`.

| Line(s) | Stale text | Proposed replacement |
| --- | --- | --- |
| 1 | `# Bar runtime adapter and r15 hook contract (r16)` | `# Bar runtime adapter and session hook contract (legacy r15/r16 labels)` |
| 5-7 | `g01 rule module` / `delegated to g01` | `bar_rules module in src/gameplay/bar_rules.h` (g01 is the legacy task alias); keep "contains no game formulas" |
| 23-24 | `Three g01 fields` | `Three bar_rules fields` |
| 68 | `## r15 contract (v1)` | `## Session hook contract (v1) (legacy r15 wording; authoritative comment in src/gameplay/bar_runtime.h lines 105-142)` |
| 74-76 | `2. Provide hooks.classify_drink before build_turn_glasses(). Without it g01 returns ok=false, unresolved_id="U01" unchanged. Hooks U02..U14 are optional pass-throughs.` | `2. No hook is needed for strong/weak classification: U01 is resolved (Alcohol >= 4 at 0x144df2217), RuleHooks has no classify_drink, and build_turn_glasses() uses drink_strength() directly. Optional pass-through hooks are the 11 ActiveBlocked bindings: fam_alcohol_percent_condition (U02), resolve_transform (U03), fam_activation_halve (U04), resolve_alcohol_delta (U05), evaluate_bust (U06/U21), effective_rank_thresholds (U07), draw_weight (U08), fam_rule_weight (U09), resolve_base_abv (U10), fam_rule_trigger (U12), sample_drinks (U14).` |
| 90-91 | `unresolved_id values (U01..U24)` | `unresolved_id values are limited to the 18 unresolved ids (U02,U03,U04,U05,U06,U07,U08,U09,U10,U12,U14,U16,U17,U18,U19,U20,U21,U24); resolved ids (U01,U11,U13,U15,U22,U23) are not returned as unresolved_id` |
| 106-114 | Tests section only mentions 7 tests / hooks discipline | Keep 7 tests; add `dg_bar_rules_tests` (18 `DG_TEST`, p04 442 vectors) and p14 parity check; state `RuleHooks::classify_drink` was removed (not part of the 11 pass-through hooks) |

### P1 — `docs/gameplay/session_controller.md`

File at `edf747b`: 398 lines, 36,269 bytes, SHA-256
`425e73d5d7cf14c40ca91d1727a7971334351d15d01890d96a37a1ecf8ad48eb`.
The file documents the legacy b05-pinned controller; source
`main_game_session.cpp` at `edf747b` differs from `origin/main` by only
8 lines (removal of the U01 host hook policy + comment; SHA-256
`e2eb219495e3506572cbc1ce87115b12fa48c9a996a46f1c8bb9fa7ae6c01fca`).

1. **Lines 1-7 (status/source of truth)** — replace with scope banner:
   ```markdown
   # Main-game session controller (legacy r15 seam)

   Status: host/PS4-portable controller currently pinned to the legacy b05/b16
   evidence tables (`analysis/gameplay/state_machine.json`,
   `docs/gameplay/state_machine.md`; 22 states, 42 transitions). Wave-5 target
   truth is `analysis/gameplay/bar_state_machine_recovered.json` (p05, sha256
   `1608043810dbb0e3f57109af3b8605732d6ca0bdf855444eea49287619e34649`):
   22 states, 42 transitions = 39 `confirmed`, T12
   `confirmed_call_partial_guard`, G13 `confirmed_dev_path`, T29
   `blocked_reclassified`; Q1, Q2, Q4, Q5, Q6, Q7, Q8 resolved and Q3 partial;
   46 trace vectors / 870 validator checks. Wiring p05 into this controller is
   task p15 (owner agent-20); see `reports/helpers/p15-agent-15.md` for the
   code-gap audit. No iOS-port repository, code, report, or asset was
   consulted. No original game files are committed.
   ```

2. **Lines 24-25** — replace with:
   ```text
   Legacy b05 policy seams (`SessionPolicies`) remain in code for parity; p05
   now resolves most of Q1-Q8 (see §11). Until p15 wires the recovered
   contracts, traces/details still carry legacy b05 labels such as G09.
   ```

3. **Line 72** — keep the literal trace name accurate:
   replace `records start_game_phase with G09 -> Start (hypothesized native body)`
   with `records start_game_phase with the legacy literal "G09 -> Start (hypothesized native body)" (pinned by main_game_session.cpp:2024 and flow/scenario tests until p15 updates code+golden) and applies policy.start_game_phase (default: replace with Start). p05 confirms G09: no native grant; base StartGamePhase 0x144dd6b90 broadcasts OnStartGamePhase and BP_Drinker_Player grants/activates GA_MainGameState_Start_C with Level=Conv_BoolToInt(FinishedOpening).`

4. **Line 130 (ShuffleDrinksOnBoard)** — replace stale mechanism:
   `builds 3 board glasses via bar::build_board_glasses using rule_hooks.classify_drink; without that hook it records setup_drink_deck ok=false unresolved=U01 instead of guessing (g01 U01)`
   -> `builds 3 board glasses via bar::build_turn_glasses (main_game_session.cpp:722) using recovered U01 classification (Alcohol >= 4); RuleHooks has no classify_drink and build no longer fails with unresolved_id="U01" (main_game_session_results.cpp:157 asserts default U01 board build)`
   Note: `bar::build_board_glasses` does not exist in `bar_rules.h`; the only
   builder is `bar::build_turn_glasses` (`bar_rules.h:920`).

5. **Line 139 (CustomDeck)** — replace `SetupDrinkDeck through g01 (same U01-aware path)`
   with `setup_drink_deck through bar::build_turn_glasses (recovered U01; no hook)`.

6. **Lines 168-170 (confidence counts)** — replace with:
   ```text
   Legacy b05 counts (pinned in `state_machine.json`): 31 confirmed, 6
   hypothesized (T06, T08, T19, T29, G09, G13), 5 mixed
   confirmed-call/hypothesized-condition (T10, T23, T24, T25, T27).
   **Superseded by p05** (`bar_state_machine_recovered.json`): 39 confirmed,
   T12 `confirmed_call_partial_guard`, G13 `confirmed_dev_path`, T29
   `blocked_reclassified`; Q1,Q2,Q4,Q5,Q6,Q7,Q8 resolved, Q3 partial.
   ```

7. **Transition table rows** — apply these status/mechanism patches:

| Line | ID | Replace current row basis with |
| ---: | --- | --- |
| 179 | T06 | `C` (p05): `SelectGlassPlayer` self re-entry via `HasGameplayTag(Twice.Player)` (`OnHasTag @1753`) grants `SelectGlassPlayer_C` with Level=1; otherwise `Skip.Player` fast path or wait/select completion grants `SelectGlassBartender_C` (T05). Legacy `policy.player_glass_reselect` default false is retained only as a test seam and no longer matches proof. |
| 181 | T08 | `C` (p05): `SelectGlassBartender` `Twice.Fam` loops via `GA_Fam_SelectGlass_C` without state change; `IsSelectedByPlayerAndBartender()==true` or `Skip.Player` -> `SelectedGlassBoth_C` (T07, `K[53]@1722` true); false -> `SelectGlassPlayer_C` (T08, false). |
| 183 | T10 | `C` (p05): unconditional after `WaitDelay(0.2)` from `SelectedGlassBoth` `K[103]@2961`; Cheer always precedes DrawCard (DrawCard only after Cheer end + glass return + `Turn.End`). |
| 192 | T19 | `C` (p05): `RandResult<4` (1..6; `FixResult.Front` forces 6) -> `SelectGlassBartender_C`; `>=4` -> `SelectGlassPlayer_C` (T18). |
| 196 | T23 | `C` (p05): explicit `EqualEqual_IntInt(GetLP,0)` at `K[45]@943` (K2) and `K[141]@3784` (Bust); LP==0 -> `CS_EVENT_020_00` -> GameOver. |
| 197 | T24 | `C` (p05): LP!=0 K2 -> `CS_Battle_Lose` coin flip; false -> `Bust` LP check -> `SearchModeSubsystem.Start(false,false)@3867` (`0x144e200f0` entry guards decoded). Residual wrapper blocker `B-UFS-STARTSEARCHMODE-COMMAND`. |
| 198 | T25 | `C` (p05): LP!=0 K2 coin flip true -> `Shuffle(false)`, restart glasses, `Turn.End@2857`, `ChoiseSkillItem_C@3070`. |
| 200 | T27 | `C` (p05): `BustBoth` `CS_Battle_Draw` export 18 `RestartMainGame_1` -> `CmdRestartMainGame 0x144d735c0` -> `RestartMainGame 0x144df5ed0` -> EndGamePhase -> reset slots -> `StartGamePhase` `0x144df8240`/`0x144dd6b90` -> `GA_MainGameState_Start`. Current r15 `terminal` trace is legacy until p15 wires resume. |
| 202 | T29 | `blocked_reclassified` (p05): Blueprint Ending assets have zero external refs across 3672 packages; shipped endings are event-script driven via `AchieveEnding`/`ShowEnding` IDs 1..11 (native `0x144e051a0`/`0x144d86610`/`0x144d7f010`); inbound Blueprint trigger blocked as `B-T29-BLUEPRINT-ENDING-TRIGGER`. |
| 206 | G09 | `C` mechanism corrected (p05): `StartGamePhase` base `0x144dd6b90` broadcasts `OnStartGamePhase`; `BP_Drinker_Player` handler `@1209` grants/activates `GA_MainGameState_Start_C` on subsystem ASC with `Level=Conv_BoolToInt(FinishedOpening)`. |
| 221 | G13 | `C` `confirmed_dev_path` (p05/Q7); see boot patch below. |

8. **Lines 223-246 (§6 policy hooks)** — heading -> `## 6. Policy hooks (legacy b05 seams; p05 status noted)`; add a p05 disposition column/notes:
   - `should_launch_cheer` T10 (Q3): T10 confirmed unconditional; default `true` matches; keep seam only for tests.
   - `player_glass_reselect` T06: proof is `Twice.Player` tag predicate; default `false` no longer represents game behavior.
   - `both_glass_selected` T07/T08: default true matches `IsSelectedByPlayerAndBartender()` true path; the false branch matches T08; `Twice.Fam` loop is not modelled by this bool seam.
   - `coin_flip_bartender_first` T19/T18: proof is `RandResult<4` -> bartender else player; seam lacks RandResult input.
   - `bust_player_decision` T23/T24/T25 (Q4): LP==0 explicit GameOver; LP!=0 coinflip true -> ChoiseSkillItem, false -> Bust (GameOver if LP==0 else SearchMode); default policy is an approximation.
   - `start_game_phase` G09 (Q1): resolved mechanism, seam is legacy.
   - `retry_text_override_key` Q6/U16: `SYS_05BTN_END_000` is GameOver "Title Screen" text (`WB_GameOver K[97]`, ja タイトル / en "Title Screen"); `WB_GameMenu` TitleButton uses `SYS_05BTN_MNU_012`; `OpenConfirmDialog` mode=2 Quit executes the quit command, mode=1 Title travels to level + "From=Menu?" (`0x144cec630`/`0x142892ed0`); only `CS_Menu_Exit` direct call site remains unknown.
   - L243-246: remove `rule_hooks.classify_drink`; state the forwarded rule hooks are the `bar::RuleHooks` copy (`main_game_session.cpp:2059`) with 11 ActiveBlocked members (list or refer to `bar_rules.h:744`), plus `scoring_hooks.victory_coin_reward`, `scoring_hooks.resolve_retry_text`, `bar_catalog` / `scoring_catalog` pointers. Note `evaluate_bust` is still forwarded.

9. **Line 357 (map-entry markers)** — append `(literal is legacy; update code literal + flow/scenario tests together when p15 wires G09)`.

10. **Lines 368-380 (tests)** — line 376 "missing classify hook U01" is stale:
    replace `(including negative branches: cancel, reroll reject, missing classify hook U01, deferred async, both-bust terminal, unknown ending template, menu block)`
    with `(including negative branches: cancel, reroll reject, U01 default board build with recovered Alcohol>=4 classification (test_main_game_session_results.cpp:157), deferred async, both-bust terminal, unknown ending template, menu block)`.
    Add p05 evidence line: `analysis/gameplay/bar_state_machine_recovered.json` has 46 deterministic vectors and the validator runs 870 checks; 32 unittest cases in `tests/gameplay/test_bar_state_machine.py` (observed PASS by agent-57).

11. **Lines 382-398 (§11 Q table)** — replace each row with p05 truth:
    ```markdown
    | Question | p05 status | Resolution / remaining work |
    | --- | --- | --- |
    | Q1 StartGamePhase native body | **resolved** | Base `0x144dd6b90` sets `+0x58=1`, calls EndGamePhase on peer subsystems, broadcasts OnStartGamePhase; MainGame override `0x144df8240` resets/initializes then calls base at `0x144df8b07`; BP_Drinker_Player handler `@1209` grants/activates Start with Level=FinishedOpening?1:0 on subsystem ASC. Legacy `policy.start_game_phase` seam remains until p15 wiring. |
    | Q2 Ending trigger / Ending_02 | **resolved** | Blueprint Ending assets have zero external refs; shipped endings are event-script driven: `AchieveEnding` 0x144e051a0 (persists IDs 1..11), `ShowEnding` 0x144d86610, `HideEnding` 0x144d7f010; Ending_02 is CDO-only child of Ending_C. T29 inbound Blueprint trigger stays blocked (B-T29-BLUEPRINT-ENDING-TRIGGER). |
    | Q3 Cheer vs DrawCard; other entries; BustBoth resume | **partially resolved** | SelectedGlassBoth order resolved: 0.2 s -> unconditional `Cheer_C` `K[103]@2961` -> WaitAbilityEnd(Cheer) -> glass-return timeline -> `Turn.End` `K[26]@536` -> DrawCard `K[27]@729`. BustBoth resume resolved: `RestartMainGame` chain -> StartGamePhase -> Start (T27). Still open: external activation callers of CoinFlip/CustomDeck/1stCheers/ReduceAlcohol (B-Q3-EXTERNAL-CALLERS; 1stCheers is only a soft class reference in `DA_LevelLook_L4.MosaicOffStates`, not a transition edge); StartSearchMode command wrapper (B-UFS-STARTSEARCHMODE-COMMAND). |
    | Q4 BustPlayer LP predicate/branch ordering | **resolved** | Both LP tests are explicit `EqualEqual_IntInt(GetLP,0)` (`K[45]@943`, `K[141]@3784`). LP==0 -> `CS_EVENT_020_00` -> GameOver; LP!=0 K2 -> `CS_Battle_Lose` coin flip -> true: Shuffle/restart/Turn.End/ChoiseSkillItem, false: Bust -> SearchMode `Start(false,false)` or GameOver if LP==0; `Start 0x144e200f0` guards decoded. Legacy `policy.bust_player_decision` remains until p15 wiring. |
    | Q5 Dynamic class Temp_class_Variable | **resolved** | CoinFlip `K[11]@188`: `RandResult>=4` (1..6, FixResult.Front forces 6) -> SelectGlassPlayer_C, else SelectGlassBartender_C. SelectGlassBartender `K[53]@1722`: `IsSelectedByPlayerAndBartender()` true -> SelectedGlassBoth_C, false -> SelectGlassPlayer_C; Twice.Fam loops GA_Fam_SelectGlass_C; Skip.Player -> SelectedGlassBoth. |
    | Q6 WB_GameMenu quit-to-title / SYS_05BTN_END_000 | **resolved** | `SYS_05BTN_END_000` exists in `DA_LocalizeTextData_UI` (ja タイトル / en "Title Screen"), used by WB_GameOver K[97]; WB_GameMenu TitleButton text is `SYS_05BTN_MNU_012`. Native BCS_GameMenuWidget confirms: TitleButton -> confirm mode 1 -> OpenConfirmDialog -> resolve level + "From=Menu?" -> `0x142892ed0`; QuitButton -> confirm mode 2 -> quit console command via `0x142978a40`; CS_Menu_Exit direct call site not found. |
    | Q7 Boot G13 shortcut | **resolved** | `confirmed_dev_path`: normal startup does LoadAsset(LV_Sandbox_MainGame) @216 async preload (OnLoaded @1114) then Boot/language/logo -> WB_Title; `OpenLevelBySoftObjectPtr` @379 is only reached from DevelopmentBuild()-gated InpActEvt_Two @1319 with one-shot Temp_bool_IsClosed guard (@353/@368/@472). Not a normal title path; do not wire as title shortcut. |
    | Q8 In-script CS_* effects | **resolved (with native blockers)** | 29 scripts / 774 commands digested; StartMainGame 0x144df81f0, StartSearchMode 0x144e200f0, RestartMainGame 0x144df5ed0, AchieveEnding/ShowEnding/HideEnding mapped. Remaining blockers: B-UFS-STARTSEARCHMODE-COMMAND, B-HELPER-SYMBOLS. |
    ```
    Closing lines 395-398: replace "No placeholder behavior is presented as confirmed..." with a note that legacy b05 policy seams and G09 trace literal remain until p15 replaces them, and that p05 truth/vector counts live in `bar_state_machine_recovered.json` (32 unit tests / 46 vectors / 870 checks).

### P1 — `docs/gameplay/state_machine.md`

File at `edf747b`: 415 lines, 64,654 bytes, SHA-256
`4628909ac927b3e2c5d7d16e05ea63f9070b274cb72cf47d06bd55b11e33fdd6`.
This file is the legacy b05+b16 doc that `analysis/gameplay/state_machine.json`
and existing C++ evidence tests pin; do **not** rewrite its legacy fields —
add a supersession banner and update stale status/Q/checklist statements.

| Line(s) | Stale text | Proposed patch |
| --- | --- | --- |
| 1 | `# Main gameplay state machine (b05 + b16 follow-up)` | `# Main gameplay state machine (legacy b05 + b16 follow-up; p05 supersedes loop truth)` |
| 3 | Status says only Q1/Q2/Q4 and part of Q3 resolved | Prepend banner: `**Wave-5 update (p05, agent-16):** loop truth is now `analysis/gameplay/bar_state_machine_recovered.json` (sha256 `1608043810...`, 22 states, 42 transitions = 39 confirmed + T12 confirmed_call_partial_guard + G13 confirmed_dev_path + T29 blocked_reclassified; Q1,Q2,Q4,Q5,Q6,Q7,Q8 resolved, Q3 partial; 46 vectors/870 checks). This file and `analysis/gameplay/state_machine.json` remain the legacy b05/b16 parity contract pinned by `main_game_session` tests; see `docs/gameplay/bar_state_machine_recovered.md`.`
| 7 | `Clean-room note: ...` | Keep provenance but scope it: `Legacy b05/b16 provenance: facts derived from original cache + committed inventories (not clean-room runtime); p05 re-derived 153 Kismet citations / 30 native anchors from a fresh 41-asset probe (original exe sha256 9c657b78...).` |
| 142 | Ending family legacy/unreachable, handler not disassembled | Add p05 Q2: shipped endings event-script driven `AchieveEnding`/`ShowEnding`/`HideEnding` (native `0x144e051a0`/`0x144d86610`/`0x144d7f010`, IDs 1..11); T29 reclassified `blocked_reclassified` for inbound Blueprint trigger (`B-T29-BLUEPRINT-ENDING-TRIGGER`). |
| 148 | Confidence labels only C/C-h/H | Add p05 labels: `confirmed_call_partial_guard` (T12), `confirmed_dev_path` (G13), `blocked_reclassified` (T29). |
| 159 | T06 H | `C` (p05): `Twice.Player` `OnHasTag @1753` re-grants SelectGlassPlayer_C Level=1; else Skip.Player/wait -> SelectGlassBartender_C. |
| 161 | T08 H | `C` (p05): Twice.Fam loops GA_Fam_SelectGlass_C; `IsSelectedByPlayerAndBartender()` true (or Skip.Player) -> SelectedGlassBoth `K[53]@1722` true, false -> SelectGlassPlayer. |
| 180 | T27 C/h, "no successor observed" | `C` (p05): `CS_Battle_Draw` export 18 `RestartMainGame_1` -> `CmdRestartMainGame 0x144d735c0` -> `RestartMainGame 0x144df5ed0` -> EndGamePhase -> StartGamePhase `0x144df8240`/`0x144dd6b90` -> Start. |
| 182 | T29 H (legacy/reclassified) | `blocked_reclassified` (p05): zero external refs; event-script endings IDs 1..11; inbound Blueprint trigger blocker. |
| 196 | G09 `C (mechanism corrected)` | Add p05 anchors: base `0x144dd6b90` +0x38 OnStartGamePhase, override `0x144df8240`, BP_Drinker_Player @63/@1209, `Level=FinishedOpening?1:0`; no native grant. |
| 200 | G13 H | `C (confirmed_dev_path)` (p05/Q7): OpenLevel @379 only via DevelopmentBuild()-gated InpActEvt_Two @1319, one-shot Temp_bool_IsClosed; normal startup is LoadAsset @216 async preload -> title. |
| 260 | `[*] --> Start: native StartGamePhase (H)` | `[*] --> Start: StartGamePhase -> OnStartGamePhase broadcast -> BP_Drinker_Player grants Start (p05 G09 confirmed)` |
| 266 | `T06 self (H)` | `T06 self: Twice.Player tag re-grant` |
| 268 | `T08 dynamic (H)` | `T08 dynamic: IsSelectedByPlayerAndBartender false / Twice.Fam loop` |
| 270 | `T10 activate (condition H)` | `T10 activate: unconditional 0.2s, K[103]@2961` (subject to mermaid escaping; p05 confirmed) |
| 285-287 | T23 `(H constant)`, T24 `(H branch)`, T25 `(H ordering)` | confirmed: `T23 LP==0 -> GameOver (K[45]@943/K[141]@3784)`; `T24 LP!=0 coinflip false -> SearchMode Start(false,false)`; `T25 LP!=0 coinflip true -> Shuffle/Turn.End/ChoiseSkillItem` |
| 288 | T27 `no successor observed` | `T27 CS_Battle_Draw -> RestartMainGame chain -> StartGamePhase -> Start (p05)` |
| 294-296 | Role hypotheses; T19 listed as H | Mark `T18/T19 confirmed (RandResult>=4 -> player, <4 -> bartender; FixResult.Front forces 6)`; keep only entry-caller role hypothesis with p05 B-Q3-EXTERNAL-CALLERS |
| 327 | `CoinFlip state dynamic result (b16 resolved, Q5 partial)` | `Q5 RESOLVED (p05)`: add K[53] true -> SelectedGlassBoth, false -> SelectGlassPlayer; Twice.Fam loop; Skip.Player path |
| 335-339 | Remaining Q3 unknowns; T27/BustBoth and K[53]/T06 listed open | Rewrite: T27 resume chain recovered; K[53]/T06 resolved; only external entry callers of CoinFlip/CustomDeck/1stCheers/ReduceAlcohol (B-Q3-EXTERNAL-CALLERS) and StartSearchMode command wrapper (B-UFS-STARTSEARCHMODE-COMMAND) remain; keep "must not be invented". |
| 350 | `SYS_05BTN_END_000 ... not present in the probed 8 data assets (Q6)` | `SYS_05BTN_END_000 is present in analysis/gameplay/extracted/text/DA_LocalizeTextData_UI.json (ja タイトル / en "Title Screen"), used by WB_GameOver K[97]; p05 Q6 resolved; WB_GameMenu TitleButton uses SYS_05BTN_MNU_012.` |
| 352 | `full quit-to-title flow untraced (Q6)` | Add p05 Q6: native BCS_GameMenuWidget `0x144e5e450`; TitleButton 0x144e617d0 -> confirm mode 1 -> `0x144cec630` + "From=Menu?" -> `0x142892ed0`; QuitButton 0x144e617b0 -> confirm mode 2 -> quit command via `0x142978a40`; only CS_Menu_Exit direct call site unknown. |
| 356 | b16 summary 37 confirmed / T27 C/h / T29 H | Append p05 count line: 39 confirmed, T12 partial guard, G13 confirmed dev path, T29 blocked_reclassified; Q1,Q2,Q4,Q5,Q6,Q7,Q8 resolved, Q3 partial; `bar_state_machine_recovered.json` sha256 + 46 vectors. |
| 360-367 | Q1-Q8 table | Update: Q1 add p05 native confirmation; Q2 add p05 event-script IDs 1..11 + native anchors; Q3 remove T27 from open, keep B-Q3-EXTERNAL-CALLERS + B-UFS-STARTSEARCHMODE-COMMAND; Q4 add p05 `Start 0x144e200f0` guards; **Q5 -> RESOLVED** (K[53]/Twice.Fam/Skip.Player detail); **Q6 -> RESOLVED** (SYS_05BTN_END_000 + WB_GameMenu native chain; residual CS_Menu_Exit trigger); **Q7 -> RESOLVED** (DevelopmentBuild dev Two-key path, not normal startup); **Q8 -> RESOLVED with blockers** (29 scripts/774 commands; remaining B-UFS-STARTSEARCHMODE-COMMAND, B-HELPER-SYMBOLS). |
| 369-371 | §9 title "mapped to clean-room runtime"; placeholder states statement | Retitle `## 9. Implementation checklist (legacy clean-room mapping; wave-5 status)`; add wave-5 note that clean-room target is superseded by `docs/ps4/real_port_plan.md` and p04/p05/p15 recovered logic/real assets; keep table as historical gap list. |
| 377 | I3 "run clean-room equivalents of CS_*" | `execute recovered event scripts through the real ScriptRunner (p15); no clean-room script equivalents` |
| 380 | I6 lists T06/T08/T29/G13 etc. as open decision points | Update: T06/T08/T10/T19/T23/T24/T25/T27/G09 confirmed (p05), T12 partial guard, G13 dev path, T29 blocked; open = external entry callers + StartSearchMode wrapper + native ending trigger. |
| 385 | I11 "Native ShowEnding UI handler remains to be mapped" | `p05 mapped native ShowEnding 0x144d86610 / HideEnding 0x144d7f010 / AchieveEnding 0x144e051a0; event scripts carry EndingID 1..11; implement real script endings, Blueprint Ending assets are legacy/unreachable.` |
| 386 | I12 "Quit-to-title path pending Q6" | `Q6 resolved (p05): mode 1 TitleButton confirm travels to level with "From=Menu?"; mode 2 QuitButton confirms via quit command; CS_Menu_Exit trigger still unknown.` |
| 389 | I15 "resolve SYS_05BTN_END_000 (Q6)" | `SYS_05BTN_END_000 resolved = ja タイトル / en "Title Screen" (DA_LocalizeTextData_UI, used by WB_GameOver K[97]); WB_GameMenu TitleButton = SYS_05BTN_MNU_012.` |
| 390 | I16 "LP-branch predicate once decoded" | `LP predicate decoded: explicit EqualEqual_IntInt(GetLP,0) at K[45]@943 / K[141]@3784; also assert p05 bar_state_machine_recovered.json vectors (46).` |

### P2 — secondary docs (scope banners + p05 boot correction)

These are owned by b15/b18/g06 (and d08 for core loop); p15 should either apply
the narrow banners or hand them to the integrator. Do not rewrite the historical
evidence.

**`docs/gameplay/boot_state_machine.md`** (274 lines, 34,222 B, SHA-256
`a1198addf6ba4dfc49d96135cc797a5591ffcb11b066803c6fae467e1fab629c`):
- L1 title -> add `(legacy clean-room boot model; see wave-5 scope note)`.
- After L7 add banner:
  ```markdown
  **Wave-5 scope note:** this module is the legacy clean-room host model for
  the b15/b18 boot/startup evidence. The wave-5 faithful port (docs/ps4/real_port_plan.md)
  supersedes clean-room gameplay/UI/renderer and requires real recovered
  assets/video/audio, not synthetic stubs. b15/b18 evidence remains valid;
  p05 (Q7/G13) corrected Boot.umap flow: normal startup executes
  LoadAsset(LV_Sandbox_MainGame) @216 async preload (OnLoaded @1114) then
  boot/language/logo -> WB_Title; OpenLevelBySoftObjectPtr @379 is only a
  DevelopmentBuild()-gated InpActEvt_Two path (@1319, Temp_bool_IsClosed one-shot)
  and is not the normal title path. See analysis/gameplay/bar_state_machine_recovered.json.
  ```
- Mark clean-room/synthetic rows as legacy labels rather than deleting history:
  L3 ("Clean-room implementation"), L17-21 (synthetic adapters; no real asset/video
  decode), L74 ("Ordered clean-room checklist"), L80, L93, L95, L98, L119,
  L120, L123, L222-225 (preflight/timeout clean-room contracts; BootSystemData
  minimal clean-room projection), L244 (trace/hash clean-room diagnostics),
  L254-262 (b18 narrowed rows retain clean-room keep decisions). Minimum patch:
  banner + change L74 to "Ordered clean-room reference checklist" and L244 to
  "legacy trace/hash diagnostics, not original behavior".

**`docs/gameplay/boot_sequence.md`** (401 lines, 28,160 B, SHA-256
`a5b334b3caae083e8c530aa66b9be716effac832b0af6c48ab2ffadfb9ff5fb9`):
- L5-7 "lists what a clean-room PS4 runtime must replicate" -> add banner:
  `**Wave-5 scope:** this is the b15 evidence/hypothesis baseline. The faithful
  PS4 port uses recovered original logic and real assets/media (real MP4/H.264+AAC
  decode, real UMG/layout/textures/fonts, GNM), not a clean-room equivalent;
  where this document says clean-room checklist/placeholder/stub, read it as
  historical task b15 scope only. b18 resolved/narrowed u1..u7; p05 Q7/G13
  confirmed normal Boot.umap preloads LV_Sandbox_MainGame @216 then runs
  boot/language/logo -> title, while OpenLevel @379 is a DevelopmentBuild
  InpActEvt_Two shortcut only.`
- L169-170: replace "hypothesis" with b18/p05 confirmation: Boot.umap is
  TitleMap and hosts notice/logo -> title; normal path ends WB_Title, dev
  Two-key shortcut is not normal flow.
- L246-252 first-run language flow: add "b18 u1/u3 confirmed notice/logo order;
  p05 Q7 confirmed normal flow; remaining hypothesis is only unsupported-PS4-
  language default policy / later-run skip edge cases (b18 u5)".
- L327: "not clean-room runtime inputs" -> "not runtime inputs for the port".
- L331-342 §8 first/subsequent-run hypothesis table: add cross-reference to b18
  narrowing u2/u4/u5 and p05 Q7 (dev shortcut); keep hypothesis labels for
  unresolved later-run branch.
- L344-388 §9 clean-room implementation checklist: add wave-5 note; fix
  placeholder/stub wording:
  - L354 "Optional clean-room splash" -> optional real splash only if evidenced;
    do not present as original if not.
  - L357 "implement/stub MP4 media playback" -> "implement real MP4
    (H.264/AAC) playback of the actual extracted T_PRERENDER_OP_* and
    T_FAM_STANDBY_A_TYPEC_07 assets (no stub)".
  - L375 "transitions to MainGameMap placeholder or gameplay scene" ->
    "transitions to real LV_Sandbox_MainGame via recovered map-entry flow
    (G06-G09; p15)".
  - L381-383 second-run path: add "normal startup still does LoadAsset preload
    @216; OpenLevel @379 is not a normal second-run path (p05 Q7)".
- L397-400 open blockers: annotate resolved b18 items and add p05 Q7; keep real
  remaining blockers (notice text, numeric settings defaults, MP4 backend on
  PS4, save slot keys, later-run skip, window title/-NoEOS, CS_Menu_Exit trigger).

**`docs/architecture/core_loop.md`** (274 lines, 15,509 B, SHA-256
`0f8d0a588f4d5b311113d3c0057c1ffb1c34e60060897cc69285e47470240f87`):
- After L6 add banner:
  ```markdown
  **Wave-5 scope:** the `dg::core` State/StateMachine/EventQueue/GameLoop
  infrastructure remains host-verified infrastructure for the port, but
  `placeholder_states.*` and `HeadlessHost` demo states are legacy clean-room
  scaffolding only. They must not be shipped as the game; wave-5 replaces them
  with recovered p04/p05/p15 logic, real assets, real renderer/audio/video
  (docs/ps4/real_port_plan.md).
  ```
- Label L16/L19/L21-25/L193-230/L252-254 as legacy placeholder test fixture;
  update L220-221 "To swap in real states (b05 state machine research, b15
  boot/startup trace)" -> "swap in wave-5 recovered states (p05 loop, b18 boot,
  p15 controller), not the legacy b05/b15 clean-room reconstructions".
- L240 integration row `b05 / b15 (real states)` -> add `p04/p05/p15 (wave-5
  recovered states); replace placeholder factories; real loop state machine
  from analysis/gameplay/bar_state_machine_recovered.json`.
- L252-254: append "these placeholders must not be treated as game
  implementation in wave 5."

### Source-side observations (owner action; not edited by agent-57)

These are comments/strings inside `src/gameplay/` that still contradict the
post-p04 source model; report-only helper did not touch them:

- `src/gameplay/bar_rules.cpp` `evidence_table()` still says U22/U15/U23 are
  isolated/unresolved at lines 1793-1795 and 1821-1822 (`SKILL-RANK-PARAM`,
  `LEVEL`), even though `unresolved_mechanics()` (18 entries) omits them and
  source lines 3040/3083/3090 implement the p04 resolutions.
- Same table retains legacy labels: line 1784 `clean-room HandBlockState`, line
  1806 `clean-room draw policy`, lines 1823-1829 `LOOP-TRANSITIONS` cites
  `analysis/gameplay/state_machine.json (b05)` / `Confidence::Medium` / hypotheses
  instead of p05 `bar_state_machine_recovered.json`.
- `src/gameplay/bar_runtime.h:109-111` says `Hooks U02..U14 remain optional`
  (it omits U16-U24, although only U02-U10/U12/U14 are hooks) and line 138-141
  says `U01..U24 remain exactly as documented` / `g01` alias. Prefer 11 active +
  4 removed + 18 unresolved wording from `bar_rules.cpp`.
- `src/gameplay/main_game_session.cpp:1-7` still describes the file as
  "clean-room main-game session controller" with b05/g01 evidence; line 2024
  keeps the legacy G09 trace literal (also asserted by
  `tests/gameplay/test_main_game_session_flow.cpp:84` and
  `test_main_game_session_scenario.cpp:137`). These are expected p15 owner WIP
  code changes — flagged only so docs and code move together with golden updates.
- `tests/gameplay/test_scoring.cpp` / `test_search_collection.cpp` reference
  `U01` in the g02 scoring module's own unresolved list; that is a different
  register (g02), not `bar_rules`. Do not edit those when fixing bar docs.

## Changes

- Added only `reports/helpers/p15-agent-57.md` (this file) on branch
  `agent-57/help-p15`.
- No edits to `docs/**`, `src/**`, `tests/**`, `analysis/**`, `TASK.md`,
  `bin/**`, `board/**` or other agents' reports. No original game files,
  media, or secrets added.

## Verification

All commands run from `C:\dgps4-a57\repo` (branch `agent-57/help-p15`,
HEAD `edf747b46cec102fd370f1b6317740291dd8def6`, clean status before report):

```text
git rev-parse HEAD -> edf747b46cec102fd370f1b6317740291dd8def6
git branch --show-current -> agent-57/help-p15
git diff --stat origin/main HEAD -- src/gameplay/main_game_session.cpp
  -> 1 file changed, 1 insertion(+), 7 deletions(-)  (U01 classify_drink host policy removed)

python tools\gameplay\verify_bar_rules_recovered.py --check
  -> up to date bar_rule_vectors.json (119659 bytes, sha256 35c0c9b18b29...)
  -> up to date bar_rules_recovered.json (112216 bytes, sha256 8019f1124a2e...)
  -> PASS: units=24 resolved=6 partial=14 blocked=4 vectors=442 fns=64
     signatures=66 blueprints=38 da_rank_maps=9 bp_sha256=36a7d44326b37f25
python tools\gameplay\bar_state_machine\validate_bar_state_machine.py
  -> bar-state-machine validate: checks=870 failures=0 transitions=42
     vectors=46/46 cites=153 anchors=30 scripts=29 commands=774
python tests\gameplay\test_bar_state_machine.py
  -> Ran 32 tests ... OK
```

Source/doc fact checks (Python reads / `git grep` at `edf747b`):

- `bar_rules.cpp` `unresolved_mechanics()` line 1843: 18 ids =
  `U02,U03,U04,U05,U06,U07,U08,U09,U10,U12,U14,U16,U17,U18,U19,U20,U21,U24`;
  `hook_registry()` line 2070: 15 bindings = 11 `ActiveBlocked`
  (`fam_alcohol_percent_condition`, `resolve_transform`, `fam_activation_halve`,
  `resolve_alcohol_delta`, `evaluate_bust`, `effective_rank_thresholds`,
  `draw_weight`, `fam_rule_weight`, `resolve_base_abv`, `fam_rule_trigger`,
  `sample_drinks`) + 4 `RemovedProven` (`classify_drink`, `divide_round`,
  `clamp_intoxication`, `femme_blessing_triggers`).
- `bar_rules.h:744-810` `struct RuleHooks` has 11 hook fields; no
  `classify_drink`.
- `tests/test_bar_rules.cpp`: 18 `DG_TEST(` macros; `tests/test_bar_runtime.cpp`:
  7 `DG_TEST(` macros.
- `git grep classify_drink` at `edf747b` hits only `docs/gameplay/bar_rules_refactor.md:159,184`,
  `docs/gameplay/bar_runtime.md:74`, `docs/gameplay/session_controller.md:130,244`,
  `src/gameplay/bar_rules.cpp:2097` (RemovedProven binding) and
  `tests/test_bar_rules.cpp:471` (removed-binding assertion); zero hits in
  `main_game_session.cpp` or `RuleHooks`.
- `bar::build_board_glasses` has zero hits in `src/`; `bar::build_turn_glasses`
  is declared at `bar_rules.h:920`, implemented at `bar_rules.cpp:2597`, and
  called by `main_game_session.cpp:722`.
- `bar_rules.cpp:1793-1795,1821-1822` still mention U22/U15/U23 as isolated
  inside `evidence_table()` descriptions (see source-side observations).

Audited file hashes at `edf747b`:

| File | Lines | Bytes | SHA-256 |
| --- | ---: | ---: | --- |
| `docs/gameplay/bar_rules_refactor.md` | 233 | 19,488 | `ff8a346175f888e0c562082ecb13f85ab4a64a124d090965624dba3f6599fd49` |
| `docs/gameplay/bar_runtime.md` | 114 | 6,337 | `49c54985bf892442016a8c0f6fa5f686594590d99fca4d850d86933c21bfcb69` |
| `docs/gameplay/session_controller.md` | 398 | 36,269 | `425e73d5d7cf14c40ca91d1727a7971334351d15d01890d96a37a1ecf8ad48eb` |
| `docs/gameplay/state_machine.md` | 415 | 64,654 | `4628909ac927b3e2c5d7d16e05ea63f9070b274cb72cf47d06bd55b11e33fdd6` |
| `docs/gameplay/boot_state_machine.md` | 274 | 34,222 | `a1198addf6ba4dfc49d96135cc797a5591ffcb11b066803c6fae467e1fab629c` |
| `docs/gameplay/boot_sequence.md` | 401 | 28,160 | `a5b334b3caae083e8c530aa66b9be716effac832b0af6c48ab2ffadfb9ff5fb9` |
| `docs/architecture/core_loop.md` | 274 | 15,509 | `0f8d0a588f4d5b311113d3c0057c1ffb1c34e60060897cc69285e47470240f87` |
| `src/gameplay/bar_rules.h` | 1,165 | 49,898 | `1db44d0ece18489c255d65c9ae8de9bc98b71db95a616dddf01ca587e29916e0` |
| `src/gameplay/bar_rules.cpp` | 3,462 | 149,026 | `9d36512c64f8ea1b0310b7be3ea87bf3c54338a498e7c7cc33e51765ac5ad216` |
| `src/gameplay/bar_runtime.h` | 218 | 10,230 | `db7ea18e875958cdfd1cb656ec0e07a10c23aef79b8f48d0c0fd766df36a0bfa` |
| `src/gameplay/main_game_session.cpp` | — | 139,946 | `e2eb219495e3506572cbc1ce87115b12fa48c9a996a46f1c8bb9fa7ae6c01fca` |
| `analysis/gameplay/bar_rules_recovered.json` | 173 | 112,216 | `8019f1124a2e1c5cb1165f2bad913bdc174a11a91af0f3a8c08d647e3b1beb39` |
| `analysis/gameplay/bar_rule_vectors.json` | — | 119,659 | `35c0c9b18b29d355dc94f8d65fa897aa6f91c22598fd3a09b342ade4995673f8` |
| `analysis/gameplay/bar_state_machine_recovered.json` | — | 328,429 | `1608043810dbb0e3f57109af3b8605732d6ca0bdf855444eea49287619e34649` |
| `analysis/gameplay/state_machine.json` | — | 175,230 | `be911a239736e46a0625cc781c8b04b1b4d9bc99120048d5ad29d838ba86aa37` |

Not run by agent-57: C++ build/test executables (no code was changed; agent-38
independently observed `dg_bar_rules_tests` 19/19, `dg_bar_runtime_tests` 7/7,
`dg_gameplay_session_tests` 28/28, 442/442 vectors). No doc linter is wired for
these markdown files.

## Handoff / Next steps

1. **Owner agent-20**: apply the P0 (`bar_rules_refactor.md`), P1
   (`bar_runtime.md`, `session_controller.md`, `state_machine.md`) patches on
   `agent-20/p15` before delivery. Highest-risk stale facts for a reader are
   `bar_rules_refactor.md` 22/12/3 counts and U01/U15/U22/U23 blocker rows,
   `bar_runtime.md` `classify_drink` contract, and `session_controller.md`
   T06/T08/T10/T19/T23-T25/T27/G09/G13/T29 + Q1-Q8 table.
2. **P2 boot/core docs**: route `boot_state_machine.md` / `boot_sequence.md`
   banners and p05 Q7/G13 correction to the b15/b18/g06 owners or the
   integrator; `core_loop.md` banner to the d08/core owner. p15 need not block
   on them.
3. **Source consistency (owner p15)**: update `bar_rules.cpp` evidence strings
   (U22/U15/U23 stale mentions, clean-room/b05 labels) and `bar_runtime.h`
   comment counts; keep `classify_drink` only as the `RemovedProven` binding.
   When wiring G09, change `main_game_session.cpp:2024` and the two flow/scenario
   test literals/golden together (agent-15 has the full code-gap list).
4. **Remaining blockers to document, not invent**: bar-rule blockers U02, U10,
   U16, U17 (blocked) plus 14 partials; p05 blockers
   `B-Q3-EXTERNAL-CALLERS`, `B-T29-BLUEPRINT-ENDING-TRIGGER`,
   `B-UFS-STARTSEARCHMODE-COMMAND`, `B-HELPER-SYMBOLS`.
5. Suggested delivery: commit this report on `agent-57/help-p15` via
   `python bin\ps4-git.py deliver 57 p15 "p15 helper docs audit: exact stale-doc patch list vs p04/p05"`,
   then `python bin\fleet-board.py validate p15 --agent 57 --helper` and
   `python bin\fleet-board.py helper-done p15 --agent 57 --note "Docs audit complete: exact file:line patch proposals for bar_rules_refactor/bar_runtime/session_controller/state_machine + boot/core banners vs p04/p05"`.
