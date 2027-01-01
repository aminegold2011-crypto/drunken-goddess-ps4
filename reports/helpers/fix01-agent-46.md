# fix01 — Boot flow startup sequence, first frame and input mapping parity (P01-E) — helper agent-46

## Summary

Independent HELPER work for `fix01` (owner agent-14), scoped per owner's split in `#fix01` to:
(1) independent original-derived P01-E reference extraction, (2) deterministic before/after
parity verifier, (3) independent review of the owner WIP diff against original evidence.
No core boot code was edited by this helper.

- Reviewed owner WIP: `origin/agent-14/fix01` = `69b3a6400ce3` ("fix01 WIP: boot flow
  order/user-gating/splash/first-frame core + tests on p95 candidate") on top of merge
  `70876dee` (main `46cf8cff` + p95 `a520f1f1`), 24 files changed.
- Baseline `a520f1f1` vs fixed `69b3a640`, same host toolchain, same verifier:
  **baseline 6/34 checks PASS, 28 MISMATCH → fixed 32/34 PASS, 2 MISMATCH**.
  The 2 remaining mismatches are stale committed p89 audit artifacts
  (`analysis/parity/p89_port_traces/*.jsonl`), not boot-flow behavior; owner WIP still
  has stale tests/goldens (details in Residuals).
- All core P01-E host-verifiable behaviors (M1–M7, excluding real MP4 decode M8 and
  PS4 console M9) now match the original-derived contract on state order, user input
  gating, splash presence/timing, first visible frame and p89 input semantics.
- PS4 GNM first presented frame / console timing / gofile crash closure remains
  **BLOCKED (no console hardware)**. Real decoded logo MP4 presentation remains
  **PENDING (`fix09`)**. Host framebuffer sha256 is not comparable to original WARP PNG
  hashes; luma/state band is asserted instead.

## Independent original reference

`tools/ps4/fix01/agent46/extract_original_reference.py` reads only the original game
cache `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\` (exe sha256
`9c657b78...`) and the committed original capture traces/screenshots, and writes
`reports/evidence/fix01/agent46/original_p01e_reference.json` (151,930 B, sha256
`f1082545f8592d26d84a908c047b5c92230b20d9d2baaa40794a860c2ceef9ca`):
p49 trace `472c778e...` (216 rec), a34 trace `22315cab...` (218 rec), procedure-legit
namespace (no iOS material). All 13 p49 screenshots were base64-decoded from the trace
and sha256-verified against trace/sidecars; 5 boot-stage shots match trace pixel stats
at sample_step=2 (`luma=(77R+150G+29B)>>8`, lit `>24`).

| anchor (rel process_launch) | p49 (ms) | a34 (ms) |
|---|---|---|
| black startup → first non-black | 33639 | 35776 |
| Language Select | 34107 (shot 01 luma 8.185; png sha `79c7631a...`) | 36126 (luma 7.226; `bb1cd2eb...`) |
| Legal Notice entered | 41467 (shot 03 luma 6.480) | 42033 (luma 6.497) |
| ENTER dismisses Legal Notice | 43228 | 43844 |
| white Alliance Arts card | 48065 (+4.84 s; luma 248.974; `48a1394c...`) | 48538 (+4.69 s; luma 248.977) |
| boot logo video card | 58909 (+10.84 s white card) | 61601 (+13.06 s) |
| Skip click | 61549 | 65709 |
| Title | 63578 (luma 41.061) | 69052 (luma 39.411) |

Cross-checks: p49 curated golden `p49.boot_title.jsonl` (ENTER@43536, SPACE@98124);
p02 supplementary probes (luma 0.0 @31758, 7.634 @96182, 249.416 @142369, 61.28 @183117,
title ~319104); `boot_config.json` notice timeline 0.5/4.5/0.5 s and logo
40.541667 s = 973 frames @ 24 fps (T_PRERENDER_OP_EN/JP/SC, metadata only in slice).

## Findings

### Before/after verifier results (`verify_fix01_parity.py`)

| group | baseline `a520f1f1` | fixed `69b3a640` |
|---|---|---|
| config contract (`show_splash=true`, `notice_auto_advance=false`, timing bounds) | 0/3 | 3/3 |
| boot_slice fresh + wipe | 3/7 (state order, first visible, gating, splash, ticks fail) | 7/7 |
| boot_harness `first_run` | 1/5 | 5/5 |
| runtime first frame (tick1, first drawn, luma) | 0/3 | 3/3 |
| runtime no-input 900 ticks | 0/1 (auto-advanced to `boot_logo`) | 1/1 (stays `language_select`, 0 saves) |
| runtime scripted gating (1110 ticks) | 0/2 | 2/2 |
| runtime splash dark lead-in + white card | 0/2 | 2/2 |
| p89 audit replays (p49 + p02) | 0/8 + 2/2 stale-check PASS | 8/8 + 0/2 (committed traces stale) |
| **total** | **6/34** | **32/34** |

Fixed observed values (all from `work\fix_run\verify_after\parity_report.json`,
committed as `reports/evidence/fix01/agent46/after_parity_report.json`):

- `data/config/boot_config.json` sha256 `53a3afe542c411ac...` (baseline `79292385...`):
  `show_splash=true`, `notice_auto_advance=false`, `splash_lead_in_seconds=4.0`,
  `splash_seconds=11.5`, `min_loading_seconds=0.05`, `min_input_seconds=0.5`,
  `fade_in/hold/timeout=0.5/4.5/5.5`, `logo_fallback_duration_seconds=40.541667`.
- `boot_slice` fresh: `ticks=3426 simulated_seconds=57.1`, states
  `boot_checks,loading,language_select,boot_notice,splash,boot_logo,title`, trace
  `6a99509ef0ef5430...`, wipe re-run identical (stale sentinel and corrupt
  `SystemData.sav` removed, `ok=true`). Trace: `language_select` enter t3,
  `input_script|language_select|confirm language=en` t33,
  `auto_advance|boot_notice|off` t34, `input_script|boot_notice|confirm` t63,
  `splash` enter t64 `lead_in=4.000000 white=11.500000`, `advance|splash|splash_timeout`
  t993, `boot_logo` t993 `Movie/Logo/T_PRERENDER_OP_EN.mp4`, `logo_finished` t3426
  `elapsed=40.550000`, `title` t3426. Gate `splash=show`.
- `boot_harness --scenario first_run`: `ticks=411`, sequence
  `boot_checks,language_select,boot_notice,splash,boot_logo,title,settings,title`,
  `notice_entered` t31 `auto_advance=false auto_gate_ticks=0`, `notice_skipped` t61
  input `ticks_in_state=30` (no `notice_auto_advanced`), `splash_started` t61
  `lead_in_ticks=240 ticks=930`, `splash_finished` t311 `skipped=true ticks_in_state=250`,
  `logo_started` t311 JP `duration_ticks=2433`, `logo_finished` t341 input skip after
  30 ticks, `title_entered` t341.
- `dg_runtime --ticks 1 --backend software` (960x540): `final_state=loading`, `draws=0`,
  framebuffer `7b1fcc441fd6c251...`, first_visible_* unset. Beat the baseline loading
  card (38 draws, luma 34.612, sha `6085683d...`).
- `dg_runtime --ticks 10`: t1–t2 `loading` draws=0, t3 `language_select` draws=45
  tris=90; `first_visible_state=language_select first_visible_tick=3
  first_visible_draws=45 first_visible_luma=4.688
  first_visible_sha256=ea34c5d2dcfe5172...` (equals final framebuffer). PPM at t10:
  960x540 BT.709 luma 4.691, capture_step2 3.861, lit 0.00603; original shot 01 is
  8.185/7.226 capture_step2 (BT.709 7.901) — same dark band, **not** pixel-identical.
- Scripted gating (`idle 60/press Enter/idle 600/press Enter/idle 120/press Enter/
  idle 240/press Enter/idle 60/press Enter/idle 20`, 1110 ticks): `boot_notice` t61
  with `auto_advance off`, Enter@61 → notice skip t663 → `splash` t663
  (`lead_in=4.000000 white=11.500000`), Enter@785 → `ignored|splash|before_lead_in`,
  Enter@1027 → `skip|splash|input` → `boot_logo` t1027, Enter@1089 → logo skip → `title`
  t1089. Final `title`. (Baseline with the same script reached `gameplay` by t917 with
  zero effective user gating.)
- Splash software frames: lead-in at t224 `state=splash draws=0` PPM luma 0.0 (sha
  `cc43b9f07a741134...`); white card at t354 `state=splash draws=16 tris=32` PPM
  BT.709 luma 247.136, capture_step2 246.242, lit_ratio 1.0 (original shot 04
  capture_step2 248.974, BT.709 249.608).
- p89 audit replays on fixed runtime (`tick_rate=1000`, 2 curated inputs):
  - `p89.port.p49_boot_title`: 43 records, live sha `364e49c79469e5f1...`; t1
    `loading`, t50 `language_select`, ENTER@43537 → `boot.language_selected en` →
    `boot_notice` (`boot.notice_text "A Request from Hell's Bar"`,
    `boot.auto_advance off`), SPACE@98125 → notice skip → `splash` t98125
    (`splash_timing lead_in=4.0 white=11.5`); replay ends at 102399 in splash
    lead-in (`final_state=splash`).
  - `p89.port.p02_full_flow`: ENTER@136525 → `boot_notice`, ENTER@138696 → `splash`,
    splash timeout + logo duration reach `title` at t194737 (timed path, no early
    title before t2 + 56.04 s at 1 kHz), no gameplay started without a New Game
    confirm.

### Independent review of owner diff (`70876dee..69b3a640`)

- `src/gameplay/boot_sequence.{h,cpp}`: `BootContext` gains
  `notice_completed/splash_completed/logo_completed` + `route_to_boot_stage`
  (notice→splash→logo→language_select→title; fresh profile starts at
  `language_select`, returning player at `title`); notice waits for Confirm/Cancel
  and only auto-advances if `notice_auto_advance` is explicitly true; splash has
  4.0 s input-ignoring lead-in then skippable white card; logo skip gated by
  `min_input_seconds`. Matches p49/a34 trace semantics.
- `src/bootslice/boot_slice.cpp`: auto-confirm/navigation replaced with explicit
  `input_script` records after the min-input gate; slice then follows the timed
  splash/logo path (no auto-skip). No `--input tick:event` CLI flag or no-input mode
  (a40 proposed one; non-blocking, slice is a headless tool).
- `src/boot_harness/boot_harness.{h,cpp}`: notice auto-advance only when configured;
  splash phase added between notice and logo; harness tests/goldens updated (7/7 PASS).
- `src/runtime/{runtime_app,app_scene}.{h,cpp}`: runtime tick1/tick2 internal
  `loading` renders black with 0 draws; language_select/notice draw dark text
  screens; splash draws dark lead-in then white Alliance Arts card with Skip label;
  logo draws synthetic card; summary adds `first_visible_*` fields. Input mapping
  files (`src/input/mappings.hpp`, `data/config/input_map.json` semantics) unchanged;
  only regenerated source hashes changed.
- Config JSON/schema/`compile_config_data.py` updated consistently; slice/harness
  goldens updated in the same commit; `tests/test_boot_sequence.cpp` 50/50 PASS.

### Residuals found (none block M1–M7 host parity; owner to close before final)

| id | severity | residual | exact evidence |
|---|---|---|---|
| R1 | medium | stale committed p89 audit traces + `p89_port_vs_original.json` + `reports/tasks/p89.md` numbers | `analysis/parity/p89_port_traces/p89.port.p49_boot_title.jsonl` committed `ba36a83f...` vs live `364e49c7...`; `p89.port.p02_full_flow.jsonl` committed `98948815...` vs live `e8f6f504...`; `p89_port_vs_original.json` embeds both old hashes; `reports/tasks/p89.md` L165/L186/L187 cite old traces/state sequences. Regenerate via `tools/parity_audit/p89_port_compare.py` + update report. |
| R2 | medium | `dg_runtime_app_tests` FAIL (23/26 tests, 11 checks) | `disk_persistence_boot_roundtrip` (4: `boot_flow_persisted`, `boot_title_reached`, `entered_gameplay`, `saves>=2`), `replay_golden_verification` (5: exit 4), `runtime_save_refuses_newer_and_recovers_corrupt` (2: `saves>=2`, `entered_gameplay`). Root cause: tests use a 100-tick `idle 52` + 22×`press confirm` script expecting Title/gameplay under the old auto-advance flow; fixed flow needs ≈57 s simulated (≈3400 ticks @ 60 Hz) and reaches only `splash` by tick 100. Fix tests to use `skip_boot_flow=true` for persistence/gameplay assertions or a long/accelerated scripted flow. |
| R3 | medium | `dg_ps4_runtime_real_flow_tests` FAIL (5 checks) | `tests/ps4_app/test_runtime_real_flow.cpp:204-208,214`: same 100-tick script expecting `boot_flow_persisted/boot_title_reached/entered_gameplay/saves>=2/state=title`. Same root cause as R2. |
| R4 | medium | r07 replay golden `boot_flow` stale | `tests/replay/golden/manifest.json` entry `boot_flow` expects `daa94841...` ticks=94 frames=69 quit=1 renders=62; live `--verify-replay-golden` gives `b629b353...` ticks=97 renders=66 quit=0 plus `live boot flow recording failed: boot flow scenario did not terminate cleanly`, exit 4. Regenerate manifest entry (script must cover the new user-gated flow or run with `skip_boot_flow` for the old assertion). `avsync_manual_scheduler` still passes. |
| R5 | low | host first-frame visual fidelity vs original | host t3–t10 `language_select` PPM is a dark text screen (45 draws, luma 4.69, lit 0.006) vs original shot 01 (luma 8.185, lit 0.068, background art). State/draws/luma-band parity holds; texture/art parity is outside fix01 (real UI backgrounds). Host sha cannot equal original WARP PNG sha. |
| R6 | info | `min_loading_seconds=0.05` keeps 2 black ticks (`loading` t1–t2) before `language_select` t3; original startup is ≈34 s black on WARP (engine startup, not simulated in slice/abbreviated host runtime). Acceptable and documented in verifier band; PS4 GNM timing stays console-pending. |
| R7 | info | boot_slice auto-confirms language_select/notice via internal script after gate (records `input_script`), no `--input` flag / no-input CLI mode; notice slice log gap is 29 ticks (t34→t63) vs harness `ticks_in_state=30`. Harness/runtime are the user-gating authority. |
| M8 | pending | real logo MP4 decode/presentation in boot slice | slice logo is metadata-only (`payload_present=false`), runtime logo card is synthetic; tracked by `fix09`. |
| M9 | BLOCKED | PS4 GNM first presented frame, console boot timing, gofile test-package crash closure | cannot be observed on Windows host; source-derived only. `dg_ps4_entry_real_flow_tests`, `dg_ps4_runtime_entry_flow_tests` pass, but no PS4 hardware evidence exists. BLOCKED without console. |
| M10 | info | official package provenance/staleness | package/release-gate concern, not touched by fix01 diff. |

### Test binaries run on fixed build (`work\fix_build\bin`)

- PASS: `dg_boot_sequence_tests` 50/50, `dg_boot_slice_tests` 12/12,
  `dg_boot_harness_tests` 7/7, `dg_ps4_runtime_engine_tests`,
  `dg_ps4_entry_real_flow_tests`, `dg_ps4_runtime_entry_flow_tests`,
  `dg_ps4_app_tests`.
- FAIL: `dg_runtime_app_tests` (see R2), `dg_ps4_runtime_real_flow_tests` (see R3).
- Baseline `a520f1f1`: all 9 binaries exit 0 (old flow expectations).

## Changes

Added on helper branch `agent-46/help-fix01` (base `a520f1f1`), no core source edits:

- `tools/ps4/fix01/agent46/extract_original_reference.py` — independent original-derived
  P01-E reference extractor (trace parse, base64 screenshot decode/sha verify, pixel
  stats at sample_step=2 + full-frame BT.709, stage/input/timing anchors, p02).
- `tools/ps4/fix01/agent46/verify_fix01_parity.py` — deterministic before/after parity
  verifier (34 checks across config, boot_slice fresh+wipe, harness first_run, runtime
  first frame/tick1/luma, no-input gating, scripted input gating, splash dark/white
  frames, p89 p49+p02 audit replays, committed-trace freshness, optional test binaries).
  `--baseline-report` embeds before→after delta; `--expect-fixed` exits 1 on MISMATCH;
  records non-host items as `pending_items` (never as PASS).
- `reports/evidence/fix01/agent46/original_p01e_reference.json` (151,930 B, sha256
  `f1082545...`).
- `reports/evidence/fix01/agent46/before_parity_report.json` (84,300 B, baseline 6/34).
- `reports/evidence/fix01/agent46/after_parity_report.json` (94,942 B, fixed 32/34).
- `reports/helpers/fix01-agent-46.md` (this report).

## Verification

Commands (Windows, `C:\dgps4-a46`, MSVC 14.44 Release Ninja builds in
`work\fix01_base_build` / `work\fix_build`, worktrees `work\wt_base` /
`work\wt_fix`):

```powershell
# original reference
python -X utf8 repo\tools\ps4\fix01\agent46\extract_original_reference.py
# baseline then fixed
python -X utf8 repo\tools\ps4\fix01\agent46\verify_fix01_parity.py `
  --cand-root work\wt_base --bin-dir work\fix01_base_build\bin `
  --run-dir work\fix_run\verify_before --label before --run-tests
python -X utf8 repo\tools\ps4\fix01\agent46\verify_fix01_parity.py `
  --cand-root work\wt_fix --bin-dir work\fix_build\bin `
  --run-dir work\fix_run\verify_after --label after --expect-fixed --run-tests `
  --baseline-report work\fix_run\verify_before\parity_report.json
```

Results: before 6 PASS / 28 MISMATCH (exit 0, no `--expect-fixed`), after 32 PASS /
2 MISMATCH (`--expect-fixed` exit 1 precisely for R1 committed-trace staleness);
before→after: 28 checks flipped MISMATCH→PASS, 0 behavioral regressions, 2 committed-trace
checks became stale because fixed runtime output legitimately changed (baseline traces
matched because p89 was generated from baseline runtime). Full per-check values in the two
evidence JSONs; key values quoted under Findings.

## Handoff / Next steps

1. Owner agent-14 (or a56 per updated split): regenerate
   `analysis/parity/p89_port_traces/*.jsonl` + `analysis/parity/p89_port_vs_original.json`
   and update `reports/tasks/p89.md` (expected live shas p49 `364e49c7...`, p02
   `e8f6f504...`); then rerun `verify_fix01_parity.py --expect-fixed` → expect 34/34.
2. Fix stale tests/goldens R2/R3/R4 (`tests/runtime_app/test_runtime_app.cpp`,
   `tests/ps4_app/test_runtime_real_flow.cpp`, `tests/replay/golden/manifest.json`)
   to account for user-gated original-like boot flow (use `skip_boot_flow` for
   non-boot tests or long scripted flow), rebuild, rerun all 9 test binaries.
3. Re-run this verifier against any newer `agent-14/fix01` commit (pull worktree,
   rebuild via `work\configure_fix.bat` + `work\build_fix.bat`) before merge; keep
   `--expect-fixed` exit 0 as the helper-side merge gate for P01-E host parity.
4. PS4 GNM first presented frame/timing and gofile test-package crash closure still
   need console evidence (M9 BLOCKED); real logo MP4 decode is fix09 (M8 PENDING).
