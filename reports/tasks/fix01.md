# fix01 — Fix boot flow startup sequence, first frame and input mapping parity (P01-E)

## Summary

Owner agent-14 fixed the boot-flow startup parity mismatches reported by par01/P01-E
(agent-50) and the follow-up helper audit (agent-46). The port's boot flow now matches the
observed original Windows/WARP behavior (p49 primary, a34 replicate, p02 corroboration) on
host-verifiable behavior:

- State order: `boot_checks -> loading -> language_select -> boot_notice -> splash ->
  boot_logo -> title` (fresh launch); returned profiles with a saved language skip Language
  Select; `ShouldPlayBootFlow=false` goes straight to Title.
- Legal Notice waits for user Confirm/Cancel and never auto-advances (`notice_auto_advance=false`,
  `hold_seconds` is opt-in only); the old 0.75 s auto-advance and 0.5 s timeout are gone.
- Language Select never auto-confirms; it waits for explicit user input and saves the chosen
  language on confirm.
- Alliance Arts splash is enabled (`show_splash=true`) and placed after Legal Notice, before the
  localized logo movie: 4.0 s dark lead-in (input ignored) then 11.5 s white card (skippable
  after lead-in). Timings are bounded by the original p49/a34 captures.
- First visible host frame is Language Select (`dg_runtime` tick 1-2 `loading` draws 0 black,
  tick 3 `language_select` draws 45); the old loading card (38 draws, luma 34.6) is gone.
- p89 audit replay input mapping: ENTER@43537 now dismisses Language Select into Legal Notice
  (as in the original), SPACE@98125 advances Legal Notice into splash; the replay no longer
  reaches Title early or starts unrequested gameplay.

Host verification: **ctest 198/198 PASS**, `compile_config_data.py --check` OK, independent
agent-46 verifier **34/34 PASS / 0 MISMATCH** (before/after: 28 checks flipped MISMATCH->PASS,
0 regressed). Real decoded logo MP4 presentation stays **PENDING (M8/fix09)** and PS4 GNM
first presented frame / console timing / gofile crash closure stays **BLOCKED without PS4
hardware (M9)**; those are not claimed as PASS.

## Findings

### Original reference (from `reports/evidence/fix01/agent46/original_p01e_reference.json`, sha256 `f1082545f8592d26d84a908c047b5c92230b20d9d2baaa40794a860c2ceef9ca`)

Original exe sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`
(151,393,064 B, verified in cache); p49 trace `472c778e...` (216 rec), a34 trace `22315cab...`
(218 rec), 13 p49 screenshots decoded/verified.

| Stage (ms rel process_launch, Windows WARP) | p49 | a34 |
|---|---:|---:|
| black startup -> first non-black | 33639 | 35776 |
| Language Select (first visible frame) | 34107 (shot luma 8.185) | 36126 (luma 7.226) |
| Legal Notice | 41467 | 42033 |
| ENTER dismisses Legal Notice | 43228 | 43844 |
| white Alliance Arts card | 48065 (+4.84 s) | 48538 (+4.69 s) |
| boot logo video card | 58909 (+10.84 s white) | 61601 (+13.06 s) |
| Skip click | 61549 | 65709 |
| Title | 63578 | 69052 |

`WB_Boot Start_INST` export-41 timeline: 0.5 s fade-in + 4.5 s hold + 0.5 s fade-out = 5.5 s;
logo containers `T_PRERENDER_OP_EN/JP/SC.mp4` are 40.541667 s (2433 ticks at 60 Hz).

### P01-E mismatch closure (M1–M10)

| ID | Mismatch (before at `a520f1f1`) | Status | Fix / evidence |
|---|---|---|---|
| M1 | Wrong state order in all three host paths (slice `boot_checks,loading,boot_notice,boot_logo,language_select,title`; harness ordered differently; runtime `loading,boot_notice,boot_logo,language_select,title`) | **FIXED** | `BootFlow` routes loading -> LanguageSelect (if needed) -> `route_to_boot_stage` notice -> splash -> logo -> title; harness/slice/runtime aligned. Slice fresh states `boot_checks,loading,language_select,boot_notice,splash,boot_logo,title` (3426 ticks); harness `first_run` `boot_checks,language_select,boot_notice,splash,boot_logo,title,settings,title` (411 ticks); runtime gating timeline `loading@3 -> language_select@61 -> boot_notice@663 -> splash@1027 -> boot_logo@1089 -> title`. |
| M2 | Alliance Arts splash missing (`show_splash=false`) | **FIXED** | `show_splash=true`, `splash_skippable=true`, `splash_lead_in_seconds=4.0`, `splash_seconds=11.5` in `data/config/boot_config.json` (sha256 `28488421bcc3adad8f5bd5a74fb04273ee6ecf1d9340ccfc4c6a9cd804f4680c`, 44,779 B); splash phase runs after Legal Notice in slice/harness/runtime; `--skip-splash` bypasses it (slice 2496 ticks). Runtime splash lead-in frame luma 0.0 (draws 0) and white card luma 247.136, lit_ratio 1.0. |
| M3 | Legal Notice auto-advances in 0.75 s instead of waiting for ENTER | **FIXED** | `notice_auto_advance=false`; `NoticeState` has no forced timeout when disabled; notice waits for user Confirm/Cancel after `min_input_seconds=0.5` (30 ticks); timing `fade_in/hold/timeout=0.5/4.5/5.5`. No-input runtime 900 ticks stays `language_select`, 0 saves; scripted Enter@61 skips notice at t663 (`auto_advance off`). |
| M4 | Language Select auto-confirmed itself with no input | **FIXED** | Slice auto-confirm removed; Language Select requires explicit Confirm (records `input_script`, not implicit); runtime stays `language_select` for 900 idle ticks; language saved on confirm (`save language=en` t61). |
| M5 | Title timing / interaction budget (Title reached with zero input in 41.37 s) | **FIXED (host contract)** | Title is only reachable after user Confirm on Language Select + Notice, splash (skippable only after 4.0 s lead-in), and logo finish/skip; fresh slice takes 3426 simulated ticks (57.1 s incl. 15.5 s splash and 40.55 s logo) with scripted user confirms. Host simulated fixed-step time is not compared to original WARP wall latency (documented limitation). |
| M6 | First rendered host frame was `loading` card (38 draws, luma 34.6) | **FIXED (host)** | `dg_runtime --ticks 1`: `final_state=loading`, draws 0, PPM luma 0.0, sha `cc43b9f0...`; `--ticks 10`: tick 3 first drawn `language_select` 45 draws / 90 tris, `first_visible_luma=4.688`, framebuffer sha `ea34c5d2...` (dark band matches original shot 01 luma 8.185/7.226; host sha is not comparable to WARP PNG sha). |
| M7 | p89 replay input-to-state mapping wrong (ENTER consumed by language select -> title, SPACE started NewGame) | **FIXED** | Regenerated `analysis/parity/p89_port_traces/{p89.port.p49_boot_title,p89.port.p02_full_flow}.jsonl` + `analysis/parity/p89_port_vs_original.json`: p49 (sha `364e49c7...`) first visible `language_select@50`, ENTER@43537 -> `boot_notice`, SPACE@98125 -> `splash`, final `splash` at 102399; p02 (sha `e8f6f504...`) ENTER@136525 -> notice, ENTER@138696 -> splash, full timed path reaches `title`@194737, no unrequested gameplay. |
| M8 | Logo movie payload placeholder / real decode absent | **PENDING (fix09)** | Slice/runtime logo is metadata duration only (`payload_present=false`, 2433 ticks synthetic card); real `T_PRERENDER_OP_*` MP4 decode belongs to `fix09`. Not claimed as fixed. |
| M9 | PS4 GNM first presented frame / console timing / gofile crash closure | **BLOCKED (no PS4 hardware)** | Host Windows-only; PS4 entry/real-flow tests pass (`dg_ps4_entry_real_flow_tests`, `dg_ps4_runtime_entry_flow_tests`, `dg_ps4_runtime_real_flow_tests`), source-derived wiring only. Requires console measurement; not claimed as PASS. |
| M10 | Official package provenance/staleness | **OPEN (out of scope)** | Package/release-gate concern; not touched by this branch. |

### Helper findings resolved

- **R1 stale p89 audit artifacts**: traces + `p89_port_vs_original.json` regenerated in this
  branch (hashes above); `reports/tasks/p89.md` still quotes the old trace hashes and was left
  untouched (other task's report; see Handoff).
- **R2/R3 stale runtime tests** (`dg_runtime_app_tests`, `dg_ps4_runtime_real_flow_tests`):
  updated to use `skip_boot_flow` for non-boot persistence/gameplay assertions or the new
  user-gated flow; both now pass (and replay golden updated).
- **R4 stale r07 replay golden `boot_flow`**: regenerated
  `tests/replay/golden/boot_flow.replay.json` + `manifest.json`; replay CLI/regression tests pass.
- **Agent-57 non-English notice trace text**: `boot_slice.cpp` now refreshes
  `BootContext.notice_text` from the localized displayed notice/screen, so a `ja` replay records
  the Japanese Legal Notice in the trace/summary (asserted in `tests/bootslice/test_boot_slice.cpp`,
  and English text is no longer present in the `ja` trace).
- **Stale documentation**: `docs/formats/config_data.md`, `docs/gameplay/boot_state_machine.md`
  and `docs/gameplay/boot_host_harness.md` updated for the fix01 order, config flags/timings and
  remaining limitations.

## Changes

Core (owner WIP commits `69b3a640` + `10977672` on `agent-14/fix01`, on top of p95 candidate
`a520f1f1` + `origin/main 46cf8cff` merge `70876dee`):

- `src/gameplay/boot_sequence.{h,cpp}`: new order/gating; `route_to_boot_stage`; notice user-gated
  (no auto-advance unless opt-in `hold_seconds`); splash after notice with lead-in input gate and
  timeout `lead_in + splash_seconds`; Language Select routes through boot stages; logo completion
  saves `has_played_boot_flow` then routes to Title; splash/logo/language selection fields in
  `BootContext`.
- `src/bootslice/boot_slice.cpp`, `src/bootslice/boot_slice_main.cpp`: explicit user-gated input
  script instead of auto-confirm; localized `notice_text` context refresh; splash timing trace;
  `--skip-splash`/fresh wipe/replay behavior; corrected `--replay-boot-flow` help text.
- `src/boot_harness/boot_harness.{h,cpp}` + `data/config/boot_harness_scenarios.json`: splash
  phase, user-gated notice, updated scenarios/goldens.
- `src/runtime/{runtime_app,app_scene}.{h,cpp}`: loading/checks draw nothing (black), first
  visible frame Language Select, splash renderers (dark lead-in / white Alliance Arts card),
  user-gated input mapping, `first_visible_*` summary fields.
- `data/config/boot_config.json`, schema/index/compiled fragment, `tools/assets/compile_config_data.py`:
  `show_splash=true`, `notice_auto_advance=false`, timings `0.5/4.5/0.5`, splash `4.0/11.5`,
  `timeout=5.5`.
- `src/playthrough/playthrough.cpp`: dynamic boot tick base for playthrough timing.
- `src/replay/src/harness.cpp`, `tests/replay/*`: boot-flow replay golden/manifest regenerated.
- Tests/goldens: `tests/test_boot_sequence.cpp` (50/50), `tests/bootslice/test_boot_slice.cpp`
  (14/14 incl. skip-splash, fresh wipe, ja trace localization; agent-57 additions),
  `tests/boot_harness/*` (7/7 + 3 CLI goldens), `tests/runtime_app/test_runtime_app.cpp`,
  `tests/ps4_app/test_runtime_real_flow.cpp`, `tests/loc_ui/test_loc_ui.cpp`,
  `tests/persistence/test_persistence.cpp`, `tests/assets/test_compile_config_data.py`,
  `tests/playthrough/CMakeLists.txt`, `tests/replay/*`.
- `analysis/parity/p89_port_traces/*.jsonl`, `analysis/parity/p89_port_vs_original.json`,
  `tools/parity_audit/p89_port_compare.py`: regenerated traces and audit JSON.
- Helper deliverables included: `tools/ps4/fix01/agent46/{extract_original_reference,verify_fix01_parity}.py`,
  `reports/evidence/fix01/agent46/*`, `reports/helpers/fix01-agent-46.md`,
  `reports/evidence/fix01/agent-57/*`, `reports/helpers/fix01-agent-57.md`.
- Docs updated: `docs/formats/config_data.md`, `docs/gameplay/boot_state_machine.md`,
  `docs/gameplay/boot_host_harness.md`.
- Evidence: `reports/evidence/fix01/owner/{after_10977672_parity_report.json,ctest_198_of_198.txt,verifier_34_of_34.txt}`.

No original game binaries/media, tokens or secrets were committed; no pushes to `main`.

## Verification

All commands below were run on `C:\dgps4-a14` (Windows, MSVC 14.44 Release Ninja build tree
`work\build`, repo `C:\dgps4-a14\repo` at `10977672` + docs/report commit).

1. Build:
   `cmd /c "VsDevCmd.bat -arch=x64 -host_arch=x64 && cmake --build C:\dgps4-a14\work\build -j 8"`
   -> `ninja: no work to do.` after full 660-step compile, rc 0.
2. Tests: `ctest --test-dir C:\dgps4-a14\work\build -j 8 --output-on-failure`
   -> **100% tests passed, 0 tests failed out of 198** (35.89 s; log
   `reports/evidence/fix01/owner/ctest_198_of_198.txt`).
3. Config compile check: `python tools\assets\compile_config_data.py --check`
   -> `OK: 7 outputs match compiled bytes (5 payloads + index + fragment)`, rc 0.
4. Independent parity verifier:
   ```
   python -X utf8 tools\ps4\fix01\agent46\verify_fix01_parity.py `
     --cand-root C:\dgps4-a14\repo --bin-dir C:\dgps4-a14\work\build\bin `
     --run-dir C:\dgps4-a14\work\fix01_verify_20270101 --label after `
     --expect-fixed --run-tests `
     --baseline-report reports\evidence\fix01\agent46\before_parity_report.json
   ```
   -> `label=after git_head=10977672dec1 checks=34 PASS=34 MISMATCH=0`,
   `before_after: fixed=28 still_mismatch=0 regressed=0`, all 9 test binaries exit 0
   (`dg_boot_sequence_tests`, `dg_boot_slice_tests`, `dg_boot_harness_tests`,
   `dg_runtime_app_tests`, `dg_ps4_runtime_engine_tests`, `dg_ps4_entry_real_flow_tests`,
   `dg_ps4_runtime_entry_flow_tests`, `dg_ps4_app_tests`, `dg_ps4_runtime_real_flow_tests`).
   Report committed at `reports/evidence/fix01/owner/after_10977672_parity_report.json`
   (93,886 B sha256 `69968b0acbb83dea80a18ccb4ef4a9299228f10bae0397ad43a3ac9157f9bf67`).
   Re-run after delivery at commit `d66e2f7e7efd` (same verifier/options, run dir
   `work\fix01_verify_d66e2f7e`): `label=after git_head=d66e2f7e7efd checks=34 PASS=34
   MISMATCH=0`, `before_after: fixed=28 still_mismatch=0 regressed=0`, all 9 test binaries exit 0;
   committed as `reports/evidence/fix01/owner/after_final_parity_report.json` (93,886 B sha256
   `195be637b600fe6c3940bcda244e92184039da8301cbd0b08811f6838aad2e08`) with log
   `verifier_final_34_of_34.txt`.
5. Boot slice fresh + wipe (`dg_boot_slice_cli --repo-root repo --output-dir ... --fresh
   --verify-golden tests\bootslice\golden\boot_slice_golden.txt`):
   `ok=true reached_title=true final_phase=title
   entered_states=boot_checks,loading,language_select,boot_notice,splash,boot_logo,title
   ticks=3426 trace_lines=41 trace_hash=db37db741590fb91 assets_loaded=12/12
   logo_uri=Movie/Logo/T_PRERENDER_OP_EN.mp4 save_mode=persistence save_writes=2`;
   wipe run byte-identical trace sha `6a99509ef0ef5430d8b001a4fd96259fe0e5b042d18897441edab0ae3af69ff5`,
   golden emitted == committed (319 keys, 11,768 B sha256
   `441950798350c790ee66e2480590b03ead914ffe071efedabe5c5c1aeb197797`).
6. Boot harness (`dg_boot_harness_cli --repo-root repo --output-dir ... --scenario <s> --fresh`):
   - `first_run`: `result=quit ok=true final_state=title ticks=411 last_tick=410 records=137
     trace_sha256=f5ea74208825edb22ae446ade9c3fa448651029f4c20b6c9de876cf9f790a1bf`;
     notice entered t31 `auto_advance=false`, skipped t61 (30 ticks); splash t61
     `lead_in_ticks=240 ticks=930`, skipped t311; JP logo t311, skipped t341; Title ja t341.
   - `replay_boot_flow`: `ticks=3471 records=124
     trace_sha256=4d923ea6de05444dd00d2a19eca446c5d853af8f0d9d78f3129826b19417e0de`;
     notice skipped t41; splash full timed 930 ticks to t971; EN logo `media_end` play t971,
     finish t3404 (2433 ticks = 40.541667 s); Title/Continue/gameplay/pause/settings/return_to_title.
   - `returning_player`: `ticks=99 records=113
     trace_sha256=d54cf515eec5d2a26bb6f98f0282e8c11a4891ed92d6a4d38c5c29e083b2ab68`;
     sequence `boot_checks,title,settings,title` (no boot flow), system save 172 B sha
     `42abffa3...`, settings save 1144 B sha `362b2224...`.
7. Runtime probes (`dg_runtime --backend software --width 960 --height 540`):
   - `--ticks 1`: `final_state=loading`, summary_render draws 0, framebuffer sha
     `7b1fcc441fd6c2518b2a0f818b1982eba6287d23712be4a8c7c51e4b281f719b`, PPM luma 0.0,
     `first_visible_state=-`.
   - `--ticks 10`: t3 first drawn `language_select` 45 draws/90 tris, `first_visible_luma=4.688`
     sha `ea34c5d2dcfe5172dfb552fabf799ef584f990ccaee078d35531075cea3a33db`.
   - no-input 900 ticks: `final_state=language_select`, `boot_save_writes=0`, `boot_trace_hash=f7019a486822a6da`.
   - scripted gating 1110 ticks (idle 60/Enter/idle 600/Enter/idle 120/Enter/idle 240/Enter/
     idle 60/Enter/idle 20): `final_state=title boot_trace_hash=51619982b8bcc037`; Enter@61 ->
     notice skip t663, Enter@785 ignored (splash before lead-in), Enter@1027 -> logo, Enter@1089 -> Title.
   - splash dark t224: `draws=0`, PPM luma 0.0 sha `cc43b9f07a741134...`; white t354:
     `draws=16 tris=32`, PPM BT.709 luma 247.136, lit_ratio 1.0.
8. p89 replays at 1 kHz: p49 trace sha `364e49c79469e5f1f3c810b103991b60cdf3dfff21c3dcc10b012bb589a080b6`
   (43 rec; `loading@1 -> language_select@50 -> boot_notice@43537 -> splash@98125`, final splash);
   p02 trace sha `e8f6f504c00463f23a2c1c3467a58c2e966d387daf1ce22a5fdfe73ae5b51194`
   (final title@194737); committed traces match live output (`committed_current=true`).

## Handoff / Next steps

- `fix09`: implement real decoded `T_PRERENDER_OP_{EN,JP,SC}.mp4` logo playback and splice it into
  the boot logo state (M8 PENDING); host logo today is metadata duration only.
- PS4 console/CI owner: measure the first presented GNM frame, boot wall time and gofile crash
  closure on real PS4 hardware (M9 BLOCKED; needs console evidence, cannot be closed on host).
- p89 report owner: `reports/tasks/p89.md` lines 165/186/187 still quote old port trace hashes
  (`ba36a83f...`/`98948815...`); update them to the regenerated committed traces
  (`364e49c7...`/`e8f6f504...`) and `analysis/parity/p89_port_vs_original.json` (not edited here
  because it is another task's report).
- par01 owner: re-run P01-E comparison against this branch/merge and update the par01 row; M1–M7
  host parity fixed here, M8 pending fix09, M9 console-blocked, M10 package provenance remains open.
- Host first-frame visual fidelity (R5): host Language Select frame is a dark text screen
  (luma 4.688) vs original captured UI background art (luma ~7–8); real UI texture/background
  rendering is outside fix01 scope.
