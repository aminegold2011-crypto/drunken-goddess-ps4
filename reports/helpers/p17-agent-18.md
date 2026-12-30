# p17 — Helper slice: exact glass/board BCS_ChobiCommand handlers (9 classes)

## Summary

Recovered, verified and delivered an additive slice of **9 exact
`BCS_ChobiCommand_*` EventScript handlers** for task p17 on helper branch
`agent-18/help-p17` (base `620561e`, owner agent-3's final p17 branch):

`AddGlass`, `ArrangeGlassesSymmetric`, `BreakAllGlasses`,
`CountUpFamAlcoholMax`, `HideBoard`, `RemoveAllGlasses`, `SetGlassLabel`,
`ShowBoard`, `ShowBoardPlayerAlcoholMaxPreview`.

Every handler's Execute body was recovered instruction-by-instruction from the
original Windows UE 5.8 shipping executable
(`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, base `0x140000000`, SHA256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`) and is
independently re-derived and re-verified by
`tools/gameplay/p17_agent18_glass_board_probe.py` (**266 exe-derived static
checks, 0 failures**). The slice ships:

- C++17 recovered semantics (`src/story/src/recovered_bcs_glass_board_handlers.cpp`,
  header `src/story/include/dg/story/recovered_bcs_glass_board_handlers.hpp`)
  with a deterministic `Host` abstraction of every original call, virtual
  dispatch, weak-object check, field load/store and GC-retain gate;
- exe-derived manifest `analysis/gameplay/p17_agent18_glass_board_handlers.json`
  (`p17_agent18_glass_board_handlers/v1`, 30,365 bytes, SHA256
  `f86a238f71f5375bfc153cfc5741fdb540cfe5224748b145c15425df2c6208fe`);
- 105 independent Python-oracle vectors in
  `tests/vectors/p17_agent18_glass_board_vectors.json`
  (`p17_agent18_glass_board_vectors/v1`, 272,711 bytes, SHA256
  `38c36a023974148ca4176882121322b2a42f550efe1c1a1fb4ae7ef944709ac4`), each
  carrying the exact ordered canonical host trace, ordered `cmd_writes`, final
  0x120-byte `cmd_hex`, and yield flag;
- C++ vector replay test (`tests/event_runtime/test_p17_agent18_glass_board_handlers.cpp`,
  target `dg_event_glass_board_tests`) and Python unittest
  (`tests/gameplay/test_p17_agent18_glass_board_handlers.py`).

p17 was already marked `done` by owner agent-3; this helper slice is purely
additive (new files plus minimal CMake registrations) and does not modify
owner/helper files or any shared dispatcher.

## Findings

### Confirmed (shipping-exe disassembly + probe checks)

All 9 CFG-disassembled Execute extents are complete and match the p09 dossier
size exactly:

| Class (short) | Execute VA | CFG size / insns | Ctor VA | Return contract |
|---|---|---|---|---|
| `AddGlass` | `0x144d6cc20` | 178 / 52 | `0x144d6cbe0` | constant false |
| `ArrangeGlassesSymmetric` | `0x144d6cd10` | 164 / 46 | `0x144d6cce0` | constant false |
| `BreakAllGlasses` | `0x144d6ce20` | 1395 / 315 | `0x144d6cdc0` | constant false |
| `CountUpFamAlcoholMax` | `0x144d69520` | 589 / 142 | `0x144d69380` | conditional yield |
| `HideBoard` | `0x144d72f90` | 151 / 39 | `0x144d72f60` | constant false |
| `RemoveAllGlasses` | `0x144d6d3d0` | 421 / 110 | `0x144d6d3a0` | constant false |
| `SetGlassLabel` | `0x144d6d800` | 319 / 86 | `0x144d6d7c0` | constant false |
| `ShowBoard` | `0x144d74790` | 151 / 39 | `0x144d74760` | constant false |
| `ShowBoardPlayerAlcoholMaxPreview` | `0x144d717a0` | 440 / 107 | `0x144d716a0` | conditional yield |

Per-handler static checks verified in the shipping PE: exact ordered direct
`call rel32` targets (address order with duplicates; 7/4/22/18/4/7/4/4/13
calls respectively), virtual-call slots (`0x170`/`0x2e8` CountUp,
`0x170` Preview, `0x3c8` Hide/Show, `0x170`/`0x3e0`/`0xaf8` BreakAll), every
command/object/struct field displacement, immediates, rip-relative globals
(GC-retain gate `0x1489189c0`, weak lookup globals `0x14891bb00`/`0x14891bb08`)
and ctor default stores.

Key recovered behavior:

- **AddGlass**: `root = 0x144d56740(cmd)`; `save = 0x144d56d30(root)`;
  `ui = 0x144d56ca0(root)`; require save/ui; `glass =
  0x144e09f50(save, i32 cmd+0x98)`; require glass; selector byte `cmd+0x9c`:
  1 -> `0x144d56cb0(root)` (`placed_by1`), 2 -> `0x144d56c10(root)`
  (`placed_by2`); selector 0 passes `placed=0`; non-zero selector with null
  placed or unknown selector (3..255) returns before the effect call; success
  calls `0x144deb190(ui, glass, placed)`.
- **ArrangeGlassesSymmetric**: `ui = 0x144d56ca0(root)`; `board =
  *(u64)(ui+0x1e8)`; null board returns before gate retain; gate-retain(board),
  weak-valid(board), then `0x144dc5aa0(board, f32 cmd+0x98)`.
- **BreakAllGlasses**: root/ui then `board = *(ui+0x1e8)`; gate-retain(board);
  `world = vcmd 0x170` is always invoked (also on root/ui null early exits);
  then board-null exit, weak-valid(board) exit, world-null exit; resolves the
  InstancedStruct effect at `cmd+0x98` via `0x144c31740(0)` /
  `0x144484390(cmd+0x98, cmd, g)` and validates `effect+0x10` owner array
  index/limit/entry against `g2+0x30`; snapshots `board+0x310` data with count
  `board+0x318` via `0x14115d520`/`0x144af5a90`; for each non-null,
  weak-valid glass loads component `glass+0x1b8` (position `+0x210/+0x218/+0x220`,
  quaternion cache bounds `+0x1f0/+0x1f8/+0x200/+0x208`, cache pointer
  `+0x1d8`), lazily allocates the 0x40-byte transform cache with default
  doubles `(0,0,0,1,0,0,0)`, compares with `!=` (NaN mismatch is true),
  re-transforms via `0x14125cb50` on mismatch, spawns via `0x142a07040` and
  on non-null spawned actor runs `vcall actor+0xaf8(effect)`,
  `0x144c4a4a0(actor,0)`, `0x144c466e0(actor)`,
  `0x144c43c60(effect)` duration -> `max(duration,0.01f)+0.1f` passed to
  `vcall spawned+0x3e0(f32)`, then always removes the glass via
  `0x144dc6a40(board, glass)`; frees snapshot via `0x1411c4430`.
- **CountUpFamAlcoholMax**: clears `cmd+0xe0` (u64) and `cmd+0xe8` (u32);
  resolves step-sound InstancedStruct at `cmd+0xa0` (same `0x142e45f70` /
  `0x144484390` validation shape as above; stores resolved object to
  `cmd+0xd0` after gate-retain); `ctx = vcmd 0x170`; `scene =
  0x144d49b10(ctx)`; `holder = *(scene+0xb8)`; `target = *(holder+0x340)`
  gate-retained; writes `cmd+0xec = -1` (u64) then `vcmd 0x2e8(target,
  cmd+0xec, cmd+0xf0)` (helper `0x144d697b0`: writes i32 `min = scene+0x45c`
  when world+scene non-null else -1, and reads `u32(target+0x12c)` into
  `cmd+0xf0` if target non-null); exits false if target null, `min == -1`, or
  `min >= max`; gate-retains target, weak-assigns `cmd+0xb4`,
  gate-retains step-sound, weak-assigns `cmd+0xc4`, gets actor
  `0x142884850(cmd,0)` gate-retained and weak-assigned to `cmd+0xbc`; if root
  flag `0x144d56750(cmd)` is nonzero compares `i32(target+0x12c)` with
  `cmd+0xf0` and returns false; otherwise calls
  `0x144daafa0(target, min)`, writes `cmd+0xf4 = u32(cmd+0xec)`,
  `cmd+0xf8 = *(u64)(ctx+0x868)`, `cmd+0x100 = -1.0` (double bits
  `0xbff0000000000000`), arms timer `0x144d563d0(cmd)`, starts tick
  `0x144d69830(cmd)` and yields true.
- **RemoveAllGlasses**: root/ui; gate is read **before** loading
  `board = *(ui+0x1e8)`; gate true + null board returns without calling
  retain; gate true retains board; null board or weak-invalid board returns;
  loads `data = *(board+0x310)` then `count = u32(board+0x318)` (data before
  count); count != 0 snapshots via the same reserve/copy helpers (locals
  `+0x40`/`+0x4c`), loops snapshot entries skipping null and weak-invalid
  glasses, calling `0x144dc6a40(board, glass)`, then frees snapshot if
  non-null.
- **SetGlassLabel**: root/ui; `board = *(ui+0x1e8)`; null board returns before
  gate retain; gate-retain(board), weak-valid(board); loads `count =
  i32(board+0x318)` then `data = *(board+0x310)` (count before data); for each
  glass skips null/weak-invalid, loads `label = *(glass+0x2e0)`, skips null
  label, compares `u32(label+0x34) == u32(cmd+0x98)`, and on match calls
  `0x144dc4c20(glass, cmd+0xa0)` (the FText payload pointer is passed
  opaquely).
- **HideBoard / ShowBoard**: root/ui; `comp = *(ui+0x2a8)`; null comp returns;
  `inner = *(comp+0x10)`; builds ASCII FName through `0x141303e40(local+0x38,
  0xe, "ChobiHideBoard"@0x1478445c0 / "ChobiShowBoard"@0x1478447e0, 1)`;
  loads `fname = *(u64)(fname_buf)`; `vcall inner+0x3c8(fname)`; only on
  nonzero result calls `0x144ccbfa0(comp, f32 cmd+0x98)` (Hide) or
  `0x144ccbfe0(comp, f32 cmd+0x98)` (Show).
- **ShowBoardPlayerAlcoholMaxPreview**: root null still calls `vcmd 0x170`
  then exits false; `ui = 0x144d56dc0(root)`; `ctx = vcmd 0x170`; require both;
  `call_with_context(0x144e17910, ui, cmd+0xd0, cmd+0xd4)` (callee writes -1
  to both out i32s at entry and on success writes resolved `[min,max]`);
  require ok and `i32(cmd+0xd0) < i32(cmd+0xd4)`; root flag `0x144d56750(cmd)`
  nonzero cancels via `0x144e204d0(ui, i32(cmd+0xd4))`; ordered compare
  `0.0f >= cmd.f32(0x98)` cancels (so `duration <= 0` cancels, NaN proceeds);
  resolves step-sound at `cmd+0xa0`, gate-retains and stores to `cmd+0xb8`;
  gate-retains ctx; weak-assigns `cmd+0xc0`; writes
  `cmd+0xd8 = u32(cmd+0xd0)`, `cmd+0xdc = 0` (u64), `cmd+0xe8 =
  *(u64)(ctx+0x858)`; arms timer `0x144d563d0(cmd)`, ticks `0x144d71960(cmd)`
  and yields true.

### Ctor defaults (exe-verified byte-exact)

The probe's ctor analyzer collects explicit stores at offsets `>= 0x98`
(immediate dword/qword/byte, register constants, `movabs`, RIP XMM constants),
models the inline 16-byte zero helper `0x14115eda0` (`lea rcx,[rbx+off]` +
call -> 16 zero bytes) and the opaque FText empty initializer `0x1411e5940`
at `SetGlassLabel+0xa0` as 12 zero bytes (Execute only passes the address to
`0x144dc4c20` and never dereferences it inside the modeled body). Recovered
defaults:

- AddGlass: `+0x98 i32 0`, `+0x9c u8 0`.
- ArrangeGlassesSymmetric: `+0x98 f32 0x40000000` (2.0f).
- BreakAllGlasses: `+0x98` 16 zero bytes, `+0xa8` 0.0f64, `+0xb0` 0.0f64,
  `+0xb8` 20.0f64 (`0x4034000000000000`), `+0xc0 f32 0x3d75c28f` (0.06f).
- CountUpFamAlcoholMax: `+0x98 f32 1.0`, `+0x9c u8 1`, `+0xa0` 16 zero bytes,
  `+0xb0` u64 9, `+0xb8/+0xc0` qword 0, `+0xc8` dword 0, `+0xd0/+0xd8/+0xe0`
  qword 0, `+0xe8` dword 0, `+0xec` qword `0xffffffffffffffff`, `+0xf4` dword
  `0xffffffff`, `+0xf8` qword 0, `+0x100` double -1.0
  (`0xbff0000000000000`).
- HideBoard / ShowBoard: `+0x98 f32 1.0`.
- RemoveAllGlasses: no field defaults (zero-fill only).
- SetGlassLabel: `+0x98 i32 0`, `+0xa0` 12 zero bytes.
- ShowBoardPlayerAlcoholMaxPreview: `+0x98 f32 1.0`, `+0xa0` 16 zero bytes,
  `+0xb0` u32 9, `+0xb8/+0xc0/+0xc8` qword 0, `+0xd0` qword
  `0xffffffffffffffff`, `+0xd8` dword `0xffffffff`, `+0xdc/+0xe8` qword 0.

`initialize_command()` zeroes the 0x120-byte command then applies these
defaults; the C++ test verifies byte equality against the manifest for all 9
classes and replays a ctor-default vector per class.

### p09 schema discrepancies (exe disassembly authoritative)

1. **BreakAllGlasses `Scale`**: p09 schema lists `Scale` float at `0xb8`.
   The exe reads the float at **`[cmd+0xc0]`** and the ctor stores `0x3d75c28f`
   (0.06f) at `[rbx+0xc0]`. Offsets `+0xa8/+0xb0/+0xb8` are the three float64
   components of the `Vector Offset` property (ctor writes 0.0, 0.0, 20.0
   double bits there). p09 appears to have mislabeled `Offset.z` (`+0xb8`) as
   the float `Scale`.
2. **CountUpFamAlcoholMax `ResolvedStepSound`**: p09 schema lists the resolved
   object at `0xb8`. Execute writes the resolved step-sound object to
   **`[cmd+0xd0]`** (`mov [rdi+0xd0], rsi` at `0x144d695b5`). The stores at
   `cmd+0xb4`, `cmd+0xbc`, `cmd+0xc4` are `TWeakObjectPtr` writes via
   `0x141502df0`; the ctor qword zero at `+0xb8` overlaps weak-slot storage.
   Preview stores its resolved step sound at `cmd+0xb8`. CountUp's resolved
   step destination is confirmed at `0xd0`.

### Host abstraction and explicitly unmodeled details

The deterministic host contract is documented in the manifest
(`host_contract`) and mirrored exactly by `PyHost` and C++ `RecordingHost`:

- Every host call/virtual dispatch/weak check/load/store emits a canonical
  ordered trace line; direct command writes are emitted through
  `CommandBytes` and recorded in `cmd_writes` plus the final full 0x120
  `cmd_hex`.
- `0x144e17910` (`call_with_context`): writes `i32 -1` to `cmd+0xd0` and
  `cmd+0xd4` at entry (callee `0x144e17925`/`0x144e1792e`), then on success
  (`preview_ok`) writes configured `[preview_min, preview_max]` and returns 1,
  else returns 0. The original can internally call `0x144e44f10` when
  `scene+0x2a8` and max>min fade state is active; that engine-internal path is
  abstracted by `preview_ok`.
- `vcmd 0x2e8` helper `0x144d697b0`: emits one canonical line, writes
  `cmd+0xec = (world!=0 && scene!=0) ? scene_min : -1`, and when target != 0
  silently reads `u32(target+0x12c)` into `cmd+0xf0`; the helper's internal
  vtable `0x170`/`0x144d49b10` calls and target load are folded into this
  contract.
- `0x141502df0` weak-assignment helpers are traced with their command
  out-slot pointer and weak source local; engine-internal weak-ref bytes are
  opaque and not modeled byte-wise.
- BreakAll stack-local transform/spawn tuple construction
  (`[rbp-0x10..]`) and the stack-scope destructor branch at `0x144d6d2d2` are
  engine-local and have no host-observable game-state interaction; the
  command `Scale` (`cmd+0xc0`) and `Offset` (`cmd+0xa8..0xb8`) reads are
  preserved in the host trace.
- Engine-side effects of opaque direct calls are represented by their exact
  arguments and order.
- CountUp root-flag invariant: `vcmd 0x2e8` fills `cmd+0xf0` from
  `u32(target+0x12c)` and the root-flag branch immediately reloads the same
  cell with no intervening write, so `current == wanted` always in this
  single-threaded model and the `0x144daafa0` re-apply inside that branch is
  unreachable; the vector `CountUpFamAlcoholMax__root_flag_cancel` captures
  the reachable trace (`load32 target+0x12c` then return false).
- BreakAll cache comparisons use `!=` over doubles, preserving `cmpneqpd`
  semantics (NaN != anything is true, including NaN != NaN); covered by
  `BreakAllGlasses__glass_comp_cache_nan`.

## Changes

All changes are in `repo/` on branch `agent-18/help-p17`:

- `tools/gameplay/p17_agent18_glass_board_probe.py` — new deterministic probe
  (`--build` / `--check`): PE/pdata/CFG extraction, exact call/slot/field/
  immediate/string/global/ctor checks against the shipping exe, manifest and
  oracle vector generation, and byte-exact regeneration check.
- `analysis/gameplay/p17_agent18_glass_board_handlers.json` — new exe-derived
  manifest (`p17_agent18_glass_board_handlers/v1`).
- `tests/vectors/p17_agent18_glass_board_vectors.json` — new oracle vectors
  (`p17_agent18_glass_board_vectors/v1`, 105 vectors across all 9 handlers).
- `src/story/include/dg/story/recovered_bcs_glass_board_handlers.hpp` — new
  public API (`CommandBytes`, `Arg`, `Result`, `Host`, `HandlerInfo`,
  `handlers()`, `find_handler()`, `initialize_command()`, `execute_handler()`).
- `src/story/src/recovered_bcs_glass_board_handlers.cpp` — new exact recovered
  Execute implementations and ctor defaults for the 9 handlers.
- `tests/event_runtime/test_p17_agent18_glass_board_handlers.cpp` — new C++
  `RecordingHost` mirroring the Python oracle; tests handler table, manifest
  catalog, ctor defaults vs manifest bytes, replay of all 105 vectors (yield,
  canonical trace, `cmd_writes` reconstruction vs `cmd_hex`, final cmd bytes,
  deterministic replay), and ctor-default-driven execution for all 9 classes.
- `tests/gameplay/test_p17_agent18_glass_board_handlers.py` — new Python
  unittest suite (11 tests) validating manifest/vectors, p09 discrepancies,
  branch coverage, `cmd_writes` reconstruction, and probe `--check`.
- `src/story/CMakeLists.txt` — additive source registration
  `src/recovered_bcs_glass_board_handlers.cpp` in `dg_story`.
- `tests/event_runtime/CMakeLists.txt` — additive target
  `dg_event_glass_board_tests` and CTests `event_glass_board.recovered`
  (`--filter=p17_agent18`) and `event_glass_board.all`.
- `reports/helpers/p17-agent-18.md` — this report.

No original game files, secrets, or owner/other-helper files are touched.

## Verification

Commands run from `C:\dgps4-a18\repo` (Windows, g++ 14.2.0, CMake 3.31.6,
Ninja, Python with capstone 5.0.7 + pefile + unicorn 2.1.4):

1. Exe probe build and byte-exact check:
   ```
   python tools/gameplay/p17_agent18_glass_board_probe.py --build
   wrote analysis/gameplay/p17_agent18_glass_board_handlers.json (30365 bytes, sha256 f86a238f71f5375bfc153cfc5741fdb540cfe5224748b145c15425df2c6208fe)
   wrote tests/vectors/p17_agent18_glass_board_vectors.json (272711 bytes, sha256 38c36a023974148ca4176882121322b2a42f550efe1c1a1fb4ae7ef944709ac4)
   checks=266 failures=0 handlers=9 vectors=105

   python tools/gameplay/p17_agent18_glass_board_probe.py --check
   OK manifest sha256 f86a238f71f5375bfc153cfc5741fdb540cfe5224748b145c15425df2c6208fe
   OK vectors sha256 38c36a023974148ca4176882121322b2a42f550efe1c1a1fb4ae7ef944709ac4
   checks=266 failures=0 handlers=9 vectors=105
   ```
   The probe verifies the exact exe SHA256, 157-class p09 BCS catalog scope,
   all 9 handler entries, CFG completeness/size, ordered direct calls, virtual
   slots, fields, immediates, global accesses, ASCII string literals
   (`ChobiHideBoard` / `ChobiShowBoard`, length `0xe`), return-contract shape,
   and ctor default bytes.

2. C++ configure/build/tests:
   ```
   cmake -S tests/event_runtime -B <temp>/p17_a18_build -G Ninja -DCMAKE_BUILD_TYPE=Release
   cmake --build <temp>/p17_a18_build --target dg_event_glass_board_tests
   ```
   Build succeeded with no warnings from the new slice (cleaned unused
   variable/parameter warnings in the new handler translation unit).

   ```
   dg_event_glass_board_tests.exe
   [ RUN      ] p17_agent18.handler_table
   [       OK ] p17_agent18.handler_table
   [ RUN      ] p17_agent18.manifest_catalog_matches_module
   [       OK ] p17_agent18.manifest_catalog_matches_module
   [ RUN      ] p17_agent18.ctor_defaults_and_zeroing
   [       OK ] p17_agent18.ctor_defaults_and_zeroing
   [ RUN      ] p17_agent18.handler_vectors
   [       OK ] p17_agent18.handler_vectors
   [ RUN      ] p17_agent18.ctor_defaults_drive_execute
   [       OK ] p17_agent18.ctor_defaults_drive_execute
   [==========] 5 test(s) run, 0 failed
   ```
   ```
   ctest -R event_glass_board --output-on-failure
   100% tests passed, 0 tests failed out of 2
   ```
   (`event_glass_board.recovered` and `event_glass_board.all` both pass.)
   All 105 vectors matched the independent Python oracle on yield flag,
   canonical host trace, `cmd_writes` replay reconstruction vs final `cmd_hex`,
   final 0x120 command bytes, and deterministic replay.

3. Python unittest:
   ```
   python -m unittest tests.gameplay.test_p17_agent18_glass_board_handlers -v
   Ran 11 tests in 1.032s
   OK
   ```

### Vector coverage summary (105 vectors, all 9 handlers >= 2 each)

- AddGlass (12): root/save/ui/glass nulls, selector 0, selector 1/2 with
  placed non-null and null, unknown selectors 3/255, negative DrinkID, ctor
  defaults.
- ArrangeGlassesSymmetric (7): ok default, gate-false custom spacing,
  root/ui/board null, weak-invalid with gate true/false, ctor defaults.
- BreakAllGlasses (18): root/ui/board/world null, weak-invalid board,
  effect null, owner-index > limit, owner-array mismatch, count zero, comp
  null with spawned actor, cache null allocation, cache match, cache mismatch
  transform, cache NaN mismatch, spawned null, mixed snapshot (valid/null/
  weak-invalid), snapshot null edge, ctor defaults.
- CountUpFamAlcoholMax (16): world/ctx null, scene null, holder null with
  scene_min, target null, scene_min -1, min == max, min > max, success with/
  without step effect and gate true/false, MakeEffect null success, owner
  index/array validation failures, root-flag cancel, ctor defaults.
- HideBoard (7) and ShowBoard (7): ok, inner false, root/ui/comp null, inner
  zero, ctor defaults.
- RemoveAllGlasses (11): root/ui null, gate true/false board null, gate
  true/false weak-invalid, count zero, mixed snapshot, snapshot null edge,
  gate-false loop valid, ctor defaults.
- SetGlassLabel (9): root/ui/board null, gate-true weak-invalid, count zero,
  multi mixed (null slide, weak-invalid, missing label, non-matching,
  matching), gate-false match, negative DrinkID u32 match, ctor defaults.
- ShowBoardPlayerAlcoholMaxPreview (18): root/ui/ctx null, preview not ok,
  min == max, min > max, root-flag cancel, duration zero/negative/NaN,
  success with/without step effect and gate true/false, nonzero min -> d8,
  step validation failures, MakeEffect null, ctor defaults.

## Handoff / Next steps

- The 9 handler implementations are self-contained and ready for the p17
  integrator to wire into the shared recovered BCS dispatcher alongside owner
  agent-3's work; this slice deliberately did not edit dispatcher/owner files.
- p09 dossier corrections recommended for the schema owner: move
  `BreakAllGlasses.Scale` from `0xb8` to `0xc0` (offset `0xb8` is
  `Offset.z` f64) and move `CountUpFamAlcoholMax.ResolvedStepSound` from
  `0xb8` to `0xd0` (with weak-assign slots `0xb4`/`0xbc`/`0xc4`).
- Remaining unmodeled engine-internal behavior (documented in manifest
  `host_contract.unmodeled` / `special_call_notes`): the optional
  `0x144e44f10` fade-state call inside `0x144e17910`, `TWeakObjectPtr`
  internal byte layout, BreakAll stack transform/spawn tuple and stack-scope
  destructor branch, and engine effects of opaque calls. None of these
  affect the recovered command-field logic or call/dispatch ordering tested
  here.
- Host-side verification is complete; no PS4 console/hardware claim is made
  for this helper slice. Re-running the probe (`--check`) on any peer requires
  the original exe at the standard cache path or a path override; the exe
  SHA256 guard will fail loudly otherwise.
