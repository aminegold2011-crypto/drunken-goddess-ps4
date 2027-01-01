# par06 — P06-B host integration, full ctest, acceptance summary and state-sequence compare (agent-1)

## Summary

Helper row **P06-B** on `par06` (owner agent-11). Candidate pinned to
`origin/agent-2/p95` @ `a520f1f10b4615923f5560f90e2937974afea171` +
`origin/agent-51/p93` @ `d8d0a25f634d0058f6997891dc3a73ffde1f6945` (both
re-checked with `git ls-remote` at report time; tested worktree HEAD
`a520f1f1`, branch base `origin/main` `eb38eb2d`). I built the candidate from
scratch in a clean worktree (`C:/dgps4-a1/work/par06b_a1/tree`) and clean
Release build directory (`C:/dgps4-a1/work/par06b_a1/build`) with LLVM clang
20.1.8 (`x86_64-pc-windows-msvc` target, lld-link), CMake 3.31.6, Ninja 1.13.2
(658/658 targets, `BUILD_RC=0`), then ran the full host test suite, the p20
acceptance/audit tools, the p89 original-vs-port re-check and a fresh
state-sequence comparison against the original capture goldens.

**Truthful verdict for P06-B:**

- **Host functional/runner acceptance on the candidate: PASS.** Full
  `ctest` 198/198 passed; fresh `dg_playthrough.exe` runs are byte-identical
  and valid (`records=733 body=731 bytes=99258 sha256=47417b66...`,
  `final_tick=2674 final_screen=load`); agent-31 acceptance check 9/9 and
  run 3/3 PASS; p20 trace-tool validate/determinism PASS; p20 AV cue table
  regeneration PASS; p14 `validate`, `validate-manifest` and
  `gate --require-original --host-smoke` PASS.
- **Candidate behaviour vs committed p20 trace/golden/docs: MISMATCH (stale
  committed reference).** The committed 732-record trace (`8b579471...`,
  99,102 B, GameData 5,752 B `7a3a1ba2...`, session 559/`f142f4...`) is stale;
  the current candidate deterministically produces 733 records
  (`47417b66...`, 99,258 B, GameData 4,623 B `7d65aa32...`, session 560/
  `be9a6e1aeb039f74`). `p20_trace_tool.py check-golden` fails with 6
  mismatches; agent-35 audit verdict `FAIL` (17/18 hard checks, sole failure
  `deliverables.reference_trace_and_golden`); agent-47 scoring audit fails
  stale `559`/`9b591e95` pins (77/79 default, 78/79 with
  `--session-trace-hash be9a6e1aeb039f74`); docs still advertise 732/`8b579471`.
  Root cause of the trace delta is already proven by agent-12 P06-A (p87 merge
  `534cdf28`: FamAlcoholMax 14->6, new `level_runtime` event, session 560/
  `be9a6e1a`; p16 search placement: SoulAssignments 12->3, GameData
  5,752->4,623 B). I independently reproduced the same fresh trace, hash and
  delta.
- **Host integration checker (agent-9): 9/10 PASS; `linkage` FAIL is a checker
  toolchain false-negative.** The checker only matches MinGW-style
  `libdg_*.a` tokens in `build.ninja`; this clang-cl-ABI build emits
  `lib/dg_*.lib`. The real link line contains all 8 required recovered
  libraries, no `dg_runtime`, no `app_scene` (independent check PASS, see
  `linkage_independent_clangcl.json`). The other 9 checks all PASS.
- **Original-vs-port state-sequence parity: BLOCKED / ORIGINAL_PARITY_GAP.**
  The three committed original goldens are reference-only (`gate=false`,
  transcribed WARP captures at `tick_rate=1000` with screenshots and curated
  screen states, no per-tick EventScript trace). Against the fresh p20 port
  trace they differ in screen runs, transitions and input-key vocabulary;
  fresh p89 `dg_runtime` replays still score exact 0/6, runtime 0/6, semantic
  0/6, 0 port screenshots vs 66 original. No per-tick original runtime trace
  exists to gate on, so original parity cannot be claimed PASS.

No rubber-stamp: functional acceptance passes, but the committed reference
artifacts/docs are stale (`MISMATCH`) and original parity remains
`BLOCKED/ORIGINAL_PARITY_GAP`.

## Findings

### 1. Fresh candidate run and full ctest (all confirmed)

Fresh `dg_playthrough.exe` (sha256
`b8435e30b613d4c20f7e2a79234ef8183ef89351a7333d8bd2941aae782993ef`) was run
twice to separate output directories:

- `run1` and `run2` traces are byte-identical: 733 records (731 body),
  99,258 B, sha256
  `47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58`,
  `final_tick=2674`, `final_screen=load`.
- Save files identical across runs: `GameData.sav` 4,623 B
  `7d65aa3294a208b114342350c57565373368253fcd4cdf74525b248445e5d851`,
  `SystemData.sav` 1,869 B
  `d007c2b837d04c2766c3f941fe713940939fd2419b59345c7b4044ad15c05071`,
  `GameUserSettings.ini` 464 B
  `e57b3c0a171a7eb0d530e9ef333ab75c9fa200094ec1001c7ca586db60088f83`.
- Full `ctest --test-dir C:/dgps4-a1/work/par06b_a1/build -j 4
  --output-on-failure`: **198/198 passed, 0 failed, 41.60 s** (including
  `dg_playthrough_tests`, `dg_playthrough_cli`, `dg_p20_edge_flows_tests`).
- `python -m unittest discover -s tests/parity -p "test_p20*.py"`:
  **134 tests, OK (skipped=2), 28.7 s**.

### 2. Candidate vs committed p20 reference — stale golden/docs/audit pins

`p20_trace_tool.py check-golden --trace run1/trace.jsonl --golden
analysis/parity/p20_trace_golden.json` returns rc=1 with 6 mismatches:
`trace_sha256` (`8b579471...` -> `47417b66...`), `trace_bytes`
(99,102 -> 99,258), `records` (732 -> 733), `record_counts` (`event`
557 -> 558), `cues` (`event` 557 -> 558) and the save/load profile fields
(5,752/`7a3a1ba2...` -> 4,623/`7d65aa32...`).

`run_parity.py diff --profile exact` committed-vs-fresh reports
`counts`: actual 733, golden 732, compared pairs 731, extra records 1,
missing 0, numeric fields compared 660, **mismatches 514**
(`value_mismatch` 513, `extra_record` 1). Top mismatch paths:
`event.data.seq` 495 (all subsequent event sequence numbers shift +1),
`event.detail` 7, `event.name` 1, `save.sha256` 2, `save.size` 2,
`summary.counters.*` 6. Non-event mismatches (10):

- line 723 and line 727 `save.sha256` `7a3a1ba2...` -> `7d65aa32...` and
  `save.size` 5752 -> 4623;
- line 731/732 summary counters `body_records` 730 -> 731, `records`
  732 -> 733, `save_profile_bytes` 5752 -> 4623, `save_profile_sha256`
  `7a3a1ba2...` -> `7d65aa32...`, `session_entries` 559 -> 560,
  `session_trace_hash` `f142f4eacaa64e57` -> `be9a6e1aeb039f74`.
- First body difference: fresh inserts one `event` record
  `level_runtime` at fresh line 139 / tick 2571 (`detail="level=1 round=1
  fam_alcohol_max=6 round_cost_base=10 hard=false"`, data.seq 10), which
  shifts all later event seq values; old `init` event detail
  `max_alcohol=14` becomes `fam_alcohol_max=6`.
- Header line 1 also differs: committed header says `(559-entry reference
  trace hash f142f4eacaa64e57)`, fresh header says `(559-entry reference
  trace hash be9a6e1aeb039f74)`.

**New concrete defect found:** `src/playthrough/playthrough.cpp:1449`
hard-codes the literal `" (559-entry reference trace hash " +
session_trace_hash`, so the fresh trace header still claims **559-entry**
while `summary.counters.session_entries=560` and `session_trace_hash=
be9a6e1aeb039f74`. The entry count in the header string must be computed
from `round.trace.size()` (same value already stored at
`playthrough.cpp:751/753`) or the literal corrected.

Stale committed artifacts confirmed by direct inspection:

- `analysis/parity/p20_full_playthrough.trace.jsonl` (732 rec, 99,102 B,
  `8b579471...`) and `analysis/parity/p20_trace_golden.json` (trace-golden
  schema pinning the same hash).
- `docs/parity_playthrough.md` lines 32, 53, 141, 151-154, 164-166,
  207-208, 214-217, 226, 266-269, 282 (`732`, `99102`, `8b579471`,
  `5752`, `7a3a1ba2`, `559`, `f142f4`, `session_entries 559`).
- `reports/tasks/p20.md` lines 11-12, 40, 44, 51, 85, 90, 95.
- `tools/parity/p20_agent47_scoring_flow_audit.py` lines 57-61
  (`P86_SESSION_TRACE_HASH="9b591e95711a7b4e"`,
  `P86_SESSION_ENTRIES=559`, `P86_SESSION_TICKS=32`,
  `P86_SEED12345_ENTRIES=547`): default run 77/79 fails
  `session.entries` (`expected 559, got 560`) and `session.trace_hash`
  (`expected '9b591e95711a7b4e', got 'be9a6e1aeb039f74'`); with
  `--session-trace-hash be9a6e1aeb039f74` it is 78/79, failing only the
  stale `session.entries` pin.
- `analysis/parity/p20_agent21_reference_flow_evidence.json` +
  `tools/parity/p20_agent21_reference_flow/run_reference_flow.py` lines
  585-586, 935-943 still assert 559 entries / `f142f4eacaa64e57`; that
  oracle is a host-module oracle with its own provenance caveat (no
  original runtime capture) and is stale against the candidate.
- Committed `analysis/parity/p20_agent9_host_integration.json` and
  `analysis/parity/p20_agent35_acceptance_audit.json` also carry old
  732/99,102/`8b579471` pins.

`p20_trace_tool.py golden` regeneration from our fresh trace produced a
2,595 B proposed golden with sha256
`75341afa11140aff0dffc0bc440c5b224604e93a5a7f62e469166dcc226d1574`
(byte-identical to agent-12's proposal), and `check-golden` against it
PASSES on the fresh trace.

### 3. Acceptance/audit summary on the candidate

- `p20_agent31_acceptance.py check --trace run1/trace.jsonl`: PASS (9/9:
  schema, canonical_bytes, source_port, summary_ok, header_screens_all,
  state_screens_all, first_state_boot, cues_all, save_load_roundtrip).
- `p20_agent31_acceptance.py run --runs 2`: PASS 3/3 (`runs_completed`,
  `determinism` identical=true, `acceptance_all_runs`), both traces sha256
  `47417b66...` 99,258 B.
- `p20_agent31_acceptance.py check-golden --golden
  analysis/parity/p20_trace_golden.json`: **FAIL** — this subcommand expects
  the `dg-p20-acceptance-golden-v1` format, but the committed p20 golden is
  `dg-p20-trace-golden-v1` (5 schema errors). That is a second
  tooling/format mismatch to reconcile when refreshing golden artifacts
  (use `p20_trace_tool.py golden` for the trace-golden format).
- `p20_trace_tool.py validate` PASS (`records=733 source=port
  scenario=p20.full_playthrough screens=boot,title,menu,bar_round,gameplay,
  search,result,save,load,settings,pause,video sha256=47417b66...`);
  `determinism --trace run1 --trace run2` PASS (2 runs, identical=true).
- `run_parity.py validate` PASS; `run_parity.py validate-manifest`: VALID
  manifest `tools/parity/goldens/manifest.json` sha256
  `accc66b57af0f76d2f32eeb885dea9c5d106abe2d64da3187efa5fee1f3f8400`,
  entries=9, gate=6, sources `{original:3, synthetic:6}`, records=446,
  coverage_gaps empty.
- `run_parity.py gate --require-original --host-smoke`: **PARITY GATE PASS**
  — 6/6 synthetic entries replayed with 0 mismatches, 3 original entries
  `status=loaded` (gate=false, reference-only), coverage_ok, require_original
  satisfied, host_smoke_ok. This proves corpus/schema/host-smoke integrity
  only, **not** gameplay/original parity.
- `p20_agent35_acceptance_audit.py --trace run1/trace.jsonl --out ...`:
  **verdict FAIL**, 17/18 hard checks pass, 9 runs executed. Sole failing
  hard check: `deliverables.reference_trace_and_golden` (reference trace sha
  `8b579471...` != fresh `47417b66...`; golden sha `8b579471...` != fresh).
  All other trace/model checks pass (schema/canonical/screens/cues/audio
  cue table regen/video assets/save digest pairs/p86 scoring conformance/
  module linkage/no clean-room markers/docs/task report).
  Recorded gaps (8):
  - `eventscript_vm_not_linked` (high): `dg_playthrough_core` does not link
    `dg_event_runtime`/`dg_story`; stages use recovered gameplay_session/
    search_runtime/ui/persistence only.
  - `post_title_stages_have_no_input_records` (medium): all 39 input records
    are in the boot_harness prefix (tick < 2550); post-title stages are
    scripted module calls.
  - `hand_authored_stage_transitions` (medium): 6 `state replace` records
    from tick 2550 are emitted at fixed tick bases; stages are independent
    scenarios, not one state machine.
  - `growth_transition_inputs` (low), `save_format_p73_host_payload` (low),
    `audio_cue_semantics_scope` (medium: 14 audio cues from recovered
    unconditional PlaySE/PlayBGM commands at dispatch tick; intra-script
    Wait timing not modelled), `original_golden_gate_status` (medium:
    originals gate=false, no port trace diff-gated against original),
    `docs_honesty_keywords` (low).
- `p20_agent9_host_integration_check.py` with `--build-dir` = fresh build:
  **9/10 checks PASS** (`determinism`, `p14_schema`, `p20_profile`,
  `p20_trace_tool`, `boot_prefix`, `audio_provenance`, `video_provenance`,
  `ui_provenance`, `save_load`), **`linkage` FAIL**. Failure is **not** a
  real linkage failure: this checker tokenises `build.ninja` for names
  starting `libdg_` and ending `.a` (MinGW ABI); our clean LLVM clang
  `x86_64-pc-windows-msvc` build emits `lib/dg_*.lib`, so
  `linked_dg_libs=[]` and all 8 required `.a` names are reported missing.
  Independent verification of the actual `build bin/dg_playthrough.exe`
  target line and `LINK_LIBRARIES`: 28 `dg_*.lib` libraries linked,
  including all 8 required recovered libraries (`dg_boot_harness`,
  `dg_gameplay_session`, `dg_search_runtime`, `dg_scoring_ui`,
  `dg_persistence`, `dg_ui`, `dg_scoring`, `dg_save`), forbidden
  `dg_runtime` absent, executable contains no `app_scene` bytes — PASS
  (`linkage_independent_clangcl.json`). The checker's other 9 checks pass,
  including the boot harness prefix (107/107 matched, trace sha
  `4b44475ac54e9c953f6c4ae10d452cb2ec5a0d5ce441a1668927da5cab59efac`),
  audio cue table (sha `5c38fa85...`, 14 cues, 5 BGM/9 one-shot), UI
  layouts (101 indexed, 12 bound paths, 0 errors) and GVAS/INI save
  round-trip. (Agent-12 reported 10/10 on a MinGW-ABI build, consistent with
  this being an extension-matching defect in `check_linkage`, not missing
  libraries.)

### 4. State-sequence compare vs original traces (P06-B core)

Committed original goldens verified against
`tools/parity/goldens/manifest.json` (manifest sha256
`accc66b57af0f76d2f32eeb885dea9c5d106abe2d64da3187efa5fee1f3f8400`):
all three match manifest sha256/bytes/records and are `source=original`,
`gate=false`, `gate_reason="reference-only original capture: transcribed
from real shipping-build WARP capture evidence ... no port host emitter/
replay spec exists yet ..."`:

- `p02.full_flow`: 178 records, 27,434 B, sha `703e81912ecdd89f...`,
  32 screenshot records, tick_rate 1000.
- `p49.boot_title`: 32 records, 6,920 B, sha `9a75b14cc32e83e7...`,
  13 screenshots, tick_rate 1000.
- `p49.late_flow`: 106 records, 17,896 B, sha `48f97e1d5fc74409...`,
  21 screenshots, tick_rate 1000.

Original source captures on disk match the golden header evidence, and
the original shipping exe sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`
was verified on disk (`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\
Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`). Original
capture files: `analysis/rev/captures/trace.jsonl` 304,001 B sha
`333aebf1...`; `p49/boot_title/trace.jsonl` 65,469 B sha `472c778e...`;
`p49/late_flow/trace.jsonl` 181,032 B sha `92387401...`.

Fresh port p20 trace (`tick_rate=60`, source=port): 74 state records in 16
screen runs:
`boot, video, title, gameplay, pause, settings, pause, gameplay, pause,
title, menu, bar_round, search, result, save, load`. No screenshot records
(0), 39 input records all in the boot prefix.

| Original golden (gate=false, tick_rate 1000) | Original screen runs | Port LCS of runs | Missing original screen(s) | Extra port screens | Shared transitions | Input keys equal |
|---|---|---|---|---|---|---|
| `p02.full_flow` | boot, title, settings, menu, cutscene, bar_round, result, pause, settings, pause, title, load, bar_round, menu, search (15 runs) | 8 | `cutscene` | `gameplay, save, video` | `pause->settings`, `pause->title`, `settings->pause` | no (orig `ENTER,ENTER,W,W,W,W,ENTER*...,SPACE,ESC,ESC,ESC,W,ESC,W,W,E` vs port `Down/Enter/Escape/R/Backspace/Left`) |
| `p49.boot_title` | boot, title, settings, title, menu, cutscene (6 runs) | 5 | `cutscene` | `bar_round, gameplay, load, pause, result, save, search, video` | `title->menu` | no (orig `ENTER,SPACE`) |
| `p49.late_flow` | title, bar_round, search, bar_round, cutscene, bar_round, result, pause, settings, menu (10 runs) | 4 | `cutscene` | `boot, gameplay, load, save, video` | `bar_round->search`, `pause->settings` | no (orig `ENTER,E,W,W,W,E,ESC,ESC`) |

Concrete transition mismatches:

- vs p02: original transitions absent from port (11): `boot->title`,
  `title->settings`, `settings->menu`, `menu->cutscene`,
  `cutscene->bar_round`, `bar_round->result`, `result->pause`,
  `title->load`, `load->bar_round`, `bar_round->menu`, `menu->search`.
  Extra port transitions (12): `boot->video`, `video->title`,
  `title->gameplay`, `gameplay->pause` (x2), `pause->gameplay` (x2),
  `title->menu`, `menu->bar_round`, `bar_round->search`, `search->result`,
  `result->save`, `save->load`.
- vs p49.boot_title: missing original `boot->title`, `title->settings`,
  `settings->title`, `menu->cutscene`; extra port `boot->video`,
  `video->title`, `title->gameplay`, `gameplay->pause`, `pause->settings`,
  `settings->pause`, `pause->gameplay`, `pause->title`, `menu->bar_round`,
  `bar_round->search`, `search->result`, `result->save`, `save->load`.
- vs p49.late_flow: missing original `title->bar_round`,
  `search->bar_round`, `bar_round->cutscene`, `cutscene->bar_round`,
  `bar_round->result`, `result->pause`, `settings->menu`; extra port
  `boot->video`, `video->title`, `title->gameplay`, `gameplay->pause`,
  `settings->pause`, `pause->gameplay`, `pause->title`, `title->menu`,
  `menu->bar_round`, `search->result`, `result->save`, `save->load`.
- Shared raw `state` names: p02 none, p49.boot_title only `title`,
  p49.late_flow none. Input-key multisets have **zero overlap**
  (port `{Backspace:2, Down:12, Enter:15, Escape:6, Left:2, R:2}` vs
  originals combined `{E:3, ENTER:13, ESC:6, SPACE:2, W:10}`) — comparing
  input/state semantics needs a normalization adapter; raw equality is
  false for all three goldens.
- Original screenshot coverage vs port: 32/13/21 vs 0; port covers
  `gameplay` (not in original curated union) and misses `cutscene` entirely.

Fresh p89 re-check on this candidate (`tools/parity_audit/p89_port_compare.py`
with fresh `dg_runtime.exe` sha `bbd0117a...`, outputs in
`work/par06b_a1/p89work/`, evidence copied to
`reports/evidence/par06/agent1/p89_port_vs_original_fresh.json`):
verdict **`ORIGINAL_PARITY_GAP`**; 2 deterministic port replays (60 records
each: `ba36a83fbfe8050ade8864b30d51ecac4d06a736e1bdd7c9d8a31752bf025e54`
and `98948815db35c5d7f240412667225a3fc6bdead50dcc44bd0fca288695054659`);
exact-profile diffs 0/6 pass, runtime-profile diffs 0/6 pass, semantic
matches 0/6, port screenshots 0 vs original 66; original screens absent
from port replays: `bar_round, cutscene, load, menu, pause, result, search,
settings`; port-only `gameplay`.

Original live-capture evidence cited from committed
`analysis/parity/p89_live_original_capture_a34.json` (not re-executed in
P06-B; exe sha verified on disk as above): ok=true, 23/23 checks, fresh
shipping-build D3D11 WARP 960x540 run with 13 screenshots; semantic
comparison vs committed p49.boot_title is equal for input sequence (11
inputs), screenshot state sequence (13), screenshot tag sequence, step op
sequence (51); all PNG sha256 differ (animation/video phase dependent).
That confirms the original capture transcription is sound, but it does not
provide a per-tick/per-screen original state trace to compare the p20 host
trace against.

## Changes

Branch `agent-1/help-par06` (from `origin/main` `eb38eb2d`), new files only
(no candidate source/tool edits, no original game binaries/media, no
secrets):

- `reports/helpers/par06-agent-1.md` — this report.
- `tools/parity_audit/par06_agent1_state_compare.py` — reproducible P06-B
  state-sequence/original-golden comparison script (11,861 B, sha256
  `ff9e6feac3b360c6e99431bb81f5357e3fd4078ef523d0ae7afe5f2baf6220ed`).
- `reports/evidence/par06/agent1/` — 15 derived evidence files (203,335 B
  total, hashes in `MANIFEST.sha256`):
  `state_sequence_compare.json`,
  `host_integration_agent9.json`, `linkage_independent_clangcl.json`,
  `acceptance_agent35.json`, `acceptance_agent31_check.json`,
  `acceptance_agent31_run.json`, `scoring_flow_agent47_default.json`,
  `scoring_flow_agent47_be9a.json`, `p14_gate_report.json`,
  `p89_port_vs_original_fresh.json`, `proposed_p20_trace_golden.json`,
  `golden_diff_summary.json`, `ctest_summary.txt`, `summary.json`,
  `MANIFEST.sha256`.

## Verification

Environment: `clang version 20.1.8` (`Target: x86_64-pc-windows-msvc`),
`cmake version 3.31.6`, `ninja 1.13.2`, `Python 3.12.10`. Candidate
worktree `C:/dgps4-a1/work/par06b_a1/tree` @
`a520f1f10b4615923f5560f90e2937974afea171`; origin tips verified
`a520f1f1` (p95) and `d8d0a25f` (p93).

```powershell
# fresh worktree + fresh Release build (658/658 targets, BUILD_RC=0)
cmake -S C:\dgps4-a1\work\par06b_a1\tree -B C:\dgps4-a1\work\par06b_a1\build -G Ninja `
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER="C:/Program Files/LLVM/bin/clang++.exe" -DDG_BUILD_TESTS=ON
cmake --build C:\dgps4-a1\work\par06b_a1\build -j 4

# fresh playthrough x2 (deterministic outputs)
build\bin\dg_playthrough.exe --repo-root work\par06b_a1\tree --out work\par06b_a1\run1 --trace work\par06b_a1\run1\trace.jsonl --summary work\par06b_a1\run1\summary.json
build\bin\dg_playthrough.exe --repo-root work\par06b_a1\tree --out work\par06b_a1\run2 --trace work\par06b_a1\run2\trace.jsonl --summary work\par06b_a1\run2\summary.json
# both: ok=1 records=733 body_records=731 final_tick=2674 final_screen=load sha256=47417b66...

# full host tests
ctest --test-dir work\par06b_a1\build -j 4 --output-on-failure   # 198/198 passed, 41.60 s
python -m unittest discover -s work\par06b_a1\tree\tests\parity -p "test_p20*.py"  # 134 tests OK (skipped=2)

# trace tool: validate/determinism/check-golden/golden + proposed check
python tree\tools\parity\p20_trace_tool.py validate --trace run1\trace.jsonl             # PASS
python tree\tools\parity\p20_trace_tool.py determinism --trace run1\trace.jsonl --trace run2\trace.jsonl  # PASS
python tree\tools\parity\p20_trace_tool.py check-golden --trace run1\trace.jsonl --golden tree\analysis\parity\p20_trace_golden.json  # rc=1, 6 mismatches
python tree\tools\parity\p20_trace_tool.py golden --trace run1\trace.jsonl --label p20.full_playthrough --out-golden evidence\proposed_p20_trace_golden.json  # 2595 B sha 75341afa...
python tree\tools\parity\p20_trace_tool.py check-golden --trace run1\trace.jsonl --golden evidence\proposed_p20_trace_golden.json  # PASS

# p14 parity tooling
python tools\parity\run_parity.py validate --trace run1\trace.jsonl   # VALID
python tools\parity\run_parity.py validate-manifest --manifest tools\parity\goldens\manifest.json  # VALID entries=9 gate=6 records=446
python tools\parity\run_parity.py gate --repo-root . --host-binary build\bin\dg_runtime.exe --require-original --host-smoke --report evidence\p14_gate_report.json  # PARITY GATE PASS 6/6 synthetic, 3 original loaded-only
python tools\parity\run_parity.py diff --golden analysis\parity\p20_full_playthrough.trace.jsonl --actual run1\trace.jsonl --profile exact --json-out evidence\diff_committed_vs_fresh.json  # rc=1, 514 mismatches

# p20 acceptance / audits / host integration
python tools\parity\p20_agent31_acceptance.py check --trace run1\trace.jsonl --json      # PASS 9/9
python tools\parity\p20_agent31_acceptance.py run --runner-cmd "build/bin/dg_playthrough.exe --repo-root {repo} --out {out} --trace {out}/trace.jsonl --summary {out}/summary.json" --runs 2 --json  # PASS 3/3 identical=true
python tools\parity\p20_agent31_acceptance.py check-golden --trace run1\trace.jsonl --golden analysis\parity\p20_trace_golden.json --json  # rc=1 schema dg-p20-trace-golden-v1 vs expected dg-p20-acceptance-golden-v1
python tools\parity\p20_agent9_host_integration_check.py --repo . --playthrough-exe build\bin\dg_playthrough.exe --boot-harness-exe build\bin\dg_boot_harness_cli.exe --work-dir C:\dgps4-a1\work\par06b_a1\a9work --build-dir build --out evidence\agent9_host_integration.json  # 9/10 PASS, linkage FAIL (.a checker vs .lib build)
python tools\qa\p20_agent35_acceptance_audit.py --repo-root . --trace run1\trace.jsonl --out evidence\agent35_acceptance_audit.json  # verdict FAIL, 17/18, failed deliverables.reference_trace_and_golden, gaps=8
python tools\parity\p20_agent47_scoring_flow_audit.py --trace run1\trace.jsonl --json-out evidence\agent47_default.json  # 77/79 (session.entries 559 vs 560; trace hash 9b591e95... vs be9a6e1a...)
python tools\parity\p20_agent47_scoring_flow_audit.py --trace run1\trace.jsonl --session-trace-hash be9a6e1aeb039f74 --json-out evidence\agent47_be9a.json  # 78/79 (session.entries 559 vs 560)

# p89 fresh original-vs-port re-check
python tools\parity_audit\p89_port_compare.py --repo-root . --host-binary build\bin\dg_runtime.exe --manifest tools\parity\goldens\manifest.json --replays-dir C:\dgps4-a1\work\par06b_a1\p89work\replays --traces-dir C:\dgps4-a1\work\par06b_a1\p89work\traces --out evidence\p89_port_vs_original_fresh.json --generate-replays  # ORIGINAL_PARITY_GAP 0/6 exact, 0/6 runtime, 0/6 semantic

# state-sequence compare vs originals + live capture evidence
python tools\parity_audit\par06_agent1_state_compare.py --port run1\trace.jsonl --goldens-dir tree\tools\parity\goldens\originals --manifest tree\tools\parity\goldens\manifest.json --live-original tree\analysis\parity\p89_live_original_capture_a34.json --out evidence\state_sequence_compare.json
```

Result summary: ctest 198/198 PASS; p20 unittest 134 OK; fresh trace valid
and deterministic; agent31 check 9/9 PASS and run 3/3 PASS; p20 trace-tool
validate/determinism PASS; proposed golden validates PASS; p14 gate PASS
(6/6 synthetic, 3 originals loaded-only); agent9 9/10 (linkage toolchain
false-negative, independently verified PASS); agent35 FAIL only
`deliverables.reference_trace_and_golden`; agent47 77/79 and 78/79 (stale
559 pin); check-golden committed FAIL 6 mismatches; p89 fresh
`ORIGINAL_PARITY_GAP` (0/6 exact/runtime/semantic, 0 vs 66 screenshots);
state-sequence compare: all three original goldens unequal (LCS runs 8/5/4;
missing `cutscene`, extra port screens, 0 input-key overlap, 0 port
screenshots vs 32/13/21).

## Handoff / Next steps

1. **Owner agent-11: consolidate par06.** P06-A is delivered by agent-12
   (`reports/helpers/par06-agent-12.md` @ `e64b09ff`); P06-B is this report;
   P06-C/D/E remain for other helpers. Report P06-B verdict truthfully as
   **MISMATCH (stale committed p20 golden/docs/audit pins) + host
   functional acceptance PASS + original parity BLOCKED/ORIGINAL_PARITY_GAP**.
2. **Fix stale p20 reference on the candidate (p20/p95 owner):**
   - Regenerate `analysis/parity/p20_full_playthrough.trace.jsonl`
     (`47417b66...`, 733 rec, 99,258 B) and
     `analysis/parity/p20_trace_golden.json` from the current candidate;
     the proposed golden from both agent-12 and this fresh run is 2,595 B,
     sha256 `75341afa11140aff0dffc0bc440c5b224604e93a5a7f62e469166dcc226d1574`,
     and validates PASS against the fresh trace.
   - Fix `src/playthrough/playthrough.cpp:1449`: replace the hard-coded
     `"559-entry"` header literal with the actual `round.trace.size()`
     (560) or correct the literal; keep header `evidence` consistent with
     `summary.counters`.
   - Refresh `docs/parity_playthrough.md` and `reports/tasks/p20.md` counts/
     hashes/line references (732/99,102/`8b579471`/5,752/`7a3a1ba2`/559/
     `f142f4` -> 733/99,258/`47417b66`/4,623/`7d65aa32`/560/`be9a6e1a`).
   - Update `tools/parity/p20_agent47_scoring_flow_audit.py` constants/
     expected baseline (`559` -> `560`, `9b591e95...` -> `be9a6e1aeb039f74`
     for the merged p87 baseline, keeping seeded variant `9e84f08d...` as
     appropriate), update agent-21 reference-flow oracle pins/evidence, and
     refresh agent-9/agent-35 archived audit evidence.
   - Reconcile `p20_agent31_acceptance.py check-golden` with the
     trace-golden schema (or point it at the acceptance-golden format) so it
     is not a false FAIL by format mismatch.
3. **Fix agent-9 linkage checker portability (p20 owner):** accept
   `libdg_*.lib`/`dg_*.lib` in `check_linkage` (normalise `.lib` to `.a` or
   match without extension) so clang-cl/MSVC-ABI builds are not falsely
   failed; alternatively document that `--build-dir` must be a MinGW build.
   This build's actual link line is verified complete
   (`linkage_independent_clangcl.json`), so no code fix is required for the
   binary itself.
4. **Close the real original-parity gap (not packaging/formatting):**
   - The p20 host trace is a staged host composition (6 hand-authored
     state transitions, no EventScript VM link, no post-title input records)
     and cannot be called original-equivalent. Link the recovered
     EventScript VM (`eventscript_vm_not_linked`, high gap) and drive stages
     from recovered logic rather than independent scripted scenarios.
   - Add a port emitter/adapter that maps recovered runtime state/events/
     screenshots to the original capture-trace semantics and covers the
     missing original screens (`cutscene` etc.), or obtain a per-tick
     original runtime capture; until then p89 stays
     `ORIGINAL_PARITY_GAP` (fresh run 0/6 exact/runtime/semantic, 0 vs 66
     screenshots) and original goldens stay `gate=false` reference-only.
   - Normalize/input-map original keys (`ENTER/W/ESC/SPACE/E`) vs port keys
     (`Enter/Down/Escape/Left/R/Backspace`) before claiming input parity.
5. **Do not sign off parity from the p14 gate PASS:** its 6 gate entries are
   synthetic harness vectors; the 3 original entries are loaded-only
   (`gate=false`). Console/PS4 hardware evidence remains a separate pending
   gate.
