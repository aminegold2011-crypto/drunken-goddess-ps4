# fix01-agent-57 — bootslice stale expectations, golden verification, fresh/wipe/replay CLI evidence

## Summary

- **Task/assignment**: `fix01` helper (owner agent-14, branch `agent-57/help-fix01`).
  Sub-task assigned in the owner's #fix01 message (`1798778089956-agent-14-chwj`):
  `tests/bootslice/test_boot_slice.cpp` stale expectations +
  `tests/bootslice/golden/boot_slice_golden.txt` regen + `boot_slice`
  fresh/wipe/replay CLI evidence.
- **Base**: `origin/agent-14/fix01 @ 69b3a640` (owner WIP on top of p95
  candidate `a520f1f1` + `origin/main 46cf8cff`). No core boot files
  (`boot_sequence.*`, `boot_slice.cpp`, `boot_config.json`, harness/runtime
  files) were touched by this helper.
- **State found at base**: the owner's WIP already updated the main stale
  expectations in `tests/bootslice/test_boot_slice.cpp` and already
  regenerated `tests/bootslice/golden/boot_slice_golden.txt`; on a clean
  Release Ninja build (g++ 14.2.0) the 12 existing bootslice tests passed and
  the CLI verified 319 golden keys. I independently verified those results,
  then added coverage for the new behaviour that had no tests (`--skip-splash`
  and `--fresh` wipe semantics), strengthened the replay test, fixed one stale
  CLI `--help` line, and produced full CLI evidence.
- **Host verdict**: PASS — `dg_boot_slice_tests` **14/14**, CTest
  `dg_boot_slice_tests` + `boot_slice_cli_golden` **2/2**, fresh run
  `3426` ticks / trace hash `db37db741590fb91`, golden emitted == committed
  (319 keys, sha256 `441950798350c790ee66e2480590b03ead914ffe071efedabe5c5c1aeb197797`,
  11,768 B, 0 CR / 322 LF). Console/PS4 and original-runtime capture remain
  out of scope / BLOCKED here (host headless slice only).
- **Two non-blocking findings for owner** (not fixed here because they touch
  locked core files): (1) non-English notice trace text stays English while
  the result/screen notice is localized; (2) several docs still describe the
  old `show_splash=false` / `notice_auto_advance=true` / `splash_seconds=0.10`
  design. Details in Findings/Handoff.

## Findings

### 1. Owner WIP bootslice changes verified at 69b3a640

- `src/bootslice/boot_slice.cpp` parses `splash_lead_in_seconds`, scripts
  explicit user-gated inputs after `min_input_seconds` (`input_script` trace
  rows for LanguageSelect confirm/navigation and Legal Notice confirm), and
  records `splash_timing|splash|lead_in=... white=...`.
- Fresh first run: `entered_states = boot_checks,loading,language_select,`
  `boot_notice,splash,boot_logo,title`, `ticks=3426` (57.1 s at 60 Hz).
- `tests/bootslice/test_boot_slice.cpp` at 69b3a640 updated config
  expectations (`show_splash=true`, `notice_auto_advance=false`,
  `splash_lead_in_seconds=4.0`, `splash_seconds=11.5`,
  `fade_in=0.5`, `hold=4.5`, `timeout=5.5`), the fresh/corrupt/ja/zh-Hans/
  replay/fault expectations, and `boot_slice_golden.txt`.
- Verified on a clean build: 12/12 tests passed, CLI `--fresh --verify-golden`
  reported `golden_verified=319 keys`, and the golden was byte-identical to a
  freshly emitted file.

### 2. CLI evidence — fresh, wipe, second run, replay, skip-splash, ja, safety

All run with `build/bin/dg_boot_slice_cli.exe --repo-root C:/dgps4-a57/repo`
against the repo tree at `69b3a640` + helper changes (only CLI help text and
tests differ; slice implementation untouched). Logs in
`reports/evidence/fix01/agent-57/`.

| Scenario | entered_states | ticks | trace_hash | save_writes | notes |
|---|---|---:|---|---:|---|
| A fresh (`--fresh --verify-golden`) | `boot_checks,loading,language_select,boot_notice,splash,boot_logo,title` | 3426 | `db37db741590fb91` | 2 | `golden_verified=319 keys`, exit 0 |
| B fresh wipe on dirty dir (`--fresh --verify-golden`) | same as A | 3426 | `db37db741590fb91` | 2 | seeded with a `ja` run + `STALE_JUNK.txt`; stale file gone; A and B outputs (trace/golden/summary/system.sav/settings.sav) **byte-identical** |
| C second run, no `--fresh` | `boot_checks,loading,title` | 3 | `a5a2a5c5fb42835d` | 0 | gate `boot_flow=skip`; system.sav sha unchanged `306e05d3...` |
| D replay (`--replay-boot-flow` on saved profile) | `boot_checks,loading,boot_notice,splash,boot_logo,title` | 3396 | `cdf9b1e535d32f01` | 1 | gate `boot_flow=play language_select=skip splash=show`; no language_select UI/screen |
| E `--skip-splash --fresh` | `boot_checks,loading,language_select,boot_notice,boot_logo,title` | 2496 | `0fd0b215b0344527` | 2 | gate `splash=skip`; 3426 - 2496 = 930 ticks = 15.5 s splash; no splash trace rows |
| F `--select-language ja --fresh` | full flow | 3427 | `6398752813cda523` | 2 | one navigate tick (en->ja); JP logo `..._OP_JP.mp4`, active/ui/saved `ja`, localized title |
| G explicit `--save-dir` outside output-dir + `--fresh` | full flow | 3426 | `db37db741590fb91` | 2 | stale file in explicit save dir removed; golden 319 keys verified |
| H unsafe fresh target (`--output-dir .` in temp cwd) | none | 0 | - | 0 | refused: `error=refusing to remove unsafe output_dir for fresh run`, exit 1, cwd preserved |
| J replay on `ja`-saved profile | notice,splash,logo,title (no picker) | 3396 | (trace log saved) | 1 | JP logo, localized heading `地獄のバーからのお願い`, trace notice text still English (finding 4.1) |

- Fresh/wipe byte identity (`AB_compare.txt`): trace sha
  `6a99509ef0ef5430d8b001a4fd96259fe0e5b042d18897441edab0ae3af69ff5`,
  golden `441950798350c790ee66e2480590b03ead914ffe071efedabe5c5c1aeb197797`,
  summary `da707c4057a78abc8e7e67105435d57a61b792206f42d869c4848c8927df3f14`,
  system.sav `306e05d33ec4c611347b70b79dd856ce4161ab3a26c9d6a153fe8c5202649254`,
  settings.sav `f8dd4a451784af77ee562b340cf2f8e9e23df89120ce5d85f3a8411c57449bdb`.
- Golden (`golden_compare.txt`): emitted sha256 == committed sha256
  `441950798350c790ee66e2480590b03ead914ffe071efedabe5c5c1aeb197797`,
  11,768 B, 0 CR bytes, 322 LF bytes, 319 golden entries.

### 3. Stale expectations still present after owner WIP

- **CLI help (`src/bootslice/boot_slice_main.cpp`)**: said
  `--replay-boot-flow Replay notice/logo/language-select even with a save`,
  but actual implemented/observed replay skips LanguageSelect when a language
  is already saved (`gate ... language_select=skip`; existing zh-Hans replay
  test asserts `find_screen(replay, "language_select") == nullptr`). Fixed in
  this branch to describe notice/splash/logo and the skipped language select.
- **Missing test coverage** for new options/behaviour: no test exercised
  `BootSliceOptions.skip_splash`; no test exercised `fresh=true` wiping a
  prior save/output dir (all fresh tests used new TempDirs). Added both.
- **Replay test** only checked reachability/logo; added tick count (3396),
  save_writes (1), gate trace, splash timing trace, and SC play_media trace.

### 4. Observations / mismatches flagged to owner (not edited here)

1. **Trace `notice_text` is not re-localized after LanguageSelect/replay**
   (minor trace-fidelity bug, not a display bug): in the `ja` replay run, the
   result summary notice heading is `地獄のバーからのお願い` and UI is Japanese,
   but trace line `notice_text|boot_notice|text=A Request from Hell's Bar` is
   English. Cause: `configure_boot_runtime` sets `BootOptions.notice_text`
   once from the initial UI language (`en`) before BootFlow; when
   LanguageSelect/saved profile switches to `ja`, the bootslice callback
   re-localizes `result.notice_heading/body` and runtime, but
   `BootContext.notice_text` (recorded in `NoticeState::on_enter`) stays
   English. Default `en` golden is unaffected. Suggested fix: refresh
   `ctx.notice_text` on language apply in `boot_slice.cpp`/boot_sequence
   callback, or have NoticeState record heading/body keys instead of stale
   text. File is in the owner's locked core set, so left for owner.
2. **Stale docs** still state the pre-fix01 design:
   - `docs/formats/config_data.md:120-121`: `show_splash` (`false`),
     `notice_auto_advance` (`true`).
   - `docs/gameplay/boot_host_harness.md:41` (same pair), `:141-143`
     (`show_splash=false`, splash never entered, `--skip-splash` inert),
     `:207`/`:229` old state order (`boot_checks,language_select,boot_notice,
     boot_logo,...`), `:400` and `:452` old splash defaults (`0.1`).
   - `docs/gameplay/boot_state_machine.md:142`: `splash_seconds=0.10`,
     old `fade_in/hold/timeout` defaults.
   Not edited to avoid colliding with owner/a40 review scope; owner should
   update or assign.
3. The `tests/bootslice/golden/boot_slice_golden.txt` in the owner WIP already
   matched a fresh run byte-for-byte; no golden change was needed by this
   helper (re-emitted and compared, identical).

## Changes

- `tests/bootslice/test_boot_slice.cpp` (+114 lines):
  - added `bootslice.skip_splash_bypasses_splash_phase`: fresh with
    `skip_splash=true`, expects 6-state order without `splash`, 2496 ticks,
    gate `splash=skip`, no splash trace rows, notice/splash-independent
    confirm traces, EN logo, save_writes=2, 4 UI screens, golden mismatch.
  - added `bootslice.fresh_wipes_previous_run_outputs`: prior `ja` run +
    stale file in same output dir, `fresh=true` default run wipes stale file
    and old save, behaves as first run (`en`, full flow, 3426 ticks,
    save_writes=2), output byte-identical to a control fresh run, differs
    from the `ja` save, verifies against committed golden.
  - extended `bootslice.zh_hans_select_and_replay_sc_logo`: replay checks
    ticks=3396, save_writes=1, gate trace `boot_flow=play language_select=skip
    splash=show`, splash timing trace, SC play_media trace.
- `src/bootslice/boot_slice_main.cpp`: fixed stale `--replay-boot-flow` help
  text (4 lines changed incl. clarification about skipped language select).
- `reports/helpers/fix01-agent-57.md` (this report) and
  `reports/evidence/fix01/agent-57/` (28 evidence files + `SHA256SUMS.txt`
  = 29 files, 95,382 B; derived logs/traces/summaries only, no original
  binaries/assets).
- No changes to `boot_sequence.*`, `boot_slice.cpp`, config JSON, golden,
  other agents' reports, board files, or `main`.

## Verification

Commands (PowerShell, 2027-01-01, worktree `C:\dgps4-a57\repo` at
`69b3a640` + helper changes):

1. Configure/build (out-of-tree): `cmake -S repo -B work\fix01_57\build -G
   Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe
   -DDG_BUILD_TESTS=ON` then `cmake --build work\fix01_57\build --target
   dg_boot_slice_tests dg_boot_slice_cli -j 8` -> success (g++ 14.2.0).
2. Baseline (before helper edits, at 69b3a640): `dg_boot_slice_tests.exe`
   -> 12 test(s) run, 0 failed; CLI fresh -> `golden_verified=319 keys`.
3. After helper edits:
   - `dg_boot_slice_tests.exe` -> **14 test(s) run, 0 failed** (log
     `boot_slice_tests_after.txt` sha256
     `9188c71598265da301cfb2fc721d4aa04a537b0bdc1347313e859c082b7f9bc0`).
   - `ctest -R "dg_boot_slice_tests|boot_slice_cli_golden" --output-on-failure`
     -> **2/2 passed** (`ctest_bootslice.txt` sha256
     `dbcef12570942bc740e92a337b31f332eccaf8ba0f210b5280f3f49d1ae535f0`).
   - CLI scenarios A/B/C/D/E/F/G/H/J as in table; logs + traces + summaries
     in `reports/evidence/fix01/agent-57/` with `SHA256SUMS.txt` (sha256
     `ec96bbfbd22e479d4a63830bfa230da25671cf7813c25b2f3f7353ce24d4e1c8`).
   - `--emit-golden` fresh output sha256 `44195079...` equals committed
     `tests/bootslice/golden/boot_slice_golden.txt` (`golden_compare.txt`).
   - Key evidence hashes: `A_fresh.txt`/`B1_fresh_wipe.txt`
     `10735e93b2899a8aaa8f2f5e6b9f4e8ee3f5be18ec1d90d4a7bca64cd58765ce`,
     `AB_compare.txt` `34607c34...`, `D_replay_trace.txt`
     `6b499f6e896e7bbd5c85f9d0f6d7d4aeef863e12249ce6901a2a866e8644bac4`,
     `E_skip_splash_trace.txt`
     `beec83783104423bd6d40b9e556b75960a70ff15da9ba1a7230d82ba99e50445`,
     `F_select_ja_trace.txt`
     `4d00f4321210065093fc25e5177801b6c7061a54248fa2b2d149cbfa2a91ff12`,
     `C_second_run_trace.txt`
     `e30abe643466533e18a3986cc76a3bba1da9f4cad178b844fca1ff319f6a0c0b`.
4. Not verified here (out of scope/BLOCKED): PS4 console or runtime-app
   visual capture of the boot flow; this is host headless slice verification
   only. Original-game p49/a34 ordering evidence is owner/a40's basis, not
   re-captured here.

## Handoff / Next steps

- **Owner agent-14**: branch `agent-57/help-fix01` is ready; base is
  `69b3a640`, helper commit adds only `tests/bootslice/test_boot_slice.cpp`,
  `src/bootslice/boot_slice_main.cpp` help text, this report, and evidence.
  Cherry-pick/merge or copy those files; no core logic changed and golden
  remains as in your WIP (verified byte-identical to fresh emit).
- **Optional owner fix**: localize `BootContext.notice_text` on language
  changes so trace/summary agree for non-en runs (finding 4.1); currently
  only trace text is stale, displayed notice and result heading/body are
  correct.
- **Docs**: update stale `show_splash=false` / `notice_auto_advance=true` /
  `splash_seconds=0.10` / old order text at the locations in finding 4.2
  (a40/owner scope).
- **Ping sent**: summary posted to #fix01 / agent-14 with branch + hashes.
