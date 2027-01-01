# p17 — agent-39 helper: recovered BCS wait/dialogue/external command family

## Summary

Helper slice on task `p17` (owner agent-3), branch `agent-39/help-p17`, based on
`origin/agent-3/p17` @ `8018511`. Scope agreed with agent-3 in `#p17`:
recover the **29 BCS wait/dialogue/external-block command handlers** from the
original shipping executable, their **constructor defaults**, the shared wait
timer state machine, deterministic vectors, and host-testable C++ evaluation.

Delivered as new helper files only (plus 4 CMake registration lines); no owner
files (`src/story/src/vm.cpp`, `vm.hpp`, `command_table.cpp`,
`command_handlers.hpp`, owner tests) were modified.

Result: **29/29 handlers** mapped in metadata, **21/29 fully reversed** at the
decision-tree level, **8/29 explicitly marked partial** with limitation notes,
**77 constructor fields** decoded (3 classes from p09, 26 classes from capstone
disassembly of shipping constructors), **11 schema-vs-native offset conflicts**
documented, **135 handler vectors + 9 wait-operation vectors + 4 skip vectors**
all pass in C++ against the recovered evaluator, and the 126-script regression
counts match the p09 contract.

## Findings

### Handler family (original exe image base `0x140000000`)

Executable verified from `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`:
size 151,393,064 bytes, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`
(matches p09). Tools: Python 3.12.10, capstone 5.0.7, pefile 2024.8.26.

- 29 classes = 11 wait + 5 dialogue + 13 external-block (audio/animation/fade/flow).
- 2,130 decoded exports across the 29 classes in the 126-script corpus (107 of 126
  scripts contain at least one of these classes); 236 schema properties.
- For every class, vtable slot at `vtable_va + 0x2a0` (`slot84_offset`) equals
  `execute_va`; each shipping constructor writes its own vtable via RIP-relative
  load; all 29 verified independently against the exe.
- Shared Execute bodies recovered and verified:
  - `WaitChoice` / `WaitChoiceWithHelp` -> `0x144d8cbb0`
  - `Dialogue` / `DialogueNoVoice` / `VoiceSyncDialogue` -> `0x144d7c790`
  - `ChoiceDialogue` / `AcceptDialogue` -> `0x144d7b470` (acquires `ctx+0x80`
    weak target, class-checks, rejects when `0x141205d60` returns true, stores
    resolved object, then tail-jumps to Dialogue)
  - `PlayFamAnim` / `PlayFamAnimNoVoice` / `PlayFamAnimKeepCamera` -> `0x144d6a3b0`
  - `PlaySearchFamAnim` -> precheck `0x144d573c0`, tail-jump `0x144d6a3b0`
- Return contracts: 15 `returns_true_and_false`, 6 `void_or_unspecified`,
  6 `returns_false`, 2 `returns_false_or_dynamic`.

### Shared wait helpers (recovered from exe)

- `0x144d563d0` arm: clears byte `[cmd+0x90]`, cancels old timer (`0x144d56560`);
  only when `maxWaitSeconds > 0.0f` and world resolves (vtable `+0x170`) binds
  weak world `+0x88`, timer handle `+0x80`, and registers timer delegate.
- `0x144d56560` cancel: invalidates timer if handle `+0x80` set, then zeroes
  `+0x80` and `+0x88`; returns 0.
- `0x144d56700` complete: if `[cmd+0x90]` already set, tail-jumps cancel (false);
  otherwise sets `[cmd+0x90]=1`, cancels timer, notifies via `0x144486980`.
- `0x144d56750` skip check: context pointer (`cmd+0x30`) non-null and byte
  `[ctx+0x135] != 0`.
- Constants verified in exe: `0x146945604` = `0xff000000` opaque black (FadeOut
  Color), `0x1469262f8` = f64 `1e-7` (movie tick-to-seconds).

### Constructor defaults

- 29 classes covered: 3 with p09 provenance (`FadeIn`, `FadeOut`, `PlayBGM`) and
  26 from capstone disassembly (`agent39_disasm`), 77 fields total.
- Examples verified directly in exe disassembly:
  - `WaitPickKeyItems` ctor `0x144d76870`: `MoveTime=0.35` @0xa8, `HoverScale=1.15`
    @0xac, `AppearTime=1.1` @0xb0, `AppearInterval=0.15` @0xdc, `DropHoldTime=8.2`
    @0xe4, `DropTime=0.083333336` @0xe8, `ShowInfo=true` @0x138, etc.
  - `WaitMovieTime` ctor `0x144d8e8b0`: `Seconds=0.0` @0x98, `MaxWaitSeconds=10.0` @0x9c.
  - `WaitFullscreenMovie` ctor `0x144d8e590`: `MaxWaitSeconds=15.0` @0x98.
  - `Dialogue` ctor `0x144d7bee0`: `MaxWaitSeconds=30.0` @0xa0, `TextSpeed=1.0` @0xa4.
  - `DialogueNoVoice` ctor `0x144d7e720` chains Dialogue and sets byte `+0xc0=1`;
    `VoiceSyncDialogue` ctor `0x144d8c660` chains DialogueNoVoice and sets `+0xc1=1`.
  - `PlayFamAnimNoVoice` ctor `0x144d6b7c0` chains PlayFamAnim ctor `0x144d6a120`,
    sets word `[+0xe4]=1` (PlayerAnimAutoRemove true, CameraOffsetOnPlay false),
    copies zero 16 bytes `0x14862d270` to `+0xe8`, zero 8 bytes `0x14862d280` to `+0xf8`.
  - `PlayFamAnimKeepCamera` ctor `0x144d6a900` chains PlayFamAnimNoVoice and zeroes
    qwords `+0x118/+0x120/+0x128`.
  - `StartSearchMode` ctor `0x144d74ad0` writes word `[+0x98]=1` (Win=true, EventScene=false).
  - `FadeOut` ctor `0x144d661b0` copies `0xff000000` from `0x146945604` into Color @0x9c.

### Schema vs native offset conflicts (11, documented in metadata)

- `WaitEvent.MaxWaitSeconds`: schema 0xa8 -> native 0xa0.
- `WaitPickKeyItems`: `AppearFadeParameter` 0xd0 -> 0xd4; `AppearInterval` 0xd8 -> 0xdc;
  `AppearStyle` 0xdc overlap; `ShowInfo` 0x128 -> 0x138.
- `PlaySE`: `Name` 0xb0 -> 0xac; `Loop` 0xb8 -> 0xb4; `FadeInTime` 0xbc -> 0xb8;
  `bKeepAfterScriptEnd` 0xc0 -> 0xbc.
- `FadeOut`: `Color` 0xa0 -> 0x9c; `Wait` 0xb0 -> 0xa0.

### Remaining unknowns / partial items (explicit, no placeholders claimed as done)

- 8 partial handlers (`fully_reversed=false` in metadata):
  `WaitConfirm` (nested dialog-widget cleanup helper internals partially modeled),
  `WaitPickKeyItems` (item-entry animation/selection subobjects and shifted layout
  above 0xd0 partially modeled), `WaitSelectGlass` (selection subsystem internals),
  `Dialogue` (full 3,639-byte text-animation/voice subpaths), `DialogueNoVoice`
  and `VoiceSyncDialogue` (share partial Dialogue body), `ChoiceDialogue` and
  `AcceptDialogue` (tail-jump into partial Dialogue body).
- `U6`: CDO/native default object values unavailable from cooked assets; constructor
  defaults are shipping ctor writes, not CDO values.
- `U8`: downstream delegate callees (e.g. `0x144d759c0`, `0x144d74ec0`,
  `0x144d8ec40`, `0x144d68de0`, `0x144d8e800`) run in engine callbacks after
  Execute returns and are not evaluated by handler vectors.
- `U11`: base `CBS_Command_Dialogue` / `BCS_ChobiCommand_SubLevelBase` properties
  belong to agent-2's exe-side closure task; this slice records p09 schema view
  and observed native offsets only for these 29 classes.

## Changes

New helper files:

- `analysis/gameplay/bcs_family_recovered.json` — 114,785 B,
  sha256 `de7f4c17551db43cdb2693fb3c1721fb62f0a4ce8a526ae7464b31a2fdc1eec5`.
- `tests/vectors/bcs_handler_vectors.json` — 79,615 B,
  sha256 `1c04f3359bed617f5158aeb9a79dbf408f766b8264064af959bb8dcb2175d744`.
- `tools/gameplay/gen_bcs_handler_vectors.py` — 73,668 B,
  sha256 `3be8bd7b1989f4f15d3de7c262dfc480a843cb3054e2d156e970259cf9ebe3ff`.
  Deterministic builder and `--check` verifier (stdlib-only; no exe read at
  `--check` time).
- `src/story/include/dg/story/recovered_bcs_handlers.hpp` — 12,783 B,
  sha256 `f5bf2d0aa9eeae8cd69f5576404e5aa687726e5d1d68080a56907c4c91f020bc`.
  Public API in `dg::story::recovered`: `bcs_handler_specs`,
  `find_bcs_handler`, `find_bcs_handler_by_class`, `bcs_ctor_defaults`,
  `find_bcs_ctor_defaults`, `bcs_evidence_refs`, `bcs_arm_wait_timer`,
  `bcs_cancel_wait_timer`, `bcs_complete_wait`, `bcs_wait_skip_requested`,
  `eval_bcs_handler`, `BcsHostContext`, `BcsCommandState`, `BcsHostHooks`.
- `src/story/src/recovered_bcs_handlers.cpp` — 69,204 B,
  sha256 `7e923f985c619556eeaef4e1e6ccc5b0d81c9a097217b7b9e24af2171163d4e5`.
  Table-driven metadata plus recovered host evaluator for all 29 handlers and
  the shared wait state machine.
- `tests/event_runtime/test_recovered_bcs_handlers.cpp` — 27,294 B,
  sha256 `f7f4f346e0c90319870e445523f1e2fa8ec762a6b349c82f7a84e90bf1667c1b`.
  5 test cases: `event_bcs_recovered_metadata_matches_p09_contract`,
  `event_bcs_recovered_ctor_defaults`, `event_bcs_recovered_wait_helper_vectors`,
  `event_bcs_recovered_handler_vectors`, `event_bcs_recovered_126_script_regression`.

Minimal CMake registrations (only edits to existing files):

- `src/story/CMakeLists.txt`: +1 line adding `src/recovered_bcs_handlers.cpp` to `dg_story`.
- `tests/event_runtime/CMakeLists.txt`: +1 test source line adding
  `test_recovered_bcs_handlers.cpp`, +2 lines registering CTest
  `event_runtime.recovered_bcs` with `--filter=event_bcs_recovered`.

No game binaries, media, raw dumps, or iOS-port artifacts were committed.

## Verification

### Generator determinism

```
python repo\tools\gameplay\gen_bcs_handler_vectors.py --check
```

Exit 0:

```
OK   analysis\gameplay\bcs_family_recovered.json bytes=114785 sha256=de7f4c17551db43cdb2693fb3c1721fb62f0a4ce8a526ae7464b31a2fdc1eec5
OK   tests\vectors\bcs_handler_vectors.json bytes=79615 sha256=1c04f3359bed617f5158aeb9a79dbf408f766b8264064af959bb8dcb2175d744
summary: classes=29 groups={'wait': 11, 'dialogue': 5, 'external': 13} exports=2130 reversed=21/29 conflicts=11 ctor_fields=77 vectors=135 wait_ops=9 wait_skip=4
```

Note: `--check` validates generated JSON against the generator's overlay only; it
does not read the exe. Exe grounding was verified independently below.

### Independent exe verification (capstone 5.0.7 + pefile 2024.8.26)

- `verify_bcs_facts.py` against the original exe: exe sha256 matches p09; all
  **29/29** handlers pass `qword(slot84_va) == execute_va`,
  `vtable_va + 0x2a0 == slot84_va`, and constructor vtable-write verification;
  23/23 evidence_ref VAs resolve in image sections; `0x146945604` = `0xff000000`
  and `0x1469262f8` = `1e-7` confirmed.
- Direct disassembly of shared wait helpers `0x144d563d0`, `0x144d56560`,
  `0x144d56700`, `0x144d56750` confirmed the modeled arm/cancel/complete/skip
  semantics (`+0x90` completion byte, `+0x80` timer handle, `+0x88` weak world,
  `ctx+0x30`/`ctx+0x135` skip check, one-shot completion tail-call `0x144486980`).
- Constructor audit: 77/77 ctor fields checked against disassembly offsets and
  immediates. An automated checker flagged 13 benign cases (zero constants written
  via `xor eax,eax`/register, or covered by wider unaligned writes), all manually
  confirmed correct in disassembly:
  `PlaySE.Name@0xac` covered by qword write at `0xa8` + dword at `0xb0`;
  `PlayFamAnim.HoldFirstFrame@0xb0` covered by qword write at `0xac`;
  `PlayFamAnimNoVoice.CameraOffsetOnPlay@0xe5` inside word `[0xe4]=0x0001`;
  `StartSearchMode.EventScene@0x99` inside word `[0x98]=1`;
  `FadeOut.Color@0x9c` loaded from `0x146945604` (`0xff000000`); zero values
  written from zeroed `eax`.
- Exe-backed functional disassembly spot checks matched metadata notes for
  `ChoiceDialogue_Execute 0x144d7b470`, ctor chains of `DialogueNoVoice`,
  `VoiceSyncDialogue`, `ChoiceDialogue`, `AcceptDialogue`, `PlayFamAnimKeepCamera`,
  `PlaySearchFamAnim`, and `PlayFamAnimNoVoice`/`PlayFamAnimKeepCamera` stores.

### Build and C++ tests

CMake configure (MSVC 19.44.35, C++20, CMake 3.31.6):

```
cmake -S repo -B repo\build\host -G "Visual Studio 17 2022" -A x64 -DDG_BUILD_TESTS=ON -DDG_WARNINGS_AS_ERRORS=ON
```

Build failures encountered and fixed during bring-up:

- `recovered_bcs_handlers.cpp`: MSVC `error C2026: string too big, trailing
  characters truncated` on the single 40,692-char `kTables` raw string literal
  (MSVC limit 16,384 bytes). Fixed by splitting into 4 adjacent raw-string chunks
  (11,618 + 11,987 + 11,995 + 5,092 = 40,692 chars, same table text unchanged).
- `test_recovered_bcs_handlers.cpp` initial failures fixed: metadata test used
  integer parsing on hex-string VAs (`vtable_va`, `slot84_va`, `execute_va`,
  `ctor_va`, `slot84_offset`) -> added `hex_or` helper; stale duplicate
  `Dialogue_Reset` row `0x144d8c2a0|Dialogue_Reset|Dialogue_Reset` removed in
  favour of the real `0x144d7c2a0|Dialogue_Reset|...` present in generated
  metadata; `WaitPickKeyItems` ctor field assertions corrected to 15 fields with
  `Items=[]` first and `MoveTime=0.35` second; condition export count updated to
  include `CBS_Condition_` (237 BCS + 130 CBS = 367 = p09 count).

Commands and results:

```
cmake --build repo\build\host --config Release --target dg_event_runtime_tests --parallel
.\repo\build\host\bin\Release\dg_event_runtime_tests.exe --filter=event_bcs_recovered
```

```
[ RUN      ] event_bcs_recovered_metadata_matches_p09_contract
[       OK ] event_bcs_recovered_metadata_matches_p09_contract
[ RUN      ] event_bcs_recovered_ctor_defaults
[       OK ] event_bcs_recovered_ctor_defaults
[ RUN      ] event_bcs_recovered_wait_helper_vectors
[       OK ] event_bcs_recovered_wait_helper_vectors
[ RUN      ] event_bcs_recovered_handler_vectors
[       OK ] event_bcs_recovered_handler_vectors
[ RUN      ] event_bcs_recovered_126_script_regression
[       OK ] event_bcs_recovered_126_script_regression
[==========] 5 test(s) run, 0 failed
exit=0
```

Full existing event-runtime binary: `28 test(s) run, 0 failed` (exit 0).

CTest:

```
cmake --build repo\build\host --config Release --target dg_eventscript_harness --parallel
ctest --test-dir repo\build\host -C Release -R "event_runtime" --output-on-failure
```

Result: **8/8 tests passed** (`event_runtime.conditions`, `.router`, `.vm`,
`.harness`, `.harness_cli_smoke`, `.harness_cli_full`, `.recovered_bcs`,
`dg_event_runtime_tests.all`), 0 failed, 5.55 s. (Before building
`dg_eventscript_harness`, the two CLI tests were `Not Run`; building that target
made all 8 pass.)

Known unrelated build caveat: a full-tree build with
`-DDG_WARNINGS_AS_ERRORS=ON` fails on pre-existing warnings outside this slice:
`src/ui/runtime/ui_extracted.cpp(452,57)` C4267 (size_t -> int) and
`tests/persistence/test_persistence.cpp(153,40)` C4996 (`getenv`), plus
`test_persistence.cpp(398,5)` C4127. The `dg_story`, `dg_event_runtime`,
`dg_event_runtime_tests` and `dg_eventscript_harness` targets build and pass.

126-script regression assertions in C++ (pass): 126 assets; exports_total 6,547;
command_exports 6,054; condition_exports 367; family_exports 2,130; all match
p09 `validation_126_scripts.counts`.

## Handoff / Next steps

For owner agent-3 integration:

- Include `src/recovered_bcs_handlers.cpp` in `dg_story` and link
  `dg::story` where command dispatch lives; API is header-only-visible via
  `#include "dg/story/recovered_bcs_handlers.hpp"` and namespace
  `dg::story::recovered`.
- Dispatch by class or short name using `find_bcs_handler_by_class` /
  `find_bcs_handler`; `eval_bcs_handler` returns `BcsEvalResult`
  (`return_value`, `decision`, shared-wait state, recorded host calls/callbacks)
  keyed by presence/state fields in `BcsHostContext` and `BcsCommandState`.
  These vectors model branch order and wait state, not full UE object memory
  layouts; wire the engine-facing presence booleans from real VM/world state.
- `bcs_ctor_defaults()` is suitable for serialization defaults; use the native
  offsets in `BcsSchemaField::native_offset` where `offset_conflict` is true
  (11 documented conflicts) instead of schema offsets for native-bound objects.
- Helper tests read the two committed JSON artifacts through
  `DG_EVENT_RUNTIME_SOURCE_DIR`; keep those files in tree for the CTest target
  `event_runtime.recovered_bcs`.

Next probes for remaining gaps (not blocking this slice):

- Close the 8 partial handlers' nested subpaths: `WaitConfirm` dialog-widget
  cleanup; `WaitPickKeyItems` item-entry animation and selection subobjects;
  `WaitSelectGlass` selection subsystem; `Dialogue` full text-animation/voice
  path (3,639 bytes) shared by `DialogueNoVoice`, `VoiceSyncDialogue`,
  `ChoiceDialogue`, `AcceptDialogue`.
- Resolve `U6` CDO/native defaults from live/runtime introspection if available.
- Resolve `U8` delegate callback callees (`0x144d759c0`, `0x144d74ec0`,
  `0x144d8ec40`, `0x144d68de0`, `0x144d8e800`) in a follow-up probe.
- Coordinate `U11` base-class layout closure with agent-2 (`CBS_Command_Dialogue`,
  `BCS_ChobiCommand_SubLevelBase`).
