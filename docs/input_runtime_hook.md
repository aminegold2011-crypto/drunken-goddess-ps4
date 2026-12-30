# PS4 input integration, user-service wiring and runtime hook (r26)

Status: **implemented, host-tested and PS4 cross-compiled** (r26, building on s04/d07/b07
and c07 mapping). On-console DualShock 4 verification is still pending (no PS4 hardware
attached). This document covers the pieces layered on top of the s04 `scePad` backend
(see `docs/input_ps4_hookup.md` for the raw pad contract and DS4 button table):

- PS4 user-service wiring (`sceUserService*`) that resolves the user id passed to
  `scePadOpen(userID, 0, 0, NULL)`.
- `dg::input::Ps4InputIntegration`, which composes the user resolver, `Ps4InputSession`,
  `Ps4InputBackend` and `InputManager`.
- `dg::input::RuntimeInput`, the SDK-free interface isolated for r11's runtime loop.

## 1. Files

| File | Role |
| --- | --- |
| `src/input/ps4_user_service.hpp/.cpp` | Portable `Ps4UserServiceSource` interface, `Ps4UserConfig`, `Ps4UserServiceStats`, `Ps4UserResolver`. No SDK headers. |
| `src/input/ps4_user_service_sce.hpp/.cpp` | PS4-only OpenOrbis implementation calling `sceUserServiceInitialize`, `sceUserServiceGetInitialUser`, `sceUserServiceGetForegroundUser`, `sceUserServiceTerminate`. Compiled only when `DG_INPUT_BUILD_PS4_SCE_PAD` is ON. |
| `src/input/ps4_input_integration.hpp/.cpp` | Portable adapter (`Ps4InputIntegration`) implementing `RuntimeInput`; resolves the user id before starting the pad, feeds idle frames and retries after backoff. |
| `src/input/runtime_input.hpp` | SDK-free runtime hook interface for r11: `start`, `stop`, `poll`, `set_action_set`, `set_search_controls`, `state`, `connected`, action queries. |
| `src/input/ps4_runtime_input_sce.hpp/.cpp` | PS4-only `Ps4RuntimeInput` owner and `make_ps4_runtime_input()` factory wiring the real OpenOrbis pad and user-service sources. |
| `tests/input/fake_orbis/orbis/UserService.h` | Host stub mirroring the OpenOrbis v0.5.4 declarations/constants used by `ps4_user_service_sce.cpp`. |
| `tests/input/fake_sce_user_service.hpp/.cpp` | Scriptable host fake of the four `sceUserService*` C entry points (records calls/priority, returns scripted rc/user ids). |
| `tests/input/test_ps4_integration.cpp` | Host tests for the user resolver, OpenOrbis glue, integration adapter, mapping in both action sets, failure/retry paths and the runtime hook. |
| `tools/input/check_ps4_input_cross_compile.py` | Deterministic PS4 compile/archive/link/import check (13/13 `src/input/*.cpp` + smoke ELF with `-lScePad -lSceUserService`). |
| `tools/input/test_ps4_input_cross_compile.py` | Unit tests for the cross-compile check parsers/required import tables. |

`src/input/CMakeLists.txt` keeps the shared sources portable; when
`DG_INPUT_BUILD_PS4_SCE_PAD` is ON (auto-selected for `Orbis`/PS4 targets) it adds
`ps4_input.cpp`, `ps4_user_service_sce.cpp` and `ps4_runtime_input_sce.cpp`, defines
`DG_INPUT_PS4_SCE_PAD=1` and links `ScePad` + `SceUserService` (matching OpenOrbis
`samples/input/Makefile:8`).

## 2. User-id wiring (OpenOrbis v0.5.4)

OpenOrbis v0.5.4 citations (`toolchain-llvm-18.tar.gz`, SHA-256
`3c7cd5bb593ca74fa1c13fd59f3938dc0fc07985167f7275063019e63abe4526`):

| Item | Declaration / value | Source |
| --- | --- | --- |
| `sceUserServiceInitialize` | `int32_t sceUserServiceInitialize(void *);` | `include/orbis/UserService.h:15` |
| `sceUserServiceGetInitialUser` | `int32_t sceUserServiceGetInitialUser(int32_t *);` | `include/orbis/UserService.h:13` |
| `sceUserServiceGetForegroundUser` | `int32_t sceUserServiceGetForegroundUser(int32_t *user_id);` | `include/orbis/UserService.h:17` |
| `sceUserServiceTerminate` | `int32_t sceUserServiceTerminate();` | `include/orbis/UserService.h:352` |
| Initialization params | `OrbisUserServiceInitializeParams { uint32_t priority; }` | `include/orbis/_types/user.h` |
| Priorities | `ORBIS_KERNEL_PRIO_FIFO_LOWEST 0x2FF`, `NORMAL 0x2BC`, `HIGHEST 0x100` | `include/orbis/_types/user.h`; `UserService.md:8-19` |
| User-id sentinels | `ORBIS_USER_SERVICE_USER_ID_SYSTEM 0xFF`, `ORBIS_USER_SERVICE_USER_ID_INVALID -1` | `include/orbis/_types/user.h` |
| Sample flow | `scePadInit` -> `sceUserServiceInitialize(&param)` with `ORBIS_KERNEL_PRIO_FIFO_LOWEST` -> `sceUserServiceGetInitialUser(&userID)` -> `scePadOpen(userID, 0, 0, NULL)` | `samples/input/input/controller.cpp:12-44`; `samples/input/Makefile:8` (`-lScePad -lSceUserService`) |

Tarball sysroot hashes verified on this host:

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `include/orbis/UserService.h` | 15,414 | `251076b4443a4d8e286d953b61710aeb81f99c7c4f58896f6f3c4f5354f8c35f` |
| `include/orbis/_types/user.h` | 1,597 | `2caf5b5c8dea7aaebaab827169d838717fd1dc12188349237092bc27643692a4` |
| `lib/libSceUserService.so` | 66,568 | `c46bc91258ccc3b19f4a0349dc63f62f73bc90e5ca398e27e954ca9776462af6` |
| `samples/input/input/controller.cpp` | 4,314 | `c91c83928d47d04996099d9c34a1eba1f0e37664f303ed556df7be916f5784ca` |
| `samples/input/Makefile` | 3,916 | `f2bd1f9b24a639b85fd090b66cbe23d77e3d0e7443e2b7f9e61885b5aa3a47fe` |
| `docs/MD/PS4 Libraries/UserService.md` | 2,088 | `9ee3899d58215a19e227c052fe773345218a9cfa969c0ee02a16e85c61affe80` |

NIDs (computed with the PS4 SHA-1/salted-base64 algorithm and matching shadPS4 commit
`303e15884a4b01fe61f31b4b56898383d97267ca`,
`src/core/libraries/system/userservice.cpp`, 91,717 bytes, SHA-256
`f12738e78454456c2914dde8e1b8a9137c570132abe38fa2658db8bd5a7864d9`):

| Symbol | NID | u64 |
| --- | --- | --- |
| `sceUserServiceInitialize` | `j3YMu1MVNNo` | `0x8f760cbb531534da` |
| `sceUserServiceGetInitialUser` | `CdWp0oHWGr0` | `0x09d5a9d281d61abd` |
| `sceUserServiceGetForegroundUser` | `eNb53LQJmIM` | `0x78d6f9dcb4099883` |
| `sceUserServiceTerminate` | `bwFjS+bX9mA` | `0x6f01634be6d7f660` |

Resolution behavior in `Ps4UserResolver` (`ps4_user_service.cpp`):

1. `start()` calls `initialize(priority)` once unless `Ps4UserConfig::call_initialize` is
   `false`. Default priority is `ORBIS_KERNEL_PRIO_FIFO_LOWEST` (0x2FF), matching the
   OpenOrbis input sample. `start()` is retryable after a failed initialize/resolve.
2. Lookup order defaults to `InitialThenForeground`: try `sceUserServiceGetInitialUser`;
   if the call fails or returns an invalid id, try `sceUserServiceGetForegroundUser`.
   `ForegroundThenInitial`, `InitialOnly` and `ForegroundOnly` are selectable.
3. A returned id is rejected if `id < 0` or (by default) `id == 0xFF`
   (`ORBIS_USER_SERVICE_USER_ID_SYSTEM`); rejected ids count as failures and never reach
   `scePadOpen`.
4. `stop()` calls `sceUserServiceTerminate()` only when this resolver's initialize returned
   0 (`owns_init_`). If initialize returns `0x80960003` (`ALREADY_INITIALIZED`, e.g. the
   PS4 AudioOut backend in `src/audio/ps4_audio_out_backend/ps4_audio_out.cpp` already
   called `sceUserServiceInitialize(nullptr)`), the resolver reuses the initialized
   service and does **not** call terminate. Passing `call_initialize=false` explicitly
   performs lookups only and never initializes/terminates.
5. `Ps4InputIntegration::start()` writes the resolved id via
   `Ps4InputBackend::set_user_id()` before `Ps4InputSession::start()`, which calls
   `scePadInit()` and `scePadOpen(user_id, ORBIS_PAD_PORT_TYPE_STANDARD, 0, NULL)`.
   Retry backoff is `user_retry_interval_frames` (default 60) for user-service failures
   and `Ps4BackendConfig::retry_interval_frames` (default 60) for pad open/read failures.

## 3. Isolated runtime hook for r11

`input/runtime_input.hpp` is the only SDK-free contract r11's loop needs; it includes no
`<orbis/*>` header and no platform code. On PS4, construct the implementation through
`ps4_runtime_input_sce.hpp` (also SDK-free at the header level; the SDK calls are in
`ps4_runtime_input_sce.cpp`):

```cpp
#include "input/runtime_input.hpp"
#include "input/ps4_runtime_input_sce.hpp"

std::unique_ptr<dg::input::RuntimeInput> input =
    dg::input::make_ps4_runtime_input();   // PS4 factory (PS4-only TU)
input->start();                            // false while user/pad is not ready;
                                           // safe to keep polling, retries after backoff
while (running) {
  input->poll();                           // one sim frame; idle frame on disconnect/retry
  if (input->action_just_pressed(dg::input::LogicalAction::Confirm)) { /* ... */ }
  const auto& move = input->state().action(dg::input::LogicalAction::MoveStick);
  input->set_search_controls(in_search_mode);  // GameControls <-> SearchControls
}
input->stop();                             // closes pad, feeds idle frame, terminates if owned
```

- `RuntimeInput` exposes `start()`, `stop()`, `poll()`, `poll(dt_seconds)`,
  `set_action_set()`, `set_search_controls()`, `action_set()`, `state()`,
  `connected()` and convenience `action_held/just_pressed/just_released/repeated()`.
  `state()` returns the current `dg::input::FrameState` (mapped logical actions).
- `poll()` always updates `InputManager` (including an idle frame while stopped, on
  disconnect or during retry backoff) and returns `true` only when a fresh hardware sample
  was consumed. `poll(dt_seconds)` feeds the frame delta to
  `InputManager::update(raw, dt)` so navigation repeat uses the recovered native
  `UINavPCComponent` timing (0.5 s hold wait, 0.15 s chain; p46); `poll()` remains the
  frame-counted 12/4 fallback. `Ps4RuntimePorts::stepFrame(deltaSeconds)` calls the timed
  overload. The base `poll(dt_seconds)` forwards to `poll()` for frame-counted backends.
- `stop()` is idempotent; after stopping the backend it feeds one idle frame through
  `InputManager` (timed path with `dt=0`, clearing repeat state) so held actions release
  deterministically before teardown/pause.
- `Ps4RuntimeInput` (PS4-only) owns `make_sce_user_service_source()` and
  `make_sce_pad_source()`, and exposes `integration()` for diagnostics/configuration
  (stats, read-API fallback `backend().set_read_api(Ps4PadReadApi::Read)`, action-set
  switches). Host code can construct `Ps4InputIntegration` directly with fake sources or
  use `make_ps4_runtime_input()` against the `fake_orbis` stubs.
- r11 integration note: include only `input/runtime_input.hpp` in the runtime loop, hold a
  `std::unique_ptr<dg::input::RuntimeInput>`, and on PS4 create it with
  `make_ps4_runtime_input()`. No edits to the runtime loop's SDK-free contract are needed
  for future backends.

## 4. Action mapping (confirmed by host tests)

The mapping is unchanged from s04/c07 and is exercised through
`Ps4InputIntegration`/`Ps4RuntimeInput` in both action sets:

| DS4 control | `GameControls` | `SearchControls` | Notes |
| --- | --- | --- | --- |
| Cross | `Confirm` | `Confirm` | `ORBIS_PAD_BUTTON_CROSS` |
| Circle | `Cancel` | `Cancel` | `ORBIS_PAD_BUTTON_CIRCLE` |
| Options | `Menu` | `Menu` | `ORBIS_PAD_BUTTON_OPTIONS` |
| L1 / R1 | `TabLeft` / `TabRight` | `TabLeft` / `TabRight` | `ORBIS_PAD_BUTTON_L1/R1` |
| D-pad | `Up/Down/Left/Right` | `Up/Down/Left/Right` | `ORBIS_PAD_BUTTON_UP/DOWN/LEFT/RIGHT` |
| Left stick | digital `Up/Down/Left/Right` | analog `MoveStick` | after `InputConfig` deadzone (0.20/0.95), threshold 0.50 in GameControls |
| Right stick | analog `CameraStick` | analog `CameraStick` | both sets |
| Square, Triangle, L3, R3, L2/R2, Touchpad | unbound | unbound | triggers still copied to `GamepadState` |

Action-set switches suppress `just_pressed`/`just_released` edges on the transition frame.
Disconnect (`ReadState` rc != 0 or `connected == 0`) closes the pad handle and feeds an
idle frame so all held actions release.

## 5. Verification

- Host tests: `python tools\input\run_tests.py` (C++ compiled with g++ 14.2.0 and
  clang++ 20.1.8) - **57 Python tests OK (9 skipped: original game cache absent;
  includes the 5 new `test_ps4_input_cross_compile.py` cases), 72 C++ tests, 2,698 checks,
  0 failures**.
- Host CMake/CTest: standalone `tests/input` configure/build/ctest —
  `1/1 dg_input_tests Passed`.
- PS4 cross-compile check:
  `python tools\input\check_ps4_input_cross_compile.py --toolchain-root <OpenOrbis v0.5.4>`
  — **13/13 `src/input/*.cpp` compiled** (`x86_64-pc-freebsd12-elf`, `-std=c++17
  -Wall -Wextra -Wpedantic -Werror`), `libdg_input.a` imports 6 `scePad*` + 4
  `sceUserService*` symbols, smoke ELF links with `DT_NEEDED` `libScePad.so`,
  `libSceUserService.so`, `libkernel.so` and all 10 JUMP_SLOT imports; probe only, not run
  on a PS4.
- Root CMake Orbis probe (`cmake/toolchains/ps4.cmake` + `PS4_TOOLCHAIN=<v0.5.4>
  -DDG_RENDER_PS4_GNM=OFF`): configure rc=0, `dg_input` target built 14/14 steps rc=0
  producing `libdg_input.a` (456,324 bytes);
  `scripts/ps4/ci/ps4_cross_compile_audit.py` now also requires the four
  `sceUserService*` markers in `dg_input`.

## 6. Hardware checks pending

- `sceUserServiceInitialize` success and `ORBIS_USER_SERVICE_ERROR_ALREADY_INITIALIZED`
  behavior when the AudioOut backend calls `sceUserServiceInitialize(nullptr)` first;
  confirm `sceUserServiceGetInitialUser` / `GetForegroundUser` return the logged-in user id
  on firmware and that `scePadOpen` accepts it.
- Confirm the Pad system module is loaded before `scePadInit` and whether
  `scePadReadState` fills analog sticks/triggers (fallback `set_read_api(Ps4PadReadApi::Read)`).
- Physical DS4 mapping check of all 9 mapped buttons + both sticks in both action sets,
  disconnect/reconnect timing with `retry_interval_frames=60`, and deadzone/range tuning.
- Full runtime ELF link with the r11 main loop and package/deploy via the PS4 CI path.
