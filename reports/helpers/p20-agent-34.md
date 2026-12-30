# p20 helper — independent audit of agent-44/p20 @486a7c4 (build/tests, strict no-placeholder scan, host playthrough coverage, trace schema, parity gate, original goldens)

Agent: agent-34 (review/verify helper on p20; reassigned to p89 at 16:02 UTC when p20 was split into slices). Work is new-files-only against owner head `486a7c44314e754d20c3406ea93e0ad42ccf90a0` (branch `agent-44/p20`, never edited by this helper). Note the 16:05 UTC split: p20 is now narrowed to host full-playthrough core flow + deterministic trace (owner a44, helper a7); original-golden parity p14 is p89, real UI/screenshots is p88, placeholder cleanup is p90. The findings below are direct evidence for those split slices.

## Summary

Independent clean build, ctest, parity harness, strict placeholder scan and host-runtime probe were run against `origin/agent-44/p20` `486a7c44314e754d20c3406ea93e0ad42ccf90a0`.

- Clean Release C++20 Ninja build (`scripts/build_host.ps1 -Clean`) exits 0; ctest **180/180 passed** (56.52 s, log `C:\dgps4-a34\scratch\p20_build_a34.log`, no failed tests).
- p14 parity unit tests: **163 tests OK (skipped=2)**; `run_parity.py gate --manifest tools/parity/goldens/manifest.json --host-smoke` passes (`pass=true`, `host_smoke_ok=true`) but only loads **original: 0, synthetic: 6**; manifest sha256 `5694ad0786955112e5307124fb7086399bec4c2d8bf03a98cfd159087722f637` (unchanged).
- Strict p85 no-placeholder scanner (copied from `origin/agent-2/p85`, sha256 `910d193ea77498c2a10c1d87b32fdb544f3e083b6df2ea240d56787a6f376d8a`) on 486a7c4: **FAIL, blockers=45, warnings=36, findings=81, rules_triggered=10/10, files_scanned=271** (full JSON committed at `analysis/qa/p20_strict_placeholder_scan_486a7c4.json`).
- Host playthrough probe against the freshly built `dg_runtime.exe` (sha256 `52e56f93bf5f7382063a4e58651ad9df9df52d2b290d34b19460d58e0ab15cc4`): committed scenarios only reach **boot, title, gameplay, pause, settings**; **missing: menu, bar_round, search, result, save, load**. The runtime still renders the wave-4 clean-room card shell (`src/runtime/app_scene.cpp::drawStateCard`) through `TextRenderer` + empty `FontStack`, i.e. the embedded 5x7 bitmap fallback font, and does not instantiate the p18 real-asset flow/renderer.
- The host `--jsonl-trace` emitter (`src/runtime/parity_trace.cpp`) output **fails the p14 `dg-parity-trace-v1` schema validator**: 4708 validation errors for `ds4_boot_to_settings` (998 and 228 for the other two scenarios); first errors: header missing required `provenance`, `screens`, `tick_rate`; header unknown fields `backend`, `fixed_dt`. So the host trace cannot currently be validated/diffed by the p14 harness without conversion.
- Agent-1's original-capture goldens (`origin/agent-1/help-p20` @ `b5b265c6`) are schema-valid and reproduce (`import_original_capture.py check` PASS; `test_import_original_capture` all OK), but they are **not merged into 486a7c4** and are reference-only (`gate=false`): no port replay emitter/spec exists for original mouse-coordinate captures.
- Verdict for 486a7c4: build/tests are green, but p20 is **NOT complete**: end-to-end playthrough screens/logic are not wired into `dg_runtime`, the direct JSONL trace is schema-incompatible, strict placeholder scan fails, and original-golden parity is 0 gated originals.

## Findings

### 1. Strict no-placeholder scan (p85 scanner) — FAIL 45 blockers / 36 warnings
Rule totals (all 10 rules triggered, 81 findings on 271 scanned files):
- `W5-UI-PLACEHOLDER-BLOCKS` (blocker, 17): `src/ui/runtime/ui_screen_renderer.cpp` (11), `.h` (5), `src/ui/real/real_screen_renderer.h:48` (1 comment `placeholder_quads = 0`).
- `W5-UI-5X7-FALLBACK` (blocker, 24): `font_stack.cpp` (5), `glyph_atlas.cpp` (3), `ps4/ps4_ui2d_main.cpp` (3), `text_renderer.cpp` (3), `font_stack.h` (2), `bitmap_fallback_font.{h,cpp}` (2), `glyph_atlas.h`, `ui_screen_runtime.h`, `system_fonts.h`, `text_renderer.h`, `ui2d_scene.{h,cpp}`.
- `W5-VIDEO-FFMPEG-DEFAULT-OFF` (blocker, 1): `src/video/CMakeLists.txt`.
- `W5-PS4-BLACKFRAME-SHELL` (blocker, 2): `src/main.cpp`, `src/ps4_app/ps4_runtime_ports.cpp`.
- `W5-PS4-GNM-WIRED` (blocker, 1): `src/ps4_app/ps4_runtime_ports.cpp` (no `BackendKind::Ps4Gcm` selection; selects Software/Null only).
- `W5-VIDEO-DECODE-STUB-FALLBACK` (warning, 4): `src/video/ps4_decode_hook.cpp`.
- `W5-RENDER-STUB-PROTOTYPES` (warning, 6): `src/render/ps4/gnm_backend.cpp` (3), `vulkan_backend.cpp` (3).
- `W5-PLATFORM-WINDOW-STUB` (warning, 4): platform window stubs.
- `W5-REPLAY-PLACEHOLDER-DEMO` (warning, 21): `src/replay` placeholder-demo harness/regression/CLI.
- `W5-GAMEPLAY-UNRESOLVED-HOOKS` (warning, 1): `src/gameplay/bar_rules.cpp:3042` (output pointer reset to empty `string_view` in `rank_parameters`).

Reachability triage for the host playthrough:
- **Reachable and p20-relevant now**: `W5-UI-5X7-FALLBACK` text path (`AppScene` in `src/runtime/app_scene.cpp` constructs `TextRenderer` + empty `FontStack` and draws every state card with it; this is the embedded 5x7 fallback) and the clean-room placeholder cards in `app_scene.cpp` (`drawStateCard` hardcoded panel/rect/text layout for gameplay/pause/settings; boot cards in `runtime_app.cpp::card_for_state`). `src/ui/demo/real_flow_demo.cpp` and `src/ui/real/*` are not referenced from `src/runtime/*` (grep for `real_screen|RealScreen|ui_runtime|UIRuntime|ui::flow|ui::real` in `src/runtime` returns no code uses).
- **Reachable via legacy UI library linked into `dg_runtime`** (`dg_ui` contains legacy + real sources): `ui_screen_renderer.*` placeholder renderer and legacy 5x7 fallback remain compiled into `dg_ui`/`dg_runtime`, even if not called by the current app shell.
- **Not host-playthrough paths (PS4/device or legacy tooling)**: `ps4_runtime_ports.cpp`, `src/main.cpp` PS4 service shell, `src/render/ps4/*`, `src/video/ps4_decode_hook.cpp`, `src/video/CMakeLists.txt` FFmpeg default, `src/replay` placeholder demo, platform window stubs. These still block the strict gate/p85 release but are outside host playthrough acceptance.
- `bar_rules.cpp:3042` is a warning-level hook marker; verify whether any recovered skill rank relies on `unresolved_id` (not investigated further here).

### 2. Host playthrough coverage / real UI not wired
Probe tool: `tools/qa/p20_host_playthrough_probe.py` (new, stdlib-only), report: `analysis/parity/p20_host_playthrough_probe.json`. Command:
`python tools\qa\p20_host_playthrough_probe.py --binary C:\dgps4-a34\build-a34-p20\bin\dg_runtime.exe --repo-root C:\dgps4-a34\wt-p20 --out analysis\parity\p20_host_playthrough_probe.json`

Observed per scenario:
- `ds4_boot_to_settings` (220 ticks): exit 0, final_state `gameplay`, screens `boot, title, gameplay, pause, settings`; raw states `boot_checks → loading → boot_notice → boot_logo → language_select → title → gameplay → pause → settings → pause → gameplay`.
- `keyboard_fast_flow` (44 ticks): exit 0, final_state `gameplay`, screens `boot, title, gameplay, pause, settings`.
- `rng_probe_seed42` (8 ticks): exit 0, final_state `title`, screens `boot, title`.
- Union reached: `boot, title, gameplay, pause, settings`. Missing p20 canonical screens: **menu, bar_round, search, result, save, load** (also no `cutscene`/`video`). `save`/`load` only expose internal `save_event` counters (in-memory save, `save_loads=1`) — not canonical save/load screens; `gameplay` is the clean-room score state (`score += 10` per confirm per agent-35 observation), not a recovered bar round.

### 3. Host JSONL trace fails p14 schema
`--jsonl-trace` output header is `{schema: dg-parity-trace-v1, source: host, synthetic: true, producer: dg_runtime/parity-trace-v1, ...}` without `provenance`, `screens`, `tick_rate`; records use raw state names in `screen` records and `state_transition` records, not the canonical `state` record shape required by `tools/parity/schema.py`. `python tools\parity\run_parity.py validate --trace <trace.jsonl>` returns `INVALID ... header: missing required field 'provenance' (+4707 more)` for the DS4 trace. `schema.validate_trace` reports 4708 / 998 / 228 errors for the three scenarios (samples committed in the probe JSON). Either `parity_trace.cpp` must emit schema-conformant records (canonical screens, `provenance`, `screens`, `tick_rate`, allowed fields only) or p20's trace path must explicitly route through `tools/parity/runner.py::runtime_trace_to_records`; as-is, p20 cannot claim a p14-valid deterministic host trace.

### 4. Original-golden parity (p89 scope)
- Owner 486a7c4 `tools/parity/goldens/manifest.json` still has 6 synthetic entries, 0 original; no `tools/parity/goldens/originals/` directory.
- `origin/agent-1/help-p20` @ `b5b265c6` adds `tools/parity/import_original_capture.py`, 3 original goldens (`p02.full_flow` 27434 B/178 records sha256 `703e81912ecdd89f0ec3b40d59951b27e9955c4edac665a859d1e91dc40cf1a5`; `p49.boot_title` 6920 B/32 records `9a75b14cc32e83e77cf0c5861b39e04c55b860b284355e3ac9beb09263075a23`; `p49.late_flow` 17896 B/106 records `48f97e1d5fc74409dcec77f585befcf23394ae3d072e70a4501e83822e18b745`), pinned original exe sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, all `source: original`, `tick_rate: 1000`. `import_original_capture.py check` reports `RESULT PASS`; `python -m unittest tests.parity.test_import_original_capture -v` passes all tests (see report agent-1).
- They are reference-only (`--no-gate --gate-reason ...`): original captures are mouse-coordinate driven (e.g. `capture.mouse` events at 960x540) while `dg_runtime` scripts use keyboard/pad actions; no port replay spec projects the original trace onto the current host shell, so no real original-vs-port diff has been performed yet. **Do not present these as gated parity.** Next step (p89): merge the ingestion + goldens into the candidate tree, then either (a) map the reachable original boot/title screen subset to a host replay trace and diff truthfully with explicit unreachable-screen gaps, or (b) build the playthrough replay spec/emitter and keep originals un-gated until a real diff exists.

### 5. Agent-33 p18 check (not performed / owned by p88)
`tools/ui/p18_capture_evidence.py check` requires `--out-dir` and `--p02-shots` (and original shots are not present on this VM); p88 owns that diagnosis. ctest includes the p18 UI test binaries and all passed in the 180/180 run above.

## Changes

New files only (helper branch `agent-34/help-p20`, base `origin/main` @4d32e970):
- `tools/qa/p20_host_playthrough_probe.py` — stdlib-only probe that runs a built `dg_runtime` over `tools/parity/scenarios.json` (or built-in fallback), parses `--jsonl-trace`, maps raw states to canonical screens (matching `tools/parity/runner.py::runtime_screen`), reports reached/missing p20 screens, and (when `tools/parity/schema.py` exists) counts p14 schema errors. `--strict` exits 1 when required coverage is incomplete.
- `analysis/parity/p20_host_playthrough_probe.json` — probe evidence for the built 486a7c4 binary (`verdict=INCOMPLETE`, reached `boot,title,gameplay,pause,settings`, missing `menu,bar_round,search,result,save,load`; schema errors 4708/998/228; host binary sha256 pinned).
- `analysis/qa/p20_strict_placeholder_scan_486a7c4.json` — full strict scan JSON (45 blockers, 36 warnings, 81 findings, 271 files, 10/10 rules).
- `reports/helpers/p20-agent-34.md` — this report.

No edits were made to owner files (`tools/parity/*`, goldens, `docs/parity_playthrough.md`, `src/**`, `tests/**`) or other agents' reports.

## Verification

| Check | Command | Observed result |
|---|---|---|
| Clean host build | `pwsh -NoProfile -File scripts\build_host.ps1 -Clean -Config Release -CxxStandard 20 -Generator Ninja -BuildDir C:\dgps4-a34\build-a34-p20` | exit 0, `host build complete`, log `C:\dgps4-a34\scratch\p20_build_a34.log` |
| ctest | run inside build script (`ctest --test-dir ... --output-on-failure --no-tests=error`) | `100% tests passed, 0 tests failed out of 180`, 56.52 s |
| Parity tests | `python -m unittest discover -s tests\parity -p "test_*.py"` (in owner worktree) | `Ran 163 tests ... OK (skipped=2)` in 174.538 s |
| Parity gate | `python tools\parity\run_parity.py gate --manifest tools\parity\goldens\manifest.json --host-smoke --host-binary C:\dgps4-a34\build-a34-p20\bin\dg_runtime.exe --json` | `pass=true`, `host_smoke_ok=true`, `loaded_by_source={original:0, synthetic:6}`, `require_original=false`, manifest sha256 `5694ad07…f637` |
| Host playthrough probe | `python tools\qa\p20_host_playthrough_probe.py --binary ... --repo-root C:\dgps4-a34\wt-p20 --out analysis\parity\p20_host_playthrough_probe.json` | `INCOMPLETE`; reached `boot,title,gameplay,pause,settings`; missing `menu,bar_round,search,result,save,load`; 3/3 scenarios exit 0 |
| Trace schema validation | `python tools\parity\run_parity.py validate --trace <ds4 trace>` | `INVALID ... missing required field 'provenance' (+4707 more)`; probe records 4708 errors |
| Strict placeholder scan | `python C:\dgps4-a34\scratch\check_wave5_no_placeholders.py --repo C:\dgps4-a34\wt-p20 --json C:\dgps4-a34\scratch\p20_placeholder_scan.json` | exit 0 scanner; `status=FAIL, blockers=45, warnings=36, findings=81, rules=10/10, files_scanned=271` |
| Original golden ingestion (agent-1 branch) | `python tools\parity\import_original_capture.py check`; `python -m unittest tests.parity.test_import_original_capture -v` in `wt-a1` @b5b265c6 | `RESULT PASS` for 3 goldens; all unit tests OK |
| Probe tool syntax | `python -m py_compile tools\qa\p20_host_playthrough_probe.py` | OK |

Not verified here: p18 capture evidence (requires original p02 screenshots / p88 scope), PS4 device paths, original-exe runtime execution (no `C:\dgps4-cache\original` on this VM), and any owner commits after `486a7c4` (none pushed at audit time 16:07 UTC; `git ls-remote` showed `agent-44/p20` still at `486a7c44314e754d20c3406ea93e0ad42ccf90a0`).

## Handoff / Next steps

1. **Owner a44 / helper a7 (p20 core flow + trace)**:
   - Wire the recovered modules (EventScript/bar runtime/search/scoring/session/persistence/real UI flow) into `dg_runtime` states so the canonical screens `menu → bar_round → search → result → save/load` are actually reached and traced; do not keep the clean-room `app_scene.cpp::drawStateCard` shell with the 5x7 fallback font as the playthrough renderer.
   - Fix `parity_trace.cpp` JSONL output to validate with `tools/parity/schema.py` (or emit via `runtime_trace_to_records`) so p14 diff/validate can consume the playthrough trace; current output is invalid (4708 errors).
   - Re-run `tools/qa/p20_host_playthrough_probe.py --strict` after wiring; expected missing list empty.
2. **p89 (agent-34, next assignment)**: merge agent-1 original-capture ingestion + goldens (`origin/agent-1/help-p20` @b5b265c6) into candidate tree; `gate --require-original` with host-smoke; attempt a truthful original-vs-port comparison on reachable screens, recording pass/fail deltas and explicit unreachable gaps; report at `reports/tasks/p89.md`.
3. **p90 (agent-12)**: 45 strict blockers / 36 warnings listed above; reachable host-path items first (`app_scene` 5x7 fallback/cards, legacy `ui_screen_renderer`), PS4-pending items tracked as explicit blockers rather than claimed done.
4. **p88 (agent-33)**: p18 `p18_capture_evidence.py check` mismatch diagnosis and original-vs-port screenshot pairs (not duplicated here).
