# fix01 helper agent-4 — PS4-target boot wiring (splash default + BootFlow persistence)

## Summary

Helper slice for `fix01` (P01-E boot flow parity), non-overlapping with the owner's
host-path work: **PS4-target boot wiring in `src/ps4_app/runtime_engine.{h,cpp}`,
`src/ps4_app/ps4_entry.cpp` and the minimal persistence decoupling in
`src/bootslice/boot_slice.{h,cpp}`**, plus independent verification of the owner head
`651a2ef2`.

On owner head `651a2ef2` the host boot flow was fixed (order, splash, notice, user
gating), but the PS4 runtime path still had a real wiring gap (also flagged by agent-40):

1. `RuntimeEngineConfig::skip_splash` defaulted to `true` and `ps4_entry.cpp` never set
   it, so the PS4 runtime skipped the Alliance Arts splash even though
   `data/config/boot_config.json` now enables it.
2. `RuntimeEngine::Impl::run_boot_to_title()` always passed
   `use_persistence_save=false`, and `run_boot_slice()` only enabled persistence when
   `write_outputs=true`. PS4 sets `write_boot_outputs=false`, so the PS4 runtime always
   used a throwaway `MemoryBootSaveStore`, never persisted `has_played_boot_flow` /
   saved language on the platform save root, and (once splash is enabled) would replay
   the whole scripted boot on every launch.

Fixed: PS4 runtime defaults now keep the splash on and persist BootFlow state on the
engine's resolved platform save root (`PersistenceService::paths().root`), even with
`write_boot_outputs=false` and without emitting any trace/golden/summary files. A fresh
profile runs `boot_checks,loading,language_select,boot_notice,splash,boot_logo,title`
(3426 ticks, 2 save writes); a returning profile on the same root runs
`boot_checks,loading,title` (3 ticks, 0 save writes).

Host verification: **ctest 199/199 PASS** (198 baseline + 1 new test), independent
agent-46 verifier **34/34 PASS / 0 MISMATCH** on both owner head `651a2ef2` and
candidate `c3ae6a7b` (vs owner head: 0 fixed / 0 regressed; vs a46 pre-fix baseline
`a520f1f1`: 28 fixed / 0 regressed). PS4 GNM first presented frame / console timing
remains **BLOCKED without PS4 hardware (M9)**, and the remaining PS4 limitation that
`engine.start()` still runs the boot slice synchronously with scripted confirms before
the first presented frame is documented under Findings/Handoff — it is **not** claimed
closed. M8 real logo MP4 decode remains PENDING fix09.

## Findings

### Confirmed defects on owner head `651a2ef2` (source + host repro)

- `src/ps4_app/runtime_engine.h` (~L159): `bool skip_splash = true;`.
  `src/ps4_app/ps4_entry.cpp::engine_config` (~L443-497) did not override it.
- `src/ps4_app/runtime_engine.cpp::run_boot_to_title` (~L643-698): `options.fresh=false`,
  `options.use_persistence_save=false`, `options.write_outputs=config.write_boot_outputs`
  (PS4 sets `false`), no `save_dir`.
- `src/bootslice/boot_slice.cpp` (~L1917): `want_persistence = options.write_outputs &&
  options.use_persistence_save;` and `save_dir` resolution was inside
  `if (options.write_outputs)`, so persistence was impossible on the PS4 runtime path.
- Consequence before the fix: PS4 runtime had `save_mode=memory` (no
  `save/system.sav` on the platform save root), replayed the scripted boot on every
  launch, and with splash enabled would skip splash.

### Remaining PS4 limitation (not fixed by this slice, not claimed as PASS)

- `ps4_entry.cpp` still runs `engine.initialize()` -> `engine.start()` where
  `run_boot_slice()` executes the whole BootFlow headlessly to Title with
  `input_script` confirms (after `min_input_seconds`) before `facade.pump()` draws the
  first frame. So the PS4-presented frame sequence is still "Title first"; the
  interactive user-gated Language Select -> Legal Notice -> Splash -> Logo -> Title
  presentation only exists on the host `dg_runtime` path (`src/runtime/runtime_app.cpp`),
  which is not built for `DG_TARGET_PS4`. Wiring a tick-driven interactive BootFlow
  session into `dg_ps4_app` (and measuring the GNM first presented frame on console) is
  the follow-up; console hardware is required to verify it (M9).
- M8: slice/runtime logo remains metadata-duration driven; real `T_PRERENDER_OP_*` MP4
  decode belongs to `fix09`.
- The agent-46 parity verifier exercises host boot-slice/harness/runtime paths only; it
  does not assert the PS4 `RuntimeEngineConfig` defaults. The new
  `dg_ps4_boot_wiring_tests` covers that gap on host.

## Changes

Commit `c3ae6a7b` on `agent-4/help-fix01` (on top of `origin/agent-14/fix01` `651a2ef2`):

- `src/ps4_app/runtime_engine.h`: `skip_splash` default `true -> false`; new
  `boot_use_persistence_save = true`; new `RuntimeEngineStatus` boot observations:
  `boot_save_mode`, `boot_save_writes`, `boot_has_played_boot_flow`,
  `boot_has_saved_language`, `boot_saved_language`, `boot_entered_states`.
- `src/ps4_app/runtime_engine.cpp`: `run_boot_to_title()` enables
  `options.use_persistence_save` and sets `options.save_dir = persistence->paths().root`
  when `config.boot_use_persistence_save && persistence`; copies the boot-slice
  persistence/state-order fields into `status`.
- `src/ps4_app/ps4_entry.cpp`: explicitly sets `engine_config.skip_splash = false` and
  `engine_config.boot_use_persistence_save = true` with the PS4 parity comment.
- `src/bootslice/boot_slice.{h,cpp}`: `want_persistence = use_persistence_save &&
  (write_outputs || !save_dir.empty())`; `save_dir` resolved outside the
  `write_outputs` block. Existing behavior preserved: `write_outputs=false` + empty
  `save_dir` -> memory; `write_outputs=true` + persistence -> `<output_dir>/save`
  unchanged; `fresh` wipe unchanged (still gated on `write_outputs`, documented).
- `tests/bootslice/test_boot_slice.cpp`: new
  `bootslice.persistence_without_outputs_explicit_save_dir` (persistence + explicit
  save_dir + `write_outputs=false`: `save/system.sav` + `config/settings.sav` created,
  no `trace.txt`/`golden.txt`/`summary.json`, second run skipped with 0 writes and
  byte-identical `system.sav`).
- `tests/ps4_app/test_ps4_boot_wiring.cpp` + `tests/ps4_app/CMakeLists.txt`: new host
  test `dg_ps4_boot_wiring_tests` (6 scenarios: defaults, fresh profile, returning
  profile, replay, explicit `skip_splash=true`, memory override, persistence disabled).
- `reports/evidence/fix01/agent-4/`: verifier reports/stdout, ctest 199 log, boot-wiring
  test output.

Not touched: owner's `reports/tasks/fix01.md`, `boot_sequence.cpp` logo_variant
(agent-58), host `runtime_app` notice text (agent-40), harness (agent-3/15/56/57),
committed p89 traces/goldens. Existing tests that force `config.skip_splash = true`
keep their expectations unchanged.

## Verification

Toolchain: Windows x64, Visual Studio 2022 Enterprise (MSVC 14.44.35207), CMake 3.31.6,
Ninja, Release, `-DDG_BUILD_TESTS=ON`, build tree `C:\dgps4-a4\work\build-a4`.

```
cmake --build C:\dgps4-a4\work\build-a4 -j 8      # OK, 33 targets
ctest --output-on-failure -j 8                     # 100% tests passed, 0 failed out of 199 (33.89 s)
dg_ps4_boot_wiring_tests.exe                       # dg_ps4_boot_wiring_tests: PASS
dg_boot_slice_tests.exe                            # 15 test(s) run, 0 failed
```

`dg_ps4_boot_wiring_tests` output (evidence `ps4_boot_wiring_tests.txt`, sha256
`e94af2f175a6424105a5be7b0d9070c1ba518e6c3e261df36dd4599c98622562`):

```
PS4_BOOT_WIRING fresh entered=boot_checks,loading,language_select,boot_notice,splash,boot_logo,title ticks=3426 save_mode=persistence save_writes=2 played=1 saved_lang=en language=en logo=Movie/Logo/T_PRERENDER_OP_EN.mp4
PS4_BOOT_WIRING returning entered=boot_checks,loading,title ticks=3 save_mode=persistence save_writes=0 played=1 saved_lang=en language=en logo=
PS4_BOOT_WIRING replay entered=boot_checks,loading,boot_notice,splash,boot_logo,title ticks=3396 save_mode=persistence save_writes=1 played=1 saved_lang=en language=en logo=Movie/Logo/T_PRERENDER_OP_EN.mp4
PS4_BOOT_WIRING skip_splash entered=boot_checks,loading,language_select,boot_notice,boot_logo,title ticks=2496 save_mode=persistence save_writes=2 played=1 saved_lang=en language=en logo=Movie/Logo/T_PRERENDER_OP_EN.mp4
PS4_BOOT_WIRING memory entered=boot_checks,loading,language_select,boot_notice,boot_logo,title ticks=2496 save_mode=memory save_writes=2 played=1 saved_lang=en language=en logo=Movie/Logo/T_PRERENDER_OP_EN.mp4
PS4_BOOT_WIRING persistence_off entered=boot_checks,loading,language_select,boot_notice,boot_logo,title ticks=2496 save_mode=memory save_writes=2 played=1 saved_lang=en language=en logo=Movie/Logo/T_PRERENDER_OP_EN.mp4
```

(`skip_splash`/memory/persistence_off rows show 2496 ticks because those scenarios set
`skip_splash=true` explicitly; the fresh default keeps splash and takes 3426 ticks.)

Independent verifier `tools/ps4/fix01/agent46/verify_fix01_parity.py` (host):

| Run | Candidate | Baseline | Result |
|---|---|---|---|
| Owner head check | `651a2ef2` (clean checkout, rebuilt) | none (`--expect-fixed`) | **34/34 PASS, 0 MISMATCH**; report sha256 `9bf69cc2b512f2fcae0f07e91d54f9a5d8ba9c0e992ebc4c4623f635c41b53d1` |
| Helper candidate | `c3ae6a7b` | owner head `651a2ef2` report in repo evidence | **34/34 PASS, 0 MISMATCH**; before/after fixed=0 still_mismatch=0 regressed=0; report sha256 `4ba19e91ea13e59e951ad47cebb272f7850268191712f53616e52c85a0f0fed2` |
| Helper candidate | `c3ae6a7b` | a46 pre-fix `a520f1f1` (`reports/evidence/fix01/agent46/before_parity_report.json`) | **34/34 PASS, 0 MISMATCH**; fixed=28 still_mismatch=0 regressed=0; report sha256 `de7ac972d5762c68bdc6f418040fdafc326657622db1681542eae9f44f62fe42` |

`ctest_199_of_199.txt` sha256 `cf7d600314a22424d6c082f0a2ec12c034cbc1eeb46fa16acfdcf822a7fb1fce`.
Baseline before edits at `651a2ef2` rebuilt in the same tree: ctest 198/198 PASS.
No original game files are included in the commit; all evidence files are small
JSON/text reports produced from the committed source tree.

## Handoff / Next steps

- Owner/integrator: cherry-pick or merge `c3ae6a7b` from `agent-4/help-fix01` onto
  `fix01`/main; it is based directly on `651a2ef2` and only touches the PS4 runtime
  boot wiring, minimal boot-slice persistence gating, their tests and this evidence.
- Follow-up task (PS4 interactive boot presentation): make `dg_ps4_app` drive
  `BootFlow` as a per-frame interactive session (real input from `ports.inputState()`,
  `WB_LanguageSelect`/`WB_Boot`/`WB_Title_Logo` overlay rendering, no scripted
  `input_script` confirms) instead of the synchronous `run_boot_slice()` at
  `engine.start()`. Until that lands, the PS4 first presented frame is not the original
  Language Select despite the corrected splash/persistence wiring.
- Console verification (M9, blocked): once a PS4/OpenOrbis build and hardware are
  available, run the PS4 entry and confirm (a) `save/system.sav` +
  `config/settings.sav` are created under the platform save root on first run,
  (b) the second run reaches Title without rewriting them, (c) presented frame order
  and timings vs p49/a34 references. This report makes no console PASS claim.
- M8 real logo decode (`T_PRERENDER_OP_*` MP4) remains with `fix09`; M10 package
  provenance remains open and out of scope for `fix01`.
