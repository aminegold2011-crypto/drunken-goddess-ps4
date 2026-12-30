# p85 — Wave-5 no-placeholder / no-clean-room-stub compliance gate (helper agent-48)

## Summary

Added a deterministic, offline, stdlib-only wave-5 compliance gate that scans the source tree for the wave 1-4 placeholder artifacts that `docs/ps4/real_port_plan.md` requires wave 5 to remove (hashed placeholder UI blocks, embedded 5x7 bitmap fallback glyphs, `DG_VIDEO_ENABLE_FFMPEG` defaulting OFF, black-frame service shell, real GNM backend not wired), plus warning rules for remaining host/stub fallbacks. Ran it on the current `origin/main` baseline (`1a767a9`) and recorded the truthful `FAIL` baseline in committed JSON evidence so the p85 owner/release gate can rerun it after p18/p21/p22/p25/p28 and p33 integrate.

This slice is disjoint from peers (new files only, no edits to owner files or other helpers): it does not touch the device evaluator (S3), ELF/PKG verification (S1/S7), host gate runner (S2), or docs reconciliation.

## Findings

Baseline on `main` (`1a767a9`), `python tools/ci/check_wave5_no_placeholders.py --json-out analysis/ps4/wave5_no_placeholder_baseline.json`:

- Status **FAIL** (exit 1), 211 source files scanned, 10/10 rules triggered, **44 blocker + 41 warning = 85 findings**.
- Blockers (44):
  - `W5-UI-PLACEHOLDER-BLOCKS` 16 — hashed placeholder brush blocks in `src/ui/runtime/ui_screen_renderer.cpp` (11) and `.h` (5), e.g. `placeholder_color`, `placeholder_quads`, `placeholder_min/max/alpha`.
  - `W5-UI-5X7-FALLBACK` 24 — embedded 5x7 bitmap fallback in 13 UI files: `bitmap_fallback_font.{h,cpp}`, `font_stack.{h,cpp}`, `glyph_atlas.{h,cpp}`, `text_renderer.{h,cpp}`, `system_fonts.h`, `ui2d_scene.{h,cpp}`, `runtime/ui_screen_runtime.h`, `ps4/ps4_ui2d_main.cpp`.
  - `W5-VIDEO-FFMPEG-DEFAULT-OFF` 1 — `src/video/CMakeLists.txt`: `option(DG_VIDEO_ENABLE_FFMPEG ... OFF)`.
  - `W5-PS4-BLACKFRAME-SHELL` 2 — `src/main.cpp` ("runtime skeleton ready (no game content loaded)") and `src/ps4_app/ps4_runtime_ports.cpp` (`beginFrame(dg::render::Color::black(), ...)`).
  - `W5-PS4-GNM-WIRED` 1 — `src/ps4_app/ps4_runtime_ports.cpp` does not select `BackendKind::Ps4Gcm`; it selects Software/Null based on config.
- Warnings (41, don't fail unless `--strict`):
  - `W5-VIDEO-DECODE-STUB-FALLBACK` 4 — `src/video/ps4_decode_hook.cpp` (`Ps4DecodeHookStub`, `ps4-decode-hook-stub`, `ps4-decode-hook-unavailable`).
  - `W5-RENDER-STUB-PROTOTYPES` 6 — `src/render/ps4/gnm_backend.cpp` (3) and `vulkan_backend.cpp` (3).
  - `W5-PLATFORM-WINDOW-STUB` 4 — `src/platform/window_ps4.cpp` boundary stub / TODO markers.
  - `W5-REPLAY-PLACEHOLDER-DEMO` 21 — `placeholder_demo` in `src/replay/**` (8 `regression.cpp`, 4 `regression.hpp`, 3 `harness.cpp`, 2 `harness.hpp`, 2 `cli_main.cpp`, 1 `regression_main.cpp`, 1 `shell_adapter.cpp`).
  - `W5-GAMEPLAY-UNRESOLVED-HOOKS` 6 — `*unresolved_id =` assignments in `src/gameplay/bar_rules.cpp` (U01..U24 table entries).
- Interpretation: these are expected pre-integration findings on `1a767a9` — wave-5 owners (p18/p21/p22/p25/p28 etc.) have not merged to `main` yet. A PASS here proves only absence of these source markers; it is **not** console hardware evidence and does not replace the 12-gate device sign-off (still all PENDING).
- Test/`demo/` subdirectories and `test_*` / `*_test.cpp` files are excluded from all rules by design so unit tests and fixtures that intentionally exercise placeholder paths don't produce false blockers. `src/ui/demo`, `src/ui/tests`, `src/video/...tests` are excluded accordingly; `tests/replay/**/*.json` goldens are in the replay rule glob (0 hits on this baseline) so a tracked placeholder golden would still be reported.

## Changes

New files only (base `1a767a9`; 3 added, 0 existing files modified):

- `tools/ci/check_wave5_no_placeholders.py` (19,427 B, LF-only, ASCII) — scanner CLI: `--root`, `--strict`, `--json`, `--json-out`, `--max-findings`, `--list-rules`; schema `dgps4.no-placeholder-audit/1`; exit 0 PASS / 1 FAIL / 2 usage-root error. JSON output is byte-deterministic (sorted paths/lines, fixed indent, LF bytes). 10 rules: 5 blocker + 5 warning as above.
- `tools/ci/test_wave5_no_placeholders.py` (10,189 B) — 10 unittest cases with temp fixture trees: clean tree PASS, UI placeholder + 5x7 detection with exact file:line, tests/demo exclusion, multiline FFmpeg OFF detection, black-frame + missing GNM marker, missing-file require failure, warning-only passes / `--strict` fails, deterministic JSON + `--json-out` byte-equality, `--list-rules`, and real-repo scan determinism/well-formedness.
- `analysis/ps4/wave5_no_placeholder_baseline.json` (25,628 B, sha256 `751b4b22665b6e600cd5a62385cd2d118f2a73d2f2217756bcf2de70c08a1419`) — baseline JSON report (summary, rules, 85 findings) on `1a767a9`.
- `reports/helpers/p85-agent-48.md` — this report.

## Verification

- `python tools\ci\test_wave5_no_placeholders.py` → `Ran 10 tests in 1.086s` / `OK` (exit 0).
- `python tools\ci\check_wave5_no_placeholders.py --json-out analysis\ps4\wave5_no_placeholder_baseline.json` → `Summary: status=FAIL blockers=44 warnings=41 findings=85 rules_triggered=10/10 files_scanned=211 strict=False`, `RESULT: FAIL (wave-5 placeholder blockers remain)`, exit 1 (expected baseline on main).
- `python -m py_compile tools\ci\check_wave5_no_placeholders.py tools\ci\test_wave5_no_placeholders.py` → exit 0.
- `python tools\ci\check_wave5_no_placeholders.py --list-rules` → 10 rules listed (5 blocker, 5 warning), exit 0.
- `python tools\ci\validate_repo.py --quick` on the branch (files staged) → 35 checks: 20 passed, 2 failed, 13 skipped. The 2 failures are pre-existing repo-hygiene checks caused by `ios-reference` hits in `board/tasks.json`/`docs/taming/RDP_RECOMPILE.md` and board task schema entries from the Taming workstream, not by the added files (branch is 3 added files on `1a767a9`). Quick mode skips all C++ test groups.
- `python tools\ci\audit_repo.py --skip-history` listed zero violations under `tools/ci/check_wave5_no_placeholders.py`, `tools/ci/test_wave5_no_placeholders.py`, or `analysis/ps4/wave5_no_placeholder_baseline.json`; line-ending policy check observed 0 violations.
- `git diff --cached --check` → exit 0.
- Tool versions: Python 3.12.10 on Windows (agent-48 RDP).

## Handoff / Next steps

- Owner agent-2 / release-gate S7: rerun `python tools/ci/check_wave5_no_placeholders.py --strict --json-out analysis/release_gate/wave5_no_placeholder_final.json` on the integrated wave-5 tree; require exit 0 (both blocker and warning rules clean, or downgrade a specific warning rule with documented justification if it intentionally remains host-only).
- Suggest wiring `check_wave5_no_placeholders.py` plus `test_wave5_no_placeholders.py` into `tools/ci/validate_repo.py` as a new check once owners decide the final expected state (not done here because `validate_repo.py` is shared with the S2 host-gate helpers).
- p18/p22 owners: route `ui_screen_renderer` through real decoded atlas/layout data and remove `placeholder_*` fields; p21/p28: select `BackendKind::Ps4Gcm` on PS4 and replace the black-frame `beginFrame`/`main.cpp` skeleton log; p25/p28: flip `DG_VIDEO_ENABLE_FFMPEG` default ON for PS4 release builds; p18/p35: remove ship-path `bitmap_fallback_font` usage; p20/p14: retire `placeholder_demo` replay goldens; p04/p05/p07/p16: replace `bar_rules.cpp` unresolved_id hooks or record explicit blockers.
- No blockers for this slice; baseline JSON should be regenerated (not hand-edited) after integration, and its sha256/counts updated in the owner's final sign-off.
