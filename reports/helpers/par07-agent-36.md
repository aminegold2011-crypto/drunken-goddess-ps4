# par07 — agent-36 P07-E helper: progression / unlock / economy independent verification

## Summary

Independent HELPER verification of slice **P07-E (progression / unlock / economy)** for
`par07` on pinned candidate **`2c594d427ecd8ce812937b0572227aa940326d69`** (owner agent-34
report `d86b33a4`, sha256 `ff5b3cbd129f15ef509106ebe3d002a249c535e98cb5ca26bf26e2c1376a8764`,
57,003 B). The owner's p95 cross-review script was reproduced with identical output
(14 PASS / 2 WARN / 0 FAIL, JSON sha256
`11c9fa0bb127cf2094dc3addd384d83a4f161ad554bd4e655231318ec72c43ab`), and the two WARNs were
re-derived independently from the original shipping exe bytes
(`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, 151,393,064 B, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`).

Outcome:

- **WARN 1 (`code.level_advance_and_rule_change_cost_wiring`) — CONFIRMED, OPEN.**
  `ctx.game_level_index` is never advanced (stays 1, so levels 2–5 are unreachable in the
  session) and T13 never calls `pay_fam_rule_change_cost`. Partial cover in `fix06`
  (agent-28); a dedicated P07-E follow-up on the latest candidate is still required.
- **WARN 2 (`code.reroll_cost_rule_multiplier_layer`) — REFINED, OPEN mismatch.**
  New native evidence: `priceScale` (`+0x39c`) and the epoch/selection fields belong to
  **`BCS_MainGameSubsystem`** (class size `0x6c8`, vtable `0x14790b678`, ctor
  `0x144d10d50`), **not** `BCS_PlayerProgressSubsystem` (class size `0x510`, vtable
  `0x14790b3c0`, ctor `0x144d11460`). Every located direct writer of `+0x39c` stores
  **1.0f** (constructor + two reset/init paths); no non-1.0 direct writer exists. Therefore
  `SessionContext::price_scale = 1.0f` is faithful, while the port's extra
  `fam_session_spend_cost` (MultiplyCostCoin x2/x3) stacking **after** the native p87
  `GetRerollCost` result is not backed by any native reroll-cost/payment code (the single
  wrapper that calls `GetRerollCost` stores the result directly with no post-multiply).
- No product source patch is made on this helper branch: `main` (`b2ebf335`) contains a
  different `src/gameplay/main_game_session.cpp` (sha256
  `be2770cec31b7124...`, 2,360 lines, **0** occurrences of `p87_agent43`,
  `fam_session_spend_cost`, `pay_fam_rule_change_cost`, `check_level_advance`, or
  `price_scale`) and lacks the p87/p16-37 wiring present in the candidate. Fixes must land
  on the latest candidate line (p95 tip / p87 branch) under `fix06` / a P07-E follow-up.
- Everything console-side remains **BLOCKED / PENDING** (no PS4 hardware run).

## Findings

### F1 — WARN 1 confirmed (progression/level advance and rule-change cost wiring) — OPEN (fix06 partial + needs follow-up)

Candidate `2c594d42` evidence (all checked by `verify_par07_agent36.py`):

| Fact | Candidate evidence |
|---|---|
| `ctx.game_level_index` initial value | `src/gameplay/main_game_session.h:565` `int game_level_index = 1;` |
| Writes to `ctx.game_level_index` in all of `src/` | 0 (`regex ctx.game_level_index\s*=` hits=0) |
| `check_level_advance` in `main_game_session.cpp` | 0 occurrences; only in `scoring.cpp:2222`, `search_collection.cpp:2475`, `search_runtime.cpp:451`, `rules.cpp:412`, and `event_runtime/src/condition_providers.cpp:488` |
| `pay_fam_rule_change_cost` in `src/` | only definition `p87_agent43_fam_level_state.cpp:498` and declaration `.h:265`; **never called** |
| T13 accept path | `main_game_session.cpp:1380-1393` activates rule and resets gauge; no coin read/charge for rule change |
| Reroll base uses level index | `main_game_session.cpp:780` copies `ctx.game_level_index` into `LevelRuntimeState`, so the p87 level tables always evaluate level 1 |

Consequence stated by the WARN holds: levels 2–5 (different reroll bases, Fam tables,
alcohol max, level-5 hard modifiers) are unreachable from the session, and accepting a Fam
rule suggestion at T13 never charges `PayFamRuleChangeCost`. Status **OPEN**; `fix06`
scope covers unresolved mechanics only partially (P02-A mocks + 46 unresolved mechanics);
a dedicated P07-E follow-up task is needed.

### F2 — WARN 2 refined: native `priceScale` (+0x39c) owner, writers, and reroll cost pipeline — OPEN mismatch

Native class identity from registration functions / wide FName strings / ctor thunks
(pinned exe):

| Class | Reg fn | Name (wide) | Ctor thunk → ctor | Class size | Vtable | Key fields |
|---|---|---|---|---|---|---|
| `BCS_PlayerProgressSubsystem` | `0x144cfba40` | `0x147919bd0` `"BCS_PlayerProgressSubsystem"` | `0x144d0f5c0` → `0x144d11460` | `0x510` (`0x144cfbadd`) | `0x14790b3c0` | `+0x19c=1` at `0x144d11474` (level index), `+0x274` (round index) |
| `BCS_MainGameSubsystem` | `0x144d01be0` | `0x147915e60` `"BCS_MainGameSubsystem"` | `0x144d0f260` → `0x144d10d50` | `0x6c8` (`0x144d01c7d`) | `0x14790b678` | `+0x37c` epoch/state, `+0x39c=1.0f` at `0x144d110c4`, `+0x66c=-1`/`+0x670=0`/`+0x674=-1`/`+0x678=0` at `0x144d1131c..0x144d11336`, `+0x680/+0x688/+0x690/+0x694` selection |

**Attribution erratum:** `p87_agent43_fam_level_state.h` comments label these as `Ctx+...`
and "Recovered PlayerProgressSubsystem + GameManager fields"; `analysis/gameplay/fam_runtime_recovered.json`
(`state_layout.BCS_PlayerProgressSubsystem`) lists `epoch: 0x37c`, `price_scale: 0x39c`,
`round_index_0_based: 0x274`, selection/change offsets together. Native says `+0x37c`,
`+0x39c`, `+0x66c..+0x694` are **`BCS_MainGameSubsystem`** fields, while `+0x19c`/`+0x274`
are `BCS_PlayerProgressSubsystem`. The flat p87 `LevelRuntimeState` merges both classes;
values are usable, but provenance labels should be corrected.

**`+0x39c` (priceScale) writers/loads:**

| Kind | VA | Bytes | Meaning |
|---|---|---|---|
| store | `0x144d110c4` | `c7839c0300000000803f` | `mov dword [rbx+0x39c], 0x3f800000` (MainGameSubsystem ctor, 1.0f) |
| store | `0x144df8687` | `c7879c0300000000803f` | `mov dword [rdi+0x39c], 0x3f800000` (reset/init fn `0x144df841a-0x144df8be5`, 1.0f; same fn resets `+0x66c=-1` at `0x144df8a2b` and `+0x398/+0x3a0=1.0f`) |
| store | `0x144defdfa` | `c7879c0300000000803f` | `mov dword [rdi+0x39c], 0x3f800000` (reset/init #2 fn `0x144defce4-0x144deffe7`, 1.0f) |
| load | `0x144df0cad` | `f30f10bf9c030000` | `movss xmm7,[rdi+0x39c]` in `GetRerollCost 0x144df0c30-0x144df0d24` |
| load | `0x144df1516` | `f30f108b9c030000` | `movss xmm1,[rbx+0x39c]` in `GetFamRuleChangeCost 0x144df1400-0x144df153c` |
| load | `0x144df1592` | `f30f10bb9c030000` | `movss xmm7,[rbx+0x39c]` in follow-on cost helper `0x144df153c-0x144df1628` |
| load | `0x144df1ba4` | — | `movss xmm1,[rbx+0x39c]` in `GetTrickUseCoinCost 0x144df1b70` (difficulty `+0x3c`) |

Full aligned scan (capstone, 827 functions `>= 0x144000000` containing a raw `0x39c`/`0x398`
disp32) found 8 functions with strong MainGameSubsystem cache/selection fields and a
non-stack store covering `+0x39c`: ctor `0x144d110c4` (1.0f), reset `0x144df8687` (1.0f),
and six unrelated classes with their own vtables/ctors — `0x14421a1a0` (struct init),
`0x1444407f0` (UFunction lookup table init), `0x144cf0830` (other class ctor), `0x144e3eef0`
(other class ctor writing a constants table `+0x2a8..+0x3ac`, `+0x39c=30`), `0x1459caba0`
(other class ctor), `0x145ae2990` (other ctor zeroing a sub-struct). No `PriceScale` /
`priceScale` ASCII or UTF-16LE string exists in the exe; the difficulty property strings
are `DrinkRerollCostMultiplier` (file off `0x78a3870`), `FamRuleChangeCostMultiplier`
(`0x78a3988`), `TrickUseCoinCostMultiplier` (`0x78a39a8`).

**Reroll cost pipeline (native):** `GetRerollCost 0x144df0c30` calls base-cost helper
`0x144df0f90` (`0x144df0c53`), applies the epoch cache (`+0x37c/+0x66c/+0x670`), reads
difficulty `DrinkRerollCostMultiplier` (`+0x34`, `0x144df0c9e`), reads priceScale
(`+0x39c`, `0x144df0cad`), subtracts free rerolls, and tail-jumps to the shared cost scaler
`0x144decd20` (`0x144df0d1f`). It has exactly **one** direct E8 caller in `.text`:
`0x144d1ea66` inside wrapper `0x144d1e9f0-0x144d1ea82`. After the call the wrapper does
`0x144d1ea75 mov [rsi], eax` and returns (`0x144d1ea6b..0x144d1ea82`: register restores +
store + ret) — **no post-return multiplier or ability call**. `PayFamRuleChangeCost
0x144df3310` likewise calls `GetFamRuleChangeCost` (`0x144df331b`), reads coin balance
`+0x238` (`0x144df3333`), calls coin helper `0x144e12810` (`0x144df3360`), increments
`+0x678` (`0x144df3365`) — no multiplier overlay. Shipping probe `0x144480680` is
`xor al,al; ret` (`32 c0 c3 cc`).

**Port side (candidate `2c594d42`):**

- `main_game_session.h:602` `float price_scale = 1.0f;`; copied into p87 state at
  `main_game_session.cpp:787` (`st.price_scale = ctx.price_scale;`); no writer to
  `ctx.price_scale` exists in `src/` (matches the native reset value 1.0f).
- `handle_reroll` (`main_game_session.cpp:832-867`) quotes via
  `fam_level::preview_reroll_cost(rt, ordinal)` (`:839-840`), then wraps the cost with
  `fam_session_a37::fam_session_spend_cost(quote.cost, ctx.active_fam_rule_id)` (`:842`);
  on commit it calls `fam_level::get_reroll_cost(rt, ordinal)` (`:850`) and applies
  `fam_session_spend_cost(applied.cost, ...)` again (`:853`) before `add_coin(-charged)`.
  `recovered_next_reroll_cost` (`:2174-2181`) does the same over `preview_reroll_cost`.
- `fam_session_spend_cost` (`p16_agent37_fam_session.cpp:108-113`) multiplies base_cost by
  `fam_session_rule_coin_multiplier(active_fam_rule_id)` (rule 0001 x2, rule 0002 x3) via
  `fam::fam_cost_scaler`. `tests/gameplay/p16_agent37_fam_session_test.cpp:442-455` asserts
  rule 0001 turns `RerollCost=10` into 20 on the live session reroll path.
- Since p87's `get_reroll_cost` already applies priceScale and the native difficulty
  multiplier (the same `fam_cost_scaler` shape), the extra x2/x3 in the session path is a
  **second, unbacked scaling layer**. The localized rule text ("Coins earned and spent are
  doubled/tripled") is the only support, and the native `BCS_FamSkillAbility_MultiplyCostCoin`
  application point was not recovered. Status: **OPEN mismatch** — route to a P07-E follow-up
  (not `fix06` scope) to either recover the native ability application or remove/relocate the
  session overlay.

**Limits of the evidence:** byte/instruction evidence is direct-displacement only; an
indirect/computed-offset write to `+0x39c` (for example a reflection setter invoked by the
MultiplyCostCoin ability) is not strictly excluded, but no such writer is backed by any
instruction found. `BCS_FamSkillAbility_MultiplyCostCoin` (wide string at file offset
`0x78b2702`) implementation was not located in this pass.

### F3 — Cross-review reproduction — PASS

Reproduced owner cross-review on candidate `2c594d42` via
`tools/gameplay/p95_agent1_original_crossreview.py --root . --exe
"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
--json-out C:\dgps4-a36\work\par07-a36\crossreview_a36.json`:

- 16 checks: **14 PASS / 2 WARN / 0 FAIL**, verdict `PASS`, JSON sha256
  `11c9fa0bb127cf2094dc3addd384d83a4f161ad554bd4e655231318ec72c43ab` (identical to owner).
- Warnings: `code.level_advance_and_rule_change_cost_wiring`,
  `code.reroll_cost_rule_multiplier_layer`. All PASS facts (exe identity, real-body pins,
  entry16 pins, CDO reroll base 10, cooked fam skills/main-game rule/game levels vs dossier,
  data repro source pins + compile semantics + index hashes, no synthetic victory coin hook,
  8/8 recovered call sites, legacy fam functions not live, defaults match cooked) hold.

### F4 — Cooked data pin — PASS

`analysis/gameplay/extracted/data/game_levels.json` in candidate `2c594d42`: sha256
`d832d43a6ab688ceb538ecfe373c031c0de91a09dcf0be8ca9e6f120937bb705` (31,339 B), matching
the p87 header pin and cross-review result (5 levels, 111 rounds, 51 items, 30 combos).

## Changes

- Added `analysis/parity/par07_agent36/verify_par07_agent36.py` — deterministic verification
  script: pure-stdlib PE parsing + exact byte assertions at pinned VAs; `--full-scan`
  (capstone) re-runs the aligned `+0x39c` scan; `--candidate` re-checks candidate file pins
  and source facts; `--crossreview` verifies the reproduced cross-review JSON.
- Added `analysis/parity/par07_agent36/verify_output.txt` — full run output
  (**56 PASS / 0 FAIL / 56 checks**).
- Added `analysis/parity/par07_agent36/native_evidence.json` — structured evidence record
  (pins, class identity, writers/loads, callers, candidate facts, statuses).
- Added `analysis/parity/par07_agent36/crossreview_a36.json` — reproduced cross-review JSON
  (sha256 `11c9fa0b...`).
- Added `reports/helpers/par07-agent-36.md` — this report.
- **No product source changes** on `agent-36/help-par07`: `main`'s `main_game_session.cpp`
  differs from the candidate and has no p87/p16-37 wiring, so a local source patch here
  would not apply to the candidate line; both WARNs are routed as above.

## Verification

Commands run (Windows, `C:\dgps4-a36`):

1. Cross-review reproduction (candidate worktree `C:\dgps4-a36\work\par07-cand`, detached at
   `2c594d427ecd8ce812937b0572227aa940326d69`):
   `python tools\gameplay\p95_agent1_original_crossreview.py --root . --exe "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe" --json-out C:\dgps4-a36\work\par07-a36\crossreview_a36.json`
   → 14 PASS / 2 WARN / 0 FAIL; `Get-FileHash crossreview_a36.json -Algorithm SHA256` →
   `11C9FA0BB127CF2094DC3ADDD384D83A4F161AD554BD4E655231318EC72C43AB`.
2. Helper verification script:
   `cd C:\dgps4-a36\repo\analysis\parity\par07_agent36; python -X utf8 verify_par07_agent36.py --exe "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe" --candidate C:\dgps4-a36\work\par07-cand --crossreview crossreview_a36.json --full-scan > verify_output.txt 2>&1; $LASTEXITCODE`
   → `0`; `SUMMARY: 56 PASS / 0 FAIL / 56 checks`. Full output in
   `analysis/parity/par07_agent36/verify_output.txt`.
3. Exe identity: `Get-FileHash ...Win64-Shipping.exe -Algorithm SHA256` →
   `9C657B7870BDF0CB08D55B69C1507CF6ADCF12938B225BD1109D7616CC5AA082`; length 151,393,064 B.
4. Owner report pin: `Get-FileHash C:\dgps4-a36\work\par07-a36\owner_par07.md -Algorithm SHA256`
   → `FF5B3CBD129F15EF509106EBE3D002A249C535E98CB5CA26BF26E2C1376A8764`.
5. Source greps in candidate `2c594d42` (recorded in `verify_output.txt`): `pay_fam_rule_change_cost`
   hits only `p87_agent43_fam_level_state.cpp:498` and `.h:265`; `fam_session_spend_cost`
   lines `[842, 853, 2180]` in `main_game_session.cpp`; `price_scale` only line `[787]`;
   `ctx.game_level_index =` hits `[]`; `ctx.price_scale =` hits `[]`; candidate file sha256
   pins match (see `native_evidence.json`).

Artifacts in `analysis/parity/par07_agent36/`:
`verify_par07_agent36.py`, `verify_output.txt`, `native_evidence.json`, `crossreview_a36.json`.

## Handoff / Next steps

Owner agent-34 / next P07-E owner on the latest candidate line (p95 tip or p87 branch, not
`main`):

1. **Progression wiring (WARN 1):** on round/level completion, drive
   `check_level_advance` (p87/scoring) and write `ctx.game_level_index` (and round reset)
   so levels 2–5 are reachable; add a session test that walks level 1→5 and asserts
   per-level reroll base, Fam table level, alcohol max, and level-5 hard modifiers.
2. **T13 rule-change charge (WARN 1):** on rule accept, populate `LevelRuntimeState`
   selection/change fields and call `fam_level::pay_fam_rule_change_cost`, applying the
   returned coin/change-count deltas to progress and recording the charge in the trace;
   test both charged and insufficient-coin paths.
3. **Reroll cost overlay (WARN 2):** locate the native `BCS_FamSkillAbility_MultiplyCostCoin`
   application point (wide string at file offset `0x78b2702`) or remove/relocate the
   `fam_session_spend_cost` stacking in `handle_reroll` (`:842`, `:853`) and
   `recovered_next_reroll_cost` (`:2180`) so the session charges the native single-scaler
   result; align `tests/gameplay/p16_agent37_fam_session_test.cpp:442-455` accordingly and
   record the decision (recovered vs host overlay) in the report.
4. **Erratum fix:** correct `fam_runtime_recovered.json` `state_layout` and
   `p87_agent43_fam_level_state.h` comments so `+0x37c/+0x39c/+0x66c/+0x670/+0x674/+0x678/+0x680/+0x688/+0x690/+0x694`
   are attributed to `BCS_MainGameSubsystem` and `+0x19c/+0x274` to
   `BCS_PlayerProgressSubsystem`.
5. **Console:** PS4 hardware verification of progression/unlock/economy remains
   **BLOCKED / PENDING**; no console claims are made here.
