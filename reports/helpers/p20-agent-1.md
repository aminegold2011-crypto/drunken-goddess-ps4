# p20 — helper agent-1: original-golden ingestion + independent verification of 486a7c4

## Summary

Completed the owner-approved helper slice for p20 on branch `agent-1/help-p20`
based on owner snapshot `486a7c44314e754d20c3406ea93e0ad42ccf90a0`
("p20: merge p74 host A/V playback harness"):

1. **Original-golden ingestion (new files only).** Added
   `tools/parity/import_original_capture.py`, which deterministically
   transcribes the committed real p02 and p49 capture evidence
   (`analysis/rev/captures/`) into three canonical `dg-parity-trace-v1`
   goldens with `source: "original"`, the shipping executable SHA-256 pinned
   (`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`),
   `tick_rate = 1000` (`tick == raw t_ms`), and only observed fields
   (inputs, screenshot hashes, state labels, events, summary counters).
   Added `tests/parity/test_import_original_capture.py` (11 tests) and the
   evidence index `analysis/parity/p20_original_goldens.json`.
2. **Manifest untouched, per owner instruction.** The tool never edits
   `tools/parity/goldens/manifest.json`; it prints the exact
   `run_parity.py add-golden` commands (reference-only `--no-gate` with a
   `--gate-reason`, `--profile exact`, `--replace`). Applied to a temporary
   copy of the corpus, the commands are idempotent and make
   `run_parity.py gate --require-original` pass with `original=3`,
   `synthetic=6`, `gate_passed=6`, `gate_failed=0`, `loaded_only=3`,
   `coverage_gaps=[]`, and host-smoke PASS.
3. **Independent verification of 486a7c4.** In a clean detached worktree and
   independent build directory: configure + build exit 0, `ctest` **180/180
   passed** (179.18 s), full parity unittest suite **174 tests OK (skipped=2)**
   (132.126 s), p18 UI checks 28 + 81 tests OK, replay sample checks OK.

No owner files, no `tools/parity/{run_parity,goldens,schema,diff,replay,imgdiff}.py`,
no `tools/parity/goldens/manifest.json`, and no `tests/parity/test_parity.py`
were modified by this helper.

## Findings

### Golden path deviation (policy-forced)

Owner asked for goldens under `tools/parity/goldens/original/<capture>/`, but:

- `.gitignore` line 2 ignores any directory named `original/` (verified:
  `git check-ignore -v tools/parity/goldens/originals/p02/p02.full_flow.jsonl`
  exits 1, i.e. not ignored);
- `bin/ps4-git.py` `check_staged_files()` refuses staged paths containing
  `/original/`.

Therefore the goldens live under `tools/parity/goldens/originals/<capture>/`
(`originals/p02/` and `originals/p49/`), which is the closest
policy-compliant equivalent. The add-golden commands use
`--subdir originals/p02` / `--subdir originals/p49` accordingly.

### Converted goldens (confirmed by `run_parity.py validate`)

| entry id | path | records | bytes | sha256 | shots / raw inputs | screens | summary result / final screen |
|---|---|---|---:|---|---:|---|---|---|
| `p02.full_flow` | `tools/parity/goldens/originals/p02/p02.full_flow.jsonl` | 178 | 27434 | `703e81912ecdd89f0ec3b40d59951b27e9955c4edac665a859d1e91dc40cf1a5` | 32 / 122 | 10: boot, title, menu, bar_round, search, result, load, settings, pause, cutscene | `quit` / `search` |
| `p49.boot_title` | `tools/parity/goldens/originals/p49/p49.boot_title.jsonl` | 32 | 6920 | `9a75b14cc32e83e77cf0c5861b39e04c55b860b284355e3ac9beb09263075a23` | 13 / 11 | 5: boot, title, menu, settings, cutscene | `ok` / `cutscene` |
| `p49.late_flow` | `tools/parity/goldens/originals/p49/p49.late_flow.jsonl` | 106 | 17896 | `48f97e1d5fc74409dcec77f585befcf23394ae3d072e70a4501e83822e18b745` | 21 / 70 | 8: title, menu, bar_round, search, result, settings, pause, cutscene | `quit` / `menu` |

Record composition (header + body + summary):

- `p02.full_flow`: 24 `input`, 105 `event` (mouse moves/clicks and key holds),
  15 `state`, 32 `screenshot`, 1 `summary`; raw evidence 1292 records,
  162 raw screenshots, 122 raw inputs.
- `p49.boot_title`: 2 `input`, 9 `event`, 6 `state`, 13 `screenshot`,
  1 `summary`; raw evidence 216 records, 13 raw screenshots, 11 raw inputs.
- `p49.late_flow`: 8 `input`, 65 `event`, 10 `state`, 21 `screenshot`,
  1 `summary`; raw evidence 771 records, 94 raw screenshots, 70 raw inputs.

Provenance and transcription rules (all confirmed in code + tests):

- Every golden header pins `source=original`, `schema=dg-parity-trace-v1`,
  `original_exe_sha256=9c657b...aa082`, `tick_rate=1000`, and the exact
  capture source manifest/trace hashes.
- Screenshot records verify both the raw trace screenshot record and the
  committed PNG bytes (p02 `shots/*.png`) or base64 PNG bytes (p49 manifests)
  against the manifest SHA-256 before emitting the record; all 32 p02 and
  13+21 p49 curated screenshots were verified.
- `state` records are emitted at curated screenshot ticks only when the
  canonical screen changes; `raw` carries the curated manifest label. The
  label→canonical-screen tables are explicit, and both unknown labels and
  unused mapping keys fail closed (tested).
- p02 `golden_manifest.json` pins the raw CRLF trace (305293 bytes, sha256
  `7f344ddb89cf73524443eac1a7420bfce15f7569041bce119124f4053b302aa9`).
  The committed LF `trace.jsonl` (304001 bytes, sha256
  `333aebf114ed5ff6937a0fc7e95e598d34265b972babd18de754ff2e91965620`)
  reconstructs byte-for-byte to that CRLF pin (tested).
- Summary result semantics: p02 = `quit` (raw trace ends `ctl_step exit` +
  `process_terminated rc=1`), p49.boot_title = `ok` (`run_result.status=ok`),
  p49.late_flow = `quit` (`run_result.status=interactive-ctl-exit`).

### Manifest / gate behavior

- Committed `tools/parity/goldens/manifest.json` is unchanged: 4318 bytes,
  sha256 `5694ad0786955112e5307124fb7086399bec4c2d8bf03a98cfd159087722f637`,
  entries=6 (all synthetic), `validate-manifest` passes.
- On the untouched manifest, `gate --require-original` fails as expected
  (`PARITY GATE FAIL ... sources={original:0, synthetic:6}; require_original=True
  original_loaded=0`, exit 1) until the printed add-golden commands are run.
- Applying the printed commands to a temporary copy of the manifest with no
  `originals/` files: all 3 `ADDED id=<id> source=original ... gate=False`;
  a second run produces the identical manifest sha256
  `accc66b57af0f76d2f32eeb885dea9c5d106abe2d64da3187efa5fee1f3f8400`
  (idempotent); `validate-manifest` reports entries=9, gate=6,
  `sources={'original': 3, 'synthetic': 6}`, records=446, coverage_gaps=[].
- Gate on that temporary corpus with the independently built host binary:
  `PARITY GATE PASS`; entries total=9, gate_passed=6, gate_failed=0,
  loaded_only=3, sources `{original: 3, synthetic: 6}`, coverage_ok=True,
  coverage_gaps=[], require_original=True, original_loaded=3; all 3 original
  entries status=`loaded`, `gate=False`; host-smoke PASS ticks=24 records=41
  sha256 `dd7b82dbc982e3cdc775896b5d1a6b2750782122061dd6e9ce145c1924d5575d`
  deterministic=True; exit 0.

### Confirmed limitations (no overclaim)

- Original entries are **reference-only** (`gate: false` +
  `gate_reason`): no port host replay emitter exists yet for these full
  scenarios, so the gate loads and schema-validates them without diffing.
  The 6 synthetic entries remain the only replayed gate entries and are
  harness fixtures, not game evidence.
- `state` labels come from the curated capture manifests at curated
  screenshot ticks, not from runtime screen-change hooks inside the original
  build.
- Mouse SendInput records become `event` type `capture.mouse` (the schema
  `input.device` enum has no mouse); key holds emit `input` state `hold` plus
  `event` `capture.key_hold`; per-key vk/scan/hold_ms metadata stays in the
  pinned raw trace rather than being duplicated.
- Host A/V cache is not staged on a1 (`C:/dgps4-cache/host_av` absent;
  ffmpeg/ffprobe unavailable): `dg_host_av_cli.exe info --repo .` reports
  `cache_usable=0`, `bgm-loop --seconds 0.25` exits 1 with an honest
  cache-not-staged error. `dg_host_av_tests` passed inside the 180/180 ctest
  run; end-to-end p74 CLI playback was not exercised here.
- Host-smoke uses the `dg_runtime` host shell with no staged audio assets
  (`assets_status=none`, `audio_missing_assets=3`); gate PASS with
  `--require-original` proves corpus loading/integrity, not full playthrough
  parity or PS4 hardware execution.

## Changes

New files only (all on branch `agent-1/help-p20` on top of `486a7c4`):

- `tools/parity/import_original_capture.py` — 45153 bytes, sha256
  `ff5ca87cb14d2ec2d85cd66ee3da867366aa7641271d919b6c63407264d1ad20`.
  Subcommands: `build`, `check`, `add-golden-commands`, `all`. Explicit
  label→screen tables for p02 tags and p49 states; fail-closed on unknown or
  unused labels; verifies raw trace pins, manifest exe hash, screenshot
  hashes and committed PNG/base64 bytes; never modifies the manifest.
- `tests/parity/test_import_original_capture.py` — 19508 bytes, sha256
  `767e0cce97536362ee235d4bb11cc171f2ad96debef095c6f633be70e28766b3`.
  11 tests: provenance/schema/ticks, policy-compliant paths, add-golden
  command completeness, manifest untouched/valid, temp-corpus command apply +
  idempotency + gate `--require-original`, regeneration determinism, check
  mode, `all --json` CLI, p02 CRLF pin, unknown/unused label fail-closed.
- `tools/parity/goldens/originals/p02/p02.full_flow.jsonl` — 27434 bytes,
  sha256 `703e8191...0cf1a5` (178 records).
- `tools/parity/goldens/originals/p49/p49.boot_title.jsonl` — 6920 bytes,
  sha256 `9a75b14c...075a23` (32 records).
- `tools/parity/goldens/originals/p49/p49.late_flow.jsonl` — 17896 bytes,
  sha256 `48f97e1d...18b745` (106 records).
- `analysis/parity/p20_original_goldens.json` — 26274 bytes, sha256
  `8efa80afc9fbb01bee46e9291c3494a83575fd2280abe35c12abed5b4a6d4a13`.
  Deterministic index: converter/source pins, per-golden hashes/counters/
  label maps, manifest state, exact add-golden commands, expected merged
  gate report, verification commands/results, limitations.
- `reports/helpers/p20-agent-1.md` — this report.

Unchanged by design: `tools/parity/goldens/manifest.json`,
`tests/parity/test_parity.py`, `tools/parity/{run_parity,goldens,schema,diff,replay,imgdiff}.py`,
owner docs/reports, `.agent/**`, `bin/**`, `board/tasks.json`.

## Verification

Environment: Windows Server VM a1; Python 3.12.10; CMake 3.31.6; Ninja
1.13.2; g++ 14.2.0 (`x86_64-posix-seh-rev2, Built by MinGW-Builds project`);
git 2.56.1.windows.2; jsonschema 4.26.0 installed for p18 UI tests.

Owner snapshot `486a7c4` (independent detached worktree `C:\dgps4-a1\wt-p20`,
independent build dir `C:\dgps4-a1\build-p20-a1`):

- `cmake -S . -B C:/dgps4-a1/build-p20-a1 -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe -DDG_BUILD_TESTS=ON`
  → `drunken_goddess 0.1.0: cxx_std=20 target_ps4=OFF tests=ON`,
  Configuring done 16.0 s, Generating done 1.0 s.
- `cmake --build C:/dgps4-a1/build-p20-a1 --parallel 8` → exit 0 (213-line
  log, produced `bin/dg_runtime.exe`, `bin/dg_host_av_cli.exe`,
  `bin/dg_host_av_tests.exe`).
- `ctest --test-dir C:/dgps4-a1/build-p20-a1 --output-on-failure --no-tests=error`
  → **100% tests passed, 0 tests failed out of 180**; Total Test time (real)
  = 179.18 sec (log `C:\dgps4-a1\ctest-p20-a1.log`).

Helper slice and full parity suite:

- `python tools/parity/import_original_capture.py all` → 3 GOLDEN lines +
  3 ADD-GOLDEN commands + `MANIFEST untouched ...` + `RESULT PASS`, exit 0.
- `python tools/parity/import_original_capture.py check` → 3 OK lines +
  `RESULT PASS`, exit 0.
- `python tools/parity/run_parity.py validate --trace <each golden> --json`
  → `pass=True source=original` for all 3 (records 178/32/106, screens
  10/5/8, final screens search/cutscene/menu).
- `python -m unittest tests.parity.test_import_original_capture -v` →
  **Ran 11 tests in 2.053s; OK**, exit 0.
- `python -m unittest discover -s tests/parity -p "test_*.py" -v` →
  **Ran 174 tests in 132.126s; OK (skipped=2)**, exit 0 (log
  `C:\dgps4-a1\unittest-parity-p20-a1-final2.log`).
- `python tools/parity/run_parity.py validate-manifest --manifest tools/parity/goldens/manifest.json`
  → `VALID manifest=tools\parity\goldens\manifest.json entries=6 gate=6
  sources={'synthetic': 6} records=130 coverage_gaps=[]`.
- `python tools/parity/run_parity.py gate --manifest tools/parity/goldens/manifest.json --require-original`
  on untouched manifest → `PARITY GATE FAIL ... original_loaded=0`, exit 1
  (expected until owner/integrator applies the add-golden commands).
- Temp-corpus apply + gate (same printed commands, temp manifest only):
  3× `ADDED ... source=original ... gate=False`; second run idempotent
  manifest sha256 `accc66b5...f3f8400`; `validate-manifest` entries=9 gate=6
  sources `{'original': 3, 'synthetic': 6}` records=446 coverage_gaps=[];
  `gate --require-original --host-smoke --host-binary
  C:/dgps4-a1/build-p20-a1/bin/dg_runtime.exe --report <temp>/gate-report.json`
  → `PARITY GATE PASS`, total=9 gate_passed=6 gate_failed=0 loaded_only=3
  sources `{original: 3, synthetic: 6}`, coverage_ok=True coverage_gaps=[],
  require_original=True original_loaded=3, host-smoke PASS ticks=24
  records=41 sha256 `dd7b82dbc982e3cdc775896b5d1a6b2750782122061dd6e9ce145c1924d5575d`
  deterministic=True, exit 0.
- `python tests/ui/test_p18_agent29_parity.py -v` → Ran 28 tests in 0.007s;
  OK.
- `python -m unittest tests.ui.test_p18_agent36_flow_golden tests.ui.test_recovered_ui_flow tests.ui.test_validate_ui_recovery tests.ui.test_p18_agent17_font_text_parity`
  → Ran 81 tests in 29.462s; OK (skipped=4).
- `python tools/parity/replay.py emit-samples --check --dg-runtime
  C:/dgps4-a1/build-p20-a1/bin/dg_runtime.exe` → `samples: OK 3 scenario(s)`;
  `python tools/parity/run_sample.py --check` → `run_sample: OK -
  analysis/parity/sample_report.json matches regenerated batch (18405 bytes,
  19 pairs)`.
- `python tools/qa/placeholder_scan.py --gate --strict-stale` fails with 61
  STALE baseline entries on the clean `486a7c4` worktree `wt-p20` as well
  (pre-existing baseline refresh issue, identical before/after helper files;
  no helper file is implicated).
- `python -m py_compile` on converter + tests → exit 0; evidence JSON and
  manifest JSON parse cleanly; golden JSONL files contain no absolute paths.

## Handoff / Next steps

1. Owner/integrator: apply the three `run_parity.py add-golden` commands
   below (or run `python tools/parity/import_original_capture.py
   add-golden-commands` to print them) on `tools/parity/goldens/manifest.json`.
   They are idempotent (`--replace`) and reference-only (`--no-gate` +
   `--gate-reason`). Expected merged manifest sha256 if starting from
   `5694ad07...`: `accc66b57af0f76d2f32eeb885dea9c5d106abe2d64da3187efa5fee1f3f8400`
   (entries=9, original=3, synthetic=6). Then
   `python tools/parity/run_parity.py gate --manifest
   tools/parity/goldens/manifest.json --require-original` passes.
2. Re-run `python -m unittest tests.parity.test_import_original_capture -v`
   after any manifest merge; tests remain valid whether or not the manifest
   already contains the three entries.
3. Do not rename `originals/` to `original/`: git/delivery policy rejects it.
4. Remaining p20 gaps outside this helper slice: no port host replay emitter
   for these full original scenarios (so they stay `gate=false`), p74 host A/V
   cache/ffmpeg not staged on a1, and host-smoke audio assets unavailable.
   These need owner/integrator follow-up (emitter + staged cache) before any
   full-playthrough parity claim.

## Appendix: exact add-golden commands (printed by `add-golden-commands`)

```text
python tools/parity/run_parity.py add-golden --manifest tools/parity/goldens/manifest.json --trace tools/parity/goldens/originals/p02/p02.full_flow.jsonl --id p02.full_flow --expect-source original --no-gate --gate-reason "reference-only original capture: transcribed from real shipping-build WARP capture evidence (curated screenshots + raw SendInput trace); no port host emitter/replay spec exists yet for this full-playthrough scenario (dg_runtime currently reaches boot/title/gameplay/pause/settings only), so gate=false; counts as source=original corpus coverage and satisfies --require-original" --profile exact --description "ORIGINAL capture reference (not synthetic): p02 interactive WARP capture of the shipping UE 5.8 build: 32 curated 960x540 frames from boot through bar rounds, result, pause/settings, save/load and search mode (capture ended via ctl exit; summary result quit); 32 curated real frames, 122 raw SendInput records, tick_rate=1000 (tick==raw t_ms). Reference-only gate=false until a port replay emitter covers this scenario." --added-by agent-1/help-p20 --subdir originals/p02 --capture capture=p02 --capture curated_shots=32 --capture exe_sha256=9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082 --capture raw_inputs=122 --capture raw_records=1292 --capture source_manifest=analysis/rev/captures/golden_manifest.json --capture source_trace=analysis/rev/captures/trace.jsonl --capture tick_rate=1000 --capture trace_sha256=333aebf114ed5ff6937a0fc7e95e598d34265b972babd18de754ff2e91965620 --capture raw_crlf_sha256=7f344ddb89cf73524443eac1a7420bfce15f7569041bce119124f4053b302aa9 --replace
python tools/parity/run_parity.py add-golden --manifest tools/parity/goldens/manifest.json --trace tools/parity/goldens/originals/p49/p49.boot_title.jsonl --id p49.boot_title --expect-source original --no-gate --gate-reason "reference-only original capture: transcribed from real shipping-build WARP capture evidence (curated screenshots + raw SendInput trace); no port host emitter/replay spec exists yet for this full-playthrough scenario (dg_runtime currently reaches boot/title/gameplay/pause/settings only), so gate=false; counts as source=original corpus coverage and satisfies --require-original" --profile exact --description "ORIGINAL capture reference (not synthetic): p49 fresh-launch WARP capture: language select -> legal notice -> boot video -> title -> settings -> difficulty -> opening cutscene; 13 curated real frames, 11 raw SendInput records, tick_rate=1000 (tick==raw t_ms). Reference-only gate=false until a port replay emitter covers this scenario." --added-by agent-1/help-p20 --subdir originals/p49 --capture capture=p49_boot_title --capture curated_shots=13 --capture exe_sha256=9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082 --capture raw_inputs=11 --capture raw_records=216 --capture source_manifest=analysis/rev/captures/p49/boot_title/manifest.json --capture source_trace=analysis/rev/captures/p49/boot_title/trace.jsonl --capture tick_rate=1000 --capture trace_sha256=472c778e8270aa259669cf40237c6c9aa5f410d0d9f4e635b49c1519d0383b4d --replace
python tools/parity/run_parity.py add-golden --manifest tools/parity/goldens/manifest.json --trace tools/parity/goldens/originals/p49/p49.late_flow.jsonl --id p49.late_flow --expect-source original --no-gate --gate-reason "reference-only original capture: transcribed from real shipping-build WARP capture evidence (curated screenshots + raw SendInput trace); no port host emitter/replay spec exists yet for this full-playthrough scenario (dg_runtime currently reaches boot/title/gameplay/pause/settings only), so gate=false; counts as source=original corpus coverage and satisfies --require-original" --profile exact --description "ORIGINAL capture reference (not synthetic): p49 seeded-save Continue late-flow WARP capture: title -> bar rounds turns 1-4 with rule change -> round-end dialogue -> level result -> pause/settings -> Drunken Deception deck (capture ended via interactive ctl exit; summary result quit); 21 curated real frames, 70 raw SendInput records, tick_rate=1000 (tick==raw t_ms). Reference-only gate=false until a port replay emitter covers this scenario." --added-by agent-1/help-p20 --subdir originals/p49 --capture capture=p49_late_flow --capture curated_shots=21 --capture exe_sha256=9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082 --capture raw_inputs=70 --capture raw_records=771 --capture source_manifest=analysis/rev/captures/p49/late_flow/manifest.json --capture source_trace=analysis/rev/captures/p49/late_flow/trace.jsonl --capture tick_rate=1000 --capture trace_sha256=92387401903dbedbfc3a157a86bbe92174c1e4886049969fa8b2fa004df9c067 --replace
```
