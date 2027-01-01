# fix12 helper agent-12 evidence — decoded result-script bar-board state

Branch: `agent-12/help-fix12` (parent `e3669f6b790a58703957c60c598b67f14870073f`).

## Original shipping executable

- Path: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
- Size: `151393064` bytes
- SHA-256: `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`
- Recorded in `original_exe_sha256.txt`.

## Disassembly commands (GNU objdump / Binutils 2.44, `C:\mingw64\bin\objdump.exe`)

```powershell
$objdump = 'C:\mingw64\bin\objdump.exe'
$exe = 'C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe'
& $objdump -d --start-address=0x144d74c60 --stop-address=0x144d74cb0 $exe   # tiltboard_execute_144d74c60_144d74cb0.txt
& $objdump -d --start-address=0x144e428b0 --stop-address=0x144e42990 $exe   # tilt_effect_144e428b0_144e42990.txt
& $objdump -d --start-address=0x144e42f40 --stop-address=0x144e42fbb $exe   # reset_effect_144e42f40_144e42fbb.txt
& $objdump -d --start-address=0x144d6d3d0 --stop-address=0x144d6d575 $exe   # remove_all_glasses_144d6d3d0_144d6d575.txt
```

Function ranges end at the final `ret`/padding (`int3`) of each routine; the
next routine starts immediately afterwards (for example `0x144e42990`,
`0x144e42fbb` padding to `0x144e42fc0`, `0x144e43258` padding).

## Confirmed semantics

### `BCS_ChobiCommand_TiltBoard::Execute` `0x144d74c60`

- `0x144d74c69 call 0x144d56740` (root lookup), `0x144d74c76 call 0x144d56ca0`
  (context), board actor `[ctx+0x2a8]` (`0x144d74c80`), null -> return false.
- `0x144d74c8c cmpb $0x0,0x98(%rbx)` reads command byte `+0x98` (`Reset`;
  ctor `0x144d74c30` default 0; schema `BoolProperty @0x98` in
  `analysis/gameplay/p17_agent36_bcs_state_handlers.json`).
- `Reset == 0` -> `0x144d74ca2 call 0x144e428b0` (tilt); `Reset != 0` ->
  `0x144d74c95 call 0x144e42f40` (reset). Always `xor %al,%al` (returns false).

### Tilt effect `0x144e428b0`

- `0x144e428b6 cmpb $0x0,0x6ac(%rcx)`; `jne 0x144e428f1` skips the baseline copy
  when `+0x6ac != 0`.
- When `+0x6ac == 0`: copies 24 bytes from `[[actor+0x3b0]+0x160]`
  (`movups 0x160`) and `+0x170` (`movsd 0x170`) to `actor+0x690` / `+0x6a0`
  (`+0x690..0x6a8`), then `0x144e428ea movb $0x1,0x6ac(%rcx)`.
- Always: `0x144e428f6 movl $0,0x6a8(%rcx)`, `0x144e42900 movb $0x1,0x6ad(%rcx)`,
  loads the `+0x690` transform to the stack, sets `dl=1`, calls
  `0x14270a4c0`, calls virtual slot `*0x488(%rax)`, and when `[actor+0x330] != 0`
  calls `0x142893350(actor, 0.0, ...)`. Returns at `0x144e4298a`.
- Consequence: repeated `Reset=false` keeps the first saved baseline and
  re-applies the tilt; `+0x6ac` stays 1 and `+0x6ad` is set to 1.

### Reset effect `0x144e42f40`

- `0x144e42f46 cmpb $0x0,0x6ac(%rcx)`; `je 0x144e42fb5` (epilogue) -> no-op
  when `+0x6ac == 0`.
- When `+0x6ac != 0`: loads `actor+0x690..0x6a8` to the stack, calls
  `0x14270a4c0`, `0x144e42f93 movw $0x0,0x6ac(%rdi)` clears both `+0x6ac`
  (saved baseline flag) and `+0x6ad` (tilt flag), calls `0x144e440d0(actor)`,
  moves `al` into `dl`, and calls virtual slot `*0x488(%rax)`. Returns at
  `0x144e42fba`.

### `BCS_ChobiCommand_RemoveAllGlasses::Execute` `0x144d6d3d0`

- Root/context lookup, `0x144d6d3ff mov 0x1e8(%rax),%rdi` resolves the board
  object; `+0x310` = glass `TArray` data pointer, `+0x318` = element count
  (`0x144d6d470`/`0x144d6d47c`).
- `0x144d6d4b5 call 0x14115d520` snapshots the array; loop `0x144d6d4e4..0x144d6d538`
  calls `0x144d6d52c call 0x144dc6a40(rdi, glass)` for every valid entry
  (`0x144d6d4ec..0x144d6d459` validity check); closes with `0x1411c4430` free
  and `xor %al,%al` (returns false). The live array is emptied.

## Decoded script evidence

Source: `analysis/gameplay/event_scripts_decoded.json` and
`analysis/gameplay/story_bundle.json` (loaded by the tests).

| Script | Export | Class | Decoded properties |
| --- | --- | --- | --- |
| `Battle/CS_Battle_Win` | 56 | `BCS_ChobiCommand_RemoveAllGlasses_1` | none |
| `Battle/CS_Battle_Win` | 77 | `BCS_ChobiCommand_TiltBoard_1` | `Reset: BoolProperty = true` |
| `Battle/CS_Battle_Win` | 78 | `BCS_ChobiCommand_TiltBoard_0` | none (ctor default `Reset=false`), nested in `If_9` FamOverkill branch |
| `Event/EVENT_010/CS_EVENT_010_00` | 22 | `BCS_ChobiCommand_RemoveAllGlasses_1` | none |
| `Event/EVENT_010/CS_EVENT_010_00` | 31 | `BCS_ChobiCommand_TiltBoard_1` | `Reset = true` |
| `Event/EVENT_010/CS_EVENT_010_00` | 32 | `BCS_ChobiCommand_TiltBoard_0` | none, nested in `If_1` FamOverkill branch |
| `Event/EVENT_110/CS_EVENT_110_00` | 23 | `BCS_ChobiCommand_TiltBoard_0` | none, overkill branch (`If_1` FamOverkill -> `Jump_0` to Label_2 at order 24; TiltBoard at order 38; `Jump_1` skips branch when false); no Reset in script |
| `Battle/CS_Battle_Draw` | 17 | `BCS_ChobiCommand_RemoveAllGlasses_1` | none |
| `Battle/CS_Battle_Lose` | 16 | `BCS_ChobiCommand_RemoveAllGlasses_1` | none |
| `Event/EVENT_000/CS_EVENT_000_01` | 53 | `BCS_ChobiCommand_RemoveAllGlasses_0` | invoked by `CS_EVENT_000_00` export 71 `CBS_Command_RunScript_23` (path `.../EVENT_000/CS_EVENT_000_01`); nested VM events are reported under the caller `execution.script = CS_EVENT_000_00` |

The VM serializes `reset` only when the decoded export carries the `Reset`
property (see `ScriptVm::handle_typed_command`); absent key therefore means
`Reset=false` (matching the native ctor default 0).

## Test/build evidence

Fresh Release Ninja configure (4 cores; MinGW g++ 14.2.0, CMake 3.31.6,
Ninja 1.13.2):

```powershell
& 'C:\Program Files\CMake\bin\cmake.exe' -G Ninja -DCMAKE_BUILD_TYPE=Release `
  -DCMAKE_CXX_COMPILER=C:/mingw64/bin/c++.exe `
  -DCMAKE_MAKE_PROGRAM=C:/ProgramData/Chocolatey/bin/ninja.exe `
  -DDG_BUILD_TESTS=ON C:\dgps4-a12\repo
& 'C:\Program Files\CMake\bin\cmake.exe' --build . -j 4
& 'C:\Program Files\CMake\bin\ctest.exe' -j 4 --output-on-failure
```

- `ctest_202_pass.txt`: `100% tests passed, 0 tests failed out of 202`.
- `board_state_tests.txt`: new `dg_fix12_agent12_board_state_tests` 5/5 pass.
  Full round (seed 20261229): `executions=56 tilt_events=2 tilt_cmds=1
  baseline_saves=1 reset_cmds=1 restored=1 noops=0 baseline_saved=0 tilted=0
  remove_all_glasses=3`.
- `runtime_engine_tests.txt`: `dg_ps4_runtime_engine_tests` PASS with
  `tilt_cmds=1 baseline_saves=1 reset_cmds=1 restored=1 noops=0
  baseline_saved=0 tilted=0 remove_all_glasses=3`.
- `story_event_bridge_tests.txt`: `dg_story_event_bridge_tests` 4/4 pass;
  full-round bridge line `executions=56 events=658 routed=333 lifecycle=167
  control=158 typed=333 unrouted=0 endings=1 ending_shows=1 ending_hides=1
  bgm_plays=6 bgm_stops=2 se_plays=17 dialogue=78 wait=13`.
- `full_round_trace_seed20261229.txt`: `dg_gameplay_session_trace.exe
  full_round --seed 20261229` — 577 entries, `ticks=32`,
  `hash=52befc0c2a90a8c3` (unchanged from parent `e3669f6b`).
