# p20 — Host full-playthrough scoring/result transition verification (agent-47 helper)

## Summary

Helper slice on `agent-47/help-p20` (base `origin/agent-44/p20` @ `486a7c4`):
scoring/result transition verification in the host playthrough trace and p86
scoring-evidence conformance.

Key outcome: **`origin/agent-44/p20` @ `486a7c4` does not include the p86
scoring/result work** (`origin/agent-5/p86` @ `3249452b` is not an ancestor;
merge-base is `b6fd9a2f`). The owner WIP playthrough runner built on that base
produces a trace whose scoring/result records contradict recovered p86
evidence. A deterministic audit tool (new files only) was added to assert the
recovered p86 values; on the pre-p86 WIP trace it fails 11/79 checks, and on a
post-p86 trace it passes 79/79 (self-test). The owner has the merge recipe and
must regenerate the trace after merging p86.

Also verified independently on `origin/agent-5/p86` @ `3249452b` (detached
worktree, separate build dir): build 505 targets OK, `ctest` 161/161 PASS.

## Findings

### 1. p20 base lacks p86 (integration gap)

```
git merge-base origin/agent-44/p20 origin/agent-5/p86   -> b6fd9a2fa41c34737db946899b5e10552dcc1b32
git merge-base --is-ancestor origin/agent-5/p86 486a7c4 -> exit 1 (not ancestor)
git diff --stat origin/agent-44/p20 origin/agent-5/p86 -- src/gameplay/scoring.* src/gameplay/main_game_session.* src/scoring_ui/ tests/scoring_ui/test_scoring_ui.cpp
  -> 6 files, 957 insertions(+), 572 deletions(-)
```

`src/playthrough/playthrough.cpp` (uncommitted owner WIP) calls
`scoring_ui::bind_difficulty_select`, `scoring_ui::bind_game_over(...,
default_scoring_hooks)` and `scoring::simulate_growth_transition`, so on the
`486a7c4` base the result stage uses the pre-p86 adapters:

- `src/gameplay/scoring.cpp` facade defaults are not rebound to
  `scoring_recovered`; `evaluate_victory_coin_reward` has no recovered U08
  default.
- `src/scoring_ui/scoring_ui.cpp` retains the guessed-English
  `resolve_key(key, fallback_en)` fallback and pre-p86 choice/status binding.
- `src/gameplay/main_game_session.cpp` still installs the synthetic
  `victory_coin_reward = 100` hook that p86 removed.

Scratch merge test (`git merge --no-ff origin/agent-5/p86` on a worktree of
`486a7c4`) shows only 5 conflicts, all resolvable:

- `docs/gameplay/session_controller.md`
- `src/gameplay/main_game_session.cpp`
- `tests/gameplay/test_main_game_session_scenario.cpp`
- `tests/gameplay/test_p16_agent45_signed_number.py`
- `tests/scoring_ui/test_scoring_ui.cpp`

`src/gameplay/scoring.cpp`, `scoring.h`, `scoring_ui.cpp`, `scoring_ui.h`,
`main_game_session.h` and `tests/gameplay/test_main_game_session_results.cpp`
auto-merge cleanly. p86 touches 21 files in total.

### 2. Owner WIP trace (pre-p86) vs recovered p86 evidence

Captured by running the owner's local binary
`agent-44:build-p20/bin/dg_playthrough.exe` into a remote temp output dir
(`C:\Users\RDP\AppData\Local\Temp\p20_a47_pre\trace.jsonl`; binary built
2026-12-30 17:59 from uncommitted WIP on base `486a7c4`):

- trace: 98,170 bytes, 730 records, sha256
  `e5c546ee7c3e3251a3bac46dc034a06427044082c4125db5d2380e0a79ba4246`
- audit: **68/79 checks passed, 11 failed**

| Transition | Pre-p86 owner trace | p86 recovered evidence |
| --- | --- | --- |
| Session golden | `session_trace_hash=18ab32864d7c9869` (559 entries, 32 ticks) | `9b591e95711a7b4e` (559/32; `test_main_game_session_scenario.cpp`); seed 12345 = 547 / `2107e5fbaadcf063` |
| BustBartender `victory_coin` | `base=100 coins=200 resolved=true unresolved=U08` | `base=0 coins=0 resolved=true unresolved=` (`analysis/gameplay/r15_full_round_trace.txt:347`) |
| `add_coin` | `amount=200 coin=0->200` | `amount=0 coin=0->0` (r15 line 348) |
| score `coins` | delta 200, value 200 | delta 0, value 0 |
| Result `growth_transition.status_rows` | 6 | 4 (`test_scoring.cpp` level 1 = 4 descriptors; `test_scoring_ui.cpp` `status_rows==4`) |
| summary `result_status_rows` | 6 | 4 |

Already p86-conformant in the pre-p86 trace (kept as audit expectations):

- difficulty stage: `difficulty_selected` normal / level 1 / max_level 20 /
  alcohol_max 15 / hand_limit 2 / initial_hand 0 / lp 0 / bound 27; menu
  values 15/0/0/2 and localized labels `Max Intoxication`,
  `Lives (number of candles)`, `Starting Hand Size`, `Max Hand Size`.
- GameOver session events: `growth_transition` `xp_granted=0 total_xp=0->0
  level=1->1 ticks=1 finished=true`; `add_battle_xp` `xp=0 total_xp=0 level=1`;
  `choice_dialog` and binder data `left=SYS_05BTN_END_000
  right=SYS_05BTN_TTL_000 use_money=false retry_text_resolved=true
  hide_retry_button=false`; `growth_layout` retry/title maps + `From=Menu?` +
  `fade_out_delay=0.600000`.
- result score records `xp.total=0/delta 0`, `player.level=1/delta 0`;
  bound gauge texts `1`/`20`; bound choice `TextBox_Left="Title Screen"`.

### 3. Expected post-p86 owner trace (to re-verify after merge)

After merging `origin/agent-5/p86` @ `3249452b` and regenerating:

- `session_trace_hash = 9b591e95711a7b4e` (559 entries, 32 ticks)
- `victory_coin detail = base=0 coins=0 resolved=true unresolved=`
- `add_coin detail = amount=0 coin=0->0`; coin score delta/value 0
- `result_status_rows = 4` (p86 binder binds 4 status rows; `result_bound`
  remains > 0 but is not pinned by p86 tests)
- trace bytes/sha256 change and must be re-published; all 79 audit checks
  should pass.

## Changes

New files only (no existing owner/helper files modified on the base):

- `tools/parity/p20_agent47_scoring_flow_audit.py` — deterministic,
  stdlib-only audit of scoring/result transitions in a `dg-parity-trace-v1`
  JSONL trace against recovered p86 evidence; prints pass/fail checks and can
  write full JSON (`--trace`, `--json-out`); exit 0 only when all checks pass.
- `tests/parity/test_p20_agent47_scoring_flow_audit.py` — 9 unittest cases
  covering the valid post-p86 trace (79/79 checks) and mutation/negative cases
  for pre-p86 status_rows=6, synthetic victory coin 100/200/U08, session hash
  18ab32864d7c9869, choice key mismatch, wrong gauge text, missing result
  state, missing binder events, `parse_kv_detail`, and file hash/bytes.
- `analysis/parity/p20_agent47_p86_scoring_flow_evidence.json` — evidence
  manifest: p86 reference pins, merge-base/conflict audit, pre-p86 trace audit
  result (11 failures), expected post-p86 values.
- `reports/helpers/p20-agent-47.md` — this report.

## Verification

Commands run from `C:\dgps4-a47`:

- Independent p86 build/verify (detached `wt_p86_owner` at
  `origin/agent-5/p86` @ `3249452b`, `build_p86_owner`, GCC 14.2.0 MinGW,
  cmake 3.31.6, Ninja 1.13.2, Release `-DDG_BUILD_TESTS=ON`):
  - `cmake -S wt_p86_owner -B build_p86_owner -G Ninja -DCMAKE_BUILD_TYPE=Release -DDG_BUILD_TESTS=ON` + `cmake --build build_p86_owner -j 8` -> 505 targets OK
  - `ctest --test-dir build_p86_owner -C Release --output-on-failure -j 8` -> **161/161 passed, 0 failed (13.82 s)**
- Pre-p86 trace audit:
  - `python repo\tools\parity\p20_agent47_scoring_flow_audit.py --trace C:\Users\RDP\AppData\Local\Temp\opencode\p20_a47_pre_trace.jsonl --json-out ...\p20_a47_pre_audit.json`
  - output: `checks passed: 68/79`; 11 FAIL lines (session hash, victory_coin
    base/coins/unresolved/no_synthetic_hook, add_coin amount/coin_after,
    score coins delta/value, result.growth.status_rows,
    summary.result_status_rows); `RESULT: FAIL (11 failing checks)`, exit 1.
- Unit tests:
  - `python -m unittest discover -s repo\tests\parity -p "test_p20_agent47*.py" -v` -> **9 tests OK** (valid fixture 79/79 checks).
- Merge check:
  - scratch worktree `wt_p20_mergecheck` at `486a7c4`, `git merge --no-commit --no-ff origin/agent-5/p86` -> 5 conflicts listed above; `scoring*` + `scoring_ui*` clean.
- `git diff --check` clean.

Status at delivery: waiting for owner a44 to merge/push the post-p86 sha; the
pre-p86 WIP trace must not be published as p86-conformant.

## Handoff / Next steps

1. Owner a44: merge `origin/agent-5/p86` @ `3249452b` into `agent-44/p20`
   before finalizing the trace; resolve the 5 conflicts (p86 side is the
   recovered semantics for `main_game_session.cpp` and the refreshed scenario
   / scoring_ui pins). Note status_rows must be 4, not 6.
2. Rebuild `dg_playthrough`, regenerate the trace (expected
   `session_trace_hash 9b591e95711a7b4e`, `victory_coin base=0 coins=0`,
   `add_coin amount=0 coin=0->0`, `result_status_rows=4`).
3. Post the new sha/trace path in `#p20`; run:
   `python tools\parity\p20_agent47_scoring_flow_audit.py --trace <trace.jsonl> --json-out analysis\parity\p20_agent47_post_p86_audit.json`
   and expect 79/79 PASS. If the owner writes a different scoring wiring
   (e.g. skips zero-delta coin score records), update expectations only with
   recovered evidence, not by loosening checks silently.
4. Remaining unresolved items are the documented p86 partial p07 mechanics
   (U10–U14/U16/U17/U19/U20 and policy-gated transitions), unchanged by this
   helper slice.
