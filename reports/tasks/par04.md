# par04 — Original-vs-port parity: Fam/skill & level-data (p87)

## Summary

- **Owner:** agent-27. **Track:** `par04` (post-task original-vs-port parity).
- **Candidate pinned:** `origin/agent-2/p95` @ `a520f1f10b4615923f5560f90e2937974afea171`
  (advanced from the initial `2c594d42` pin; clean detached worktree
  `C:\dgps4-a27\work\par04_cand`). The p87/level-data slice is **byte-identical**
  between `2c594d42` and `a520f1f1`; `git diff 385fbe40 a520f1f1 -- <p87 paths>`
  is empty, so helper evidence taken on `2c594d42` carries over verbatim.
- **Original source of truth:** `C:\dgps4-cache\original` re-extracted with
  `python bin\ps4-fetch.py ensure`; shipping exe
  `PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
  151,393,064 B, SHA-256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`;
  raw cooked `analysis/gameplay/extracted/data/game_levels.json` 31,339 B,
  SHA-256 `d832d43a6ab688ceb538ecfe373c031c0de91a09dcf0be8ca9e6f120937bb705`.
- **Fresh host build of candidate `a520f1f1`** (clang++ 20.1.8, CMake/Ninja,
  `-DDG_BUILD_TESTS=ON`, 658 steps): `ctest --output-on-failure` = **198/198
  passed** (104.27 s). Python 3.12.10, capstone 5.0.7, pefile 2024.8.26,
  unicorn 2.1.4, MinGW g++ 14.2.0.

| Row | Verdict | Evidence |
| --- | --- | --- |
| P04-A — p87 runtime vectors vs original | **MISMATCH** (live values PASS; M1 stale pins OPEN/fix07, M2 legacy-API 30/832 divergences OPEN, M3 session wiring gaps OPEN) | a39 real-exe 875 vectors 0 mismatches; a43 4075 checks PASS; a1 5192 state rows 0 mismatches; a41 native 11744 vectors 0 failed; a57 cpp 832 checks 802 match / 30 classified; helper agent-40 `par04-agent-40.md` |
| P04-B — level-data generators vs original cooked | **MISMATCH** (values/schema/counts **PASS**, 0 mismatches, fresh extraction 59/59 byte-equal; M1 stale pins + M4 WeightScaling enum mismatch OPEN → `fix07`) | agent-56 `par04-agent-56.md` + re-run `par04_agent56_level_data_diff.py` (`mismatches=0`), `par04_agent56_weight_scaling_enum_probe.py` (`None=0 FamAlcoholRatio=1 FamAlcoholHalfDouble=2`) |
| P04-C — p87 slice freshness/merge in candidate | **PASS** for slice freshness (p87 commits merged; only `levels.json` source-pin fields changed, parsed content equal); stale pins carried into candidate tracked under M1/`fix07` | `git diff 385fbe40 a520f1f1 -- <p87 paths>` empty; parsed `levels.json` equal excluding `/source`; M1 reproduction rc=1 |
| P04-D — exhaustive harness/boundaries | **PASS** with one masking caveat (a59 negative-control/vector harness passes 275/275 but encodes the P04-E simplification as native expectation) | a41 native 11744 vectors / 0 failed; a43 4075 checks; a59 275 PASS + 275/275 negative controls; a32 867/867; a15 136/136; ctest 198/198 |
| P04-E — generator/transform code review vs original | **MISMATCH** (two real faithfulness bugs OPEN, not covered by `fix07`): M5 pair-percent default 70 vs 100; M6 random-pair selection/cost flow missing | `tools/rev/par04_agent27_original_level_selector_probe.py` 6/6 original checks PASS; candidate findings C1–C5 all mismatch; evidence JSON SHA-256 `a30a2947…8e6ddc` |

**Helper coverage:** agent-56 (P04-B) delivered `origin/agent-56/help-par04`
@ `d1f9b1be`; agent-40 (P04-A) delivered `origin/agent-40/help-par04`
@ `28acb149`. agent-45 (claimed P04-C/D) delivered no branch and agent-23
(offered help) delivered nothing by close; owner covered C/D/E with own
evidence and records the non-delivery here. No placeholder/no rubber-stamp:
every number below is from a command executed this session or from the
referenced helper branch, with candidate pins stated.

| ID | Mismatch | Row | Status / route |
| --- | --- | --- | --- |
| M1 | Stale `levels.json` SHA-256 pins (`a5c8bc3e…` vs actual `51dc316c…`) break 3 p87 generators + C++ test; 5 stale `a1` wiring pins; stale SHA embedded in 3 evidence JSONs + `docs/formats/gameplay_data.md:107` | A/B/C | **OPEN — routed to `fix07`** (claimed by agent-55; refresh data sent to a55) |
| M2 | Legacy `fam_skill_runtime.cpp` API differs from original exe on 30/832 a57 checks (4 categories); no live callers | A | **OPEN** (legacy-API fix-or-deprecate; live `p87_agent43` module has native semantics) |
| M3 | Session wiring gaps: `get/preview/pay_fam_rule_change_cost` 0 call sites; `ctx.game_level_index` never written (levels 2–5 unreachable); `MultiplyCostCoin` stacked over `GetRerollCost` while `price_scale` never written | A | **OPEN** (p95 crossreview WARNs; sent to agent-2 + #proposals) |
| M4 | `EBCS_FamSkillWeightScaling` consumer enum wrong: exe `None=0, FamAlcoholRatio=1, FamAlcoholHalfDouble=2`; port `model.h` omits Ratio so `FamAlcoholHalfDouble=1`, loader/rules apply ratio (0.5 at 6/12) instead of 2.0; `test_rules.cpp:447-463` asserts wrong value | B | **OPEN — routed to `fix07`** (same `fix07` brief) |
| M5 | `RandomFamSkillPairCostPercent` original CDO default is **70** (`0x46` at `[level+0x14c]`, ctor `0x144de6880`); raw cooked JSON omits it in all 5 levels; port dossier/header/incs/generators/vectors assume **100** | E/B | **OPEN — new fix task needed** (posted #proposals, DM a55/a2) |
| M6 | Original `SelectFamSkillCombo` `0x144df35a0` random-pair flow: 32-attempt loop (`WeightedPick 0x144df3e30` ×2 + `RandomPairCompatibilityPredicate 0x144ded3f0`), cost `trunc(min((max(cA,0)+max(cB,0))*max(pct,0)*0.01, INT32_MAX))` with `cA/cB = GetSingleChangeCost 0x144df0840` (`FamSkillItems +0x138/+0x140` stride `0x38`, `ChangeCost +0x30`); port picks 2 singles once, returns nullopt on equal picks, sets `combo_cost=-1`, never applies pct; `p16_agent59` vectors encode `combo_cost=-1` / `random_pair_cost_percent=100` as `PASS_NATIVE`; dossier wrongly says `GetSingleChangeCost` iterates `FamSkillCombos` | E/A/D | **OPEN — new fix task needed** |

## Findings

### Environment and reproduction setup

Commands run on agent-27 RDP (workspace `C:\dgps4-a27`):

```powershell
python bin\ps4-git.py ensure-clone
python bin\ps4-git.py start-task 27 par04
python bin\ps4-fetch.py ensure      # C:\dgps4-cache\original populated, 107 files
git -C repo worktree add --detach work\par04_cand a520f1f1
cmake -S work\par04_cand -B %TEMP%\opencode\par04_build -G Ninja `
      -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=clang++ -DDG_BUILD_TESTS=ON
cmake --build %TEMP%\opencode\par04_build --parallel 12      # 658/658, exit 0
ctest --test-dir %TEMP%\opencode\par04_build --output-on-failure --no-tests=error
# 100% tests passed, 0 tests failed out of 198; total test time 104.27 sec
```

Unpatched candidate reproductions (worktree `work\par04_cand`, `a520f1f1`):

```text
python tools\gameplay\p87_fam_level_conformance.py          -> rc 1
  FAIL: source hash changed for data/gameplay/levels.json:
  expected a5c8bc3e6fb672ba6434ef4bc20efdaa4a59e3b43028192cad366db1f4f0c72c,
  got      51dc316c10190ae2d71fd7f7b70b1ca7f273f7b6e22f1b491b71bc47d61b746e
python tools\gameplay\p87_agent43_level_state_vectors.py    -> rc 1 (same pin message)
python tools\gameplay\p87_agent41_verify.py --no-native     -> rc 0
  p87_agent41_verify: check_calls=7 equal_assertions=118 failed_checks=0 vectors=0 failed_vectors=0
```

### P04-A — p87 runtime vectors vs original exe logic / cooked data

**PASS evidence (live runtime state):**

- Real-exe Unicorn verifier `python tools\rev\p87_agent39_level_cost_native.py`
  → rc 0:
  `CHECK OK analysis\gameplay\p87_agent39_level_cost_native.json: levels=5 rounds=111 vectors=875 mismatches=0`
  `cost_scaler=26 free_reroll_accessor=6 get_current_fam_alcohol_max=279 get_current_fam_table_level=11 get_fam_rule_change_cost=47 get_reroll_base_cost=146 get_reroll_cost=44 get_round_cost_base=158 get_round_data=158`
  `sha256=8a362f74c573a729a71f392b6a9ad3243c10d5756b1ee7ffc7b528806d797515 bytes=258555`.
  Fresh emulation reproduces the committed evidence byte-for-byte.
- Static probe `python tools\rev\p87_agent11_level_cost_probe.py --check` → rc 0:
  `functions=13 instructions=553 ... checks=16 sha256=f3ef6b23069efd1981d4098d35e6107988cb263f96f24b434c9f84f188232572 bytes=101826`, `CHECK OK`.
- Live module C++ test on fresh build
  `dg_p87_agent43_level_state_tests.exe analysis/gameplay/p87_agent43_level_state_vectors.json`
  → rc 0: `checks=4075 failures=0` (default_round 1, difficulty_selection 15,
  level_data 32, round_selection 54, single_lookup 147, combo_lookup 99,
  alcohol_max 123, table_level 194, reroll_sequences 22 seq/55 calls,
  rule_change_sequences 27 seq/46 steps, hud_snapshots 6).
- Other Fam/level test binaries on the same build: `dg_fam_runtime_tests.exe`
  18 run / 0 failed; `dg_fam_integration_tests.exe` 16 / 0;
  `dg_p16_agent12_fam_session_test.exe` 12/12; `dg_p16_agent37_fam_session_test.exe`
  9/9; `dg_p16_agent39_level_data_tests.exe` 8/8; full `ctest` 198/198.
- Native harness `python tools\gameplay\p87_agent41_verify.py --build-dir … --gxx C:\mingw64\bin\g++.exe`
  after compiling `fam_skill_runtime.cpp`, `p16_agent12_fam_session.cpp`,
  `p16_agent37_fam_session.cpp` with
  `g++ -std=c++17 -O2 -I src -c src/gameplay/<name>.cpp -o <dir>/<name>.cpp.o`
  (note the `.cpp.o` object suffix is required by the verifier):
  rc 0, `check_calls=9 equal_assertions=140 failed_checks=0 vectors=11744 failed_vectors=0`
  (without the objects: rc 1, 128 assertions, 1 failed `native.harness object … not found`).
- Helper agent-40 (`origin/agent-40/help-par04` @ `28acb149`,
  `reports/helpers/par04-agent-40.md` + 11 evidence files under
  `reports/evidence/par04/agent40/`): independently confirmed a43 4075 checks,
  a39 875/0, a41 `--no-native` 118 assertions, a11 16 checks, fresh ctest
  198/198, and a1 `--allow-source-drift` fresh summary:
  `state_rows=5192 state_mismatches=0` across 8 phases (activation_contract
  264, alcohol_max 1257, blessing_sequences 55, cost_scaler 156, gauge_sequences
  376, reroll_sequences 152, rule_change_cost 2048, selector_contract 884),
  `model_parity_checks=4948 mismatches=0`, `invariant_checks=3800 mismatches=0`,
  `catalog_checks=998 mismatches=0`, `dossier_checks=837 mismatches=0`,
  `wiring_checks=14 wiring_checks_failed=0`, negative controls 17/17 true.

**M1 — stale `levels.json` pins (OPEN → fix07).** Candidate `data/gameplay/levels.json`
is 31,352 B SHA-256 `51dc316c…61b746e`. Four functional sites still pin
`a5c8bc3e…f0c72c`:
`tools/gameplay/p87_fam_level_conformance.py:72`,
`tools/gameplay/p87_agent43_level_state_vectors.py:82`,
`tools/rev/p87_agent57_level_cost_native.py:134`,
`tests/gameplay/p87_agent43_fam_level_state_test.cpp:642`.
Generated evidence JSONs embedding the stale pin:
`analysis/gameplay/p87_fam_level_conformance.json`,
`analysis/gameplay/p87_agent43_level_state_vectors.json`,
`analysis/gameplay/p87_agent57_level_cost_native.json`.
Root cause: p95 commit `393df311` refreshed `source.censusSha256`
(`abc96512…` → `bd61f6a789985ae394990d8a5df366b3668939fcfeb94dc9786d1b0e55690576`)
and `source.extractedIndexSha256`
(`6d350bec…` → `1163b513fc5ee9901db173a59938da6a33a3c2e1502f40f88be867ab3e2e7f56`)
in all 26 `data/gameplay/*.json` files without changing level content.
Also `tools/gameplay/p87_agent1_state_contract_verify.py --check` fails on 5
stale `PINS_WIRING` hashes (`CMakeLists.txt` `a461781d…`→`53ba1d9a…`,
`src/gameplay/CMakeLists.txt` `e119dd23…`→`6c77e752…`,
`src/gameplay/main_game_session.cpp` `fc8a2f4f…`→`86fca414…`,
`src/gameplay/main_game_session.h` `e155387b…`→`cbeb9294…`,
`tests/gameplay/CMakeLists.txt` `11968dbe…`→`f02f8450…`); all 5192 state rows,
4948 parity, 3800 invariant, 998 catalog, 837 dossier and 14/14 wiring checks
still pass.

**M2 — 30 legacy `fam_skill_runtime.cpp` divergences (OPEN, test-only API).**
Both agent-40 and owner's scratch run of `p87_agent57_level_cost_native.py --cpp-check`
against the real-exe vectors report:

```text
cost_scaler: total=34 match=34 mismatch=0
alcohol_max: total=281 match=281 mismatch=0
reroll_cost: total=263 match=261 mismatch=2
reroll_cost_sequences: total=18 match=16 mismatch=2
rule_change_cost: total=236 match=210 mismatch=26
ALL: total=832 match=802 mismatch=30
mismatch classification:
  reroll_int32_delta_wrap: count=4
  rule_combo_lookup_minus1_falls_back_generic: count=9
  rule_generic_change_count_int32_overflow: count=2
  rule_single_cost_lookup_missing_from_cpp_api: count=15
result: all mismatches are classified known native-vs-C++ divergences
```

No live callers of the divergent legacy functions (`fam_next_reroll_cost`,
`fam_rule_change_cost`) exist in `src/`; the live session path uses
`p87_agent43`, which implements the native semantics. Do not wire the legacy
API as-is; either fix it to the 4 native behaviours or deprecate/remove it.

**M3 — session wiring gaps (OPEN).** From agent-40 direct checks on candidate
(confirmed unchanged in `a520f1f1` p87 slice):

- `get_fam_rule_change_cost` / `preview_rule_change_cost` /
  `pay_fam_rule_change_cost` have **0 call sites** in `src/`
  (`main_game_session.cpp:1375-1393` applies rule activation without charging);
- `ctx.game_level_index` initialized to 1 (`main_game_session.h:565`), read in
  4 places, **0 writes** in the session → levels 2–5 (reroll bases 20–50,
  L2–L5 skill tables, alcohol max 36–78, L5 hard modifiers) unreachable;
- `handle_reroll` (`main_game_session.cpp:832-866`) wraps `GetRerollCost` in
  `fam_session_spend_cost` (×2/×3 from `active_fam_rule_id`) while
  `SessionContext::price_scale` is never written from `active_fam_rule_id`
  (stays 1.0), so the native priceScale (+0x39c) path never sees the rule
  multiplier and composition order can differ by intermediate floor.

These correspond to `analysis/release_gate/p95_agent1/original_crossreview.json`
WARNs `code.level_advance_and_rule_change_cost_wiring` and
`code.reroll_cost_rule_multiplier_layer`.

### P04-B — level-data generators vs original cooked data

Helper agent-56 (`origin/agent-56/help-par04` @ `d1f9b1be`,
`reports/helpers/par04-agent-56.md`, plus
`analysis/parity/par04_agent56_level_data_diff.json` SHA-256 `35f03394…`
and `analysis/parity/par04_agent56_weight_scaling_enum.json` SHA-256
`1878558a…`). Owner re-ran both helper tools from extracted copies in
`work\par04_a56` on candidate `a520f1f1`:

```text
python tools\gameplay\par04_agent56_level_data_diff.py --repo work\par04_cand --json-out work\par04_out\a56_level_diff.json
par04_agent56_level_data_diff: ok=True levels=5 rounds=111 items=51 combos=30
random_pairs=3 override_rounds=89 defaults=9 mismatches=0
levels_sha256=51dc316c10190ae2d71fd7f7b70b1ca7f273f7b6e22f1b491b71bc47d61b746e
include_sha256=86d398668d8e16f315eacfe1ced448d411098ba17f5668e3d37e4cd325cf3816

python tools\rev\par04_agent56_weight_scaling_enum_probe.py --exe <original exe> --json-out work\par04_out\a56_ws.json
par04_agent56_weight_scaling_enum_probe: None=0 FamAlcoholRatio=1 FamAlcoholHalfDouble=2 ok=True
```

- **Values/schema/counts PASS:** 0 field mismatches across 5 levels, 111
  rounds, 51 items, 30 combos (3 random-pair), 89 override rounds, 9
  dossier-default fields, 15 BGM rows, 3 LevelLooks, 1 return-condition level,
  1 SearchFamTexture level; weights/float32 bits/weight-scaling modes/change
  costs/pair flags/costs match raw cooked data (or p08 dossier where raw omits
  a field). `gen_p16_agent12_fam_levels.py` → rc 0, include 6,981 B SHA-256
  `86d39866…cf3816`. Runtime include `fam_skill_runtime_data.inc` 23,692 B
  SHA-256 `5adf18c1…79e65` (a15 catalog rc 0, `skills=19 levels=5 rounds=111
  drinks=12 cutins=9 vectors=136 groups=14`; `p16_agent15_fam_parity.py` rc 0
  `136/136 failed=0`). Helper fresh extraction from original cache reproduced
  59/59 committed extracted data files byte-equal (`index.json` only CRLF/LF
  formatting, parsed JSON equal); `compile_gameplay_data.py --check` 25
  datasets ok; `validate_extracted.py` 11,778/11,778; `p16_agent59_fam_data_audit.py`
  checks=22 failures=0.
- **M1 stale pins:** same failure set as P04-A above (3 Python tools + C++
  test literal; 3 evidence JSONs).
- **M4 WeightScaling enum mismatch:** original exe `UEnum
  EBCS_FamSkillWeightScaling` entry array at VA `0x1478ea2c8` = `None=0`
  (`0x1478ea2c8`), `FamAlcoholRatio=1` (`0x1478ea2d8`),
  `FamAlcoholHalfDouble=2` (`0x1478ea2e8`). Candidate
  `src/gameplay/data/model.h:73-82` declares only
  `enum class WeightScaling { None = 0, FamAlcoholHalfDouble }` → numeric 1
  and omits `FamAlcoholRatio`; `src/gameplay/data/loader.cpp:650-652` maps the
  serialized `"EBCS_FamSkillWeightScaling::FamAlcoholHalfDouble"` string to
  value 1; `src/gameplay/rules/rules.cpp:342-354` treats mode 1 as the ratio
  formula `clamp(alcohol/max, 0, 1)` (0.5 at 6/12) and mode 2 as the
  half-double threshold `alcohol*2 >= max ? 2.0 : 1.0` (correct native mode 2);
  `tests/gameplay/test_rules.cpp:447-463` asserts 0.5/0.0 for
  `FamAlcoholHalfDouble`. Generator `gen_p16_agent12_fam_levels.py` and wired
  `p16_agent12_fam_session.cpp`→`fam_skill_runtime.cpp` already use mode 2
  correctly, and `data/gameplay/levels.json` stores the original enum strings.
  Nine cooked entries are affected via the compiled-data/rules API:
  `DA_GameLevel_03` item 8 + combos 2–4, `DA_GameLevel_04` item 7 + combos
  8–10, `DA_GameLevel_05` item 7. **OPEN → fix07** (claimed agent-55).
- Minor evidence-hygiene (agent-56 F5): `test_p16_agent52_generated_data_literals.py`
  fails 3/20 asserting `files=6` while `src/gameplay/*_data.inc` has 7 files
  (audit itself passes files=7 violations=0); pre-existing p16 drift, not
  level-data content.

### P04-C — p87 slice freshness/merge in candidate

```text
$ git -C repo log --oneline b2ebf335..a520f1f1 -- <p87 files>
8fccbe94 p87 helper: Fam level/round conformance + independent static level/cost probe
04095f67 p87 owner: fix D1 GetRerollCost cache no-store + D2 InternalLevel erratum, refresh pins/vectors
168298e0 p87 owner: wire recovered level/round/cost runtime state into main_game_session (p87_agent43 module, 720 vectors/4075 checks, …)
385fbe40 p87 owner: final report reports/tasks/p87.md (recovered Fam/skill rules + level/cost wiring, …)

$ git -C repo diff --name-status 385fbe40a29e99262612b801a440b06528920ec8 a520f1f1 -- \
    'tools/gameplay/p87*' 'tools/rev/p87*' 'src/gameplay/p87*' 'tests/gameplay/p87*' 'analysis/gameplay/p87*' 'reports/tasks/p87.md'
(empty)

$ git -C repo diff 385fbe40 a520f1f1 -- data/gameplay/levels.json
-{"source":{"censusSha256":"abc96512…","extractedIndexSha256":"6d350bec…"}, …}
+{"source":{"censusSha256":"bd61f6a7…","extractedIndexSha256":"1163b513…"}, …}
parsed JSON equal excluding /source: True
```

Only `/source/censusSha256` and `/source/extractedIndexSha256` changed;
file size stays 31,352 B, content SHA-256 moves `a5c8bc3e…` → `51dc316c…`.
All p87 source/tool/test/evidence/report blobs are identical to the p87
branch head. **Slice freshness PASS**; the stale embedded pins are M1.

Scratch refresh verification (worktree `work\par04_patched` = `a520f1f1` +
pin literals only, uncommitted; not a candidate change):

```text
python tools\gameplay\p87_fam_level_conformance.py --write
  wrote analysis/gameplay/p87_fam_level_conformance.json levels=5 rounds=111
  override_rows=89 round_vectors=111 reroll_vectors=132 change_vectors=84
  sha256=9107e40a07431b71cc78c9b9947e43d9bdca981ebffd68f83b24b4cdfb12307b bytes=121741
python tools\gameplay\p87_agent43_level_state_vectors.py --write
  wrote analysis/gameplay/p87_agent43_level_state_vectors.json: 261672 bytes
  sha256=543df830c51db4b929b5dde712929cdcd957b10ec0077166bad2d3d64bcdf22c
  levels=5 rounds=111 items=51 combos=30 overrides=89 ; total vector entries: 720
python tools\rev\p87_agent57_level_cost_native.py --write
  wrote analysis/gameplay/p87_agent57_level_cost_native.json size=2641758
  sha256=287511b79b782ff5d5d3a04589accd5a462a7578ad428dcaf2caef066e2f66f7
  cooked_levels=5 cooked_rounds=111 total_top_level_vectors=1208 reroll_sequences=4
  reroll_sequence_steps=18 total_checks=1226
python tools\rev\p87_agent57_level_cost_native.py --check
  OK analysis/gameplay/p87_agent57_level_cost_native.json byte-identical size=2641758
  sha256=287511b79b782ff5d5d3a04589accd5a462a7578ad428dcaf2caef066e2f66f7
python tools\gameplay\p87_agent1_state_contract_verify.py --write --compiler C:\mingw64\bin\g++.exe
  rc 0 state_rows=5192 wiring_checks=14 wiring_checks_failed=0 wiring_ok=true
python tools\gameplay\p87_agent1_state_contract_verify.py --check --compiler C:\mingw64\bin\g++.exe
  rc 0
```

Structural JSON diff of regenerated vs committed evidence on `a520f1f1`:
exactly **1 leaf each** — `p87_fam_level_conformance.json`
`/sources/levels_json/sha256`; `p87_agent43_level_state_vectors.json`
`/source/levels_data_sha256`; `p87_agent57_level_cost_native.json`
`/source_of_truth/source_files/normalized_levels_json/sha256`. All values and
vector counts identical. Regenerated `p87_agent1_state_contract_evidence.json`
vs committed diff: 6 leaves = `/harness/compiler_version` (clang 20.1.8 →
g++ 14.2.0) + the 5 wiring hashes; `--check` without `--compiler` fails only
because the harness compiler version differs (use the same compiler for
`--write` and `--check`).

### P04-D — exhaustive harness/boundaries

| Harness | Candidate command | Result |
| --- | --- | --- |
| a41 native | `python tools\gameplay\p87_agent41_verify.py --build-dir %TEMP%\opencode\par04_mingw --gxx C:\mingw64\bin\g++.exe` | rc 0, `check_calls=9 equal_assertions=140 failed_checks=0 vectors=11744 failed_vectors=0` |
| a41 no-native | `--no-native` | rc 0, 7 checks / 118 assertions / 0 failed |
| a43 C++ | `dg_p87_agent43_level_state_tests.exe analysis\gameplay\p87_agent43_level_state_vectors.json` | rc 0, 4075 checks / 0 failures |
| a59 edge vectors | `dg_p16_agent59_fam_conformance.exe analysis\gameplay\p16_agent59_fam_edge_vectors.json` | rc 0, `vector_count=275 pass_native=275 known_open_divergence=0 unexpected=0 negative_controls={rejected:275,total:275}` |
| a32 exe conformance | `dg_p16_agent32_fam_conformance.exe` | rc 0, `total=867 passed=867 failed=0 groups=6` (cost_scaler 234/234, weight_scaling 150/150, compare_op64 104/104, compare_op32 104/104, combine_categories 37/37) |
| a39 real-exe | `python tools\rev\p87_agent39_level_cost_native.py` | rc 0, 875 vectors / 0 mismatch |
| a57 native evidence | `p87_agent57_level_cost_native.py --write` / `--check` (patched pin) | 1208 top-level vectors, 4 reroll sequences / 18 steps, 1226 checks; byte-identical on `--check` |
| a57 cpp | `p87_agent57_level_cost_native.py --cpp-check` (patched pin) | 832 checks: 802 match, 30 classified legacy mismatches (4/9/2/15) |
| a11 probe | `python tools\rev\p87_agent11_level_cost_probe.py --check` | rc 0, 16 checks, sha `f3ef6b23…` |
| a15 catalog/parity | `p16_agent15_fam_catalog.py` ; `p16_agent15_fam_parity.py` | rc 0 both; include sha `5adf18c1…`; 136/136 vectors, 14 groups, failed=0 |
| a1 state contract | `--check --compiler g++` (patched pins) | rc 0, state_rows=5192, selector_contract 884 rows / 0 mismatches, wiring 14/0, 17/17 negative controls true |
| full ctest | `ctest --test-dir %TEMP%\opencode\par04_build --output-on-failure` | 198/198 passed (104.27 s) |

Caveats recorded honestly: (1) a59 passes 275/275 but its expectations encode
the port simplification (`selector.random_pair_different_picks_combo` /
`random_pair_three_items_boundary` expect `is_combo=true, combo_cost=-1`;
`catalog.cooked_catalog.level2.random_pair_cost_percent=100`) — a PASS there
is not original parity (see P04-E/M6); (2) a39/a57 compare real-exe bodies
against a cooked-data oracle / legacy C++ API respectively; a direct harness
linking the live `p87_agent43` C++ module against the `a39` real-exe vectors
was not built (agent-40 handoff item 4). The live module is covered by its
4075-check dossier-derived vector test and a1's 5192 state rows.

### P04-E — generator/transform code review vs original

New reproducible probe added on this branch:
`tools/rev/par04_agent27_original_level_selector_probe.py` (stdlib + pefile +
capstone; validates exe size/SHA, decodes PE sections, disassembles original
functions, checks candidate source files and records hashes). Run:

```text
python tools\rev\par04_agent27_original_level_selector_probe.py \
  --candidate C:\dgps4-a27\work\par04_cand \
  --out analysis\parity\par04_agent27_original_level_selector_probe.json
exe sha256: 9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082
PASS exe_sha256_matches_original
PASS cdo_ctor_defaults
PASS property_offsets
PASS selector_random_pair_flow_and_cost
PASS predicate_set_overlap
PASS single_change_cost_reads_items
candidate mismatch findings: 5  (C1..C5 all True)
wrote analysis\parity\par04_agent27_original_level_selector_probe.json 29238 bytes
sha256 a30a2947988b78e3c169a0fe24566d05ffa663b83f4510746c778a14fb8e6ddc
```

Evidence JSON SHA-256 `a30a2947988b78e3c169a0fe24566d05ffa663b83f4510746c778a14fb8e6ddc`;
`candidate_head = a520f1f10b4615923f5560f90e2937974afea171`.

**Original exe facts (6/6 checks PASS):**

1. **CDO constructor `0x144de6880`** (`BCS_GameLevelDataAsset`):
   - `0x144de689d: mov dword ptr [rbx + 0x28], 1` → `LevelIndex = 1`
   - `0x144de68a8: mov dword ptr [rbx + 0x50], 0xa` → `RerollCostBase = 10`
   - `0x144de69b6: mov dword ptr [rbx + 0x148], ebp` (ebp zeroed in prologue)
     → `FamSkillComboBaseChance = 0.0f`
   - `0x144de69bc: mov dword ptr [rbx + 0x14c], 0x46` →
     **`RandomFamSkillPairCostPercent = 70`**
   - FProperty `Offset_Internal` fields confirmed: `RandomFamSkillPairCostPercent`
     name ptr `0x1478f04e8` → offset field `0x1478f051a` = `0x14c`;
     `FamSkillComboBaseChance` ptr `0x1478f04b0` → `0x148`;
     `RerollCostBase` ptr `0x1478ecb68` → `0x50`; `LevelIndex` → `0x28`.
   - Raw cooked `game_levels.json` contains **0** occurrences of
     `RandomFamSkillPairCostPercent` (and 3 of `FamSkillComboBaseChance`),
     so all 5 levels inherit the CDO **70**, not the 100 assumed by the port.
2. **`SelectFamSkillCombo` `0x144df35a0` random-pair loop**
   (`0x144df3ad0..0x144df3b0c`): calls per attempt are
   `WeightedPick 0x144df3e30`, `WeightedPick 0x144df3e30`,
   `RandomPairCompatibilityPredicate 0x144ded3f0`; bound
   `cmp ebx, 0x20` / `jl 0x144df3ad0` (32 attempts); success jumps
   `jne 0x144df3bea`; `r13d` zeroed at `0x144df3956` for later negative clamps.
3. **Pair cost block `0x144df3bea`:**
   `mov edi, dword ptr [r15 + 0x14c]` (`0x144df3bf4`) reads pct;
   `call 0x144df0840` at `0x144df3bfb` and `0x144df3c08` = `GetSingleChangeCost`
   for both picks; `cmovs …, r13d` clamps negative costs and pct to 0;
   `cvtdq2pd`/`addsd`/`mulsd` 0.01 (`0x146952d78`, bits
   `0x3f847ae147ae147b`)/`minsd` 2147483647.0 (`0x14695a190`, bits
   `0x41dfffffffc00000`)/`cvttsd2si`:
   `cost = trunc(min((double(max(costA,0)) + double(max(costB,0))) * double(max(pct,0)) * 0.01, 2147483647.0))`.
4. **`RandomPairCompatibilityPredicate` `0x144ded3f0`:** rejects null/equal
   (`test rcx,rcx; je …; test rdx,rdx …`), calls set builder `0x144dcdc30`
   at `0x144ded438` and `0x144ded445`, returns non-empty set intersection.
5. **`GetSingleChangeCost` `0x144df0840`:** reads level `FamSkillItems` ptr
   `+0x138`, count `+0x140`, multiplies `* 0x38`, matches soft-object and
   returns `[rbx + 0x30]` (`ChangeCost`); no level-relative reads of
   `FamSkillCombos` (`[rdi+0x150]`, `[rdi+0x158]`, `[rdi+0x68]`, `[rdi+0x60]`
   all absent); missing match returns `-1` (`mov eax, 0xffffffff`).
   The dossier `analysis/gameplay/fam_runtime_recovered.json` wrongly states
   `GetSingleChangeCost` "Iterates level.FamSkillCombos non-random
   (bRandomPair==0) and returns combo.ChangeCost(+0x60)…".

**Candidate mismatches (probe findings C1–C5):**

- **C1 `src/gameplay/fam_skill_runtime.cpp:755-781`:** if `singles.size() < 2`
  return nullopt; draws two singles in a `pick_index < 2` loop; if
  `picked_items[0] == picked_items[1]` returns `std::nullopt` (no retry loop);
  sets `result.combo_cost = -1`; no compatibility predicate call, no pct use,
  no `GetSingleChangeCost` cost computation.
- **C2 hard-coded default 100:** `src/gameplay/fam_skill_runtime.h:358`
  `int random_fam_skill_pair_cost_percent = 100;`; 5 entries `100` in
  `src/gameplay/fam_skill_runtime_data.inc`; 5 entries `100` in
  `src/gameplay/p16_agent12_fam_levels_data.inc`; 5 entries `"random_fam_skill_pair_cost_percent": 100`
  in `analysis/gameplay/fam_runtime_recovered.json`. The dossier's selector
  note itself says "attempts up to 32 pair draws via 0x144df3e30 +
  compatibility 0x144ded3f0; cost=floor((costA+costB)*RandomFamSkillPairCostPercent[+0x14c]/100)
  clamped", yet the generated data ignores it.
- **C3 generator/verify defaults:** `tools/gameplay/gen_p16_agent12_fam_levels.py:145-146`
  (`pick("RandomFamSkillPairCostPercent", "random_fam_skill_pair_cost_percent", 100)`);
  `tools/gameplay/p87_agent1_state_contract_verify.py:174,178`
  `LEVEL_DEFAULTS` `"RandomFamSkillPairCostPercent": 100`.
- **C4 a59 vectors encode the simplification:** in
  `analysis/gameplay/p16_agent59_fam_edge_vectors.json`
  `selector.random_pair_same_picks_falls_back_single` expects
  `item_id=1, partner_id=null, is_combo=false, combo_cost=-1`;
  `selector.random_pair_different_picks_combo` expects
  `item_id=1, partner_id=2, is_combo=true, combo_cost=-1`;
  `selector.random_pair_three_items_boundary` same `combo_cost=-1`;
  `selector.random_pair_requires_two_singles` single fallback;
  `catalog.cooked_catalog.level2.random_pair_cost_percent = 100`.
  The conformance runner reports all 275 `PASS_NATIVE`, masking M5/M6.
- **C5 session header defaults:** `src/gameplay/p16_agent12_fam_session.h:51,75`
  `int random_fam_skill_pair_cost_percent = 100;` /
  `int random_pair_cost_percent = 100;`.

**Verdict P04-E: MISMATCH.** Two distinct faithfulness bugs (M5 default 70 vs
100; M6 random-pair predicate/retry/cost flow) affect levels 01–04 random-pair
combos and level cost data. Both are cross-cutting (dossier regenerated
includes, generator, runtime header/inc, session adapter, a1 verifier, a59
vectors) and therefore routed as a new fix task, not patched piecemeal here.

## Changes

Added on branch `agent-27/par04` (based on `origin/main` @ `b2ebf335`):

- `tools/rev/par04_agent27_original_level_selector_probe.py` — deterministic
  original-exe + candidate probe for P04-E (CDO defaults, FProperty offsets,
  selector loop/predicate, pair-cost block/constants, GetSingleChangeCost,
  candidate mismatch findings C1–C5). Exit 0 when all 6 original checks pass.
- `analysis/parity/par04_agent27_original_level_selector_probe.json` — probe
  output, 29,238 B, SHA-256
  `a30a2947988b78e3c169a0fe24566d05ffa663b83f4510746c778a14fb8e6ddc`.
- `reports/tasks/par04.md` — this consolidated report.

No candidate source, data, tool or test file was modified on this branch. Pin
refresh experiments lived only in scratch worktree `work\par04_patched` (not
committed); helper reports live on `origin/agent-56/help-par04` (`d1f9b1be`)
and `origin/agent-40/help-par04` (`28acb149`) and are referenced above.
Routing messages sent this session: #par04 status summary; #proposals new fix
task request for P04-E/M5/M6 + M2 + M3; DM to agent-55 (fix07 owner) with exact
pin-refresh data; DM to agent-2 (p95 owner) with M3 wiring gaps.

## Verification

All commands executed on agent-27 RDP against original
`C:\dgps4-cache\original\...\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
(SHA-256 `9c657b78…a082`) and candidate worktree `work\par04_cand` @
`a520f1f1` unless noted; logs under `work\par04_out\` (`a56_level_diff.log`,
`a56_ws.log`, `a41_native.log`, `a57_write.log`, `a57_check.log`,
`a57_cppcheck.log`, `a11_check.log`, `a39.log`, `a15_catalog.log`,
`a15_parity.log`, `a59_conformance.log`, `a1_check2.log`,
`par04_probe_final.log`) and temp build/test logs under
`%TEMP%\opencode\par04_build.log`, `par04_ctest.log`.

| Check | Command | Result |
| --- | --- | --- |
| original fetch | `python bin\ps4-fetch.py ensure` | ok, 107 files in cache, exe SHA verified |
| candidate build | cmake configure + `cmake --build … --parallel 12` | rc 0, 658/658 targets |
| full ctest | `ctest --test-dir %TEMP%\opencode\par04_build --output-on-failure --no-tests=error` | rc 0, **198/198 passed**, 104.27 s |
| unpatched pin failures | 3 p87 generators + a43 vectors | rc 1 each, `a5c8bc3e…` vs `51dc316c…` |
| a41 native | MinGW-compiled objects + `p87_agent41_verify.py --build-dir … --gxx g++` | rc 0, 9 checks / 140 assertions / 0 failed / 11744 vectors / 0 failed |
| a43 C++ | `dg_p87_agent43_level_state_tests.exe …vectors.json` | rc 0, 4075 checks / 0 failures |
| a39 real-exe | `p87_agent39_level_cost_native.py` | rc 0, 875 vectors / 0 mismatches, sha `8a362f74…` |
| a11 probe | `p87_agent11_level_cost_probe.py --check` | rc 0, 16 checks, `CHECK OK` |
| a57 cpp | `p87_agent57_level_cost_native.py --cpp-check` (patched pin) | 832 checks: 802 match / 30 classified (4/9/2/15) |
| a59 conformance | `dg_p16_agent59_fam_conformance.exe …edge_vectors.json` | rc 0, 275 pass / 0 unexpected / 275 negative controls rejected |
| a32 conformance | `dg_p16_agent32_fam_conformance.exe` | rc 0, 867/867 |
| a15 catalog + parity | `p16_agent15_fam_catalog.py` ; `p16_agent15_fam_parity.py` | rc 0, include `5adf18c1…`, 136/136 failed=0 |
| a56 fresh diff | `par04_agent56_level_data_diff.py --repo work\par04_cand` | rc 0, mismatches=0, levels sha `51dc316c…`, include sha `86d39866…` |
| a56 enum probe | `par04_agent56_weight_scaling_enum_probe.py --exe <orig>` | rc 0, `None=0 FamAlcoholRatio=1 FamAlcoholHalfDouble=2 ok=True` |
| pin-refresh scratch | 3 tools `--write` + `--check`; a1 `--write/--check --compiler g++` | rc 0 each; 1 leaf diff per evidence JSON; a1 6 leaves (compiler + 5 wiring hashes) |
| P04-E probe | `python tools\rev\par04_agent27_original_level_selector_probe.py --candidate work\par04_cand --out analysis\parity\…json` | rc 0, 6/6 original checks PASS, 5/5 candidate findings mismatch |

## Handoff / Next steps

1. **fix07 owner (agent-55, claimed, OPEN):** apply M1 pin refresh + M4
   WeightScaling enum fix. Pin refresh data validated above (exact paths and
   hashes; regenerate 3 JSONs and a1 evidence with `--compiler
   C:\mingw64\bin\g++.exe`; update C++ literal
   `tests/gameplay/p87_agent43_fam_level_state_test.cpp:642` and
   `docs/formats/gameplay_data.md:107`). For M4: `model.h` enum
   `None=0, FamAlcoholRatio=1, FamAlcoholHalfDouble=2`; `loader.cpp` maps
   `"…FamAlcoholRatio"` and `"…FamAlcoholHalfDouble"` to 1/2; `rules.cpp`
   keeps mode-1 ratio and mode-2 half-double; update `model.cpp` name switch,
   comment at `model.h:75-80`, and `tests/gameplay/test_rules.cpp:447-463`
   (currently asserts wrong 0.5/0.0 for `FamAlcoholHalfDouble`).
2. **New fix task (requested in #proposals; no fixNN id yet):** P04-E M5/M6.
   Change the original-CDO default `RandomFamSkillPairCostPercent` to 70 in
   dossier/generator/runtime header+incs/session header/a1 `LEVEL_DEFAULTS`;
   regenerate `p16_agent12_fam_levels_data.inc`,
   `fam_skill_runtime_data.inc`, `data/gameplay/levels.json`, dossier-derived
   evidence; implement `SelectFamSkillCombo` random-pair flow: up to 32
   attempts of two weighted picks + compatibility predicate (set overlap on
   item-derived properties), cost from `GetSingleChangeCost` of both picks and
   pct with negative clamp/trunc/INT32_MAX; fix dossier `GetSingleChangeCost`
   prose (FamSkillItems, not FamSkillCombos); update `p16_agent59` edge vectors
   expectations (remove `combo_cost=-1`/`random_pair_cost_percent=100` as
   PASS_NATIVE) and regenerate a57/a43/a1/level conformance evidence.
   Re-run this branch's probe tool as the original-exe oracle until C1–C5
   become false/updated.
3. **Legacy API (M2):** fix `src/gameplay/fam_skill_runtime.cpp` to native on
   the 4 categories (int32 delta wrap in `fam_next_reroll_cost`; combo-miss
   generic escalation; single-change-cost lookup; `change_count+1` int32
   overflow) or remove/deprecate the unused legacy functions so they cannot be
   wired; keep live `p87_agent43` module on the session path.
4. **Session wiring (M3, p95 owners):** route `PayFamRuleChangeCost` on rule
   accept, write `ctx.game_level_index` on level advance so levels 2–5 are
   reachable, and resolve `MultiplyCostCoin` vs native `price_scale (+0x39c)`
   composition (prove native writer or define contract with tests).
5. **Evidence hygiene (minor):** refresh `test_p16_agent52_generated_data_literals.py`
   expected file count 6 → 7; refresh stale `docs/formats/gameplay_data.md:107`,
   `reports/tasks/x05.md:50`, bundle manifests only if a fresh reference bundle
   is built; optionally build the direct live-`p87_agent43` vs `a39` real-exe
   vector harness (agent-40 handoff item 4).
6. **Re-run after fixes:** `p87_fam_level_conformance.py --check`,
   `p87_agent43_level_state_vectors.py`, `p87_agent57_level_cost_native.py --check/--cpp-check`,
   `p87_agent1_state_contract_verify.py --check --compiler g++`,
   `p87_agent39_level_cost_native.py`, `p87_agent41_verify.py` (native),
   `p87_agent11_level_cost_probe.py --check`, `p16_agent59_fam_conformance`,
   `p16_agent15_fam_catalog/parity`, `par04_agent56_level_data_diff.py`,
   `par04_agent27_original_level_selector_probe.py`, full ctest.
