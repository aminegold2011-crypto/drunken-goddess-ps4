# fix08 — p20 playthrough trace golden drift and original per-tick parity gap (P06-A)

## Summary

Resolved the p20 golden/trace drift truthfully from the original shipping executable and cooked data, and refreshed the stale reference artifacts with provenance. On base `origin/agent-2/p95` @ `a520f1f1`:

- **Both behavioral changes are original-faithful, not regressions.**
  - p87 FAM rule: the original `GetCurrentFamAlcoholMax` (`0x144df0df0`) reads cooked `DA_GameLevel_01.Rounds[0].FamAlcoholMax = 6` (rounds `6/12/18`) and scales by `HardModifiers.FamAlcoholMaxMultiplier` (`1.5` on Hard, `1.0` on Normal), separate from `DA_MainGameRule.InitialAlcoholMax = 14`. The candidate's `family alcohol max 6` and new `Start`-state `level_runtime` event are correct (`r15` session now 560 entries / `be9a6e1aeb039f74`, historical 559 / `f142f4eacaa64e57`).
  - p16 search placement: the original `DrawSearchAssignments` (`0x144e2c080`) / `place_catalog_souls` uses the `BCS_GameLevelDataAsset` CDO default `SoulDropCount = 3`, `UniqueSoulDrawRate = 80`, `SoulSpotCandidates = [8,7,3,9]`. The stale 12-entry `SearchState.SoulAssignments` was a pre-p16 placeholder; the fresh 3-entry placement (`PaintingRight/SOULS_UNIQUE_GREED01`, `PaintingLeft/SOULS_UNIQUE_PRIDE01`, `Armor/SOULS_UNIQUE_CHARITY01`) is recovered behavior. `GameData.sav` is therefore 4,623 B / `7d65aa32...` instead of the stale 5,752 B / `7a3a1ba2...`.
- **Fixed a trace evidence-literal defect.** `src/playthrough/playthrough.cpp` hardcoded `" (559-entry reference trace hash "` while emitting the 560-entry hash. It now uses `std::to_string(round.trace.size())`, so the final header reads `(560-entry reference trace hash be9a6e1aeb039f74)`. This changes the trace bytes/sha versus the pre-literal fix proposal (`47417b66...`); all final artifacts were regenerated from this binary.
- **Refreshed golden/trace/docs/evidence/pins.** Final deterministic candidate output: `733` records (`731` body; header + summary), `99,258` bytes, sha256 `a130a3f0c0fc4808fce40bdb2459d793ad864b0833b1e1715c91400a20a791b7`; golden 2,595 B sha256 `a77d93eb0348f3297f04177222e39ba00cfb1644aaeb1d976c692dc78916c9d0`; `GameData.sav` 4,623 B sha256 `7d65aa3294a208b114342350c57565373368253fcd4cdf74525b248445e5d851`; `SystemData.sav` 1,869 B `d007c2b8...`; settings 464 B `e57b3c0a...`. `p20_trace_tool.py check-golden`, validate, determinism, `run_parity.py validate`, agent-47 79/79 and the p20 Python matrix (150 tests, 1 skipped) all pass; full `ctest` is 198/198.
- **Original per-tick/save/cue parity remains BLOCKED / `ORIGINAL_PARITY_GAP`.** No live original full-playthrough capture with per-tick state, audio cue and save-file evidence exists in the corpus. The exact blocker and required capture work are documented under Findings and Handoff; no original-parity claim is made.

## Findings

### Original-rule verification (fresh commands this session)

Working directory `C:\dgps4-a10\repo`; original exe `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` 151,393,064 B sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image base `0x140000000`. The original cache was present under `C:\dgps4-cache\original` (`ps4-fetch.py ensure` CORE READY).

| Check | Command | Observed result |
| --- | --- | --- |
| Cooked level / enum / CDO probes | `python tools\rev\p16_agent39_level_data_probe.py --check` | PASS 122/122 checks; evidence matches `analysis/gameplay/p16_agent39_level_data_evidence.json` |
| Native FAM vectors | `python tools\rev\p16_agent32_fam_exe_probe.py --check` | PASS 867 vectors (`alcohol_max=238 cost_scaler=234 weight_scaling=150 ...`), vectors sha256 `10c987b2d1961a9d58d17574fe7423117aa5e08c7a45fd93b19cdf4f7231220a` |
| Level-cost native analysis | `python tools\rev\p87_agent11_level_cost_probe.py --check` | PASS 16 checks, 13 functions / 553 instructions, sha256 `f3ef6b23069efd1981d4098d35e6107988cb263f96f24b434c9f84f188232572` |
| Search provenance probe | `python tools\rev\p16_agent28_search_provenance_probe.py --check` | PASS 81/81 (0 failures) |
| Cooked data values | `analysis/gameplay/extracted/data/game_levels.json` (31,339 B sha256 `d832d43a6ab688ceb538ecfe373c031c0de91a09dcf0be8ca9e6f120937bb705`) and `main_game_rule.json` | `DA_GameLevel_01` FamAlcoholMax `[6,12,18]`; L2/L3/L4/L5 first rounds `[36,42,48]`, `[66,72,78]`, `[108,138,168]`, `[6,7,8,...]`; `InitialAlcoholMax 14`; `HardModifiers.FamAlcoholMaxMultiplier 1.5` |
| Search CDO | `p16_agent39_level_data_evidence.json` `cdo_constructor` (`BCS_GameLevelDataAsset` ctor `0x144de6870`) | `SoulDropCount 3`, `UniqueSoulDrawRate 80`, `SoulSpotCandidates [8,7,3,9]` at offsets `88/92/96` |

Helper agent-2 independently confirmed H1 on branch `agent-2/help-fix08` @ `adf1a649` (`reports/helpers/fix08-agent-2.md`, evidence `reports/evidence/fix08/agent2/`): independent Capstone/Unicorn probe 341/341 checks PASS, fresh original extraction 59/59 non-index files identical to committed extracted data, and the same 733-record trace (pre-literal-fix `47417b66...`). Its H4 `stale_p20_pins.json` was used as the refresh checklist; all 23 current-fact doc lines, tool/test pins, source literal and evidence files were updated. Helper branches `origin/helpers/fix08/agent-3`, `agent-52` and `agent-58` contained only FLEET claim/helper marker commits at inspection time; no deliverables to merge.

### What changed and final artifact pins

- `src/playthrough/playthrough.cpp`: header evidence now computes entry count from `round.trace.size()` (`560`).
- Final build: MinGW g++ 14.2.0, CMake 3.31.6, Release, build tree `C:\dgps4-a10\work\fix08_build`; binary `dg_playthrough.exe` 5,894,406 B sha256 `1df32cbfd265057598a2744bd9e4b0fa05c74be4cefcbd7bb75a256725325a89`.
- Fresh runs `C:\dgps4-a10\work\fix08_run3` and `fix08_run4` are byte-identical: trace 99,258 B sha256 `a130a3f0c0fc4808fce40bdb2459d793ad864b0833b1e1715c91400a20a791b7`, 733 records = 74 state + 558 event + 39 input + 32 ui + 14 audio + 8 save + 4 score + 2 video (body 731), final tick 2674 screen `load`; summary 2,189 B sha256 `9ee9fe4c372fcb75f07f5e0a75cf3ba15d840644aaa745e033c64c7e53e3d8f0`.
- `analysis/parity/p20_full_playthrough.trace.jsonl`: copied from run3 (99,258 B `a130a3f0...`). Header evidence line reads `bar_round from r15 run_full_round_scenario seed=20261229 (560-entry reference trace hash be9a6e1aeb039f74)`.
- `analysis/parity/p20_trace_golden.json`: regenerated (2,595 B sha256 `a77d93eb0348f3297f04177222e39ba00cfb1644aaeb1d976c692dc78916c9d0`).
- `GameData.sav` 4,623 B `7d65aa32...`: GVAS BCS_SaveGame; `SoulAssignments` is a 3-element array (PaintingRight/GREED01, PaintingLeft/PRIDE01, Armor/CHARITY01) vs the stale 12-element array (-1,129 B); `RabbitAssignments` remains 8 entries; all save/load re-read equality checks pass.
- `analysis/parity/p20_agent21_reference_flow_evidence.json` (7,959 B sha256 `46255f282c1d1b902b1c3ad0297b6804893348d1d6fad82305198cf1334325fa`): oracle 63/63 PASS; composite 780 records / 137,275 B / `88de08c891eb17ae92433a2f68ffcb93a7a9508dea319c923cab2821c238a694`; bar_round 560 / `be9a6e1aeb039f74`; driver 663 records / 594 local ticks / last global tick 3149; save 3,464 B sha256 `afdeda843b3271773d40b775477974c281255230bbaa86765139e312c2c0d73f`; search seed has 4 soul assignments (1 guaranteed WallMirror `SOULS_SPECIAL_SILVER01` + 3 drawn) and 8 rabbit assignments.
- `analysis/parity/p20_agent47_p86_scoring_flow_evidence.json` (10,294 B LF sha256 `7be1eee48e1c926229e6f2ab1815a50744379e7209cd9dfcfff1984b94256fe8`): 79/79 PASS. Tool defaults updated to `SESSION_ENTRIES = 560`, `SESSION_TRACE_HASH = "be9a6e1aeb039f74"`; `--json-out` now writes LF explicitly on Windows; test fixture updated; historical hash roots remain only as rejection vectors/docs.
- `analysis/parity/p20_agent31_full_run_acceptance.json` (10,041 B sha256 `a32d00bd930312fce5015f84e91f50ca6f5174c4ee4c10619b8343de47c8f4d0`): PASS, 2 runs, exit 0, both trace `a130a3f0...`. `golden_check` is `null` because the p20 trace golden schema (`dg-p20-trace-golden-v1`) is not the acceptance-golden schema (`dg-p20-acceptance-golden-v1`); p20 golden checking is covered by `p20_trace_tool.py check-golden`. No incorrect `--golden` argument was passed.
- `analysis/parity/p20_agent9_host_integration.json`: PASS all 10 checks (audio/video/UI provenance, boot prefix, determinism, linkage, p14 schema, p20 profile, trace tool, save/load); 2 runs `a130a3f0...`, binary sha `1df32cbf...`, dirty working-tree snapshot recorded.
- `analysis/parity/p20_agent35_acceptance_audit.json`: verdict PASS, hard checks 20/20; 8 informational gaps remain documented in doc section 7 (EventScript VM not linked, no post-title input records, hand-authored transitions, growth result inputs, p73 host payload, audio cue scope, original golden gate reference-only, docs keyword audit). Docs now include all expected honesty keywords (`missing: {}`); the gap entry is still emitted by the tool with an empty keyword map.
- `docs/parity_playthrough.md` (24,873 B LF sha256 `eb68887644adaafe5c976581fee7f90e5117604e9a55bf12d10161b74e598b19`): refreshed counts/hashes/evidence, added recovered-rule provenance for p87 family alcohol max 6 and p16 `DrawSearchAssignments` / `SoulDropCount=3`, refreshed test counts (`150 tests, 1 skipped`; `ctest 198/198`), and clarified save schema/limitations wording.
- `tools/parity/p20_agent21_reference_flow/run_reference_flow.py` + `tests/parity/test_p20_agent21_reference_flow.py`: updated session pins (560 / `be9a6e1aeb039f74`, bar steps 560, save size 3464, 4 soul / 8 rabbit assignments), added `libdg_search_native_placement.a` and `libdg_search_p16_agent39.a` driver libs, corrected save/load tick offsets to +589/+591 (driver emits one tick per r15 entry; 559->560 shifts local driver ticks 593->594, records 662->663, last global tick 3148->3149).

Historical reports and pre-p86 artifacts were not modified: `reports/tasks/p20.md`, `reports/helpers/p20-*.md`, `reports/helpers/p95-agent-1.md`, `reports/helpers/p91-agent-15.md`, `reports/evidence/p93/agent13/closure_a44.json`, `analysis/parity/p20_agent9_trace_pre_p86.jsonl`, `docs/ps4/P93_P95_BIG_TEAM_SPLIT.md`, `docs/ps4/ORIGINAL_VS_PORT_PARITY_AUDIT.md`, and `board/tasks.json`. The pre-p87 559-entry / `f142f4ea...` mentions in docs/tests are explicitly labelled historical.

### Original per-tick parity blocker (confirmed, not fixed)

- `tools/parity/goldens/manifest.json`: 3 original entries `p02.full_flow` (178 records), `p49.boot_title` (32), `p49.late_flow` (106) are all `source: "original"` with **`gate=false`**; 6 synthetic entries are the only gate vectors. The original goldens contain no save records/digests and no audio records and no per-tick EventScript/gameplay state matching `dg-parity-trace-v1`.
- `analysis/parity/p89_port_vs_original.json` (verdict `ORIGINAL_PARITY_GAP`, sha256 `0cbb0cdf12518bde...`): 0/6 exact-profile diffs, 0/6 runtime-profile diffs, 0/6 semantic matches, port screenshots 0 vs original 66; port host replay reaches only `boot,title,gameplay` while original screens include `bar_round,cutscene,load,menu,pause,result,search,settings`.
- Existing live-capture harness (`tools/rev/capture/p49_capture.py`) launches the original exe under WARP and records real BitBlt screenshots + SendInput events only. It has no EventScript audio-command instrumentation, no game-save snapshot/digest capture, and no per-tick state/UI emitter matching the port trace. The committed `p49` live bundle is boot/title/late-flow screenshots/trace, not a p20 save/audio/state parity capture. `p02.full_flow` spans 3,532,767 ms and exceeds the port replay runner's `ticks <= 1,000,000` cap; current p02 probe is truncated to 300,000 ms.
- This host run did not re-execute the original executable; original-exe provenance is sha256 pinned and verified from cache/probes. Required to close the gap: a live original-game capture with (a) instrumented EventScript command dispatch timing/audio (or audio capture synced to trace ticks), (b) real save-file bytes/digests for GameData/SystemData/settings before/after save-load, and (c) per-tick state/UI/cue records, plus a port emitter/replay spec for that full scenario; or console/hardware capture on PS4. Until then p20 per-tick parity stays BLOCKED / `ORIGINAL_PARITY_GAP`.

## Changes

- Fixed dynamic 560-entry header literal in `src/playthrough/playthrough.cpp`.
- Refreshed `analysis/parity/p20_full_playthrough.trace.jsonl`, `p20_trace_golden.json`, `p20_agent21_reference_flow_evidence.json`, `p20_agent31_full_run_acceptance.json`, `p20_agent9_host_integration.json`, `p20_agent35_acceptance_audit.json`, `p20_agent47_p86_scoring_flow_evidence.json` from fresh builds/runs.
- Updated `tools/parity/p20_agent21_reference_flow/run_reference_flow.py`, `tests/parity/test_p20_agent21_reference_flow.py`, `tools/parity/p20_agent47_scoring_flow_audit.py`, `tests/parity/test_p20_agent47_scoring_flow_audit.py` pins/expectations.
- Updated `docs/parity_playthrough.md` facts, provenance and limitation keywords.
- Added this report. No original game binaries/media or secrets committed.

## Verification

All commands run in `C:\dgps4-a10\repo` unless noted:

```text
python tools\rev\p16_agent39_level_data_probe.py --check        -> OK 122/122
python tools\rev\p16_agent32_fam_exe_probe.py --check          -> CHECK OK 867 vectors
python tools\rev\p87_agent11_level_cost_probe.py --check       -> CHECK OK 16 checks
python tools\rev\p16_agent28_search_provenance_probe.py --check -> 81/81 passed
cmake --build work\fix08_build -j 8 (from C:\dgps4-a10)         -> 442/442 targets linked (Release, MinGW 14.2.0)
ctest --test-dir work\fix08_build -j 4 --output-on-failure      -> 100% tests passed, 0 failed out of 198
python -X utf8 -m unittest discover -s tests\parity -p "test_p20*.py" -> Ran 150 tests, OK (skipped=1)
python tools\parity\p20_trace_tool.py validate --trace analysis\parity\p20_full_playthrough.trace.jsonl
  -> PASS ... sha256=a130a3f0... bytes=99258 records=733
python tools\parity\p20_trace_tool.py determinism --trace work\fix08_run3\trace.jsonl --trace work\fix08_run4\trace.jsonl
  -> PASS determinism runs=2 identical=true sha256=a130a3f0... bytes=99258 records=733
python tools\parity\p20_trace_tool.py check-golden --trace analysis\parity\p20_full_playthrough.trace.jsonl --golden analysis\parity\p20_trace_golden.json
  -> PASS golden=p20.full_playthrough trace_sha256=a130a3f0... bytes=99258 records=733
python tools\parity\run_parity.py validate --trace analysis\parity\p20_full_playthrough.trace.jsonl
  -> VALID ... records=733 source=port ... sha256=a130a3f0...
python tools\parity\p20_build_av_cue_table.py --check
  -> OK ... sha256=5c38fa85d3e4673ab0ca9f325ae587b1425e187e7822a691fd504bc08efff052 bytes=25213
python tools\parity\p20_agent47_scoring_flow_audit.py --trace analysis\parity\p20_full_playthrough.trace.jsonl
  -> checks passed: 79/79; RESULT: PASS
python tools\parity\p20_agent21_reference_flow\run_reference_flow.py --build-dir work\fix08_build --output work\fix08_ref_flow3\trace.jsonl --evidence analysis\parity\p20_agent21_reference_flow_evidence.json
  -> oracle 63/63 PASS, 780 records / 137275 B / sha256 88de08c8..., save 3464 B afdeda84...
python tools\qa\p20_agent35_acceptance_audit.py --repo-root C:\dgps4-a10\repo --binary C:\dgps4-a10\work\fix08_build\bin\dg_playthrough.exe --work-dir C:\dgps4-a10\work\fix08_a35 --out analysis\parity\p20_agent35_acceptance_audit.json
  -> verdict PASS, hard checks 20/20, gaps 8 (informational/doc scope only; docs keywords missing={})
python tools\parity\p20_agent9_host_integration_check.py --repo C:\dgps4-a10\repo --playthrough-exe C:\dgps4-a10\work\fix08_build\bin\dg_playthrough.exe --boot-harness-exe C:\dgps4-a10\work\fix08_build\bin\dg_boot_harness_cli.exe --build-dir C:\dgps4-a10\work\fix08_build --work-dir C:\dgps4-a10\work\fix08_a9 --out analysis\parity\p20_agent9_host_integration.json
  -> PASS checks=10 failed=[] skipped=[] gaps=[]
```

Earlier failures on the path to this result (fixed, not hidden): pre-fix `check-golden` exited 1 with 6 mismatches (stale golden/trace); `p20_agent47` default failed 77/79 on stale 559/`9b591e95...` pins; agent-21 reference-flow test initially failed on save size 3464 vs 4250, then on save/load tick offset (expected +588/+590 vs observed +589/+591), both now fixed and passing. No unchecked-box markers or placeholders were used.

## Handoff / Next steps

1. Integrator: merge `agent-10/fix08` (based on `origin/agent-2/p95` `a520f1f1`); no gameplay code beyond the trace header literal changed. Keep historical p20/par06/p89 reports as evidence history; this report supersedes stale p20 artifact pins.
2. Close the original per-tick/save/cue parity gap with a live original capture as specified above (instrumented EventScript/audio timing + real save-file bytes/digests + per-tick state/UI records, and a port emitter/replay spec), or PS4/console capture; until then keep `ORIGINAL_PARITY_GAP` / `BLOCKED` truthful.
3. Side finding from helper agent-2 (not changed here; out of fix08 p20 scope): p87 tooling pins on `a520f1f1` are stale relative to current files: `data/gameplay/levels.json` sha `51dc316c...` vs pinned `a5c8bc3e...` in `p87_fam_level_conformance.py`, `p87_agent43_level_state_vectors.py`, `p87_agent57_level_cost_native.py`; and 5 wiring hashes in `p87_agent1_state_contract_verify.py` (`CMakeLists.txt`, `src/gameplay/CMakeLists.txt`, `src/gameplay/main_game_session.cpp`, `src/gameplay/main_game_session.h`, `tests/gameplay/CMakeLists.txt`). Data and 14/14 wiring semantics verify once pins are refreshed per `reports/helpers/fix08-agent-2.md`.
4. If docs or evidence are changed again, rerun `p20_agent35_acceptance_audit.py`, `p20_agent9_host_integration_check.py`, `p20_agent31_acceptance.py run`, and the p20/trace checks so committed evidence hashes stay in sync.
