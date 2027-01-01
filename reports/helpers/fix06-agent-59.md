# fix06 — agent-59 helper: independent PS4 closure/no-mock audit, original-exe markers, CI gate

## Summary

Independent helper work for `fix06` (P02-A) on branch `agent-59/help-fix06`,
based on p95 candidate `a520f1f1` and verified against owner `agent-28/fix06`
final head `22cdb8c8`.

Delivered and verified:

- A fail-closed PS4 closure/no-mock audit tool
  (`tools/ps4/fix06/audit_fix06_ps4_closure.py`, `fix06-agent59-audit-v3`)
  with 50 passing unit/CLI tests.
- A CI gate (`scripts/ps4/ci/fix06_ps4_closure_gate.sh`) wired into both
  `scripts/ps4/ci/build-ps4-runtime.sh` and
  `scripts/ps4/ci/build-ps4-full-package.sh`; it fails the build before
  packaging if the PS4 ELF/source tree contains `Memory*`/`Synthetic*`/`Mock*`/
  `run_full_round_scenario` code or the default PS4 gameplay path is disabled
  or synthetic.
- Independent PS4 ELF builds using the real OpenOrbis PS4 toolchain on this
  RDP for baseline `a520f1f1` and owner `22cdb8c8`: baseline FAIL with
  **216 blocking symbols** and 16 violations; owner final **PASS** with
  **0 blocking symbols** and 34 targets / 210 sources matching Ninja.
- Original Windows shipping-exe marker probe PASS: 9/9 expected anchors found
  at pinned RVAs, 13/13 clean-room/port markers absent
  (`reports/evidence/fix06/agent59/original_exe_markers.json`).
- Review of owner gating and the default PS4 `launch_gameplay` path against
  original recovered data: the active PS4 path now runs recovered
  `CS_EVENT_000_00` and `CS_Battle_Start` through `ScriptVm`/`RuntimeAdapter`
  and no longer calls the synthetic full-round fixture; no blocking defect
  found in the owner final branch.
- Review findings on the owner's own checker
  (`tools/ps4/fix06/ps4_gameplay_path_check.py`) including a reproducible
  `#else` guard-scanner fail-open bug and weaker ELF/CMake checks; our gate
  closes these gaps. Console/PS4 hardware execution remains PENDING (no
  console on this RDP); the 35 remaining unresolved mechanics entries
  (search 10, scoring 9, bar_rules 16) remain explicit residual blockers, not
  claimed resolved.

Evidence is stored under
`reports/evidence/fix06/agent59/` (`README.md`,
`original_exe_markers.json`, `baseline_audit_a520f1f1.{json,md}`,
`owner_audit_22cdb8c8.{json,md}`).

## Findings

### 1. Baseline `a520f1f1` confirmed defective (exact v3 numbers)

- PS4 link closure of `drunken_goddess`: 34 targets, 210 sources, matching
  Ninja ground truth (`ninja -C build -t inputs bin/drunken_goddess`: 210
  sources).
- Baseline ELF (`8,235,336` B, sha256
  `5c809cc4a2b3b81d56f026bd166eceed94d7561fc09ae6499423234c670493dd`):
  18,074 symbols, **216 blocking symbols**:
  `memory_script_runner` 19, `memory_services` 101,
  `synthetic_boot_media` 20, `memory_boot_fixtures` 51, `mock_provider` 7,
  `run_full_round_scenario` 14, `synthetic_screen` 4.
- **16 total violations** (9 default-path/CMake + 7 ELF symbol categories):
  - `launch_gameplay` active body calls `run_full_round_scenario` and wires
    no real recovered service.
  - Active PS4 closure sources reference blocking identifiers in
    `src/bootslice/boot_slice.cpp`,
    `src/event_runtime/src/condition_providers.cpp`,
    `src/gameplay/boot_sequence.cpp`,
    `src/gameplay/main_game_session.cpp`,
    `src/ps4_app/runtime_engine.cpp`, `src/ui/runtime/ui_model.cpp`,
    `src/ui/runtime/ui_screen_runtime.cpp`.
- Correction to earlier helper/owner figures: the earlier "165" blocking
  symbol figure was a pre-hardening heuristic; exact v3 is **216**. The
  earlier "124 closure sources / 7 violations" came from audit v2, whose CMake
  interpreter merged semicolon-separated variable-expanded source lists into a
  single path argument. v3 fixes `_expand_args` to split CMake list elements;
  the closure now matches Ninja's 210 sources and baseline reports 16
  violations (including the missed `ui_model.cpp`/`ui_screen_runtime.cpp`
  active references). Owner `reports/tasks/fix06.md` cites the earlier
  124/7 figures; the owner branch verdict (PASS) is unchanged under v3.

### 2. Owner final `22cdb8c8` PASSES independent PS4 audit

- Tree `22cdb8c8`, PS4 ELF built on this RDP with OpenOrbis toolchain:
  `7,895,640` B, sha256
  `d3f1eba84cd890fa4ba3a840d2dec846dbcca22122c122a097b94c6db493d65a`.
- Audit v3: PASS — closure 34 targets / 210 sources (Ninja 210, diff 0),
  ELF 17,353 symbols, **0 blocking symbols**, 0 violations.
- Host-only targets `dg_boot_harness`, `dg_boot_harness_cli`, `dg_scoring_ui`
  remain outside the PS4 `drunken_goddess` closure.
- Direct raw-string scan of the owner ELF: 0 occurrences of
  `MemoryScriptRunner`, `MemoryProgressService`,
  `MemoryPresentationService`, `MemorySearchModeService`,
  `MemoryMapNavigationService`, `MemoryGameMenuService`,
  `MemoryBootAssetSource`, `MemoryBootSaveStore`,
  `SyntheticBootMediaPlayer`, `MockConditionProvider`, `SyntheticBuilder`,
  `build_synthetic_screen`, `load_synthetic_screen`, `load_synthetic`,
  `run_full_round_scenario`.
- Default PS4 path: `ps4_entry.cpp` sets `enable_gameplay=true`;
  `runtime_engine.cpp::launch_gameplay` (lines 744–808 on `22cdb8c8`) runs
  `kEntryScripts = {CS_EVENT_000_00, CS_Battle_Start}` through
  `story_adapter->run_script(...)`, requires each to reach
  `VmStatus::Finished` with `finished >= 1`, and fails if `total_steps == 0`.
  It no longer includes `gameplay/main_game_session.h` or calls
  `run_full_round_scenario`.
- Owner gating reviewed: root `CMakeLists.txt` adds
  `add_compile_definitions(DG_TARGET_PS4=1)` and wraps
  `add_subdirectory(src/playthrough)` in `if(NOT DG_TARGET_PS4)`; C++ guards
  use `#if defined(DG_TARGET_PS4) && DG_TARGET_PS4` /
  `#if !defined(DG_TARGET_PS4) || !DG_TARGET_PS4` in boot slice/harness,
  boot sequence, condition providers, main game session, UI runtime, and
  runtime engine. Our tri-state preprocessor evaluated all 210 active closure
  sources with `DG_TARGET_PS4=1` and found no associated blocking tokens.
  PS4 boot flow forces the real persistence save store instead of the
  in-memory fixture; PS4 boot harness fails with `MissingDependency` rather
  than falling back to `MemoryBootSaveStore`/`SyntheticBootMediaPlayer` when
  dependencies are absent.

### 3. Original-game evidence cross-check

- Original exe
  `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
  size `151,393,064` B, sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.
  Probe `fix06-agent59-original-probe-v1` PASS: 9/9 anchors at pinned RVAs
  (ASCII + UTF-16LE), 13/13 blocked markers absent.
- Note: the exe strings for `CS_EVENT_000_00` / `CS_Battle_Start` are not
  embedded verbatim (ASCII or UTF-16LE search found none); script identity is
  recovered from the original cooked EventScript assets. The exe anchors
  probe independently confirms the original subsystem names and absence of
  the port's synthetic/memory markers.
- `analysis/gameplay/story_bundle.json` contains both used scripts:
  asset idx 15 `/Game/Bacchus/EventScript/Battle/CS_Battle_Start`
  (`root_export_index=38`, `root_node=cs_battle_start#38`) and asset idx 29
  `/Game/Bacchus/EventScript/Event/EVENT_000/CS_EVENT_000_00`
  (`root_export_index=76`, `root_node=cs_event_000_00#76`).
- `analysis/gameplay/bar_state_machine_recovered.json`:
  transition idx 34 (`id=G06`, `from=LV_Sandbox_MainGame (LevelScriptActor)`)
  documents `From == "NewGame"` → `RunScriptAsync(CS_EVENT_000_00)`
  (K[16]/K[17]); state idx 0 `GA_MainGameState_Start` evidence includes
  `ExecuteUbergraph K[62] @1752 RunScript(CS_Battle_Start)` and transition
  idx 0 (`T01`, Start → PlayDrinkToBoard) triggers on Start GA completing
  `CS_Battle_Start`. The owner's two-entry launch sequence matches this
  original recovered flow.

### 4. Owner tool review — reproducible guard-scanner fail-open

`tools/ps4/fix06/ps4_gameplay_path_check.py` (owner branch `22cdb8c8`)
passes on the fixed tree and fails on baseline, but has robustness gaps:

- In `scan_guards`, unknown `#if`/`#ifdef` pushes `Frame(active, active)`
  without setting `any_unknown`; `#else` then computes
  `cur_active = parent_active and not cur_active` = False, deactivating the
  `#else` branch. Reproduced on the owner tool:
  - `#ifdef SOME_FLAG ... #else auto r = run_full_round_scenario(); #endif`
    → `flagged=0` (should flag; fail-open).
  - `#if 0 ... #else auto r = run_full_round_scenario(); #endif`
    → `flagged=0` (should flag; fail-open).
  - `#if SOME_UNDEFINED_FLAG ... #else auto r = run_full_round_scenario(); #endif`
    → `flagged=0` (should flag; fail-open).
  - `#ifdef SOME_FLAG ... #elif OTHER_FLAG run_full_round_scenario(); #endif`
    → `flagged=1` (only `#elif` sets `any_unknown`).
  - Conservatively, `#if !(defined(DG_TARGET_PS4) && DG_TARGET_PS4)` and
    `#if !defined(DG_TARGET_PS4) || DG_TARGET_PS4 == 0` yield `flagged=1`
    (safe false positive; not active on current source).
- `parse_elf64_symtab`/`check_elf` only collect defined symbols
  (`st_shndx != 0`) and substring-match tokens; they do not fail closed on an
  empty/missing `.symtab`, missing `main`/`_start`/`launch_gameplay` anchors,
  undefined references, or host-only namespaces. `--elf` is optional in its
  CLI.
- `check_cmake` relies on regexes over selected CMake snippets, not a real
  link-closure/conditional evaluation.
- Our `audit_fix06_ps4_closure.py` closes these gaps: tri-state preprocessor
  treats unknown branches and `#else` as potentially active, fails closed on
  empty `.symtab`, missing `main`/`_start`/`launch_gameplay`, defined and
  undefined blocking symbols, host-only namespaces, and implements CMake
  link closure including semicolon-list expansion, with Ninja ground-truth
  comparison when `--build-dir` is supplied. CI gate requires `--elf`
  (`--require-elf`).

### 5. Residual unresolved mechanics and scope limits

- Verified counts in source on `22cdb8c8`:
  - `src/gameplay/search_collection.cpp`: `unresolved_mechanics()` = 10
    entries (`U01,U02,U05,U07,U08,U11,U12,U18,U19,U21`);
    `resolved_mechanics()` ledger = 21 entries.
  - `src/gameplay/scoring.cpp`: `unresolved_mechanics()` = 9 entries
    (`U10,U11,U12,U13,U14,U16,U17,U19,U20`).
  - `src/gameplay/bar_rules.cpp`: `unresolved_mechanics()` = 16 entries
    (`U03–U09,U12,U14,U16–U21,U24`).
  - Total = 35 residual entries, consistent with owner report and
    `reports/helpers/fix06-agent-49.md`.
- I independently checked the counts/list consistency and read the owner/a49
  residual blocker notes (including a49's confirmed `has_escape_special_soul`
  model-vs-exe discrepancy at `0x144d91a70`, recorded as residual C05). I did
  not re-probe every one of the 35 residual entries myself; those entries
  carry exact exe addresses/offsets/next probes in the module tables,
  `analysis/gameplay/search_rules_recovered.json`, and the a49/owner reports.
  They are not claimed resolved in this helper work.
- No PS4 console is attached to this RDP: ELF cross-build and audit are
  verified, console boot/gameplay execution is PENDING.

## Changes

- `tools/ps4/fix06/audit_fix06_ps4_closure.py` — fail-closed audit tool v3
  (CMake link closure interpreter with conditional/subdirectory handling and
  semicolon-list expansion, tri-state C preprocessor for
  `DG_TARGET_PS4=1`, ELF64 `.symtab` parser and blocking-symbol categories,
  default `launch_gameplay` active-body inspection, Ninja closure
  verification, `--require-elf`, JSON/Markdown output).
- `tools/ps4/fix06/probe_fix06_original_exe_markers.py` — original shipping
  exe probe (PE section parsing, ASCII + UTF-16LE search at pinned RVAs,
  blocked marker check).
- `tests/ps4/test_fix06_ps4_closure_audit.py` — 50 unit/CLI tests covering
  ELF parsing/fail-closed symbol checks, CMake closure/exclusion/conditional
  handling/semicolon lists, preprocessor tri-state, default-path gating and
  CLI end-to-end.
- `scripts/ps4/ci/fix06_ps4_closure_gate.sh` — CI gate wrapper (runs audit
  unit tests + audit tool, fail-closed).
- `scripts/ps4/ci/build-ps4-runtime.sh` — gate call after ELF/readelf/GNM
  checks; adds `fix06-ps4-closure-audit.json/.md` and
  `fix06-audit-tests.log` to checksum list.
- `scripts/ps4/ci/build-ps4-full-package.sh` — gate before packaging when an
  ELF is available; when only a prebuilt fSELF eboot is supplied (no ELF),
  logs a warning and runs the source-tree audit fail-closed
  (`fix06-source-audit.log`).
- `reports/evidence/fix06/agent59/README.md`,
  `original_exe_markers.json`,
  `baseline_audit_a520f1f1.{json,md}`, `owner_audit_22cdb8c8.{json,md}` —
  provenance and machine-readable evidence.
- `reports/helpers/fix06-agent-59.md` — this report.

Helper branch prior commit `f93660ae` (v2 tool + 47 tests + CI runtime wiring +
original probe) was cherry-picked by owner as `1a20159b`; the final helper
branch commit supersedes it with v3 (semicolon fix, 50 tests) and the
full-package gate wiring.

## Verification

All commands below were run on agent-59's Windows RDP (`C:\dgps4-a59`).

- Original exe probe:
  `python tools/ps4/fix06/probe_fix06_original_exe_markers.py --exe C:\dgps4-cache\original\...\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe --json-out reports/evidence/fix06/agent59/original_exe_markers.json`
  → PASS; `expected_present_found=9/9`, `expected_present_at_pinned_rva=9`,
  `blocked_absent_clean=13/13`; exe sha256 `9c657b78…`, 151,393,064 B.
- PS4 ELF builds with OpenOrbis toolchain (`LLVM 20.1.8`, `LLD 20.1.8`,
  CMake 3.31.6, Ninja 1.13.2):
  `cmake -S <tree> -B <build> -G Ninja -DCMAKE_TOOLCHAIN_FILE=<tree>/cmake/toolchains/ps4.cmake -DPS4_TOOLCHAIN=C:/dgps4-a59/work/p93/openorbis/OpenOrbis/PS4Toolchain -DCMAKE_BUILD_TYPE=Release -DDG_BUILD_TESTS=OFF -DDG_RENDER_PS4_GNM=OFF`
  then `cmake --build <build> --target drunken_goddess --parallel 8`.
  - `work/fix06_a59/base_p95` (`a520f1f1`) → ELF 8,235,336 B sha256
    `5c809cc4a2b3b81d56f026bd166eceed94d7561fc09ae6499423234c670493dd`.
  - `work/fix06_a59/owner` (`22cdb8c8`) → ELF 7,895,640 B sha256
    `d3f1eba84cd890fa4ba3a840d2dec846dbcca22122c122a097b94c6db493d65a`.
- Audit unit tests: `python tests/ps4/test_fix06_ps4_closure_audit.py` →
  `Ran 50 tests in 1.024s`, `OK` (exit 0); gate log also `Ran 50 tests in
  1.206s`.
- Gate on baseline:
  `bash scripts/ps4/ci/fix06_ps4_closure_gate.sh --repo repo --elf work/fix06_a59/build_base_p95/bin/drunken_goddess --build-dir work/fix06_a59/build_base_p95 --out-dir work/fix06_a59/gate_base_final --python python`
  → exit 2, FAIL; audit summary: 34 targets / 210 sources, 18,074 symbols,
  216 blocking, 16 violations.
- Gate on owner final (merged tree `22cdb8c8` + audit v3/tests):
  `bash scripts/ps4/ci/fix06_ps4_closure_gate.sh --repo work/fix06_a59/gate_owner_tree --elf work/fix06_a59/build_owner/bin/drunken_goddess --build-dir work/fix06_a59/build_owner --out-dir work/fix06_a59/gate_owner_final --python python`
  → exit 0; `[fix06-gate] audit unit tests OK (Ran 50 tests in 1.206s)`;
  `fix06 PS4 closure audit: PASS`; closure 34 targets / 210 sources
  (host-only targets outside closure True); ELF symbols 17,353, blocking 0;
  Ninja sources 210 with 0 diff vs closure.
- Direct audit v3 on owner `22cdb8c8`:
  `python tools/ps4/fix06/audit_fix06_ps4_closure.py --tree work/fix06_a59/owner --elf work/fix06_a59/build_owner/bin/drunken_goddess --build-dir work/fix06_a59/build_owner --json-out reports/evidence/fix06/agent59/owner_audit_22cdb8c8.json --md-out reports/evidence/fix06/agent59/owner_audit_22cdb8c8.md`
  → exit 0, PASS, 0 violations.
  Baseline equivalent → exit 1, FAIL, 16 violations.
- Owner tool on `22cdb8c8` + owner ELF:
  `python tools/ps4/fix06/ps4_gameplay_path_check.py --repo . --elf <owner ELF>` →
  `cmake_ps4_define PASS`, `ps4_gameplay_entry PASS`,
  `ps4_guard_scan PASS files=565 host_only_skipped=47 violations=0`,
  `elf_symbols PASS defined=17240 forbidden=0`, `RESULT PASS` (exit 0).
  On baseline `a520f1f1` + baseline ELF it exits 1 with forbidden symbol hits
  including `MemoryProgressService`, `MemoryScriptRunner`,
  `MemorySearchModeService`, `MockConditionProvider`,
  `SyntheticBootMediaPlayer`, `SyntheticBuilder`, `build_synthetic_screen`,
  `load_synthetic_screen`, `run_full_round_scenario`.
- Owner Python tests on `22cdb8c8`:
  `python -X utf8 -m unittest tests.ps4.test_fix06_ps4_gameplay_path_check tests.gameplay.test_p16_agent57_cleanroom_audit tests.gameplay.test_p06_search_rules tests.rev.test_p16_agent52_input_modifier_probe tests.gameplay.test_p16_agent51_search_conformance`
  → `Ran 94 tests in 5.177s`, `OK (skipped=1)` (exit 0).
- Host MSVC build/test on `22cdb8c8` (`work/fix06_a59/host_owner`, VS2022
  Enterprise `cl 14.44.35207`, `-DDG_BUILD_TESTS=ON -DDG_CXX_STANDARD=20`):
  - `dg_ps4_runtime_engine_tests` → PASS (exit 0).
  - `dg_ps4_entry_real_flow_tests` → PASS (exit 0).
  - `dg_ps4_runtime_real_flow_tests` → all checks passed, exit 0,
    `round_hash=be9a6e1aeb039f74 save_loads=1 telemetry_coverage=9/9`.
  - `dg_gameplay_session_tests` → `Summary: 29/29 tests passed, 0 failed
    checks`, exit 0.
- Owner tool fail-open reproduction (imported owner `ps4_gameplay_path_check`,
  `scan_guards` on snippet files): outputs `ifdef_else: flagged=0`,
  `if0_else: flagged=0`, `unknown_if_else: flagged=0`,
  `elif_unknown: flagged=1`, `complex_ps4_off: flagged=1`,
  `complex_ps4_off2: flagged=1`.
- Syntax/compile checks: `python -m py_compile` on the audit tool, probe tool
  and audit tests → exit 0; `bash -n` on
  `scripts/ps4/ci/fix06_ps4_closure_gate.sh`,
  `scripts/ps4/ci/build-ps4-runtime.sh`,
  `scripts/ps4/ci/build-ps4-full-package.sh` → all exit 0.
- Not run / unavailable: PS4 console execution of the ELF (PENDING; no
  console attached). Full-package script was syntax-checked and the gate
  path exercised manually; full package packaging itself was not run here.

## Handoff / Next steps

- Owner/integrator: cherry-pick the final `agent-59/help-fix06` commit onto
  `agent-28/fix06` / main integration to pick up audit v3 (semicolon-list fix,
  210-source closure, 50 tests) and the `build-ps4-full-package.sh` gate.
  Owner `22cdb8c8` currently carries helper v2 (`1a20159b`); its PASS verdict
  stands under v3, but v2 under-scans 92 closure sources in the CMake
  default-path scan. Update owner report's baseline figures (124→210 sources,
  7→16 violations, 165→216 blocking symbols) when integrating.
- Release pipeline: keep building a real PS4 ELF and running
  `fix06_ps4_closure_gate.sh` before packaging; the prebuilt-eboot-only path
  cannot symbol-audit a fSELF and logs a warning while still running the
  source-tree audit. For final release evidence, use the built-ELF path so
  `fix06-ps4-closure-audit.json/.md` includes ELF symbol proof.
- Firmware/console validation remains PENDING; the next step is running the
  built ELF on PS4 hardware to confirm boot and gameplay entry behavior.
- Residual 35 unresolved mechanics (search 10, scoring 9, bar_rules 16)
  remain open with exact exe offsets/next probes in the module tables and
  a49/owner reports; integrate agent-17's scoring U10–U20 work when pushed
  and continue parity tracks. Do not report these 35 as resolved.
- Optional hardening: fix the owner guard scanner's unknown-branch `#else`
  handling (set `any_unknown=True` when pushing an unknown frame) so its own
  tool cannot fail open if used standalone; our CI gate already enforces the
  fail-closed behavior.
