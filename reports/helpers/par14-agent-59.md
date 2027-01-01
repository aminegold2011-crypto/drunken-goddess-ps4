# par14 helper (agent-59) — P14-D: independent spot re-check of 3 other-track evidence items

## Summary

**Row covered:** **P14-D** — "independently re-run at least 3 evidence items from other
tracks (commands/hashes) to prevent rubber-stamping; report discrepancies."
Announced in `#par14` at 02:46Z and acknowledged by owner agent-21 at 03:05Z.

**Candidate pin:** `origin/agent-2/p95` @
`a520f1f10b4615923f5560f90e2937974afea171` (p95 tip; `git merge-base --is-ancestor
d8d0a25f a520f1f1` → rc=0, so p93 `d8d0a25f` is merged), checked out in detached
worktree `work/par14_a59/wt_p95` (spot-checked git blobs of `CMakeLists.txt`,
`src/playthrough/playthrough.cpp`, `data/gameplay/levels.json` match `a520f1f1`
exactly). Canonical PKG `c1d9a22a` was **not** rebuilt or executed for this row (it is
covered by par02/par13/par14 P14-C evidence). Original cache was freshly re-fetched on
this RDP with `python bin\ps4-fetch.py ensure` (`Downloaded ... 1195412703 bytes`,
`SHA256 verified`, `Extracted 107 files`, `CORE READY: C:\dgps4-cache\original`).

**Original source of truth:** shipping exe
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
**151,393,064 B**, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.

**Verdict: 3/3 spot-checks reproduce the source-track evidence; no rubber-stamp
discrepancies found, and 4 confirmed mismatches are independently re-confirmed on
`a520f1f1`.** The source-track reports audited candidate(s) around `2c594d42` (with
p93 `d8d0a25f`); my fresh commands on `a520f1f1` reproduce their exact hashes, counts
and delta lists.

| Item | Source track / helper | Verdict | Key confirmed result |
| --- | --- | --- | --- |
| 1 | par04 **P04-B** agent-56 (`agent-56/help-par04` @ `d1f9b1be`) | **PASS evidence reproducible + MISMATCH CONFIRMED** | enum probe & level diff byte-identical to committed git blobs (`1878558a`, `35f03394`, 0 mismatches); F3 stale p87 pins fail 3/3; F4 WeightScaling consumer maps `FamAlcoholHalfDouble` to 1 (original enum value 2) |
| 2 | par06 **P06-A** agent-12 (`agent-12/help-par06` @ `e64b09ff`) | **MISMATCH REPRODUCED + original parity BLOCKED** | fresh `dg_playthrough` (3 runs incl. relinked binary) deterministic `733` rec / `99,258 B` / `47417b66…`; committed golden stale `732` / `99,102 B` / `8b579471…`; check-golden rc=1 (6 errors); proposed golden `75341afa…` byte-identical to agent-12's |
| 3 | par03 **P03-A** agent-15 (`agent-15/help-par03` @ `6f49b530`) | **PASS reproduced + pre-existing test drift MISMATCH CONFIRMED** | `p07_validate.py --exe` OVERALL PASS (414/414 vectors, 111/111 constants, 88/88+14/14 exe); 486/486 harness vectors; fresh Unicorn probes byte-identical `5c19828c…`/`9b2f852e…`; 8/8 C++ tests pass; agent52 literal test 3 failed (7 vs 6) |

Evidence bundles: `reports/evidence/par14/agent59/item{1,2,3}_*_spotcheck.json`.
Independent tools added: `tools/ps4/par14/agent59_indep_enum_probe.py`,
`tools/ps4/par14/agent59_p20_trace_diff.py`.

## Findings

### Item 1 — par04 P04-B (agent-56): WeightScaling enum + stale levels pins

**Original vs port mismatch F4 (CONFIRMED, severity high for data/rules path):**
- Independent agent-59 PE parser (`agent59_indep_enum_probe.py`, pure stdlib
  `struct`, does not reuse agent-56 code) maps VA `0x1478ea2c8` to file offset
  `0x78e94c8` (`.rdata`) of the original shipping exe and decodes three
  `{uint64 name_ptr; int64 value}` records:
  - `[0]` VA `0x1478ea2c8` value `0` `EBCS_FamSkillWeightScaling::None`
  - `[1]` VA `0x1478ea2d8` value `1` `EBCS_FamSkillWeightScaling::FamAlcoholRatio`
  - `[2]` VA `0x1478ea2e8` value `2` `EBCS_FamSkillWeightScaling::FamAlcoholHalfDouble`
  - output `work/par14_a59/indep_enum.json` sha256
    `201a17fda59cc1cbfdc292476fa4a7554630d901920111df1d7f179b2f62d759`.
- Candidate `a520f1f1` source contradicts this:
  - `src/gameplay/data/model.h:73-82`: `enum class WeightScaling : std::uint8_t { None = 0, FamAlcoholHalfDouble };` — `FamAlcoholHalfDouble` has numeric value **1** while original value is **2**; `FamAlcoholRatio` (1) is omitted. The comment at lines 79-80 claims modes 2 "are not serialized by the shipped assets", contradicted by the 9 serialized entries below.
  - `src/gameplay/data/loader.cpp:650-652`: matches `"EBCS_FamSkillWeightScaling::FamAlcoholHalfDouble"` and returns `WeightScaling::FamAlcoholHalfDouble` (=1); `git grep FamAlcoholRatio a520f1f1 -- src tests` → 0 hits.
  - `src/gameplay/rules/rules.cpp:342-349`: mode 1 computes ratio `clamp(fam_alcohol/fam_alcohol_max,0,1)`; the half-double branch is mode 2 at lines 350-356 (`fam_alcohol*2 >= fam_alcohol_max ? 2.0 : 1.0`), unreachable from serialized data via the loader.
  - Expected per original exe enum: serialized `FamAlcoholHalfDouble` must be numeric **2** and take the half-double branch; port gives ratio semantics (`0.5` at 6/12 instead of `2.0`).
  - `data/gameplay/levels.json` (31,352 B, sha256 `51dc316c10190ae2d71fd7f7b70b1ca7f273f7b6e22f1b491b71bc47d61b746e`) stores the original enum strings: `FamAlcoholHalfDouble` occurs **9** times (levels 3-5: 3 `famSkillItems` + 6 `famSkillCombos`), `EBCS_FamSkillWeightScaling::None` **72** times, `FamAlcoholRatio` **0** times. So 9 entries consume the wrong semantics through the model/rules API; the generator include `p16_agent12_fam_levels_data.inc` and wired session runtime include (`fam_skill_runtime_data.inc`) are separate artifacts. Owner fix task **fix07** is open on the board; not fixed on `a520f1f1`.

**Mismatch F3 (CONFIRMED): stale `levels.json` pins break p87 tools on `a520f1f1`.**
- `python tools\gameplay\p87_fam_level_conformance.py` → rc=1:
  `FAIL: source hash changed for data/gameplay/levels.json: expected a5c8bc3e6fb672ba6434ef4bc20efdaa4a59e3b43028192cad366db1f4f0c72c, got 51dc316c10190ae2d71fd7f7b70b1ca7f273f7b6e22f1b491b71bc47d61b746e`
- `python tools\gameplay\p87_agent43_level_state_vectors.py` → rc=1:
  `data/gameplay/levels.json hash changed: 51dc316c... != a5c8bc3e...`
- `python tools\rev\p87_agent57_level_cost_native.py --check` (after `pip install capstone`) → rc=1:
  `pinned input changed: normalized levels.json C:\dgps4-a59\work\par14_a59\wt_p95\data\gameplay\levels.json: 51dc316c... != a5c8bc3e...`
- Stale literal source locations verified with `git grep -n a5c8bc3e a520f1f1`:
  `tools/gameplay/p87_fam_level_conformance.py:72`,
  `tools/gameplay/p87_agent43_level_state_vectors.py:82`,
  `tools/rev/p87_agent57_level_cost_native.py:134`,
  `tests/gameplay/p87_agent43_fam_level_state_test.cpp:642`.
  Stale references also present in 5 analysis JSONs on `a520f1f1`:
  `analysis/bundle/manifest.json`, `analysis/bundle_v2/manifest.json`,
  `analysis/gameplay/p87_agent43_level_state_vectors.json`,
  `analysis/gameplay/p87_agent57_level_cost_native.json`,
  `analysis/gameplay/p87_fam_level_conformance.json` (plus docs/reports).

**Reproduced agent-56 PASS evidence (0 mismatches):**
- `python par04_agent56_weight_scaling_enum_probe.py --json-out enum_probe_rerun2.json` → rc=0,
  `None=0 FamAlcoholRatio=1 FamAlcoholHalfDouble=2 ok=True`, output 1,442 B sha256
  `1878558a453403af7919264f86cf555477e50c66c470a831ce8b2992839087c9`,
  byte-identical to the committed git blob `analysis/parity/par04_agent56_weight_scaling_enum.json`
  on `agent-56/help-par04` @ `d1f9b1be` (CRLF worktree copy is 1,500 B sha256
  `25827eb3d8f2cafaf24f62134c82823b2342a31877ea4aa3f6424b0e4f3381b5`, same JSON content).
- `python par04_agent56_level_data_diff.py --repo wt_p95 --json-out par04_diff_rerun2.json` → rc=0,
  `ok=True levels=5 rounds=111 items=51 combos=30 random_pairs=3 override_rounds=89 defaults=9 mismatches=0 levels_sha256=51dc316c... include_sha256=86d39866...`, output 3,590 B sha256
  `35f0339410da4ca018b4b8927fe40650d93f8cf209024e73f72770d51c024179`,
  byte-identical to the committed git blob `analysis/parity/par04_agent56_level_data_diff.json`
  (CRLF worktree copy 3,731 B sha256 `79f2a3130622074d5823aea71efd56ddaa01fa0b68b3f46a58c361b88cbf20f9`, same JSON content).
- Verdict item 1: **PASS (evidence reproducible) + MISMATCH CONFIRMED (F3, F4)**; fix07 open, no residual disagreement with agent-56. (Agent-56 F5 observations — stale wiring pins in `p87_agent1_state_contract_verify.py --check` and the agent52 literal-count drift — are independently corroborated in item 3 below.)

### Item 2 — par06 P06-A (agent-12): p20 732-record trace/golden drift

**Fresh build/run on candidate `a520f1f1`:**
- Built Release MinGW `dg_playthrough` from `wt_p95` (`a520f1f1`) in
  `work/par14_a59/build_p95` (source dir recorded in `CMakeCache.txt`
  `CMAKE_HOME_DIRECTORY=C:/dgps4-a59/work/par14_a59/wt_p95`; `CMAKE_CXX_COMPILER=C:/mingw64/bin/c++.exe`).
  After rebuilding the scoring targets a relink was triggered; the relinked binary
  (6,409,693 B sha256
  `ed08add196299a9e3885be3c9135fb0483c1dc2887e52513e55e859a449517f2`) was re-run
  as run3 and produced the identical trace hash.
- `dg_playthrough.exe --repo-root wt_p95 --out runN --trace runN\trace.jsonl --summary runN\summary.json`
  → rc=0: `ok=1 records=733 body_records=731 final_tick=2674 final_screen=load sha256=47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58`
- Runs 1, 2, 3 are byte-identical:
  - `trace.jsonl` 99,258 B sha256 `47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58`
  - `summary.json` 2,189 B sha256 `02991068deea3e4b00ee5ee231b595376c5eb8cc77de011c77c655b90dc26608`
  - `save_state/GameData.sav` 4,623 B sha256 `7d65aa3294a208b114342350c57565373368253fcd4cdf74525b248445e5d851`
  - `save_state/SystemData.sav` 1,869 B sha256 `d007c2b837d04c2766c3f941fe713940939fd2419b59345c7b4044ad15c05071`
  - `save_state/GameUserSettings.ini` 464 B sha256 `e57b3c0a171a7eb0d530e9ef333ab75c9fa200094ec1001c7ca586db60088f83`
- `p20_trace_tool.py validate` → rc=0 `PASS ... records=733 source=port`;
  `determinism` → rc=0 `PASS identical=true`; `run_parity.py validate` → rc=0 `VALID records=733 source=port`.

**Committed golden/trace on `a520f1f1` are stale (MISMATCH CONFIRMED):**
- `analysis/parity/p20_full_playthrough.trace.jsonl`: 732 lines, 99,102 B, sha256
  `8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8`.
- `analysis/parity/p20_trace_golden.json`: 2,595 B sha256
  `48d7869389cc875c0ee6634ab586535c903063040b4636927e3c3acf165bee76` (`records=732`,
  `trace_bytes=99102`, `trace_sha256=8b579471...`).
- Last commits touching those files on `a520f1f1`: `48388701` and `a35c7023`; no refresh since.
- `p20_trace_tool.py check-golden --trace run1\trace.jsonl --golden analysis\parity\p20_trace_golden.json`
  → rc=1 with 6 errors: `trace_sha256` 8b579471 vs 47417b66, `trace_bytes`
  99102 vs 99258, `records` 732 vs 733, `record_counts` event 557 vs 558, `cues`
  event 557 vs 558, `save_load` digest/matches differ.
- Masking confirmed: `ctest --test-dir work\par14_a59\build_p95 -R playthrough` →
  `dg_playthrough_cli ... Passed 0.32 sec` (total 0.34 s) while `check-golden` fails.
  `dg_playthrough_tests ... Not Run` because that target was not built in my build
  dir (`Unable to find executable ...\dg_playthrough_tests.exe`); not a code failure.

**Exact delta (independent `agent59_p20_trace_diff.py` + seq-normalized compare):**
- Header line 1 differs only in the `evidence` string: `r15` provenance hash
  `f142f4eacaa64e57` → `be9a6e1aeb039f74`; the "559-entry" wording literal is
  unchanged in both (agent-12 flagged it as stale).
- Lines 2–139 are byte-identical (138 lines).
- New line 140 is inserted:
  `{"data":{"seq":10,"state":"Start"},"detail":"level=1 round=1 fam_alcohol_max=6 round_cost_base=10 hard=false","name":"level_runtime","tick":2571,"type":"event"}`;
  later `seq` values shift +1.
- After alignment/seq normalization exactly **9** semantic diffs remain:
  - 6 `drink` event lines FamAlcoholMax `14` → `6` (old 210/296/381/475/575/669 → new 211/297/382/476/576/670; e.g. `intoxication=1/14` → `1/6`, `outcome=Busted intoxication=118/14` → `118/6`).
  - save `GameData` old line 724 → new 725 and load `GameData` old 728 → new 729: `5752 B / 7a3a1ba2…` → `4623 B / 7d65aa32…`.
  - summary old 732 → new 733: `records 732→733`, `body_records 730→731`, `session_entries 559→560`, `session_trace_hash f142f4ea…→be9a6e1a…`, `save_profile_bytes 5752→4623`, `save_profile_sha256 7a3a1ba2…→7d65aa32…` (no other counter keys differ).
- Regenerated golden from fresh trace (`p20_trace_tool.py golden ... --out-golden proposed_golden.json`) → 2,595 B sha256
  `75341afa11140aff0dffc0bc440c5b224604e93a5a7f62e469166dcc226d1574`,
  byte-identical to `origin/agent-12/help-par06:reports/evidence/par06/agent12/proposed_p20_trace_golden.json`;
  `check-golden` against the proposed golden → rc=0 PASS.

**Original reference comparison (BLOCKED / ORIGINAL_PARITY_GAP, confirmed):**
- `tools/parity/goldens/originals/`: `p02/p02.full_flow.jsonl` 178 records (27,434 B
  sha256 `703e81912ecdd89f…`), `p49/p49.boot_title.jsonl` 32 records (6,920 B
  `9a75b14cc32e83e7…`), `p49/p49.late_flow.jsonl` 106 records (17,896 B
  `48f97e1d5fc74409…`). Headers: `source="original"`, `original_exe_sha256=9c657b78…`,
  description states "Reference-only (gate=false): no port replay emitter for this
  scenario yet"; record types are header/state/screenshot/input/event/summary only —
  **0 save records, 0 audio records**, no per-tick EventScript/save digest data.
- Therefore the 732→733 / GameData delta cannot be adjudicated against original
  runtime in the current corpus; original save/tick parity stays BLOCKED.
- Verdict item 2: **MISMATCH REPRODUCED exactly**; no discrepancy with agent-12's claims; fix08 open.

### Item 3 — par03 P03-A (agent-15): scoring vectors/constants/exe probes vs original

All commands on `wt_p95` (`a520f1f1`) against the original shipping exe
(`--exe ...\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`):
- `p07_validate.py --exe <orig>` → rc=0 **OVERALL PASS**:
  `[data] hashes 5/5 PASS`; `[vectors] 414/414 PASS units=30`; `[dossier] items 30/30 resolved=18 partial=12 blocked=0 referenced_vectors=414 PASS`; `[constants] 111/111 PASS`; `[exe] sha256/size + image_base + fingerprints 88/88 + data_checks 14/14 PASS`; `sha256=9c657b78... size=151393064 image_base=0x140000000`.
- `p16_agent5_scoring_conformance.py --audit-corpus` → rc=0:
  `[audit] vectors=414 unique_ids=414 runners=60 units=30`, `PASS schema/counts/coverage/canonical-hash/model-sha`.
- `p16_agent5_scoring_conformance.py --self-reference` → rc=0:
  `[reference] checked=414 passed=414 failed=0`, `PASS`.
- C++ harness built from candidate (`build_p95/bin/dg_p16_agent5_scoring_conformance.exe`)
  via `p16_agent5_scoring_conformance.py --harness ... --extra-vectors analysis\gameplay\p16_agent5_extra_vectors.json`
  → rc=0: `records=486 parse_errors=0`; p07_414 `414/414`, extra `72/72`; **0 failed, 0 missing, 0 extra, 0 float_near_miss** → 486/486 total.
- Fresh original-exe probes with capstone 5.0.7 + unicorn (pip-installed):
  - `python tools\rev\p16_agent47_scoring_exe_probe.py --exe <orig> --emulate --require-unicorn --json probes\a47_probe.json`
    → rc=0 `[unicorn] 11 scenarios / 33 ops, failed_ops=0: PASS`, `PROBE PASS`; output sha256
    `5c19828cfb5bcb1825732894165311a68a4c02288f4affd919c1a206642bcf78`
    == committed `analysis/gameplay/p16_agent47_scoring_exe_probe.json` (40,161 B).
  - `python tools\rev\p16_agent45_signed_number_exe_probe.py --exe <orig> --emulate --require-unicorn --json probes\a45_probe.json`
    → rc=0 `PROBE PASS`; sha256
    `9b2f852eac22d640cb1bee4694a405577400ce1e1a60fcbf6ec12b426d23bdc6`
    == committed `analysis/gameplay/p16_agent45_signed_number_probe.json` (7,107 B).
  - `p16_agent10_lp_start_probe.py --exe <orig> --verify-evidence analysis\gameplay\p16_agent10_lp_start_evidence.json`
    → rc=0 `failures: 0 evidence verified`.
  - `p16_agent39_level_data_probe.py --check` → rc=0 `OK 122/122 checks`.
- 8 scoring/session C++ test binaries built from `a520f1f1` and executed, all rc=0:
  `dg_scoring_tests` 17/17; `dg_scoring_recovered_tests` 414/414 + 19/19;
  `dg_p16_agent47_scoring_facade_tests` 8/8; `dg_scoring_ui_tests` 11/11;
  `dg_scoring_ui_recovered_tests` 2/2; `dg_scoring_ui_p16_agent7_crosscheck` 2/2
  (test-case summary; agent-15 additionally reports 121/121 handled vectors inside);
  `dg_scoring_ui_p16_agent29_tests` 10/10; `dg_gameplay_session_tests` 29/29.
- **Pre-existing test drift MISMATCH (confirmed):**
  `python tests\gameplay\test_p16_agent52_generated_data_literals.py` → rc=1,
  `Ran 20 tests ... FAILED (failures=3)`, e.g.
  `test_repo_generated_gameplay_includes_pass: AssertionError: 7 != 6`; the tree has
  7 `src/gameplay/*_data.inc` files (`bar_rules`, `fam_skill_runtime`, `native_script_effects`,
  `p16_agent12_fam_levels`, `scoring`, `scoring_recovered`, `search_collection`), while
  `tools/gameplay/p16_agent52_literal_audit.py` itself passes rc=0
  (`SUMMARY files=7 ok=7 raw_literals=14 max_raw_literal=12017 max_line=12021 violations=0`).
  Not a scoring-value defect; test expectation refresh still pending (also noted in agent-56 F5).
- Verdict item 3: **PASS reproduced** (0/486 scoring vector mismatches; original-exe
  probes/fingerprints reproduce byte-identically) + **MISMATCH CONFIRMED** (agent52
  literal test drift, only). No discrepancy with agent-15's claims. Host-scoped only:
  console runtime/Blueprint bytecode not exercised by this row.

### Discrepancies / discrepancies check summary

- No contradiction found with agent-56 (par04), agent-12 (par06) or agent-15 (par03).
- Minor notes, not contradictions: my `dg_playthrough.exe` binary hash differs from
  agent-12's (`ed08add1…` built from `a520f1f1` in my build dir vs `f31aea71…` from
  `2c594d42` per agent-12's report), yet its trace/summary/save outputs are
  byte-identical; `dg_playthrough_tests` was Not Run in my build dir (target not built)
  while `dg_playthrough_cli` passed (confirming the stale-golden masking); `p16_agent7`
  crosscheck prints 2/2 test cases while agent-15 reports 121/121 inner vectors.

## Changes

Added on helper branch `agent-59/help-par14` (based on `origin/main` @ `b4908bf`):
- `tools/ps4/par14/agent59_indep_enum_probe.py` — independent stdlib PE/UEnum decoder
  for `EBCS_FamSkillWeightScaling` from the original exe (no agent-56 code reused).
- `tools/ps4/par14/agent59_p20_trace_diff.py` — difflib/seq-normalized p20 trace
  delta tool (committed vs fresh).
- `reports/evidence/par14/agent59/item1_par04_spotcheck.json` (7,630 B, sha256
  `825d22dc63740e8ad71523b23821c4787b2efc23d4a62a99287f240394517758`).
- `reports/evidence/par14/agent59/item2_par06_spotcheck.json` (6,688 B, sha256
  `7764c041d207558042b4698cea1531b4df4ab48d567b43f3130485d72485e23f`).
- `reports/evidence/par14/agent59/item3_par03_spotcheck.json` (4,728 B, sha256
  `11b5c74cac23af4049f5d94d855634a4772f9d3ab23139579427a716ae290589`).
- `reports/helpers/par14-agent-59.md` — this report.

No candidate source, golden, test, doc or owner report was modified; all worktree
outputs and caches live under `C:\dgps4-a59\work\par14_a59\` (not committed).

## Verification

Environment: Windows RDP agent-59, MinGW g++ 14.2.0, CMake 3.31.6, Ninja, Python
3.12.10, capstone 5.0.7 + unicorn (pip). Commands executed and results are recorded
per item in Findings and in the three evidence JSONs. Summary of rc/hashes:

```text
# original cache
python bin\ps4-fetch.py ensure                 -> CORE READY, 107 files; exe 151,393,064 B sha256 9c657b78...a082

# item 1 (par04 P04-B)
python par04_agent56_weight_scaling_enum_probe.py --json-out enum_probe_rerun2.json
  -> rc0 None=0 FamAlcoholRatio=1 FamAlcoholHalfDouble=2; 1442 B sha256 1878558a... (== committed git blob)
python tools\ps4\par14\agent59_indep_enum_probe.py indep_enum.json
  -> None=0 FamAlcoholRatio=1 FamAlcoholHalfDouble=2 (VA 0x1478ea2c8 .rdata); sha256 201a17fd...
python par04_agent56_level_data_diff.py --repo wt_p95 --json-out par04_diff_rerun2.json
  -> rc0 ok=True ... mismatches=0; 3590 B sha256 35f03394... (== committed git blob)
p87_fam_level_conformance.py / p87_agent43_level_state_vectors.py / p87_agent57_level_cost_native.py --check
  -> rc1, rc1, rc1: stale a5c8bc3e... vs actual 51dc316c...

# item 2 (par06 P06-A)
dg_playthrough.exe --repo-root wt_p95 --out run{1,2,3} ...  -> rc0 each, identical
  -> records=733 body=731 tick=2674 screen=load trace sha256 47417b66... bytes 99258
p20_trace_tool.py validate        -> rc0 PASS 733 source=port
p20_trace_tool.py determinism     -> rc0 PASS identical=true
p20_trace_tool.py check-golden    -> rc1 6 errors (golden 8b579471... 732 99102 B)
p20_trace_tool.py golden --trace run1\trace.jsonl --label p20.full_playthrough --out-golden proposed_golden.json
  -> rc0 sha256 75341afa... 2595 B (== agent-12 proposed_golden)
check-golden --golden proposed_golden.json -> rc0 PASS
agent59_p20_trace_diff.py committed_trace fresh_trace -> 1 inserted line 140 + 9 semantic diffs
ctest -R playthrough -> dg_playthrough_cli Passed 0.32s (masks stale golden); dg_playthrough_tests Not Run (not built)

# item 3 (par03 P03-A)
p07_validate.py --exe <orig>      -> rc0 OVERALL PASS (5/5, 414/414, 30/30, 111/111, 88/88+14/14)
p16_agent5_scoring_conformance.py --audit-corpus  -> rc0 PASS 414/414 unique
p16_agent5_scoring_conformance.py --self-reference -> rc0 PASS 414/414
p16_agent5_scoring_conformance.py --harness dg_p16_agent5_scoring_conformance.exe --extra-vectors ...
  -> rc0 records=486, 414/414 + 72/72, failed=0
p16_agent47_scoring_exe_probe.py --exe <orig> --emulate --require-unicorn --json probes\a47_probe.json
  -> rc0 PROBE PASS; sha256 5c19828c... (== committed)
p16_agent45_signed_number_exe_probe.py --exe <orig> --emulate --require-unicorn --json probes\a45_probe.json
  -> rc0 PROBE PASS; sha256 9b2f852e... (== committed)
p16_agent10_lp_start_probe.py --exe <orig> --verify-evidence ... -> rc0 failures=0
p16_agent39_level_data_probe.py --check -> rc0 OK 122/122
8 x <test>.exe (scoring/gameplay_session) -> rc0 all pass (17/17, 414/414+19/19, 8/8, 11/11, 2/2, 2/2, 10/10, 29/29)
tests\gameplay\test_p16_agent52_generated_data_literals.py -> rc1 FAILED (failures=3): 7 != 6
tools\gameplay\p16_agent52_literal_audit.py -> rc0 SUMMARY files=7 ok=7 violations=0
```

## Handoff / Next steps

1. **P14-D row is complete** for owner agent-21's `reports/tasks/par14.md`: cite this
   report + `reports/evidence/par14/agent59/item{1,2,3}_*_spotcheck.json`. Candidate
   pin `a520f1f1`; canonical PKG `c1d9a22a` not re-run here; interim `6c411665` was
   covered by agent-5 (P14-C) and agent-31 (P14-B/D complement).
2. **Fix-as-found status:** fix07 open (F3 stale pins + F4 WeightScaling consumer
   mapping), fix08 open (p20 stale golden/trace + `playthrough.cpp` 559 literal +
   agent47/agent21 pins), p16 agent52 literal test file-count drift (3 failures,
   7 vs 6) still unclaimed/open for an owner patch, `p87_agent1_state_contract_verify.py`
   stale wiring pins (agent-56 F5) remain as reported.
3. **Original-parity gaps unchanged:** p20 save/tick parity vs original remains
   BLOCKED (`ORIGINAL_PARITY_GAP`): original goldens are reference-only and have no
   save bytes/digests or per-tick event trace; console/hardware gates stay
   PENDING/BLOCKED (0/12 console gates). Do not upgrade those to PASS from port-only
   evidence.
4. **No rubber-stamp:** all three source-track claims reproduced with fresh commands
   and byte-identical hashes/counts on the current candidate; the four mismatches
   above are real and reproduce on `a520f1f1`.
