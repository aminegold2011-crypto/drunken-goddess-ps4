# fix12 agent-24 round 2 — p16 agent-38 head-to-head audit and unification

Branches compared (both based on fix12 candidate trees carrying the p16 agent-38
separate parity corpus; files compared directly by `git checkout` / `git show`):

- `a24-r1` = `origin/agent-24/help-fix12` @ `a9d1d9c7` (my round-1 fix)
- `a36`    = `origin/agent-36/help-fix12` @ `25eabc44` (agent-36 port of a29 fix subset)

## Files in the p16 slice (7 files)

| file | a24-r1 vs a36 | unified decision |
|---|---|---|
| `tools/parity/p16_agent38_emit.py` | different fixture: a24-r1 `required_wins=20` + unconditional score events (77 records); a36 `required_wins=10` + loop with conditional score on `ok` (75 records) | adopted a36 (exercises live success AND recovered `exceeds_required_wins` rejection; guarded score emission matches the mutating p06 oracle) |
| `tools/parity/p16_agent38_goldens/p16_agent38_search_flow.jsonl` | 77 vs 75 records, different hashes | adopted a36, regenerated deterministically |
| `tools/parity/p16_agent38_goldens/p16_agent38_fam_flow.jsonl` | identical (both D1 golden `new_cached_max` 0/0/0) | identical |
| `tools/parity/p16_agent38_goldens/p16_agent38_scoring_flow.jsonl` | identical | identical |
| `tools/parity/p16_agent38_manifest.json` | different search entry size/hash/count | adopted a36 |
| `tests/parity/test_p16_agent38_parity.py` | pins differ; a36 asserts `["cost_mismatch","","exceeds_required_wins"]` on `[False,True,False]` and manifest sha256 `15fc9611...` | adopted a36 + kept verification via new gate-table test |
| `tests/parity/test_p16_agent38_host.py` | `compared_record_pairs` 76 (a24) vs 74 (a36) | adopted a36 |
| `tools/parity/p16_agent38_host.cpp` | both added the recovered `0x144e13590` gates; both had fidelity gaps | adopted a36 host + fixed its 5 oracle divergences (below) |

## Challenger outcome — host `advance_challenge_rounds` vs p06 oracle

Harness: 24 gate cases against the real `p16_agent38_host.cpp` translation unit
linked with the recovered C++ runtimes (`search_collection.cpp`,
`scoring_recovered.cpp`, `fam_skill_runtime.cpp`, `data/json.cpp`), compared to
`tools/gameplay/p06_search_rules_oracle.py`.

- a36 host (`25eabc44`): **5 / 24 mismatches**
  - `no_data`: host `max_level_le_1` vs oracle `no_data` (gate ordering on absent data)
  - `missing_option_cost_minus1`, `empty_options_present_cost_minus1`,
    `option_negative_cost_match`: host `cost_mismatch` vs oracle `negative_cost`
    (native `0x144e13612` compares raw `GetSkipCost` result with `cost_arg`; for a
    missing option `GetSkipCost` returns `-1` at `0x144e0a6cd`, so `cost_arg=-1`
    passes that compare and is rejected later at `0x144e13637` as negative cost)
  - `empty_options_present_default_5`: host **accepted** (`ok=true`) vs oracle
    `cost_mismatch` (present-but-empty `skip_options` must not fall back to the
    p06 absent-key default table)
- a24-r1 host (`a9d1d9c7`): **2 / 24 mismatches** (`no_data` reason;
  `empty_options_present_default_5` accepted) — it got the raw-compare/negative-cost
  ordering right, but had the same empty-present-map bug and no `no_data` modelling.

## Unified fix (this branch)

Took a36's p16 file set, then in `p16_agent38_host.cpp`:

1. `ChallengeRecord.has_skip_options` distinguishes absent key (p06 default table
   `{5:400, 10:800}`) from present-but-empty map (native `GetSkipCost`
   `0x144e0a690` walks `+0x40/+0x48` and returns `-1` at `0x144e0a6cd`).
2. `advance_challenge_rounds` takes `const ChallengeData*` so `nullptr` maps to
   `no_data` (checked first), matching the p06 oracle.
3. Cost gate uses only the raw compare `lookup != cost_arg -> cost_mismatch`;
   negativity is rejected at the later `0x144e13637` gate as `negative_cost`.
4. Existing host fixture stays `required_wins=10` so the golden still covers
   success + `exceeds_required_wins`.

Added `tests/parity/test_p16_agent38_gates.py`: compiles the real host TU with the
recovered C++ runtimes and checks 26 gate cases (`0x144e13590` full gate table incl.
empty-present vs absent options, negative-cost ordering, i32 `win+1` wrap, exact
boundary `(5+1)+5 == 11 <= 11`, no mutation on every reject) against the p06
oracle. Result: **0 / 26 mismatches**.

## Original-exe anchors (local original cache now present)

- exe: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
- sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, 151,393,064 bytes
- ImageBase `0x140000000`
- `0x144e13590..0x144e136bd` and `0x144e0a690..0x144e0a6e0` disassembly:
  `exe_0x144e13590_0x144e0a690_disasm.txt`
- key bytes verified: `0x144e13612 3bc70f858d` (`cmp eax, edi` raw cost compare),
  `0x144e13635 85ff786e` (`test edi,edi; js` negative cost), `0x144e1363e`
  (`movsxd` coins gate), `0x144e13649 4963c94803cd483bca7f53` (`(int64)(win+1)+N <= required`),
  `0x144e136a7 32c0` (`xor al,al` reject return), `0x144e0a6cd b8ffffffff` (`mov eax,-1` missing option).

See `gate_table_oracle_vs_hosts.json` for the full case table and before/after results.
