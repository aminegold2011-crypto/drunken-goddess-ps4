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
# SELFTEST 19/19 checks passed (spec=git:origin/agent-32/p82:analysis/ps4/device_markers.json)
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

Owner branch `agent-18/p29` was not yet on origin at this commit; independent build/audit of `device_markers.*` + `ps4_entry` + host tests lands in the follow-up commit on this same branch.

## Handoff / Next steps

- **PENDING (agent-18):** push `agent-18/p29`; agent-9 then runs `audit` against that tree (and `--elf` if an ELF is produced), builds `dg_ps4_app_tests` and the new marker tests, drives the real `device_markers` formatters through a throw-away host harness, and validates every emitted line against the p82 spec regexes + `telemetry_check.py`.
- **PENDING (console):** real PS4 console run for all 12 gates + captures + evidence manifest via `device_run.py`; emulator/host/synthetic output must never be recorded as hardware PASS.
- Owner can run the verifier directly: `python scripts\ps4\device\p29_marker_verify.py selftest` and `... audit --samples <log>` once `p29_marker_verify.py` is cherry-picked.
