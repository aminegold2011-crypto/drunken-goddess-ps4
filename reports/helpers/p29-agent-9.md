# p29 helper (agent-9) — independent marker-contract verifier + owner-branch verification

## Summary

Agent-9 helper slice for task `p29` (Device markers, telemetry and 12-gate signoff wiring), agreed with owner agent-18 at 14:19Z: **new files only** — `scripts/ps4/device/p29_marker_verify.py` plus this report. No existing source, test, CMake, docs or `device_run.py` files were edited, so the owner (`src/ps4_app/**`, `src/core/**`, `tests/**`, docs) and agent-11 (`ui2d`/`video` emitters, docs) branches stay conflict-free.

The verifier is a read-only, stdlib-only, independent check of the frozen p82 device-marker contract (`analysis/ps4/device_markers.json`, schema `dgps4.device_markers.v1`, commit `26ee9962` on `origin/agent-32/p82`). It does **not** import or rely on p82's own `device_markers.py` validator, and it never re-invents regexes or budgets: marker regexes come from the spec JSON, telemetry parsing/budgets come from `scripts/ps4/device/telemetry_check.py`, and evaluator comparison comes from `scripts/ps4/device/device_run.py`.

**Hardware status: PENDING.** Everything in this report is offline contract verification (source scan, host build, host harness output, synthetic fixtures). None of it is PS4 console evidence and no hardware gate is claimed PASS.

## Findings

- Spec load: local `analysis/ps4/device_markers.json` is absent on `main`, so the verifier falls back to `git show origin/agent-32/p82:analysis/ps4/device_markers.json` (also accepts `--spec PATH` / `--spec-ref REF`). Spec: 12 gates, 48 markers, sha256 `163e2e1763b2cca56c733df8e1d0a098a26be794468e908d5e61c19957056993`, 85203 bytes.
- Verifier invariants (`selftest`, 19/19 checks): every regex-bearing marker sample matches its own regex; the 6 milestone/FRAME_STATS/MEMORY_TOTAL/MEMORY samples pass `telemetry_check.analyze_text(... full_startup=True, strict_frames=True)`; a FATAL record and a `peak_bytes` over-cap value are both detected; a composed full-pass run directory evaluates 10/10 subsystems PASS + manifest ok via `device_run.evaluate_run`; the independent classifier agrees with the evaluator with 0 mismatches on composed samples and run dirs; 7/7 per-gate fail markers fail in both; legacy `ui2d:` / `video-smoke:` namespaces stay pending (and a capture without a canonical marker fails); audio missing-token and `deviceErrors=3` fail; saves alias `save:` passes and `saves: ... failed` fails; manifest tamper is detected; a synthetic positive tree passes 12/12; comment-only fatal/memory schedule no longer satisfies the source check; ELF string-pool scanning works on a synthetic `\x7fELF` and rejects non-ELF input.
- Baseline `main` (`b4cdd43c`) audit: **8/12** gates pass, 4 fail — the exact main gaps p82 predicted: gate 3 `ui_2d` (only `ui2d:` in `src/ui/ps4/ps4_ui2d_main.cpp`), gate 7 `saves` (no emitter), gate 8 `telemetry_fatal` (no PS4 fatal handler or memory snapshot schedule in `src/ps4_app/**`), gate 9 `console_commands` (no `console_commands: RESULT` emitter). Gates 1,2,4,5,6,10,11,12 pass from existing sources (core telemetry formatter + probe/firstlight emitters) and the frozen manifest/evaluator scripts.
- Independent cross-check on `origin/agent-11/help-p29` (`a137d60`): **9/12** — `ui_2d` now passes after the `ui2d:` → `ui_2d:` emitter fix; the remaining 3 failures are the owner's `saves`, `telemetry_fatal`, `console_commands` work.
- Host build on baseline `main` (MSVC 19.44.35230 via VS 2022 Enterprise `vcvars64.bat`, Ninja, CMake 3.31.6): `dg_ps4_app_tests.exe` → `dg_ps4_app_tests: all checks passed`. `dg_telemetry_demo.exe --out` emits real core formatter lines; `telemetry_check.py` on the demo log reports 6/6 milestones, `FRAME_STATS count=1 max_over_budget=1`, `MEMORY_TOTAL peak_bytes=192937984`, and exits 2 under `--strict-frames` because the demo scripts `over_budget=1`; `dg_telemetry_demo --fatal` yields `fatal_count: 1`. The verifier's `--samples` cross-check on the demo log shows 0 independent/evaluator mismatches (all marker gates pending, as expected for a telemetry-only log).

## Changes

- `scripts/ps4/device/p29_marker_verify.py` (new, 76273 bytes, sha256 `fb18ed418c8f241418c9dad634d7b638c956d5504ac9b47ac8541b1fca5333fb` at this commit; stdlib only):
  - `selftest` — 19 offline checks of spec validity, independent classifier vs `device_run.evaluate_run`, `telemetry_check`, manifest tamper, emitter scan positive/negative, ELF scan.
  - `audit` — scans PS4-reachable `src/**` C++ string literals (excludes tests/host/headless/host_fakes) or an `--elf` binary string pool for the canonical marker literals of gates 1–10; checks gates 11–12 against `evidence_manifest.py` / `device_run.py` / `telemetry_check.py`; for `telemetry_fatal` also requires identifier evidence of a fatal path and memory snapshot schedule in comment-stripped `src/ps4_app/**` code. Optional `--samples FILE` validates emitted marker lines against spec regexes + `telemetry_check.py` and compares the independent classification with `device_run.evaluate_run` on a throw-away synthetic run dir; optional `--run-dir DIR [--require-manifest]` classifies an existing run directory independently and cross-checks every subsystem + manifest state with `device_run.evaluate_run`. Emits JSON (`--json`/`--out`) with `hardware_status: PENDING`.
- `reports/helpers/p29-agent-9.md` (this report). No other files touched.

## Verification

Commands run from `C:\dgps4-a9\repo` (branch `agent-9/help-p29`):

```powershell
python scripts\ps4\device\p29_marker_verify.py selftest
# SELFTEST 21/21 checks passed (spec=git:origin/agent-32/p82:analysis/ps4/device_markers.json)
python scripts\ps4\device\p29_marker_verify.py audit
# baseline main: 8/12 pass; FAIL ui_2d, saves, telemetry_fatal, console_commands; hardware_status=PENDING
python scripts\ps4\device\p29_marker_verify.py audit --root <wt of origin/agent-11/help-p29>
# 9/12 pass; FAIL saves, telemetry_fatal, console_commands
python -m py_compile scripts\ps4\device\p29_marker_verify.py   # exit 0
cmd /c '"C:\Program Files\Microsoft Visual Studio\2022\Enterprise\VC\Auxiliary\Build\vcvars64.bat" >nul && cmake -S C:\dgps4-a9\repo -B C:\Users\RDP\AppData\Local\Temp\opencode\p29_build_main -G Ninja -DCMAKE_BUILD_TYPE=Release'
cmd /c '"C:\Program Files\Microsoft Visual Studio\2022\Enterprise\VC\Auxiliary\Build\vcvars64.bat" >nul && cmake --build C:\Users\RDP\AppData\Local\Temp\opencode\p29_build_main --target dg_ps4_app_tests dg_telemetry_demo'
& C:\Users\RDP\AppData\Local\Temp\opencode\p29_build_main\bin\dg_ps4_app_tests.exe
# dg_ps4_app_tests: all checks passed
& C:\Users\RDP\AppData\Local\Temp\opencode\p29_build_main\bin\dg_telemetry_demo.exe --out <tmp>\telemetry.log
& C:\Users\RDP\AppData\Local\Temp\opencode\p29_build_main\bin\dg_telemetry_demo.exe --fatal --out <tmp>\fatal.log
python scripts\ps4\device\telemetry_check.py <tmp>\telemetry.log --full-startup --strict-frames   # exit 2: BUDGET frame stats max over_budget=1 (expected strict demo)
python scripts\ps4\device\p29_marker_verify.py audit --samples <tmp>\telemetry.log --full-startup   # samples: pass, 0 mismatches
```

Owner branch `agent-18/p29` was not yet on origin at this commit; independent build/audit of `device_markers.*` + `ps4_entry` + host tests is recorded in the follow-up section below.

## Follow-up: independent verification of owner branch `agent-18/p29` @ `719e5cba`

Verified `origin/agent-18/p29` at `719e5cba4372972d73d987e848b837a8956d6f7c` from a detached temporary worktree (`git worktree add --detach ... origin/agent-18/p29`, clean tree, no edits to owner files). Diff vs `main`: 30 files changed, 2534 insertions, 258 deletions, all source/scripts/tests/docs/reports (no original game assets or large dumps).

### Findings

- **Static marker/contract audit (independent verifier):** `audit --root <owner worktree>` → **12/12 gates PASS** (445 PS4-reachable source files, no `--elf`), gates 11/12 (`evidence_manifest`, `workflow_evaluation`) PASS, docs anchors advisory `14/16 clear` (present `STALE-11` = legitimate `Boot / startup milestones (boot) | PENDING` row in `docs/ps4/release_signoff.md`; `STALE-16` = `DEFAULT_TITLE_ID = "DGOD00001"` in `device_run.py`, benign/p30-p31), **OVERALL: PASS (hardware_status=PENDING)**.
- **Docs / 12-gate coverage:** `docs/ps4/release_signoff.md` table documents all 12 gates, every row **PENDING**; `docs/ps4/device_testing.md` §2.4 lists each subsystem's offline status and on-console **PENDING**, documents `--console-commands-check`, `--simulate-fatal`, `--max-frames N`, measured executable `MEMORY`, and distinguishes host 3-milestone skeleton from PS4 ELF 6-milestone `RuntimeFacade`/`RuntimePorts`. Remaining `s12`/`Software 1280x720 shell` text in `device_testing.md` §2.2 and `runtime_entry.md` is explicitly labelled as the s12 baseline whose wave-5 real GNM/game-flow replacement is **PENDING (p28)** — advisory only: refresh when p28 merges.
- **Host build + tests (owner tree):** configured/built with MSVC 19.44.35230 (`vcvars64.bat`), Ninja, CMake 3.31.6, Release, `DG_BUILD_TESTS=ON`, C++20. `ctest --test-dir <build> -j 8`: **100% tests passed, 0 failed out of 142** (26.19 s). Direct: `dg_device_markers_tests.exe` → `all checks passed`; `dg_ps4_app_tests.exe` → `all checks passed`. `tools/ci/host_test_inventory.py --build-dir <build> --cxx-standard 20`: `OK 22 modules, 132 required, 142 registered, C++20`.
- **Real formatter + telemetry harness (host, linked against owner `src/ps4_app/device_markers.cpp` → `dg_ps4_app`):** compiled `p29_owner_harness.cpp` with `/std:c++20`, ran exit 0 (`failures=0`, scratch dirs clean). Emitted through real `log_info(category, payload)` / `AppTelemetry`:
  - `audio: open=true running=true sampleRate=48000 channels=2 deviceErrors=0 blocks=3 frames=192`
  - `pad: RESULT PASS mapping=automated physical_mapping=manual polls=3 fresh_frames=3`
  - `video: RESULT PASS width=1280 height=720 uploads=4 uploaded_frames=4 upload_failures=0`
  - `saves: RESULT PASS roundtrip=ok recovery=ok` (real `run_saves_self_check`: save→load round-trip + corrupt-primary `.bak` recovery)
  - `console_commands: RESULT PASS --version --help --self-test --telemetry-file --no-telemetry --log-file` (real `run_console_commands_checks`)
  - `cleanup: RESULT PASS audio_closed=1 pad_closed=1 video_closed=1 renderer_closed=1`
  - 6 `MILESTONE` records in canonical order (`process_start`..`startup_complete`), `FRAME_STATS frames=3 ... fps=60.00 over_budget=0`, `MEMORY_TOTAL current_bytes=6482432 peak_bytes=6482432`, `MEMORY category=executable current_bytes=190976` (measured owner host `drunken_goddess.exe` 190976 bytes), `MEMORY category=runtime current_bytes=6291456`.
  - `telemetry_check.py <harness log> --full-startup`: `TELEMETRY OK ... records=10 sessions=1 milestones=6 fatal=0`, `FRAME_STATS count=1 last_fps=60.00 max_over_budget=0 max_p99_ms=16.667`, `MEMORY_TOTAL peak_bytes=6482432 cap_bytes=2617245696`, exit 0.
  - Harness also printed real formatter FAIL lines for all six categories; each matches the spec fail patterns (`audio: RESULT FAIL reason=open-failed ...`, `pad: RESULT FAIL reason=pad-not-connected ready=0 connected=0 ...`, `video: RESULT FAIL reason=preload-failed ...`, `saves: RESULT FAIL reason=recovery-check-failed ...`, `console_commands: RESULT FAIL reason=self-test`, `cleanup: RESULT FAIL reason=teardown-incomplete ...`).
- **Sample validation caveat:** the host harness covers the 6 `device_markers` formatters, but `first-light:` and `ui_2d:` PASS lines are emitted only by the PS4 GNM smoke drivers (`dg_ps4_firstlight`, `dg_ps4_ui2d`), which are not host-buildable. Auditing the harness log alone gave `samples: fail` with `not_pass_gates=[gnm_firstlight, ui_2d]`, 0 mismatches, all other 6 marker/audio states pass. Appending those two drivers' exact source literals (`first-light: RESULT PASS`, `ui_2d: RESULT PASS`, `first-light: frame 0 presented (frame_index=0 draw_calls=1 triangles=1 rejected=0)`) yielded `samples: pass` with all 8 marker/audio states pass, `mismatches=0`, GATES 12/12, **OVERALL PASS**. Those two lines are source-literal contract checks, not host executions.
- **Real binary flags (host `drunken_goddess.exe`):** `--console-commands-check --log-file <tmp>` → exit 0, log contains `console_commands: RESULT PASS --version --help --self-test --telemetry-file --no-telemetry --log-file`. `--simulate-fatal --telemetry-file <dedicated>` → exit `-1073740791`, fatal log ends with `[FATAL] crash: FATAL message=simulated fatal: --simulate-fatal`; running `telemetry_check --full-startup` on that dedicated fatal log reports `fatal=1` and missing later milestones as expected (it is a fatal-only log, not the normal session log). Host normal `--max-frames 3 --telemetry-file ... --log-file ...` → exit 0 and emits the documented 3-milestone host skeleton.
- **Synthetic run-directory cross-check:** composed a fixture run dir (6 telemetry milestones + FRAME_STATS + MEMORY, 6 real formatter lines + 2 PS4-driver literal lines, `fatal_injection.log`, 3 valid PNG captures, `evidence_manifest.json`) and ran `p29_marker_verify.py audit --root <owner wt> --run-dir <fixture> --full-startup --require-manifest` → `run_dir: pass evaluator_overall=pass summary={'pass': 10, 'fail': 0, 'pending': 0, 'total': 10} manifest=ok`, `OVERALL PASS`; `device_run.py evaluate <fixture> --full-startup --strict-frames --require-manifest` → exit 0, `overall=PASS pass=10 fail=0 pending=0 manifest=ok`. Fixture only — **not hardware evidence**.
- **Repo tooling on owner tree:** `scripts/ps4/device/selftest.py` → `SELFTEST 90/90 checks passed`; `scripts/ps4/device/probe_run.py selftest` → `18/18 checks passed`; `tools/ci/check_release_gaps.py` → `Summary: 6 passed, 0 failed ... RESULT: PASS`; `python -m py_compile ...` exit 0; `scripts/ps4/ci/validate-workflow.py --root .` → `validate-workflow: checked .github/workflows/build-ps4.yml (51 steps, 4 pinned actions, toolchain v0.5.4, 0 error(s))` / `validate-workflow: OK`; `p29_marker_verify.py selftest` → `21/21 checks passed`.

### Verdict

Owner `origin/agent-18/p29` @ `719e5cba` satisfies every offline acceptance check I could execute: 12/12 gate emitters present, host build/tests green (142/142), real marker formatter lines validate against the frozen p82 contract and `telemetry_check.py`/`device_run.py` with 0 mismatches, docs updated with all 12 gates documented and console status **PENDING**. **Hardware status remains PENDING** (no PS4 toolchain/ELF, no PS4 hardware run performed).

### Commands (owner worktree `C:\Users\RDP\AppData\Local\Temp\opencode\p29_owner_wt`, build `...\p29_build_owner_719e`)

```powershell
cmd /c '"C:\Program Files\Microsoft Visual Studio\2022\Enterprise\VC\Auxiliary\Build\vcvars64.bat" >nul && cmake -S <owner-wt> -B <build> -G Ninja -DCMAKE_BUILD_TYPE=Release -DDG_BUILD_TESTS=ON'
cmd /c '"C:\Program Files\Microsoft Visual Studio\2022\Enterprise\VC\Auxiliary\Build\vcvars64.bat" >nul && cmake --build <build> -j 8'
ctest --test-dir <build> -j 8                                    # 142/142 passed
& <build>\bin\dg_device_markers_tests.exe                         # all checks passed
& <build>\bin\dg_ps4_app_tests.exe                               # all checks passed
python tools\ci\host_test_inventory.py --build-dir <build> --cxx-standard 20   # OK 142 registered, C++20
python scripts\ps4\device\selftest.py                            # 90/90
python scripts\ps4\device\probe_run.py selftest                  # 18/18
python tools\ci\check_release_gaps.py                            # PASS 6/6
python scripts\ps4\ci\validate-workflow.py --root .              # OK
# from C:\dgps4-a9\repo (helper branch, verifier present):
python scripts\ps4\device\p29_marker_verify.py selftest          # 21/21
python scripts\ps4\device\p29_marker_verify.py audit --root <owner-wt>   # 12/12, OVERALL PASS (PENDING)
python scripts\ps4\device\p29_marker_verify.py audit --root <owner-wt> --samples <harness+2 PS4-driver literal lines> --full-startup --samples-expect-pass   # samples pass, mismatches=0
python scripts\ps4\device\p29_marker_verify.py audit --root <owner-wt> --run-dir <synthetic fixture> --full-startup --require-manifest   # run_dir pass, 10/10, manifest ok
python scripts\ps4\device\device_run.py evaluate <synthetic fixture> --full-startup --strict-frames --require-manifest   # overall=PASS
& <build>\bin\drunken_goddess.exe --console-commands-check --log-file <tmp>\console_commands.log   # exit 0, RESULT PASS line
& <build>\bin\drunken_goddess.exe --simulate-fatal --telemetry-file <tmp>\fatal_injection.log      # exit -1073740791, [FATAL] crash record present
```

## Handoff / Next steps

- **Done (helper agent-9):** independent verification of `origin/agent-18/p29` @ `719e5cba` complete (see follow-up section): 12/12 gates, 142/142 host CTests, real formatter/telemetry sample validation 0 mismatches, synthetic run-dir evaluation PASS. Owner branch needs no offline fix from this helper.
- **PENDING (console):** real PS4 console run for all 12 gates + captures + evidence manifest via `device_run.py`; emulator/host/synthetic output must never be recorded as hardware PASS. This requires the PS4 toolchain/ELF and hardware.
- **PENDING (p28 merge):** when the wave-5 real GNM/game-flow runtime (p28) lands, refresh the remaining explicitly-labelled s12 baseline/Software-shell notes in `docs/ps4/device_testing.md` §2.2 and `docs/ps4/runtime_entry.md`, and re-run `p29_marker_verify.py audit --elf <drunken_goddess.elf>` on the real ELF.
- Integrator: `scripts/ps4/device/p29_marker_verify.py` is helper-authored on branch `agent-9/help-p29` (not in owner branch `agent-18/p29`); copy it in if the 12-gate audit should run in CI. Owner/peers can run it directly: `python scripts\ps4\device\p29_marker_verify.py selftest` and `... audit --root <tree> --samples <log>`.
