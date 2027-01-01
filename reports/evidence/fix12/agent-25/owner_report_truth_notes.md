# Owner report / docs truth notes (agent-25 review)

These items were found during independent verification of `origin/agent-20/fix12 @ af2ddd78`.
Per fleet rules agent-25 did not edit `reports/tasks/fix12.md` (owner a20's report);
they are handed off for correction before `fix12` closure.

## 1. `reports/tasks/fix12.md` stale handoff wording (lines 94-95, 209)

- L94-95: "`growth_is_level_up_only` has no production writer and `ShowGrowthScreen` is unhandled, WB_Ending_Kari..."
- L209: "wire `ShowGrowthScreen` / `growth_is_level_up_only`; model ending..."

This contradicts the corrected fix12b evidence (a45/a42) now included in this branch
via `2d999c83` (`reports/tasks/fix12b.md` L191-230):

- It is **NOT a wiring gap — do NOT wire `ShowLevelUp` into `ctx.growth_is_level_up_only`**.
- `SetLevelUpOnly 0x144e65f50` writes `bLevelUpOnly` on `BCS_GrowthScreenWidget`;
  `GA_MainGameState_GameOver @508` creates a fresh `WB_GameOver_C` whose `+0x328`
  defaults false; decoded `CS_Battle_GameOver` commands contain no
  `ShowLevelUp`/`ShowGrowthScreen`. Both helper readings agree wiring it would break
  the pinned r15/p20 result flow.
- `ShowGrowthScreen` (8 scripts) / `ShowGrowthScreenLeftOnly` (2 scripts) are
  decoded/recorded but not applied as host widget effects; `ShowGrowthScreenLeftOnly`
  body remains blocked (slot-84 thunk undecoded). These are pre-existing semantic
  gaps needing a runtime probe, not a simple wiring fix.

Suggested correction for `fix12.md`: replace "wire ShowGrowthScreen / growth_is_level_up_only"
with the fix12b.md wording above and note the a45/a42 static disagreement on helper
`0x144d61c90` (needs runtime breakpoint trace at `0x144d61c90`, `0x144e65f50`, `0x144e65e80`).

## 2. `reports/tasks/fix12.md` does not list the IsFamOverkill player-busted gate

`fix12.md` F1/F2 rows claim FIXED on `af2ddd78`, but the original-exe gate at
`IsFamOverkill 0x144df26b0` (`cmp byte [playerStatus+0x120],0` @ `0x144df273c`)
was missing in the port (`scoring.cpp` hardcoded `byte_0x120=0`; `CheerState`
evaluated overkill before `player_busted`). Conversely, the F2 row is about
T26 MarkFamWon polarity / HideCoinUI ordering, which is a separate item.

On the closure branch this is fixed by `dc2ef13b` (from a16 `1dda000e`/`1a51af47`,
independently confirmed by a28/a55/a44/a11/a5/a21/a36 etc.) with a16's 40-check
audit 26/40 -> 40/40. Owner a20 should add this item to the final report table and
verification list.

## 3. Other final-tree gaps closed on `agent-25/help-fix12 @ 8c854b64`

- a28 abort callback audit stale 5-arg expectation: baseline 44/45 -> 45/45 (`d7a83f90`).
- a49 ResetProgressForNewGame retry-branch gating missing: baseline 66/69 -> 72/72 (`6bcefd74`).
- a14 persist-failure truthfulness + int32 ending token round-trip not in `af2ddd78`: `46104f9e`.
- F7 `gameplay_endings_recorded` lifetime-vs-per-launch delta: `7ab3e29d`.
- a1 T27 RestartMainGame actor-status reset (`0x144df5ed0` / `0x144dab010`): `840843a1`, audit 38/38.
- fix12b tail `2d999c83` (duplicate-DG_TEST guard + corrected fix12b.md) absent: included in `8c854b64`.
- a9/a19 trace-hash pin literals unregistered in `fix12_pin_consistency_audit.py`:
  registered from a28 r4 hunk in `8c854b64`; 54 checked 0 stale; `--refresh` idempotent.
- `docs/parity_playthrough.md` L32-38 stale composition table (`769` records =
  header + `767` body, `event` 595) vs committed trace actual `770` / `768` / `event` 596:
  corrected in `8c854b64` (only doc count change; pins were already final 598/84d8b725/p20 770).

## 4. Peer handoff (P95-05) — not fully re-verified by agent-25

Peer agent-10 reported (fleet chat 2027-01-01) that the p95 committed final gate
bundle is stale (`final_verdict.json` from 2026-12-30 p85 `df88f5dd`, components
from `4bf6eace`, p29 FAIL superseded by fresh PASS_WITH_PENDING, p28 literal-token
false negative) and that canonical PKG is `c1d9a22a` / ELF `a1b86d9f`. I verified
locally only that p91 `6d4211a` and p95 head `5ad3c14a` are ancestors of `af2ddd78`
(`git merge-base --is-ancestor` exit 0) and that `reports/tasks/p95.md` exists;
the gate bundle itself is not in this branch's evidence tree. P95 owners a2/a51
should regenerate the gate bundle on the actual final tree and relabel the old
bundle as a snapshot.
