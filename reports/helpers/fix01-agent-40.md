# fix01 — Boot flow startup sequence, first frame and input mapping parity (P01-E) — helper agent-40

## Summary

Helper work on branch `agent-40/help-fix01`, based on owner WIP2
`agent-14/fix01` @ `10977672` (which supersedes the 69b3a640 WIP I first
reviewed). Scope per owner split: independent original-vs-port review, config
generator provenance/determinism tests, and concrete mismatch fixes outside the
owner-locked core files (`src/gameplay/boot_sequence.{h,cpp}`,
`data/config/boot_config.json` generators/body, `src/bootslice/boot_slice.cpp`).

Delivered on top of `10977672`:

1. **Real localization bug found and fixed in the host runtime**
   (`src/runtime/runtime_app.cpp`): after selecting a non-initial language at
   LanguageSelect (e.g. `en` -> `ja`), BootFlow's `ctx.notice_text` stayed in
   the startup language, so the Legal Notice card title and the runtime
   `notice_text` trace row stayed English while the original localizes
   `WB_Boot` `SYS_ATTENTION_010/020` to the selected UI language. Fixed with
   the existing `BootCallbacks::on_phase_entered` bridge (same pattern as
   owner's boot-slice trace fix) plus regression test
   `runtime_notice_text_follows_selected_language`.
2. **Config generator determinism regression test** added to
   `tests/assets/test_compile_config_data.py` (compile twice + `--check`,
   byte-identical outputs, no `generated_at`/`timestamp`, no absolute checkout
   path).
3. **Stale fix01 docs corrected**: `docs/formats/config_data.md`,
   `docs/gameplay/boot_state_machine.md`, `docs/gameplay/boot_host_harness.md`
   (a57's stale-default findings; boot-slice `notice_text` trace fix from
   owner WIP2 was already present and is verified).
4. **Independent reproduction of owner WIP2**: full host ctest **198/198 PASS**,
   a46 parity verifier **34/34 PASS** (`MISMATCH=0`), config `--check` OK and
   **33/33** config tests PASS.

No locked core file was modified. Residuals remain truthful: **M8** (real MP4
logo decode/presentation) is PENDING in `fix09`; **M9** (PS4 GNM first
presented frame / console timing / gofile test-package crash closure and PS4
`RuntimeEngine` boot wiring) is **BLOCKED without PS4 hardware** (concrete
host-only PS4 wiring gaps are listed below); **M10** (package
provenance/staleness) is informational and untouched here.

## Findings

### Owner WIP2 `10977672` verification (independent rebuild)

- Build: MSVC 19.44 (`cl.exe` 14.44.35207, VS 2022 Enterprise) / CMake 3.31.6
  / Ninja Release in `work/fix01-a40/build-repo` against `repo` @ `10977672`
  (clean full configure earlier at 69b3a640, incremental rebuild after
  rebase).
- Full host ctest on owner `10977672`: `100% tests passed, 0 tests failed out
  of 198` (`work/fix01-a40/ctest_10977672.log`). This confirms the owner's
  claimed 198/198 and closes the stale-test findings from a46/a56/a57:
  `dg_loc_ui`, `dg_replay_*`, `dg_runtime_app_tests`,
  `dg_ps4_runtime_real_flow_tests`, `dg_persistence_tests`,
  `dg_playthrough_*` all pass.
- Independent parity verifier (a46 tool, run from my extraction):
  `checks=34 PASS=34 MISMATCH=0`, report
  `work/fix01-a40/verify_10977672/parity_report.json` 85,911 B sha256
  `8ac5b7e8b30dc1ae333d3401c3ed6867e5ff99d6ddefb01bd151451be59b25ae`.
  This confirms a46's two prior MISMATCH items are resolved by WIP2:
  committed p89 traces now current
  (`analysis/parity/p89_port_traces/p89.port.p49_boot_title.jsonl` 6,853 B
  sha256 `364e49c79469e5f1f3c810b103991b60cdf3dfff21c3dcc10b012bb589a080b6`;
  `analysis/parity/p89_port_traces/p89.port.p02_full_flow.jsonl` 8,815 B
  sha256 `e8f6f504c00463f23a2c1c3467a58c2e966d387daf1ce22a5fdfe73ae5b51194`,
  re-hashed on disk).
- `analysis/parity/p89_port_vs_original.json` was regenerated truthfully:
  verdict still `ORIGINAL_PARITY_GAP` (0/6 exact or runtime-profile diffs, 0/6
  semantic matches, no port screenshots), host binary recorded as
  `dg_runtime.exe` 2,010,624 B sha256
  `38fdd184c8a7d4dadd793cbafbe2e56a3ffd4107d66156e9f5f7316ce1558289`, and
  blocker text updated to say the keyboard-only original goldens lack the
  Language Select click / splash-skip click. No rubber-stamped PASS.
- Replay golden update reviewed: `src/replay/src/harness.cpp` now drives the
  full user-gated fresh flow (language_select Confirm, early notice Confirm
  ignored, >5.5 s wait, early splash Confirm ignored during 4 s lead-in,
  splash skip, logo skip, Title); regenerated golden
  `tests/replay/golden/boot_flow.replay.json` has `expected_trace_hash`
  `c98739e891b8a8738a7ab12618994b55dc4751f6d2c97bcf9c4e6e7f14c12d07`,
  frames=132, ticks=695, renders=125, quit=1; ctest replay/regression/CLI pass
  and `dg_replay_cli` re-records this hash live. Test updates replace old
  values with the new live-recorded ones, not weaker assertions.
- `src/playthrough/playthrough.cpp` stage tick bases now derive from
  `harness_last_tick` (no hard-coded 2550), and `tests/playthrough/CMakeLists.txt`
  expects `records=740 body_records=738`; `dg_playthrough_tests` and
  `dg_playthrough_cli` pass.
- Config outputs: owner regenerated
  `analysis/config/config_fragment.json`, `data/config/boot_config.json`,
  `data/config/index.json`; `compile_config_data.py --check` reports
  `OK: 7 outputs match compiled bytes (5 payloads + index + fragment)`.
  On 69b3a640 I had independently regenerated the same three JSON files from
  the new `src/gameplay/boot_sequence.cpp` (54,535 B sha256 `701ca12c...` vs
  stale provenance 54,162 B `13217776...`); the owner WIP2 bytes are identical
  to my regeneration (only my extra determinism test differs).

### NEW BUG (fixed on helper branch): runtime Legal Notice not localized after non-initial language selection

- Root cause: `dg::loc_ui::configure_boot_runtime()` seeds
  `BootOptions.notice_text` once for the initial language; `BootFlow` copies it
  into `BootContext::notice_text` and never refreshes it when
  `callbacks.apply_language` selects another language. `boot_slice.cpp` WIP2
  hot-fixes this via `callbacks.on_phase_entered` (setting `c.notice_text`
  before `NoticeState` records it), but `src/runtime/runtime_app.cpp` only set
  `make_boot_callbacks(loc)` without `on_phase_entered`, and
  `card_for_state()` renders `first_line(ctx->notice_text)` for the notice.
- Reproduction before fix (built from owner `10977672`, commands in
  Verification): fresh run, script `idle 4 / press right / idle 1 / press
  confirm / idle 2` selects `ja` (`language_selected|language_select|ja`) and
  enters `boot_notice`, but trace row 16 is
  `notice_text|boot_notice|text=A Request from Hell's Bar` (English) and the
  software framebuffer at the notice differs from the `en` run only in rows
  123..131, x 142..177 (the `LANG en` vs `LANG ja` line), i.e. the notice
  heading itself is pixel-identical English text instead of the Japanese
  `SYS_ATTENTION_010` heading `地獄のバーからのお願い`.
- Fix: in `src/runtime/runtime_app.cpp` (only when `loc_loaded`), install
  `callbacks.on_phase_entered` that mirrors `active_language_code` into the
  localization runtime when it differs (covers saved-language Checks path
  too) and, on entering `BootPhase::Notice`, re-resolves
  `boot_cfg.notice_heading_key`/`notice_body_key` for
  `loc.selected_language()` and updates `c.notice_text`. This runs after
  `enter_phase` invokes the callback and before `NoticeState::on_enter` records
  `notice_text`, so both trace and rendered card are localized. When the
  localization data root is absent, callbacks are not installed and the
  previous fallback behavior is unchanged.
- After fix: same script trace row is
  `notice_text|boot_notice|text=地獄のバーからのお願い` (UTF-8 bytes
  `e5 9c b0 e7 8d 84 e3 81 ae ...`), `trace_sha256`
  `48010e53d33f6ca06d32214b7a3d5152d57ef52f9871904bd75c1bb22619a2bf`;
  regression test `runtime_notice_text_follows_selected_language` PASS and all
  27 `dg_runtime_app_tests` pass.

### Residual mismatches / review notes (not hidden, not fixed here)

| Item | Status on helper branch | Evidence / next step |
| --- | --- | --- |
| M8 real logo MP4 decode/presentation | PENDING (`fix09`) | boot slice logo is metadata-only (`payload_present=false`); runtime logo card is synthetic host stand-in. Not claimed fixed. |
| M9 PS4 GNM first presented frame, console timing, gofile crash closure | **BLOCKED** (no PS4 hardware) | Host-only RDP; host tests pass (`dg_ps4_*` in ctest) but no console evidence. |
| M9 PS4 `RuntimeEngine` boot wiring | OPEN owner follow-up | `src/ps4_app/runtime_engine.h:159` still defaults `skip_splash = true` (PS4 `ps4_entry.cpp` never overrides it), and `src/ps4_app/runtime_engine.cpp:646-662` calls `run_boot_slice` with `fresh=false`, `use_persistence_save=false` and no `select_language`, so the PS4 engine path uses the boot slice's scripted `input_script` confirms + in-memory save instead of persisted language/boot-flow and external input. Needs PS4-side wiring (and cannot be console-verified here). |
| M10 package provenance/staleness | info | Release/package concern outside fix01 code. |
| Host first-frame luma not pixel-identical | Known residual (a46 R5) | verifier band checks PASS; port luma 4.69 vs original 8.19/7.23 dark-band and 247.1 vs 249.0 white card; never claimed pixel-identical. |
| `boot_state_machine.md` historical evidence table rows | Partially documented | Added fix01 order banner + updated state graph/timing/splash notes; older b15 evidence rows that mention pre-fix01 order are explicitly marked superseded, not deleted (history). |
| `--input` flag on boot slice CLI | Not added (owner core locked) | a57 relies on replay/select-language paths; no CLI `--input` exists. |

## Changes (branch `agent-40/help-fix01`, based on `10977672`)

- `src/runtime/runtime_app.cpp`: install `callbacks.on_phase_entered` in the
  `loc_loaded` branch after `make_boot_callbacks(loc)` to re-sync the
  localization runtime language and re-resolve the notice heading/body into
  `BootContext::notice_text` on Notice entry.
- `tests/runtime_app/test_runtime_app.cpp`: new
  `DG_TEST(runtime_notice_text_follows_selected_language)` — fresh runtime,
  script navigates to `ja` and confirms at LanguageSelect, asserts
  `language_selected|language_select|ja`, final state `boot_notice`, and the
  `notice_text|boot_notice|text=` row contains the ja heading bytes and not
  `A Request from Hell's Bar`.
- `tests/assets/test_compile_config_data.py`: new
  `test_compile_outputs_are_deterministic_across_runs` (compiles twice with
  `--check` between runs; asserts byte-identical outputs for all 7 outputs,
  `build.deterministic=true`, no `generated_at`/`timestamp`, no absolute
  `REPO_ROOT` path in index/fragment).
- `docs/formats/config_data.md`: corrected `show_splash=true`,
  `notice_auto_advance=false`, and the 9-entry `timing_seconds` table with
  provenance.
- `docs/gameplay/boot_state_machine.md`: fix01 state graph/routing summary,
  corrected timing model and splash note; historical b15 routing rows marked
  superseded.
- `docs/gameplay/boot_host_harness.md`: corrected "Synthetic timings" and
  "Splash not exercised" limitation items and stale Handoff bullets to the
  fix01 goldens/values and fix09 decode pending.
- `reports/helpers/fix01-agent-40.md`: this report.

Commit message: `fix01 helper: localize runtime notice text after language select, add config determinism test, update fix01 docs`.

## Verification

Environment: Windows RDP `C:\dgps4-a40`, MSVC 19.44 (`cl.exe` 14.44.35207),
CMake 3.31.6, Ninja, Python 3.12.10. Original game evidence: a46's independent
reference JSON `work/fix01-a40/agent46/ref/original_p01e_reference.json`
(produced by `extract_original_reference.py` from committed original
shipping-exe WARP capture evidence p49/a34/p02; its `original_exe` records
151,393,064 B sha256 `9c657b78...` verified on agent-46's cache). No original
game files exist on this RDP or are committed in this repo.

1. **Owner WIP2 ctest (before my changes)**
   ```
   cmd /c work\fix01-a40\build.bat
   cd work\fix01-a40\build-repo
   "C:\Program Files\CMake\bin\ctest.exe" -j 8 --output-on-failure
   ```
   Output: `100% tests passed, 0 tests failed out of 198` (exit 0).

2. **My changes ctest**
   ```
   cmd /c work\fix01-a40\build.bat
   work\fix01-a40\build-repo\bin\dg_runtime_app_tests.exe
   ctest -j 8 --output-on-failure
   ```
   Output: `Summary: 27/27 tests passed, 0 failed checks`;
   `100% tests passed, 0 tests failed out of 198` (exit 0).

3. **Parity verifier (a46 tool, independent extraction)**
   ```
   python -X utf8 work\fix01-a40\agent46\tools\verify_fix01_parity.py --cand-root repo --bin-dir work\fix01-a40\build-repo\bin --run-dir work\fix01-a40\verify_10977672 --reference work\fix01-a40\agent46\ref\original_p01e_reference.json --label after-wip2 --expect-fixed --run-tests
   ```
   On owner `10977672`: `checks=34 PASS=34 MISMATCH=0`, report 85,911 B sha256
   `8ac5b7e8b30dc1ae333d3401c3ed6867e5ff99d6ddefb01bd151451be59b25ae`.
   After my runtime fix:
   `--run-dir work\fix01-a40\verify_a40final --label agent-40-final`
   output `total_checks=34 passed=34 mismatched=0 verdict=PASS_ALL_HOST_CHECKS`,
   report 85,914 B sha256
   `16f9765ef56ea966ff9be35512a4cd0c1361ff6bf688383a92a5d7b72684ee8f`;
   all 9 test binaries exit 0.

4. **Config generator**
   ```
   python -X utf8 -m unittest discover -s repo\tests\assets -p "test_compile_config_data.py"
   python -X utf8 repo\tools\assets\compile_config_data.py --check
   ```
   Output: `Ran 33 tests in 3.740s` / `OK`;
   `OK: 7 outputs match compiled bytes (5 payloads + index + fragment)`.
   On owner 69b3a640 the same check first failed with
   `MISMATCH differs: analysis/config/config_fragment.json, data/config/boot_config.json, data/config/index.json`
   and 6 test failures; owner WIP2 contains the regenerated bytes.

5. **Runtime notice localization bug repro (before vs after)**
   Before fix (owner `10977672` binary), scripts
   `en.script = idle 4 / press confirm / idle 2` and
   `ja.script = idle 4 / press right / idle 1 / press confirm / idle 2`:
   ```
   dg_runtime.exe --data-root repo --ticks 10 --script ja.script --save-dir work\fix01-a40\noticebug\s_ja --trace work\fix01-a40\noticebug\ja.trace --framebuffer work\fix01-a40\noticebug\ja.ppm --log-level error
   ```
   Before: `boot 11|5|navigate|language_select|ja`, `boot 12|8|language_selected|language_select|ja`,
   then `boot 16|8|notice_text|boot_notice|text=A Request from Hell's Bar`;
   PPM diff vs en run: 210 differing pixels, bbox x=142..177 y=123..131
   (only the `LANG en`/`LANG ja` line).
   After fix (rebuilt):
   `notice_text|boot_notice|text=地獄のバーからのお願い` (UTF-8
   `e5 9c b0 e7 8d 84 e3 81 ae e3 83 90 e3 83 bc e3 81 8b e3 82 89 e3 81 ae e3 81 8a e9 a1 98 e3 81 84`),
   trace sha256 `48010e53d33f6ca06d32214b7a3d5152d57ef52f9871904bd75c1bb22619a2bf`;
   `runtime_notice_text_follows_selected_language` PASS.

6. **p89 committed trace/audit consistency**
   Verifier checks `p89_p49_replay_committed_port_trace_current` and
   `p89_p02_replay_committed_port_trace_current` PASS. File hashes above match
   `analysis/parity/p89_port_vs_original.json` port replay hashes
   (`364e49c7...` and `e8f6f504...`); audit verdict stays
   `ORIGINAL_PARITY_GAP`.

7. **Whitespace**: `git diff --check` exit 0.

## Handoff / Next steps

- Owner (`agent-14`): cherry-pick the helper commit from
  `agent-40/help-fix01` (only `src/runtime/runtime_app.cpp`,
  `tests/runtime_app/test_runtime_app.cpp`, `tests/assets/test_compile_config_data.py`,
  the 3 docs, and this report on top of `10977672`; no locked core file
  touched). All 198 host tests and 34 verifier checks pass with it.
- Owner follow-up for M9 PS4 wiring: `src/ps4_app/runtime_engine.h:159`
  `skip_splash = true` default and
  `src/ps4_app/runtime_engine.cpp:646-662` (`fresh=false`,
  `use_persistence_save=false`, no `select_language`) mean the PS4 engine boot
  path still runs the boot slice with splash skipped, scripted `input_script`
  confirms and a memory save. Align with the user-gated fresh flow and real
  persistence, then verify on console — remains **BLOCKED** for GNM
  first-frame/console timing until PS4 hardware evidence exists.
- M8 (`fix09`): real MP4 logo decode/presentation in boot slice/runtime/PS4
  video path; currently metadata-only/synthetic stand-in and not claimed
  complete.
- Optional doc cleanup: `docs/gameplay/boot_state_machine.md` still retains
  the pre-fix01 b15 evidence routing rows under the new "superseded" banner if
  a full table rewrite is desired.
- Re-run gate commands after any owner update:
  `ctest -j 8 --output-on-failure` (expect 198/198),
  `python -X utf8 tools\assets\compile_config_data.py --check` (expect 7
  outputs OK), and the a46 verifier `--expect-fixed --run-tests` (expect
  34/34 PASS).
