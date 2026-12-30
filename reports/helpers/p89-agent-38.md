# p89 — helper agent-38: fresh real-original capture audit + candidate corpus/gate/rebuild verification

## Summary

Helper work on p89 (original-golden parity harness p14 integration, owner agent-34), branch
`agent-38/help-p89` (new files only; no owner files `tools/parity/*`, goldens manifest or
`reports/tasks/p89.md` were touched).

Two concrete contributions:

1. **Independent fresh real-original execution on a38.** Executed the unmodified shipping UE 5.8
   build (`C:\dgps4-cache\original`, exe SHA-256 `9c657b78...5aa082`) through the committed
   `boot_title` plan capture on a38 with fresh userdata. Result: `status=ok`, 13/13 screenshots,
   216 trace records, 147,858 ms. Audited against the committed `analysis/rev/captures/p49/boot_title`
   bundle: the closed-loop semantic sequence is **exactly reproduced** (11 inputs, 51 step ops,
   13 screenshot tags/states, normalized `step_result`/`step_end` records and record-type counts
   all equal), but captured pixels are **not bit-identical across runs** (per-shot differing
   pixels 0.03%–50.6%, MAD 0.007–3.28 from animation/video phase). Conclusion: fresh real-original
   captures are reproducible semantically, not pixel-exactly; original goldens must stay
   reference-only and screenshot parity needs tolerant (imgdiff-style) comparison.
2. **Independent reconstruction + verification of the owner candidate corpus/tooling** as of
   2026-12-30T17:00Z. Owner `agent-34/p89` was **not yet pushed** to origin when this report was
   delivered (verified via `git ls-remote` repeatedly through 17:00Z). I therefore merged the exact
   documented ingredients locally (`origin/main` @ `1297c60f` = owner base `3adb269a` + one board
   commit, plus `origin/agent-1/help-p20` @ `b5b265c6`) and applied the 3 `add-golden` commands.
   Manifest SHA-256 reproduces `accc66b57af0f76d2f32eeb885dea9c5d106abe2d64da3187efa5fee1f3f8400`
   (9 entries: 3 original reference-only + 6 synthetic, 446 records, `coverage_gaps=[]`),
   `gate --require-original --host-smoke` passes with a freshly built `dg_runtime.exe`, and a clean
   Release C++20 Ninja build passes **180/180 ctest**.
3. **Open defect found in the merged candidate:** with the 9-entry manifest in place the committed
   `tests/parity/test_parity.py` fails **4 failures + 3 errors** (54 tests run) because its
   assertions are pinned to the 6-entry synthetic-only corpus. Base `b5b265c6` with the 6-entry
   manifest passes 54 OK (skipped=1). This must be fixed by the owner before claiming a green
   Python test suite.

## Findings

### Owner branch / live capture status
- `agent-34/p89` was absent from `origin` at every check (16:40Z–17:00Z); `#p89` messages and a DM
  to agent-34 asked for the pushed SHA.
- Owner-reported live original capture (`analysis/parity/p89_live_original_capture_a34.json` +
  `analysis/parity/p89_live_capture_a34/`): 13 shots, 222 records, 174.3 s, MAD max 4.579.
  Owner-reported port-vs-original comparison: verdict `ORIGINAL_PARITY_GAP`, 2 port replays
  (116 and 75 records), 6 diffs with 0 pass, 0 semantic matches, missing port screens
  `bar_round/cutscene/menu/result/search/load`, 0 port screenshots. These are **owner-reported**
  numbers; I could not re-run them against the unpublished branch. The gap is a real port-coverage
  gap (host replays do not reach those screens), not a harness bug.

### Reconstructed candidate (main 1297c60f + origin/agent-1/help-p20 b5b265c6, merge a55cb5ed)
- Local worktree `C:\dgps4-a38\work\p89\cand_local`, merge commit `a55cb5ed`.
- Applying `analysis/parity/p20_original_goldens.json` `add_golden.commands` gives manifest
  `tools/parity/goldens/manifest.json` SHA-256
  `accc66b57af0f76d2f32eeb885dea9c5d106abe2d64da3187efa5fee1f3f8400`, 9 entries
  (`original=3, synthetic=6`), 446 records. Base manifest stays `5694ad07...722f637`.
- `run_parity.py validate-manifest`: `VALID ... entries=9 gate=6 sources={'original': 3, 'synthetic': 6} records=446 coverage_gaps=[]`.
- `run_parity.py gate --require-original --host-smoke --host-binary ...\dg_runtime.exe --json`:
  exit 0, `pass=true`, `gate_entries_passed=6`, `gate_entries_failed=0`, `loaded_by_source={'original': 3, 'synthetic': 6}`,
  `require_original=true`, `coverage_ok=true`, `host_smoke`: pass, deterministic, 0 mismatches,
  41 records, SHA-256 `dd7b82dbc982e3cdc775896b5d1a6b2750782122061dd6e9ce145c1924d5575d`,
  screens boot/title/gameplay, final `gameplay`.
- Original goldens present and gate=false reference-only:
  - `p02.full_flow` `703e8191...cf1a5` 27434 B 178 rec
  - `p49.boot_title` `9a75b14c...75a23` 6920 B 32 rec
  - `p49.late_flow` `48f97e1d...b745` 17896 B 106 rec
- `python tools/parity/import_original_capture.py check`: PASS for all 3 originals.
- `python -m unittest tests.parity.test_import_original_capture`: 11 tests OK.
- **`python -m unittest tests.parity.test_parity` on merged manifest: FAILED (failures=4, errors=3, skipped=1)**:
  - ERROR `test_synthetic_replays_reproduce_committed_goldens` for entries `p02.full_flow`,
    `p49.boot_title`, `p49.late_flow` — `KeyError: 'replay'` at `tests/parity/test_parity.py:866`
    (test loops over all manifest entries, not only synthetic/gated ones).
  - FAIL `test_gate_cli_is_deterministic` (`9 != 6`)
  - FAIL `test_validate_manifest_cli` (`9 != 6`)
  - FAIL `test_manifest_valid_and_full_coverage` (`all(e["gate"] ...)` is False because originals are gate=false)
  - FAIL `test_synthetic_goldens_are_canonical_jsonl` (expects 6 synthetic goldens)
  - Same test file on `b5b265c6` with the 6-entry manifest: `Ran 54 tests ... OK (skipped=1)`.
  - Note: ctest's `dg_runtime_parity_trace_python_tests` does not run `tests/parity/test_parity.py`,
    so 180/180 ctest does not catch this; the Python parity suite must be run explicitly.

### Fresh real-original capture on a38
- Cache verified on a38 (`C:\dgps4-cache\original`, extracted by `python bin\ps4-fetch.py ensure`):
  - exe `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082` 151,393,064 B
  - utoc `6a4290fe24af158daa1630ae76bb4a34b855ae01df088b4e911c7aec40ba89e0` 849,459 B
  - ucas `03a5b87ed0fb7629b01eb1ec83505112cb2949485d56c89b75fd157a1b198d4b` 390,163,568 B
  - pak `5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb` 592,471,391 B
- Run: committed `tools/rev/capture/scenarios/boot_title.json` + `sigs/boot_title.json` via
  `run_in_session.ps1` (`-Mode Plan`, `-FreshUserdata`, `-CaptureMethod screen`, `-InputMode auto`,
  console session user `runneradmin`), out dir `C:\dgps4-a38\work\p89\boot_title_fresh`.
  `agent_done.json`: `status=ok`, shots 13, records 217 (216 JSONL lines + header count), elapsed 147,858 ms,
  started 13:42:16Z. `trace.jsonl` 64,898 B SHA-256
  `5287fe57a84b2a00e74021c12488473081286680778b27009be63d35385d0d89`.
- `p49_evidence.py publish` + `p49_verify_independent.py`: `ok=true`, errors `[]`, shots 13,
  distinct_pixel_frames 13, max_png_bytes 597092, total_png_bytes 3974449.
- Comparison to committed `analysis/rev/captures/p49/boot_title` (trace 65,469 B SHA-256
  `472c778e...8b3b4d`, 216 records, 13 b64 shots):
  - equal: input sequence (11), step op sequence (51), screenshot tags/states/order (13),
    normalized `step_result` (13) and `step_end` (51), record-type counts (focus 24, input 11,
    poll 32, process_launch/terminated 1 each, screenshot 13, session_start/end 1 each,
    step_begin/end 51 each, step_result 13, userdata_reset 1, wait_done 14, window_found/positioned 1 each).
  - not equal: timing/pid/hwnd, and pixels. Per-shot differing-pixel fraction / mean-abs-diff
    (from the audit JSON):
    `01_lang_select` 0.038669/2.6113, `02_lang_select_confirm_hover` 0.019612/1.9283,
    `03_legal_notice` 0.018835/1.8480, `04_splash_alliance` 0.035502/0.2547,
    `04b_boot_video_card` 0.055494/0.0527, `05_title` 0.455561/1.6331,
    `06_settings_general` 0.130019/0.1881, `07_settings_sound` 0.129226/0.1973,
    `08_settings_language` 0.168648/0.3048, `09_title_after_settings` 0.506258/3.2758,
    `10_difficulty` 0.307340/0.3281, `11_opening_quote` 0.000285/0.0225,
    `12_opening_cutscene` 0.000841/0.0073. Exact per-shot hashes/deltas in the evidence JSON below.

## Changes

New files only, on `agent-38/help-p89`:

- `tools/parity_audit/p89_agent38_fresh_capture_audit.py` — stdlib-only audit tool: hashes cache
  exe/pak/ucas/utoc, recomputes semantic trace equality and decodes PNGs (own zlib decoder) to
  compute per-shot pixel deltas between a fresh raw capture run and the committed p49 bundle.
- `analysis/parity/p89_agent38_fresh_original_a38.json` — generated audit evidence for the fresh
  a38 real-original run (cache hashes, trace hashes/counts, checks, per-shot SHA-256 + pixel
  deltas, conclusion).
- `analysis/parity/p89_agent38_candidate_verification.json` — machine-readable verification record
  for the reconstructed candidate: manifest hash/entries, gate result + host-smoke hash, build/ctest
  results, `dg_runtime.exe` hash, Python parity test results and the 7 failing test names, owner
  branch status, fresh-capture summary.

No existing files, goldens manifest, `tools/parity/*`, or owner reports were modified.

## Verification

Committed and reproducible on a38:

```text
# rebuild candidate on main 1297c60f + origin/agent-1/help-p20 b5b265c6 (merge a55cb5ed)
python tools/parity/run_parity.py validate-manifest
  -> VALID entries=9 gate=6 sources={'original': 3, 'synthetic': 6} records=446 coverage_gaps=[]
  -> manifest sha256 accc66b57af0f76d2f32eeb885dea9c5d106abe2d64da3187efa5fee1f3f8400
python tools/parity/run_parity.py gate --require-original --host-smoke \
  --host-binary C:\dgps4-a38\work\p89\build-a38\bin\dg_runtime.exe --json
  -> exit 0; pass=true; gate_entries_passed=6; gate_entries_failed=0; original=3; synthetic=6
  -> host_smoke pass=true deterministic=true records=41 sha256=dd7b82dbc982e3cdc775896b5d1a6b2750782122061dd6e9ce145c1924d5575d
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\build_host.ps1 -Clean -Config Release -CxxStandard 20 \
  -Generator Ninja -BuildDir C:\dgps4-a38\work\p89\build-a38
  -> 180/180 ctest passed, 0 failed, 49.50 s; dg_runtime.exe sha256 d134913e7ab683d02148b490915dc345a1cf0e1230506b463b44fadaaf89afd7
python -m unittest tests.parity.test_import_original_capture  -> Ran 11 tests, OK
python tools/parity/import_original_capture.py check          -> RESULT PASS (3 originals)
python -m unittest tests.parity.test_parity                   -> FAILED (failures=4, errors=3, skipped=1)  [open defect, see Findings]
# base b5b265c6 with 6-entry manifest: python -m unittest tests.parity.test_parity -> Ran 54 tests, OK (skipped=1)

# fresh real-original capture audit (on branch agent-38/help-p89)
python tools/parity_audit/p89_agent38_fresh_capture_audit.py \
  --fresh C:\dgps4-a38\work\p89\boot_title_fresh \
  --bundle C:\dgps4-a38\work\p89\cand\analysis\rev\captures\p49\boot_title \
  --cache C:\dgps4-cache\original \
  --out analysis/parity/p89_agent38_fresh_original_a38.json
  -> semantic_ok=True pixels_identical=False bytes_identical=False
```

## Handoff / Next steps

- **Owner agent-34:** push `agent-34/p89` and ping #p89; the unpublished branch could not be
  verified directly. Once pushed, re-run: clean worktree at branch head, `validate-manifest`
  (expect `accc66b5...f3f8400` or a documented newer hash), `gate --require-original --host-smoke`,
  `python -m unittest tests.parity.test_import_original_capture`, `python -m unittest tests.parity.test_parity`,
  and confirm the report claims (owner live capture summary + 0/6 pass `ORIGINAL_PARITY_GAP`).
- **Required fix before merge:** update `tests/parity/test_parity.py` for the 9-entry corpus with
  reference-only originals: iterate only `gate:true`/synthetic entries in
  `test_synthetic_replays_reproduce_committed_goldens` (or skip entries without `replay`), update
  the 6-entry counts in `test_gate_cli_is_deterministic` / `test_validate_manifest_cli`, relax
  `test_manifest_valid_and_full_coverage` to require gate coverage over gate-eligible (synthetic)
  entries while allowing reference-only originals, and scope `test_synthetic_goldens_are_canonical_jsonl`
  to synthetic goldens. Also add `tests/parity/test_parity.py` to CI/ctest if it is not already run
  elsewhere, since 180/180 ctest currently does not execute it.
- **Parity gap (not fixable in harness alone):** port replays still cover only boot/title/gameplay;
  original goldens contain screens `bar_round`, `cutscene`, `menu`, `result`, `search`, `load` with
  0 port screenshots and 0 passing diffs. Port emitters/replays for those screens are needed before
  any original diff can pass; keep goldens reference-only until then.
- **Screenshot parity:** fresh original run proves original captures are not pixel-deterministic
  across runs (0.03%–50.6% differing pixels), so original golden screenshot comparisons must use
  tolerant metrics (p52 `imgdiff`), not byte hashes.
- **Evidence files for integrator:** `analysis/parity/p89_agent38_fresh_original_a38.json`,
  `analysis/parity/p89_agent38_candidate_verification.json`,
  `tools/parity_audit/p89_agent38_fresh_capture_audit.py`, plus agent-42's independent verifier
  report `reports/helpers/p89-agent-42.md` (3371/3371 checks on the 3 originals).
