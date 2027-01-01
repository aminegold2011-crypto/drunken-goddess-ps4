# fix08 — helper agent-2: H1 original-faithful FamAlcoholMax/level_runtime verification + H4 stale p20 pin patch list

## Summary

Helper work for board task `fix08` (P06-A p20 playthrough trace golden drift + original per-tick parity gap), taking subtasks **H1** and **H4** announced in `#fix08`.

- **H1 — PASS (original-faithful, independently verified).** The original Windows shipping exe (`sha256 9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`) computes L1R1 normal `FamAlcoholMax = 6`, `RerollCostBase = 10`, hard multiplier `1.5`, through the real native bodies executed in Unicorn (341 checks, 0 failures). The cooked `DA_GameLevel_01` data (re-extracted fresh from the original pak: 59/59 payload files byte-identical to committed `analysis/gameplay/extracted/`) has FamAlcoholMax `6/12/18`, no `RerollCostBase` property, and CDO default 10 (`mov dword ptr [rbx+0x50], 0xa` at `0x144de68a8`). The fixed candidate's fresh p20 trace carries `level_runtime level=1 round=1 fam_alcohol_max=6 round_cost_base=10 hard=false` at line 140 and six `Fam` drink lines with `/6`; the old trace's hardcoded `14` was wrong. Port code `fam_current_alcohol_max` / p87 hard modifier selection match native arithmetic. My fresh candidate build reproduces the agent-12/agent-1 fresh trace **byte-identically** (`733` records / `99,258` bytes / sha256 `47417b66...`).
- **H4 — complete exact patch list delivered, no shared files edited.** 47 patch entries in `reports/evidence/fix08/agent2/stale_p20_pins.json`: 5 artifacts to regenerate, 2 evidence files needing an owner regenerate-vs-historical decision, 9 tool edits, 5 test-pin edits, 1 source literal defect (`src/playthrough/playthrough.cpp:1449`), and 23 current-facts lines in `docs/parity_playthrough.md`. Historical reports / pre-p86 trace / board briefs are explicitly listed as do-not-edit.
- **Side finding (p87 pin drift).** Four p87 tools fail only because `data/gameplay/levels.json` was re-pinned in `393df311` (`a5c8bc3e...` → `51dc316c...`; only `source.censusSha256` and `source.extractedIndexSha256` changed, all level/round data is identical). `p87_agent1_state_contract_verify.py` has 5 stale wiring hashes from post-`168298e0` merges; refreshing only the hashes makes its 14 wiring checks pass 14/14.
- **Ordering warning for the owner:** `src/playthrough/playthrough.cpp:1449` hardcodes `" (559-entry reference trace hash "` while the same header line carries the fresh `be9a6e1aeb039f74` hash and the summary has `session_entries=560`. Fixing that literal changes trace line 1 and therefore **every fresh sha256**; do it *before* final trace/golden/evidence regeneration.
- **H2/H3:** not modified by agent-2. The fresh p20 trace does not expose `soul_assignments`, so the H4 p20 pin list has no H2 collision; the only coupled pins are in agent-21's reference-flow oracle (`soul_assignments=12`, lines 954/1005-1006), noted but not changed. Original live per-tick parity remains **BLOCKED / ORIGINAL_PARITY_GAP** (p02/p49 originals are reference-only `gate=false`, p89 fresh compare 0/6, no original per-tick trace/save bytes in the corpus; needs console/live capture).

## Findings

### H1.1 Independent native probe (`tools/rev/fix08_agent2_fam_level_probe.py`)

I wrote an independent Capstone+Unicorn probe (does not reuse any p87 probe) that maps the full original exe image at `0x140000000` and executes the real function bodies, stubbing only boundary calls:

| Function | VA | Boundary handling |
| --- | --- | --- |
| `GetCurrentFamAlcoholMax` | `0x144df0df0` (219 B) | body executed; calls progress getter `0x144df17e0` (fake progress ptr) twice, `GetCurrentGameLevel` `0x144e0a880` (`mov edx,[rcx+0x19c]; jmp 0x144e0aec0`, fake level ptr), default modifiers fallback `0x144de61c0` → static `0x14874f600`, IAT `_finite` at `0x1468f2910` (pefile-confirmed `api-ms-win-crt-math-l1-1-0.dll!_finite`) stubbed with IEEE isfinite on xmm0 |
| `GetRoundData` | `0x144de6b00` | body executed |
| `GetRoundCostBase` | `0x144de6ab0` | body executed |
| `GetActiveDifficultyModifiers` | `0x144e0ab30` | body executed |
| `ShippingDemoFlag` | `0x144480680` | `xor al,al; ret` |

Verified facts (all 341 checks PASS, failures `[]`; evidence `fam_level_native_probe.json`):

- L1 normal rounds `[6, 12, 18]`, L1 hard `[9, 18, 27]`; matches cooked `DA_GameLevel_01` FamAlcoholMax `6/12/18` and `×1.5` hard modifier (`rules+0x40`).
- Final level L5 selects hard modifiers even with hard flag false: normal and hard both `[9, 10, 12, 13, 15, 16, 18, 19, 34, 36, 37, 39, ...]` for the first 12 of 99 rounds.
- Round cost base: L1 `10`, L2 `20`, L3 `30`, L4 `40`, L5 `50` (first 10 rounds) / `60`; explicit `RerollCostBaseOverride` 50/60 test passed; empty level returns static default row `0x14793b880` = dwords `[0,0,10,0]` and cost base = `[level+0x50]`.
- CDO init instruction at `0x144de68a8`: `c743500a000000` = `mov dword ptr [rbx+0x50], 0xa`; static default modifiers at `0x14874f600+0x48` = float `1.0`.
- Float edge multipliers through the real body: `nan/inf/-inf/negative → fallback 1.0` (max `6`), `0.0 → 1`, `0.1 → 1`, `0.5 → 3`, `0.75 → 4`, `1.1 → 6`, `1.25 → 7`, `2.5 → 15`; equivalent to `max(1, floor(round_max × mult_f32))` with effective mult fallback `1.0` when non-finite or `< 0`.
- Round indexing: progress getter read twice; `[progress+0x274]+1` = 1-based round; `[level+0x38]` = round count; `[level+0x30]` = 16-byte row pointer; row fields `InternalLevel +0`, `FamTableLevel +4`, `FamAlcoholMax +8`, `RerollCostBaseOverride +0xc`.

### H1.2 Cooked data and fresh original re-extraction

- `analysis/gameplay/extracted/data/game_levels.json` sha256 `d832d43a6ab688ceb538ecfe373c031c0de91a09dcf0be8ca9e6f120937bb705` → `DA_GameLevel_01`: FamAlcoholMax `6/12/18`, `RerollCostBaseOverride 0`, `InternalLevel 0`, `FamTableLevel 0`, **no** `RerollCostBase` property (CDO default 10). L2/L3/L4 base `20/30/40`; L5 base `50`, 99 rounds.
- Fresh extraction from `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK` with `tools/gameplay/GameplayExtractor` (`dotnet build -c Release` rc=0; `dotnet run -c Release --no-build -- --original ... --out C:\dgps4-a2\work\orig_extract_check --clean` rc=0; 3651 packages, 0 failures): comparison against committed `analysis/gameplay/extracted/` = **59 non-index files identical, 0 differ, 0 missing** (`fresh_extract_compare.json`). `index.json` is JSON-equal (fresh file uses CRLF, sha `6d350bec...`; LF-normalized sha `1163b513...` equals the committed repo index and the current `levels.json` pin).
- `data/gameplay/` content vs `393df311` pin refresh: only `source.censusSha256` (`abc96512...`→`bd61f6a7...`) and `source.extractedIndexSha256` (`6d350bec...`→`1163b513...`) changed; all 5 levels / 111 rounds identical (`levels_json_pin_diff.json`).

### H1.3 Port source review and fresh trace

- `src/gameplay/fam_skill_runtime.cpp:562-594` `fam_current_alcohol_max` reproduces native arithmetic tail (float32 mult, non-finite/negative→`1.0f`, `volatile double` product, `-0.5`, `cvtsd2si_rne_i64`, `>>1`, clamp `<1 → 1`); fallback `kFamAlcoholMaxFallback`/default modifiers 12.
- `src/gameplay/p87_agent43_fam_level_state.cpp:67-91` hard modifiers `fam_alcohol_max_multiplier=1.5f`, selection `hard = manager_present && ((manager_level_count>1 && game_level_index==manager_level_count) || hard_flag)`; `get_round_cost_base` lines 120-128; `current_fam_alcohol_max` lines 179-189.
- `src/gameplay/main_game_session.cpp:778-820` sets `ctx.fam_alcohol_max` / `ctx.reroll_cost` from recovered level state; `StartState::on_enter` increments `ctx.round_index` then emits `level_runtime` at lines 965-970.
- Fresh candidate build (LLVM clang 20.1.8, Ninja Release, `DG_BUILD_TESTS=OFF`, configure rc=0, build rc=0; binary `work/fix08_agent2/build/bin/dg_playthrough.exe` sha256 `2e569a2566bbe0bddeefa669348397741cdf8990417902be2266779c826e1e47`) run twice:
  - run1/run2 byte-identical: `733` records / `99,258` bytes / sha256 `47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58` (matches agent-12 and agent-1 fresh evidence byte-for-byte).
  - Line 140: `{"data":{"seq":10,"state":"Start"},"detail":"level=1 round=1 fam_alcohol_max=6 round_cost_base=10 hard=false","name":"level_runtime","tick":2571,"type":"event"}`.
  - Fam drink lines changed old `/14` → `/6`: lines `211` (`intoxication=1/6`), `297` (`2/6`), `382` (`3/6`), `476` (`intoxication=118/6`), `576` (`2/6`), `670` (`2/6`); Player lines remain `/14` (player max unchanged).
  - Old vs fresh trace: 5 counters changed (`body_records 730→731`, `records 732→733`, `save_profile_bytes 5752→4623`, `save_profile_sha256 7a3a1ba2…→7d65aa32…`, `session_entries 559→560`, `session_trace_hash f142f4ea…→be9a6e1aeb039f74`) and exactly one inserted event (`level_runtime` at line 140); header `evidence` string differs only in the r15 hash (`f142f4ea…`→`be9a6e1a…`) — but still says literal `559-entry`.
  - Trace tool: `validate` PASS rc=0; `determinism` PASS rc=0; `check-golden` against committed golden rc=1 with 6 mismatches (trace_sha256, trace_bytes, records, record_counts, cues, save_load); `golden` regen = 2,595 B sha256 `75341afa11140aff0dffc0bc440c5b224604e93a5a7f62e469166dcc226d1574`, **byte-identical** to agent-12's proposal, and `check-golden` against it PASS rc=0.
  - `p20_agent47_scoring_flow_audit.py` on fresh trace: default 77/79 (session.entries expected 559 got 560; trace hash expected `9b591e95` got `be9a6e1a`), with `--session-trace-hash be9a6e1aeb039f74` 78/79 (only session.entries 559→560).

### H4. Stale p20 pin inventory (HEAD `791a1ccd`, candidate `origin/agent-2/p95 @ a520f1f1`)

Fresh truth to use everywhere:

| Item | Old | Fresh |
| --- | --- | --- |
| full trace | 732 rec / 730 body / 99,102 B / `8b579471…` | 733 rec / 731 body / 99,258 B / `47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58` |
| record counts | event 557, header 1, summary 1, others same | event 558; body sum 731 (state 74, event 558, input 39, ui 32, audio 14, save 8, score 4, video 2) |
| golden | 2,595 B / `48d78693…`; records 732; event 557; GameData 5752 / `7a3a1ba2…` | 2,595 B / `75341afa11140aff0dffc0bc440c5b224604e93a5a7f62e469166dcc226d1574`; records 733; event 558; GameData 4623 / `7d65aa3294a208b114342350c57565373368253fcd4cdf74525b248445e5d851` |
| r15 session | 559 / 32 ticks / 15 states / `f142f4eacaa64e57`; seed 12345 559 / `9e84f08d…` | 560 / 32 / 15 / `be9a6e1aeb039f74`; seed 12345 560 / `59fceb22cffdb6e5` |
| bar_round stage | 577 records (event 502) | 578 records (event 503) |
| parity python tests | docs claim 150 tests, 1 skipped | observed `Ran 134 tests in 2.354s OK (skipped=2)` |

Stale hash hit files (roots `8b579471`, `7a3a1ba2`, `f142f4ea`, `9b591e95`, `48d78693`, `18ab3286`, `9e84f08d`, `2107e5fb`; 26 files, 134 lines):
`analysis/parity/p20_agent35_acceptance_audit.json` (20), `reports/tasks/p20.md` (16), `analysis/parity/p20_agent9_host_integration.json` (15), `docs/parity_playthrough.md` (14), `analysis/parity/p20_agent31_full_run_acceptance.json` (10), `tools/parity/p20_agent47_scoring_flow_audit.py` (9), `analysis/parity/p20_agent47_p86_scoring_flow_evidence.json` (4), `analysis/parity/p20_full_playthrough.trace.jsonl` (4), `analysis/parity/p20_trace_golden.json` (4), `reports/helpers/p20-agent-47.md` (4), `reports/helpers/p91-agent-15.md` (4), `docs/ps4/P93_P95_BIG_TEAM_SPLIT.md` (3), `reports/evidence/p93/agent13/closure_a44.json` (3), `reports/helpers/p20-agent-35.md` (3), `reports/helpers/p95-agent-1.md` (3), `agent-kit/files/memory/ACTIVE_TASK.md` (2), `agent-kit/files/memory/projects/DrunkenGoddess-PS4/status.md` (2), `analysis/parity/p20_agent9_trace_pre_p86.jsonl` (2), `reports/helpers/p20-agent-21.md` (2), `tests/gameplay/test_main_game_session_scenario.cpp` (2, historical comments), plus `analysis/parity/p20_agent21_reference_flow_evidence.json`, `reports/helpers/p20-agent-21.md`, `analysis/gameplay/r15_full_round_trace.txt` only for the fresh hash.

Actionable patch list (`reports/evidence/fix08/agent2/stale_p20_pins.json`, 47 entries):

1. **Regenerate artifacts (5):** `analysis/parity/p20_full_playthrough.trace.jsonl` (run fresh `dg_playthrough.exe`), `analysis/parity/p20_trace_golden.json` (`p20_trace_tool.py golden`), `analysis/parity/p20_agent9_host_integration.json`, `analysis/parity/p20_agent31_full_run_acceptance.json`, `analysis/parity/p20_agent35_acceptance_audit.json` (re-run respective tools after golden refresh).
2. **Owner decision — regenerate or label historical (2):** `analysis/parity/p20_agent47_p86_scoring_flow_evidence.json` (p86 standalone `9b591e95/559` expected vs pre-p87 merged `18ab3286/559` observed at line 77; regenerate with the patched audit tool for fresh 79/79, or annotate as historical), `analysis/parity/p20_agent21_reference_flow_evidence.json` (agent-21's own 137,056 B reference trace; entries 559 / `18ab3286…` at lines 99/101/120; regenerate with `run_reference_flow.py` after its pins update).
3. **Tools:** `tools/parity/p20_agent47_scoring_flow_audit.py` lines 57/58/60/61 (`P86_SESSION_TRACE_HASH="be9a6e1aeb039f74"`, `P86_SESSION_ENTRIES=560`, `P86_SEED12345_HASH="59fceb22cffdb6e5"`, `P86_SEED12345_ENTRIES=560`; lines 11-16 docstring, 55-56 comment, 480-484 help text); `tools/parity/p20_agent21_reference_flow/run_reference_flow.py` lines 585-586 (`560 structured entries`, `trace_hash be9a6e1aeb039f74`), 935 (`entries == 560`), 938 (`trace_hash == "be9a6e1aeb039f74"`), 943 (`len(bar_steps) == 560`).
4. **Tests:** `tests/parity/test_p20_agent47_scoring_flow_audit.py` lines 110/111 (fixture 560 / `be9a6e1aeb039f74`; negative test at line 160 `18ab3286…` stays invalid); `tests/parity/test_p20_agent21_reference_flow.py` lines 240/243/246 (560 / `be9a6e1aeb039f74` / 560). `tests/gameplay/test_main_game_session_scenario.cpp` **needs no change** (already 560 / `be9a6e1aeb039f74` / seed12345 `59fceb22cffdb6e5`; its 559/f142f4ea/9e84f08d mentions are explicitly labelled pre-p87 historical).
5. **Source defect:** `src/playthrough/playthrough.cpp:1449` hardcodes `" (559-entry reference trace hash "`; replace with `" (" + std::to_string(round.trace.size()) + "-entry reference trace hash "` (`round` is in scope, used at line 1413). Do this before regenerating artifacts because it changes the header line and trace sha256.
6. **Docs (23 lines):** `docs/parity_playthrough.md` lines 26, 32, 38, 53, 141, 151, 153, 154, 158, 159, 164, 166, 171, 207, 208, 214, 217, 226, 266, 269, 282, 283, 287 (exact old→new strings in the JSON). `docs/gameplay/session_controller.md` and `analysis/gameplay/r15_full_round_trace.txt` are already fresh (560 / `be9a6e1aeb039f74` / 59fceb22) — no change.
7. **Do not edit / historical:** `reports/tasks/p20.md` (p20 completion report — add an addendum instead of rewriting), `reports/helpers/p20-*.md`, `reports/helpers/p95-agent-1.md`, `reports/helpers/p91-agent-15.md`, `reports/evidence/p93/agent13/closure_a44.json`, `analysis/parity/p20_agent9_trace_pre_p86.jsonl` (named pre-p86), `docs/ps4/P93_P95_BIG_TEAM_SPLIT.md`, `docs/ps4/ORIGINAL_VS_PORT_PARITY_AUDIT.md`, `board/tasks.json` (forbidden), `agent-kit/files/memory/**`.
8. **H2-coupled only:** `run_reference_flow.py:954,1005-1006` `soul_assignments=12` / `rabbit_assignments=8` (only changes if H2 SoulAssignments 12→3 lands in the default catalog; the fresh p20 trace has no `soul_assignments` field).

### Side finding: p87 pin drift on candidate

- `data/gameplay/levels.json` current sha256 `51dc316c10190ae2d71fd7f7b70b1ca7f273f7b6e22f1b491b71bc47d61b746e` vs p87 expected pin `a5c8bc3e6fb672ba6434ef4bc20efdaa4a59e3b43028192cad366db1f4f0c72c` (last commit with that content `bdfe5c67`; changed at `393df311`). Only `source.censusSha256` and `source.extractedIndexSha256` differ; raw `game_levels.json` `d832d43a…` unchanged; fresh original extraction confirms the data.
- Tool runs on candidate: `p87_fam_level_conformance.py` rc=1 (`source hash changed for data/gameplay/levels.json`), `p87_agent43_level_state_vectors.py` rc=1 (same hash), `p87_agent57_level_cost_native.py --check` and `--cpp-check` rc=1 (`pinned input changed: normalized levels.json … != a5c8bc3e…`), `p87_agent41_verify.py` rc=1 only `native.build_dir no --build-dir supplied` (raw pin `d832d43a` PASS, 118 equal_assertions passed), `p87_agent11_level_cost_probe.py --check` rc=0, `p87_agent39_level_cost_native.py` rc=0 (111 rounds, 875 vectors, 0 mismatches).
- `p87_agent1_state_contract_verify.py` rc=1 (5192 state rows; 14 wiring checks): 5 stale wiring pin hashes (`CMakeLists.txt` `a461781d…→53ba1d9a…`; `src/gameplay/CMakeLists.txt` `e119dd23…→6c77e752…`; `src/gameplay/main_game_session.cpp` `fc8a2f4f…→86fca414…`; `src/gameplay/main_game_session.h` `e155387b…→cbeb9294…`; `tests/gameplay/CMakeLists.txt` `11968dbe…→f02f8450…`). Files changed after owner wiring commit `168298e0` via later merges (`5cd12da0`, p20/p86/p95 assembly; diffstat `168298e0..HEAD` = 5 files, +333/−190). Quirk observed: JSON field `wiring_checks_failed: 0` while `wiring_failures` lists 5 and `wiring_ok: false` (pin failures not counted in `checks_failed`). Importing the tool module, replacing `PINS_WIRING` with the current hashes and calling `audit_wiring(Path('.'))` returns `ok=True, checks_total=14, checks_failed=0, failures=[]` — only the pins need refreshing.

## Changes

- Added `tools/rev/fix08_agent2_fam_level_probe.py` (sha256 `eebfea2fa26d146dae9c14419c9f1c815d188494e00c6171bc8ef32b9ec7c708`): independent Capstone/Unicorn native probe.
- Added evidence under `reports/evidence/fix08/agent2/`:
  - `fam_level_native_probe.json` (5,986 B, sha256 `7df642a323f91e4a228a07147fa3ce5801d2baffea58c8214e466dd4703f0616`) — verdict PASS, 341 checks, 0 failures (canonical JSON sha256 `3a71db5eb9e6ace6fd04cb1a39c81cbd878be654b95eee62657a4587f02ae68c`).
  - `fresh_extract_compare.json` (10,633 B, sha256 `5a546344b9077dd28aa281b79fc4175779fe350a95df4d65d7ffbe93d600bae3`) — 59/59 non-index files identical.
  - `levels_json_pin_diff.json` (1,031 B, sha256 `59319350761e103058f289877334ac34d9e62af6133e50024b38cee0a307f9f6`) — only 2 source pin fields differ.
  - `fresh_trace_repro.json` (6,814 B, sha256 `6df2dd5e2b96c503af164c641487edfe0f6ca542eeda3ef64323dfabb0822c69`) — build/run/trace-tool/audit results.
  - `p87_pin_drift.json` (5,585 B, sha256 `69fe5ce4eb846715ef62eaa776932532eefa3c7107709401b75c595117397fbd`) + `p87_*.log.txt` (5 files) — tool outputs.
  - `stale_p20_pins.json` (30,203 B, sha256 `60c4e2ca0e739d641bedeaa4f3c7eb3ca881c93a02fc51839bd0ce15b8cc9802`) — H4 exact patch list.
- Branch `agent-2/help-fix08` at `791a1ccd` (base `origin/main` `b2ebf335` + merge of candidate `origin/agent-2/p95` @ `a520f1f1`). No shared repo docs/tools/tests/artifacts were edited by agent-2, avoiding collision with owner agent-10's golden/docs refresh.
- Temporary builds/runs in `C:\dgps4-a2\work\fix08_agent2\` and fresh extraction in `C:\dgps4-a2\work\orig_extract_check\` (not committed).

## Verification

Commands actually run (all in `C:\dgps4-a2\repo` unless noted):

```
python bin\ps4-fetch.py ensure                                   # C:\dgps4-cache\original, 108 files, exe sha256 9c657b78...
dotnet build -c Release  (tools/gameplay/GameplayExtractor)      # rc=0
dotnet run -c Release --no-build -- --original C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK --out C:\dgps4-a2\work\orig_extract_check --clean   # rc=0, 3651 packages, 0 failures
python tools\rev\fix08_agent2_fam_level_probe.py                 # PASS, checks=341, failures=0
cmake -S C:\dgps4-a2\repo -B C:\dgps4-a2\work\fix08_agent2\build -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER="C:/Program Files/LLVM/bin/clang++.exe" -DDG_BUILD_TESTS=OFF   # rc=0
cmake --build ... --target dg_playthrough -j 4                   # rc=0
dg_playthrough.exe --repo-root C:\dgps4-a2\repo --out ...run1 --trace ...run1\trace.jsonl --summary ...run1\summary.json   # ok=1 records=733 body_records=731 final_tick=2674 final_screen=load sha256=47417b66...
dg_playthrough.exe ... run2                                      # identical bytes, sha256=47417b66...
python tools\parity\p20_trace_tool.py validate --trace run1\trace.jsonl                         # PASS rc=0
python tools\parity\p20_trace_tool.py determinism --trace run1\trace.jsonl --trace run2\trace.jsonl  # PASS rc=0
python tools\parity\p20_trace_tool.py check-golden --trace run1\trace.jsonl --golden analysis\parity\p20_trace_golden.json  # rc=1, 6 mismatches
python tools\parity\p20_trace_tool.py golden --trace run1\trace.jsonl --label p20.full_playthrough --out-golden ...regen_golden.json  # 2595 B sha256 75341afa...
python tools\parity\p20_trace_tool.py check-golden --trace run1\trace.jsonl --golden ...regen_golden.json  # PASS rc=0
python tools\parity\p20_agent47_scoring_flow_audit.py --trace run1\trace.jsonl                    # 77/79 FAIL (entries 559 vs 560; hash 9b591e95 vs be9a6e1a)
python tools\parity\p20_agent47_scoring_flow_audit.py --trace run1\trace.jsonl --session-trace-hash be9a6e1aeb039f74  # 78/79 FAIL (entries only)
python -m unittest tests.parity.test_p20_agent47_scoring_flow_audit -v                            # 9 tests OK
python -m unittest discover -s tests/parity -p "test_p20*.py"                                     # Ran 134 tests in 2.354s OK (skipped=2)
python tools\gameplay\p87_fam_level_conformance.py               # rc=1 stale levels.json pin a5c8bc3e vs 51dc316c
python tools\gameplay\p87_agent43_level_state_vectors.py         # rc=1 stale levels.json pin
python tools\rev\p87_agent57_level_cost_native.py --check        # rc=1 stale levels.json pin
python tools\rev\p87_agent57_level_cost_native.py --cpp-check    # rc=1 stale levels.json pin
python tools\gameplay\p87_agent1_state_contract_verify.py        # rc=1, 5 stale wiring pins; state_rows=5192, wiring_checks=14
# module import + PINS_WIRING=current hashes + audit_wiring(Path('.')) -> ok=True, checks_total=14, checks_failed=0, failures=[]
```

`git diff 168298e0..HEAD --stat` on the five wiring files: `5 files changed, 333 insertions(+), 190 deletions(-)` (content changes from later merges, not whitespace-only).

## Handoff / Next steps

1. Owner agent-10: decide on `src/playthrough/playthrough.cpp:1449` literal fix first (it changes the fresh trace sha256 from `47417b66…` to a new value; then all downstream fresh pins must be recomputed from that run).
2. Apply the tool/test patches in `stale_p20_pins.json` (agent-47 constants + fixture, agent-21 reference flow oracle + test).
3. Rebuild, run `dg_playthrough.exe` twice, confirm determinism; regenerate `p20_full_playthrough.trace.jsonl`, `p20_trace_golden.json` (expect 2,595 B `75341afa…` if the header literal is left as-is), then re-run agent-9/agent-31/agent-35/agent-47 evidence tools; regenerate (or annotate) agent-21 evidence.
4. Update `docs/parity_playthrough.md` lines listed in the JSON; add a p20-report addendum rather than rewriting historical reports; re-run `tests/parity` and full `ctest` and record observed counts (agent-2 observed 134 tests OK, skipped=2 for `test_p20*.py`; agent-1 reported 198/198 ctest on `a520f1f1`).
5. Refresh p87 pins: `levels.json` pin `a5c8bc3e…→51dc316c…` in `p87_fam_level_conformance.py`, `p87_agent43_level_state_vectors.py`, `p87_agent57_level_cost_native.py`; refresh the 5 wiring hashes in `p87_agent1_state_contract_verify.py` (audit_wiring verified 14/14 with current hashes) and fix its pin-failure count field.
6. H3 remains blocked: original per-tick/state-sequence parity needs live original capture (p02/p49 goldens are `gate=false` reference-only; p89 fresh compare 0/6 exact/runtime/semantic; no original save bytes).
