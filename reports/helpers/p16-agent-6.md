# p16 — agent-6 independent search runtime parity / fixture check

## Summary

Independent differential parity harness for the merged search runtime at owner
head `origin/agent-60/p16` @ `c59f5fa88b7e87ea91b9c276bf6c15b3c29a36f8`
(branch `agent-6/help-p16`). The harness adds no expectations to the runtime
under test: a standalone C++ probe calls only public recovered-runtime APIs and
dumps raw observed values; a separate Python model in `tools/gameplay/` computes
expected values from the p06 oracle helpers, recovered rule docs, the 29-byte
enum evidence table and cooked data under `analysis/gameplay/extracted/data/`.

Result: **1284 compared items across 13 sections; 1279 match, 5 mismatch.**
All 5 mismatches are the same real edge-case defect in
`native_can_advance_challenge` (`src/gameplay/search_collection.cpp:1535` and
`:1539`) when `win_count` is near `INT_MAX`. Every other section — catalog
challenge data, U06, U17 (all 5 condition kinds × 3 shapes × 8 ops),
U02 synthetic draw, `SearchRuntime::import_profile` placement (28 profiles),
all flow APIs (185 cases) and U10 lookup/skip/advance — matches exactly.

## Findings

### Confirmed: `native_can_advance_challenge` overflows at high `win_count`

`native_can_advance_challenge` computes:

- L1535 `if (win + 1 < 1) return false;`
- L1539 `if ((win + 1) + rounds > required_wins) return false;`

Both expressions use signed 32-bit `int`. With the Release build
(`g++ 14.2.0 -O2`, Ninja `build-a6`), the library object disassembly
(`objdump -d -C build-a6/lib/libdg_search_collection.a`, symbol
`native_can_advance_challenge` at object offset `0x8480`) shows:

```asm
8532: mov    0x4(%r11),%ecx        ; win_count
8536: test   %r8d,%r8d             ; rounds <= 0 ?
8539: setle  %r9b
853d: mov    %ecx,%edx
853f: shr    $0x1f,%edx            ; win_count sign bit (win < 0), NOT win+1 < 1
8542: or     %dl,%r9b
8545: jne    8568                  ; fail
...
8555: lea    0x1(%rcx,%r8,1),%edx  ; 32-bit (win + 1 + rounds) with wrap
855a: cmp    %edx,%eax             ; required_wins >= wrapped sum
855c: setge  %r9b
```

The compiler legally folded `win + 1 < 1` to `win < 0` under the
no-signed-overflow assumption, so `win_count = 2147483647` passes the
`win+1>=1` gate instead of failing. Separately, the 32-bit `lea` wraps the sum
negative for `win_count` in `2147483642..2147483647`, so the final
`required_wins >= sum` check succeeds. Probe-observed results vs expected
(p06 oracle `can_advance_challenge`, unbounded arithmetic; `required_wins` is
10 or `INT_MAX`, rounds 5, cost 400, coins 1000):

| case | win_count | actual C++ | expected |
|---|---:|---|---|
| `ca_win_intmax` | 2147483647 | true | false |
| `ca_win_intmax_reqmax` | 2147483647 | true | false |
| `ca_win_intmax_minus1` | 2147483646 | true | false |
| `ca_win_intmax_minus1_reqmax` | 2147483646 | true | false |
| `ca_win_intmax_minus5` | 2147483642 | true | false |
| `ca_win_intmax_minus6` (boundary) | 2147483641 | false | false |

The same file's `native_advance_challenge_rounds` (L1543+) already does explicit
32-bit wrap for `win+1` (L1590-1595) and a 64-bit sum (L1615). All 33 advance
vectors, including `win_count = 2147483647`, `2147483646`, `2147483642` and
`2147483641`, match the oracle (`win_plus_one_nonpositive` for `INT_MAX`,
`exceeds_required_wins` for the others). Thus `can_advance` returns true in
cases where `advance` rejects, and it disagrees with the p06 oracle.

Recommended owner fix (not made here; helper branch is additive only): in
`native_can_advance_challenge`, mirror `native_advance_challenge_rounds` —
compute `win_plus_one` via `uint32_t` wrap + `memcpy` to `int`, reject
`win_plus_one < 1`, and compare `static_cast<long long>(win_plus_one) + rounds`
against `required_wins`. If the original exe's `0x144e08170` gate is later
proven to use a 32-bit wrapped compare, then the p06 oracle/vectors should be
updated instead; the C++ code still needs explicit unsigned arithmetic to avoid
signed-overflow UB either way.

### All other parity slices PASS

- U06: propertyless default true; 4 bool-write combos; 2 player writes.
- U10: 17 skip-cost (ctor defaults 5→400/10→800, explicit arrays, numeric-keyed
  objects, explicit `has_skip_options=false`, duplicates, negative cost),
  13 lookup-cost, 35 can-advance (5 mismatches above, 30 match), 33 advance
  outcomes covering all 13 rejection reasons and successes.
- U17/C03: 100 compare vectors (ops 0..5, invalid -1/6/100/INT_MIN, INT
  extremes) and 840 condition vectors (5 kinds × 3 property shapes × 8 ops × 7
  current/value pairs) all match.
- U02 draw: 20 fixtures covering pass-1 AppearOn modes for `param3_byte==0`
  (modes 1/2) and `!=0` (modes 0/2), single vs multi-byte RNG selection,
  assigned-byte exclusion, dedupe/zero filtering, forward Fisher-Yates, challenge
  shortcut / `progress_present` / `flag_satisfied` / soul-count / special-drink
  eligibility gates, grouped category-A pools (equal nonzero keys merge; max
  weight), weighted category-B pool, clamp of `limit`/`weight_cap` (negative,
  >100), seeds 0/1/0xFFFFFFFF/0x80000000, `param3_byte=256` wrap, empty pools
  still consuming Fisher-Yates RNG. Exact final LCG state and record order match.
- Placement: 28 `SearchRuntime::import_profile` profiles over levels 0..6,
  phases 0..99, seeds including the default `0x5245475231380001`, in-progress
  lose/win flags, guaranteed Gold01/Silver01 at WallMirror, Lose-only Ice01-03
  at ToiletMirror, acquired soul counts and required-soul chains, unlocked drink
  token parsing. `regenerated=true` and assignments match exactly. (Probe input
  passes seed as a decimal string because the probe JSON number parser is
  `double`; a JSON number above 2^53 would lose the low bit. String input uses
  `stoull` and tests the exact seed 0x5245475231380001.)
- Flows: 185 cases over `choose_fam_room_door`, `choose_fam_room_exit`,
  `resolve_fam_room_documents`, `resolve_door_to_bar` (remain_life -3..100,
  trip_death, lose_search/last_result combinations, camera offset 10/50),
  `apply_challenge_mood`, `select_fam_talk_bgm`, `build_fam_talk_choices`
  (full 2^4 flag matrix), `execute_fam_talk_choice` (choices 0..8 incl. policy
  cost 400/800, insufficient coins, native rejection paths, success coin/win
  mutation, event counts, bar drink flags), `select_bar_talk_case` (challenge
  table level, normal levels 1..4, Memo010/SILVER key-item cases). All match.
- Catalog challenge: cooked `game_levels.json` `AdvanceCondition` derived
  records (levels 1..5 enabled, required_wins 0/0/3/3/99), lookup5=400 and
  lookup10=800 match.

## Changes

New files only on `agent-6/help-p16` (base `c59f5fa8`); no existing source,
tests, CMake, generated data, docs or other agents' reports were modified:

- `tests/gameplay/p16_agent6_search_parity_probe.cpp` — standalone JSON-in/
  JSON-out host probe (public APIs only; no expected-value logic).
- `tools/gameplay/p16_agent6_parity_model.py` — independent expected model for
  U06/U10/U17/catalog/U02 draw/placement derived from p06 oracle, cooked JSON,
  enum evidence and generator actor table.
- `tools/gameplay/p16_agent6_parity_flows.py` — independent expected model for
  the flow APIs.
- `tools/gameplay/p16_agent6_search_parity.py` — fixture generator, strict
  type-aware deep comparator, CLI (`--check`, `--fixtures`, `--probe`,
  `--write-evidence`, `--json`); exits 0 match / 1 mismatch / 2 harness error.
- `analysis/gameplay/p16_agent6_search_parity_results.json` — deterministic
  evidence: 1284 items, 5 mismatches, result FAIL, probe/input/output sha256.
- `reports/helpers/p16-agent-6.md` — this report.

## Verification

Environment: Windows RDP agent-6, `C:\mingw64\bin\g++.exe` 14.2.0, CMake
3.31.6, Python 3.12.10, Ninja build `build-a6` from `c59f5fa8`.

Baseline at `c59f5fa8`:

```powershell
ctest --test-dir build-a6 --output-on-failure
# 100% tests passed, 0 tests failed out of 162 (23.88 sec)

python repo\tools\gameplay\p06_search_rules_oracle.py --check
# CHECK OK: analysis/gameplay/p06_search_rules_vectors.json
# sha256=f46131ace779669828ec98483b93572a852a6593d96169312a81b5830dd98868
# vectors: 281 total by_u={... U02:32,U06:4,U10:26,U17:35 ...}; RESULT: PASS

python repo\tools\gameplay\gen_search_collection_data.py --check
# ok: src\gameplay\search_collection_data.inc is up to date (134499 bytes)
```

Probe compile:

```powershell
C:\mingw64\bin\g++.exe -std=c++17 -O2 `
  -Irepo/src -Irepo/src/save/include -Irepo/src/gameplay `
  repo/tests/gameplay/p16_agent6_search_parity_probe.cpp `
  -Lbuild-a6/lib -ldg_search_runtime -ldg_search_native_placement `
  -ldg_search_p16_agent39 -ldg_search_collection -ldg_save `
  -ldg_gameplay_data -lwinmm -o build-a6/bin/p16_agent6_search_parity_probe.exe
```

(exit 0; probe binary sha256
`a40f249433136aefb40b2062e2b91a29de21e1d357409e6cb8267d98dd4c4285`).

Parity run:

```powershell
python repo\tools\gameplay\p16_agent6_search_parity.py --check `
  --probe build-a6\bin\p16_agent6_search_parity_probe.exe `
  --write-evidence repo\analysis\gameplay\p16_agent6_search_parity_results.json
```

Observed (exit 1 because of the 5 real mismatches):

```text
inputs: sha256=7db13c19cf635c7f587ea08d0ad64a7b5a64d84d75bd56acfd4fdb93d9000ba9
output: sha256=ba3c4cead74942cc483bd4f5083e1320cfb9414ddb65d3432dbf158e317c9135
  catalog_challenge: PASS items=6 mismatches=0
  flows: PASS items=185 mismatches=0
  placement: PASS items=28 mismatches=0
  u02_draw: PASS items=20 mismatches=0
  u06_bool_writes: PASS items=4 mismatches=0
  u06_player_writes: PASS items=2 mismatches=0
  u06_propertyless: PASS items=1 mismatches=0
  u10_advances: PASS items=33 mismatches=0
  u10_can_advance: FAIL items=35 mismatches=5
  u10_lookup_costs: PASS items=13 mismatches=0
  u10_skip_costs: PASS items=17 mismatches=0
  u17_compare: PASS items=100 mismatches=0
  u17_conds: PASS items=840 mismatches=0
total_items=1284 mismatches=5
RESULT: FAIL
```

Mismatch paths: `u10_can_advance[12]`, `[13]`, `[14]`, `[15]`, `[16]` (all
expected false, actual true; see table above). No other mismatch or missing/
unexpected section was reported.

## Handoff / Next steps

1. Owner: fix `native_can_advance_challenge` (L1535/L1539) using explicit
   32-bit wrap for `win+1` and a 64-bit sum, matching
   `native_advance_challenge_rounds` and the p06 oracle; or if original-exe
   evidence at `0x144e08170` proves 32-bit wrapped compare, update the oracle
   and vectors and document the divergence. A one-line helper rerun after the
   fix should show `RESULT: PASS` with 0/1284 mismatches.
2. Owner may optionally raise the probe input seed from decimal string to
   proper `uint64` JSON parsing in future probes; the harness already avoids
   the `double` precision trap by passing placement seeds as strings.
3. No runtime files were modified by this helper branch; it is additive and
   ready for the owner to cherry-pick/merge the harness for regression runs.
