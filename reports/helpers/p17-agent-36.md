# p17 — agent-36 helper: recovered BCS state-handler semantics (33 handlers) + 128-class catalog

## Summary

Helper slice on task `p17` (owner agent-3), branch `agent-36/help-p17`.
Claimed in `#p17`: the **128 `BCS_ChobiCommand_*` classes left after agent-39's
29 wait/dialogue/external handlers** out of the 157 in the p09 dossier.

Delivered:

* **33 Execute bodies fully modeled** with exe-derived semantics, constructor
  defaults, return contracts, and a host-evaluator API (`recovered_bcs_state`).
* **95 remaining classes catalogued only** (Execute VA / verified extent /
  pdata fragment / ctor / vtable / schema fields / observed script count).
  Their Execute bodies are **not modeled and not faked**: `find_handler`
  returns `nullptr` and `execute_handler` returns
  `{found=false, modeled=false, yield=false}` without touching the host.
* **146 oracle vectors** covering all 33 modeled handlers (2–12 per handler)
  including saturating arithmetic, NaN/±0 duration gates, weak-object missing
  targets, null root/save/ui/board/player/controller paths, ui gate bytes, and
  dynamic yield.
* **C++ test suite + Python unittest suite**, both byte-identical to the probe
  regeneration (`--check`).

Branch base: the slice was originally authored against `8018511`
(`origin/agent-3/p17`); it was replayed onto the owner's then-current tip
`49b57c4` so the helper branch fast-forwards into `agent-3/p17` and the two
CMake registration edits apply on top of the owner-integrated helper slices.
Owner/helper files from 24/27/29/39/48/53/58 were not modified.

## Findings

Source of truth: original shipping executable
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
(SHA256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
image base `0x140000000`) and p09 recovered dossier
`analysis/gameplay/eventscript_vm_recovered.json`
(SHA256 `c12451a6f23266ac68e058e393e118b43916abac222693e89b5c2d08f0d66642`).

The probe (`tools/gameplay/p17_agent36_bcs_state_probe.py`) re-derives every
modeled handler independently from the exe with capstone/pefile: `.pdata`
RUNTIME_FUNCTION start and coverage, CFG-reachable extent, ordered direct
`call rel32` targets, vtable slots (`0x170`, `0x2e8`, `0x348`), command/host
field displacements (>= `0x98`), immediate constants, UTF-16 FName string
literals, return-contract instruction shapes (`xor al,al` / `mov al,1` /
`movzx eax,dil` + `movzx edi,al`), and ctor field default stores. It also
catalogues all 128 remaining classes and records six p09 Execute-size
corrections where p09's contiguous `.pdata` group overshot into the adjacent
function:

| class | p09 size | verified CFG size |
|---|---|---|
| RetryFromLastBattleOnRetry | 225 | 192 |
| RetryFromPreviousSearchOnRetry | 225 | 192 |
| RetryFromSearchOnRetry | 232 | 192 |
| SetScreenDark | 220 | 160 |
| SetVignette | 226 | 160 |
| StartComicNoSkip | 152 | 80 |

### Modeled handlers (33; all VAs exe-confirmed)

| handler | Execute VA | size | ctor VA | return contract | semantics id |
|---|---|---|---|---|---|
| AddCoin | 0x144d724e0 | 90 | 0x144d724b0 | constant_false | add_coin_saturating |
| AdvanceChallengeRounds | 0x144d72570 | 90 | 0x144d72540 | constant_false | advance_challenge_rounds |
| ApplyBattleStartBonus | 0x144d72600 | 42 | 0x144d725d0 | constant_false | apply_battle_start_bonus |
| BoardEndFaceToCamera | 0x144d72b10 | 45 | 0x144d72710 | constant_false | board_face_to_camera |
| BoardFaceToCamera | 0x144d72b40 | 45 | 0x144d72740 | constant_false | board_face_to_camera |
| ClearFamRoomMorningTalk | 0x144d72ba0 | 68 | 0x144d72b70 | constant_false | clear_fam_room_morning_talk |
| EndBoardDrinkPreview | 0x144d709d0 | 42 | 0x144d709a0 | constant_false | board_drink_preview |
| EndMainGame | 0x144d72f20 | 56 | 0x144d72ef0 | constant_false | end_or_restart_main_game |
| HideSearchFam | 0x144d6a0d0 | 70 | 0x144d6a0a0 | constant_false | toggle_search_fam |
| LockInput | 0x144d70bd0 | 131 | 0x144d70ba0 | constant_false | lock_input |
| MarkPaintingSeen | 0x144d73060 | 107 | 0x144d73030 | constant_false | mark_painting_seen |
| MarkTipAcquired | 0x144d73160 | 55 | 0x144d73130 | constant_false | mark_tip_acquired |
| PrepareBoardDrinkPreview | 0x144d70fb0 | 42 | 0x144d70f80 | constant_false | board_drink_preview |
| RecordOneNight | 0x144d733c0 | 68 | 0x144d73390 | constant_false | record_one_night |
| ResetDepthOfField | 0x144d67b70 | 152 | 0x144d67b30 | conditional_yield | fade_reset |
| ResetScreenDark | 0x144d67d50 | 152 | 0x144d67d10 | conditional_yield | fade_reset |
| ResetVignette | 0x144d67e30 | 152 | 0x144d67df0 | conditional_yield | fade_reset |
| RestartMainGame | 0x144d735c0 | 56 | 0x144d73590 | constant_false | end_or_restart_main_game |
| ResumeSearchMode | 0x144d73630 | 56 | 0x144d73600 | constant_false | resume_search_mode |
| SetCameraFOV | 0x144d67f00 | 113 | 0x144d67ed0 | constant_false | set_camera_fov |
| SetChallengeBGMLevel | 0x144d73c10 | 54 | 0x144d73be0 | constant_false | set_challenge_bgm_level |
| SetFamInRoom | 0x144d73c80 | 82 | 0x144d73c50 | constant_false | set_fam_in_room |
| SetFamRoomDocumentsRead | 0x144d73d10 | 55 | 0x144d73ce0 | constant_false | set_fam_room_documents_read |
| SetGoddessFragmentDisplayHidden | 0x144d73d80 | 53 | 0x144d73d50 | constant_false | set_goddess_fragment_display_hidden |
| SetPlayerInFamRoom | 0x144d74720 | 55 | 0x144d746f0 | constant_false | set_player_in_fam_room |
| SetPlayerLocation | 0x144d71460 | 74 | 0x144d71420 | constant_false | set_player_location |
| SetScreenDark | 0x144d68940 | 160 | 0x144d68900 | conditional_yield | set_screen_dark |
| SetVignette | 0x144d68a20 | 160 | 0x144d689e0 | conditional_yield | set_vignette |
| ShowBoardDrinkPreview | 0x144d71670 | 42 | 0x144d71640 | constant_false | board_drink_preview |
| ShowSearchFam | 0x144d6cb20 | 70 | 0x144d6caf0 | constant_false | toggle_search_fam |
| StartComicNoSkip | 0x144d8c0e0 | 80 | 0x144d8c0b0 | dynamic_bool | start_comic_no_skip |
| TiltBoard | 0x144d74c60 | 79 | 0x144d74c30 | constant_false | tilt_board |
| UseBarDrink | 0x144d74ce0 | 123 | 0x144d74cb0 | constant_false | use_bar_drink |

Key recovered semantics (each backed by the disassembly in the exe and the
manifest summary/fields):

* **AddCoin**: `root=0x144d56740(cmd)` → `save=0x144d56d30(root)`; loads
  `i32(save+0x238)`, adds `i32(cmd+0x98)` in 64-bit, saturates to
  `[INT32_MIN, INT32_MAX]`, calls `0x144e12810(save, u32(sum))`; guards on null
  root/save; returns AL=0.
* **AdvanceChallengeRounds**: after root/save, calls
  `0x144e0a690(save, i32(cmd+0x98))` and passes its EAX plus the same count to
  `0x144e13590(save, i32 count, u32 previous)`.
* **UseBarDrink**: root → `ui=0x144d56dc0(root)`, `save=0x144d56d30(root)`;
  both must be non-null; virtual `ui->vtable[0x2e8]()` must return AL=1, then
  `byte[ui+0xc8]==0` and `byte[ui+0x212]==0`; calls
  `0x144e0f760(save)` then `0x144e1f3d0(ui, 1)`.
* **LockInput**: `comiss 0.0, [cmd+0x98]; jae return` proceeds when
  `!(0.0 >= seconds)` (positive, +inf, and NaN via unordered CF=1); fetches
  `0x144de49e0()`, builds FName `"Script"` (`0x1471a29b8`) at `[rsp+0x58]`, and
  calls `0x144de5440(controller, &local50, controller, fname, seconds)`.
* **MarkPaintingSeen**: first calls `0x144e1aa10(u64(cmd+0x98))`; only on
  AL=1 resolves root/save and calls `0x144e0d7d0(save, name)`; only on AL=1
  calls `0x144e06500(save)`.
* **MarkTipAcquired**: root → save → `0x144e0dc30(save, u64(cmd+0x98))`.
* **BoardFaceToCamera / BoardEndFaceToCamera**: builds FName
  `"StartFaceToCamera"` (`0x147938af0`) / `"EndFaceToCamera"` (`0x147938b18`)
  and calls `0x144d72770(cmd, fname)`; ignores host context.
* **StartComicNoSkip**: returns the AL of `0x144d8be60(cmd)`; when
  `0x144d55f90(cmd)` is non-null, builds `"StartComicNoSkip"`
  (`0x1479397b8`) and calls `0x144d56170(manager, fname)`.
* **Fade family** (`ResetDepthOfField`, `ResetScreenDark`, `ResetVignette`,
  `SetScreenDark`, `SetVignette`): shared gate
  `cmd->vtable[0x170]()` → `0x142884850(world, 0)` → `0x144cfbcb0(0)` → inline
  weak-object array check `array[slot]==candidate` with `slot=[cand+0x38]`,
  `array=[target+0x10]+0x30`; only then call the effect
  (`0x144db5cc0/0x144db5d80/0x144db5dd0` for resets taking `(target, duration)`;
  `0x144db5fa0/0x144db6010` for sets taking `(target, value, duration)`).
  Yield/schedule wait (`0x144d563d0(cmd)`, AL=1) only when the Wait byte
  (`cmd+0x9c` for resets, `cmd+0xa0` for sets) is non-zero **and** duration is
  strictly `>0.0f` (NaN/0/negative do not yield). Missing target / dead weak
  handle / null world → no effect call and no yield.
* **SetCameraFOV**: same gate then `maxss([cmd+0x98], 0.0f)` written to
  `f32[target+0x29a0]` (NaN, negative and zero all clamp to `0.0f`).
* **HideSearchFam / ShowSearchFam**: root → gate `0x144d573c0(root)` →
  `0x144d56c10(root)` → virtual `obj->vtable[0x348](byte)`, byte `1` for Hide
  and `0` for Show.
* **TiltBoard**: root → board ctx `0x144d56ca0(root)` → `actor=u64(ctx+0x2a8)`;
  non-null actor → `0x144e42f40(actor)` when `cmd+0x98 != 0`, else
  `0x144e428b0(actor)`.
* **SetGoddessFragmentDisplayHidden**: root → ui → `byte[ui+0x228] =
  byte(cmd+0x98)` (ctor default `1`).
* **EndMainGame / RestartMainGame / ResumeSearchMode**: two root calls; first
  root tested non-null, second root resolves board ctx (`0x144d56ca0`) or ui
  (`0x144d56dc0` for ResumeSearchMode), then calls
  `0x144defc00` / `0x144df5ed0` / `0x144e1e040`.
* **SetChallengeBGMLevel**: root → save → `0x144e12700(save, i32(cmd+0x98))`
  (ctor default `0`).
* **SetFamInRoom / ClearFamRoomMorningTalk / RecordOneNight**: save mutations
  (`0x144e12aa0(save, byte)` + save `0x144e06500`; `0x144e08aa0(save)` +
  `0x144e06500`; `0x144e0f100(save)` + `0x144e06500`).
* **SetFamRoomDocumentsRead / SetPlayerInFamRoom**: root → ui →
  `0x144e1f400(ui, byte)` / `0x144e200d0(ui, byte)`.
* **Board drink preview trio**: root → ui → `0x144e1b770` / `0x144e17740` /
  `0x144e189a0` with null guards on root and ui.
* **ApplyBattleStartBonus**: root → `0x144d56ca0(root)` → `0x144deb400(ctx)`.
* **SetPlayerLocation**: two roots; second root → `0x144d56ae0(root)` player
  actor; non-null → `0x14240a3b0(actor, cmd+0x98, 0, 0, 0)` (ctor zeroes
  24-byte Location).

Ctor defaults were recovered from each `ctor_va` (disassembly until `ret`,
explicit stores to `[rbx+>=0x98]`), e.g. `AdvanceChallengeRounds.Count=5`,
reset Duration `0.5f` (`0x3f000000`) + Wait byte `0`,
`SetScreenDark.DarkAdd=0.35f/0.5f/Wait=0`,
`SetVignette.Intensity=0.4f/0.5f/Wait=0`,
`SetGoddessFragmentDisplayHidden.Hidden=1`, `LockInput.Seconds=0.0f`,
`SetPlayerLocation.Location=0.0` (24 bytes), zero defaults elsewhere.

### Remaining unknown (catalogued, not modeled)

All **95 other classes** are listed in
`analysis/gameplay/p17_agent36_bcs_state_handlers.json` (`modeled:false`) with
class name, short name, category, Execute VA, verified extent, pdata fragment,
ctor VA, vtable, registration/slot VAs and schema fields. Every one of the 95
is referenced by at least one of the 126 decoded scripts (410 total observed
references); none is guessed. Category split: ui 27, comic 8, animation 8,
gameplay 7, movie 7, camera 6, save 5, glass 5, board 4, actor 4, fade 4,
effect 3, audio 2, input 2, level 2, system 1. Highest observed counts (best
next targets): `SetCameraOffset` 30, `ChangeComicImage` 19, `ComicBlackOut` 18,
`StartComic` 15, `AchieveEnding` 11, `HideEnding`/`ShowEnding` 11,
`HideFrame` 10, `SetPlayerRotation` 10, `HideSubLevel`/`PlayMovie`/
`SetComicDialoguePosition` 9. Evidence for the catalog is the same probe run
(861 checks, 0 failures); modeling them requires per-class disassembly because
several call into native gameplay/camera/UI subsystems whose argument types
are not yet recovered.

## Changes

New files (all helper-scoped; no owner/helper files overwritten):

* `src/story/include/dg/story/recovered_bcs_state_handlers.hpp` — public API:
  `CommandBytes` (raw 0x100-byte command object with LE accessors), `Arg`,
  `Result`, `Host` (call / virtual_call / virtual_call_on_command /
  weak_object_matches / load_u8/u32/u64 / store_u8/f32), `HandlerInfo`,
  `handlers()`, `find_handler()`, `initialize_command()`, `execute_handler()`.
* `src/story/src/recovered_bcs_state_handlers.cpp` — 33-handler dispatch,
  exe call/field constant table, ctor default writer, unknown/catalog-only
  refusal. Fixes made during this session: implemented
  `AdvanceChallengeRounds` exactly (it contained a malformed placeholder
  `host.call(0x144e0a690ULL DONOTUSE, {})` inherited from the interrupted WIP;
  now calls `0x144e0a690(save, i32 count)` then `0x144e13590(save, i32 count,
  u32 previous)`), and cleaned the redundant ternary in `BoardFaceToCamera`.
* `tools/gameplay/p17_agent36_bcs_state_probe.py` — capstone/pefile exe probe,
  manifest builder, Python trace oracle and vector builder (`--build`/`--check`).
* `analysis/gameplay/p17_agent36_bcs_state_handlers.json` — 128-entry catalog
  (199,865 B, SHA256 `7a5d085ff92d99068b714b9831c8addb8bf601c782a114cc2614446d4935ca9b`).
* `tests/vectors/p17_agent36_bcs_state_vectors.json` — 146 vectors
  (132,100 B, SHA256 `d7fbc5695aa208d9c25cdf179c28b9aad64cb34368434bf577ecd6e9ab0a3a79`).
* `tests/event_runtime/test_p17_agent36_bcs_state_handlers.cpp` — 6 test cases:
  `handler_table`, `manifest_catalog_matches_module`,
  `ctor_defaults_and_zeroing`, `catalog_only_refused_without_side_effects`,
  `handler_vectors` (all 146 vectors + determinism replay + ≥2 vector coverage
  per handler), `ctor_defaults_drive_execute` (30 handlers matched to vectors
  plus explicit traces for `MarkTipAcquired`, `MarkPaintingSeen`,
  `SetChallengeBGMLevel`).
* `tests/gameplay/test_p17_agent36_bcs_state_handlers.py` — 8 unittest checks
  over the manifest/vectors, disjointness from agent-39's 29, size corrections,
  missing-target/yield vector presence, and subprocess `--check` byte-exactness.
* `reports/helpers/p17-agent-36.md` — this report.

Modified files (CMake registration only):

* `src/story/CMakeLists.txt` — add `src/recovered_bcs_state_handlers.cpp` to
  `dg_story`.
* `tests/event_runtime/CMakeLists.txt` — add `dg_event_bcs_state_tests`
  executable and CTest entries `event_bcs_state.recovered` and
  `event_bcs_state.all`.

No original game binaries/media, secrets, or iOS-port artifacts were committed.

## Verification

Commands run from `C:\dgps4-a36\repo` (branch `agent-36/help-p17` at
`49b57c4` + this change, MinGW g++ 14.2.0, CMake/Ninja, Python 3.12.10,
pefile 2024.8.26, capstone 5.0.9):

1. `python tools/gameplay/p17_agent36_bcs_state_probe.py --check`
   → `OK manifest sha256 7a5d085f...`, `OK vectors sha256 d7fbc569...`,
   `checks=861 failures=0 handlers=128 modeled=33 catalog_only=95 vectors=146`.
2. `cmake --build C:\dgps4-a36\build` (full tree) → succeeded; new test target
   linked as `bin\dg_event_bcs_state_tests.exe`.
3. `C:\dgps4-a36\build\bin\dg_event_bcs_state_tests.exe` →
   `[==========] 6 test(s) run, 0 failed`; `handler_vectors` replayed all 146
   vectors twice with identical traces and `yield` flags.
4. `python -m unittest tests.gameplay.test_p17_agent36_bcs_state_handlers` →
   `Ran 8 tests ... OK`.
5. `ctest --test-dir C:\dgps4-a36\build -R "event_bcs_state|event_runtime"` →
   our 2 tests passed (`event_bcs_state.recovered`, `event_bcs_state.all`).
   Note: on the owner's current `49b57c4` WIP, three **pre-existing owner**
   tests fail for reasons unrelated to this slice: `event_runtime.vm`
   (`real_library_full_run` expects events 3182/commands 4699/diagnostics 324
   but gets 3200/4784/30, trace hash differs, `unrouted_by_category` 0 vs 1,
   then `map::at` exception) and `event_runtime.harness` /
   `dg_event_runtime_tests.all` segfault. Our slice adds only a new static
   story source and an independent test target, and does not touch
   `vm.cpp`/condition/router code; owner should re-baseline those r14
   expectations as part of p17 integration.

## Handoff / Next steps

* Integration on `agent-3/p17`: fast-forward/merge `agent-36/help-p17`; the
  branch sits on top of `49b57c4` with only the 7 new files and 2 CMake edits
  above it.
* Wire `recovered_bcs_state::execute_handler` into the owner VM's BCS command
  dispatch for the 33 modeled classes (`find_handler(class)` is the gate), or
  consume it from the event-runtime adapter; the `Host` interface maps 1:1 to
  the original exe calls/field accesses and can be implemented by the live
  script host. `initialize_command` supplies recovered ctor defaults for the
  33 classes; `execute_handler` refuses the 95 unmodeled classes with no side
  effects (no diagnostic+continue fallback).
* Remaining 95 catalog-only classes: split by category/frequency from the
  manifest (top refs listed above); each needs the same disassembly +
  host-call recovery + vectors pattern, and should **not** be marked modeled
  until calls/fields/ctor defaults/return contract are exe-verified.
* Owner WIP failures listed in Verification item 5 are outside this helper
  slice; they need owner attention when p17 is finalized.
