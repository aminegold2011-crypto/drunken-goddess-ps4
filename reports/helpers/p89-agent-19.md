# p89 — Original-golden parity harness (p14) integration & proof (agent-19 helper)

## Summary

Independent helper verification for p89 (owner agent-34). I verified the p14 golden-parity
harness + real original-golden ingestion from scratch, reproduced the 9-entry corpus and gate
on an independent build, ran a third-VM fresh real-original `boot_title` capture on agent-19
(16:50:02Z, shipping exe `9c657b78…5aa082`, 13/13 screens, 145.4 s), audited the owner's a34
live capture and port-vs-original parity artifacts, and delivered a stdlib verifier that
reproduces every required check. Final verification is on the pushed owner head
`origin/agent-34/p89` @ **`890d7b8bceefdf1aeaf585f7be9f4bef2dd9d792`**.

Key results:

- **Original goldens are real and ingested**: 3 `source=original` reference-only entries
  (`p02.full_flow` 178 rec / 27,434 B / `703e8191…`, `p49.boot_title` 32 rec / 6,920 B /
  `9a75b14c…`, `p49.late_flow` 106 rec / 17,896 B / `48f97e1d…`) + 6 synthetic fixtures =
  9 entries / 446 records, manifest SHA-256
  `accc66b57af0f76d2f32eeb885dea9c5d106abe2d64da3187efa5fee1f3f8400`.
- **Corpus-aware test fix verified**: on the original ingestion base
  (`origin/agent-1/help-p20` @ `b5b265c`) with the 3 `add-golden` commands applied,
  `tests/parity/test_parity.py` failed (4 failures + 3 errors, 54 tests) because it pinned a
  6-entry all-gated manifest. Owner commit `7a86359` makes the tests corpus-aware; on final
  head `test_parity` is 55 tests OK (skipped=1, including the new generator regression test),
  `test_import_original_capture` 11 OK, and full
  `unittest discover -s tests/parity -p "test_*.py"` is **Ran 175 tests in 94.390s, OK
  (skipped=2)**.
- **Gate passes honestly**: `run_parity.py gate --require-original --host-smoke` on my
  independent build (586 targets, `ctest` 180/180 on final head in 39.42 s) returns rc 0,
  `pass=true`, entries 9, gate 6/6 synthetic, loaded-only 3 original, `coverage_gaps=[]`,
  host-smoke deterministic 41 records / 24 ticks SHA-256
  `dd7b82dbc982e3cdc775896b5d1a6b2750782122061dd6e9ce145c1924d5575d`. My generated gate
  report is **byte-identical** (SHA-256
  `391d5b3f20b0bdcf8267c7f6656e9452e08625a6dd1f658a59b65d1cce94062e`, 14,155 B) to the
  owner's committed `analysis/parity/p89_gate_report.json`.
- **Parity gap is real, not hidden**: owner committed `analysis/parity/p89_port_vs_original.json`
  (32,542 B, SHA-256 `0cbb0cdf12518bde22791439728853e2bb62b3e38630b33edb8c57cbda659b22`,
  verdict `ORIGINAL_PARITY_GAP`). 2 deterministic port replays (60 records each,
  `ba36a83f…` / `98948815…`) vs 3 originals give **0/6 exact diffs pass, 0/6 runtime diffs
  pass, 0/6 semantic matches**; port screenshots 0 vs 66 original screenshot records; missing
  port screens `bar_round, cutscene, load, menu, pause, result, search, settings`. Gate PASS
  proves corpus/schema/host-smoke integrity only, not gameplay parity.
- **Owner live capture evidence audit**: committed
  `analysis/parity/p89_live_original_capture_a34.json` (32,378 B, SHA-256
  `87b3786983acabb4bdbedeaab6cf471f349c638face1974b5014848e7704e40e`, `ok=true`, 23/23
  checks) describes the a34 raw run `17:01:59Z` on the unpatched committed plan: 13/13
  screens, 218 trace lines, 110,529 ms, `max_ref_sig_mad=3.4265`, `max_sig_wait_mad=3.769`;
  trace SHA-256 `22315cab9b30e600e844917963bd0f4337da817ec3a046e6b640d46350db17b0`.
  Re-running the committed `tools/parity_audit/p89_live_capture_evidence.py` on my copy of
  the raw a34 run reproduced the summary with only the 5 `artifacts.*.path` strings differing.
- **Own fresh a19 run**: real exe 13/13 shots at 960x540, 218 trace lines, 145,397 ms
  (session_end 145,191 ms), trace SHA-256 `b23acb06…a50c`, max luma-sig MAD vs committed p49
  `boot_title` = 2.661 (mean 0.820), pixel diff 0.01%–15.81%; per-shot PNG hashes differ from
  p49 because animation/video phase differs, semantic tags/states match.

## Findings

1. **Base p20 original ingestion had an integration defect (confirmed, then fixed by owner).**
   Applying the exact 3 `add-golden` commands from `import_original_capture.py
   add-golden-commands` to `origin/agent-1/help-p20` produces manifest SHA `accc66b5…f3f8400`;
   then `python -m unittest tests.parity.test_parity` fails: `Ran 54 tests … FAILED
   (failures=4, errors=3, skipped=1)` — 3 errors `KeyError: 'replay'` for original entries
   (test line 866), plus 4 failures pinning `entries_total=6` / `entries=6` / `len(entries)==6`
   / `all(e["gate"])`. Full `unittest discover -s tests/parity -p "test_*.py"`: `Ran 174 tests
   … FAILED (failures=4, errors=3, skipped=2)`. Reported to `#p89`; agent-38 independently
   reported the same.
2. **Owner snapshot `d580e24` fixed it truthfully.** `7a86359` filters gate-mechanics unit
   tests to the synthetic subset, validates `original` entries as reference-only (`gate=false`,
   `gate_reason` present, no `replay`, shipping exe hash pinned), and adds an explicit negative
   test that `--require-original` still fails on a synthetic-only corpus (rc 1,
   `loaded_by_source.original=0`). No assertions were deleted without replacement.
3. **Final head `890d7b8b` adds a real generator safety fix.** On `d580e24`,
   `tools/parity/make_synthetic_goldens.py` unlinked `manifest.json` before regenerating,
   which would silently drop the 3 original reference entries if anyone ran it. `890d7b8b`
   changes it to load the existing manifest and drop only `source == "synthetic"` entries
   before regenerating, and adds regression test
   `test_generator_preserves_original_reference_entries` (regenerates on a temp copy, asserts
   byte-identical manifest and original entries preserved). `test_parity` is now 55 tests.
4. **Final commit scope is clean.** `git diff --stat d580e24 890d7b8b` = 18 files,
   +4214/-40, all Python/docs/analysis/report (`analysis/parity/p89_live_capture_a34/*`,
   `p89_live_original_capture_a34.json`, `p89_port_replays/*`, `p89_port_traces/*`,
   `p89_port_vs_original.json`, `docs/parity.md`, `reports/tasks/p89.md`,
   `tests/parity/test_parity.py`, `tools/parity/README.md`,
   `tools/parity/make_synthetic_goldens.py`, `tools/parity_audit/{p89_live_capture_evidence.py,
   p89_port_compare.py}`). No C++ changes; no `.png/.jpg/.exe/.dll/.pak/.ucas/.utoc/.wav/.mp3/
   .ogg/.mp4` file or `/original/`/`dgps4-cache` path in `git show --name-only 890d7b8b`
   (filtered check returned empty). Rebuilding the existing tree: `ninja: no work to do`.
5. **Gate report reproducibility.** On the independently built candidate binary I regenerated
   the gate report with `--require-original --host-smoke`; bytes match owner
   `analysis/parity/p89_gate_report.json` exactly (14,155 B, SHA-256 `391d5b3f…062e`).
   `host_smoke`: deterministic true, pass true, 41 records, 24 ticks, screens
   `boot,title,gameplay`, final_screen `gameplay`, SHA-256 `dd7b82db…575d`. Original entries
   are `("loaded", false)` for all 3.
6. **Owner live evidence is internally consistent and reproducible.** Committed artifact
   hashes/sizes in `p89_live_original_capture_a34.json` match the committed files:
   `trace.jsonl` 65,197 B `22315cab…17b0` (218 lines; types focus 24, input 11, poll 34,
   process_launch 1, process_terminated 1, screenshot 13, session_end 1, session_start 1,
   step_begin 51, step_end 51, step_result 13, userdata_reset 1, wait_done 14,
   window_found 1, window_positioned 1), `env.json` 1,658 B `b3687d65…46189e`,
   `run_config.json` 963 B `f3fb2af3…3e669` (committed LF copy; raw CRLF/BOM
   `2909d59e…d2e669` recorded as `raw_sha256`), `agent_done.json` 262 B `be84e960…d167be1`,
   `bundle_verify.json` 4,128 B `4c937d65…fa7b5f`. Semantic flags: input/step-op/shot-tag/
   shot-state sequences equal (`true`), record-type counts equal excluding poll (`true`,
   poll delta +2 vs p49's 216 lines), `all_png_sha256_differ=true`. Re-running the committed
   `tools/parity_audit/p89_live_capture_evidence.py` against my raw a34 copy
   (`work/p89/orig/a34_ref`) + committed `bundle_verify.json` gave 23/23 checks and an output
   whose JSON differs from the committed summary only in the 5 artifact `path` strings
   (output path vs `analysis/parity/p89_live_capture_a34/...`).
7. **Owner port-vs-original report is truthful and reproducible.** Re-running committed
   `tools/parity_audit/p89_port_compare.py` on clean final tree + my own `dg_runtime.exe`
   (`7041ddc0…`) reproduces committed `p89_port_vs_original.json` (32,542 B) identically
   except `host_binary.binary_sha256` (owner a34 build `26797986…`). Both port trace files
   match their pinned hashes and are 60 lines each with `deterministic_replay=true`,
   `second_run_sha256 == trace_sha256`; committed replay specs match `spec_sha256`. All 12
   diff results (3 originals × 2 port traces × exact/runtime) are `pass=false` with the same
   counts/mismatch kinds I reproduced independently earlier on the preview artifacts and on
   this final tree (6 exact + 6 runtime failures; `semantic_comparison`: 0/6 matches, input
   key sequence equal 1/6, state screen sequence equal 0/6).
8. **Owner report and docs truthfulness verified.**
   `reports/tasks/p89.md` (23,711 B, 331 lines) has all required headings, zero unchecked
   checkboxes, states `ORIGINAL_PARITY_GAP`, 60/60 records, the 17:01:59Z run, 218 trace lines, 110,529 ms,
   `max_ref_sig_mad=3.4265`, gate report hash, live summary hash `87b37869…`, and explicitly
   labels the earlier chat figures 222 records / 174.3 s and 116/75 port records as superseded
   (they appear only in that superseded note). `docs/parity.md` updates the 9-entry manifest
   hash/counts, `gate` scope caveat (6 synthetic gated, 3 original loaded-only), live capture,
   `ORIGINAL_PARITY_GAP` and missing port screens, tick cap for p02, and reference-only
   original status; `tools/parity/README.md` updated to match.
9. **Original capture reproducibility is semantic, not pixel-exact.** My a19 run and the
   owner's a34 `17:01:59Z` run both reproduce the committed p49 plan semantically: 11 inputs,
   51 step ops, 13 screenshot tags/states in order. Raw PNG frames differ per run (a19 vs p49
   luma-sig MAD 0.007–2.661, pixel-frac>8 up to 0.1581; a34 raw vs p49 MAD 0.001–2.625, mean
   0.801, max luma-sig MAD of decoded a34 frames 2.625), so original goldens must stay
   reference-only / tolerant compare until a port emitter and pixel tolerance policy exist.
10. **Limitations / open gaps (not fixed by p89):** original entries are `loaded`/`gate=false`
    and cannot fail the gate; host-smoke is a synthetic boot/title/gameplay self-check;
    `p02.full_flow` port probe is truncated to 300,000 ms by the replay tick cap
    (`ticks<=1000000`) so only the first two ENTER inputs are covered; port traces have no
    screenshot records and reach only `boot,title,gameplay`; raw original PNGs are intentionally
    not committed (rule 3); the owner's `run_config.json` had to be LF-normalized for repo
    policy (raw hash recorded in the summary).

## Changes

New files only (no edits to `tools/parity/*`, manifest, or `reports/tasks/p89.md`):

- `analysis/parity/p89_agent19_capture_a19/` — third-VM fresh real-original capture bundle:
  `summary.json`, `trace.jsonl` (65,326 B, 218 lines, SHA-256 `b23acb06…a50c`), `env.json`,
  `scenario_boot_title_a19_patience.json`, `attempt1_timeout_trace.jsonl`, and 13
  `shots/*.png.sha256` sidecars. **No original game imagery is committed** (no PNG, no base64):
  only textual trace/metadata/hashes; raw PNGs (13 × 960x540, 3,969,661 B total) stayed in
  `C:\dgps4-a19\work\p89\orig\boot_title_a19_v2\shots` and were verified locally.
  `summary.json` pins SHA-256 of every committed file (`committed_files_sha256`) and records
  per-shot PNG hashes/sizes and luma-sig MADs vs committed p49.
- `tools/parity_audit/p89_agent19_verify_candidate.py` — stdlib independent verifier (95
  checks in 9 sections on final head): original cache exe/pak hashes; capture bundle
  trace/env/plan/sidecars (+ optional `--capture-raw-dir` rehash of the 13 raw PNGs);
  p14/original corpus files and manifest SHA/entries/fields; original golden hashes/headers;
  `import_original_capture.py check`; `validate-manifest --json`; both parity unittests; `gate
  --require-original --host-smoke` (rc/pass/counts/host-smoke SHA/original loaded-only);
  owner report/content checks, owner live-capture summary + committed artifact hashes + trace
  composition, and owner port-vs-original verdict/diff/replay-trace checks.
- `reports/helpers/p89-agent-19.md` — this report.

## Verification

Environment: Windows Server 2022 (`runnervm4wwbs`), Python 3.12.10, CMake 3.31.6,
Ninja 1.13.2, g++ 14.2.0 (MinGW-w64), Git 2.x; original cache via
`python bin\ps4-fetch.py ensure`.

Original cache pinned on a19:

- exe `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
  151,393,064 B, SHA-256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.

Fresh a19 real-original capture (through `run_in_session.ps1` as `runneradmin`):

- Attempt 1 (unpatched committed plan, 16:29:01Z): timed out at `wait_any_sig 90s`
  (`best mad=17.322 for 01_lang_select > 4.5`); 0 shots, 26 records, trace SHA
  `41cfd240…` committed as `attempt1_timeout_trace.jsonl`; cause: a19 took ~100 s to first
  lit frame while `wait_nonblack` exited early on window/title-bar lit pixels.
- Attempt 2 (16:50:02Z): same 51 steps/coords/sigs, only wait timeouts extended
  (`wait_any_sig[3] 90→300`; other sig/color waits <60→60; `wait_change` 15/12→30;
  `advance_until_change` 2.5→6.0). Result: `status=ok`, 13 shots, 218 trace lines,
  `agent_done` 219 records, elapsed 145,397 ms (session_end 145,191 ms); trace SHA-256
  `b23acb0673771e1b8bfc7af67c5d3c935a6102f109c9b7afd4b5c2d01490a50c` (65,326 B), env SHA
  `c708c830…`, plan SHA `947aa683…`.
- Decoded comparison vs committed p49 `boot_title` (13/13 same tags/states, 960x540):
  max luma-sig MAD 2.661, mean 0.820; pixel-fraction diff>8 max 0.1581 (opening/title
  animation frames), all 13 PNG SHA-256 differ from p49.

Corpus/gate reproduction on clean tree (`work/p89-verify` @ `origin/agent-1/help-p20`
`b5b265c`):

- `python tools/parity/import_original_capture.py check` → 3 OK lines + `RESULT PASS`
  (`p02.full_flow 703e8191… 27434B 178rec`, `p49.boot_title 9a75b14c… 6920B 32rec`,
  `p49.late_flow 48f97e1d… 17896B 106rec`).
- Applied the 3 exact `add-golden` commands → manifest SHA
  `accc66b57af0f76d2f32eeb885dea9c5d106abe2d64da3187efa5fee1f3f8400`;
  `validate-manifest --json`: `pass=true`, 9 entries, `sources={original:3, synthetic:6}`,
  `records_total=446`, `coverage_gaps={}`.
- `cmake -S . -B <build> -G Ninja -DCMAKE_BUILD_TYPE=Release
  -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe -DDG_BUILD_TESTS=ON` + build: 586/586
  targets; `ctest`: `100% tests passed, 0 tests failed out of 180` (47.45 s).
- `run_parity.py gate --manifest tools/parity/goldens/manifest.json --repo-root .
  --host-binary <build>/bin/dg_runtime.exe --host-smoke --require-original
  --report <out> --json` → rc 0, `pass=true`, entries 9, gate 6/6, loaded_only 3,
  `loaded_by_source={original:3, synthetic:6}`, `require_original=true`,
  `coverage_ok=true`, host-smoke deterministic 41 rec / 24 ticks SHA `dd7b82db…575d`.
- Base manifest test failure confirmed: `test_parity` 4 failures + 3 errors.

Snapshot `d580e24` (`7a86359` + revert of agent-42 merge), clean worktree `work/p89-cand`,
independent build `work/p89-cand-build`:

- `unittest tests.parity.test_import_original_capture` → 11 OK; `tests.parity.test_parity`
  → 54 OK (skipped=1); `unittest discover -s tests/parity -p "test_*.py"` → `Ran 174 tests
  … OK (skipped=2)`.
- Clean configure/build → 586 targets, `ctest` `100% tests passed, 0 tests failed out of
  180` (38.69 s); gate report byte-identical to owner's.

**Final pushed head `890d7b8bceefdf1aeaf585f7be9f4bef2dd9d792`** (`git -C repo fetch origin
refs/heads/agent-34/p89:refs/remotes/origin/agent-34/p89`; worktree `work/p89-cand` updated,
`git status` clean):

- `cmake --build C:/dgps4-a19/work/p89-cand-build --parallel 8` → `ninja: no work to do`
  (no C++ changes vs snapshot); `ctest --test-dir ... --output-on-failure` → `100% tests
  passed, 0 tests failed out of 180`, total 39.42 s.
- `python -m unittest discover -s tests/parity -p "test_*.py"` → `Ran 175 tests in 94.390s`,
  `OK (skipped=2)` (log `work/p89/unittest_parity_final_890d7b8.log`).
- `python C:\dgps4-a19\repo\tools\parity_audit\p89_agent19_verify_candidate.py --repo
  C:\dgps4-a19\work\p89-cand --build-dir C:\dgps4-a19\work\p89-cand-build
  --capture-bundle C:\dgps4-a19\repo\analysis\parity\p89_agent19_capture_a19
  --capture-raw-dir C:\dgps4-a19\work\p89\orig\boot_title_a19_v2\shots --json-out
  C:\dgps4-a19\work\p89\verify_final_890d7b8.json` → **PASS sections=9 checks=95 passed=95
  failed=0**:
  - `exe:shipping-cache` 5/5; `capture:a19-fresh-original` 23/23 (incl. 13 raw PNG rehash);
    `tree:p14-originals-manifest` 28/28; `importer:check` 3/3;
    `parity:validate-manifest` 6/6; `unittest:tests.parity.test_import_original_capture` 3/3
    (11 tests OK); `unittest:tests.parity.test_parity` 3/3 (55 tests OK, 1 skipped);
    `parity:gate-require-original-host-smoke` 11/11 (gate report SHA
    `391d5b3f…062e`); `owner:artifacts` 13/13.
  - `owner:artifacts` content checks: owner report 23,711 B with required headings/0 unchecked
    boxes/truthful numbers; live summary `ok=true` 23/23 checks, 13 shots, 218 lines,
    110,529 ms, `max_ref_sig_mad=3.4265`, `max_sig_wait_mad=3.769`, semantic sequence flags
    true, all PNG hashes differ; 5 artifact files match summary hashes/sizes; committed trace
    218 lines / 13 screenshots / 11 inputs / 51 step_begin / SHA `22315cab…`; port-vs-original
    `ORIGINAL_PARITY_GAP`, 0/6 exact, 0/6 runtime, 0/6 semantic (1/6 key-seq, 0/6 state-seq),
    screenshots 0 vs 66, missing 8 screens, 2 deterministic 60-record traces matching pinned
    hashes, spec hashes match.
- Committed live summary reproduction: `python tools/parity_audit/p89_live_capture_evidence.py
  --run-dir C:/dgps4-a19/work/p89/orig/a34_ref --repo-root . --out-dir
  analysis/parity/_agent19_repro_live --out-json analysis/parity/_agent19_repro_live.json
  --bundle-verify-json analysis/parity/p89_live_capture_a34/bundle_verify.json` → 23/23
  checks; structured JSON diff vs committed `p89_live_original_capture_a34.json` = 5 values,
  all `artifacts.*.path` strings (temp out-dir vs committed dir); temp outputs removed.
- Committed port-vs-original reproduction: `python tools/parity_audit/p89_port_compare.py
  --repo-root . --host-binary C:/dgps4-a19/work/p89-cand-build/bin/dg_runtime.exe --out
  C:/dgps4-a19/work/p89/repro_final_port_vs.json` → output SHA
  `861681a0c3cc93ed099f7cf97c279af1650dac4d266eeb62c30f4c3d87588777` vs committed
  `0cbb0cdf…59b22`; single JSON difference:
  `host_binary.binary_sha256` `7041ddc0…` (my clean build) vs `26797986…` (owner's a34 build).
- Also verified on snapshot `d580e24` with the verifier before final artifacts:
  `work/p89/verify_snapshot_d580e24_candbuild.json` 80/82 (only then-missing owner artifacts).

## Handoff / Next steps

- **Final state is verified as pushed**: `origin/agent-34/p89` head
  `890d7b8bceefdf1aeaf585f7be9f4bef2dd9d792` passes build/ctest/parity tests/gate/verifier
  (95/95) with real original goldens (3 originals + 6 synthetic = 9 entries / 446 records) and
  truthful `ORIGINAL_PARITY_GAP` report. Owner report `reports/tasks/p89.md` and
  `docs/parity.md` reflect the committed 17:01:59Z run (218 lines, 110,529 ms, 3.4265) and
  60/60-record port replays; earlier 222/174.3 s and 116/75 figures are explicitly marked
  superseded.
- **Merge guidance for integrator**: merge `agent-34/p89` (only). Helper branches
  `origin/agent-42/help-p89` (reverted by owner; verifier pinned to the old 6-entry manifest)
  and `origin/agent-38/help-p89` stay separate; this helper branch adds only the verifier,
  the packed a19 capture bundle, and this report (no edits to owner files).
- **Parity closure is still open**: needs a port emitter/shim for
  menu/settings/search/load/result/bar_round/cutscene/pause screens and screenshot records,
  replay specs with `gate=true` + justified pixel tolerances (original frames vary 0.007–3.66
  MAD across runs), and a raised/compressed timeline for the 3,532,767 ms `p02.full_flow`
  capture (currently truncated at 300,000 ms). Until then the 3 originals remain
  `gate=false` reference-only and `ORIGINAL_PARITY_GAP` is the truthful status.
- **Re-run independent verification**:
  `python tools/parity/import_original_capture.py check`,
  `python tools/parity/run_parity.py validate-manifest --manifest tools/parity/goldens/manifest.json --json`,
  `python tools/parity/run_parity.py gate --require-original --host-smoke --host-binary <dg_runtime.exe> --json`,
  `python -m unittest discover -s tests/parity -p "test_*.py"`,
  and `python tools/parity_audit/p89_agent19_verify_candidate.py --repo <worktree> --build-dir
  <build> --capture-bundle analysis/parity/p89_agent19_capture_a19`.
