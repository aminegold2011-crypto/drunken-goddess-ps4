# p93-agent-43 — P93-48: p86 scoring/result/session conformance re-check on canonical fixed-ELF candidate

## Summary

Verdict: **PASS for scoring/result/session conformance on the canonical fixed-ELF candidate** (`5ad3c14af19980e608cbaf7f840f82773c52d967` / ELF `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7` / PKG `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`), with one confirmed stale-artifact gap: the committed p20 golden trace, p20 scoring-flow audit constants, `p20_trace_golden.json` and `docs/parity_playthrough.md` were not refreshed after the p87 merge. They still pin the pre-p87 559-entry / `f142f4ea...` session, so `p20_trace_tool.py check-golden` FAILS on the fresh trace and `p20_agent47_scoring_flow_audit.py` returns **78/79** on the fresh trace with the sole failure `session.entries: expected 559, got 560`. All scoring/result checks pass; with an in-memory `P86_SESSION_ENTRIES=560` override plus the fresh hash, the audit returns **79/79**.

Confirmed findings (evidence in `reports/evidence/p93/agent43/evidence.json`):

- Clean host build of `5ad3c14a`: build rc=0, **ctest 198/198 passed** (17.06 s).
- Original-exe grounding: `p07_validate.py` against the original shipping exe (`9c657b78...`, 151,393,064 B) is **OVERALL PASS** (hashes 5/5, vectors 414/414 units=30, dossier 30/30 resolved=18 partial=12 blocked=0, constants 111/111, fingerprints 88/88, data checks 14/14). `p16_agent5_scoring_conformance.py` is **486/486 exact** (414 p07 + 72 extra, parse_errors=0).
- p86 scoring sources/data/vectors are byte-identical between p86 head `3249452b` and canonical `5ad3c14a` (only `tests/scoring_ui/test_scoring_ui.cpp` changed via a later merge).
- p87 changes session trace from 559/`f142f4eacaa64e57` to **560 entries / 32 ticks / `be9a6e1aeb039f74`** (seed 12345: **`59fceb22cffdb6e5`**) by adding one `level_runtime` event (`level=1 round=1 fam_alcohol_max=6 round_cost_base=10 hard=false`) and changing 6 Fam drink-event denominators from `14` to `6`. **Zero scoring/result/choice/UI records changed.**
- Canonical PKG independently copied from a30 and verified: hash/size match `build-info.txt`; `PkgTool.Core.dll` validate **28 OK / 0 FAIL**, listentries 14, extract **422 files / 2,762,823,233 B** (18 s); extracted `eboot.bin` = `38ff5b9e...` (6,904,240 B); 3 boot pins verified; 3 uniform720 manifest copies = `370f53cf...`; all 17 `SHA256SUMS.txt` entries verified; `reproduce.sh` is the fixed `7f539d3a...` with `repo_commit_at_build='5ad3c14a...'` (the earlier `unknown` issue is resolved in this out dir).

Not tested by this helper: PS4 console boot (PENDING). Fleet-reported open candidates (OpenH264=OFF on `a1b86d9f`, missing p16 post-closure search delta) are outside P93-48 scoring/result/session scope; if the owner rebuilds canonical with those changes, rerun the commands below because evidence is pinned to `5ad3c14a`/`a1b86d9f`/`c1d9a22a`.

## Findings

1. **p86 vector/result conformance is intact on the canonical tree.**
   - `dg_scoring_tests`: 17/17 tests, 0 failed checks.
   - `dg_scoring_recovered_tests`: 414/414 conformance vectors matched, 19/19 Overkill NaN/SSE checks.
   - `dg_p16_agent47_scoring_facade_tests`: 8/8. `dg_scoring_ui_tests`: 11/11. `dg_scoring_ui_recovered_tests`: 2/2 (94/414 result-UI slice vectors; agent-36 runner handles the remaining 320). `dg_scoring_ui_p16_agent29_tests`: 10/10. `dg_scoring_ui_p16_agent7_crosscheck`: 2/2.
   - `dg_gameplay_session_tests`: 29/29. `dg_p16_agent37_fam_session_test`: 9/9. `dg_p16_agent12_fam_session_test`: 12/12. `dg_fam_integration_tests`: 16 run, 0 failed.
   - `dg_p16_agent59_fam_conformance`: 275/275 `PASS_NATIVE`, 0 unexpected, negative controls 275/275 rejected. `dg_p16_agent32_fam_conformance`: 867/867.
   - `dg_p87_agent43_level_state_tests`: 4075 checks, 0 failures.
   - Generators `gen_scoring_data.py --check` (45ebc740... 52,699 B) and `gen_scoring_recovered_data.py --check` (0d4a4b27...) are up to date.

2. **The p87 denominator change is grounded in the original cooked data and native evidence; p87 itself is separate from untouched scoring sources.**
   - `analysis/gameplay/extracted/data/game_levels.json` (sha256 `d832d43a6ab688ceb538ecfe373c031c0de91a09dcf0be8ca9e6f120937bb705`, 31,339 B) has `DA_GameLevel_01` rounds `FamAlcoholMax = [6, 12, 18]`; `p16_agent39_level_data_evidence.json` checks `all_ok 122/122`. `GetCurrentFamAlcoholMax` native address `0x144df0df0` and L1R1 runtime mapping are documented in `src/gameplay/p87_agent43_fam_level_state.h`.
   - p87 `bar_rules.cpp` changes `advance_fam_rule_gauge` to use `behavior.abv_multiplier` (rule 0001→2, 0002→3, native `0x144dd4630`/`0x144df2fa0`); `fam_skill_runtime.cpp` corrects `fam_reroll_cost` D1 cached-max behavior; `main_game_session.cpp` refreshes level/round mirrors and reroll cost from `GetRerollCost`/`GetRoundCostBase` + recovered `CostScaler`. No p86 scoring source/data was touched.

3. **Fresh full-round and p20 traces are deterministic and self-consistent.**
   - `dg_gameplay_session_trace.exe full_round`: 560 entries, 32 ticks, hash `be9a6e1aeb039f74`; LF bytes 33,305 / sha256 `67354120b0b0a0e008dce64db2f0f6f3255f35c808c21044056040e29b3da3f2`, byte-identical to committed `analysis/gameplay/r15_full_round_trace.txt` (CLI CRLF output is 33,869 B). `--seed 12345`: 560 entries, hash `59fceb22cffdb6e5`.
   - `dg_playthrough.exe` run twice from the `5ad3c14a` worktree: identical **733 records / 99,258 B / sha256 `47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58`**; `p20_trace_tool.py validate` PASS. Counters: `session_entries=560`, `session_trace_hash=be9a6e1aeb039f74`, `session_ticks=32`, `session_score_records=1`, `result_status_rows=4`, `result_bound=37`, `search_coins=50`, `final_screen=load`, `save_profile` 4,623 B / `7d65aa3294a208b114342350c57565373368253fcd4cdf74525b248445e5d851`.
   - Normalized diff (seq removed) golden→fresh is 11 hunks only: header evidence string; 1 inserted `level_runtime` event; 6 Fam `drink` denominator changes (`1/6, 2/6, 3/6, 118/6 Busted, 2/6, 2/6`; deltas/outcomes otherwise unchanged); GameData save/load 5752/`7a3a1ba2` → 4623/`7d65aa32`; summary counters. The GameData change already exists on pre-p87 `a900566a` (fresh trace `3dc12fa8...`, 559/`f142f4ea`, save 4623/`7d65aa32`), so it is not a p87 regression. No result/score/choice/UI record changed.

4. **p20 scoring/result audit passes; only the stale entry-count pin fails.**
   - Committed golden `analysis/parity/p20_full_playthrough.trace.jsonl` (732 records, 99,102 B, sha `8b579471...`, 559/`f142f4ea`) with `--session-trace-hash f142f4eacaa64e57`: **79/79 PASS** (historical baseline).
   - Fresh canonical trace with `--session-trace-hash be9a6e1aeb039f74`: **78/79, FAIL `session.entries: expected 559, got 560`**.
   - Same fresh trace with in-memory `P86_SESSION_ENTRIES=560` + new hash: **79/79 PASS** (no repo file edited).
   - Negative control old hash `f142f4ea` on fresh trace: **78/79, FAIL `session.trace_hash`**. Parity unit tests: 9/9 OK.
   - `p20_trace_tool.py check-golden --trace <fresh> --golden analysis/parity/p20_trace_golden.json` exits 1 with `trace_sha256`, `trace_bytes` (99,102 vs 99,258), `records` (732 vs 733), `record_counts` (event 557 vs 558) and `save_load` mismatches. Confirmed stale pins also in `docs/parity_playthrough.md` lines 141/153-154/266 and historical evidence JSONs (`p20_agent31_full_run_acceptance.json`, `p20_agent35_acceptance_audit.json`, `p20_agent9_host_integration.json`). This matches agent-7's P95-09 observation; P93-40 (agent-31) / p20 owner should refresh it.

5. **Canonical PKG extraction/content checks pass on this helper's own copy.**
   - Own `scp` copy from a30 out: 2,784,952,320 B, sha256 `c1d9a22a...`; `build-info.txt` `2f973fc0...`; `package-report.json` `acecfb6f...`; `reproduce.sh` `7f539d3a...` (repo_commit_at_build `5ad3c14a...`); `SHA256SUMS.txt` `769eb36c...` 17/17 verified.
   - `PkgTool.Core.dll`: validate 28 OK/0 FAIL, listentries 14, extract 422 files / 2,762,823,233 B (18 s); extracted `eboot.bin` sha `38ff5b9e...` (6,904,240 B). 3 boot pins verified on own extract: `blueprint_probe.json f65d1295...` (119,926 B), `title.json f393fbe3...` (8,457 B), `video_inventory.json a706f8b9...` (491,557 B). 3 manifest copies `370f53cf...` (292,017 B); `assets/manifest.json e74af7a2...`. 7 shader blobs present with observed hashes recorded in evidence JSON (agent-6 stage/extract audits 43/43 PASS).
   - uroot vs `5ad3c14a` worktree: 422 files total; 180 paths exist in repo → 179 identical, **1 deliberate difference** (`analysis/video/prepared_movies_manifest.json` staged `370f53cf` vs git `1df0c144`), 242 generated/asset files not in repo. `data/gameplay/scoring.json` sha `5a9e1baa...` identical to tree.
   - Copy of agent-6 audits verified: stage `cae88daf...` 43/43 PASS, extract `6466be04...` 43/43 PASS.

6. **Documented partials remain explicit, not hidden.**
   - p86 dossier still reports 12 partial items / 9 unresolved scoring mechanics (`U10, U11, U12, U13, U14, U16, U17, U19, U20`) in `src/gameplay/scoring.cpp::unresolved_mechanics()`; 414/414 vectors pass. Not a regression.

## Changes

- Added `reports/evidence/p93/agent43/evidence.json` with structured commands/results/hashes.
- Added `reports/helpers/p93-agent-43.md` (this report).
- No runtime/source/test changes in this helper branch. The stale p20 golden/audit/docs refresh was intentionally not patched here to avoid conflict with P93-40 (agent-31) and the p20 owner; exact refresh steps are below.

## Verification

All commands run in `C:\dgps4-a43\work\p93_5ad3` (detached `5ad3c14a`) unless noted; artifacts in `C:\dgps4-a43\work\p93_pkg_a43\`.

| Check | Command | Result |
|---|---|---|
| Build | `cmake --build build-a43 -j 8` | rc=0 |
| Full ctest | `ctest --test-dir build-a43 -C Release --output-on-failure -j 8` | 198/198 passed, 17.06 s |
| Original exe vectors | `python -X utf8 tools\gameplay\p07_validate.py --exe C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` | OVERALL PASS: 414/414 vectors, 30/30 dossier, 111/111 constants, 88/88 fingerprints, 14/14 data, 5/5 hashes |
| Scoring conformance | `python -X utf8 tools\gameplay\p16_agent5_scoring_conformance.py --harness build-a43\bin\dg_p16_agent5_scoring_conformance.exe --extra-vectors analysis\gameplay\p16_agent5_extra_vectors.json` | PASS 486/486 exact (414+72), parse_errors=0 |
| Scoring/session binaries | direct runs of the 12 binaries listed in Findings 1 | all rc=0 with counts above (includes 4075-check p87 test and 275/275 fam conformance) |
| Generators | `python -X utf8 tools\gameplay\gen_scoring_data.py --check`; `...gen_scoring_recovered_data.py --check` | up to date / ok |
| Session trace | `build-a43\bin\dg_gameplay_session_trace.exe full_round` and `--seed 12345` | 560/32/`be9a6e1aeb039f74`; seed12345 `59fceb22cffdb6e5`; matches committed r15 (67354120..., 33,305 B LF) |
| Full playthrough | `build-a43\bin\dg_playthrough.exe --repo-root ... --out ... --trace ... --summary ...` (x2) | identical 733 records, 99,258 B, `47417b66...`; validate PASS |
| p20 flow audit | `python -X utf8 tools\parity\p20_agent47_scoring_flow_audit.py --trace <fresh> --session-trace-hash be9a6e1aeb039f74` | 78/79; only `session.entries expected 559 got 560`; in-memory 560 override → 79/79 |
| p20 golden | `python -X utf8 tools\parity\p20_trace_tool.py check-golden --trace <fresh> --golden analysis\parity\p20_trace_golden.json` | FAIL rc=1 (stale golden: sha/bytes/records/event count/save_load) |
| PKG validate/list/extract | `dotnet PkgTool.Core.dll pkg_validate`, `pkg_listentries`, `pkg_extract IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg extract` (on own copy) | 28 OK/0 FAIL; 14 entries; 422 files / 2,762,823,233 B |
| Hash/pin checks | own Python/sha256 scripts + `SHA256SUMS.txt` loop | pkg/eboot/build-info/report/reproduce 17/17 ok; 3/3 boot pins; 3x 370f53cf; eboot 38ff5b9e; staging 179 identical + 1 intentional diff |

No `p07`/scoring test failed on `5ad3c14a`; the only failing checks were the stale p20 golden (`check-golden` rc=1) and the audit tool's hardcoded 559 entry count (78/79), both traced to unrefreshed p87 pins.

## Handoff / Next steps

1. Owner/integrator: accept **P93-48 PASS** for p86 scoring/result/session conformance on canonical `5ad3c14a` / `a1b86d9f` / `c1d9a22a`, with the stale p20 artifact gap noted.
2. Refresh p20 pins in a follow-up (coordinate with agent-31 P93-40 and agent-47/p20 owner): regenerate `analysis/parity/p20_full_playthrough.trace.jsonl` from fresh canonical output (`47417b66...`, 733 records, 99,258 B); update `tools/parity/p20_agent47_scoring_flow_audit.py` session constants to 560 / `be9a6e1aeb039f74` (and revisit unused `P86_SEED12345_*` values `547/2107e5fb...` vs current 560/`59fceb22cffdb6e5`); regenerate `analysis/parity/p20_trace_golden.json` (`p20_trace_tool.py golden`); update `docs/parity_playthrough.md` lines 141/153-154/266 and the p20 flow evidence; rerun `check-golden` and flow audit to 79/79; update parity unit-test synthetic trace if required.
3. If the owner rebuilds canonical with the p16 post-closure delta (`7fbce423`/`b713d4ef`) and/or OpenH264=ON, rerun this helper's command set on the new tree and re-pin hashes; scoring sources were not touched by p16 (search rules only) or video, so no scoring/result regression is expected but must be re-verified on the actual final ELF/PKG.
4. PS4 console hardware boot remains PENDING. Final release must not claim hardware PASS without console evidence; console crash fix must be verified on the final package per fleet directive.
