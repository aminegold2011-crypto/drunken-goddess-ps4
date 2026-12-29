# Platform abstraction layer (`dg::platform`)

Status: implemented for Windows and Linux, PS4 is a compile-guarded stub with
explicit TODO hooks (task `d02`, agent 19).  Source lives in `src/platform/`,
host unit tests in `tests/platform/`.

## 1. Purpose and scope

`dg::platform` isolates the clean-room runtime and future PS4 port from
operating-system APIs for six concerns:

| Header | Concern |
| --- | --- |
| `platform/platform.h` | umbrella include + process init/shutdown + target name |
| `platform/timer.h` | monotonic clock, sleeps, `Stopwatch`, `FrameTimer` |
| `platform/paths.h` | portable lexical path helpers, save/cache/log directory resolution |
| `platform/thread.h` | `Mutex`, `ConditionVariable`, `LockGuard`, `Thread` |
| `platform/library.h` | `DynamicLibrary` (DLL / `.so` / PS4 stub `.prx`) |
| `platform/window.h` | window creation, input/close events, always-available headless mode |
| `platform/fatal.h` | fatal error reporting hook + abort |

Out of scope (owned by other layers): UE5 IoStore parsing, rendering/GPU
(OpenGNM/Vulkan), audio output, input mapping, game logic, logging sinks.
`dg::platform` only exposes the low-level primitives those layers build on.

C++17 is required.  No C++17 `<filesystem>` is used in library code (only in
tests) so console toolchains without it still compile.

## 2. Target selection and build integration

Every translation unit includes `platform/platform_config.h`, which guarantees
exactly one of these macros evaluates to `1`:

- `DG_PLATFORM_WINDOWS`
- `DG_PLATFORM_LINUX`
- `DG_PLATFORM_PS4`

Auto-detection uses `__ORBIS__` / `__PS4__` / `DG_TARGET_PS4` -> PS4,
`_WIN32` -> Windows, `__linux__` -> Linux.  CMake defines all three macros
explicitly, so build-system selection always wins.

CMake (`src/platform/CMakeLists.txt`) works both standalone and via
`add_subdirectory` from a top-level runtime project:

```cmake
add_subdirectory(src/platform)   # or add_subdirectory(repo/src/platform ...)
target_link_libraries(my_target PRIVATE dg::platform)
# headers are included as "platform/platform.h" (src/ is the PUBLIC include root)
```

Options:

| Option | Default | Meaning |
| --- | --- | --- |
| `DG_PLATFORM_TARGET` | `auto` | `windows`, `linux`, `ps4` or `auto` (from `CMAKE_SYSTEM_NAME`).  `ps4` on a host builds the stub for compile-checking. |
| `DG_PLATFORM_BUILD_TESTS` | `ON` when standalone, else `OFF` | builds/registers host unit tests under `tests/platform` |
| `DG_PLATFORM_ENABLE_X11` | `ON` | Linux only: use X11 for native windows when `find_package(X11)` succeeds |

Target `dg_platform` (alias `dg::platform`) is a static library.  Windows links
`winmm` and `user32`; Linux links `Threads::Threads`, `${CMAKE_DL_LIBS}` and
optionally X11; the PS4 stub links no OS libraries.

## 3. API contract

### 3.1 Lifecycle (`platform.h`)

- `initialize(std::string* error = nullptr)`: idempotent.  Windows calls
  `timeBeginPeriod(1)` once to get 1 ms timer resolution (failure reported in
  `*error`); Linux and the PS4 stub are currently no-ops that return `true`.
- `shutdown() noexcept`: releases what `initialize()` acquired; safe to call
  repeatedly or before `initialize()`.
- `isInitialized() noexcept`: true between a successful `initialize()` and
  `shutdown()`.
- `platformName() noexcept`: compile-time `"windows"`, `"linux"` or `"ps4"`.

### 3.2 Timers (`timer.h`)

- `monotonicNanos()`: `QueryPerformanceCounter` on Windows,
  `clock_gettime(CLOCK_MONOTONIC)` on Linux, `std::chrono::steady_clock` in the
  PS4 stub.  Non-decreasing, arbitrary epoch.
- `sleepFor(nanoseconds)` / `sleepForMs(uint64_t)`: zero/negative durations are
  no-ops.  Windows uses `std::this_thread::sleep_for`; Linux loops `nanosleep`
  over `EINTR`; PS4 stub uses `std::this_thread::sleep_for`.
- `Stopwatch`: starts running on construction; `stop()` accumulates and freezes,
  `start()` resumes, `reset()`/`restart()` zero and restart.
- `FrameTimer(targetFps = 60, maxDeltaSeconds = 0.25)`: `tick()` returns the
  clamped seconds since the previous tick and increments `frameCount()`.
  `tick()` never sleeps.  Non-finite or non-positive setters fall back to
  defaults (`60` FPS, `0.25` s).

### 3.3 Paths (`paths.h`)

Canonical paths are UTF-8 and always use `/` as separator on every platform,
including Windows (`C:/Users/...`).  Win32 APIs are converted to UTF-16
internally.  Lexical helpers never touch the filesystem:

- `normalizePath`: converts `\` to `/`, collapses repeated separators, drops
  `.`, resolves `..` lexically without crossing an absolute root, preserves a
  Windows drive prefix (`C:/`) and UNC prefix (`//server/...`).  `///` collapses
  to `/`; `//` alone is treated as root.  Empty input returns `""`; a relative
  path with no components returns `"."`.
- `pathJoin`: if `child` is absolute it wins; empty sides return the other
  normalized; roots join without doubling `/`.
- `pathDirname`, `pathBasename`, `pathExtension`, `pathIsAbsolute`: see header
  comments; roots have empty basename; dotfiles and names ending in `.` have no
  extension.
- `fileExists`, `directoryExists`, `createDirectories(path, error)`:
  filesystem queries and recursive mkdir.  Existing directories are
  idempotent success; a non-directory at a component fails with an error string
  and leaves already-created parents in place.  An empty path fails.

Location queries: `currentWorkingDirectory()`, `executablePath()`,
`executableDirectory()`, `homeDirectory()`, `tempDirectory()`,
`environmentVariable(name)` (returns `""` when unset).

`resolveAppPaths(const AppPathOptions&)` is pure/lexical (no mkdir):

| Field | Precedence / source |
| --- | --- |
| `saveDir` | `options.saveOverride` > `$DG_SAVE_DIR` > portable `<exeDir>/save` > OS default |
| `cacheDir` | `options.cacheOverride` > `$DG_CACHE_DIR` > portable `<exeDir>/cache` > OS default |
| `logDir` | `<cacheDir>/logs` |
| `portable` | `options.portable` or `$DG_PORTABLE` in `{1,true,TRUE,yes,YES,on,ON}` |
| `executableDir` | `options.executableDirOverride` else directory of `executablePath()` |
| `tempDir` | `tempDirectory()` |

`appName` defaults to `DrunkenGoddessReflux`.  `ensureAppDirectories(paths)`
creates `saveDir`, `cacheDir` and `logDir` in that order.

OS default directories:

| Platform | Save root | Cache root | Implementation detail |
| --- | --- | --- | --- |
| Windows | `%LOCALAPPDATA%/<app>/save` | `%LOCALAPPDATA%/<app>/cache` | falls back to `<home>/AppData/Local`; `GetModuleFileNameW` for exe; `TEMP`/`TMP` for temp |
| Linux | `$XDG_DATA_HOME/<app>/save` or `~/.local/share/<app>/save` | `$XDG_CACHE_HOME/<app>/cache` or `~/.cache/<app>/cache` | relative XDG values ignored; `readlink("/proc/self/exe")`; `$TMPDIR` or `/tmp`; `getpwuid` fallback for home |
| PS4 stub | `/data/<app>/save` | `/temp0/<app>/cache` | **TODO/verify** against OpenOrbis mounts (see §5) |

### 3.4 Threads (`thread.h`)

- `Mutex`: non-recursive, non-copyable.  Win32 `SRWLOCK` exclusive lock; Linux
  `pthread_mutex_t`; PS4 stub `std::mutex`.  `tryLock()` returns false when
  contended (Win32 returns bool; Linux `pthread_mutex_trylock` `EBUSY`).
- `ConditionVariable`: `wait(mutex)` may wake spuriously (always re-check
  predicates); `waitFor(mutex, timeout)` returns `false` on timeout, `true` if
  notified (possibly spuriously).  Win32 `CONDITION_VARIABLE` (ms-rounded up,
  `INFINITE` never used for timed waits); Linux `pthread_cond_timedwait` on
  `CLOCK_REALTIME`; PS4 stub `std::condition_variable`.
- `LockGuard<T>`: RAII lock for any `lock()`/`unlock()` type.
- `Thread`: move-only.  Constructor takes `std::function<void()>`,
  optional debugger name and stack size (0 = OS default).  Empty function
  throws `std::invalid_argument`; OS failure throws `std::system_error`.
  Destructor joins a still-joinable thread; `join()`/`detach()` on a
  non-joinable thread throw `std::logic_error`.  An exception escaping the
  thread function calls `std::terminate`.  `id()` returns `kInvalidThreadId`
  (0) for empty threads; `currentId()` and `hardwareConcurrency()` are
  available statically.  `setCurrentName()` is best-effort.
  - Windows: `_beginthreadex`; thread names via dynamically resolved
    `SetThreadDescription` (ignored on pre-Win10 1607); start data owned by the
    trampoline so detached threads are safe.
  - Linux: `pthread_create` with optional stack size attribute; names truncated
    to 15 bytes via `pthread_setname_np`; shared start state keeps `id()` safe
    for detached threads.
  - PS4 stub: `std::thread` / `std::mutex` / `std::condition_variable`;
    `stackSizeBytes` ignored; IDs use `std::hash<std::thread::id>`.

### 3.5 Dynamic libraries (`library.h`)

`DynamicLibrary` is move-only: `open(path, error)` (eager, local scope; closes
any previously open handle first), `close()`, `isOpen()`, `path()`,
`symbol(name, error)`, template `loadFunction<Fn>(name, error)`.

- Windows: `LoadLibraryExW` / `GetProcAddress` / `FreeLibrary`; errors include
  Win32 error text.  `defaultSuffix()` = `".dll"`, `decorateName("foo")` =
  `"foo.dll"`.
- Linux: `dlopen(RTLD_NOW | RTLD_LOCAL)` / `dlsym` / `dlclose`; errors from
  `dlerror()`.  `defaultSuffix()` = `".so"`, `decorateName("foo")` =
  `"libfoo.so"`.
- PS4 stub: `open()` always fails with an explicit "PS4 stub" error; suffix
  `.prx` / `lib<name>.prx` (TODO verify module format).

### 3.6 Window (`window.h`)

`Window::create(desc, error)` validates positive width/height.  `WindowMode`
is `Windowed`, `BorderlessFullscreen` or `Headless`.  `Window` is move-only;
all methods on a moved-from handle are safe no-ops/queries return defaults.
Native windows must be created, polled and destroyed on one thread.
`pollEvents(events)` first clears `events`, appends backend events, then
appends events queued via `pushEvent()` since the previous poll.

- `Headless` (all platforms, common `window.cpp`): always succeeds; tracks
  width/height/title; `requestClose()` sets `shouldClose()` and queues exactly
  one `CloseRequested`; `resize()` updates dimensions immediately and queues
  `Resized(width, height)`; invalid sizes ignored; `nativeHandle()` is null.
- `Windowed` / `BorderlessFullscreen` on Windows (`window_win32.cpp`):
  registered `DgPlatformWindowClass`, `CreateWindowExW`, adjusted client rect
  for resizable/windowed mode, full primary screen for borderless.
  `requestClose()` posts `WM_CLOSE`; `pollEvents` pumps `PeekMessageW` and
  dispatches.  `nativeHandle()` returns `HWND`.  Event mapping:
  `WM_CLOSE`/`WM_QUIT`/`WM_DESTROY` -> `CloseRequested`; `WM_SIZE` (not
  minimized) -> `Resized`; `WM_SETFOCUS`/`WM_KILLFOCUS` -> focus events;
  `WM_KEYDOWN`/`WM_KEYUP` -> `KeyDown`/`KeyUp` with virtual-key code in
  `param1` (`param2` = repeat flag); `WM_CHAR` -> UTF-8 `TextInput`;
  `WM_MOUSEMOVE` -> `MouseMove` client x/y; mouse buttons -> 1=left, 2=right,
  3=middle (`param2` = x); `WM_MOUSEWHEEL` -> wheel delta.
- `Windowed` / `BorderlessFullscreen` on Linux (`window_linux.cpp`):
  X11 (`XOpenDisplay`, `XCreateWindow`, `XMapWindow`, `WM_DELETE_WINDOW`
  protocol, `XStoreName`, size hints, `XResizeWindow`) when
  `DG_PLATFORM_HAVE_X11=1`; otherwise the factory returns `nullptr` with an
  explanatory error and `Headless` still works.  `nativeHandle()` returns the
  X11 `Window` id cast to `void*`.  `configure -> Resized`, `FocusIn/Out`,
  `KeyPress/Release` (`param1` = KeySym) + `TextInput` via `XLookupString`,
  `MotionNotify -> MouseMove`, button 1/3/2 mapped to 1/2/3, buttons 4/5 to
  wheel +/-120.
- PS4 stub (`window_ps4.cpp`): `createNativeWindowBackend` returns a stub
  backend that accepts the descriptor, tracks dimensions/title, and delivers
  close/resize events.  No real video output or pad input is attached yet
  (see §5).

### 3.7 Fatal errors (`fatal.h`)

- `setFatalHandler(handler, userData)` / `clearFatalHandler()` use atomic
  function-pointer + opaque-data storage, safe to call from low-memory paths.
- `fatalError(message)` / `fatalErrorf(format, ...)` (2047-byte output cap)
  format the message, invoke the custom handler if installed, otherwise write
  `[FATAL] <message>\n` to `stderr` and call the platform diagnostic hook
  (Windows `OutputDebugStringA`, Linux `syslog(LOG_CRIT)`), then call
  `std::abort()`.  Always terminates; never returns.

## 4. Verification

Standalone host build (from the workspace root):

```powershell
cmake -S repo\src\platform -B build\platform-mingw -G Ninja -DCMAKE_BUILD_TYPE=Debug -DCMAKE_CXX_COMPILER=g++
cmake --build build\platform-mingw
ctest --test-dir build\platform-mingw --output-on-failure
```

PS4 stub compile check (same host compiler, tests intentionally skipped):

```powershell
cmake -S repo\src\platform -B build\platform-ps4-stub -G Ninja -DCMAKE_BUILD_TYPE=Debug -DCMAKE_CXX_COMPILER=g++ -DDG_PLATFORM_TARGET=ps4
cmake --build build\platform-ps4-stub
```

Linux host/CI (not executable on the Windows RDP host used for d02):

```bash
cmake -S src/platform -B build/platform-linux -G Ninja -DCMAKE_BUILD_TYPE=Debug
cmake --build build/platform-linux
ctest --test-dir build/platform-linux --output-on-failure
```

On the Windows host, the Linux sources were only cross-compiled and linked
(not executed) with Zig 0.17.1 for `x86_64-linux-musl` and
`x86_64-linux-gnu`, including an X11-enabled compile of `window_linux.cpp`
against Debian X11 headers.  Executing the Linux tests on Linux CI remains the
outstanding verification step.

The six test executables are `dg_test_paths`, `dg_test_timer`,
`dg_test_thread`, `dg_test_library`, `dg_test_window` and `dg_test_platform`.
`dg_test_library` loads a synthetic test-only shared library
(`test_plugin.cpp`, built in the build tree, never committed as a binary) and
checks symbol lookup, error paths and move semantics.  `dg_test_platform`
spawns itself as a child process to confirm custom fatal handlers write their
message and the process still aborts with a non-zero exit code.

## 5. PS4 stub boundaries and TODO hooks

The PS4 branch is selected with `DG_PLATFORM_PS4=1` (automatically on Orbis
compilers, or via `-DDG_PLATFORM_TARGET=ps4` on a host for compile checks).
It currently compiles on the Windows host with MinGW g++ 14.2.0.  Nothing in
this branch has been linked or run on PS4 hardware/OpenOrbis yet.  The stub is
designed to be replaced file-by-file once group C tasks confirm the toolchain
and OS surface:

| File | Current stub behaviour | TODO hook (replace with) |
| --- | --- | --- |
| `platform_ps4.cpp` | `initialize()` no-op, returns true | module/system init required by OpenOrbis/ps4-kit; keep renderer/audio init in their layers |
| `timer_ps4.cpp` | `std::chrono::steady_clock`, `std::this_thread::sleep_for` | confirm clock resolution; switch to `sceKernelReadTsc`/`sceKernelGetSystemTimeWide` or `sceKernelUsleep` if needed |
| `paths_ps4.cpp` | exe `/app0/eboot.bin`, home `/data`, temp `/temp0`; save `/data/<app>/save`, cache `/temp0/<app>/cache`; `mkdir`/`_mkdir` host shim | verify executable path, cwd query and writable persistent/temporary mount points under the chosen loader/firmware |
| `thread_ps4.cpp` | `std::mutex` / `std::condition_variable` / `std::thread`; `hash(thread::id)`; `stackSizeBytes` ignored | `ScePthread`/`pthread_*` equivalents, explicit stack size/affinity, real thread id and debug name, CPU count |
| `library_ps4.cpp` | `open()` always fails with explicit stub message; suffix `.prx` | decide static linking vs `sceKernelLoadStartModule` / PRX loader; verify suffix |
| `window_ps4.cpp` | stub backend tracks dimensions/close/resize events; `nativeHandle()` null | attach video output/swapchain (c06/d04) for handle and video mode; translate flip/vblank framing; feed pad/system events from input layer (c07/d07); confirm termination request mechanism |
| `fatal_ps4.cpp` | stderr already written by common `fatal.cpp`; platform hook no-op | emit to kernel/debug log (`sceKernelDebugOutText`/klog) and/or on-screen fatal path once logging/UI exists |

Common code (`platform.cpp`, `timer.cpp`, `paths.cpp`, `library.cpp`,
`fatal.cpp`, `window.cpp` headless backend) is platform-independent and
shared by all three targets.

## 6. Notes for consumers

- **Host build**: link `dg::platform`; do not include per-platform files
  directly.  Keep include paths as `"platform/<header>.h"`.
- **d01/build**: add `src/platform` via `add_subdirectory` and set
  `-DDG_PLATFORM_TARGET=ps4` (or rely on `CMAKE_SYSTEM_NAME=Orbis`/`PS4`) for
  the console preset.
- **d04/renderer**: use `Window::create` with `Headless` for CI smoke tests;
  take `nativeHandle()` only after checking `isHeadless()`.  Native window
  ownership stays with the caller's thread.
- **d06/audio, d07/input**: use `Thread`, `Mutex`, `ConditionVariable` and
  `FrameTimer` instead of direct OS threading; call
  `platform::initialize()` once during startup and `shutdown()` at exit.
- **d08/d09 asset + save layers**: call `resolveAppPaths()` and
  `ensureAppDirectories()` for save/cache/log roots; honour
  `$DG_SAVE_DIR`/`$DG_CACHE_DIR` for tests and `$DG_PORTABLE=1` for
  portable runs.
- **Linux CI**: install `libx11-dev` to exercise native windows; otherwise
  headless mode and all other modules work without X11.
