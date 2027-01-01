# par03 — P03-A: p86 scoring vectors/tests vs original exe logic, constants and tables (helper agent-15)

## Summary

**Row:** P03-A — "run p86 scoring tests/vectors and derive the expected values from original exe
logic/constants/tables; report exact mismatch count and diff rows".

**Pinned candidate:** `origin/agent-2/p95 @ 2c594d427ecd8ce812937b0572227aa940326d69`
(p86 `3249452b` confirmed ancestor with `git merge-base --is-ancestor 3249452b HEAD` → rc=0;
canonical PKG `c1d9a22a` as pinned by the par03 owner — not rebuilt or executed in this row).

**Original source of truth:**
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
size **151,393,064 B**, sha256 **9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082**,
image base `0x140000000`.

**Verdict for P03-A (host-scoped): PASS.**
- Scoring vector mismatches: **0 / 486** expected outputs
  (414 p07 vectors + 72 supplemental extra vectors): 0 failed, 0 missing, 0 extra,
  0 float near misses. **Diff rows: none.**
- `p07_validate.py` against the original exe: **OVERALL PASS** — data hashes 5/5,
  vectors 414/414 (30 units), dossier 30/30 (resolved=18, partial=12, blocked=0),
  known constants 111/111, exe fingerprints 88/88, exe data checks 14/14.
- All 8 scoring/session C++ test binaries built from the candidate pass (rc=0):
  `dg_scoring_tests` 17/17, `dg_scoring_recovered_tests` 414/414 + 19/19,
  `dg_p16_agent47_scoring_facade_tests` 8/8, `dg_scoring_ui_tests` 11/11,
  `dg_scoring_ui_recovered_tests` 2/2, `dg_scoring_ui_p16_agent7_crosscheck` 121/121 + 2/2,
  `dg_scoring_ui_p16_agent29_tests` 10/10, `dg_gameplay_session_tests` 29/29.
- Fresh original-exe probes (static + capstone + Unicorn emulation) reproduce the committed
  probe evidence **byte-identically**: `p16_agent47_scoring_exe_probe.json` sha256
  `5c19828c…` (11 scenarios / 33 ops, 46/46 tick anchors, 37/37 disasm anchors) and
  `p16_agent45_signed_number_probe.json` sha256 `9b2f852e…` (13 builder scenarios / 15 ops).
  `p16_agent10_lp_start_probe.py --verify-evidence` reports failures: 0;
  `p16_agent39_level_data_probe.py --check` reports OK 122/122.

**Separate integration finding (not a scoring-value mismatch):** the Python test
`tests/gameplay/test_p16_agent52_generated_data_literals.py` has **3 failing assertions**
on the integrated candidate (17 passed): it hard-codes an expected count of **6** generated
`src/gameplay/*_data.inc` files while the candidate tree contains **7**. The literal audit
tool itself exits 0 (`PASS files=7 raw_literals=14 max_raw_literal=12017 max_line=12021
violations=0`). Exact diff rows are in Findings §4; fix belongs to the integrating owner
(not modified on this helper report branch).

**Honest scope/limits:** this row verifies host scoring logic/vectors against the original
exe and cooked tables. It does not run the PS4 console/PKG, live game runtime, or Blueprint
bytecode. The p07 dossier's 12 partial items and 15 documented blockers remain open
(listed in Findings §5), and the package-level console/release status is unchanged
(BLOCKED per the p95 evidence bundle; not upgraded by this report).

## Findings

### 1. p07 vector corpus, reference model and original-exe validation

Commands (cwd `C:\dgps4-a15\work\wt_par03`, detached worktree at `2c594d42`):

```
python tools\gameplay\p07_validate.py --exe "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
python tools\gameplay\p07_validate.py --emit-vectors
python tools\gameplay\p16_agent5_scoring_conformance.py --audit-corpus
python tools\gameplay\p16_agent5_scoring_conformance.py --self-reference
```

Exact output of `p07_validate.py`:

```
[data]     hashes 5/5 PASS
[vectors]  414/414 PASS units=30
[dossier]  items 30/30 resolved=18 partial=12 blocked=0 referenced_vectors=414 PASS
[constants] 111/111 PASS
[exe]      sha256/size + image_base + fingerprints 88/88 + data_checks 14/14 PASS
           sha256=9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082 size=151393064 image_base=0x140000000
OVERALL PASS
```

What these checks actually read/verify (from `tools/gameplay/p07_validate.py`):
- `[data]`: sha256 of the 5 cooked-data inputs (`DT_PlayerLevelStatus.json`,
  `main_game_rule.json`, `game_levels.json`, `skill_items.json`, `key_items.json`).
- `[vectors]`: loads `analysis/gameplay/scoring_vectors.json`, checks schema,
  `model_sha256 == sha256(p07_scoring_model.py)`, unique ids, and **re-runs all 414 cases**
  through the Python reference model, comparing stored expected outputs and metadata.
- `[dossier]`: `analysis/gameplay/scoring_recovered.json` structure and vector references.
- `[constants]`: 111 independent value assertions on tables, rule defaults, recovered formulas,
  rank/advance logic, descriptor VAs and coin/overkill vectors.
- `[exe]`: PE parse of the original shipping exe, checks sha256/size/image base, reads
  88 16-byte function-entry fingerprints and 14 data ranges at declared VAs from the exe.

`--emit-vectors` regenerated `scoring_vectors.json` (414 vectors, 244,126 B) with
**identical sha256 before and after**: `2bbea42d1118c1cf201acd3f193462deb74004820a304cc5fba2b7cec9c9b7e7`
(`git status` clean for the file).

Corpus audit (`--audit-corpus`, rc=0):

```
[audit] analysis\gameplay\scoring_vectors.json bytes=244126 canonical_bytes=164377
[audit] canonical_sha256=41d5367e1d377d84856471f3e3e852f343ca1a84544c23cb2328dba36b3bdd36
[audit] vectors=414 unique_ids=414 runners=60 units=30
[audit] model_sha256=cd6943953b9fbdfd6063a249125385cb94ef0bb43056468e88faec0769249264
[audit] PASS schema/counts/coverage/canonical-hash/model-sha
[result] PASS
```

Self-reference (`--self-reference`, rc=0):

```
[reference] checked=414 passed=414 failed=0
[reference] PASS p07 model reproduces all stored expected outputs
[result] PASS
```

### 2. Port vs expected-output conformance (exact mismatch count)

Build (host Release, Ninja, g++ 14.2.0; CMake 3.31.6; Python 3.12.10):

```
cmake -S C:\dgps4-a15\work\wt_par03 -B C:\dgps4-a15\work\build_par03_a15 -G Ninja -DCMAKE_BUILD_TYPE=Release -DDG_BUILD_TESTS=ON -DCMAKE_CXX_COMPILER=g++
cmake --build C:\dgps4-a15\work\build_par03_a15 --target dg_scoring_tests dg_scoring_recovered_tests dg_p16_agent47_scoring_facade_tests dg_p16_agent5_scoring_conformance dg_scoring_ui_tests dg_scoring_ui_recovered_tests dg_scoring_ui_p16_agent7_crosscheck dg_scoring_ui_p16_agent29_tests dg_gameplay_session_tests -j 8
```

Harness comparison (rc=0):

```
python tools\gameplay\p16_agent5_scoring_conformance.py --harness C:\dgps4-a15\work\build_par03_a15\bin\dg_p16_agent5_scoring_conformance.exe --extra-vectors analysis\gameplay\p16_agent5_extra_vectors.json
```

```
[harness] exec: C:\dgps4-a15\work\build_par03_a15\bin\dg_p16_agent5_scoring_conformance.exe --vectors C:\dgps4-a15\work\wt_par03\analysis\gameplay\scoring_vectors.json --extra-vectors analysis\gameplay\p16_agent5_extra_vectors.json
[harness] exit=0 records=486 parse_errors=0
[compare:p07_414] total=414 passed=414 failed=0 missing=0 extra=0 float_near_miss=0
[compare:p07_414] PASS 414/414 exact expected conformance
[compare:extra] total=72 passed=72 failed=0 missing=0 extra=0 float_near_miss=0
[compare:extra] PASS 72/72 exact expected conformance
[result] PASS
```

Independent re-check of the raw 486-record JSONL output
(`C:\dgps4-a15\work\par03_a15_harness_out.jsonl`) against the expected outputs stored in
`scoring_vectors.json` (414) and `p16_agent5_extra_vectors.json` (72), matching by id and
comparing `runner` + `output` for equality (no tolerance):

```
records 486 unique 486 expected_total 486 base 414 extra 72
matched 486 mismatches 0 missing 0 unknown 0
exact_equal_ids 486
```

**Mismatch count: 0; diff rows: none.**

Provenance note: `p16_agent5_extra_vectors.json` meta states the 72 supplemental vectors
(18 runners) were hand-derived by agent-5 from the recovered formulas/exe constants and
checked with independent arithmetic, not generated by `p07_vectors.py` or
`scoring_recovered.cpp`. They test the port against independently written expectations,
but they are not original-runtime traces.

C++ scoring test binaries (all rc=0, outputs captured in `C:\dgps4-a15\work\par03_a15_tests.txt`):

| Binary | Result |
|---|---|
| `dg_scoring_tests` | `Summary: 17/17 tests passed, 0 failed checks` |
| `dg_scoring_recovered_tests` | `scoring recovered conformance vectors: 414/414 matched (0 failed)`; `Overkill NaN/SSE behavior checks: 19/19 passed` |
| `dg_p16_agent47_scoring_facade_tests` | `Summary: 8/8 tests passed, 0 failed checks` |
| `dg_scoring_ui_tests` | `Summary: 11/11 tests passed, 0 failed checks` |
| `dg_scoring_ui_recovered_tests` | `2/2 tests passed` (slice vectors matched 94/414; edge cases pass) |
| `dg_scoring_ui_p16_agent7_crosscheck` | `121/121 handled vectors matched, 0 mismatched (118 executable + 3 contract/metadata; 24/145 outside recovered_result_composition)`; `2/2 tests passed` |
| `dg_scoring_ui_p16_agent29_tests` | `Summary: 10/10 tests passed, 0 failed checks` |
| `dg_gameplay_session_tests` | `Summary: 29/29 tests passed, 0 failed checks` |

### 3. Fresh original-exe probes and independent table derivation

All probes were run with the original exe path above and rc=0.

- `python tools\rev\p16_agent47_scoring_exe_probe.py --exe <orig> --emulate --require-unicorn --json C:\dgps4-a15\work\par03_a15_exe_probe_emulated.json`
  - `[static] descriptor table + 9 fingerprints + 46 tick byte anchors: PASS`
  - `[capstone] 84 insns, anchors 37/37, ret@0x144e762ba=True` (capstone 5.0.7)
  - `[unicorn] 11 scenarios / 33 ops, failed_ops=0: PASS` (unicorn 2.1.4)
  - Fresh JSON is **byte-identical** to committed `analysis/gameplay/p16_agent47_scoring_exe_probe.json`:
    both sha256 `5c19828cfb5bcb1825732894165311a68a4c02288f4affd919c1a206642bcf78`,
    semantic deep-compare `True`, 0 diffs (a prior static-only run differed only by the
    absent `unicorn` block; after installing unicorn 2.1.4 the full emulated output matches).
  - Scenarios cover slide/fade tick behavior, non-dyadic dt/duration, NaN duration/dt,
    negative dt, zero durations, hide-before-show; descriptor table at `0x14793c9e0` with
    LP fallback VA `0x14793caf0`; 9 function fingerprints.
- `python tools\rev\p16_agent45_signed_number_exe_probe.py --exe <orig> --emulate --require-unicorn --json C:\dgps4-a15\work\par03_a15_signed_probe_emulated.json`
  - `[static] fingerprints 7/7 + byte anchors 54/54 + literals 5/5 + call targets 7/7: PASS`
  - `[unicorn] options_default + formatter_ctor + 13 builder scenarios / 15 ops, failed_ops=0: PASS`
  - Emulated formatting: `0->'0'`, `999->'999'`, `1000->'1,000'`, `1234->'1,234'`,
    `10000->'10,000'`, `1234567->'1,234,567'`, `2147483647->'2,147,483,647'`,
    `2147483648->'2,147,483,648'`, `9223372036854775807->'9,223,372,036,854,775,807'`,
    grouping=0 `1234->'1234'`.
  - Fresh JSON **byte-identical** to committed `analysis/gameplay/p16_agent45_signed_number_probe.json`:
    sha256 `9b2f852eac22d640cb1bee4694a405577400ce1e1a60fcbf6ec12b426d23bdc6`.
- `python tools\rev\p16_agent10_lp_start_probe.py --exe <orig> --verify-evidence analysis\gameplay\p16_agent10_lp_start_evidence.json`
  - exe sha256/size match; `DT_PlayerLevelStatus.json` sha256 `f8f6cfe5…` rows=20;
    fingerprints=17, instruction_anchors=58; fresh_new_game difficulty 0/1/2/255 → level=1
    lp=0 max_lp=0; LP bands `{0:[1,2], 1:[3,4,5], 2:[6,7,8,9], 3:[10..20]}`;
    `failures: 0`; evidence verified.
- `python tools\rev\p16_agent39_level_data_probe.py --exe <orig> --check`
  - `p16 agent-39 probe: OK 122/122 checks; evidence matches ...\p16_agent39_level_data_evidence.json`
- Independent direct table derivation (standalone stdlib Python, imports only `json`,
  does **not** import `p07_scoring_model` or `p07_vectors`), using
  `analysis/gameplay/extracted/data/tables/DT_PlayerLevelStatus.json`
  (sha256 `f8f6cfe5…`, 20 rows):
  - cumulative normal XP prefix sums = `H1_U01_001` expected
    `[0,30,63,…,1372]`; cumulative hard XP = `H1_U01_002` expected
    `[0,33,71,…,1934]`;
  - `get_level_row` rows 1 and 20 equal stored expected; levels 0 and 21 → null;
  - default max player level = rowCount = 20;
  - 11 real `calc_level_for_xp` threshold vectors (`xp` 0/29/30/62/63/100/INT_MAX normal,
    32/33/70/71 hard) recomputed from prefix sums all match.
  - **18/18 checks passed, 0 failed.**
- Generated scoring data freshness (rc=0 both):
  - `python tools\gameplay\gen_scoring_data.py --check` →
    `up to date: src\gameplay\scoring_data.inc (52699 bytes, sha256 45ebc740f4c3197e10a934d7f63861acc1585475bb09da7e1ad8aa913b0572a4)`
  - `python tools\gameplay\gen_scoring_recovered_data.py --check` →
    `ok src\gameplay\scoring_recovered_data.inc sha256=0d4a4b27d60802e9272001d485b19eb97d1f7efe33b2d35fc44861616e91f20c`
- Clean-room audit (`python tools\gameplay\p16_agent57_cleanroom_audit.py --diff`, rc=0):
  `new unclassified generic markers: 0`, `drift items: 219` (existing classified baseline
  drift, same as reported by p86 owner).

### 4. Python test suites and the one failing suite (exact diff rows)

Ran with pytest installed locally on this RDP (`pytest` and `unicorn 2.1.4` installed via
pip; not committed).

| Test file | Result |
|---|---|
| `tests/gameplay/test_p16_agent45_signed_number.py` | 8 passed, 20 subtests passed |
| `tests/gameplay/test_p16_agent10_lp_start_probe.py` | 11 passed |
| `tests/gameplay/test_p16_agent4_result_ui_audit.py` | 20 passed, 19 subtests passed |
| `tests/gameplay/test_p16_agent57_cleanroom_audit.py` | 16 passed, 1 skipped (`target files changed since baseline 0b1f537; run tool --diff to review drift`) |
| `tests/parity/test_p20_agent47_scoring_flow_audit.py` | 9 passed |
| `tests/rev/test_p16_agent39_level_data_probe.py` | 8 passed |
| `tests/gameplay/test_p16_agent52_generated_data_literals.py` | **3 failed, 17 passed** |

Exact failing assertions in `test_p16_agent52_generated_data_literals.py` (same root cause,
expected file count 6 vs actual 7):

| Test | Expected | Actual (candidate `2c594d42`) | Location |
|---|---|---|---|
| `test_repo_generated_gameplay_includes_pass` | `report["summary"]["files"] == 6` | `7` (assertion `7 != 6`) | line 201 |
| `test_cli_json_is_canonical_and_deterministic` | `data["summary"]["files"] == 6` | `7` (assertion `7 != 6`) | line 267 |
| `test_cli_subprocess_check_passes` | stdout contains `PASS files=6` | `PASS files=7 raw_literals=14 max_raw_literal=12017 max_line=12021 violations=0` | line 274 |

Root cause evidence:
- `tools/gameplay/p16_agent52_literal_audit.py` audits `DEFAULT_GLOB = "src/gameplay/*_data.inc"`.
  On the candidate the 7 matching files are: `bar_rules_data.inc`,
  `fam_skill_runtime_data.inc`, `native_script_effects_data.inc`,
  `p16_agent12_fam_levels_data.inc`, `scoring_data.inc`, `scoring_recovered_data.inc`,
  `search_collection_data.inc`.
- The test was authored in `5e0828a3`; that commit's tree has only 5 matching files
  (`bar_rules`, `fam_skill_runtime`, `scoring_data`, `scoring_recovered_data`,
  `search_collection`). Two files were added by later integration merges:
  `native_script_effects_data.inc` (added in `164d0491`, p15) and
  `p16_agent12_fam_levels_data.inc` (added in `1f5b02e2`, p16 agent-12). The test's
  hard-coded expectation of 6 is stale for the integrated candidate (comment says
  "5 audited by agent-52 plus p16_agent12_fam_levels_data.inc", missing the other added file).
- The audit itself passes for all 7 files (`all_ok=True`, `files=7`, `ok=7`,
  `violations=0`, `raw_literals=14`, `max_raw_literal=12017`, `max_line=12021`), including
  `scoring_recovered_data.inc`. **This is not a scoring vector/formula/value mismatch.**

### 5. Pinned hashes and documented limitations

Input/evidence hashes on the candidate worktree (`2c594d42`):

| Artifact | Size (B) | sha256 |
|---|---:|---|
| `analysis/gameplay/scoring_vectors.json` | 244,126 | `2bbea42d1118c1cf201acd3f193462deb74004820a304cc5fba2b7cec9c9b7e7` (canonical `41d5367e…`) |
| `analysis/gameplay/p16_agent5_extra_vectors.json` | 41,794 | `d730d2b71f398046c1557bc50c839e83f9a2cbc21b958c590dd059796d72fbd3` |
| `analysis/gameplay/scoring_recovered.json` | 80,687 | `4dd09a445f1672f57a3f031dd1e77973bb3fcfad483d22ec765eb89af6aa8341` |
| `analysis/gameplay/p16_agent47_scoring_exe_probe.json` | 40,161 | `5c19828cfb5bcb1825732894165311a68a4c02288f4affd919c1a206642bcf78` |
| `analysis/gameplay/p16_agent45_signed_number_probe.json` | 7,107 | `9b2f852eac22d640cb1bee4694a405577400ce1e1a60fcbf6ec12b426d23bdc6` |
| `analysis/gameplay/p16_agent10_lp_start_evidence.json` | 32,589 | `f658b4a63d3188e059259ad58cbc4e7ae7118ad61dbfe3f9adf84c956136a2c1` |
| `analysis/gameplay/p16_agent39_level_data_evidence.json` | 62,061 | `e5f0eb314f6b8812b7a9786116a8fda965d220245a37342e73751a3e9ea252cc` |
| `tools/gameplay/p07_scoring_model.py` | 110,860 | `cd6943953b9fbdfd6063a249125385cb94ef0bb43056468e88faec0769249264` (= vector `model_sha256`) |
| `tools/gameplay/p07_vectors.py` | 96,242 | `40b76c800e531516117c625d6c35b699e10754b14e99bf9a7ac89eb0f8f1d676` |
| `tools/gameplay/p07_validate.py` | 33,884 | `96a49477918a9583d84a5d3fc3820fcd486ac0465ee595eb27597aaad8eb7f83` |
| `src/gameplay/scoring.h` | 37,127 | `c1fb02afaf4d9d809358aa7731bd739f7fed9e99e529487f87a0c303ba46721e` |
| `src/gameplay/scoring.cpp` | 112,331 | `80140c59a9625863c6152668cedc1838a8c2301e26d73ff5ccb14a59e9ed1dfd` |
| `src/gameplay/scoring_recovered.h` | 18,839 | `9689acd9c5d7e6c59db32a093a8856701552716ac597d97314fa805297e310fc` |
| `src/gameplay/scoring_recovered.cpp` | 66,343 | `e67b79066ce3a268772deee3b9eb758d6deaab74e5e7103615a73e07518b3676` |
| `src/gameplay/scoring_data.inc` | 52,699 | `45ebc740f4c3197e10a934d7f63861acc1585475bb09da7e1ad8aa913b0572a4` |
| `src/gameplay/scoring_recovered_data.inc` | 43,299 | `0d4a4b27d60802e9272001d485b19eb97d1f7efe33b2d35fc44861616e91f20c` |
| `analysis/gameplay/extracted/data/tables/DT_PlayerLevelStatus.json` | 2,891 | `f8f6cfe566181998aec867b567b68f6215801937254f43831a9ef7ce2b0a2ccf` |
| `analysis/gameplay/extracted/data/main_game_rule.json` | 4,912 | `caa7ec3e0222765ec5c56dcf00e5b4e8469c6908a6a65a7bf1e22ebc19c655c7` |
| `analysis/gameplay/extracted/data/game_levels.json` | 31,339 | `d832d43a6ab688ceb538ecfe373c031c0de91a09dcf0be8ca9e6f120937bb705` |
| `analysis/gameplay/extracted/data/skill_items.json` | 68,653 | `c5107e1aa0ab4209206c42e9517da2bd078b87597988dbb89df54f6c33e1f215` |
| `analysis/gameplay/extracted/data/key_items.json` | 1,640 | `21b4458288c3a0c121668b9f67ad187f0d654e011d92ae7d6fba69e8d8cbc39e` |

Documented limits (confirmed from candidate metadata):
- `analysis/gameplay/scoring_recovered.json` summary: `items=30`, `resolved=18`,
  `partial=12`, `blocked=0`, `vectors=414`, `blockers=15`. Partial items: H6, H9, H10,
  U10, U11, U12, U13, U14, U16, U17, U19, U20. Model blockers (15): `B_AUDIO_ORDER`,
  `B_BOARD_DURATION`, `B_BP_BYTECODE`, `B_BUST_BRANCH`, `B_COIN_END_SEMANTIC`,
  `B_DIFFICULTY_FINAL_LEVEL`, `B_DIFFICULTY_SAVE`, `B_LEVEL_MULT_RUNTIME`,
  `B_OVERKILL_RUNTIME`, `B_RANK_HELPER`, `B_RANK_PERCENT_BRANCH`,
  `B_RETRY_OPTION_BYTES`, `B_RULE_UNSERIALIZED`, `B_RUNTIME_CAPTURE`,
  `B_SHOW_GROWTH_LEFT`. These are pre-existing documented unknowns (Live runtime/BP
  bytecode); expected outputs in the dossier cover only recovered/static semantics and do
  not silently guess the open ones.
- Native probes are static analysis + Unicorn CPU emulation of recovered functions, not a
  live game session. No PS4 console/hardware test, no game runtime capture, no PKG rebuild
  or install was performed in this row.
- Candidate host build configured with tests ON; FFmpeg dev files were absent so the FFmpeg
  software decode hook was not compiled (irrelevant to scoring targets).

## Changes

- Helper branch `agent-15/help-par03` (created from `origin/main @ eb38eb2d`, which does not
  itself contain p86) adds **only this report**:
  `reports/helpers/par03-agent-15.md`.
- No port source, tests, vectors, tools, or data were modified; no original game binaries,
  media, or raw dumps are committed.
- All builds, generated outputs and fresh probe JSONs live outside the repo under
  `C:\dgps4-a15\work\` (`wt_par03`, `build_par03_a15`, `par03_a15_*.txt/.json/.jsonl`).
- Local RDP tool installs for verification (not committed): `pytest`, `unicorn 2.1.4`;
  existing `g++ 14.2.0`, `cmake 3.31.6`, `ninja 1.13.2`, `capstone 5.0.7`, Python 3.12.10.

## Verification

All commands below were executed on 2027-01-01 (UTC) in
`C:\dgps4-a15\work\wt_par03` (detached worktree checked out at
`2c594d427ecd8ce812937b0572227aa940326d69`) with the original exe at
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`.

```
# Candidate ancestry / branch
git rev-parse HEAD                                    -> 2c594d427ecd8ce812937b0572227aa940326d69
git merge-base --is-ancestor 3249452b HEAD            -> rc=0 (p86 merged)

# p07 validation / vectors / corpus
python tools\gameplay\p07_validate.py --exe <orig>    -> OVERALL PASS (details in Findings §1)
python tools\gameplay\p07_validate.py --emit-vectors  -> WROTE ... vectors=414 bytes=244126; sha256 unchanged
python tools\gameplay\p16_agent5_scoring_conformance.py --audit-corpus    -> PASS (414/414 unique, 60 runners, 30 units)
python tools\gameplay\p16_agent5_scoring_conformance.py --self-reference  -> PASS checked=414 passed=414 failed=0

# Build + C++ tests (all rc=0)
cmake -S ... -B C:\dgps4-a15\work\build_par03_a15 -G Ninja -DCMAKE_BUILD_TYPE=Release -DDG_BUILD_TESTS=ON -DCMAKE_CXX_COMPILER=g++
cmake --build C:\dgps4-a15\work\build_par03_a15 --target dg_scoring_tests dg_scoring_recovered_tests dg_p16_agent47_scoring_facade_tests dg_p16_agent5_scoring_conformance dg_scoring_ui_tests dg_scoring_ui_recovered_tests dg_scoring_ui_p16_agent7_crosscheck dg_scoring_ui_p16_agent29_tests dg_gameplay_session_tests -j 8
<build>/bin/dg_scoring_tests.exe                                   -> 17/17 passed, 0 failed checks
<build>/bin/dg_scoring_recovered_tests.exe                         -> 414/414 matched (0 failed); Overkill NaN/SSE 19/19 passed
<build>/bin/dg_p16_agent47_scoring_facade_tests.exe                -> 8/8 passed
<build>/bin/dg_scoring_ui_tests.exe                                -> 11/11 passed
<build>/bin/dg_scoring_ui_recovered_tests.exe                      -> 2/2 passed (94/414 slice matched)
<build>/bin/dg_scoring_ui_p16_agent7_crosscheck.exe                -> 121/121 handled matched, 0 mismatched; 2/2 passed
<build>/bin/dg_scoring_ui_p16_agent29_tests.exe                    -> 10/10 passed
<build>/bin/dg_gameplay_session_tests.exe                          -> 29/29 passed

# Conformance harness vs expected outputs
python tools\gameplay\p16_agent5_scoring_conformance.py --harness <build>\bin\dg_p16_agent5_scoring_conformance.exe --extra-vectors analysis\gameplay\p16_agent5_extra_vectors.json
  -> exit=0 records=486 parse_errors=0; p07_414 414/414 passed failed=0; extra 72/72 passed failed=0; PASS
# Independent JSONL re-compare against both expected sets: matched 486 mismatches 0 missing 0 unknown 0

# Fresh original-exe probes
python tools\rev\p16_agent47_scoring_exe_probe.py --exe <orig> --emulate --require-unicorn --json C:\dgps4-a15\work\par03_a15_exe_probe_emulated.json
  -> static PASS; capstone 84 insns anchors 37/37 ret@0x144e762ba=True; unicorn 11 scenarios/33 ops failed_ops=0; PROBE PASS
  -> fresh sha256 == committed sha256 5c19828c... ; semantic_equal True
python tools\rev\p16_agent45_signed_number_exe_probe.py --exe <orig> --emulate --require-unicorn --json C:\dgps4-a15\work\par03_a15_signed_probe_emulated.json
  -> static 7/7 + 54/54 + 5/5 + 7/7 PASS; unicorn 13 scenarios/15 ops failed_ops=0; PROBE PASS
  -> fresh sha256 == committed sha256 9b2f852e...
python tools\rev\p16_agent10_lp_start_probe.py --exe <orig> --verify-evidence analysis\gameplay\p16_agent10_lp_start_evidence.json
  -> failures: 0; evidence verified
python tools\rev\p16_agent39_level_data_probe.py --exe <orig> --check
  -> OK 122/122 checks; evidence matches

# Independent table derivation / generated data / cleanroom
<stdlib table script>  -> independent_table_checks 18 passed 18 failed 0
python tools\gameplay\gen_scoring_data.py --check              -> up to date (sha256 45ebc740...)
python tools\gameplay\gen_scoring_recovered_data.py --check    -> ok (sha256 0d4a4b27...)
python tools\gameplay\p16_agent57_cleanroom_audit.py --diff    -> new unclassified generic markers: 0; drift items: 219

# Python suites (pytest)
test_p16_agent45_signed_number.py                 -> 8 passed, 20 subtests passed
test_p16_agent10_lp_start_probe.py                -> 11 passed
test_p16_agent4_result_ui_audit.py                -> 20 passed, 19 subtests passed
test_p16_agent57_cleanroom_audit.py               -> 16 passed, 1 skipped
test_p20_agent47_scoring_flow_audit.py            -> 9 passed
test_p16_agent39_level_data_probe.py              -> 8 passed
test_p16_agent52_generated_data_literals.py       -> 3 failed, 17 passed (files 7 != 6, see Findings §4)
```

Captured raw outputs in `C:\dgps4-a15\work\`:
`par03_a15_p07_validate.txt`, `par03_a15_audit_corpus.txt`, `par03_a15_self_reference.txt`,
`par03_a15_build_scoring.txt`, `par03_a15_tests.txt`, `par03_a15_conformance_harness.txt`,
`par03_a15_harness_out.jsonl`, `par03_a15_exe_probe_emulated.{txt,json}`,
`par03_a15_signed_probe.{txt}`, `par03_a15_signed_probe_emulated.json`,
`par03_a15_lp_start_probe.txt`, `par03_a15_level_data_probe.txt`,
`par03_a15_cleanroom_audit.txt`.

## Handoff / Next steps

1. **par03 owner (agent-60):** P03-A is verified PASS on the pinned candidate `2c594d42`:
   zero scoring vector/formula/constant mismatches (0/486), original-exe probes
   byte-identical to committed evidence, fresh table derivation 18/18. No scoring fix is
   requested from this row.
2. **p95/p16 integrator (stale test):** On the integrated candidate,
   `tests/gameplay/test_p16_agent52_generated_data_literals.py` fails 3 assertions because
   it expects 6 generated `src/gameplay/*_data.inc` files while the tree has 7 (files added
   after `5e0828a3`: `native_script_effects_data.inc` and `p16_agent12_fam_levels_data.inc`).
   The audit tool itself passes (`PASS files=7 raw_literals=14 max_raw_literal=12017
   max_line=12021 violations=0`). Fix: update the hard-coded 6 → 7 (and its comment/expected
   stdout substring) or derive from `default_targets(REPO_ROOT)`. Not modified on this report-only
   helper branch.
3. **Remaining open items (documented, not regressions):** 12 partial p07 dossier items /
   15 model blockers (BP bytecode, live runtime capture, final-level difficulty save semantics,
   rank helper/percent branch, audio order, etc.) require live/runtime or BP-bytecode evidence;
   PS4 console/PKG execution remains outside this host-scoped row and unchanged (BLOCKED per
   p95 bundle).
