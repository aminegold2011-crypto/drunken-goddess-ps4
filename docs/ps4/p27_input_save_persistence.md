# PS4 input, replay, window and save/persistence paths (task p27)

Status: implemented and host-verified (2026-12-30); PS4 cross-build compiled and
linked with OpenOrbis v0.5.4; console execution is **PENDING** (no PS4 hardware
in this workspace). Task p27 replaces the assumed PS4 save roots and the
`window_ps4.cpp` boundary stubs, wires console input replay, and covers the
input/save paths with host tests and a committed smoke artifact.

Related documents: [`input_ps4.md`](input_ps4.md) (DS4 mapping from shipped
Steam Input VDFs), [`runtime_entry.md`](runtime_entry.md) (runtime lifecycle),
[`../architecture/persistence.md`](../architecture/persistence.md) (DGRS save
format), [`../gameplay/save_schema.md`](../gameplay/save_schema.md) (save
schema and ps4 storage plan).

## 1. Canonical PS4 save root and layout

The single canonical PS4 persistence root is:

```text
/data/DrunkenGoddessReflux
```

Evidence and constants:

| Item | Value | Source |
|---|---|---|
| Platform default save root | `/data/<appName>` (no extra `save` level) | `src/platform/paths_ps4.cpp` `platformDefaultSaveRoot()`; `dg::platform::resolveAppPaths({appName="DrunkenGoddessReflux"})` |
| DGRS PS4 root | `/data/DrunkenGoddessReflux` | `src/save/include/dg/save/paths.hpp` `kPs4DgrsSaveRoot` |
| Legacy d09 PS4 root | `/data/drunken-goddess-reflux` | `src/save/include/dg/save/paths.hpp` `kPs4LegacySaveRoot` |
| Host default root | `dg-savedata` | `kHostDefaultSaveRoot` |
| Environment override | `DG_SAVE_DIR` | `src/save/src/paths.cpp`, `src/platform/paths_ps4.cpp` |
| Runtime CLI override | `--save-root PATH` | `src/core/cli.cpp`, `src/ps4_app/ps4_entry.cpp` (`Ps4RuntimeConfig::save_root_override`) |

Pre-p27, `platformDefaultSaveRoot("DrunkenGoddessReflux")` returned
`/data/DrunkenGoddessReflux/save`, while `PersistencePaths` appends
`save/...` and `config/...` beneath the resolved root, producing
`/data/DrunkenGoddessReflux/save/save/...` (recorded in `reports/tasks/s12.md`
and `q08`). p27 removes that extra level: the resolved root is now
`/data/DrunkenGoddessReflux` and the DGRS layout resolves to:

```text
/data/DrunkenGoddessReflux/save/profile.sav
/data/DrunkenGoddessReflux/save/challenge.sav
/data/DrunkenGoddessReflux/save/system.sav
/data/DrunkenGoddessReflux/save/slots/slot_<0..15>.sav
/data/DrunkenGoddessReflux/config/settings.sav
/data/DrunkenGoddessReflux/config/achievements.sav
/data/DrunkenGoddessReflux/config/benchmark_in_progress.txt
```

`PersistenceService::for_platform({app_name="DrunkenGoddessReflux"})` uses
`resolve_persistence_paths()`, which calls `dg::platform::resolveAppPaths`; an
explicit `root_override` (runtime `--save-root`) wins over `$DG_SAVE_DIR`,
portable mode and the OS default. Hardware writability of `/data` under
GoldHEN is still console-PENDING (`P27-CON-03`/`P27-CON-04`).

## 2. PS4 file I/O (`src/save/src/save_io.cpp`)

On PS4 (`__ORBIS__` or `DG_SAVE_ORBIS=1`), `save_io.cpp` no longer relies on
POSIX libkernel-imported wrappers; it uses the OpenOrbis `sceKernel*` API:

* `sceKernelOpen`, `sceKernelFstat`, `sceKernelPread`, `sceKernelWrite`,
  `sceKernelFsync`, `sceKernelClose`, `sceKernelRename`, `sceKernelUnlink`,
  `sceKernelStat`, `sceKernelMkdir`.
* All paths must be absolute (`/...`); relative paths are rejected before any
  syscall because the PS4 kernel rejects them.
* Read-modify-write I/O returns are `size_t` in `orbis/libkernel.h` but encode
  negative `ORBIS_KERNEL_ERROR_*` values; the code inspects the high 32-bit sign
  bit explicitly and maps `ENOENT`/`ENOTDIR` to `NotFound`/`Ok` (for unlink).
* `atomic_write_file()` writes `<path>.tmp`, loops partial writes, calls
  `sceKernelFsync`, closes, `sceKernelRename`s over the destination, then
  best-effort fsyncs the parent directory; failures unlink the temp file.
* `create_directory()` uses `sceKernelMkdir(..., 0755)` and treats `EEXIST` as
  success; `query_directory()` uses `sceKernelStat`.

The file format at this layer is still the DGRS envelope (JSON payload,
CRC-32 + SHA-256, schema versioning) until the recovered UE GVAS /
MySaveModule format from p12/p45/p73 is available (see section 7). The PS4
storage/isolation layer is independent of that payload codec, so swapping the
envelope later does not change the root or the atomic I/O rules. Round-trip,
corrupt quarantine (`.corrupt`/`.bak.corrupt`), backup recovery, newer-version
refusal/preservation and default fallback are covered by `dg_save_tests`,
`dg_save_tests_ps4sim` and `dg_persistence_tests` (section 6).

## 3. Input: scePad DS4 path

`src/input/ps4_input.cpp` implements `dg::input::Ps4PadSource` over the
OpenOrbis v0.5.4 `scePadInit/Open/Read/ReadState/GetControllerInformation/Close`
API (faked in host tests via `tests/input/fake_sce_pad.cpp`).
`src/input/ps4_runtime_input_sce.cpp` constructs `Ps4RuntimeInput` from
`make_sce_pad_source()` + `make_sce_user_service_source()`; `Ps4RuntimePorts`
creates it when `--replay` is not set. Physical DS4 button mapping is in
`src/input/ps4_pad_hook.cpp` (Cross/Circle/D-pad/L1/R1/OPTIONS + sticks and
L2/R2 axes, stick inversion, neutral `GamepadState`), driven by the shipped-VDF
mapping artifact `analysis/input/ps4_mapping.json` (114,364 B, SHA-256
`bf5fc7b252fc914a1cce62bce5fac2ffcfcf64a63afa1af1ce7ba3e0f7a2bd75`):
2 action sets, 21 actions, 25 bindings, 11 mapped controls, inner/outer
deadzone 0.20/0.95, repeat 12/4 frames.

Host verification: `dg_input_tests` = 72 tests / 2,698 checks / 0 failures;
`analysis/input/ps4_mapping.json` structural checks 28/28 PASS. Native-exe
input recovery (p11/p46) is not yet on `origin`, so the mapping remains
VDF-derived and physical button verification is console-PENDING (`P27-CON-01`).

## 4. Console input replay (`--replay`)

`src/ps4_app/replay_runtime_input.{hpp,cpp}` implements
`dg::ps4app::ReplayRuntimeInput : dg::input::RuntimeInput`. It loads a validated
`dg::replay::ReplayData` (binary `.dgrp` or JSON) via
`ReplayRuntimeInput::load_from_file(path, default_keyboard_config(), &error)`,
feeds recorded raw keyboard/gamepad/action-set events frame by frame through the
real d07 `InputManager`, and re-checks the derived logical action state against
the replay's recorded logical events (a mismatch sets `error()` instead of
silently continuing).

Wiring:

* `src/core/cli.cpp` accepts `--replay PATH` / `--replay=PATH` and
  `--save-root PATH` / `--save-root=PATH` as PS4 runtime pass-through options
  (missing values fail CLI parsing; usage text updated).
* `src/ps4_app/ps4_entry.cpp` parses them from `options.passthrough` into
  `Ps4RuntimeConfig::replay_path` / `save_root_override`.
* `src/ps4_app/ps4_runtime_ports.cpp` selects `ReplayRuntimeInput` when
  `replay_path` is non-empty. Invalid/missing replay files fail
  `prepareTitle()` with `replay input load failed: ...`; `start()` failure also
  aborts. `exitRequested()` returns true when the replay is finished or has an
  error, ending the runtime loop; a normal run with no replay still returns
  false until the system terminates it.

Host verification: `dg_replay_runtime_input_tests` = 261 checks / 0 failures
(binary + JSON replay, per-frame raw input, logical consistency, stop/restart,
corrupt/mismatched rejection); CLI tests cover parsing. Console run is
console-PENDING (`P27-CON-02`).

## 5. PS4 window backend (`src/platform/window_ps4.cpp` / `window_ps4.h`)

The previous PS4 window stub is replaced with an OpenOrbis-backed backend
(`DG_PLATFORM_PS4_SDK=1`):

* `sceVideoOutOpen(ORBIS_VIDEO_USER_MAIN, ORBIS_VIDEO_OUT_BUS_MAIN, 0, nullptr)`
  opens the main display; `sceVideoOutGetResolutionStatus()` updates the logical
  width/height when available.
* `sceKernelCreateEqueue("dg-window-flips")` +
  `sceVideoOutAddFlipEvent(queue, handle, nullptr)` attach a flip event queue.
* `sceUserServiceGetForegroundUser()` / `GetInitialUser()` track the active user;
  `pollEvents()` drains `sceUserServiceGetEvent()` login/logout events
  (`FocusGained`, `FocusLost` + `CloseRequested`) without consuming flip events.
* `Window::nativeHandle()` returns a backend-owned `Ps4WindowNativeHandle*`
  (`video_out_handle`, `flip_queue`, `active_user_id`, `video_out_user_id`,
  `video_out_bus_id`, `sdk_backed`) for a presenter to submit flips and wait on
  completions; the handle is cleaned up in the destructor
  (`sceKernelDeleteEqueue`, `sceVideoOutClose`).
* `Windowed` and `BorderlessFullscreen` both map to the main VideoOut display;
  `setTitle()` is a no-op (no title bar), `resize()` updates the logical size
  and queues `Resized` because the console output mode is system controlled.
* `DG_PLATFORM_PS4_SDK=0` keeps the same state machine on host without OpenOrbis
  headers and returns `nativeHandle() == nullptr`; this is the compile-check
  fallback used by `dg_ps4_window_fallback_tests` (46 checks, 0 failures).

The OpenOrbis v0.5.4 `SystemService.h` only exposes unusable void placeholders
for `sceSystemServiceGetStatus` / `GetPSButtonEvent` / `ReceiveEvent`, so
PS-button quit/suspend is not observable through this header set
(`P27-CON-06`). The backend object is present in `libdg_platform.a` with all
OpenOrbis VideoOut/equeue/UserService markers verified by the smoke tool; the
current runtime ELF does not reference `Window::create` yet, so the linker does
not pull that archive member into `drunken_goddess` (to be wired by the GNM/
presenter runtime; not a stub). Console construction is `P27-CON-05`.

## 6. Tests, smoke artifact and reproduction

Host suites (all PASS in `analysis/ps4/p27_input_save_smoke.json`, SHA-256
`26ad7ca7b1470603994f4d29597a5124c7f66783bb1767fa814792be063c103a`):

| Suite | Group | Result |
|---|---|---|
| `dg_input_tests` | input | 72 tests, 2,698 checks, 0 failures |
| `dg_replay_runtime_input_tests` | input | 261 checks, 0 failures |
| `dg_ps4_app_tests` | runtime | PASS |
| `dg_ps4_paths_tests` | save | 61 checks, 0 failures (`DG_PLATFORM_PS4=1`) |
| `dg_save_tests` | save | 31 tests, 1,186 checks, 0 failures |
| `dg_save_tests_ps4sim` | save | 31 tests, 1,186 checks, 0 failures |
| `dg_persistence_tests` | save | 25/25 tests, 0 failed checks |
| `dg_ps4_window_fallback_tests` | window | 46 checks, 0 failures |

Full host CTest: 144/144 passed. Mapping artifact structural checks: 28/28 PASS;
cache regeneration was SKIP because the original Steam Input VDF cache was not
present on this VM at smoke time (the committed mapping SHA-256 matches the
VDF-derived artifact). PS4 cross-build evidence recorded by the smoke:
`drunken_goddess` ELF 4,163,880 B SHA-256
`038316256b297cf87e223d5cac7957e04ef26508661848000dcb1d84044f2f84` with
`libkernel.so`, `libScePad.so`, `libSceAudioOut.so`, `libSceUserService.so`,
`libSceVideoOut.so`, `libSceGnmDriver.so` and all 21 import markers
(scePad*, sceUserService*, sceKernel*); `libdg_platform.a` 176,604 B SHA-256
`0d75fd01b5eda9dbc96509e232f32cf3cce76920444dcdecb0495a0c752b8dbf` with all 10
window backend markers. The OpenOrbis toolchain directory was removed from
`C:\dgps4-cache` after the cross-build, so the ELF was not rebuilt again; its
strings include the p27 replay/CLI markers and exclude `DGR-PS4`.

Reproduce:

```powershell
cmake --build C:\dgps4-a49\build\host -j 8
ctest --test-dir C:\dgps4-a49\build\host -j 8 --output-on-failure
python tools\ps4\p27_input_save_smoke.py --build-dir C:\dgps4-a49\build\host `
    --out analysis\ps4\p27_input_save_smoke.json
python tools\assets\compile_config_data.py --check
python tests\assets\test_compile_config_data.py
```

## 7. Console-PENDING checks and open dependencies

| ID | Area | Check |
|---|---|---|
| P27-CON-01 | input | Press every DS4 control on hardware and confirm action mapping, deadzones and hold/repeat match `analysis/input/ps4_mapping.json` |
| P27-CON-02 | input | Run the ELF with `--replay <file.dgrp>` on console and confirm replay frames end the run (`exitRequested`) and a mismatched replay aborts startup |
| P27-CON-03 | save | Confirm `/data/DrunkenGoddessReflux` is writable on a GoldHEN console and save/load/corrupt-recovery/newer-refusal behave through libkernel |
| P27-CON-04 | save | Confirm `--save-root` override and legacy `/data/drunken-goddess-reflux` migration lookup on console mounts |
| P27-CON-05 | window | Construct a SDK-backed Window on console: `sceVideoOutOpen`, `GetResolutionStatus`, equeue flip event, UserService login/logout events |
| P27-CON-06 | window | PS-button/system-UI quit and suspend: OpenOrbis v0.5.4 `SystemService.h` exposes only void placeholders; needs a real system-service API or termination hook |
| P27-CON-07 | recovery | Re-run p11 (native-exe input mapping), p12/p73 (UE GVAS/MySaveModule format) and p65 PS4 smoke once those branches land; the current envelope is clean-room DGRS and the mapping is VDF-derived |

Recovered-format dependency status at delivery: p11 (`agent-45`) was at 85%
with deliverables in its local tree, not pushed to origin; p12 (`agent-52`) was
at 15%, p45 (`agent-54`) claimed, p73 (`agent-51`) at 10% (GVAS header layout
confirmed in chat: magic `0x53415647`, FileVersion 3, UE4 522 / UE5 1018,
`FEngineVersion`, `CustomVersionFormat` 3, `CustomVersions`, `SaveGameClassName`,
tagged properties + class path; slot names `GameData`/`ChallengeData`; Windows
save root `%LOCALAPPDATA%\..\LocalLow\AllianceArts\PUKEY_GODDESS_SHOT_TRICK\<slot>.sav`,
no zlib in the MySaveModule path). When p12/p73 land: implement the recovered
GVAS/MySaveModule loader/serializer in `src/save`, map the recovered slot names
under `/data/DrunkenGoddessReflux`, keep the `save_io.cpp` `sceKernel*` atomic
write/quarantine/newer-refusal behavior, add fixtures/tests and re-run this
smoke plus the p65 console smoke.
