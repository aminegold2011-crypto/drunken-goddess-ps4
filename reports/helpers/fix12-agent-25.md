# fix12-agent-25 — P03-C overkill wiring + stale r15/p20 trace, golden and audit pin refresh

## Summary

Helper slice for board task `fix12` (owner agent-31), branch
`agent-25/help-fix12`, based on `origin/agent-2/p95` @ `a520f1f1`.

Delivered in this slice:

1. **P03-C overkill wiring** — `CheerState` now evaluates the recovered p07 U08/U10
   overkill predicate/alcohol score and stores `ctx.overkill_excess` and
   `ctx.battle_alcohol_score` before the next victory-coin calculation, emits one
   `overkill` trace row per Cheer, and notifies an optional
   `SessionPolicies::on_overkill_evaluated` observer. `RuntimeEngine` forwards
   that evaluation through the new `RuntimeGameplayService::apply_battle_overkill`
   into `RuntimeState.battle.fam_overkill`, so
   `BCS_ChobiCondition_FamOverkill` reflects real round state.
2. **Stale r15/p20 trace, golden, audit, evidence, test and doc pins refreshed**
   for the resulting trace (566 session entries / `1f78bbcd77032a08` / 739
   playthrough records / `0ff5ad29…`), including the turn-4 BustBartender
   reward now computed from real round state (`base=800 coins=1600`,
   `add_coin amount=1600 coin=0->1600`).
3. **p16 literal test updated** to the current 7 `src/gameplay/*_data.inc`
   inputs (7th: `search_collection_data.inc` from the p95 merge).

Host evidence only: **PS4 hardware / live-original capture remains BLOCKED
(no console or original-runtime capture evidence on this host)**. No original
game binaries/media were executed or committed.

## Findings

### Recovered original basis (from committed p07/p13/p86 evidence in the repo)

- Original shipping exe: `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
  sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
  151,393,064 B, image base `0x140000000`. Note: `C:\dgps4-cache` is not
  provisioned on this agent-25 RDP, so the exe could not be re-hashed or probed
  locally in this session; all original facts below come from the already
  committed recovered evidence (`docs/gameplay/scoring_recovered.md`, p07/p13
  tools, `analysis/gameplay/*`), not from new local exe analysis.
- `BCS_ChobiCondition_FamOverkill` `0x144d91550`; `IsFamOverkill` `0x144df26b0`;
  `GetExcessAlcohol` `0x144daa4d0`; `CalcVictoryCoinReward` `0x144ded2b0`
  (tail-jumps `ApplyCoinGainedMultiplier` `0x144deb5f0`).
- Overkill margin rule `+0xec` CDO 10; overkill coin per alcohol `+0xf0` CDO 5;
  `overkill = excess(fam) >= margin && playerStatus.byte_0x120 == 0` (hook
  override via `scoring_hooks.overkill_predicate`); `excess = max(0, alcohol - alcohol_max)`.
- `base = 2*(player_intoxication + fam_intoxication) + 5*excess` when
  `excess >= 10`; fam rule 1 `MultiplyCostCoin` ×2, rule 2 ×3.
- Turn-4 r15 state: player 2/14, Fam 118/6 => excess 112 >= 10, alcohol score
  120, rule 1 ×2 => `base=800`, `coins=1600`.
- `CS_Battle_Win` exec `[26,53,54,60]` = AddCoinBattleWin, HideCoinUI,
  HideOverkillBonus, ShowLevelUp. `CS_Battle_Draw` exec `[26,30]` =
  AddCoinBattleWin, HideCoinUI — **still unwired in `BustBothState`** (owner
  scope, see Handoff).

### P03-C wiring gaps before this slice (confirmed on `a520f1f1`)

- `ctx.overkill_excess` was never assigned in `src/`; `battle_alcohol_score`
  stayed 0, so `BustBartenderState`'s `evaluate_victory_coin_reward` saw a
  zero-context round and emitted `victory_coin base=0 coins=0` and
  `add_coin amount=0 coin=0->0`.
- `apply_fam_overkill` had no production caller; `event_router.cpp` only reset
  `state.battle.fam_overkill = false` on `apply_battle_start_bonus`, so
  `BCS_ChobiCondition_FamOverkill` was permanently false.
- `run_full_round_scenario` returned a default-constructed policies object and
  could not receive observers from `RuntimeEngine::launch_gameplay`.

### Stale pin state before this slice

- Committed `analysis/parity/p20_full_playthrough.trace.jsonl`: pre-p87 732
  records, 99,102 B, sha `8b579471…`, session 559 / `f142f4eacaa64e57`, save
  profile 5,752 B / `7a3a1ba2…`.
- Fresh unmodified candidate (`a520f1f1`): 733 records, 99,258 B, sha
  `47417b66…`, session 560 / `be9a6e1aeb039f74`, save 4,623 B / `7d65aa32…`.
- After P03-C wiring: **739 records, 100,266 B, sha
  `0ff5ad29e6a076cf0af2af58d5127212759e2e730096dfe4d688002e4657d05b`,
  session 566 / `1f78bbcd77032a08`**, save 4,623 B / `7d65aa32…` (+6 overkill
  records over the fresh pre-fix 733; the extra state/fix12 rows beyond the
  stale pre-p87 732 account for the remaining +1 from the p95/p87 merges).
- `src/playthrough/playthrough.cpp` formatted a literal `" (559-entry reference
  trace hash "` while hashing dynamically.
- `tools/parity/p20_agent21_reference_flow/run_reference_flow.py` was also
  stale in two further ways found during regeneration: its driver link line
  missed the merged p16 libs `libdg_search_native_placement.a` +
  `libdg_search_p16_agent39.a` (undefined `apply_recovered_catalog_defaults` /
  `place_catalog_souls`), and its search expectations still assumed 12 soul
  assignments instead of the p16 recovered 4 souls + 8 rabbits. The test's
  save-slot pin still assumed the old 4,250 B DGRS payload instead of the p73
  GVAS 3,464 B slot.

## Changes

Production (all within P03-C / test-hygiene scope; no edits to
`BustBartenderState`/`BustBothState`/`BustPlayerState`/`GameOverState`/
`MemoryScriptRunner` coin/growth lines):

- `src/gameplay/main_game_session.h`: `SessionPolicies::on_overkill_evaluated`;
  `run_full_round_scenario(seed, SessionPolicies policies = {})`.
- `src/gameplay/main_game_session.cpp`:
  - `CheerState::on_enter` (after drink delta/trace, before `fam_rule_gauge`):
    `scoring::evaluate_overkill(ctx.fam_intoxication, ctx.fam_alcohol_max,
    ctx.scoring_hooks)`; `ctx.overkill_excess = overkill.overkill ? excess : 0`;
    `ctx.battle_alcohol_score = player_intoxication + fam_intoxication`;
    trace record action `overkill` state `Cheer` detail
    `player=<i>/<m> fam=<i>/<m> excess=<e> margin=<m> overkill=<b> alcohol_score=<s>`;
    invoke `policies.on_overkill_evaluated(ctx)` when set.
  - `run_full_round_scenario` stores `deps.policies = std::move(policies)` before
    its own `suggest_rules_fast_path` policy; comment updated.
- `src/event_runtime/include/dg/event_runtime/event_router.hpp` /
  `src/event_runtime/src/event_router.cpp`:
  `RuntimeGameplayService::apply_battle_overkill(fam_intoxication, fam_alcohol_max, hooks)`
  delegates to `apply_fam_overkill(state_, …)`; does not append `applied_`/`events_`.
- `src/ps4_app/runtime_engine.h/.cpp`: new status fields
  `gameplay_overkill_evaluations`, `gameplay_overkill_true_count`,
  `gameplay_fam_overkill`; `Impl::runtime_gameplay` stored from
  `bind_runtime_services`, cleared in `teardown_modules()` before
  `event_router.reset()`; `launch_gameplay` builds policies forwarding each
  Cheer evaluation to `apply_battle_overkill`, increments counters, updates
  `status.gameplay_fam_overkill`, and calls `run_full_round_scenario(20261229,
  std::move(session_policies))`.
- `src/playthrough/playthrough.cpp`: header evidence uses
  `std::to_string(round.trace.size())` instead of the literal `559-entry`.

Generated artifacts regenerated (deterministic, two fresh runs):

- `analysis/gameplay/r15_full_round_trace.txt`: 566 entries, 32 ticks, hash
  `1f78bbcd77032a08`, 570 lines, 33,880 B LF, sha256
  `80425901baf9d7d1a3c1101ea9cd3b9aaccd568d87b3302fd9ca4e6a5fa15109`; seed
  12345: 566 entries / `5f1362b3cb90180d` / 33,612 B / sha256
  `046e69218b49e6b965f247bcc20a34d85120f9f19113c1406b2113a4aac21302`.
  New trace rows include
  `82|5|overkill|Cheer|player=1/14 fam=1/6 excess=0 margin=10 overkill=false alcohol_score=2`,
  `350|20|overkill|Cheer|player=2/14 fam=118/6 excess=112 margin=10 overkill=true alcohol_score=120`,
  `364|20|victory_coin|BustBartender|base=800 coins=1600 resolved=true unresolved=`,
  `365|20|add_coin|BustBartender|amount=1600 coin=0->1600`.
- `analysis/parity/p20_full_playthrough.trace.jsonl`: 739 records (header + 737
  body + summary; counts audio 14 / event 564 / header 1 / input 39 / save 8 /
  score 4 / state 74 / summary 1 / ui 32 / video 2), 100,266 B, sha256
  `0ff5ad29e6a076cf0af2af58d5127212759e2e730096dfe4d688002e4657d05b`;
  summary `session_entries=566`, `session_trace_hash=1f78bbcd77032a08`,
  `save_profile_bytes=4623`, `save_profile_sha256=7d65aa32…`.
- `analysis/parity/p20_trace_golden.json`: 2,596 B, sha256
  `a3b3cb8e1cfdb5d8393e483ce84915a2d0b700f8a2d62e4b0a14388ea0533c2a`.
- Regenerated evidence JSONs: `analysis/parity/p20_agent35_acceptance_audit.json`,
  `p20_agent9_host_integration.json`, `p20_agent21_reference_flow_evidence.json`
  (786 records, 138,618 B, sha256 `fec307c7d19c8ca40c183ef9064547d0ac907d1981dc1fae1248bd2557a5b0e4`,
  63/63 oracle checks), `p20_agent31_full_run_acceptance.json` (PASS, 2 runs
  identical, 739/100,266/`0ff5ad29…`), and a `fix12_p03c_refresh` block appended
  to `p20_agent47_p86_scoring_flow_evidence.json` (historical pre-p86 sections
  kept verbatim; status annotated).

Tool/test/doc refreshes:

- `tools/parity/p20_agent47_scoring_flow_audit.py`: pins 566 /
  `1f78bbcd77032a08` / seed12345 566 / `5f1362b3cb90180d`;
  `VICTORY_COIN={"base":800,"coins":1600,...}`;
  `ADD_COIN={"amount":1600,"coin_before":0,"coin_after":1600}`; docstring/help
  updated; `score.coins.no_positive_reward` replaced by
  `score.coins.no_mismatched_reward` expecting `ADD_COIN["amount"]`.
- `tests/parity/test_p20_agent47_scoring_flow_audit.py`: synthetic fixture
  updated to 566 / `1f78bbcd77032a08` / `base=800 coins=1600` / `amount=1600
  coin=0->1600` / score coins 1600.
- `tools/parity/p20_agent21_reference_flow/run_reference_flow.py`: bar_round
  pins 566 / `1f78bbcd77032a08` / step events 566; `DRIVER_LIBS` adds the p16
  search placement libs; search expectations 12→4 souls (8 rabbits unchanged).
- `tests/parity/test_p20_agent21_reference_flow.py`: bar_round fixture
  566/`1f78bbcd77032a08`/566 steps; save slot 3,464 B (p73 GVAS), ticks +595/+597.
- `tools/qa/p20_agent35_acceptance_audit.py`: `p86_scoring_audit` docstring,
  `expected_post_p86.victory_coin` and the failure-gap text updated to
  `base=800 coins=1600` with the fix12 P03-C basis.
- `tests/gameplay/test_main_game_session_scenario.cpp`: pins 566 /
  `1f78bbcd77032a08` / seed 12345 566 / `5f1362b3cb90180d` / `victory_coin
  base=800 coins=1600` / `add_coin amount=1600 coin=0->1600` + overkill rows.
- `tests/gameplay/test_main_game_session_results.cpp`: new
  `fix12_cheer_overkill_wiring_states_hooks_and_observer` covering a safe
  round (fam 1/6, score 2, no overkill), hook predicate false (fam 100/6,
  excess 103, score 110, base 220 → coins 220), hook predicate true (fam 11/6,
  excess 5 < margin, overkill=true/excess 5 but coin base remains 24), and the
  observer receiving `overkill_excess=112`, `alcohol_score=120` with the trace
  row visible.
- `tests/event_runtime/test_event_router.cpp`: new
  `event_router.runtime_gameplay_apply_battle_overkill` (60/50 true, 59/50
  false, hook suppress/accept, `apply_battle_start_bonus` resets false and
  keeps `applied().size()==1`).
- `tests/ps4_app/test_runtime_engine.cpp`: telemetry assertions
  `gameplay_overkill_evaluations=6`, `gameplay_overkill_true_count=1`,
  `gameplay_fam_overkill=false` after `runFullFlow`.
- `tests/ps4_app/test_runtime_real_flow.cpp`: round hash 16 chars / 566 entries
  / `1f78bbcd77032a08`; real-flow telemetry.
- `tests/gameplay/test_p16_agent52_generated_data_literals.py`: 7
  `src/gameplay/*_data.inc` files (adds `search_collection_data.inc`), `files=7`,
  `>=7`, `PASS files=7`.
- `tests/playthrough/CMakeLists.txt`: cli regex `records=739 body_records=737`.
- `docs/parity_playthrough.md` and `docs/gameplay/session_controller.md` updated
  to the current trace/golden hashes, sizes, counts, save digests, audio/event
  composition and test counts.
- Evidence bundle: `reports/evidence/fix12/agent25/` (`p03c_wiring_evidence.json`,
  `p20_refresh_evidence.json`, `p20_agent47_audit_fresh.json`,
  `p20_fresh1_summary.json`, `p20_fresh2_summary.json`, `verification.log`).

Other agents' historical reports (`reports/tasks/p86.md`, `p20.md`, `r15.md`,
`p15.md`, `reports/helpers/p20-agent-47.md`, `p20-agent-21.md`, `p95-agent-1.md`,
`p91-agent-15.md`) were deliberately **not edited** (AGENTS.md rule 6); their
547/559/560-era hashes are historical only. Current pins live in `docs/`,
`tools/`, `tests/` and `analysis/parity/`.

## Verification

Build: `cmake --build work\build_fix12_a25` (Ninja Release, MinGW g++ 14.2.0,
`-DDG_BUILD_TESTS=ON`) — clean.

Full host suite: `ctest --test-dir work\build_fix12_a25 -j 8 --output-on-failure`
→ **198/198 tests passed, 0 failed** (22.50 s).

Targeted binaries (exact last lines):

- `dg_gameplay_session_tests.exe` → `Summary: 30/30 tests passed, 0 failed checks`
  (exit 0), last test `r15_trace_format_and_hash` OK.
- `dg_event_runtime_tests.exe` → `92 test(s) run, 0 failed` (exit 0).
- `dg_ps4_runtime_engine_tests.exe` → `dg_ps4_runtime_engine_tests: PASS` (exit 0).
- `dg_ps4_runtime_real_flow_tests.exe` → `real-flow ... round_hash=1f78bbcd77032a08
  ... telemetry_coverage=9/9`, `all checks passed` (exit 0).
- `dg_playthrough_tests.exe` → `2 test(s) run, 0 failed` (exit 0).

Playthrough runs (fresh reset save dirs, two runs):

```
work\build_fix12_a25\bin\dg_playthrough.exe --repo-root . --out ..\a25_p20_fresh1 --trace ..\a25_p20_fresh1\trace.jsonl --summary ..\a25_p20_fresh1\summary.json
ok=1 records=739 body_records=737 final_tick=2674 final_screen=load sha256=0ff5ad29e6a076cf0af2af58d5127212759e2e730096dfe4d688002e4657d05b
```

Run 2 produced the identical sha256 `0ff5ad29…` / 739 records / 100,266 B.

Trace tooling:

- `python -X utf8 tools\parity\p20_trace_tool.py validate --trace analysis\parity\p20_full_playthrough.trace.jsonl`
  → `PASS ... sha256=0ff5ad29... bytes=100266 records=739 source=port scenario=p20.full_playthrough covered=boot,title,menu,bar_round,search,result,pause,settings,save,load`.
- `p20_trace_tool.py check-golden` → `PASS golden=p20.full_playthrough trace_sha256=0ff5ad29... bytes=100266 records=739`.
- `p20_trace_tool.py determinism --trace fresh1 --trace fresh2` → `PASS determinism runs=2 identical=true sha256=0ff5ad29... bytes=100266 records=739`.

Audits:

- `python -X utf8 tools\parity\p20_agent47_scoring_flow_audit.py --trace analysis\parity\p20_full_playthrough.trace.jsonl`
  → `checks passed: 79/79`, `RESULT: PASS (p86 scoring/result transitions conform)`, exit 0.
- `python -X utf8 tools\qa\p20_agent35_acceptance_audit.py --repo-root . --binary ..\build_fix12_a25\bin\dg_playthrough.exe --out analysis\parity\p20_agent35_acceptance_audit.json`
  → exit 0; all deliverables/recovered/run/trace/P86 checks PASS
  (`victory_coin=['base=800 coins=1600 resolved=true unresolved=']`,
  `reference_trace_sha=trace_sha=golden_sha=0ff5ad29…`, `run.deterministic
  same=True`); remaining entries are the pre-existing documented project gaps
  (EventScript VM not linked, post-title inputs, hand-composed stage ticks,
  growth result inputs, p73 host save payload, audio cue scope, original golden
  gate, docs honesty keywords) — not new failures.
- `python -X utf8 tools\parity\p20_agent9_host_integration_check.py --repo . --playthrough-exe ..\build_fix12_a25\bin\dg_playthrough.exe --boot-harness-exe ..\build_fix12_a25\bin\dg_boot_harness_cli.exe --work-dir ..\a25_agent9_work --out analysis\parity\p20_agent9_host_integration.json --build-dir ..\build_fix12_a25`
  → `PASS checks=10 failed=[] skipped=[] gaps=[] trace_sha256=0ff5ad29… records=739`, exit 0.
- `python -X utf8 tools\parity\p20_agent21_reference_flow\run_reference_flow.py --repo-root . --build-dir ../build_fix12_a25 --work-dir ../a25_ref_work --output ../a25_ref_trace.jsonl --evidence analysis\parity\p20_agent21_reference_flow_evidence.json --cxx C:/mingw64/bin/g++.exe`
  → `reference_flow scenario=p20_agent21_full_playthrough records=786 bytes=138618 sha256=fec307c7… runs=2 deterministic=true checks=63 passed`, exit 0.
- `python -X utf8 tools\parity\p20_agent31_acceptance.py run --runner-cmd '["C:/dgps4-a25/work/build_fix12_a25/bin/dg_playthrough.exe","--repo-root","{repo}","--out","{out}","--trace","{out}/trace.jsonl","--summary","{out}/summary.json"]' --runs 2 --out analysis\parity\p20_agent31_full_run_acceptance.json`
  → `PASS (p20 acceptance run, 2 runs)`; checks `runs_completed`, `determinism`,
  `acceptance_all_runs` all ok; trace 739 / 100,266 / `0ff5ad29…`.

Python unit tests (all exit 0):

- `python -X utf8 -m unittest tests/gameplay/test_p16_agent52_generated_data_literals.py` → `Ran 20 tests ... OK`
- `python -X utf8 -m unittest tests.parity.test_p20_agent47_scoring_flow_audit` → `Ran 9 tests ... OK`
- `python -X utf8 -m unittest tests.parity.test_p20_agent21_reference_flow` (with `DG_P20_21_BUILD_DIR=C:\dgps4-a25\work\build_fix12_a25`) → `Ran 16 tests ... OK`
- `python -X utf8 -m unittest tests.parity.test_p20_agent9_host_integration` → `Ran 28 tests ... OK`
- `python -X utf8 -m unittest tests.parity.test_p20_agent31_acceptance` → `Ran 40 tests ... OK (skipped=1)`
- `python -X utf8 -m unittest tests.parity.test_p20_trace_tool` → `Ran 57 tests ... OK`

p07 scoring validator: `python -X utf8 tools\gameplay\p07_validate.py` →
`OVERALL PASS` (`[data] hashes 5/5 PASS`, `[vectors] 414/414 PASS units=30`,
`[dossier] items 30/30`, `[constants] 111/111 PASS`). The optional `--exe`
fingerprint/data-check pass could **not** be run on this RDP because
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` is not
present (`exe not found`); this is an environment limitation, not a scoring
regression, and must be re-run on a host that provisions the original cache.

Console/PS4 verification: **BLOCKED / PENDING** — no PS4 hardware run or
live-original capture was possible in this slice; no PASS is claimed for
hardware or original-runtime parity.

## Handoff / Next steps

- Owner agent-31: cherry-pick/merge `agent-25/help-fix12` onto `agent-31/fix12`
  (base `a520f1f1`). Re-run `ctest`, `p20_agent47_scoring_flow_audit.py`,
  `p20_agent35_acceptance_audit.py`, `p20_agent9_host_integration_check.py` and
  `p20_agent21_reference_flow/run_reference_flow.py` after merging the remaining
  owner slices; if the owner changes the r15/P03-C trace again, regenerate the
  pins listed in `reports/evidence/fix12/agent25/p20_refresh_evidence.json`.
- Owner agent-31 scope, still open and untouched here:
  - `BustBothState` draw coin wiring (`CS_Battle_Draw` `AddCoinBattleWin` per
    par03 handoff item 1) — `plan_battle_coin_flow("CS_Battle_Draw")` still has
    no production caller.
  - Win-script side effects (`HideCoinUI`/`HideOverkillBonus`/`ShowLevelUp`)
    remain decoded data only (`MemoryScriptRunner` records script IDs).
  - `MemoryProgressService::add_battle_xp` still recomputes levels with default
    hooks (`cumulative_xp_table`/`max_player_level` non-default hook fidelity is
    low-risk and unchanged).
- Re-run `p07_validate.py --exe <original exe>` on a host with
  `C:\dgps4-cache\original` to restore the exe fingerprint/data-check evidence
  that was unavailable here.
- Keep console/PS4 status honest: PENDING until real hardware evidence exists.
