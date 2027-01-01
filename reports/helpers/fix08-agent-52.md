# fix08 — Helper H5 cross-review: p20 trace/golden refresh and original-faithful verification (agent-52)

## Summary

Independent H5 verification of owner `agent-10/fix08` @ `e536140f` (parent `a520f1f1`), merged cleanly into `agent-52/help-fix08` @ `b956bab1`. The merge did not alter any of the 14 owner-touched files (`git diff e536140f HEAD -- <14 owner files>` is empty; per-file blob hashes in `reports/evidence/fix08/agent52/verify_summary.json`).

**Verdict: PASS — the owner refresh is truthful and ready for integration. Original per-tick/save/cue parity remains BLOCKED / `ORIGINAL_PARITY_GAP` and the owner report says so.**

- Independent Release build (MinGW g++ 14.2.0, CMake 3.31.6, Ninja 1.13.2, `DG_BUILD_TESTS=ON`) in `C:\dgps4-a52\work\fix08_a52\build_cand`; binary `dg_playthrough.exe` 5,894,406 B sha256 `00c988cd6e582cfb46338b93b1b421c19afb10d3fae2b4bd91ff3aa98b99734d` (owner binary `1df32cbf…`; same source/size, differs only by build-path embedding).
- Three fresh post-fix runs (`run1`, `run2`, `run3`) are byte-identical to each other and to the committed trace: 733 records (731 body), 99,258 B, sha256 `a130a3f0c0fc4808fce40bdb2459d793ad864b0833b1e1715c91400a20a791b7`. Summary 2,189 B `9ee9fe4c…`; GameData 4,623 B `7d65aa32…`; SystemData 1,869 B `d007c2b8…`; settings 464 B `e57b3c0a…`.
- A fresh build of the pre-fix candidate (`a520f1f1` source) emits 733 records / 99,258 B / `47417b66…` and differs from the post-fix trace **only on line 1**: `(559-entry reference trace hash be9a6e1aeb039f74)` → `(560-entry reference trace hash be9a6e1aeb039f74)`; all other 732 lines are byte-identical. The source change is a strict evidence-literal fix with no gameplay/state/output change.
- Golden regenerates byte-identically (`a77d93eb…`, 2,595 B). Tampered inputs and stale golden/trace are rejected rc=1 (old golden vs new trace returns 6 mismatch errors).
- Fresh PASS from all downstream checks: agent-47 79/79 (byte-equal committed evidence `7be1eee4…`), agent-31 PASS (2 runs `a130a3f0…`), agent-35 verdict PASS 20/20 hard checks with identical pass map and 8 informational gaps (docs keyword gaps `{}`), agent-9 PASS 10/10, agent-21 reference flow oracle 63/63 with byte-identical evidence (`46255f28…`), ctest 198/198, p20 Python matrix 150 tests OK (skipped=1).
- Original rules confirmed from cooked data and exe probes: `DA_GameLevel_01.Rounds` `FamAlcoholMax [6,12,18]`, `InitialAlcoholMax 14`, `HardModifiers.FamAlcoholMaxMultiplier 1.5`; search CDO defaults `SoulDropCount=3`, `UniqueSoulDrawRate=80`, `SoulSpotCandidates [8,7,3,9]`; trace line 140 `fam_alcohol_max=6`, player `/14` vs Fam `/6`.
- Save cross-check against live original evidence (agent-39 @ `2d905c59`): the fresh 3-entry `SoulAssignments` is rule-faithful (CDO drop limit 3; spots in default candidate set), but **byte-level original save parity is BLOCKED** — live original wrote v19 (6 properties, 2,190 B), port writes v3 (46 values, 4,623 B), port codec/loader rejects original v19 `UnsupportedVersion`, SystemData differs (original v1 `en` 1,866 B vs port v3 `en-US` 1,869 B), settings differ (2,232 B vs 464 B), and the original live capture never reached search mode (no `SearchState`). See `save_crosscheck_original_vs_port.json`.
- Stale-pin scan at `b956bab1`: no old p20 pins remain in current-fact docs/tools/tests logic; remaining hits are historical reports/artifacts, labelled-historical references, rejection vectors, the owner report's history notes, and 4 hits in the synced `agent-kit` memory snapshot (2 files, coordinator-managed, not edited).

## Findings

### 1. Owner diff, artifact hashes and merge integrity

Owner commit `e536140f` touches 14 files (1 source file, 2 tools, 2 tests, 7 refreshed parity artifacts, `docs/parity_playthrough.md`, new `reports/tasks/fix08.md`). Committed-artifact hashes read from the `e536140f` tree via `git show` match the working tree at `b956bab1` for all 14 files. Key pinned artifacts:

| Artifact | Bytes | sha256 |
| --- | ---: | --- |
| `analysis/parity/p20_full_playthrough.trace.jsonl` | 99,258 | `a130a3f0c0fc4808fce40bdb2459d793ad864b0833b1e1715c91400a20a791b7` |
| `analysis/parity/p20_trace_golden.json` | 2,595 | `a77d93eb0348f3297f04177222e39ba00cfb1644aaeb1d976c692dc78916c9d0` |
| `analysis/parity/p20_agent21_reference_flow_evidence.json` | 7,959 | `46255f282c1d1b902b1c3ad0297b6804893348d1d6fad82305198cf1334325fa` |
| `analysis/parity/p20_agent47_p86_scoring_flow_evidence.json` | 10,294 | `7be1eee48e1c926229e6f2ab1815a50744379e7209cd9dfcfff1984b94256fe8` |
| `analysis/parity/p20_agent31_full_run_acceptance.json` | 10,041 | `a32d00bd930312fce5015f84e91f50ca6f5174c4ee4c10619b8343de47c8f4d0` |
| `analysis/parity/p20_agent9_host_integration.json` | 27,206 | `2c84da2cb9a18668f5dc6750bba2f58cf6b8bd6d931fab9ebc4dc7bebc15dc3f` |
| `analysis/parity/p20_agent35_acceptance_audit.json` | 38,733 | `bcdfb87f2771f60251ff51dfbf4fce351d8bbdaac3e8a3ff701f30451121cee8` |
| `docs/parity_playthrough.md` | 24,873 | `eb68887644adaafe5c976581fee7f90e5117604e9a55bf12d10161b74e598b19` |

`src/playthrough/playthrough.cpp` now builds the header evidence entry count with `std::to_string(round.trace.size())` instead of the hardcoded `559`.

### 2. Pre-fix vs post-fix fresh build (the literal is the only delta)

| Output | Fresh `a520f1f1` build (`prefix_runs/r1,r2`) | Fresh `e536140f` build (`runs/run1,run2,run3`) |
| --- | --- | --- |
| trace | 99,258 B `47417b66…`, 733 rec; line 1 `559-entry` | 99,258 B `a130a3f0…`, 733 rec; line 1 `560-entry` |
| summary (sha256 field) | `47417b66…` | `9ee9fe4c372fcb75f07f5e0a75cf3ba15d840644aaa745e033c64c7e53e3d8f0` |
| `GameData.sav` | 4,623 B `7d65aa32…` | 4,623 B `7d65aa32…` (identical) |
| `SystemData.sav` | 1,869 B `d007c2b8…` | 1,869 B `d007c2b8…` (identical) |
| settings | 464 B `e57b3c0a…` | 464 B `e57b3c0a…` (identical) |

`trace_prefix_vs_post.json` records the single differing line (line 1) and the evidence-token transition. The fresh pre-fix build also shows that the committed `a520f1f1` artifacts were already stale relative to their own source: committed trace was 732 rec / 99,102 B / `8b579471…`, committed golden `48d78693…` (2,595 B) still described `GameData` as 5,752 B `7a3a1ba2…`, while the fresh `a520f1f1` build emits 733 rec / 99,258 B and `GameData` 4,623 B `7d65aa32…`. The owner's refresh therefore corrects existing drift plus the 559/560 literal; it does not mask a behavioral regression.

### 3. Golden tooling and negative controls

Run from `C:\dgps4-a52\repo` (results in `tests_and_build.json` and `negative_controls.json`):

| Command | Result |
| --- | --- |
| `p20_trace_tool.py validate --trace analysis\parity\p20_full_playthrough.trace.jsonl` | PASS rc=0, 733 rec, `a130a3f0…` |
| `p20_trace_tool.py determinism --trace runs\run1\trace.jsonl --trace runs\run2\trace.jsonl --json` | PASS rc=0, identical=true, both `a130a3f0…` |
| `p20_trace_tool.py check-golden --trace ... --golden analysis\parity\p20_trace_golden.json` | PASS rc=0 |
| `p20_trace_tool.py golden --trace ... --label p20.full_playthrough --out-golden <tmp>` | rc=0, 2,595 B, byte-identical to committed `a77d93eb…` |
| tampered summary trace (`result` invalid) validate | FAIL rc=1: `record 732: field 'result' must be one of ['ok','error','quit','timeout']` |
| tampered golden sha (`trace_sha256` zeroed) check-golden | FAIL rc=1: expected `0000…` vs actual `a130…` |
| tampered golden records (`732`) check-golden | FAIL rc=1: `records: golden=732 actual=733` |
| old golden `48d78693…` (`8b579471…`, 732 rec) vs new trace | FAIL rc=1 with 6 errors: `trace_sha256`, `trace_bytes`, `records`, `record_counts`, `cues`, `save_load` |
| old committed trace (`8b579471…`, 732 rec) validate / vs new golden | validate PASS rc=0; check-golden FAIL rc=1 (6 errors) |
| `run_parity.py validate --trace analysis\parity\p20_full_playthrough.trace.jsonl` | VALID rc=0, records=733 |
| `p20_build_av_cue_table.py --check` | OK rc=0, 25,213 B sha256 `5c38fa85d3e4673ab0ca9f325ae587b1425e187e7822a691fd504bc08efff052` |

### 4. Downstream tools, tests and original probes (fresh, independent build)

| Check | Fresh result | Committed comparison |
| --- | --- | --- |
| `p20_agent47_scoring_flow_audit.py --trace ... --json-out ...` | PASS 79/79, `ok=true`, failures `[]` | output byte-identical to committed evidence `7be1eee4…` |
| `... --session-trace-hash f142f4eacaa64e57` (historical negative vector) | FAIL rc=1, 78/79, only `session.trace_hash` (`be9a6e1aeb039f74` vs expected historical) | expected rejection |
| `p20_agent31_acceptance.py run --runner-cmd "<exe> --repo-root {repo} --out {out}" --runs 2` | PASS, 2 runs both `a130a3f0…`, determinism identical, `golden_check=null` | same pass/checks as committed evidence |
| `p20_agent35_acceptance_audit.py --repo-root . --binary <my exe> ...` | verdict PASS, hard checks 20/20 | flattened hard-check map identical to committed; 8 gaps same ids; docs keywords missing `{}` |
| `p20_agent9_host_integration_check.py ... --build-dir <my build>` | PASS 10/10 checks, gaps `[]`, 2 runs `a130a3f0…` | pass map identical to committed |
| `run_reference_flow.py --build-dir <my build> ...` | oracle 63/63, 780 rec / 137,275 B / `88de08c8…`, deterministic 2 runs, save 3,464 B `afdeda84…` | evidence byte-identical to committed `46255f28…` |
| `ctest --test-dir work\fix08_a52\build_cand -j 4 --output-on-failure` | 100% tests passed, 0 failed out of 198 (22.22 s) | owner reported 198/198 |
| `python -X utf8 -m unittest discover -s tests\parity -p "test_p20*.py"` with `DG_P20_21_BUILD_DIR=C:\dgps4-a52\work\fix08_a52\build_cand` | Ran 150 tests, OK (skipped=1; skip is the live-harness test gated by `DG_P20_RUN_ACCEPTANCE_LIVE=1`) | owner reported 150 tests OK skipped=1 |
| Original probes: `p16_agent39_level_data_probe.py --check`, `p16_agent32_fam_exe_probe.py --check`, `p87_agent11_level_cost_probe.py --check`, `p16_agent28_search_provenance_probe.py --check` | OK 122/122; OK 867 vectors sha `10c987b2…`; OK 16 checks sha `f3ef6b23…`; 81/81 passed | all pass |

Note: without `DG_P20_21_BUILD_DIR`, the p20 test matrix on a clean worktree errors in the reference-flow integration class because it looks for `repo\build\bin\dg_boot_harness_cli.exe`; this is an environment path assumption, not a regression from fix08 (134 tests run, 1 error). Setting the env to the independent build dir gives the full 150-test run.

### 5. Original-faithful rule provenance (reproduced)

- `analysis/gameplay/extracted/data/game_levels.json` (31,339 B, sha256 `d832d43a…`) `DA_GameLevel_01.Rounds` = `[6,12,18]` `FamAlcoholMax`; `main_game_rule.json` `InitialAlcoholMax=14`, `HardModifiers.FamAlcoholMaxMultiplier=1.5`. Probe `p16_agent39_level_data_probe.py --check` confirms 122/122 checks and `cooked_levels.fields_omitted_in_all_levels=true` (draw fields omitted from cooked assets, so class CDO defaults apply).
- CDO defaults from `p16_agent39_level_data_evidence.json`: `RerollCostBase=10`, `SoulDropCount=3`, `UniqueSoulDrawRate=80`, `SoulSpotCandidates=[8,7,3,9]`; `DrawSearchAssignments` reads candidates at `0x144e2c5a6`/`0x144e2c5ad` (`+0x60/+0x68`), clamps drops at `0x144e2c717`/`0x144e2c727` (`limit=min(filtered, SoulDropCount)`), reads unique rate at `0x144e2c74e`/`0x144e2c75b`.
- Fresh trace: line 140 `level_runtime` `level=1 round=1 fam_alcohol_max=6 round_cost_base=10 hard=false`; drink events show Player `/14` and Fam `/6` (e.g. lines 210/211, 296/297; Fam busted at `118/6` line 476) — matching the recovered 6 vs 14 split.
- Search default candidate mapping (`analysis/gameplay/search_mode.json`): byte 8 `PaintingLeft`, 7 `PaintingRight`, 3 `Gramophone`, 9 `Armor`; the port's 3 drawn placements are `PaintingRight→SOULS_UNIQUE_GREED01`, `PaintingLeft→SOULS_UNIQUE_PRIDE01`, `Armor→SOULS_UNIQUE_CHARITY01`, i.e. a subset of the default candidate set; agent-21 reference flow has 4 soul assignments (1 guaranteed `WallMirror/SOULS_SPECIAL_SILVER01` + 3 drawn) and 8 rabbit assignments.

### 6. Save cross-check: original live evidence vs port (verdict: rule-faithful, byte parity BLOCKED)

Source of original live evidence: `origin/agent-39/help-par06` @ `2d905c59`, `reports/evidence/par06/agent39/original_live_save_evidence.json` (shipping exe sha256 `9c657b78…`, 151,393,064 B, WARP boot/title/continue capture; stopped before any search mode).

| Item | Live original | Port fresh runs |
| --- | --- | --- |
| `GameData.sav` bytes / sha256 | 2,190 B; run1 `29699fef…`, run2 `67899788…` (differ only in 5-byte `LastSavedTime` FDateTime) | 4,623 B `7d65aa32…` (run1=run2) |
| GVAS header | class `/Script/Bacchus.BCS_SaveGame`, file v3, engine 5.8.4 CL 58902052, custom_version_count 83 | same class/engine/header fields |
| `SaveDataVersion` | 19 | 3 |
| Serialized properties / values | 6 properties (`SaveDataVersion`, `UnlockedDrinkIDs`, `SeenSkillRanks`, `AlcoholMax`, `Coins`, `LastSavedTime`); Coins=100, AlcoholMax=15, UnlockedDrinkIDs `[10,20]`, SeenSkillRanks 3×(0), LastSavedTime real timestamp; **no SearchState** | 46 typed values, unknown_fields `[]`; Coins=50, AlcoholMax=0, UnlockedDrinkIDs `[10,20]`, LastSavedTime=0, GameLevel=1, `SearchState` with `bInProgress=true`, `RemainingSearchCount=3`, `MaxSearchCount=4`, 3 `SoulAssignments`, 8 `RabbitAssignments` |
| `SystemData.sav` | 1,866 B `7f28e230…`, v1, `CultureName="en"`, 3 writes identical | 1,869 B `d007c2b8…`, v3, `"en-US"` (equals committed fixture) |
| `GameUserSettings.ini` | 2,232 B CRLF (81 lines; 2,231 B after new-game); BCS `BorderlessRenderResolution=(X=960,Y=720)` | 464 B (`e57b3c0a…`); BCS default `(X=0,Y=0)` |
| Cross-loader | Python codec: `UNSUPPORTED_VERSION: BCS_SaveGame.SaveDataVersion 19 is newer than supported 3` (rc=1); C++ probe: `FAIL code=UnsupportedVersion ... (rc=1)`; original SystemData OK v1 `en` | port codec validates both own files rc=0; `kCurrentBcsSaveDataVersion = 3` (`src/save/include/dg/save/bcs_save.hpp:50`) |

Conclusion: the stale 5,752 B / 12-entry `SearchState` was a port placeholder (fresh build and `e536140f` both emit 4,623 B / 3 entries), and the 3-entry array matches recovered CDO/original placement rules. However, the live original capture writes a different schema version (v19, 6 properties) and never enters search mode, so the exact 3 tuple values cannot be confirmed against a live original save, and byte-level save parity is **BLOCKED** until a live original capture reaching search/save-load exists (and/or the port save schema is reconciled with v19). Full evidence in `save_crosscheck_original_vs_port.json`.

### 7. Stale-pin scan (H4-style)

`stale_pin_scan.json` scans `docs/ analysis/ tools/ tests/ src/ reports/ data/ agent-kit/` for old pins `8b579471, 7a3a1ba2, f142f4ea, 9b591e95, 18ab3286, 9e84f08d, 2107e5fb, 48d78693`. Result: `unclassified: []`; 71 non-evidence occurrences, all classified:

- 44 in historical reports/pre-p86 artifacts (`reports/tasks/p20.md`, `p20*.md` helpers, `p91-agent-15.md`, `p95-agent-1.md`, `p86.md`, `reports/evidence/p93/agent13/closure_a44.json`, `analysis/parity/p20_agent9_trace_pre_p86.jsonl`) — intentionally preserved history.
- 14 in rejection vectors / historical notes inside `tools/parity/p20_agent47_scoring_flow_audit.py`, `tests/parity/test_p20_agent47_scoring_flow_audit.py` (line 166 sets `session_entries=559` as a negative fixture), `tests/gameplay/test_main_game_session_scenario.cpp`.
- 4 in the owner report `reports/tasks/fix08.md` (explicitly labelled history), 4 in historical audit/split docs, 1 in `docs/parity_playthrough.md` line 156 (labelled historical), and 4 in `agent-kit/files/memory/ACTIVE_TASK.md` + `agent-kit/files/memory/projects/DrunkenGoddess-PS4/status.md` (coordinator-synced memory snapshot, not part of p20 docs/tools; not edited by this helper).
- No old pin appears in current-fact docs, refreshed evidence, tool defaults, tests' current expectations, or source literals.

### 8. Non-blocking observations

- `p20_agent9_host_integration.json` and `p20_agent35_acceptance_audit.json` record the owner's pre-commit dirty working tree (`head=a520f1f1…` with 13 modified files). My fresh audits against the committed tree pass with the same pass maps, so this is only a provenance snapshot quirk, not a content mismatch.
- `p20_agent31_full_run_acceptance.json` has `golden_check: null` by design because the p20 trace golden schema is not the acceptance golden schema; golden enforcement is via `p20_trace_tool.py check-golden` (PASS).
- Agent-2's H4 pin-drift side finding for p87 tooling (`data/gameplay/levels.json` `51dc316c…` vs pinned `a5c8bc3e…`, 5 wiring hashes) is out of fix08/p20 scope and remains open.

## Changes

This helper branch adds only review evidence; it does not modify source, tools, tests, docs or owner files.

- `reports/helpers/fix08-agent-52.md` (this report).
- `reports/evidence/fix08/agent52/` (generated from fresh runs; hashes in `index.json`):
  - `verify_summary.json` 10,771 B `c577c945…` — owner tree hashes, build/binary, run outputs, determinism/equality checks.
  - `trace_prefix_vs_post.json` 891 B `7da43201…` — single-line trace delta proof.
  - `fresh_tool_compare.json` 8,134 B `b2bd18c3…` — fresh vs committed tool outputs/checks.
  - `negative_controls.json` 7,073 B `7c3f50ce…` — tampered/stale inputs rejected.
  - `tests_and_build.json` 4,695 B `ded566b1…` — build metadata, ctest/unittest tails, trace-tool outputs, probe tails.
  - `save_crosscheck_original_vs_port.json` 11,678 B `e119697d…` — live original agent-39 evidence vs fresh port saves.
  - `rule_provenance.json` 11,904 B `ec620ce4…` — cooked rule values, CDO/draw-read evidence, trace observations.
  - `stale_pin_scan.json` 9,067 B `3da069b4…` — old-pin scan classification.
  - `index.json` 1,337 B `fb4ff89b…` — evidence file index.
- Branch commits: `f64997e6` (merge candidate `a520f1f1`), `b956bab1` (merge owner `e536140f`), plus the evidence/report commit.

## Verification

All commands in `C:\dgps4-a52\repo` unless noted; independent build dir `C:\dgps4-a52\work\fix08_a52\build_cand`, prefix runs `work\fix08_a52\prefix_runs\{r1,r2}`, post runs `work\fix08_a52\runs\{run1,run2,run3}`.

```text
git rev-parse HEAD / e536140f^                      -> b956bab1... / a520f1f10b4615923f5560f90e2937974afea171
git diff --name-only e536140f HEAD -- <14 owner files> -> (empty; all owner files unchanged by merge)
g++ --version; cmake --version; ninja --version     -> 14.2.0; 3.31.6; 1.13.2
dg_playthrough.exe --repo-root C:\dgps4-a52\repo --out ...\runs\run3
  -> ok=1 records=733 body_records=731 final_tick=2674 final_screen=load sha256=a130a3f0...
     (run3 trace byte-equal to committed; run1/run2 also byte-equal, summary 9ee9fe4c... 2,189 B)
p20_trace_tool.py validate / determinism / check-golden / golden -> PASS / identical=true / PASS / byte-identical a77d93eb...
negative controls (tampered summary, tampered golden sha/records, old golden vs new trace, old trace vs new golden) -> rc=1 with expected errors
run_parity.py validate --trace ...                  -> VALID records=733
p20_build_av_cue_table.py --check                   -> OK 25,213 B 5c38fa85...
p20_agent47_scoring_flow_audit.py                   -> 79/79 PASS (fresh output byte-equal to committed)
p20_agent31_acceptance.py run ... --runs 2          -> PASS (2 runs a130a3f0..., determinism identical)
p20_agent35_acceptance_audit.py ...                 -> verdict PASS, 20/20 hard checks, 8 gaps, keyword missing {}
p20_agent9_host_integration_check.py ...            -> PASS 10/10, gaps []
run_reference_flow.py --build-dir ...               -> oracle 63/63, 780 rec/137,275 B/88de08c8..., evidence byte-equal committed
ctest --test-dir work\fix08_a52\build_cand -j 4     -> 198/198 passed (22.22 s)
DG_P20_21_BUILD_DIR=... python -X utf8 -m unittest discover -s tests\parity -p "test_p20*.py" -> Ran 150 tests OK (skipped=1)
p16_agent39_level_data_probe.py --check             -> OK 122/122
p16_agent32_fam_exe_probe.py --check                -> OK 867 vectors, vectors sha256 10c987b2...
p87_agent11_level_cost_probe.py --check             -> OK 16 checks, sha256 f3ef6b23...
p16_agent28_search_provenance_probe.py --check      -> 81/81 passed
bcs_save_codec.py validate run1\save_state\GameData.sav  -> rc=0, 46 values, unknown_fields []
bcs_save_codec.py validate run1\save_state\SystemData.sav -> rc=0, en-US, v3
```

## Handoff / Next steps

1. Integrator: accept owner `agent-10/fix08` @ `e536140f`; new authoritative p20 pins are trace `a130a3f0…` (733 rec, 99,258 B), golden `a77d93eb…`, bar_round 560 / `be9a6e1aeb039f74`, GameData 4,623 B `7d65aa32…`. Historical p20/par06/p89 reports remain intentionally unmodified.
2. Keep the original per-tick/save/cue parity gap truthful (`BLOCKED / ORIGINAL_PARITY_GAP`): closing it needs a live original capture with per-tick state/UI/cue timing, EventScript/audio instrumentation and real save-file snapshots through search/save-load (or PS4 hardware capture), plus a port save-schema reconciliation if byte-level save parity is required.
3. Optional cleanup outside fix08 scope: rerun agent-9/agent-35 evidence on a clean committed tree to drop the dirty-snapshot field; refresh the p87 stale pins (agent-2 H4) in separate tasks; coordinator may refresh the synced `agent-kit` memory snapshot mentions of `8b579471`.
4. No helper follow-up is required for H5; evidence and commands above are reproducible from the preserved work dirs and `reports/evidence/fix08/agent52/`.
