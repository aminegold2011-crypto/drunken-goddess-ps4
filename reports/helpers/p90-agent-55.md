# p90 - Strict wave-5 no-placeholder cleanup (agent-55 helper: runtime_app replay pins + p46 input dossier/verifier sync)

## Summary

Helper slice on `agent-55/help-p90` (base `15c9459a`, p90 p95-candidate tip) with two
changes:

1. Retarget `tests/runtime_app/test_runtime_app.cpp` replay-golden
   pins from the retired `placeholder_demo` scenario to the recovered `boot_flow`
   golden introduced by a32 (`29410a0d`). Four lines in
   `options_full_parse_contract` and `replay_golden_verification` now expect
   `boot_flow` (the manifest has `boot_flow` + `avsync_manual_scheduler`). This
   was a p90 regression, not a pre-existing failure: at `15c9459a`
   `dg_runtime_app_tests` failed the replay golden checks.
2. Sync the p46 input/replay dossier verifier to the same recovered
   replay artifacts and refresh stale p19 pins:
   `tools/rev/verify_input_dossier.py`, `analysis/rev/input_vectors.json`,
   `analysis/rev/input_functions.json`, `docs/rev/input_dossier.md`,
   `analysis/rev/vectors/p46_pause_frames.replay.json`.

The verifier now exits 0 both standalone and with a live host `dg_replay.exe`
(`--cli`), including golden replay, pause vector, 14 negative codec cases, and
CLI hash-mismatch diagnostics.

I did not touch owner files (`src/main.cpp`, `src/ps4_app/**`), a37/a42 UI
renderer/tests, `analysis/placeholder_scan.json`, `bin/**`, `skills/**`,
`board/tasks.json`, or other agents' reports. No original game files or secrets
were committed.

## Findings

- **p90 regression in runtime_app tests.** a32 commit `29410a0d` renamed the
  golden harness from `placeholder_demo` to `boot_flow` and changed
  `manifest.json` entries to `boot_flow` + `avsync_manual_scheduler`. Existing
  `test_runtime_app.cpp` checks at lines 476/484 and 1404/1409 still searched
  for `placeholder_demo`, so `--verify-replay-golden` and
  `replay_golden_verification` failed on p90 trees.
- **p90 regression in the p46 dossier verifier.** `verify_input_dossier.py`
  hard-coded the old golden path, sizes, hashes, scenario, frame/event counts,
  and CLI stdout. At `15c9459a` it reported `passed=972 failed=12 skipped=2
  total=986` (missing `tests/replay/golden/placeholder_demo.replay.json`
  short-circuited `check_vectors`, hiding further checks), plus a failed
  `REQUIRED_REPO_INPUTS` membership for the renamed golden.
- **Pre-existing p19 drift.** `analysis/rev/input_functions.json`
  `provenance.repo_inputs` still pinned three `src/input` files from before p19
  commit `0c0719e0` (which added recovered BCS settings/UINav repeat/audio/DGRP
  wiring and doubled `input_manager.cpp` size). After retargeting the golden,
  the verifier reported 6 failures (bytes + sha256 for `mappings.hpp`,
  `input_manager.hpp`, `input_manager.cpp`). Refreshing those pins is a real
  provenance update, not a suppression.
- **Pause vector trace changed with the recovered harness.** `29410a0d`
  replaced the placeholder demo harness with the recovered BootFlow state
  machine. On the 4-frame pause vector, the two unpaused ticks now perform
  `Push boot_checks` then `Replace loading` (`transitions=2`), producing trace
  hash `d8ea74e016583c11829baf227a356e8673ec974e5630c3537bf86e2b1f77cd33`
  instead of the old `a3479e9f...` (`transitions=1`). Paused frames 0 and 2 still
  advance no ticks; live CLI replay confirms the new trace and
  `replay ok hash_match=yes` (rc 0).
- Scripted `--cli` initially failed 6 pause checks with
  `error: trace hash mismatch: expected a3479e9f..., got d8ea74e0...`; updating
  the vector and its JSON/binary pins makes all 1098 live checks pass.

## Changes

- `tests/runtime_app/test_runtime_app.cpp`:
  - `options_full_parse_contract`: input `--verify-replay-golden=boot_flow`, and
    expected `replay_golden_entry == "boot_flow"`.
  - `replay_golden_verification`: expect `entry=boot_flow passed=1` in the
    two-entry manifest run and pass `--verify-replay-golden=boot_flow` for the
    single-entry run.
- `tools/rev/verify_input_dossier.py`:
  - `GOLDEN_JSON` -> `tests/replay/golden/boot_flow.replay.json`;
    `REQUIRED_REPO_INPUTS` updated; golden checks now use JSON 19977 B / sha256
    `4399196a...`, binary 4067 B / sha256 `ff9a1543...`, 69 frames, 109 events
    (`keyboard 40, gamepad 3, action_set 2, logical 64, core_event 0`), 2 paused
    frames, scenario `boot_flow`, trace hash `daa94841...`; manifest entry
    `boot_flow` / `boot_flow.replay.json`; expected CLI stdout
    `scenario=boot_flow frames=69 ticks=94 events=19 transitions=7 renders=62 quit=1 stack_empty=1`.
  - Pause pins updated to JSON sha `618269ff...`, binary sha `ecfc3cd0...`,
    trace hash `d8ea74e0...`.
- `analysis/rev/input_vectors.json`:
  - `golden` block: id `p46_golden_boot_flow`, path/sizes/sha256/event counts/
    manifest metrics/CLI stdout all updated to the values above; manifest sha256
    `d7f1fa2481970c616abd958dbb9fbd02cf1b41238b841f716b224255a7f817e1`
    (1197 B); golden json sha `4399196a...`.
  - `pause_vector`: json sha `618269ff...`, binary sha `ecfc3cd0...`, trace hash
    `d8ea74e0...`, `expected.transitions=2`, CLI stdout updated; validation check
    string updated to 4067-byte golden sha `ff9a1543...` and 233-byte pause sha
    `ecfc3cd0...`.
- `analysis/rev/input_functions.json`:
  - `provenance.repo_inputs`: `docs/replay_format.md` 19859 B / `b3cbc221...`;
    `tests/replay/golden/boot_flow.replay.json` 19977 B / `4399196a...`;
    `tests/replay/golden/manifest.json` 1197 B / `d7f1fa24...`;
    `src/input/mappings.hpp` 4396 B / `c8afbb41...`;
    `src/input/input_manager.hpp` 3756 B / `ba73d56c...`;
    `src/input/input_manager.cpp` 5705 B / `cd4efd8e...`.
  - `replay_semantics.host_dgrp_v1.golden_vector` and
    `vectors.golden`: boot_flow values; pause vector block: new trace hash,
    binary sha, `transitions: 2`, assertion text updated.
- `docs/rev/input_dossier.md`: byte counts for both JSON dossiers, replay format
  and golden/pause hashes/counts, and host CLI stdout lines updated. Golden text
  now refers to `tests/replay/golden/boot_flow.replay.json`.
- `analysis/rev/vectors/p46_pause_frames.replay.json`: `expected_trace_hash`
  updated to `d8ea74e016583c11829baf227a356e8673ec974e5630c3537bf86e2b1f77cd33`
  (706 B, sha `618269ff...`; 233 B binary sha `ecfc3cd0...`).

## Verification

All commands run from `C:\dgps4-a55\repo` on `agent-55/help-p90`.

- `python -X utf8 tools\rev\verify_input_dossier.py`:
  `checks: passed=1056 failed=0 skipped=2 total=1058`, exit 0 (skips are the
  local original cache absent + no `--cli`).
- `python -X utf8 tools\rev\verify_input_dossier.py --cli C:\dgps4-a55\work-a55\build-p90\bin\dg_replay.exe`:
  `checks: passed=1098 failed=0 skipped=1 total=1099`, exit 0 (only original
  cache skip). Includes live golden + pause JSON/binary replay, 14 negative CLI
  diagnostics, and tampered-scenario `replay failed hash_match=no` rc 1.
- `python -X utf8 -m py_compile tools\rev\verify_input_dossier.py`: exit 0.
- Host CLI spot checks with built `dg_replay.exe`:
  - `boot_flow.replay.json` -> `actual_trace_hash=daa948415a89410a5d9a5ca1af13f590fa7d80f85fa2da6bb19cd73e772fac6a`,
    `scenario=boot_flow frames=69 ticks=94 events=19 transitions=7 renders=62 quit=1 stack_empty=1`,
    `replay ok hash_match=yes`, rc 0.
  - updated pause vector -> `actual_trace_hash=d8ea74e016583c11829baf227a356e8673ec974e5630c3537bf86e2b1f77cd33`,
    `scenario=p46_pause_frames frames=4 ticks=2 events=0 transitions=2 renders=1 quit=0 stack_empty=0`,
    `replay ok hash_match=yes`, rc 0.
- Rebuilt `dg_replay.exe` and `dg_runtime_app_tests.exe` from this exact branch
  tree with MSVC 14.44 / Ninja in `C:\dgps4-a55\work-a55\build-p90`
  (targets `dg_replay_cli`, `dg_runtime_app_tests`; exit 0).
  `dg_replay.exe` 313,344 B sha256
  `b730eae2a7ec1294a2c31cd58ed43dc7a8cd55576d32529bf0719fb36fa5589a`.
- `python -X utf8 tools\rev\verify_input_dossier.py --cli <rebuilt dg_replay.exe>`:
  `checks: passed=1098 failed=0 skipped=1 total=1099`, exit 0.
- Direct CLI replay:
  - `dg_replay.exe replay --in tests\replay\golden\boot_flow.replay.json`:
    `actual_trace_hash=daa948415a89410a5d9a5ca1af13f590fa7d80f85fa2da6bb19cd73e772fac6a`,
    `scenario=boot_flow frames=69 ticks=94 events=19 transitions=7 renders=62 quit=1 stack_empty=1`,
    `replay ok hash_match=yes`, exit 0.
  - `dg_replay.exe replay --in analysis\rev\vectors\p46_pause_frames.replay.json`:
    `actual_trace_hash=d8ea74e016583c11829baf227a356e8673ec974e5630c3537bf86e2b1f77cd33`,
    `scenario=p46_pause_frames frames=4 ticks=2 events=0 transitions=2 renders=1 quit=0 stack_empty=0`,
    `replay ok hash_match=yes`, exit 0.
- `dg_runtime_app_tests.exe` on this branch tree alone (base `15c9459a` + slice,
  without a29 AppScene real-font fix): `Summary: 25/26 tests passed, 1 failed
  checks`, exit 1. `options_full_parse_contract` and
  `replay_golden_verification` PASS; the only failure is the known
  `test_runtime_app.cpp:980` AppScene framebuffer equality caused by empty
  FontStack on base `15c9459a`, fixed by a29 `02629175` (26/26 on the
  integration check below).
- `python -X utf8 tools\ci\check_wave5_no_placeholders.py --root . --strict` on
  this branch: `Summary: status=FAIL blockers=21 warnings=0 findings=21
  rules_triggered=4/10 files_scanned=273 strict=True`, exit 1. Same 21 as the
  `15c9459a` baseline; none come from files in this slice. Remaining findings:
  17 `W5-UI-PLACEHOLDER-BLOCKS` (a37), 1 `W5-UI-5X7-FALLBACK`
  (`ui_screen_runtime.h`, fixed on a29 `d72ba772`), 2
  `W5-PS4-BLACKFRAME-SHELL` + 1 `W5-PS4-GNM-WIRED` (a12 PS4 slice).
- Local integration check on `a55-verify-tmp` (= `15c9459a` + runtime_app
  replay-pin fix delivered in `979a930` + cherry-picked a29
  `d72ba772`/`02629175` + a32 `a5e37991`):
  - MSVC 14.44 Release Ninja build in `C:\dgps4-a55\work-a55\build-p90`:
    605 targets, exit 0.
  - `ctest` 181/185 PASS. `dg_runtime_app_tests` 26/26 PASS (including
    `replay_golden_verification`, `options_full_parse_contract`, and the line-980
    AppScene framebuffer hash check enabled by a29's real sfnt fonts).
  - Remaining 4 failures are all a37/a42 UI slice: `dg_ui_tests` 107/113
    (6 r06 tests with empty FontStack), `dg_ui_title_golden_ppm_check`,
    `dg_ui_title_golden_match` (goldens rendered with removed 5x7 fallback), and
    `gameplay.scoring_ui` 5/11 (30 failed checks: 24 hash pins, status_rows>=6,
    !play_rate_resolved, and semantic hash comparisons).
  - Strict scan on `a55-verify-tmp`: 20 blockers / 0 warnings (17 UI + 3 PS4).
- p77 scanner (`python -X utf8 tools\qa\placeholder_scan.py --json`, exit 0):
  current tree has 606 genuine findings and 136 suppressed benign; 0 findings
  reference any file changed in this slice (`tools/rev/verify_input_dossier.py`,
  `analysis/rev/*`, `docs/rev/input_dossier.md`). `--gate` and
  `--gate --strict-stale` exit 1 only because `analysis/placeholder_scan.json`
  is stale (owned by a7; refresh after owner final sha).
- Git hygiene: working tree clean after commits; committed files restricted to
  the paths listed above.

## Handoff / Next steps

- Owner a12: cherry-pick `979a930` (or merge `agent-55/help-p90`) into p90
  tip; it combines both slices: the `tests/runtime_app` replay-pin fix required
  for `dg_runtime_app_tests` to pass and the p46 dossier/verifier sync restoring
  `verify_input_dossier.py` exit 0 (including `--cli`).
- Owner a12 also needs to land `d72ba772` + `02629175` (a29) and `a5e37991`/p90
  commits (a32) to remove the 5x7 comment finding and fix runtime_app line 980 in
  the full tree; a37 still owns the 17 UI placeholder-block findings and the
  remaining UI/scoring_ui test failures + title golden refresh.
- a7: regenerate `analysis/placeholder_scan.json` once the final p90 tree is
  pushed, then rerun strict scan + p77 ratchet audit (`--gate --strict-stale`) to
  confirm exit 0.
- If BootFlow/replay semantics change again, update the pause vector + pins and
  rerun `python -X utf8 tools\rev\verify_input_dossier.py --cli <dg_replay.exe>`;
  the verifier now exercises the full live path end to end.
