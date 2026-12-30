# p16 — Recovered native search rule predicates (U11 / U18 / U19)

## Summary

Helper slice delivered on branch `agent-23/help-p16` rebased onto owner final
`agent-60/p16` @ `5a820621` (includes `d51e6b85` + agent-28 merge `7271d87c`).

The documented search blockers C05/U11, C06/U18 and C08/U19 included the fact
that the recovered C++ runtime did not expose the predicate bodies for
`SoulEnduresRecall`, `HasEscapeSpecialSoul`, the native reward interaction /
effect decision / vtable-slot map, or `NotifyFamDefeatedBySkillItem` +
`GrantKeyItem` return semantics. This slice adds those exact recovered rule
bodies as a new dependency-free C++17 module `dg_search_native_rules`, plus a
deterministic conformance test that checks all 27 p06 oracle vectors for
U11 (5), U18 (16) and U19 (6) 1:1, with additional edge/catalog assertions.

Confirmed vs hypothesis vs blocker:

- **Confirmed (static exe + cooked data + p06 vectors):** U11 predicate bodies
  (`0x144d92950`, `0x144d91a70`, `0x144e2e7e0`, `0x144e2ea20`), U18 10-slot
  map + reward decision flow, U19 `NotifyFamDefeatedBySkillItem`
  (`0x144e2f190`) TSet scan + OR-accumulated `GrantKeyItem` (`0x144e2e240`)
  semantics, and cooked `DA_MainGameRule` fields (`SelfDestructUseCount=3`,
  `SelfDestructTrick=3`, `CheckSkillItem=1`, `EscapeSpecialSouls =
  SOULS_UNIQUE_ICE01..03`).
- **High-confidence inference retained as blocker C08:** battle caller wiring
  and reflection-name binding `+0x34` -> SkillItemID / `+0x2c` -> KeyItemID.
  The catalog adapter uses the already-recovered cooked field
  `KeyItemDef.grant_on_fam_defeated_by_skill`.
- **Explicit remaining blockers (not claimed closed):**
  - **C05:** the grouping of the cooked 3-id `EscapeSpecialSouls` array into
    the runtime `+0x238/+0x240` entries is not separately traced (no adapter
    invented; callers pass `NativeEscapeSoulEntry` directly) and the exact
    battle/drink effect combination/consumption math for
    `SelfDestructTrick`/`EscapeSpecialSouls`/`CheckSkillItem` stays data/BP-side.
  - **C06:** native reward effect bodies beyond the recovered 10-slot map;
    unmapped slots return `"unmapped"`.
  - **C08:** battle caller wiring, special-key notification helpers
    (`0x14130a6e0` / `0x144dd9de0`) and active key-definition callbacks
    (`def+0x68` stride `0x28`) are not modelled in `KeyItemDef`.
    `native_grant_key_item` therefore returns the recovered boolean result and
    uses existing `search::grant_key_item()` bookkeeping/events
    (`KeyItemGranted`, `DrinkUnlocked`), not the oracle's `events` taxonomy.

## Findings

- **U11 (`SoulEnduresRecall` / `HasEscapeSpecialSoul`):**
  - `0x144d92950` builds `FName KEY_GODDESS_FRAGMENT` (`0x147939960`) and
    queries the **current** key list (`+0xc8/+0xd0`) through `HasKeyItem`
    `0x144e2e7e0`; it is not `HasEverAcquiredKeyItem` `0x144e2e7a0`.
  - `0x144d91a70` scans subsystem entries (`+0x238/+0x240`, stride `0x28`,
    class descriptor `0x144d063e0`): first entry with `class_ok`,
    `field_34 != 0`, non-empty `soul_ids` where every id satisfies
    `IsSoulAcquired` `0x144e2ea20` (acquired count >= 1) returns true.
  - Cooked catalog check: `escape_special_soul_ids` = `SOULS_UNIQUE_ICE01`,
    `_ICE02`, `_ICE03`; `self_destruct_use_count=3`, `self_destruct_trick=3`,
    `check_skill_item=1`. With all three Ice souls acquired (counts >= 1) the
    predicate is true; missing one or `field_34=0` is false.
- **U18 (native reward effect decision / slots / BP interaction):**
  - `native_reward_slot` maps the 10 recovered slots exactly:
    AcquireSoul 84->`0x144dcd070`, 85->`0x144dcbe00`; AddCoin
    85->`0x144dcc790`, 87->`0x144d18f60`; EventScript 85->`0x144dcc8b0`;
    InteractObjectReward 112->`0x144dc8e60`, 159->`0x144dc9e30`; Rabbit
    111->`0x144dcaf30`, 112->`0x144dcaf80`, 159->`0x144dcbab0`.
  - `native_reward_effect_decision`: 0 effects -> no bind/grant/reject/pending/
    cleanup; >=1 effects and not all ended -> bind n + pending; all ended with
    `spend_search_cost` -> bind n, granted + cleanup; all ended without spend
    -> bind n, rejected, `can_interact` remains true.
  - `native_bp_reward_interaction` models the `BP_InteractObjectReward`
    `On Confierm Reward` / `OnEndedDelegate_Event` flow used by vector
    generation (`bp_reward_interaction`): bind n, cleanup only when at least
    one active effect and the delegate fired, then granted/broadcast_acquired/
    `can_interact=false`/`reduce_search_count` iff spend, else
    `rejected_broadcast`/`can_interact=true`.
- **U19 (`NotifyFamDefeatedBySkillItem` / `GrantKeyItem`):**
  - `0x144e2f190`: item id 0 (or null in the model) returns false with no
    `GrantKeyItem` call. Otherwise it scans the TSet style entries, skipping
    `obj_null`, `soft_flag_80==0` (`qword[obj+0x80]==0`) and unresolved soft
    pointers, collects keys whose resolved dword `+0x34` equals the skill item
    id, then calls `GrantKeyItem` for every match in collection order and
    OR-accumulates results without short-circuit.
  - `0x144e2e240`: challenge gate `0x144e0c540` true -> false; unknown key ->
    false; duplicate key already current -> true (and the ever list gains the
    key if a legacy snapshot lacked it); otherwise updates current/ever via
    `search::grant_key_item()` (first grant unlocks drinks, e.g. drink 120 for
    `KEY_GODDESS_FRAGMENT`) and returns true.
  - Catalog adapter: cooked key-item table yields exactly one
    `GrantOnFamDefeatedBy` binding: `KEY_GODDESS_FRAGMENT -> 9`.
- **Oracle vector generator inconsistency (reported, not edited):**
  - `tools/gameplay/p06_search_rules_oracle.py:1774` computes `g3` with
    `challenge_mode False`, then stores vector `U19_grant_challenge_gate` with
    input `progress.challenge_mode True` and expected reason `"not_found"`.
    Calling the oracle function on that vector's actual input returns
    `{"ok": false, "reason": "challenge_gate", "events": []}`. The boolean
    `ok=false` and `events=[]` agree; only the reason taxonomy differs.
  - Direct Python oracle check over the 27 vectors: U11 5 strict, U18 16
    strict, U19 5 strict + 1 semantic-only (this vector). The oracle file and
    vectors were left untouched because they are hash-pinned and owned by
    owner/a52 (`--check` PASS sha `f46131ac...`). Our C++ test checks the
    boolean result and asserts the challenge-gate rule separately.

## Changes

All changes are additive except CMake registration; no files owned by active
helper a52 (`search_collection.*`, oracle, generated data, docs) or other
helpers were modified.

- **New `src/gameplay/search_native_rules.h`** (9,024 B, sha256
  `9bd8cc2ed57ada5ebf5cc30a4df14a3660720c4135dd60c1dff8485a52854c52`):
  public API in `dg::gameplay::search_rules` with evidence addresses and
  explicit blocker notes.
- **New `src/gameplay/search_native_rules.cpp`** (7,847 B, sha256
  `14114924b5405ca7480de605ef5ae9fb66d0bf137592a719eb75cddfdb8bdb75`):
  recovered rule implementations:
  - `native_soul_endures_recall` (state + key-list overloads)
  - `native_has_escape_special_soul` (state + acquired-counts overloads)
  - `native_bp_reward_interaction`, `native_reward_effect_decision`,
    `native_reward_slot`
  - `native_notify_fam_defeated_by_skill_item`, `native_grant_key_item`,
    `native_fam_defeat_key_entries`, `native_notify_fam_defeated_catalog`
- **New `tests/gameplay/test_p16_agent23_search_native_rules.cpp`** (25,219 B,
  sha256 `28de889d2cac49b3bdfac84b40aa01b9d74edb83084ced5c9dc5e94f22c5675e`):
  loads `analysis/gameplay/p06_search_rules_vectors.json` at runtime and
  checks all 27 U11/U18/U19 vectors plus edge cases (current vs ever key,
  class/field/empty-id/negative-count escape filtering, cooked Ice list, BP
  flow branches, slot case/unmapped, no-short-circuit OR accumulation, obj
  null/soft flag, challenge gate, duplicate/legacy grant, catalog adapter).
- **Modified `src/gameplay/CMakeLists.txt`** (+13 lines, sha256
  `045b0d5071ffcf8d2634df371aa9c915938dd4620ab9b80a5d43b43a13097f0e`):
  registers static library `dg_search_native_rules` linking
  `dg_search_collection` + `dg_warnings`.
- **Modified `tests/gameplay/CMakeLists.txt`** (+10 lines, sha256
  `c1a51924313c21c192d7ca9771d28d8c2c0fab84a1248733ae321cf5437ac700`):
  registers `dg_search_p16_agent23_tests` with vector path define and CTest
  `gameplay.p16_agent23_search_native_rules`.

## Verification

Toolchain: g++ 14.2.0 (`C:/mingw64/bin/g++.exe`), CMake 3.31.6, Ninja 1.13.2,
Python 3.12.10. Host Windows only; PS4 console remains PENDING (no console
hardware run).

- Configure:
  `cmake -S . -B build/ninja -G Ninja -DCMAKE_BUILD_TYPE=Release
  -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe
  -DCMAKE_C_COMPILER=C:/mingw64/bin/gcc.exe` -> configured; warning only that
  `CMAKE_C_COMPILER` is unused by this C++-only project.
- Build: `cmake --build build/ninja --parallel 8` -> success after rebase onto
  `5a820621`. First compile attempt failed because braced `initializer_list`
  pair arguments did not bind to `std::vector<std::pair<std::string_view,int>>`
  in the edge test; fixed with a local `has_escape()` helper. A test warning
  for unused variable `newly` was also removed; final build is warning-free
  for the new target.
- New test binary:
  `.\build\ninja\bin\dg_search_p16_agent23_tests.exe` ->
  `Running 4 p16 agent-23 search native rules tests` ... `Summary: 4/4 tests
  passed, 0 failed checks` (27 oracle vectors: U11 5, U18 16, U19 6).
- Targeted CTest:
  `ctest --test-dir build/ninja -R
  "p16_agent23|p16_agent17|search_p06_vectors|search_collection$"
  --output-on-failure` -> 4/4 passed (`gameplay.search_collection`,
  `gameplay.search_p06_vectors`, `gameplay.p16_agent17_search_catalog`,
  `gameplay.p16_agent23_search_native_rules`).
- Full CTest: `ctest --test-dir build/ninja --output-on-failure` -> `100%
  tests passed, 0 tests failed out of 163` (owner 162 baseline + new test).
- Oracle check: `python -X utf8 tools\gameplay\p06_search_rules_oracle.py
  --check` -> `CHECK OK: analysis/gameplay/p06_search_rules_vectors.json
  sha256=f46131ace779669828ec98483b93572a852a6593d96169312a81b5830dd98868`,
  `vectors: 281 total`, `RESULT: PASS`, exit 0.
- Generated catalog check: `python -X utf8
  tools\gameplay\gen_search_collection_data.py --check` -> `ok:
  src\gameplay\search_collection_data.inc is up to date (134499 bytes)`,
  exit 0.
- C++17 standalone syntax: `g++ -std=c++17 -Wall -Wextra -Wpedantic
  -Isrc -Itests -Itests/gameplay -fsyntax-only` on
  `src/gameplay/search_native_rules.cpp` and the test (with
  `-DDG_P16_AGENT23_VECTORS_PATH='"x"'`) -> both exit 0.
- Direct Python oracle vector comparison over U11/U18/U19:
  `{"U11":{"strict_match":5},"U18":{"strict_match":16},"U19":
  {"semantic_only_match":1,"strict_match":5}}`; the one semantic-only vector
  is `U19_grant_challenge_gate` described above.

## Handoff / Next steps

- Branch `agent-23/help-p16` is ready to push via
  `python bin\ps4-git.py deliver 23 p16 "..."` and board record via
  `python bin\fleet-board.py validate p16 --agent 23 --helper` /
  `helper-done p16 --agent 23 --note "..."`.
- Owner/integrator: merge `agent-23/help-p16` onto `agent-60/p16` @
  `5a820621` (clean additive merge; only CMake lists touched among shared
  files). Then update U11/U18/U19 caveat text in
  `docs/gameplay/search_rules_recovered.md`/`.json`, `docs/gameplay/search_runtime.md`
  and `reports/tasks/p16.md` to point at `dg_search_native_rules` and retain
  blockers C05/C06/C08 as listed above.
- Optional follow-up wiring: call `native_soul_endures_recall` /
  `native_has_escape_special_soul` from search/battle flows, and
  `native_notify_fam_defeated_catalog` from the battle reward handler once C08
  caller wiring is traced. This helper slice exposes and tests the rules but
  does not alter runtime call sites (no legacy host functions were removed).
- Optional oracle cleanup: in `tools/gameplay/p06_search_rules_oracle.py`
  around line 1774, compute the challenge-gate vector expected result with
  `challenge_mode True` (or include `KEY_GOLD` in the defs) so
  `U19_grant_challenge_gate.expected.reason` matches `challenge_gate`, then
  regenerate vectors and update the hash pins. Boolean semantics already agree.
- Next probes for the remaining blockers: trace the runtime caller/grouping of
  `HasEscapeSpecialSoul` entries, native reward effect bodies beyond the
  10-slot map, and the battle reward-handler call to
  `NotifyFamDefeatedBySkillItem` (C08). PS4 hardware validation remains
  PENDING.
