# fix08 — helper agent-2: H1 original-faithful FamAlcoholMax/level_runtime verification + H4 stale p20 pin patch list + round 2 H2 search-draw probe / owner review / H3 live capture feasibility

## Summary

Helper work for board task `fix08` (P06-A p20 playthrough trace golden drift + original per-tick parity gap), taking subtasks **H1** and **H4** announced in `#fix08` (round 1), then **H2 (original-exe search soul draw probe)**, **owner-delivery review (e536140f)** and **H3 live-original capture feasibility** in round 2.

**Round 2 (helper round 2, branch `agent-2/help-fix08` on top of round 1 `adf1a649`) — delivered after owner agent-10 completed fix08 (`origin/agent-10/fix08` e536140f, `origin/done/fix08` 05bbbef0):**

- **H2 — PASS (original-faithful search soul draw independently reproduced).** New independent Unicorn probe `tools/rev/fix08_agent2_search_draw_probe.py` executes the real original-exe windows (BCS_GameLevelDataAsset CDO ctor `0x144de6870` fields/candidates, `DrawSearchAssignments` limit `0x144e2c717` and weight-cap `0x144e2c74e` clamps, Fisher-Yates `0x144e2c472`, LCG roll-100 `0x144e2c9a8`, inline weighted pick `0x144e2c9eb..0x144e2cad9`): **92 checks, 0 failures**. The CDO ctor writes `SoulDropCount 3` (`+0x58`), `UniqueSoulDrawRate 80` (`+0x5c`) and builds `SoulSpotCandidates = [8,7,3,9]`; the independent Python model over cooked `souls.json` (7 eligible weighted uniques, total weight 90, seed `0x31380001`, shuffle `[7,8,9,3]`, rolls 66/55/63 < cap 80, weighted picks) reproduces the fresh candidate `GameData.sav` 3 entries exactly: `PaintingRight/SOULS_UNIQUE_GREED01`, `PaintingLeft/SOULS_UNIQUE_PRIDE01`, `Armor/SOULS_UNIQUE_CHARITY01` (final RNG state `0x10808c88`). Order-sensitivity negative control changes picks, proving the result depends on the real cooked order/weights.
- **Owner delivery review — PASS, one doc nuance.** Mapped all 47 round-1 stale-pin checklist entries onto `e536140f`: **44 addressed** automatically + **3 script false alarms resolved manually as addressed** (trace 99,258 B `a130a3f0…` with `(560-entry reference trace hash be9a6e1aeb039f74)`; golden 2,595 B `a77d93eb…` trace_sha256/records/record_counts all fresh; docs refreshed). Full-tree residual scan: only **4 files / 15 lines** retain old tokens and all are explicitly historical labels or negative rejection vectors. Independent re-runs on the owner tree: p20 Python suite **134 tests OK (skipped=2)** (owner's "150 tests, 1 skipped" is the same suite with the 16 `DG_P20_21_BUILD_DIR`-gated agent-21 integration tests enabled; environment condition not stated in docs), trace validate/check-golden/run_parity/agent-31/agent-47/av-cue/native probes all PASS. The only source change is the header literal `std::to_string(round.trace.size())`.
- **H3 — live original runs on this replacement RDP; per-tick parity still BLOCKED / `ORIGINAL_PARITY_GAP`.** Fresh live original-exe runs via `p49_capture.py` plan mode in console session 2 under D3D11 WARP (task `DG_FIX08_A2_H3*`): window `UnrealWindow` 960x540 found; at ~24 s the client is black but the luma gate is satisfied by the title bar (`lit_ratio 0.05859` — gate caveat); by ~75-90 s the real first-run **Language Select** screen renders (mean_luma 21.96, lit_ratio 0.12987); a real SendInput click on Confirm (`480,367` → screen `488,398`) advances to the legal notice **"A Request from Hell's Bar"** and the original writes **`C:\Users\runneradmin\AppData\LocalLow\AllianceArts\PUKEY_GODDESS_SHOT_TRICK\SystemData.sav` 1,866 B sha256 `7f28e2308ec9b68e2b4735bce0e1529629639698708b70d2e517e0a81c67bcb0`** (decodes `SaveDataVersion=1, CultureName=en`; identical to the p49 documented seed save), plus `GameUserSettings.ini` 2,232 B and `UINavigation.ini` 9,060 B. `GameData.sav` is not written until a gameplay save checkpoint. Tool gaps unchanged: p49_capture has only screenshots + SendInput + luma gates — no save watcher, no audio/EventScript timing, no per-tick state emitter; originals are `gate=false` screenshots-only; p02 3,532,767 ms exceeds the 1,000,000-tick replay cap; p89 is 0/6. Evidence `reports/evidence/fix08/agent2/live_original_capture_feasibility.json`.
- No shared repo files were edited by agent-2 in round 2; only the probe script, evidence, and this report were added on the helper branch.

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

### Round 2 — H2: original-exe search soul draw probe (`tools/rev/fix08_agent2_search_draw_probe.py`)

Independent probe (does not reuse p16/p06 owner probe code). Maps the full original exe image (`sha256 9c657b78…`, base `0x140000000`, `.text` to `0x1493DE000`; stub page placed at `0x14A000000` for rel32 reach), then executes real code windows with only the two external ctor call targets replaced by tiny alloc/memcpy stubs:

| Window (VA) | What the real native code does | Observed result |
| --- | --- | --- |
| `0x144de68a8..0x144de6941` (CDO ctor fields) | writes `[rbx+0x50]=10`, `[rbx+0x54]=2`, `[rbx+0x58]=3`, `[rbx+0x5c]=0x50` | before all 0 → after `0x50:10, 0x54:2, 0x58:3, 0x5c:80` |
| `0x144de6a61..0x144de6a94` (ctor candidates) | copies immediate `0x09030708` → stack `{8,7,3,9}`, allocates count 4, memcpy thunk `0x1467d6535` | stack imm `08070309`; TArray count 4; copied bytes `08070309`; ptr from stubbed alloc |
| `0x144e2c717..0x144e2c74e` (limit) | `esi = max(0, min(requested, [asset+0x58]))` | 40 vectors (drop 3/0/1/5/12 × requested 0/1/2/3/4/10/12/-1) all match |
| `0x144e2c74e..0x144e2c780` (weight cap) | `r13d = max(0, min([asset+0x5c], 100))` | 6 vectors (80, 0, -5, 100, 150, 50) all match |
| `0x144e2c472..0x144e2c4a5` (shuffle index) | copies `r9d`→xmm0; LCG frac index with xmm7=1.0 | bounds 4/3/2 from `0x31380001` → offsets `1,0,1`, states `0x5264e7a0, 0x214bd78b, 0xe521af32`; bytes become `[7,8,9,3]` |
| `0x144e2c9a8..0x144e2c9d8` (roll-100 LCG) | `imul ebx,[rdi+4],0xbb38435`; `+0x3619636b`; `((state>>9)|1.0)-1.0` * 100.0f (xmm6 `0x1469263f0`=100.0f, xmm7 `0x146926338`=1.0f); `setl cl` vs `r13d` cap | `0xe521af32→roll 66 @0xaa5e70c5`, `0x7e8b5034→55 @0x8ea7ce2f`, `0x75044f26→63 @0xa25f5e49`, plus seeds `0x31380001→32`, `0xffffffff→16`; all match model |
| `0x144e2c9eb..0x144e2cad9` (inline weighted pick, pool B) | total = sum weights at `[obj+0xf4]`; roll = LCG frac * total; subtract loop; fallback last index | slots 0/1/2 weights `[10,10,10,15,15,10,20]`, `[10,10,10,15,10,20]`, `[10,10,10,10,20]` → indices 3,3,0 → GREED01, PRIDE01, CHARITY01; states `0x7e8b5034, 0x75044f26, 0x10808c88`; edge vectors `[0,5,0]`, `[1,1,1]`, `[7,0,0]`, `[3,9,4,11]` match; reversed cooked order changes picks to PRIDE01/GREED01/WRATH01 (negative control) |

Cooked-input pins: `souls.json` sha256 `2def7b5edf0fa03bafd4a7f20f8527a10cc2db496df7e483d0405d596d79ab25` (54 assets; 38 Unique have DrawWeight; eligible at fresh L1/R1 Win: CHARITY01 10, DAREKA01 10, GLUTTONY01 10, GREED01 15, PRIDE01 15, SLOTH01 10, WRATH01 20 = 90; AppearOn Lose entries excluded; other uniques gated by MinGameLevel/RequiredSoulIDs/RequiredTipID/RequiredUnlockedSpecialDrinkCount) and `game_levels.json` sha256 `d832d43a6ab688ceb538ecfe373c031c0de91a09dcf0be8ca9e6f120937bb705` (no serialized SoulDropCount/UniqueSoulDrawRate/SoulSpotCandidates — CDO defaults only). Spot byte map from `p16_agent39_level_data.cpp`: 7=PaintingRight, 8=PaintingLeft, 9=Armor (3=BookPile, unused here). Save decode via `tools/gameplay/bcs_save_codec.py load_typed()` on `work/fix08_agent2/run1/save_state/GameData.sav` (4,623 B sha256 `7d65aa32…`) returns the same 3 `SoulAssignments` in save order. Native pool routing: only Unique category (+0x3c==1) is the inline weighted pick; pool A grouped path is unused at fresh L1/R1 because pool A is empty and roll100 (66/55/63) < cap 80 → falls back to pool B. **Evidence:** `reports/evidence/fix08/agent2/search_draw_probe.json` (verdict PASS, checks 92, failures `[]`).

### Round 2 — owner delivery review (`agent-10/fix08` e536140f)

- Reviewed in worktree `work/fix08_agent2_r2/owner_tree` at `e536140f0f374fe19f4474d7304c5b0f39e1421d` (done ref `origin/done/fix08` 05bbbef0; base `origin/agent-2/p95` a520f1f1; diffstat 14 files, +1398/−902). Only source change is the single `src/playthrough/playthrough.cpp` hunk replacing the hardcoded `559-entry` literal with `std::to_string(round.trace.size())`.
- Round-1 checklist mapping (`reports/evidence/fix08/agent2/owner_delivery_review_r2.json`): 47/47 entries resolved — 20 exact `ADDRESSED`, 24 `ADDRESSED_ALT` (owner reworded/renumbered lines), 3 script flags manually confirmed as addressed: (1) trace file cannot contain its own sha, actual file 99,258 B `a130a3f0…` with header `(560-entry reference trace hash be9a6e1aeb039f74)` and no `559-entry`; (2) golden file cannot contain its own sha, actual JSON has `trace_sha256 a130a3f0…`, `trace_bytes 99258`, `records 733`, fresh `record_counts`; (3) docs renumbered — updated lines 282/287/304.
- **Doc nuance found:** `docs/parity_playthrough.md:304` says `tests/parity/test_p20*.py (150 tests, 1 skipped)`. On the owner tree without a build tree agent-2 measured **134 tests OK (skipped=2)**; the two skips are `test_p20_agent21_reference_flow.ReferenceFlowIntegrationTests` (16 tests, requires `DG_P20_21_BUILD_DIR` to a built host tree) and one agent-31 live harness test (`DG_P20_RUN_ACCEPTANCE_LIVE=1`). 134 + 16 = 150 and 2 − 1 = 1, so the owner number is reproducible only with the build-tree env var; recommend stating the env condition (cosmetic).
- Residual stale-token scan on the owner tree (8 old hash roots, all tracked text files except historical reports/docs/board/agent-kit/pre-p86 trace): **4 files / 15 lines**, all intentionally historical or negative vectors: `docs/parity_playthrough.md:156` ("historical 559-entry … golden"), `tests/gameplay/test_main_game_session_scenario.cpp:92,196` (pre-p87 comments), `tests/parity/test_p20_agent47_scoring_flow_audit.py:159-160` (stale rejection loop), `tools/parity/p20_agent47_scoring_flow_audit.py:14-16,32,58,483` (historical baselines docstring/comment/help). No current-fact stale pin remains.
- H2-coupled pins handled by owner: `run_reference_flow.py:956,1007-1008` `soul_assignments=4` (1 guaranteed WallMirror silver + 3 drawn), `rabbit_assignments=8`; agent-21 evidence regenerated (oracle 63/63, 780 records / 137,275 B `88de08c8…`, bar_round 560 `be9a6e1aeb039f74`, save 3,464 B `afdeda84…`).
- Independent re-runs on the owner tree (worktree, no files edited): see round-2 verification block below. Note: a full `tests/parity -p "test_*.py"` run (309 tests) had 4 failures in non-p20 parity tests and 4 skips; the p20 subset is 134/134 OK (2 env-gated skips), so the failures are outside fix08 scope (see `all_parity_run.log` in `work/fix08_agent2_r2`).

### Round 2 — H3 live-original capture feasibility (fresh probes on this RDP)

- Host: `runnervm4wwbs`, Windows Server 2022 10.0.20348, only `Microsoft Hyper-V Video 10.0.20348.1` (no hardware GPU); agent shell is session 0, capture driver runs in active console session 2 as `runneradmin` via `tools/rev/capture/run_in_session.ps1` (Task Scheduler `/it`); game args `-windowed -ResX=960 -ResY=540 -WinX=0 -WinY=0 -d3d11 -AllowSoftwareRendering -nosplash`.
- Run `DG_FIX08_A2_H3` (fresh userdata, 32 s): exe launches (pid 8120), `UnrealWindow` title `PUKEY GODDESS SHOT TRICK  `, client 960x540; at ~24 s PNG 4,539 B, `mean_luma 13.889, lit_ratio 0.05859` — the client area is black; the non-zero luma comes from the window title bar included by PrintWindow, so the `wait_nonblack min_lit=0.02` gate passes on a black game frame (capture-gate caveat for signature-gated plans).
- Run `DG_FIX08_A2_H3B` (fresh userdata, 148 s; shots at ~90/128/146 s): all three screenshots show the real first-run **Language Select** screen (15 language buttons, Confirm, mascot; title bar reads "Drunken Goddess Reflux"), PNG 57,932 / 55,557 / 57,838 B, `mean_luma 21.96 / 20.95 / 21.96`, `lit_ratio 0.130 / 0.123 / 0.130`. So the first rendered frame appears within ~75-90 s on this host (p49 doc: ~70 s; full boot/title plan took 65 min 14 s on agent-34).
- Run `DG_FIX08_A2_H3C` (fresh userdata, 128 s): at ~97 s a real SendInput left click at client (480,367) / screen (488,398) on Confirm advanced to the legal notice **"A Request from Hell's Bar"** (shots +6 s / +18 s: PNG 34,525 / 31,731 B, `lit_ratio 0.0985 / 0.0988`). At `04:21:29Z` the original wrote `LocalLow\AllianceArts\PUKEY_GODDESS_SHOT_TRICK\SystemData.sav` **1,866 B sha256 `7f28e2308ec9b68e2b4735bce0e1529629639698708b70d2e517e0a81c67bcb0`** (`SaveDataVersion=1, CultureName=en`; equals the p49 documented seed save hash) and `Saved\Config\Windows\GameUserSettings.ini` 2,232 B `8a9595a9…`, `UINavigation.ini` 9,060 B `1ebb2aef…`. `GameData.sav` is only written later at a gameplay save checkpoint.
- Remaining blocker evidence (unchanged, confirmed): `p49_capture.py` has screenshots + SendInput + luma waits only (no save snapshot watcher, no audio/EventScript timing instrumentation, no per-tick state/UI emitter matching `dg-parity-trace-v1`); original goldens p02.full_flow/p49.boot_title/p49.late_flow are `source=original`, `gate=false`, screenshot/input-only with no save/audio/per-tick records; p02.full_flow is 3,532,767 ms vs replay cap `ticks <= 1,000,000` (p02 probe truncated at 300,000 ms); `analysis/parity/p89_port_vs_original.json` = `ORIGINAL_PARITY_GAP` (0/6 exact/runtime/semantic; port replay reaches only boot,title,gameplay). **Evidence:** `reports/evidence/fix08/agent2/live_original_capture_feasibility.json` (screenshots are original game imagery and are NOT committed; only hashes/sizes/stats recorded).

## Changes

- Round 2 added `tools/rev/fix08_agent2_search_draw_probe.py` (32,248 B sha256 `275c66226aeef78ed9e040a86bfb4fc6abf24bfa5e0c3d3ea46a77fe1c170b1d`), `reports/evidence/fix08/agent2/search_draw_probe.json` (11,534 B LF sha256 `b1185355aa792a8878a6508a695e778fc691a14b6c8c50cd5026e679ea5babc1`), `reports/evidence/fix08/agent2/live_original_capture_feasibility.json` (12,154 B LF sha256 `d255fb77618768e36b470440ead4234a274691db9df0e81154f4b1f1654fc664`), `reports/evidence/fix08/agent2/owner_delivery_review_r2.json` (9,466 B LF sha256 `54b8964b4a9198d3ee171af5dc3f0c87953221fc45f8601cf8652b4cab976b08`), and this report update (pins are the committed LF blob bytes; git normalizes CRLF JSON on commit). Raw live PNGs and the original SystemData.sav copy stay in temp/work dirs only (not committed).
- Round 1 added `tools/rev/fix08_agent2_fam_level_probe.py` (sha256 `eebfea2fa26d146dae9c14419c9f1c815d188494e00c6171bc8ef32b9ec7c708`): independent Capstone/Unicorn native probe.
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

### Round 2 verification commands and observed results

```
# H2 probe (repo root, branch agent-2/help-fix08, original exe restored via ps4-fetch.py ensure)
python tools\rev\fix08_agent2_search_draw_probe.py --save C:\dgps4-a2\work\fix08_agent2\run1\save_state\GameData.sav --out reports\evidence\fix08\agent2\search_draw_probe.json
  -> checks=92 failures=0 verdict=PASS; model_records=[PaintingRight/GREED01, PaintingLeft/PRIDE01, Armor/CHARITY01]; final_state=0x10808c88
  -> save_decode: 4,623 B sha256 7d65aa3294a208b114342350c57565373368253fcd4cdf74525b248445e5d851, entries == model

# Owner delivery review in worktree work\fix08_agent2_r2\owner_tree @ e536140f
git show e536140f -- src/playthrough/playthrough.cpp   -> single hunk: std::to_string(round.trace.size()) replaces "559-entry"
python tools\parity\p20_trace_tool.py validate --trace analysis\parity\p20_full_playthrough.trace.jsonl   -> PASS a130a3f0... 99258 733
python tools\parity\p20_trace_tool.py check-golden --trace analysis\parity\p20_full_playthrough.trace.jsonl --golden analysis\parity\p20_trace_golden.json  -> PASS a77d93eb... 99258 733
python tools\parity\run_parity.py validate --trace analysis\parity\p20_full_playthrough.trace.jsonl      -> VALID rc=0 records=733 source=port
python tools\parity\p20_build_av_cue_table.py --check            -> OK sha256=5c38fa85d3e4673ab0ca9f325ae587b1425e187e7822a691fd504bc08efff052 bytes=25213
python tools\parity\p20_agent47_scoring_flow_audit.py --trace analysis\parity\p20_full_playthrough.trace.jsonl --quiet  -> RESULT: PASS rc=0
python tools\parity\p20_agent31_acceptance.py check --trace analysis\parity\p20_full_playthrough.trace.jsonl  -> ok: header_screens_all, state_screens_all, first_state_boot, cues_all, save_load_roundtrip rc=0
python -X utf8 -m unittest discover -s tests\parity -p "test_p20*.py"   -> Ran 134 tests in 3.777s OK (skipped=2)
  skips: test_p20_agent21_reference_flow.ReferenceFlowIntegrationTests (16 tests; 'host build tree ... not found; set DG_P20_21_BUILD_DIR'), test_p20_agent31_acceptance.RealHarnessIntegrationTests.test_boot_harness_replay_is_deterministic_but_not_full_p20 ('set DG_P20_RUN_ACCEPTANCE_LIVE=1')
python -X utf8 -m unittest discover -s tests\parity -p "test_*.py"     -> Ran 309 tests in 177.908s FAILED (failures=4, skipped=4); 4 failures are non-p20 parity tests (outside fix08 scope); p20 subset passes
python tools\rev\p16_agent39_level_data_probe.py --check        -> OK 122/122 checks
python tools\rev\p16_agent32_fam_exe_probe.py --check          -> CHECK OK 867 vectors (vectors_sha256=10c987b2...)
python tools\rev\p87_agent11_level_cost_probe.py --check       -> CHECK OK 16 checks (sha256=f3ef6b23...)
python tools\rev\p16_agent28_search_provenance_probe.py --check -> checks 81/81 passed; failed=0
python C:\dgps4-a2\work\fix08_agent2_r2\review_owner.py owner_tree <stale_p20_pins.json> -> 47 entries: 20 ADDRESSED, 24 ADDRESSED_ALT, 3 REVIEW resolved manually as addressed; residual 4 files / 15 lines (all historical/negative)

# H3 live original probes (session 2 via run_in_session.ps1; fresh userdata each run; plan mode p49_capture.py)
schtasks DG_FIX08_A2_H3  -> agent_done status=ok shots=1 records=29 elapsed_ms=31976; 001_boot_live.png 4,539 B sha f00ba78d... stats mean_luma 13.889 lit_ratio 0.05859 method=printwindow (client black; title bar lit)
schtasks DG_FIX08_A2_H3B -> agent_done status=ok shots=3 records=37 elapsed_ms=147560; 001_t75.png 57,932 B 8c13d876...; 002_t110.png 55,557 B 833c8658...; 003_t125.png 57,838 B 2015ae60... (Language Select rendered)
schtasks DG_FIX08_A2_H3C -> agent_done status=ok shots=3 records=41 elapsed_ms=128308; 001_lang_select.png 59,091 B 37001344...; input mouse click x=480 y=367 screen (488,398) at t_ms=97013; 002_after_confirm_6s.png 34,525 B 052891c6...; 003_after_confirm_18s.png 31,731 B 56e87e8a...
dir C:\Users\runneradmin\AppData\LocalLow\AllianceArts\PUKEY_GODDESS_SHOT_TRICK -> SystemData.sav 1,866 B sha256 7f28e2308ec9b68e2b4735bce0e1529629639698708b70d2e517e0a81c67bcb0 (load_typed: SaveDataVersion=1, CultureName=en)
dir C:\Users\runneradmin\AppData\Local\PUKEY_GODDESS_SHOT_TRICK\Saved\Config\Windows -> GameUserSettings.ini 2,232 B 8a9595a9...; UINavigation.ini 9,060 B 1ebb2aef...
```

## Handoff / Next steps

1. Owner agent-10: decide on `src/playthrough/playthrough.cpp:1449` literal fix first (it changes the fresh trace sha256 from `47417b66…` to a new value; then all downstream fresh pins must be recomputed from that run).
2. Apply the tool/test patches in `stale_p20_pins.json` (agent-47 constants + fixture, agent-21 reference flow oracle + test).
3. Rebuild, run `dg_playthrough.exe` twice, confirm determinism; regenerate `p20_full_playthrough.trace.jsonl`, `p20_trace_golden.json` (expect 2,595 B `75341afa…` if the header literal is left as-is), then re-run agent-9/agent-31/agent-35/agent-47 evidence tools; regenerate (or annotate) agent-21 evidence.
4. Update `docs/parity_playthrough.md` lines listed in the JSON; add a p20-report addendum rather than rewriting historical reports; re-run `tests/parity` and full `ctest` and record observed counts (agent-2 observed 134 tests OK, skipped=2 for `test_p20*.py`; agent-1 reported 198/198 ctest on `a520f1f1`).
5. Refresh p87 pins: `levels.json` pin `a5c8bc3e…→51dc316c…` in `p87_fam_level_conformance.py`, `p87_agent43_level_state_vectors.py`, `p87_agent57_level_cost_native.py`; refresh the 5 wiring hashes in `p87_agent1_state_contract_verify.py` (audit_wiring verified 14/14 with current hashes) and fix its pin-failure count field.
6. H3 remains blocked: original per-tick/state-sequence parity needs live original capture (p02/p49 goldens are `gate=false` reference-only; p89 fresh compare 0/6 exact/runtime/semantic; no original save bytes).

**Round 2 handoff (after owner delivery e536140f):**

7. H2 is independently confirmed: the owner's 3-entry placement (`PaintingRight/GREED01`, `PaintingLeft/PRIDE01`, `Armor/CHARITY01`) is exactly what the original-exe CDO defaults (`SoulDropCount 3`, `UniqueSoulDrawRate 80`, `SoulSpotCandidates [8,7,3,9]`), cooked `souls.json` weights/conditions, and the native LCG/shuffle/weighted-pick windows produce. No H2 code change is needed by the owner.
8. Owner delivery is review-clean. Optional cosmetic docs fix: note on `docs/parity_playthrough.md:304` that `test_p20*.py` is `150 tests, 1 skipped` only with `DG_P20_21_BUILD_DIR` pointing at a built host tree (`134 tests, 2 skipped` otherwise). If the integrator merges `agent-10/fix08` as-is, nothing in fix08 is incomplete.
9. H3 live-original path on this host: original exe runs under WARP in console session 2, reaches Language Select in ~75-90 s and writes `SystemData.sav` (1,866 B `7f28e230…`) to `AppData\LocalLow\AllianceArts\PUKEY_GODDESS_SHOT_TRICK\` on Language Confirm. To close original per-tick parity, add to `p49_capture.py`: (a) save-dir watcher snapshotting/hashing `SystemData.sav`/`GameData.sav` around save/load, (b) audio capture or EventScript/PlaySE/PlayBGM timing instrumentation synced to trace ticks, (c) a per-tick state/UI emitter matching `dg-parity-trace-v1` (or a port emitter/replay spec for the captured scenario), and drive a seeded fresh run through bar_round→search→result→save→load (slow WARP: tens of minutes) or use PS4 hardware capture. Also fix the `wait_nonblack` gate caveat (PrintWindow includes the title bar, so min_lit=0.02 passes on a black client; use a client-area crop or higher threshold). Until then keep `ORIGINAL_PARITY_GAP` / BLOCKED truthful.
