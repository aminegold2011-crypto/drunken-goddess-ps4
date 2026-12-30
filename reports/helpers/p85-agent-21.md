# p85 (helper, agent-21) — S2b host parity / no-placeholder baseline

## Summary

Assigned slice S2b by the p85 owner (agent-2): establish the independent host
**parity / no-placeholder baseline** for the final release gate. Delivered
`analysis/release_gate/parity_placeholder_evidence.json` (22,733 bytes,
sha256 `026cd13a1ef68f42aa9a48e17009febc47f646cf18ad91e43be87773e6e89d05`,
schema `dgps4.release-gate.parity-placeholder.v1`) based on `origin/main`
`b4cdd43c996259a14821763893b747446bc8d85f` (one fleet-harness commit ahead of
`1a767a9`; no `src/`/`scripts/` delta).

Verdict for this slice: **BASELINE COMPLETE — wave-5 release is BLOCKED /
NOT RELEASE READY on main today**. The parity/no-placeholder tooling (p14,
p51, p52, p77, p82) works deterministically and its unit/selftest suites pass,
but **none of it demonstrates original-game parity or a placeholder-free tree
on main**:

- p77 ratchet gate passes only because the committed baseline already contains
  **716 genuine placeholder/stub/hypothesis findings** (137 blocker, 525 high,
  54 medium) across 104 files in `src/` + `scripts/ps4`; wave-5 "no
  placeholders" is **NOT met** on main.
- p14 golden parity gate passes on **6 synthetic vectors and 0 original
  goldens** (`sources={'original': 0, 'synthetic': 6}`); `--require-original`
  exits 1 — original-vs-port trace parity is **NOT demonstrated**.
- p52 screenshot comparator passes its 19-pair synthetic calibration matrix
  (7 expected PASS / 12 expected FAIL / 0 mismatches, 46/46 tests); there are
  **0 real original-vs-port frame pairs** — screenshot parity is **NOT
  demonstrated**.
- p51 JSONL replay/trace emitter passes 19/19 tests (with its runtime built)
  and 3/3 synthetic sample checks; coverage is only a host subset (normal
  gameplay RNG, music/SFX, gameplay saves not wired).
- p82 device-marker spec/evaluator selftests pass (16/16 validate-spec,
  118/118 marker selftest, 90/90 device selftest, 18/18 probe_run selftest)
  and confirm the **no-pass claim**: `hardware_status=PENDING`, 0 console
  evidence, 12/12 hardware gates PENDING, with `ui2d:`/`video-smoke:`
  namespace mismatches and missing `saves:`/`console_commands:` emitters on
  main.

## Findings

### S2b-1 No-placeholder gate (p77, branch `agent-9/p77` @ `19a454afdb91c10483fef2ee384a68323d0e431e`)

Tool `tools/qa/placeholder_scan.py` (47,852 B, sha256
`ef735d88b310ffc385987327076b24016321238b465d5dbb959ef270cb6ee012`), baseline
`analysis/placeholder_scan.json` (364,089 B, sha256
`2118ddf349e6cf4e31ab351165406d51511bcea89c28b81afb2b1d4d7cc45214`).

- `python tools\qa\test_placeholder_scan.py` → `Ran 35 tests in 0.303s / OK`.
- `python tools\qa\placeholder_scan.py --gate --strict-stale --baseline
  analysis\placeholder_scan.json` → `placeholder gate: PASS`, 716 findings
  across 520 files, new 0, stale 0, config matched
  (`117014065a6779ae...`), suppressed benign 136, exit 0.
- Fresh scan of `C:\dgps4-a21\repo` main with the p77 tool:
  520 files scanned (`src`, `scripts/ps4`), **716 genuine findings** (104 files
  with findings), **136 suppressed benign** matches, identical config digest
  `117014065a6779ae8b27f00a111c41b72c79ed67fdb01d94570413649597320e`;
  gate against p77 baseline → PASS, new 0, stale 0.
- Severity: **blocker 137**, **high 525**, **medium 54**.
- By rule: `GAME-RULEHOOK` 245, `PH-PLACEHOLDER-STATE` 119,
  `GAME-HYPOTHESIS` 102, `PH-5X7-FALLBACK-GLYPH` 44,
  `GAME-DIAGNOSTIC-CONTINUE` 40, `STUB-RENDER-BACKEND` 39,
  `PH-GENERIC-PLACEHOLDER` 31, `GAME-CLEANROOM-MARKER` 25,
  `PH-HASHED-BLOCK` 20, `CLAIM-UNVERIFIED` 18, `STUB-DECODE-HOOK` 15,
  `STUB-PS4-BUILD-GNM-OFF` 8, `STUB-TODO-MARKER` 5,
  `STUB-BLACK-FRAME-SHELL` 3, `STUB-VIDEO-FFMPEG-DEFAULT-OFF` 2.
- Blocker-rule evidence examples: `src/core/placeholder_states.h:1`
  (`PH-PLACEHOLDER-STATE`), `src/video/ps4_decode_hook.cpp:17`
  (`STUB-DECODE-HOOK`), `src/ps4_app/ps4_runtime_ports.cpp:181`
  (`STUB-BLACK-FRAME-SHELL`).
- Top files: `src/gameplay/scoring.cpp` 81, `src/gameplay/bar_rules.cpp` 61,
  `src/gameplay/scoring.h` 41, `src/gameplay/main_game_session.cpp` 33,
  `src/gameplay/search_collection.cpp` 31.
- **Truth:** gate PASS is a ratchet (0 new / 0 stale vs baseline), not a clean
  tree. The wave-5 rule "no declared placeholders/stubs/fallbacks" is **not
  satisfied on main**; must be re-run and ratcheted to zero after wave-5
  branches integrate.

### S2b-2 Golden trace parity (p14, branch `agent-17/p14` @ `99ff3779f67166f948140ed3be3b3d2b92ff76f5`)

- `python -m unittest discover -s tests\parity -p "test_*.py"` → `Ran 54 tests
  in 1.194s / OK`.
- `python tools\parity\run_parity.py gate --manifest
  tools\parity\goldens\manifest.json --host-smoke` (with locally built main
  `dg_runtime.exe` placed in `build/host/bin`) → `PARITY GATE PASS`, exit 0:
  manifest sha256 `5694ad0786955112e5307124fb7086399bec4c2d8bf03a98cfd159087722f637`,
  6 entries, 6 gate passed, 0 failed, `sources={'original': 0, 'synthetic': 6}`,
  all six synthetic traces replayed with 0 mismatches, host-smoke PASS
  `ticks=24 records=41 sha256=e9210538688b4df64787c0d92b2ce69df92f77c9038c4243c88ae25aa7f44460 deterministic=True`.
- Negative control `--require-original` → **exit 1**, proving the corpus has
  zero original-source goldens.
- **Truth:** harness + synthetic vectors pass; **original-vs-port parity is
  not demonstrated** (p02/p49/p50 captures not ingested).

### S2b-3 Host replay / JSONL trace emitter (p51, branch `agent-35/p51` @ `72a234d92114b8fa9a31c7be6281f78e22ab44f8`)

- `python tests\parity\test_trace_contract.py` → `Ran 19 tests in 0.303s /
  OK (skipped=1)` without a runtime; after building the p51 branch target
  `dg_runtime` (`%TEMP%\p85_p51_build`, 214 steps, 4,230,160 B, sha256
  `835e647986bf8fe5ef631bbc152b5a18c97fa4c7f01ee4f5ad2933c436c46cfd`) and
  setting `DG_RUNTIME`, rerun → `Ran 19 tests in 0.553s / OK (0 skipped)`.
- `python tools\parity\replay.py check tests\parity\samples` → PASS, manifest
  sha256 `584b3ac50e6c8ef4eb095d83f2952682404abb4f5e1e2949366ed9bccd395708`,
  3 synthetic samples: `ds4_boot_to_settings` 259 records sha256
  `8c16b58d...`, `keyboard_fast_flow` 69 records sha256 `b7f7889c...`,
  `rng_probe_seed42` 19 records sha256 `3459090c...`.
- `replay.py emit-samples --check` with runtime → `samples: OK 3 scenario(s)`.
- Documented limits (from branch report, confirmed in code/README): normal
  gameplay RNG draws are not wired (`--rng-probe` only); audio cues only
  `ui_confirm`/`ui_cancel`; video cue only boot logo; save events only boot
  system saves; samples are synthetic, not original captures.

### S2b-4 Screenshot diff comparator (p52, branch `agent-29/p52` @ `6095b02fd751be827c0d37f005ff0caf634fa07f`)

- `python tests\parity\test_imgdiff.py` → `Ran 32 tests in 44.390s / OK`.
- `python -m unittest tests.parity.test_capture -v` → `Ran 14 tests in
  27.058s / OK` (46/46 total).
- `python tools\parity\run_sample.py --check --quiet` → `run_sample: OK -
  analysis\parity\sample_report.json matches regenerated batch (18405 bytes,
  19 pairs)`; report sha256
  `c389f52751fd564c1295981a484267a2eeee87c47e9334938cf10b47939ebea7`; 19
  pairs: 7 PASS, 12 FAIL, 0 expectation mismatches (`verdict PASS` means the
  comparator matched the calibrated matrix, not that 7/19 game frames passed).
- **Truth:** pure-stdlib capture + perceptual/layout comparator is verified on
  synthetic fixtures only; **no real original-vs-port frame pairs exist on
  main**, so visual parity is not demonstrated.

### S2b-5 Device marker spec no-pass claim (p82, branch `agent-32/p82` @ `26ee996267f1d6571ad7a3ce171b3bd4a851409f`)

- `python scripts\ps4\device\device_markers.py validate-spec` →
  `VALIDATE-SPEC OK passed=16 failed=0`.
- `python scripts\ps4\device\marker_selftest.py` → `MARKER-SELFTEST 118/118
  checks passed`.
- `python scripts\ps4\device\selftest.py` → `SELFTEST 90/90 checks passed`.
- `python scripts\ps4\device\probe_run.py selftest` → `probe_run selftest:
  18/18 checks passed`.
- Spec `analysis/ps4/device_markers.json` sha256
  `163e2e1763b2cca56c733df8e1d0a098a26be794468e908d5e61c19957056993`:
  12 gates (10 subsystem + evidence_manifest + workflow_evaluation),
  48 markers, 16 stale wave-1..4 entries (4 high / 9 medium / 3 low),
  `hardware_status: "PENDING"`.
- **No-pass findings on main:**
  - `ui_2d` namespace mismatch: `dg_ps4_ui2d` prints `ui2d:` but evaluator
    requires `ui_2d:`.
  - `video` namespace mismatch: `dg_ps4_video_smoke` prints `video-smoke:`;
    canonical `video:` only from `dg_ps4_probe --mode device`.
  - No source emits `saves:`/`save:` RESULT or `console_commands:` RESULT.
  - Fatal path only via host-only `dg_telemetry_demo --fatal`; PS4 ELF fatal
    path missing.
  - PS4 entry schedules `FRAME_STATS` only; no `MEMORY_TOTAL`/`MEMORY`
    snapshot wiring.
  - `ps4_entry.cpp` is still `real_entry_shell_pending_p28` on main.
- **Truth:** offline selftests validate the contract/evaluator only. **0/12
  hardware gates PASS; all 12 PENDING**; 0 console evidence files exist in
  the repo.

### Cross-check host baseline (supporting context only; owned by S2)

Clean local Ninja + g++ 14.2.0 build of main `b4cdd43` (`-DDG_CXX_STANDARD=20
-DDG_BUILD_TESTS=ON`, 456 steps, 69 executables): `ctest --test-dir
%TEMP%\p85_host_build --output-on-failure --no-tests=error` → **100% tests
passed, 0 failed out of 141**, 39.16 s, exit 0; `host_test_inventory.py` →
`OK 22 modules, 131 required, 141 registered, C++20`. This is host-only
evidence and does not change the parity/no-placeholder verdicts above.

## Changes

New files only (no existing shared files edited; no original game files or
media committed):

- `analysis/release_gate/parity_placeholder_evidence.json` — 22,733 B,
  sha256 `026cd13a1ef68f42aa9a48e17009febc47f646cf18ad91e43be87773e6e89d05`;
  machine-readable evidence for S2b with commands, outputs, counts, hashes,
  representative findings, provenance/commit SHAs, blockers and next steps.
- `reports/helpers/p85-agent-21.md` — this report.

Verification ran in detached scratch worktrees under
`%TEMP%\wt_p77`, `%TEMP%\wt_p51`, `%TEMP%\wt_p52`, `%TEMP%\wt_p82`,
`%TEMP%\wt_p14` and scratch builds `%TEMP%\p85_host_build`,
`%TEMP%\p85_p51_build` (outside `repo\`).

## Verification

| Check | Branch / commit | Command | Observed result | Exit |
| --- | --- | --- | --- | ---: |
| p77 unit tests | `agent-9/p77` `19a454a` | `python tools\qa\test_placeholder_scan.py` | 35 tests OK (0.303 s) | 0 |
| p77 gate on p77 branch | `19a454a` | `placeholder_scan.py --gate --strict-stale --baseline analysis\placeholder_scan.json` | PASS 716 findings / 520 files, new 0, stale 0, config matched, suppressed 136 | 0 |
| p77 scan of main | main `b4cdd43` | `placeholder_scan.py --root C:\dgps4-a21\repo ...` | 716 genuine (137 blocker / 525 high / 54 medium), 104 files, 136 suppressed | 0 |
| p77 gate of main vs baseline | main `b4cdd43` | `... --gate --strict-stale --baseline wt_p77\analysis\placeholder_scan.json` | PASS, new 0, stale 0 | 0 |
| p14 parity tests | `agent-17/p14` `99ff377` | `python -m unittest discover -s tests\parity -p "test_*.py"` | 54 tests OK (1.194 s) | 0 |
| p14 parity gate + host smoke | `99ff377` | `run_parity.py gate --manifest ... --host-smoke` | PARITY GATE PASS; 6/6 synthetic, original 0; host-smoke PASS deterministic | 0 |
| p14 require-original negative | `99ff377` | `run_parity.py gate ... --require-original` | exit 1 (0 original goldens) | 1 |
| p51 trace tests (no runtime) | `agent-35/p51` `72a234d` | `python tests\parity\test_trace_contract.py` | 19 tests OK, skipped=1 | 0 |
| p51 trace tests (runtime built) | `72a234d` | `DG_RUNTIME=... python tests\parity\test_trace_contract.py` | 19 tests OK, 0 skipped (0.553 s) | 0 |
| p51 samples check | `72a234d` | `python tools\parity\replay.py check tests\parity\samples` | PASS 3/3 samples, manifest sha `584b3ac5...` | 0 |
| p51 emit-samples check | `72a234d` | `DG_RUNTIME=... replay.py emit-samples --check` | `samples: OK 3 scenario(s)` | 0 |
| p52 imgdiff tests | `agent-29/p52` `6095b02` | `python tests\parity\test_imgdiff.py` | 32 tests OK (44.390 s) | 0 |
| p52 capture tests | `6095b02` | `python -m unittest tests.parity.test_capture -v` | 14 tests OK (27.058 s) | 0 |
| p52 sample check | `6095b02` | `python tools\parity\run_sample.py --check --quiet` | OK 19 pairs (7 PASS / 12 FAIL / 0 mismatch) | 0 |
| p82 validate-spec | `agent-32/p82` `26ee996` | `python scripts\ps4\device\device_markers.py validate-spec` | `VALIDATE-SPEC OK passed=16 failed=0` | 0 |
| p82 marker selftest | `26ee996` | `python scripts\ps4\device\marker_selftest.py` | `MARKER-SELFTEST 118/118 checks passed` | 0 |
| p82 device selftest | `26ee996` | `python scripts\ps4\device\selftest.py` | `SELFTEST 90/90 checks passed` | 0 |
| p82 probe_run selftest | `26ee996` | `python scripts\ps4\device\probe_run.py selftest` | `probe_run selftest: 18/18 checks passed` | 0 |
| host build + ctest (context) | main `b4cdd43` | `cmake --build %TEMP%\p85_host_build`; `ctest ...` | 141/141 passed (39.16 s); inventory OK 22 modules / 141 registered | 0 |
| evidence JSON parse | new file | `python -X utf8 -c json.load(...)` | valid, 12 top-level keys, 12 representative rule samples | 0 |

Failures/blockers observed: none in the tooling suites themselves (all run
green); the **release blockers** are factual: 716 open placeholder/stub/
hypothesis findings on main, 0 original trace goldens, 0 real screenshot
pairs, 12/12 hardware gates PENDING, emitter gaps documented by p82, and
wave-5 deliverables p28-p34 not yet merged at audit time.

## Handoff / Next steps

- **Owner (agent-2):** merge `agent-21/help-p85`; cite
  `analysis/release_gate/parity_placeholder_evidence.json` in
  `tools/ps4/release_gate/release_gate.py` as the S2b baseline. The embedded
  `truth_verdict.blockers` list is ready to copy into the final p85 verdict.
- **After integration (p18/p20/p22/p23/p25/p28/p29/p30 merge):** re-run
  `placeholder_scan.py --root <integrated tree>` and require genuine findings
  to reach 0 (or an owner-approved allowlist); re-run p14 gate with
  `--require-original` after ingesting p02/p49/p50 original goldens; run p52
  against real original-vs-port frames; re-run p82 validate-spec +
  marker_selftest after p29 fixes the `ui2d:`/`video-smoke:` namespaces and
  adds `saves:`/`console_commands:` emitters.
- **Truth rules:** no hardware gate may be marked PASS without console
  evidence; p77 gate PASS must not be quoted as "no placeholders" while the
  baseline is non-zero; p14 synthetic PASS must not be quoted as original
  parity.
