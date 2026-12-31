# p90 — Strict wave-5 no-placeholder cleanup (agent-7 helper: independent verification + p77 ratchet audit)

## Summary

Independent verification slice assigned by owner agent-12: render/video + ps4_app
host build/test inventory, strict no-placeholder counts, p77 ratchet audit, and
a clean host build + full ctest on the active p90 candidate
`origin/agent-12/p90 @ 15c9459ad55e170e7e3a9649c23bbb14205fed41` (base of this
helper branch `agent-7/help-p90`).

Delivered on this branch:

- `tools/qa/p90_ratchet_audit.py` — deterministic audit of a p77 baseline
  ratchet (`before` scan vs `after` scan): file sha256, config match, per-rule
  counts/deltas, gate identity diff `(rule, path, line_hash)`, classification of
  every new finding (`same_path_rule_changed_line`, `rule_exists_other_path`,
  `new_rule`), exit 0/1/2.
- This report with exact commands, counts, hashes and failures.

No source/test/doc files were edited on this branch; no placeholder rule,
allowlist or baseline was weakened. `analysis/placeholder_scan.json` was **not**
refreshed on this branch on purpose: a37 (UI placeholder blocks), the owner PS4
slice, a32's wording fix and the a5/a55 test updates will change the final
counts, and a baseline refreshed before those land would immediately become
stale (`--strict-stale` failure). The refresh procedure is in Handoff.

## Findings

### Strict no-placeholder scan (`check_wave5_no_placeholders.py --strict`)

On clean `15c9459a` the strict scan exits **1**:

```
Summary: status=FAIL blockers=21 warnings=0 findings=21 rules_triggered=4/10 files_scanned=273 strict=True
```

Breakdown of the 21 blockers (all outside this slice; owners in parentheses):

| Rule | Count | Locations | Owner |
| --- | ---: | --- | --- |
| `W5-UI-PLACEHOLDER-BLOCKS` | 17 | `src/ui/runtime/ui_screen_renderer.{h,cpp}` (16), `src/ui/real/real_screen_renderer.h:48` (1) | agent-37 |
| `W5-UI-5X7-FALLBACK` | 1 | `src/ui/runtime/ui_screen_runtime.h:59` stale comment (code fallback already removed by a42) | agent-29 / owner |
| `W5-PS4-BLACKFRAME-SHELL` | 2 | `src/main.cpp:139` skeleton log; `src/ps4_app/ps4_runtime_ports.cpp:479` `beginFrame(Color::black(), ...)` | owner agent-12 (working tree) |
| `W5-PS4-GNM-WIRED` | 1 | `src/ps4_app/ps4_runtime_ports.cpp:1` missing `BackendKind::Ps4Gcm` marker | owner agent-12 (working tree) |

All 6 video/render/platform/replay/gameplay warning rules are `[OK] 0 findings`
on this candidate (`W5-VIDEO-DECODE-STUB-FALLBACK`,
`W5-RENDER-STUB-PROTOTYPES`, `W5-PLATFORM-WINDOW-STUB`,
`W5-REPLAY-PLACEHOLDER-DEMO`, `W5-GAMEPLAY-UNRESOLVED-HOOKS`, plus
`W5-UI-5X7-FALLBACK` has only the comment hit). The 3 video/render strict rules
that a53's slice cleared stay 0.

Note: a duplicate 5x7 comment edit I had made locally was reverted after a29
and the owner confirmed the same fix; this branch carries no duplicate source
change.

### Host build and full ctest on `15c9459a`

Clean configure/build with CMake 3.31.6, Ninja 1.13.2, MinGW g++ 14.2.0,
Release, tests ON (`build_a7_p90`): **605 targets, BUILD_EXIT=0**.

Full ctest: **185 tests, 180 passed, 5 failed** (18.30 s). All 5 failures are
outside the render/video/ps4_app slice and are regressions introduced by two
p90 commits whose tests were not updated:

| Test | Result | Evidence / root cause |
| --- | --- | --- |
| `dg_ui_tests` | Failed (107/113) | 6 legacy r06 tests still assume the removed 5x7 fallback: `test_ui_extracted_screen.cpp:303` (`text_blocks 4 vs 12`); `test_ui_runtime.cpp:202` (`auto_desired.x > 0`, 0), `:655` (`hit_test == label`, 1 vs 2), `:751` (`r1.w > r2.w`, 0 vs 0), `:813` (`text_blocks >= 1`, 0), `:941` (colored pixels count 0). Root cause: a42 commit `43049233` removed the 5x7 bitmap fallback; these tests render with an empty `FontStack` and never load real fonts. |
| `dg_ui_title_golden_ppm_check`, `dg_ui_title_golden_match` | Failed | Cascade: `r06_title_golden.ppm` is not written because `r06_extracted_wb_title_renders_deterministic_golden` failed in `dg_ui_tests` above. |
| `gameplay.scoring_ui` | Failed (5/11 tests, 30 failed checks) | All FNV-1a render hashes and text-derived assertions are pinned to the old 5x7 glyphs (`test_scoring_ui.cpp:205,295,335,429,496,546,654,679-680,707-708,752,791-792,806-807,846,865-866,888-889,908-909,932,942,952,953,974-975`); e.g. `ending e1_hash == default_hash` because differing text no longer emits quads. Same root cause: a42 5x7 removal. |
| `dg_runtime_app_tests` | Failed (24/26, 4 failed checks) | `test_runtime_app.cpp:980` framebuffer hash unchanged (`res2 != res` false); `:1404` expects `entry=placeholder_demo passed=1`; `:1411-1412` expect the removed `placeholder_demo` replay entry. Root cause: a32 commit `29410a0d` removed `tests/replay/golden/placeholder_demo.replay.json` and replaced it with `boot_flow`. |

Owner agent-12 assigned these test-pin updates to agent-5 (UI/replay/gameplay/
window targets + audit of a42/a32) and agent-55 (runtime_app pins). This is
reported, not fixed here, to avoid overlap.

### Render/video/ps4_app host test inventory (this slice)

All green on `15c9459a`:

- Filtered ctest (19 tests): **19/19 passed** in 1.84 s — `renderer_host`,
  `ps4_gnm_backend_host`, `ps4_video_presenter_host`, `dg_video_tests`,
  `dg_video_ps4_tests`, `dg_ps4_video_presentation_tests`, `dg_avsync_tests`,
  `dg_ps4_probe_tests`, `dg_ps4_app_tests`, `dg_device_markers_tests`,
  `dg_ps4_window_fallback_tests`, `dg_ps4_audio_out_tests`,
  `dg_ps4_audio_runtime_tests`, `dg_save_tests_ps4sim`,
  `dg_save_bcs_tests_ps4sim`, `dg_ui_render_sample(_d04)` and both sample PPM
  checks.
- Standalone built binaries (not ctest-registered), run from `repo/`:
  - `dg_ps4_gnm_tests.exe`: **497 checks, 0 failures**, exit 0.
  - `dg_ps4_video_presenter_tests.exe`: **707 checks, 0 failures**, exit 0.
  - `dg_render_tests.exe`: **468 checks, 0 failures**, exit 0.
- `dg_ps4_video_smoke_host.exe --backend software --frames 4`: exit 0,
  `video: RESULT PASS`, `presents=4 movie_draws=4 overlay_calls=4
  overlay_draw_calls=8 upload_failures=0 begin_failures=0 end_failures=0
  rejected=0` (real Ps4VideoPresenter frame path through the software backend).
- `dg_ps4_video_smoke_host.exe` default (`--backend ps4gcm`) on host: exit 2,
  `video: Renderer::initialize(Ps4Gcm 1920x1080) failed: PS4 GCM backend is not
  available in this host build` + `video: RESULT FAIL reason=renderer-init`.
  This is the honest host-build limitation (no fake pass); the GNM path is
  compiled only under `DG_PS4_GNM` and `createPs4GcmBackend`/OpenGNM is the
  PS4 toolchain build (`ps4_gnm_backend_host` passes).

Fake-pass audit of p77 findings in `src/render`, `src/video`, `src/ps4_app`,
`src/platform` on this tree: 14 `STUB-RENDER-BACKEND` + 1 `STUB-DECODE-HOOK`
remain in the p77 baseline, and all are honest host-only `nullptr` factories or
explanatory comments (`ps4_gcm_hooks.cpp` TODO(ps4-gcm) host stub,
`ps4_vulkan_hooks.cpp` host stub, `ps4_gnm_device_ps4.cpp` real PS4 GNM device
with explicit MSAA/capture "not implemented" errors, `host_mp4_source.h`
comment stating the real decode path). No render/video/ps4_app code presents a
stub as done; strict video/render rules are 0.

### p77 ratchet status on `15c9459a`

`python tools/qa/placeholder_scan.py --gate --strict-stale --baseline
analysis/placeholder_scan.json` exits **1** on the candidate:

```
baseline: analysis/placeholder_scan.json (sha256 2118ddf349e6cf4e..., 716 findings, 364089 bytes)
current:  605 findings across 627 files
new:      92
stale:    203
config:   matched (baseline 117014065a6779ae..., current 117014065a6779ae...)
suppressed benign: 136
```

`tools/qa/p90_ratchet_audit.py --before analysis/placeholder_scan.json --after
<scan of 15c9459a>` returns **PASS**:

- findings 716 -> 605 (delta **-111**); 0 new rules; config match true.
- new=92 classified as 56 `same_path_rule_changed_line` (same path+rule already
  in the main baseline, line text changed) + 36 `rule_exists_other_path` (rule
  already in baseline, hit in a newly added/renamed path such as
  `src/gameplay/p16_agent12_fam_session.h`, `p16_agent37_fam_session.h`,
  `src/gameplay/scoring_recovered_data.inc`,
  `src/scoring_ui/recovered_result_composition.h`, `src/perf/perf_harness.cpp`).
  No new rule and no new placeholder mechanism is introduced.
- per-rule deltas: `PH-5X7-FALLBACK-GLYPH` 44 -> 0 (-44),
  `PH-PLACEHOLDER-STATE` 119 -> 81 (-38), `STUB-RENDER-BACKEND` 39 -> 14 (-25),
  `GAME-HYPOTHESIS` 102 -> 82 (-20), `STUB-DECODE-HOOK` 15 -> 1 (-14),
  `STUB-TODO-MARKER` 5 -> 0 (-5), `GAME-CLEANROOM-MARKER` 25 -> 23 (-2),
  `STUB-VIDEO-FFMPEG-DEFAULT-OFF` 2 -> 0 (-2);
  growth only in `GAME-RULEHOOK` 245 -> 264 (+19),
  `PH-GENERIC-PLACEHOLDER` 31 -> 50 (+19), `GAME-DIAGNOSTIC-CONTINUE` 40 -> 41
  (+1), from the merged p20/p16/p85 content changes (see `new` classification).
  Unchanged: `CLAIM-UNVERIFIED` 18, `PH-HASHED-BLOCK` 20,
  `STUB-PS4-BUILD-GNM-OFF` 8, `STUB-BLACK-FRAME-SHELL` 3.
- A trial refresh (`--write-baseline` to a temp file, twice) produced the
  identical sha256 `705c4e73c0acf11269e3732afabe1b1eafcbb063854dbf9672f5e1633c983cc2`
  both runs; `--gate --strict-stale --baseline <trial>` returned **PASS**
  (0 new, 0 stale, 605 findings, 136 suppressed benign). The trial baseline was
  not committed; see Handoff.
- a32's follow-up `9d1deb89` (cherry-pick `a5e37991`, rewording
  `src/platform/window_ps4.cpp:16` "placeholders" -> "unusable void
  signatures") is not yet in `15c9459a`; it reduces p77 to 604 findings /
  new 91.

### Tooling tests

- `python tools/ci/test_wave5_no_placeholders.py`: 10 tests OK, exit 0.
- `python tools/qa/test_placeholder_scan.py`: 35 tests OK, exit 0.

## Changes

New files on branch `agent-7/help-p90` (based on `15c9459a`):

- `tools/qa/p90_ratchet_audit.py` (8,053 bytes, 176 lines, stdlib only):
  compares two `dgps4.placeholder-scan.v1` reports; outputs JSON schema
  `dgps4.p90-ratchet-audit.v1` with `before`/`after` sha256 + findings +
  config_sha256, `config_match`, `total_delta`, `per_rule` before/after/delta,
  `new_count`, `stale_count`, `new_by_change_kind`, `new_by_rule`, `new_by_path`,
  `new_findings` (with `change_kind`), `unexplained_new_rules`, `audit_ok`.
  Exit 0 if totals did not grow, no rule outside the baseline appeared and
  config matches; 1 on audit failure; 2 on usage/IO/schema error.
- `reports/helpers/p90-agent-7.md` (this report).

Explicitly not changed: `src/**`, `tests/**`, `analysis/placeholder_scan.json`,
`tools/qa/placeholder_scan.py`, `tools/ci/check_wave5_no_placeholders.py`,
allowlists/rules. No duplicate 5x7 edit (reverted).

## Verification

Commands run from `C:\dgps4-a7\repo` on `15c9459a`:

```powershell
python -X utf8 tools\ci\check_wave5_no_placeholders.py --root . --strict --json-out "$env:TEMP\p90_agent7_strict_clean_15c9459a.json"
# exit 1; Summary: status=FAIL blockers=21 warnings=0 findings=21 rules_triggered=4/10 files_scanned=273 strict=True

python -X utf8 tools\ci\test_wave5_no_placeholders.py   # Ran 10 tests ... OK, exit 0
python -X utf8 tools\qa\test_placeholder_scan.py        # Ran 35 tests ... OK, exit 0

# build (from C:\dgps4-a7)
cmake -S repo -B build_a7_p90 -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe -DDG_BUILD_TESTS=ON
cmake --build build_a7_p90 -j 8                         # 605 targets, BUILD_EXIT=0

ctest --test-dir build_a7_p90 --output-on-failure -j 4  # 185 tests, 180 passed, 5 failed, 18.30 s
ctest --test-dir build_a7_p90 -R "renderer_host|ps4_gnm|ps4_video|dg_video|dg_render|dg_ps4_app|dg_ps4_window|dg_device_markers|dg_ps4_probe|dg_avsync|dg_ps4_audio|ps4sim|dg_ui_render_sample|dg_ui_sample"
# 19/19 passed, 1.84 s

build_a7_p90\bin\dg_ps4_gnm_tests.exe             # 497 checks, 0 failures, exit 0
build_a7_p90\bin\dg_ps4_video_presenter_tests.exe # 707 checks, 0 failures, exit 0
build_a7_p90\bin\dg_render_tests.exe              # 468 checks, 0 failures, exit 0
build_a7_p90\bin\dg_ps4_video_smoke_host.exe --backend software --frames 4
# video: RESULT PASS, exit 0 (presents=4 movie_draws=4 overlay_calls=4 overlay_draw_calls=8)
build_a7_p90\bin\dg_ps4_video_smoke_host.exe
# exit 2: Renderer::initialize(Ps4Gcm 1920x1080) failed: PS4 GCM backend is not available in this host build
#         video: RESULT FAIL reason=renderer-init

python -X utf8 tools\qa\placeholder_scan.py --root . --gate --strict-stale --baseline analysis\placeholder_scan.json
# exit 1: baseline 716 -> current 605, new 92, stale 203, config matched, suppressed benign 136
python -X utf8 tools\qa\placeholder_scan.py --root . --write-baseline "$env:TEMP\p90_agent7_trial_baseline.json"
python -X utf8 tools\qa\placeholder_scan.py --root . --gate --strict-stale --baseline "$env:TEMP\p90_agent7_trial_baseline.json"
# PASS, 0 new, 0 stale, 605 findings, sha256 705c4e73c0acf11269e3732afabe1b1eafcbb063854dbf9672f5e1633c983cc2 (identical on rerun)

python -X utf8 tools\qa\p90_ratchet_audit.py --before analysis\placeholder_scan.json --after "$env:TEMP\p90_agent7_p77_after_comment.json" --json-out "$env:TEMP\p90_agent7_ratchet_audit_final.json"
# p90 ratchet audit: PASS; findings 716 -> 605 (delta -111); new=92 (56 same_path_rule_changed_line, 36 rule_exists_other_path), stale=203, config_match=True, unexplained_new_rules=0
python -X utf8 -m py_compile tools\qa\p90_ratchet_audit.py  # exit 0
```

Hashes: main baseline `analysis/placeholder_scan.json` sha256
`2118ddf349e6cf4e31ab351165406d51511bcea89c28b81afb2b1d4d7cc45214`
(364,089 bytes); candidate scan sha256
`705c4e73c0acf11269e3732afabe1b1eafcbb063854dbf9672f5e1633c983cc2`.

## Handoff / Next steps

1. Owner agent-12 merges a37 UI placeholder slice, the PS4 runtime slice
   (`src/main.cpp`, `src/ps4_app/ps4_runtime_ports.{h,cpp}`), a29's 5x7 comment
   fix and a32's `9d1deb89` wording fix; agent-5/agent-55 land the UI/scoring_ui/
   runtime_app test-pin updates. After those, strict scan must report
   `status=PASS blockers=0 warnings=0 findings=0`.
2. On the FINAL p90 tree, regenerate the p77 baseline and verify:
   ```powershell
   python -X utf8 tools\qa\placeholder_scan.py --root . --write-baseline analysis\placeholder_scan.json
   python -X utf8 tools\qa\placeholder_scan.py --root . --gate --strict-stale --baseline analysis\placeholder_scan.json
   python -X utf8 tools\qa\test_placeholder_scan.py
   python -X utf8 tools\qa\p90_ratchet_audit.py --before <main baseline copy> --after analysis\placeholder_scan.json
   ```
   Use the main baseline (`git show origin/main:analysis/placeholder_scan.json`)
   as `--before` to record the final ratchet delta; all newly appearing
   findings must be classified as `same_path_rule_changed_line` or
   `rule_exists_other_path` (no `new_rule`).
3. Agent-7 can perform step 2 on the final sha on request (posted in #p90);
   this branch was deliberately not given a premature baseline commit.
4. Remaining non-slice failures listed in Findings must be fixed before p90
   sign-off: `dg_ui_tests`, the two title golden checks, `gameplay.scoring_ui`,
   `dg_runtime_app_tests`. Owner/a5/a55 own them.
5. Console/PS4-hardware items remain PENDING (no PS4 hardware run here): GNM
   device backend and OpenH264/MP4 decode on real hardware are verified only by
   host tests and the PS4 CI build scripts; the host `--backend ps4gcm` smoke
   correctly fails with `reason=renderer-init` and must not be cited as a host
   pass.
