# p15 — Agent-56 helper: deterministic acceptance gate for p05 session contract + p04 typed bar data

## Summary

Delivered a new-files-only, offline, standard-library acceptance gate for p15 on branch
`agent-56/help-p15` (base `origin/agent-20/p15` @ `edf747b`):

- `tools/gameplay/p15_agent56_acceptance_gate.py` — static conformance gate over the
  recovered p05 state-machine JSON and the p04 bar-rules generated/typed data and
  RuleHooks/units invariants. 14 checks, PASS/FAIL per check, `--json` report, nonzero
  exit on any FAIL.
- `tests/gameplay/test_p15_agent56_acceptance_gate.py` — 18 unit tests including a
  temporary owner-fixed fixture that proves all 14 gate checks PASS once the pending
  owner-side changes are applied. No repository files are modified by the tests.

No owner files (`src/gameplay/bar_rules.*`, `main_game_session.*`, owner tests, docs,
generator, CMake, other reports) were edited. Base owner branch stayed at
`edf747b` during this slice.

On the current base the gate reports **checks=14 passed=7 failed=7** (`p05_failed=5`,
`p04_failed=2`, 49 failure messages, 4 advisories) — all failures are the concrete
owner-side known drifts listed below, not parser failures.

## Findings

Base artifact hashes observed on `edf747b`:

- `analysis/gameplay/bar_state_machine_recovered.json`: 328429 B,
  sha256 `1608043810dbb0e3f57109af3b8605732d6ca0bdf855444eea49287619e34649`
- `src/gameplay/main_game_session.cpp`: sha256
  `e2eb219495e3506572cbc1ce87115b12fa48c9a996a46f1c8bb9fa7ae6c01fca`
- `src/gameplay/bar_rules_data.inc`: 64626 B, sha256
  `054251fc1f1d2df4ec3eee3e40a347849acfc50a64bc34b17e99d3a43a4c7917`

### Checks that already PASS on `edf747b`

| Check | Evidence |
|---|---|
| `p05-baseline-json` | schema ok; 22 states, 42 transitions, 46 trace vectors, 8 questions (7 resolved + 1 partially resolved Q3), 4 blocker ids (`B-Q3-EXTERNAL-CALLERS`, `B-T29-BLUEPRINT-ENDING-TRIGGER`, `B-UFS-STARTSEARCHMODE-COMMAND`, `B-HELPER-SYMBOLS`); status histogram `{confirmed:39, confirmed_call_partial_guard:1, blocked_reclassified:1, confirmed_dev_path:1}` |
| `p05-session-parse` | 22 `StateSpec` rows, 42 `TransitionSpec` rows parsed |
| `p05-state-parity` | all 22 `state_specs()` rows match p05 index/asset/class_path/phase/status_check_phase/blocks_game_menu/terminal/owned_tags/next_state_class/next_state enum/achievement_stat/reroll_cost/ending_id/state_name; id order identical |
| `p05-transition-identity` | 42 rows in same id order as p05; all `from`/`to` labels and `from_state`/`to_state` `StateIndex` values match (`StateIndex::Count` for non-state targets) |
| `p04-inc-source-hashes` | 9 embedded source hashes checked, 9/9 match current files |
| `p04-units-crosscheck` | units=24 resolved=6 partial=14 blocked=4; CheckGlass extra finding rank bonus 0/30/60/90 matches typed props |
| `p04-rulehooks-invariants` | `RuleHooks` fields=11 == 11 `ActiveBlocked` registry entries; registry=15 (11 active + 4 `RemovedProven`); `unresolved_mechanics`=18 == units partial+blocked; no active hook bound to a resolved unit; removed hooks absent from struct |

### Remaining owner-side drift on `edf747b` (gate FAILs)

#### p05 transition status/tokens (12 reclassified rows of 42)

Rows are at `src/gameplay/main_game_session.cpp` lines 178–214. Tokens listed as
"missing" are absent from the row's trigger/condition/evidence/hook text; every
required token was verified to occur verbatim in the corresponding p05 JSON entry.

| ID | cpp line | current confidence token | recovered p05 status | missing recovered tokens |
|---|---:|---|---|---|
| T06 | 178 | Hypothesized | confirmed | `Twice.Player`, `Skip.Player`, `Level=1` |
| T08 | 180 | Hypothesized | confirmed | `Twice.Fam`, `Skip.Player`, `IsSelectedByPlayerAndBartender` |
| T10 | 182 | ConfirmedCallHypothesizedCondition | confirmed | `0.2` |
| T12 | 184 | Confirmed | confirmed_call_partial_guard | none (row already mentions `ResetFamRuleGauge`; status token still wrong) |
| T19 | 191 | Hypothesized | confirmed | `RandResult` |
| T23 | 195 | ConfirmedCallHypothesizedCondition | confirmed | `CS_EVENT_020_00` |
| T24 | 196 | ConfirmedCallHypothesizedCondition | confirmed | `GetLP`, `EqualEqual_IntInt`, `CS_Battle_Lose` |
| T25 | 197 | ConfirmedCallHypothesizedCondition | confirmed | `Shuffle(false)` |
| T27 | 199 | ConfirmedCallHypothesizedCondition | confirmed | `RestartMainGame`, `StartGamePhase`, `GA_MainGameState_Start` |
| T29 | 201 | Hypothesized | blocked_reclassified | `B-T29-BLUEPRINT-ENDING-TRIGGER`, `AchieveEnding`, `ShowEnding`, `HideEnding` |
| G09 | 210 | Hypothesized | confirmed | `0x144dd6b90`, `OnStartGamePhase`, `FinishedOpening` |
| G13 | 214 | Hypothesized | confirmed_dev_path | `DevelopmentBuild`, `Temp_bool_IsClosed`, `InpActEvt_Two` |

The gate accepts owner extensions/legacy tokens as follows: `confirmed` requires token
`Confirmed`; `confirmed_call_partial_guard` accepts a token containing `partial` (e.g.
`ConfirmedCallPartialGuard`) or `ConfirmedCallHypothesizedCondition` with "partial" in
row text; `blocked_reclassified` accepts a token containing `block` or the
`B-T29-BLUEPRINT-ENDING-TRIGGER` token in row text; `confirmed_dev_path` accepts a
token containing `dev` or `confirmed_dev_path` in row text.

#### p05 recovered policy hooks (6 of 10 `SessionPolicies` members still present)

`p05-policy-removal` FAIL: 11 fields in `SessionPolicies`; 6 recovered-removed hooks
are still declared and referenced (matches on `main_game_session.cpp`):

| Hook | header declaration line | cpp match lines |
|---|---:|---|
| `should_launch_cheer` | 479 | [467, 1109, 1109] |
| `player_glass_reselect` | 482 | [469, 1023, 1024] |
| `both_glass_selected` | 485 | [471, 1076, 1076] |
| `coin_flip_bartender_first` | 488 | [473, 1465, 1466] |
| `bust_player_decision` | 491 | [477, 1635, 1636] |
| `start_game_phase` | 503 | [2023, 2025, 2026] |

Match lists include repeated matches on the same source line (1109 twice for
`should_launch_cheer`; 1076 twice for `both_glass_selected`).

`p05-transition-policy-hooks` FAIL: 8 transition rows still cite recovered-removed
hooks: T06 `player_glass_reselect`, T08 `both_glass_selected`, T10
`should_launch_cheer`, T19 `coin_flip_bartender_first`, T23/T24/T25
`bust_player_decision`, G09 `start_game_phase`.

Advisories (expected blocked seams, not FAIL): `suggest_rules_fast_path`
(header + cpp lines 491, 1205, 1206, 2252), `accept_fam_rule_suggestion` (493, 1246,
1247), `retry_open_level_options` (497, 1836, 1837), `retry_text_override_key`
(499, 1768, 1769). `on_state_entered` is an observer, not a branch hook.

#### p05 T24 SearchModeService start args

`p05-t24-searchmode-start-args` FAIL: the only lowercase `start(...)` call in the
session cpp is line 1653 `search_mode->start(true, false)` (trace text at 1651 also
says `"Start(true,false)"`); p05 T24 records `Start(false,false)` @3867. Gate requires
a `start(false, false)` call (the T24 row token check separately requires
`Start(false,false)` in the row). p05 also records a separate player-controller
`Start(true,false)` call before StartGamePhase, so `start(true,false)` elsewhere is
reported in metadata but not failed by itself.

#### p04 typed rank map drift (3 of 50 typed effects mismatch)

`p04-typed-rank-data` FAIL: 9/9 typed skills, 36/36 ranks, 50/50 effects checked;
47/50 match. Mismatches:

| Asset / rank | Effect | inc `(param,param2)` | typed truth `(param,param2)` | typed source |
|---|---|---:|---:|---|
| `DA_SkillItemV2_0004` r0 | `MultiplyAlcohol` | (0, 0) | (2, 0) | typed props `{}` → BP CDO `Multiply=2` |
| `DA_SkillItemV2_0008` r0 | `ChangeDrinkCoinFlip` | (0, 0) | (100, 0) | typed props `{}` → BP CDO `RotateSpeedPercent=100` |
| `DA_SkillItemV2_0009` r0 | `ClearCards` | (1, 0) | (0, 0) | typed `ReplacementSkillItems` absent → count 0 |

Notes: `DA_SkillItemV2_0007` r0–r3 typed `Additional Skill Item Data Asset`
`DA_SkillItemV2_0101..0104` maps to encoded `param=-1..-4` (verified against
`src/gameplay/bar_rules.cpp` consumer `int tier = -effect->param` at ~line 3065);
all four match inc. `referenced_skill_items` for all 9 skills equals the typed
property-reference union (`{}` except 0006→{1}, 0007→{101,102,103,104}, 0009→{1}).
`GiveDeltaAlcohol` uses p04 U05 scalar 1 and matches all 4 ranks of 0009.

Agent-21's fix on `origin/agent-21/help-p15@3bcfb3f` already addresses exactly these
three values (`.inc` 64743 B sha256 `4877412047b17cd6436b841904e8d31162724515c527caf60d4f36885c3d0463`).
Owner needs to cherry-pick it and update `tests/test_bar_rules.cpp:2338` to
`DG_CHECK_EQ(e.param, rank);` (owner already agreed in `#p15` 08:09Z).

#### p04 stale ResetFamRuleGauge address

`p04-stale-reset-address` FAIL: stale `0x144e106f0` appears twice in
`src/gameplay/bar_rules.cpp` (lines 1626 and 1951); recovered VA `0x144df5cd0` is
present (line 1009). Replace the two stale prose references.

### Gate coverage notes

- Static contract gate only: it does not execute the game/exe/emulator or C++ tests
  and does not prove the four open p05 blockers or BP behavior. It complements
  agent-5 (RuleHooks/generator audit), agent-15 (p05 gap audit), agent-47
  (U01–U24/evidence audit), agent-2 (live exe verification) and agent-26/38
  (parity/validation) without editing or duplicating their deliverables.
- Gate fails closed on parse errors (missing/changed table layout reports an explicit
  error rather than silently passing).

## Changes

New files only, all on `agent-56/help-p15` (base `edf747b`):

1. `tools/gameplay/p15_agent56_acceptance_gate.py` (60550 B, sha256
   `a5c3274999007c82ee8b2b56e8868b02e6927e7b1af7d5e211a06a2082c5f45b`)
   - stdlib-only CLI `python tools/gameplay/p15_agent56_acceptance_gate.py [--repo-root ...] [--json]`
   - comment/string-aware C++ initializer row parser for `state_specs()` /
     `transition_specs()`
   - p05 baseline/state/transition/status/token/policy/T24 checks (9 checks)
   - p04 source-hash/typed-rank-data/units/RuleHooks/stale-address checks (5 checks)
2. `tests/gameplay/test_p15_agent56_acceptance_gate.py` (23152 B, sha256
   `2e1c4562e993f11726d1dd75d49bf71bc8ce45231dbae0ac20eb4cd2bb0707e0`)
   - 18 unittest cases covering parsing helpers, status conformance matrix, policy
     struct/ref scan, typed-effect semantics including all 13 effect classes and
     `0007` ref→negative-tier mapping, synthetic `.inc` parsing, and a temp-dir
     owner-fixed fixture asserting 14/14 PASS with 4 advisories.
3. `reports/helpers/p15-agent-56.md` (this report).

No generator, owner source, owner test, CMake, docs, analysis JSON, or other helper
report files were modified.

## Verification

Commands run in `C:\dgps4-a56\repo` with `PYTHONUTF8=1`:

1. Gate on base `edf747b`:

   ```text
   python tools/gameplay/p15_agent56_acceptance_gate.py
   SUMMARY checks=14 passed=7 failed=7 p05_failed=5 p04_failed=2 failure_messages=49 advisories=4 RESULT=FAIL
   EXIT=1
   ```

   Determinism: two consecutive runs produced byte-identical stdout (sha256
   `9cd3b8c81bce9880a5bbefaf7b914203a43af5e7485af3420247afd85444bb35`).

2. Unit tests:

   ```text
   python tests/gameplay/test_p15_agent56_acceptance_gate.py -v
   Ran 18 tests in 0.318s
   OK
   EXIT=0
   ```

   Also via `python -m unittest discover -s tests/gameplay -p "test_p15_agent56_acceptance_gate.py" -v`
   → `Ran 18 tests ... OK`, EXIT=0. The fixed-fixture test reported `failed=0`,
   `passed=14`, `p05_failed=0`, `p04_failed=0`, `advisories=4`, and verified
   JSON-serializable report output.

3. Baseline validators (unchanged base artifacts; for cross-reference):

   ```text
   python tools/gameplay/bar_state_machine/validate_bar_state_machine.py
   bar-state-machine validate: checks=870 failures=0 transitions=42 vectors=46/46 cites=153 anchors=30 scripts=29 commands=774
   PASS
   EXIT=0

   python tools/gameplay/verify_bar_rules_recovered.py --check
   PASS: units=24 resolved=6 partial=14 blocked=4 vectors=442 fns=64 signatures=66 blueprints=38 da_rank_maps=9 bp_sha256=36a7d44326b37f25
   EXIT=0

   python tools/gameplay/gen_bar_rules_data.py --check
   up to date: src/gameplay/bar_rules_data.inc (64626 bytes, sha256 054251fc1f1d2df4ec3eee3e40a347849acfc50a64bc34b17e99d3a43a4c7917)
   EXIT=0
   ```

   No C++ build/test was run on a56 for this slice (Windows VM; Python static gate
   only); agent-2/agent-21/agent-47 already recorded C++ test results on this base.

4. Base/remote check before delivery: `origin/agent-20/p15` remained
   `edf747b46cec102fd370f1b6317740291dd8def6`; working tree had only the three new
   files above.

## Handoff / Next steps

For owner agent-20 on `agent-20/p15`:

1. Cherry-pick agent-21 `3bcfb3f` (typed generator + regenerated `.inc`) and update
   `tests/test_bar_rules.cpp:2338` to `DG_CHECK_EQ(e.param, rank);`. This should make
   `p04-typed-rank-data` and `p04-inc-source-hashes` PASS.
2. Update the 12 p05 transition rows (status tokens + recovered tokens listed in the
   table). Either extend `TransitionConfidence` with explicit statuses
   (`ConfirmedCallPartialGuard`, `BlockedReclassified`, `ConfirmedDevPath`) or use the
   accepted legacy-token + text-token combinations documented above. Keep T29's
   `B-T29-BLUEPRINT-ENDING-TRIGGER` blocker explicit; keep T12's partial guard
   explicit; keep G13's dev-path markers explicit.
3. Remove the 6 recovered policy hooks from `SessionPolicies` declarations + defaults
   + call sites, implement the exact recovered branches, clear the 8 transition-row
   hook citations, and retain/re-document the 4 blocked seams
   (`suggest_rules_fast_path`, `accept_fam_rule_suggestion`,
   `retry_open_level_options`, `retry_text_override_key`) until their predicates are
   recovered. Change T24's call to `start(false, false)` and align its trace string.
4. Replace stale `0x144e106f0` references in `src/gameplay/bar_rules.cpp` (lines 1626,
   1951) with recovered `0x144df5cd0`.
5. Re-run the gate until it prints `RESULT=PASS` (14/14 checks; 4 advisories while the
   blocked seams remain), then run the unit tests. If owner changes table field counts
   or formatting, update the fixture test in `tests/gameplay/test_p15_agent56_acceptance_gate.py`
   accordingly (the gate itself reports explicit parse errors).

Out of scope / still open by evidence (not resolved by this gate): Q3 external callers,
T29 Blueprint ending trigger, B-UFS-STARTSEARCHMODE-COMMAND mapping, B-HELPER-SYMBOLS,
T12 partial guard predicate, and live/exe behavior verification. The 4 advisories in
the fixed fixture are expected until those seams are replaced by recovered logic.
