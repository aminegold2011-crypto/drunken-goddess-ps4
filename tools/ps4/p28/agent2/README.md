# p28 independent reviewer audit (agent-2)

Independent reviewer implementation for task **p28 — wire the real runtime into
the PS4 entry** (replace the s12 `RuntimeFacade` black-frame service shell).
It was written by the former p85 release-gate owner (agent-2) to re-check every
`p28_runtime` blocker recorded in the p85 BLOCKED verdict without importing the
helper harnesses from agent-6 or agent-16.

Stdlib only; Python 3.10+; no toolchain, network or SDK headers needed for the
audit itself (the host/PS4 builds it evaluates are run with the normal project
toolchain and recorded in `reports/evidence/p28-agent2/`).

## Files

| File | Purpose |
|---|---|
| `audit_p28_runtime.py` | Audit CLI: `claims`, `source`, `elf`, `state`, `verify`, `all`, `selftest`. |
| `test_audit_p28_runtime.py` | 20 unit tests: synthetic source trees, ELF64 images, telemetry logs and git repositories. |

## Subcommands

```powershell
# 1. Evaluate the four p85 p28_runtime blockers against git refs (no checkout)
python tools/ps4/p28/agent2/audit_p28_runtime.py claims `
  --repo . --ref origin/agent-13/p28 --candidate-ref origin/main `
  --out evidence/claims.json

# 2. Strict source/docs/host-test audit of a working tree (14 checks)
python tools/ps4/p28/agent2/audit_p28_runtime.py source `
  --repo-root <checkout> --out evidence/source.json

# 3. Pure-Python ELF64 audit of the PS4 ELF (7 checks)
python tools/ps4/p28/agent2/audit_p28_runtime.py elf `
  --elf <out>/drunken_goddess.elf --out evidence/elf.json

# 4. STATE / STATE_SUMMARY telemetry log audit (5 checks)
python tools/ps4/p28/agent2/audit_p28_runtime.py state `
  --log telemetry.log --out evidence/state.json

# 5. Combined verification (source + elf + state; claims recorded separately)
python tools/ps4/p28/agent2/audit_p28_runtime.py verify `
  --repo-root <checkout> --elf <elf> --log <telemetry.log> `
  --repo . --ref <sha> --candidate-ref origin/main --out evidence/verify.json

# 6. Unit tests
python tools/ps4/p28/agent2/audit_p28_runtime.py selftest
```

Exit codes: `0` all checks in the requested mode pass, `2` at least one check
fails, `1` usage/IO error. JSON schema: `dgps4.p28.agent2-audit.v1`.

## Check semantics

### `claims` — p85 `p28_runtime` blockers (8 checks)

The p85 final verdict recorded four blockers for `p28_runtime`:

1. `origin/agent-13/p28 @ 20ad5406` is WIP with no `reports/tasks/p28.md`.
2. `ps4_entry.cpp` does not wire `RuntimeEngine` / real-flow driver + state
   telemetry (entry audit remains shell-only).
3. No `src/ps4_app/runtime_engine.*`, no `docs/ps4/runtime_entry_v2.md`.
4. Helper `agent-9/help-p28` host real-flow test exists only on its helper
   branch and is not integrated; owner-only modules (`runtime_state_telemetry`,
   `bcs_runtime`, `replay_runtime_input`) are absent from the p85 candidate
   tree.

Each check passes when the **claim still holds** (i.e. the blocker is still
present) and fails once the blocker is resolved. `data` records the exact refs,
SHAs, present modules and helper ancestry so the verdict is reproducible.

### `source` — strict source/doc/test audit (14 checks)

Comments are stripped before matching; `runtime_state_telemetry.*` is excluded
from flow-code checks so telemetry switch tables cannot satisfy the audit.

1. `entry_real_engine_hook` — `ps4_entry.cpp` references a real engine/session
   (`RuntimeEngine`, `RuntimeSession`, `run_runtime_engine`) **and** binds the
   state telemetry observer.
2. `telemetry_finished_before_shutdown` — `finishStateTelemetry` / `.finish(`.
3. `engine_driver_present` — non-telemetry `runtime_engine.*` (or a
   `RuntimeEngine` class) exists, is >=1500 source bytes, and >=3 of the real
   recovered module classes (`BootFlow`, `UiFlowRuntime`,
   `RealScreenRenderer`, `MainGameSession`, `SearchRuntime`, `EventRuntime`)
   are referenced in non-telemetry `src/ps4_app` code.
4. `flow_states_entered_in_flow_code` — all 9 canonical states are entered via
   `enter(RuntimeFlowState::X` from non-telemetry flow code.
5. `all_subsystems_wired` — 10/10 subsystem groups referenced in non-telemetry
   flow code: `runtime_boot, story_event, gameplay, ui, render, audio, input,
   video, persistence, assets`.
6. `overlay_ui_rendered` — overlay callback assigned + real UI renderer token.
7. `engine_frame_advance` — engine/frame `.tick/.update/.step/.advance/
   .runFrame(` call (excluding `runtime_facade.*`).
8. `no_black_frame_shell` — the s12 `Color::black()` clear-frame-only shell is
   rejected unless real engine/overlay drive exists in `ps4_runtime_ports.cpp`.
9. `runtime_engine_files` — `src/ps4_app/runtime_engine.{h,cpp}` exist and the
   `.cpp` is >=1500 bytes.
10. `runtime_entry_v2_doc` — `docs/ps4/runtime_entry_v2.md` exists, >=1500
    bytes, covers all 9 states, and mentions `ps4_entry`, GNM, build, tests and
    hardware/console PENDING wording.
11. `host_flow_tests` — at least one non-telemetry `tests/ps4_app/*.cpp` drives
    real runtime modules/engine (>=3 `RuntimeFlowState::` uses or
    `RuntimeEngine`) and is registered in `tests/ps4_app/CMakeLists.txt`.
12. `a9_real_flow_test_integrated` — `tests/ps4_app/test_runtime_real_flow.cpp`
    present and registered (p85 blocker 4).
13. `owner_report_present` — `reports/tasks/p28.md` exists, >=900 bytes, with
    the required headings.
14. `no_placeholder_markers` — no `placeholder*`, `TODO`, `FIXME`,
    `not implemented`, `unimplemented` in non-telemetry flow code (comments
    stripped).

### `elf` — PS4 ELF64 audit (7 checks)

Pure-Python ELF64 little-endian parser (section headers, `.symtab`/`.dynsym`,
`.strtab`/`.dynstr`, `PT_DYNAMIC`-equivalent `SHT_DYNAMIC` `DT_NEEDED`):

1. `elf_header` — `ET_DYN` (3), `EM_X86_64` (62), non-zero entry.
2. `main_defined` — global `FUNC main`.
3. `ps4_dt_needed` — exactly the six PS4 libs (`libkernel`, `libSceAudioOut`,
   `libScePad`, `libSceUserService`, `libSceVideoOut`, `libSceGnmDriver`), no
   foreign libraries.
4. `ps4_service_imports` — >=4 `sceGnm*` undefined imports including
   `sceGnmSubmitAndFlipCommandBuffers`, `sceGnmSubmitDone`,
   `sceGnmFlushGarlic`; plus `sceAudioOut*`, `scePad*`, `sceUserService*`,
   `sceVideoOut*`.
5. `gnm_backend_symbols` — `createPs4GcmBackend` + `Ps4GnmBackend` defined.
6. `p28_presenter_telemetry_symbols` — `RuntimeStateTelemetry`,
   `Ps4VideoPresenter`, `Ps4VideoPresentation` defined.
7. `real_flow_symbols` — >=9/10 module groups defined and all four critical
   groups `boot`, `gameplay`, `ui`, `story_event` present; records
   `RuntimeEngine` symbol count.

### `state` — telemetry log audit (5 checks)

Parses `telemetry: STATE ...` / `telemetry: STATE_SUMMARY ...` records:

1. `state_records_present` — >=9 records with all fields
   (`seq,name,prev,trigger,detail,frame,elapsed_ms,dwell_ms,visits,coverage`).
2. `state_sequence_consistent` — seq 1..N, `prev` chain, no repeated states,
   visits/coverage matches, non-decreasing frame/elapsed, non-negative dwell.
3. `state_coverage_9_of_9` — all nine record names (`save_load` spelling).
4. `state_order_boot_title_first` — first is `boot`, `title` precedes
   `menu/bar/search/result`.
5. `state_summary_consistent` — exactly one `STATE_SUMMARY`, transitions ==
   STATE count, coverage matches, `missing=none`, `current` == last state.

## Scope and honesty

* The tool checks **structure and wiring evidence**; it does not by itself prove
  gameplay parity or console execution. Reviewer runs still build/test the
  candidate host tree, build the GNM-ON PS4 ELF, execute the host flow test and
  inspect the real `STATE` telemetry log (see
  `reports/helpers/p28-agent-2.md` and `reports/evidence/p28-agent2/`).
* PS4 hardware / console execution remains PENDING — no console is available on
  these runners.
