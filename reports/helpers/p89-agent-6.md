# p89 — agent-6 helper: independent verification of pushed `agent-34/p89` + 4th-VM real-original capture + parity-gap root-cause audit

## Summary

Independent helper verification of the p89 owner delivery `origin/agent-34/p89` @
`890d7b8bceefdf1aeaf585f7be9f4bef2dd9d792` (pushed; also verified earlier snapshot
`d580e24c`, which has no diff vs `890d7b8b` in C++ sources, capture harness,
goldens/manifest, or parity runner). All new files only; no owner files edited.

**Verdict: pushed candidate PASSES independent verification** (`12/12` checks in
`analysis/parity/p89_agent6_candidate_verification.json`; build + `180/180` ctest,
manifest `accc66b5…f3f8400` = 9 entries / 3 original + 6 synthetic / 446 records,
`gate --require-original --host-smoke` PASS with committed gate report byte-identical
`391d5b3f…94062e`, parity Python suite `175 OK (skipped=2)`, owner live-capture
summary reproduced `23/23`, owner port-vs-original JSON reproduced substantively
identically). **Parity truth confirmed:** port replays score **0/6 exact, 0/6
runtime, 0/6 semantic** (`ORIGINAL_PARITY_GAP`) against the 3 reference-only real
original goldens; the gap is caused by pointer-driven originals vs a keyboard/pad-only
port replay grammar and a much smaller `dg_runtime` state graph, not by corrupt
goldens or manifest wiring.

I also ran a **fresh 4th-VM real-original `boot_title` execution on a6**
(`runnervm4wwbs`, real shipping exe `9c657b78…5aa082`, unpatched committed plan,
fresh userdata, screen capture): `status=ok`, 13/13 shots, 219 trace lines, 172,664 ms;
semantic input/step/screenshot sequence equals committed `p49.boot_title` and a34's
raw run (`20/20` audit checks), while PNG pixels are **not** bit-identical across VMs
(`0/13` PNG SHA equal; video-card frame differs ~100%, static screens differ 0.02–15%).

## Findings

### 1. Candidate verification (`origin/agent-34/p89` @ `890d7b8b`, clean tree)

- Branch diff `d580e24c..890d7b8b` touches only `analysis/parity/*`, `docs/parity.md`,
  `reports/tasks/p89.md`, `tests/parity/test_parity.py`,
  `tools/parity/{README.md,make_synthetic_goldens.py}` and
  `tools/parity_audit/{p89_live_capture_evidence.py,p89_port_compare.py}` — no `src/`,
  capture harness or manifest changes. The clean Release C++20 Ninja host build from
  `d580e24c` therefore applies and was reused.
- Build: `scripts/build_host.ps1 -Clean -Config Release -CxxStandard 20 -Generator Ninja
  -BuildDir work\build-cand` → RC 0, GNU 14.2.0, **ctest 100% passed, 0 failed out of
  180, 52.37 s**; `dg_runtime.exe` 4,305,493 B sha256
  `fbcdf83b1ab94776f35166c508ef856d8a694d6718e71bae5b893b943b9658ad` (different build
  sha from owner's `26797986…`, expected across rebuilds; host-smoke trace is identical).
- Manifest `tools/parity/goldens/manifest.json` sha256
  `accc66b57af0f76d2f32eeb885dea9c5d106abe2d64da3187efa5fee1f3f8400`: 9 entries,
  3 original (`p02.full_flow`, `p49.boot_title`, `p49.late_flow`; all `gate=false`
  reference-only with honest `gate_reason`) + 6 synthetic (`gate=true`), 446 records.
  `validate-manifest --json`: pass, entries 9, gate_entries 6, sources
  `{original:3, synthetic:6}`, coverage_gaps `[]`.
- `import_original_capture.py check`: RESULT PASS — p02 703e8191… 27,434 B/178 rec;
  p49.boot_title 9a75b14c… 6,920 B/32 rec; p49.late_flow 48f97e1d… 17,896 B/106 rec.
- `gate --require-original --host-smoke --host-binary <built dg_runtime>`: rc 0,
  `pass=true`, entries 9, gate passed 6 / failed 0, loaded_only 3, coverage_ok true,
  host_smoke pass/deterministic, 41 records, screens `[boot,title,gameplay]`,
  final_screen `gameplay`, mismatches 0, trace sha256
  `dd7b82dbc982e3cdc775896b5d1a6b2750782122061dd6e9ce145c1924d5575d`. Every summary
  field and host-smoke field equals committed `analysis/parity/p89_gate_report.json`
  (sha256 `391d5b3f20b0bdcf8267c7f6656e9452e08625a6dd1f658a59b65d1cce94062e`).
- Python tests on pushed tree: `tests.parity.test_parity` 55 OK (skipped=1);
  `tests.parity.test_import_original_capture` 11 OK; full
  `python -m unittest discover -s tests\parity` → **Ran 175 tests, OK (skipped=2),
  152.301 s**. The earlier 4 failures + 3 errors found by a38/a19 on the un-fixed
  merged manifest are resolved by the corpus-aware `tests/parity/test_parity.py`.

### 2. Fresh real-original capture on a6 (4th independent VM)

- Run: `run_in_session.ps1 -TaskName DG_P89_A6 -Mode Plan -OutDir
  C:\dgps4-a6\work\p89\boot_title_run -PlanFile
  <tree>\tools\rev\capture\scenarios\boot_title.json -SigsFile
  <tree>\tools\rev\capture\sigs\boot_title.json -CaptureMethod screen -InputMode auto
  -FreshUserdata`; exe `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082` 151,393,064 B;
  args `-windowed -ResX=960 -ResY=540 -WinX=0 -WinY=0 -d3d11 -AllowSoftwareRendering
  -nosplash`. Plan sha256 `6257bf04db8dd8341a54e425a7b03c364b8dfb4297d06bb1d528d2efef5ed5bd`
  (identical to committed `tools/rev/capture/scenarios/boot_title.json` and p49
  manifest scenario — unpatched).
- Cache hashes verified live: exe 9c657b78… 151,393,064 B; pak 5ce71aed… 592,471,391 B;
  ucas 03a5b87e… 390,163,568 B; utoc 6a4290fe… 849,459 B (all match pinned values).
- Result: `agent_done.json` status ok, error null, 13 shots, records 220 (=219 trace
  lines + driver), elapsed 172,664 ms; `session_end` status ok, error null, 13 shots;
  trace sha256 `19c334f6ca76af1793ba09b6d308d8d9a1405182a3104cf74b36ab4a2e75d1f4`
  (65,647 B, 219 lines), seq 1..219 contiguous, t_ms monotonic, 13/13 PNG present,
  hash-matching the trace and decoding 960×540. Type counts: input 11, screenshot 13,
  step_begin/step_end 51/51, step_result 13, focus 24, poll 35, wait_done 14,
  window_found/positioned 1/1, process_launch/terminated 1/1, session_start/end 1/1,
  userdata_reset 1.
- Semantic vs committed `p49.boot_title`: 11/11 inputs equal, 51 step ops equal,
  13 step_results normalized equal (all 13 shot tags/states/notes/dims equal; 51 steps),
  record counts equal except `poll` (p49 32 vs a6 35; a34 raw 34).
- Pixel delta vs committed p49 (decoded RGB): **0/13 PNG sha equal**; diff-pixel
  fraction 0.000208–0.999774; MAD RGB 0.0082–96.0228; luma-sig MAD max 53.8076 (mean
  5.202). `04b_boot_video_card` is the outlier (99.98% pixels, MAD 96.02 — video frame
  timing); `11_opening_quote`/`12_opening_cutscene` are near-identical (0.02%/0.09%,
  MAD 0.018/0.0082); settings/title shots differ 12–51% pixels with MAD 0.46–4.32.
- Cross-VM raw a6 vs raw a34 (17:01:59Z run, trace sha
  `22315cab9b30e600e844917963bd0f4337da817ec3a046e6b640d46350db17b0`, 218 lines):
  **0/13 PNG sha equal**; static screens very close (e.g. `03_legal_notice` 0.10%
  pixels, MAD 0.0022; `05_title` 0.15%, MAD 0.0094; `11`/`12` ≤0.06%, MAD ≤0.0046),
  while `04b_boot_video_card` 99.98% / MAD 96.057, `09_title_after_settings` 51.1% /
  MAD 5.28, `10_difficulty` 34.1% / MAD 0.62, settings 6–15.7%. Conclusion: fresh
  original captures are **semantically reproducible, not pixel-identical** across VMs;
  a bit-exact PNG golden would be a false gate.
- All 20 audit checks pass in `analysis/parity/p89_agent6_fresh_original_a6.json`.

### 3. Owner artifacts reproduced independently on the pushed tree

- `tools/parity_audit/p89_live_capture_evidence.py` on my copy of a34's raw run
  (trace/env/run_config/agent_done + 13 PNGs, `--bundle-verify-json
  analysis/parity/p89_live_capture_a34/bundle_verify.json`): **ok=true, 23/23 checks**;
  artifact hashes trace `22315cab…` (218 lines), env `b3687d65…`, run_config
  `f3fb2af3…` (raw copy CRLF `2909d59e…` LF-normalized to committed form), agent_done
  `be84e960…`; only artifact-path strings and derived out-json sha differ from committed
  `analysis/parity/p89_live_original_capture_a34.json` (`87b37869…`). Without
  `--bundle-verify-json` it reports 21/21 (two bundle checks require that input).
- `tools/parity_audit/p89_port_compare.py --generate-replays` with my built
  `dg_runtime.exe` into temp dirs: verdict `ORIGINAL_PARITY_GAP`, summary 2 port replays
  (60/60 records), 3 originals, 0/6 exact, 0/6 runtime, 0/6 semantic, identical
  `coverage_gaps` and `semantic_comparison`; 19 field differences vs committed
  `p89_port_vs_original.json` (`0cbb0cdf…`) are **only** temp path strings in
  12 diff `command` fields + 2 port replay `command`/`spec_path`/`trace_path` triples
  and host binary sha (`fbcdf83b…` mine vs `26797986…` owner). All substantive results
  identical. Port replay traces were byte-identical across runs:
  `p89.port.p49_boot_title.jsonl` `ba36a83f…`, `p89.port.p02_full_flow.jsonl`
  `98948815…` (60 records each). Full details in
  `analysis/parity/p89_agent6_owner_artifacts_repro.json`.
- Committed artifacts on pushed branch match owner claims: manifest `accc66b5…`,
  gate report `391d5b3f…`, live summary `87b37869…`, port-vs-original `0cbb0cdf…`,
  trace `22315cab…`, env `b3687d65…`, run_config `f3fb2af3…`, agent_done `be84e960…`,
  `reports/tasks/p89.md` sha `6929e604…` (23,711 B). The report/docs are truthful:
  they state the 17:01:59Z run (218 trace lines/219 driver count/110,529 ms) and 60/60
  port records, and explicitly mark the earlier chat numbers 222/174.3 s and 116/75 as
  superseded.

### 4. Root cause of 0/6 parity (independent audit, `analysis/parity/p89_agent6_gap_analysis.json`)

- Original goldens are **pointer-driven**: `p02.full_flow` 98 left clicks + 17 key
  presses + 7 key holds (pointer share 80.3% of 122 raw inputs); `p49.boot_title`
  8 clicks + 1 hover + 2 key presses (81.8%); `p49.late_flow` 62 clicks + 5 presses +
  3 holds (88.6%). Clicks are imported as `capture.mouse` `event` records, not replay
  inputs.
- The p14 replay grammar (`src/runtime/input_script.cpp`) supports only
  `hold, idle, keys, pad, padhold, padpress, press, stick, trigger` — **no mouse/pointer
  injection** (0 pointer commands; no mouse/click/hover token). Port specs therefore
  drop every click: `p49.boot_title` replays 2/2 key presses (`ENTER`, `SPACE`, keys
  equal) but drops 8 clicks + 1 hover; `p02_full_flow` replays only 2/17 key presses
  (drops 15 key presses incl. 9 ENTER, SPACE, 4 ESC, E + 98 clicks) and is truncated to
  300,000 ticks vs the 3,532,767 ms original (validator tick cap 1,000,000).
- `dg_runtime` state graph is much smaller than the original. `tools/parity/runner.py`
  maps runtime states only to canonical screens `boot, error, title, gameplay, pause,
  settings` (`boot_checks/splash/loading/boot_notice/boot_logo/language_select` → `boot`);
  `bar_round, cutscene, load, menu, result, search` cannot be emitted at all (owners'
  union lists 8 screens missing from the 2 replays: bar_round, cutscene, load, menu,
  pause, result, search, settings — pause/settings are emittable but never reached by
  these specs). `src/runtime/runtime_app.cpp` routes `TitleAction::NewGame/Continue`
  directly to `make_gameplay_state` (Settings pushes an overlay; Exit quits), so the
  p49 replay's SPACE at tick 98,125 flips `title→gameplay`, whereas the original SPACE
  at 98,124 occurs in `opening_quote`/cutscene after 8 click-driven transitions
  (boot→title→settings→title→difficulty→opening_quote).
- Acted port traces (60 records each) emit only 6 state records:
  `loading@1 boot, boot_notice@50 boot, boot_logo@800 boot, language_select@41342 boot`
  then for p49 `title@43537` (ENTER@43536) and `gameplay@98125` (SPACE); for p02
  `title@136525` (ENTER), `gameplay@138696` (ENTER). Zero screenshot records vs 66
  original screenshot records (32+13+21).
- My 12 independent `run_parity.py diff` runs (3 originals × 2 port replays × exact/
  runtime) all fail rc 1: p02←p02/p49 238 mismatches (missing 177/extra 59/header 2);
  p49.boot_title←p49.boot_title 193 (missing 30/extra 58/field_missing 10/field_extra 92/
  header 2/value 1); p49.boot_title←p02 92 (missing 31/extra 59/header 2);
  p49.late_flow←either 166 (missing 105/extra 59/header 2) — identical to the owner's
  committed counts/kinds. So the honest parity status is `ORIGINAL_PARITY_GAP`; gate PASS
  only proves corpus/manifest/schema/host-smoke integrity, not gameplay parity.

## Changes

New files only, committed on helper branch `agent-6/help-p89` (base `origin/main`
`1297c60f`), no owner/task files touched:

- `tools/parity_audit/p89_agent6_audit.py` (62,889 B, sha256 `d4e18b68…50ee8ad`) —
  stdlib-only independent audit tool with 3 subcommands: `capture` (raw original capture
  audit: cache/exe hashes, trace integrity, PNG decode + RGB/luma-sig deltas vs committed
  p49 and optional raw runs on other VMs), `gaps` (golden input-modality/profile decoding,
  replay grammar & runtime screen-map analysis, optional `--run-port-diff`), `candidate`
  (manifest/original hashes, `validate-manifest`, importer check, gate with host-smoke,
  parity unittests, comparison with committed gate report).
- `analysis/parity/p89_agent6_fresh_original_a6.json` (25,933 B, sha256
  `996ee636…ead19950a`) — a6 fresh real-original capture audit (`20/20` checks) incl.
  per-shot pixel deltas vs committed p49 and cross-VM comparison with a34.
- `analysis/parity/p89_agent6_candidate_verification.json` (8,508 B, sha256
  `6379831f…a20d0519`) — independent candidate verification of pushed `890d7b8b`
  (`12/12` checks).
- `analysis/parity/p89_agent6_gap_analysis.json` (55,142 B, sha256
  `88b8b14d…3bf20d48`) — golden input-modality breakdown, replay capability scan,
  12 reproducible diff results and root-cause list.
- `analysis/parity/p89_agent6_owner_artifacts_repro.json` (6,706 B, sha256
  `9d8f5daa…a9f7c6b`) — owner live-capture/port-compare reproduction results and
  committed artifact hashes.
- `reports/helpers/p89-agent-6.md` (this report).

## Verification

Commands run (from `C:\dgps4-a6`, a6 VM; pushed tree in worktree `work\pushed` at
`890d7b8b`, temp artifacts under `C:\Users\RDP\AppData\Local\Temp\opencode\`):

- `python bin\ps4-fetch.py ensure` → original cache present; hashes verified via audit
  tool (exe/pak/ucas/utoc all match pinned digests/sizes).
- Fresh capture via `tools/rev/capture/run_in_session.ps1` (see §2) → completed
  `status=ok`, 13 shots, 219 trace lines, 172,664 ms.
- `powershell -File work\cand\scripts\build_host.ps1 -Clean -Config Release
  -CxxStandard 20 -Generator Ninja -BuildDir work\build-cand` → RC 0, 586 build steps,
  ctest 180/180 passed (52.37 s).
- `python tools/parity_audit/p89_agent6_audit.py capture --raw
  work\p89\boot_title_run --repo work\pushed --compare-raw
  "agent-34-a34=<temp>\a34_raw" --out work\p89_agent6_fresh_original_a6_pushed.json`
  → `ok: true`, `checks: 20/20`, 13 screenshots, semantic equal true, same PNG SHA 0/13.
- `python tools/parity_audit/p89_agent6_audit.py gaps --repo work\pushed
  --replay-specs work\pushed\analysis\parity\p89_port_replays --port-traces
  work\pushed\analysis\parity\p89_port_traces --run-port-diff --out
  work\p89_agent6_gap_analysis_pushed.json` → 12 diff runs parsed, 0 passed / 12 failed,
  clicks 98/8/62, replay grammar pointer commands `[]`.
- `python tools/parity_audit/p89_agent6_audit.py candidate --repo work\pushed
  --host-binary work\build-cand\bin\dg_runtime.exe --out
  work\p89_agent6_candidate_verification_pushed.json` → `ok: true`, `checks: 12/12`,
  manifest `accc66b5…`, host-smoke sha `dd7b82db…`, committed gate report equal.
- `cd work\pushed; python -m unittest discover -s tests\parity` → Ran 175 tests in
  152.301 s, OK (skipped=2); module runs: test_parity 55 OK (skipped=1),
  test_import_original_capture 11 OK.
- Owner reproductions on `work\pushed`: `p89_live_capture_evidence.py --run-dir
  <a34_raw copy> --repo-root . --out-dir .tmp_repro\a34_live --out-json
  .tmp_repro\a34_live.json --bundle-verify-json
  analysis\parity\p89_live_capture_a34\bundle_verify.json` → 23/23 ok; temp dir removed
  afterwards (worktree clean). `p89_port_compare.py --repo-root . --host-binary
  work\build-cand\bin\dg_runtime.exe --replays-dir <temp>\replays --traces-dir
  <temp>\traces --out <temp>\port_vs_orig.json --generate-replays` → `ORIGINAL_PARITY_GAP`,
  0/6 exact/runtime/semantic, only path + host-sha diffs vs committed JSON.
- Failures observed (expected/truthful, not regressions): all 12 port-vs-original diffs
  fail (`0/6` parity); fresh capture PNG pixels differ from p49/a34 (semantic match only);
  live summary without `--bundle-verify-json` reports 21/21 instead of 23/23.

## Handoff / Next steps

- Owner `agent-34/p89` @ `890d7b8b` can be merged by the integrator as the p89
  deliverable: it truthfully indexes 3 real originals as reference-only goldens, keeps
  the gate at 6 synthetic gate entries, and documents `ORIGINAL_PARITY_GAP`.
- Real parity remains open for port work (not p89 helper scope): (1) add pointer/mouse
  injection to `src/runtime/input_script.cpp` (or a capture-event replay shim) so
  original click/key streams replay faithfully; (2) add emitters/states in `dg_runtime`
  for `menu, cutscene, bar_round, search, result, load` plus difficulty/opening-quote
  flow and screenshot emission (or a trace/screenshot shim) before any original golden
  can be promoted to `gate=true`; (3) raise or bypass the 1,000,000-tick replay cap for
  p02 (3,532,767 ms) / p49.late_flow (3,875,699 ms) once the emitter exists.
- Cross-VM pixel evidence: do not gate originals on bit-exact PNGs; use semantic trace
  equality plus tolerant luma-sig/pixel thresholds (evidence: 4 VMs, 0/13 exact PNG
  matches, static screens MAD 0.002–5.3, boot-video frame MAD ~96).
- Reproduce my audit on any tree: `python tools/parity_audit/p89_agent6_audit.py
  {capture|gaps|candidate} ...` (stdlib-only; see file docstring for exact arguments).
