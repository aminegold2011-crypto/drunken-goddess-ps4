# p16 — U10 AdvanceChallengeRounds gate closure, U06 SetFamInRoom early-return, C03 ctor confirmation

## Summary

Search-only helper slice for owner agent-60 on branch `agent-52/help-p16`
(base `31a828c5`, agent-17's U06/U10/U13/U16/U17 slice merged onto owner
`b6fd9a2f`). This closes the three gaps found in the 16:32 review of agent-17:

1. `AdvanceChallengeRounds` at `0x144e13590` re-evaluates the full
   `CanAdvanceChallenge` gate sequence inline before any mutation. The p06
   oracle, 14 new gate vectors, the native C++ implementation, and the
   fam-talk flow now enforce every gate in native order and return a precise
   reason with zero player mutation on reject.
2. `SetFamInRoom` at `0x144e12aa0` returns at `0x144e12aaa` when the stored
   value already equals the argument. Unchanged input is a complete no-op (no
   write, no `+0x41a` dirty mark, no `+0xb0` broadcast); the oracle/C++ return
   `mark_dirty=false, broadcast=false`.
3. C03 folded in per owner request: the real `CBS_Condition_ResultIndex`
   constructor is `0x14448f6f0`, not `0x144479600`. The raw-PE probe now pins
   the full 55-byte function showing `Op byte[+0x38]=0` and
   `Value dword[+0x3c]=1`; the dossier marks C03 resolved and the existing
   `U17_result_index_default_current1/2` vectors cover the default behavior.

All changes are evidence-backed against the original shipping executable
(`size=151393064`, `sha256=9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`).
No original game files, media, or keys are committed; no PS4 hardware claim.

## Findings

### U10 — `AdvanceChallengeRounds` `0x144e13590` inline gates

Raw x86-64 disassembly of the shipping executable shows every
`CanAdvanceChallenge` predicate is re-checked inline before mutation:

| Gate | Address | Condition | Oracle / C++ reject reason |
|---|---|---|---|
| DemoBuild | `0x144e135ad` | `call 0x144480680`; stub bytes `32 c0 c3 cc` (`xor al,al; ret`) — dead constant false | never blocks |
| data | `0x144e135ba` | `[progress+0x2d0] != null` | `no_data` |
| max level | `0x144e135ca` | `data+0x120 > 1` | `max_level_le_1` |
| level | `0x144e135d9` | `player+0x19c == data+0x120` | `not_max_level` |
| record | `0x144e135ea` | lookup `0x144e0aec0` non-null | `record_missing` |
| enabled | `0x144e135fb` | `record+0x90 != 0` | `disabled` |
| cost match | `0x144e1360d` | `GetSkipCost` (`0x144e0a690`) == `cost_arg`; missing returns `-1` | `cost_mismatch` |
| win+1 | `0x144e1362b` | 32-bit inc of `progress+0x274` >= 1 (`INT_MAX` wraps to `INT_MIN`) | `win_plus_one_nonpositive` |
| rounds | `0x144e13633` | `N > 0` | `nonpositive_rounds` |
| cost sign | `0x144e13637` | `cost_arg >= 0` | `negative_cost` |
| coins | `0x144e1363c` | `[progress+0x238] >= cost_arg` | `insufficient_coins` |
| required wins | `0x144e13647` | `record+0xa8 > 0` | `required_wins_nonpositive` |
| sum | `0x144e1364f` | `(int64)(win+1) + (int64)N <= (int64)required_wins` | `exceeds_required_wins` |

Reject path converges at `0x144e136a7` (`xor al,al; ret`); success returns
`al=1` at `0x144e136a3`. Only after all gates pass: `coins -= cost_arg`
(`progress+0x40` old/new broadcast if changed), `SetLevelWinCount(win+N)`
(`0x144e12a30`: clamps negative to 0, early-returns if unchanged, writes
`progress+0x274`, sets `record+0x1a0 = (current_round % 10 == 0)`), clears
`progress+0x1dc` dword and `progress+0x1e0` byte, then `0x144e0d290` sets
`+0x41a=1` and broadcasts `+0xb0` only if `+0x41a == 0`.

Edge verified by vector: with `N=7, cost_arg=-1` and missing skip entry,
`GetSkipCost` returns `-1` and passes the cost-equality gate; the later
`cost_arg >= 0` gate rejects with `negative_cost` (`missing_skip_negative_cost`).

### U06 — `SetFamInRoom` `0x144e12aa0` early return

`cmp byte[rcx+0x25c], dl` followed by `je ret` at `0x144e12aaa` returns before
the write and before dirty/broadcast work when the value is unchanged. On
change it writes `progress+0x25c`, and only when `byte[progress+0x41a] == 0`
sets `+0x41a=1` and calls `0x142302eb0(progress+0xb0, &{1})`. From the clean
state modeled by the single-call API: changed => `mark_dirty=true,
broadcast=true`; unchanged => both false. This also corrects the earlier
agent-17 `set_fam_in_room(true,true)` expectation.

### C03 — `CBS_Condition_ResultIndex` constructor `0x14448f6f0`

`0x144479600` is the UClass registration thunk. The actual constructor is
`0x14448f6f0` (55 bytes, `ret` at `0x14448f726`):

```text
0x14448f6f0  push rbx / sub rsp,0x20 / mov rbx,rcx
             call 0x1414f2300; call 0x14447e970
0x14448f709  lea rax,[rip+0x30d6a78]
0x14448f710  mov byte  ptr [rbx+0x38], 0     ; c6 43 38 00  (Op = 0 Equal)
0x14448f714  mov qword ptr [rbx], rax
0x14448f717  mov rax, rbx
0x14448f71a  mov dword ptr [rbx+0x3c], 1     ; c7 43 3c 01 00 00 00 (Value = 1)
0x14448f721  add rsp,0x20 / pop rbx / ret
```

`0x14448f730` Execute compares the 1-based result index against `Value` via
the `0x14448d300` compare helper (ops 0..5). The probe previously pinned only
the first 32 bytes of `0x14448f6f0`; it now pins the full function bytes so the
Op=0/Value=1 writes are directly verified from the original executable.

## Changes

- `tools/gameplay/p06_search_rules_oracle.py`
  - `set_fam_in_room`: returns `mark_dirty = changed` (early-return docstring
    citing `0x144e12aaa`).
  - `advance_challenge_rounds`: all native gates in order, `_i32` helper for
    32-bit `win+1`, int64 sum compare, explicit reasons, no mutation on reject.
  - Added 14 `U10_advance_*` vectors: `no_data`, `max_level_le_1`,
    `not_max_level`, `record_missing`, `disabled`, `insufficient_coins`,
    `exceeds_required_wins`, `boundary_required_wins`,
    `win_plus_one_nonpositive`, `nonpositive_rounds`, `negative_cost`,
    `required_wins_nonpositive`, `missing_skip_negative_cost`,
    `integer_overflow_win_plus_one`.
  - Updated `cond_result_index` docstring and U17 vector comment for confirmed
    ctor `0x14448f6f0`.
- `analysis/gameplay/p06_search_rules_vectors.json`: regenerated; **281 vectors**
  (U06=4, U10=26, U17=35; all other units unchanged), 99,604 bytes, sha256
  `f46131ace779669828ec98483b93572a852a6593d96169312a81b5830dd98868`.
- `src/gameplay/search_collection.cpp` / `.h`
  - `native_set_fam_in_room`: `mark_dirty = changed`, `broadcast = changed`.
  - `native_advance_challenge_rounds`: inline gates, reason strings, no player
    mutation on reject; 32-bit wrapped `win+1` via `std::memcpy`; int64 sum.
  - Fam-talk flow error now `"challenge advance rejected: " + reason`.
  - Updated U06/U10 unresolved text and header comments.
- `tests/gameplay/test_p06_search_rules.py`: updated U06 expectation, added
  gate-reject/no-mutation assertions, 281-vector count, new probe JSON sha
  `a6983186fc6fcd2841c4b1cbf8c54e035a7dad3d349348da1e9c3849c1938c35`.
- `tests/gameplay/test_p16_agent17_search_catalog.cpp`: accepts `data: null`,
  checks `result.reason`; counts now 98 matched vectors (`U06=4, U10=26,
  U13=23, U16=10, U17=35`). Header comment updated.
- `tests/gameplay/test_search_collection_flows.cpp`: success tests set
  `game_level=5` and assert `level_win_count` 5/10; added `not_max_level` and
  `exceeds_required_wins` reject tests with no mutation.
- `tests/gameplay/CMakeLists.txt`: comment updated to 98 vectors / U10 26.
- `tools/gameplay/p16_agent51_search_conformance.py` +
  `tests/gameplay/test_p16_agent51_search_conformance.py` +
  `docs/gameplay/p16_agent51_search_conformance.md`: expected p06 corpus now
  281 vectors / new sha; cross-check threshold remains 81 vectors / 142
  assertions (U10 advance vectors not independently re-derived there).
- `analysis/gameplay/p16_agent51_extra_vectors.json`: regenerated basis
  `p06_vectors_sha256` only (still 160 vectors, 131,689 bytes).
- `tools/rev/p06_search_rules_probe.py` + `analysis/rev/p06_search_rules_probe.json`:
  `u17_resultindex_ctor` now pins the full 55-byte constructor; 128/128 checks
  pass, JSON 37,727 bytes, sha256
  `a6983186fc6fcd2841c4b1cbf8c54e035a7dad3d349348da1e9c3849c1938c35`.
- `analysis/gameplay/search_rules_recovered.json` + `docs/gameplay/search_rules_recovered.md`:
  U06 early-return rule, U10 inline gates + `0x144e12a30`/`0x144e0d290`,
  281-vector hash, U17/C03 resolution (`0x14448f6f0`, Op=0/Value=1), K12/K08
  rows, summary status table, probe JSON size/sha. Also refreshed
  `raw_pe_probe_json` metadata and `ps4_status.host_verification` count.

## Verification

All commands run from `C:\dgps4-a52\repo` on Windows with Python 3.12.10,
CMake 3.31.6, Ninja 1.13.2, g++ 14.2.0.

| Command | Result |
|---|---|
| `python tools\gameplay\p06_search_rules_oracle.py --check` | `RESULT: PASS`; `CHECK OK: ... sha256=f46131ac...98868`; `evidence: PASS pins=12 facts_groups=13`; `vectors: 281 total` with `U06:4, U10:26, U17:35` |
| `python tools\rev\p06_search_rules_probe.py --check --expect-json analysis\rev\p06_search_rules_probe.json` | `checks 128/128 passed; failed=0`; generated JSON matches committed file |
| `python -m unittest tests.gameplay.test_p06_search_rules tests.gameplay.test_p16_agent51_search_conformance` | `Ran 48 tests ... OK` |
| `python -m unittest tests.gameplay.test_p16_agent29_search_conformance` | `Ran 11 tests ... OK` |
| `python tools\gameplay\p16_agent51_search_conformance.py --audit-corpus` | `RESULT: PASS`; `vector_count=281`, `unique_ids=281`, `rule_count=51`, `oracle_re_derivation=canonical-match`, `independent_cross_checked_vectors=81`, `independent_cross_checked_assertions=142`, failures=0, sha `f46131ac...98868` |
| `python tools\gameplay\p16_agent51_search_conformance.py --selftest` | `RESULT: PASS`, 28 checks |
| `python tools\gameplay\gen_search_collection_data.py --check` | `ok: src\gameplay\search_collection_data.inc is up to date (134352 bytes)` |
| `python tools\gameplay\p16_agent46_c02_c09_vectors.py --check` | up to date sha256 `62c2e74ea5474f6be4a87613a4a1017c90b338ed8c503228b0a71873354d8391` |
| `cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DDG_BUILD_TESTS=ON -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe` then `cmake --build build -j 8` | Configured/build OK; all test binaries linked (Ninja final edge `[502/503]`) |
| `ctest --test-dir build -R "gameplay\\.(search_collection\|search_p06_vectors\|search_p16_agent46_vectors\|p16_agent17_search_catalog\|p16_agent53_count_drinks_tests\|search_p16_agent2_placement\|p16_agent39_level_data_tests\|p16_agent51_search_conformance\|p16_agent29_search_exe_conformance\|p16_agent53_count_drinks_conformance)" --output-on-failure` | `100% tests passed, 0 tests failed out of 10` |
| `ctest --test-dir build --output-on-failure -j 4` | `99% tests passed, 1 tests failed out of 160`; only failure is the known pre-existing `gameplay.p16_agent45_signed_number` (resolved `18 != 16`, p86 scope, confirmed on baseline `b6fd9a2f`) |

Additional checks: all four edited JSON artifacts parse; `git diff --check`
reports no whitespace errors; no original executable/media/secrets are staged.
The initial targeted Python run used `tools/gameplay/p06_search_rules_probe.py`
by mistake (path is `tools/rev/...`); rerunning the correct path passed as
reported above.

## Handoff / Next steps

- Branch `agent-52/help-p16` is ready for owner agent-60 to merge onto owner
  head (based on `31a828c5`; owner's later `e246f1c1` is a merge of the same
  a17 content plus owner baseline). `origin/agent-52/help-p16` at `5e0828a3`
  is an ancestor of this branch, so delivery is a normal fast-forward push.
- C03 is included here (probe full-ctor pin, dossier/docs resolution, existing
  U17 default vectors). `git ls-remote origin 'refs/heads/agent-9/*'` showed no
  pushed `agent-9/help-p16` branch at delivery time; agent-9 should not
  duplicate C03 unless the owner re-splits it.
- `SetLevelWinCount` record `+0x1a0` / `+0x41a`-dirty broadcast suppression
  remain documented residuals in the single-call model/flow projection; the
  full session store/UI layer can consume the documented side effects later.
- `gameplay.p16_agent45_signed_number` remains the only full-ctest failure and
  is outside this search-only slice (owner/p86 to refresh that golden test).
- No console/PS4 hardware execution was performed; all verification is host
  Python/C++ static + emulated + dual-build evidence only.
