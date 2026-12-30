# Platform abstraction layer (`dg::platform`)

Status: implemented for Windows, Linux and PS4 (`d02`, agent 19; PS4 libkernel
backends and `readFile` added by `s03`, agent 2).  The PS4 window backend is
still a deliberate boundary stub (video output/input belong to `c06`/`d04` and
`c07`/`d07`).  Source lives in `src/platform/`, host unit tests in
`tests/platform/`.

## 1. Purpose and scope

`dg::platform` isolates the clean-room runtime and PS4 port from
operating-system APIs for these concerns:

| Header | Concern |
| --- | --- |
| `platform/platform.h` | umbrella include + process init/shutdown + target name |
| `platform/timer.h` | monotonic clock, sleeps, `Stopwatch`, `FrameTimer` |
| `platform/paths.h` | portable lexical path helpers, save/cache/log directory resolution |
| `platform/file.h` | whole-file read primitive (`readFile`, `FileReadResult`) |
| `platform/thread.h` | `Mutex`, `ConditionVariable`, `LockGuard`, `Thread` |
| `platform/library.h` | `DynamicLibrary` (DLL / `.so` / PS4 `.prx`) |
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
| `DG_PLATFORM_TARGET` | `auto` | `windows`, `linux`, `ps4` or `auto` (from `CMAKE_SYSTEM_NAME`).  `ps4` on a host selects the PS4 sources.  Without OpenOrbis headers this is a compile-check build using standard-library fallbacks (`DG_PLATFORM_PS4_SDK=0`). |
| `DG_PLATFORM_BUILD_TESTS` | `ON` when standalone, else `OFF` | builds/registers host unit tests under `tests/platform` (not built for `ps4`) |
| `DG_PLATFORM_ENABLE_X11` | `ON` | Linux only: use X11 for native windows when `find_package(X11)` succeeds |
| `DG_PLATFORM_PS4_SDK_INCLUDE_DIR` | empty | PS4 only: directory containing `orbis/libkernel.h` (or an OpenOrbis root with `include/orbis/libkernel.h`).  If empty, CMake probes `${PS4_TOOLCHAIN}/include`.  When found, sets `DG_PLATFORM_PS4_SDK=1`; otherwise `0` (host fallback). |

Target `dg_platform` (alias `dg::platform`) is a static library.  Windows links
`winmm` and `user32`; Linux links `Threads::Threads`, `${CMAKE_DL_LIBS}` and
optionally X11; PS4 links no extra libraries through CMake (the OpenOrbis
toolchain adds `-lc -lkernel -lc++` and `crt1.o` at link time).

PS4 cross-compilation uses `cmake/toolchains/ps4.cmake` with an extracted
OpenOrbis v0.5.4 toolchain (`-DPS4_TOOLCHAIN=<root>`, or `OO_PS4_TOOLCHAIN` /
`OPENORBIS_ROOT` in the environment).  The toolchain file targets
`x86_64-pc-freebsd12-elf` with `clang`/`clang++`/`ld.lld` from the host PATH,
adds the OpenOrbis sysroot and include order (`include/c++/v1` before
`include`), defines `_GNU_SOURCE`, and links directly with `ld.lld` using
`link.x` + `lib/crt1.o` (matching `samples/hello_world/Makefile`).  See
section 5 for the verified commands.

## 3. API contract

### 3.1 Lifecycle (`platform.h`)

- `initialize(std::string* error = nullptr)`: idempotent.  Windows calls
  `timeBeginPeriod(1)` once to get 1 ms timer resolution (failure reported in
  `*error`); Linux is a no-op that returns `true`; PS4 is also a no-op because
  libkernel needs no process-wide setup (renderer/audio/input load their own
  `sceSysmodule` modules in their layers).
- `shutdown() noexcept`: releases what `initialize()` acquired; safe to call
  repeatedly or before `initialize()`.
- `isInitialized() noexcept`: true between a successful `initialize()` and
  `shutdown()`.
- `platformName() noexcept`: compile-time `"windows"`, `"linux"` or `"ps4"`.

### 3.2 Timers (`timer.h`)

- `monotonicNanos()`: `QueryPerformanceCounter` on Windows,
  `clock_gettime(CLOCK_MONOTONIC)` on Linux, `sceKernelGetProcessTime()` × 1000
  on PS4 (`DG_PLATFORM_PS4_SDK=1`; the PS4 value is microseconds, converted to
  nanoseconds).  The `DG_PLATFORM_PS4_SDK=0` host compile-check fallback uses
  `std::chrono::steady_clock`.  Non-decreasing, arbitrary epoch.
- `sleepFor(nanoseconds)` / `sleepForMs(uint64_t)`: zero/negative durations are
  no-ops.  Windows uses `std::this_thread::sleep_for`; Linux loops `nanosleep`
  over `EINTR`; PS4 uses `sceKernelNanosleep()` with an `OrbisKernelTimespec`
  and resumes the remaining time on `ORBIS_KERNEL_ERROR_EINTR` (the SDK=0 host
  fallback uses `std::this_thread::sleep_for`).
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
  and leaves already-created parents in place.  An empty path fails.  PS4 uses
  `sceKernelStat` with `S_ISDIR`/`S_ISREG` and `sceKernelMkdir(path, 0755)`;
  paths must be absolute (relative paths fail with an explicit error).  The
  `DG_PLATFORM_PS4_SDK=0` host compile-check fallback uses host `stat`/`mkdir`
  with the same path semantics and constants.

Location queries: `currentWorkingDirectory()`, `executablePath()`,
`executableDirectory()`, `homeDirectory()`, `tempDirectory()`,
`environmentVariable(name)` (returns `""` when unset).  On PS4:
`executablePath()` = `/app0/eboot.bin`, `currentWorkingDirectory()` = `/`
(the kernel rejects relative paths and has no usable `getcwd`),
`homeDirectory()` = `/data`, `tempDirectory()` = `/temp0`;
`environmentVariable` reads the process environment via `std::getenv`.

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
| PS4 | `/data/<app>` (p27; DGRS adds `save/` and `config/`) | `/temp0/<app>/cache` | fixed mount points; absolute `sceKernelStat`/`sceKernelMkdir` (verify mounts on hardware, section 5) |

#### 3.3.1 Whole-file reads (`file.h`)

`readFile(path, maxBytes = 64 MiB)` normalizes `path` with `normalizePath` and
returns a `FileReadResult { status, bytes, error }`:

| Status | Meaning |
| --- | --- |
| `Ok` | exact file bytes returned (empty file is valid) |
| `NotFound` | missing file or missing parent |
| `NotRegularFile` | directory, device or other non-regular object |
| `TooLarge` | size from stat exceeds `maxBytes` (checked before allocating) |
| `IoError` | any other open/stat/read failure or empty path |

- Windows (`file_win32.cpp`): UTF-8 -> UTF-16 path conversion, `GetFileAttributesW`
  + `CreateFileW` + `GetFileSizeEx` + `ReadFile` loop; handles closed with RAII.
- Linux (`file_linux.cpp`): `open(O_RDONLY | O_CLOEXEC)`, `fstat`, `S_ISREG`,
  `read` loop retried on `EINTR`; file descriptors closed with RAII.
- PS4 SDK (`file_ps4.cpp`, `DG_PLATFORM_PS4_SDK=1`): requires an absolute path,
  then `sceKernelOpen(path, O_RDONLY, 0)` -> `sceKernelFstat` -> `S_ISREG` ->
  size check -> `sceKernelPread` loop (retries `ORBIS_KERNEL_ERROR_EINTR`, checks
  the high bit of the `size_t` return for negative kernel errors and rejects
  counts above the requested chunk) -> `sceKernelClose`.  Error text includes
  the hex kernel error and symbolic `ORBIS_KERNEL_ERROR_*` name.
- PS4 host fallback (`DG_PLATFORM_PS4_SDK=0`): same absolute-path rule and
  status mapping using host `stat`/`fopen`/`fread` so the PS4 sources compile on
  a host without the SDK headers; not used on real PS4 builds.

### 3.4 Threads (`thread.h`)

- `Mutex`: non-recursive, non-copyable.  Win32 `SRWLOCK` exclusive lock; Linux
  `pthread_mutex_t`; PS4 `OrbisPthreadMutex` via `scePthreadMutexInit` /
  `scePthreadMutexLock` / `scePthreadMutexTrylock` / `scePthreadMutexUnlock` /
  `scePthreadMutexDestroy`.  `tryLock()` returns false when contended (Win32
  returns bool; Linux `pthread_mutex_trylock` `EBUSY`; PS4
  `ORBIS_KERNEL_ERROR_EBUSY` or `EBUSY`).
- `ConditionVariable`: `wait(mutex)` may wake spuriously (always re-check
  predicates); `waitFor(mutex, timeout)` returns `false` on timeout, `true` if
  notified (possibly spuriously).  Win32 `CONDITION_VARIABLE` (ms-rounded up,
  `INFINITE` never used for timed waits); Linux `pthread_cond_timedwait` on
  `CLOCK_REALTIME`; PS4 `OrbisPthreadCond` via `scePthreadCondWait` /
  `scePthreadCondTimedwait` / `scePthreadCondSignal` / `scePthreadCondBroadcast`.
  PS4 timed wait takes a relative `OrbisKernelUseconds` (`uint32_t`), not an
  absolute timespec: positive sub-microsecond timeouts round up to 1 us,
  timeouts above `UINT32_MAX` us are split into consecutive waits, `EINTR` is
  retried, and `ORBIS_KERNEL_ERROR_ETIMEDOUT` (or `ETIMEDOUT`) returns false.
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
  - PS4 SDK: `scePthreadCreate` with an `OrbisPthreadAttr` (`scePthreadAttrInit`,
    optional `scePthreadAttrSetstacksize`, `scePthreadAttrDestroy`); names via
    `scePthreadRename(scePthreadSelf(), name)` truncated to 15 bytes; `join` /
    `detach` via `scePthreadJoin` / `scePthreadDetach`; `ThreadId` is the
    `OrbisPthread` bytes copied into `ThreadId` (`std::memcpy`); start state is
    a `shared_ptr<ThreadStartData>` held by both the creator and the trampoline
    so detached threads and `id()` stay valid.  `hardwareConcurrency()` uses
    `std::thread::hardware_concurrency()` and falls back to 8 (Jaguar cores)
    when it reports 0.
  - PS4 host compile-check fallback (`DG_PLATFORM_PS4_SDK=0`):
    `std::thread` / `std::mutex` / `std::condition_variable`; `stackSizeBytes`
    ignored; IDs use `std::hash<std::thread::id>`.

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
- PS4 SDK: relocatable modules (`.prx`) are loaded with
  `sceKernelLoadStartModule(path, 0, nullptr, 0, nullptr, nullptr)`; `path`
  must be absolute (e.g. `/app0/sce_module/libExample.prx`).  Returns a
  `uint32_t` handle (`ORBIS_FAIL` / negative values / 0 are treated as
  failure); `close()` calls `sceKernelStopUnloadModule` with the handle;
  `symbol()` calls `sceKernelDlsym(handle, name, &address)` and fails on
  non-zero return or null address.  `defaultSuffix()` = `".prx"`,
  `decorateName("foo")` = `"libfoo.prx"`.
- PS4 host compile-check fallback (`DG_PLATFORM_PS4_SDK=0`): `open()` and
  `symbol()` return explicit errors mentioning the missing OpenOrbis SDK
  headers; suffix/decorateName behave as above.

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
- PS4 (`window_ps4.cpp`): remains a boundary stub after `s03`.
  `createNativeWindowBackend` returns a stub backend that accepts the
  descriptor, tracks dimensions/title, and delivers close/resize events.
  Video output/swapchain wiring is left to `c06`/`d04`, pad/system events to
  `c07`/`d07`, and the termination-request mechanism to `c04`/`c12`.

### 3.7 Fatal errors (`fatal.h`)

- `setFatalHandler(handler, userData)` / `clearFatalHandler()` use atomic
  function-pointer + opaque-data storage, safe to call from low-memory paths.
- `fatalError(message)` / `fatalErrorf(format, ...)` (2047-byte output cap)
  format the message, invoke the custom handler if installed, otherwise write
  `[FATAL] <message>\n` to `stderr` and call the platform diagnostic hook
  (Windows `OutputDebugStringA`, Linux `syslog(LOG_CRIT)`, PS4
  `sceKernelDebugOutText`), then call `std::abort()`.  Always terminates; never
  returns.
- PS4 SDK (`fatal_ps4.cpp`, `DG_PLATFORM_PS4_SDK=1`): formats
  `[FATAL] <message>\n` into a 1024-byte buffer with `std::snprintf` and emits
  it on channel 0 via `sceKernelDebugOutText(0, line)` (plain preformatted
  string; matches the OpenOrbis trophies sample).  The `DG_PLATFORM_PS4_SDK=0`
  host fallback is a no-op because common `fatal.cpp` already wrote to stderr.

## 4. Verification

Standalone host build (from the workspace root):

```powershell
cmake -S repo\src\platform -B build\platform-mingw -G Ninja -DCMAKE_BUILD_TYPE=Debug -DCMAKE_CXX_COMPILER=g++
cmake --build build\platform-mingw
ctest --test-dir build\platform-mingw --output-on-failure
```

PS4 host compile-check (same host compiler, standard-library fallbacks
`DG_PLATFORM_PS4_SDK=0`, tests intentionally skipped):

```powershell
cmake -S repo\src\platform -B build\platform-ps4-hostcheck -G Ninja -DCMAKE_BUILD_TYPE=Debug -DCMAKE_CXX_COMPILER=g++ -DDG_PLATFORM_TARGET=ps4
cmake --build build\platform-ps4-hostcheck
```

PS4 cross-compile and link against OpenOrbis v0.5.4 (the `dg_render` OpenGNM
target is disabled here; full PS4 builds supply `DG_OPENGNM_INCLUDE_DIR`,
`DG_OPENORBIS_INCLUDE_DIR` and `DG_OPENGNM_LIBRARY`, see `src/render/CMakeLists.txt`):

```powershell
cmake -S repo -B build\ps4 -G Ninja `
  -DCMAKE_TOOLCHAIN_FILE=repo/cmake/toolchains/ps4.cmake `
  -DPS4_TOOLCHAIN=<extracted-OpenOrbis-v0.5.4-root> `
  -DCMAKE_BUILD_TYPE=Release -DDG_RENDER_PS4_GNM=OFF
cmake --build build\ps4 --target dg_platform
cmake --build build\ps4 --target drunken_goddess
llvm-readobj --file-headers --dynamic-table build\ps4\bin\drunken_goddess
```

The toolchain needs `clang`, `clang++`, `ld.lld`, `llvm-ar` and `llvm-ranlib`
on the host PATH (CI installs `clang-18` and `lld-18`; CMake also looks in
`${PS4_TOOLCHAIN}/bin/<host>`).

Linux host/CI (not executable on the Windows RDP host used for d02/s03):

```bash
cmake -S src/platform -B build/platform-linux -G Ninja -DCMAKE_BUILD_TYPE=Debug
cmake --build build/platform-linux
ctest --test-dir build/platform-linux --output-on-failure
```

On the Windows host, the Linux sources were only cross-compiled and linked
(not executed) with Zig 0.17.1 for `x86_64-linux-musl` and
`x86_64-linux-gnu` (d02), including an X11-enabled compile of `window_linux.cpp`
against Debian X11 headers.  Executing the Linux tests on Linux CI remains the
outstanding verification step.

The seven test executables are `dg_test_paths`, `dg_test_file`,
`dg_test_timer`, `dg_test_thread`, `dg_test_library`, `dg_test_window` and
`dg_test_platform`.  `dg_test_file` covers text/binary/NUL bytes, normalized
path input, inclusive `maxBytes`, `TooLarge`, empty files, missing files/parents,
directories and empty paths.  `dg_test_library` loads a synthetic test-only
shared library (`test_plugin.cpp`, built in the build tree, never committed as
a binary) and checks symbol lookup, error paths and move semantics.
`dg_test_platform` spawns itself as a child process to confirm custom fatal
handlers write their message and the process still aborts with a non-zero exit
code.

Observed results on 2026-12-29 (Windows RDP host, MinGW g++ 14.2.0, CMake
3.31.6, Ninja; PS4 build with clang/clang++ 20.1.8 + ld.lld from
`C:\Program Files\LLVM\bin`):

- standalone `src/platform` Debug build: 7/7 CTest tests passed;
- top-level Release build with `-DDG_WARNINGS_AS_ERRORS=ON`: 197 build steps,
  64/64 CTest tests passed;
- PS4 host compile-check: 16/16 objects archived into `libdg_platform.a`;
- PS4 OpenOrbis v0.5.4 cross-build: `dg_platform` compiled with `-Wall -Wextra`
  and no warnings, `drunken_goddess` linked as an ELF64 x86-64 PIE (`ET_DYN`,
  entry `_start`, `DT_NEEDED` = `libkernel.so`), and all 31 `sce*` symbols
  referenced by `dg_platform` are exported by OpenOrbis's `libkernel.so`;
- no PS4 hardware or emulator execution was possible on this host; runtime
  behavior (mounts, clock resolution, PRX loading, klog output) must be smoke
  tested on target hardware (section 5.2).

## 5. PS4 backend implementation and API evidence (s03)

The PS4 branch is selected with `DG_PLATFORM_PS4=1` (automatically on Orbis
compilers, or via `-DDG_PLATFORM_TARGET=ps4` on a host).  `ps4_sdk.h` selects
between the real OpenOrbis/libkernel implementation (`DG_PLATFORM_PS4_SDK=1`)
and a standard-library host compile-check fallback (`DG_PLATFORM_PS4_SDK=0`).
CMake sets `DG_PLATFORM_PS4_SDK=1` when `orbis/libkernel.h` is found (from
`DG_PLATFORM_PS4_SDK_INCLUDE_DIR`, `${PS4_TOOLCHAIN}/include`, or the compiler
sysroot), and fails configuration for a real `CMAKE_SYSTEM_NAME=Orbis`/`PS4`
build if the OpenOrbis headers are missing.  On a host with
`-DDG_PLATFORM_TARGET=ps4` and no headers it selects the fallback and prints a
status message.

### 5.1 Implemented backends

All OpenOrbis citations below are from OpenOrbis toolchain **v0.5.4**
(`toolchain-llvm-18.tar.gz`, SHA-256
`3c7cd5bb593ca74fa1c13fd59f3938dc0fc07985167f7275063019e63abe4526`, extracted
locally).  The extracted `include/orbis/libkernel.h` is 700 lines with SHA-256
`3C9DE7AF9D0EC7227540FC2DEFBC5C08E3BCD7693CAA6FF8088A125F7B35A4CF`; function
line numbers match the 707-line `0a1aaf9` revision cited elsewhere in
`docs/ps4/`.

| File | PS4 implementation (SDK path) | Evidence |
| --- | --- | --- |
| `platform_ps4.cpp` | `initialize()`/`shutdown()` are no-ops; libkernel needs no process setup, renderer/audio/input own `sceSysmodule` loading | OpenOrbis libkernel functions are direct exports (no init API required); `docs/ps4/runtime_constraints.md` |
| `timer_ps4.cpp` | `sceKernelGetProcessTime()` microseconds × 1000; `sceKernelNanosleep()` with `OrbisKernelTimespec`, retry remaining time on `ORBIS_KERNEL_ERROR_EINTR` | `orbis/libkernel.h:209`, `:337`; `orbis/_types/kernel.h:179`; `ORBIS_KERNEL_ERROR_EINTR` `errors.h:11`; microsecond unit per ps4-kit `runtime/ps4_runtime.cpp` (2 s = 2,000,000 ticks) |
| `paths_ps4.cpp` | exe `/app0/eboot.bin`, cwd `/`, home `/data`, temp `/temp0`, environment via `std::getenv`; `sceKernelStat` + `S_ISDIR`/`S_ISREG`; recursive `sceKernelMkdir(path, 0755)` tolerating `EEXIST` for directories; absolute paths required | `libkernel.h:415`, `:317`; `sys/stat.h:44,47`; `orbis/_types/kernel.h:176-177`; `ORBIS_KERNEL_ERROR_EEXIST` `errors.h:24`; mounts `docs/ps4/runtime_constraints.md` 6.2 and `docs/ps4/asset_pipeline.md` 3.1 |
| `file_ps4.cpp` | absolute path -> `sceKernelOpen(O_RDONLY)` -> `sceKernelFstat` -> `S_ISREG` -> size limit -> `sceKernelPread` loop (retry `EINTR`, check high-bit kernel errors, reject oversized counts) -> `sceKernelClose`; errors name `ORBIS_KERNEL_ERROR_*` codes | `libkernel.h:339`, `:141`, `:349`, `:81`; `fcntl.h:44` (`O_RDONLY`); `sys/stat.h:47`; `errors.h:5-93` |
| `thread_ps4.cpp` | `Mutex`: `OrbisPthreadMutex` (`scePthreadMutexInit/Lock/Trylock/Unlock/Destroy`, `EBUSY` -> false); `ConditionVariable`: `OrbisPthreadCond` (`CondInit/Wait/Timedwait/Signal/Broadcast/Destroy`; timed wait takes relative `OrbisKernelUseconds`, splits > `UINT32_MAX` us, retries `EINTR`, `ETIMEDOUT` -> false); `Thread`: `OrbisPthreadAttr` (`AttrInit/Setstacksize/Destroy`), `scePthreadCreate/Join/Detach/Self/Rename`, `ThreadId` from `OrbisPthread` bytes, shared start state for detached threads, `hardwareConcurrency()` fallback 8 | `libkernel.h:459,484,507,537,539,541,543,547,549,551,553,575,609,617,621,631,633,637,669`; typedefs `orbis/_types/pthread.h:45-51`; `OrbisKernelUseconds` `orbis/_types/kernel.h:154`; `ORBIS_KERNEL_ERROR_EBUSY/EINTR/ETIMEDOUT` `errors.h:23,11,69` |
| `library_ps4.cpp` | `sceKernelLoadStartModule(path,0,nullptr,0,nullptr,nullptr)` (absolute `.prx` path; `0`/`ORBIS_FAIL`/negative => error), `sceKernelStopUnloadModule`, `sceKernelDlsym`; `defaultSuffix()` `.prx`, `decorateName("foo")` `libfoo.prx` | `libkernel.h:293`, `:417`, `:125`; `OrbisKernelModule` `orbis/_types/kernel.h:155`; `ORBIS_FAIL` `errors.h:5`; sample `samples/using_library/using_library/main.cpp:21` and `samples/piglet/piglet/PigletApplication.cpp:65-73` (`< 0` check) |
| `fatal_ps4.cpp` | formats `[FATAL] <message>\n` (1024-byte buffer) and calls `sceKernelDebugOutText(0, line)` (plain preformatted string, not a format string) | `libkernel.h:27`; `samples/trophies/trophies/util.h:32` passes a preformatted buffer |
| `window_ps4.cpp` | boundary stub retained: accepts descriptor, tracks size/title, close/resize events; `nativeHandle()` null | TODOs handed off to `c06/d04` (video), `c07/d07` (pad/system events), `c04/c12` (termination) |

Common code (`platform.cpp`, `file.cpp`, `timer.cpp`, `paths.cpp`,
`library.cpp`, `fatal.cpp`, `window.cpp` headless backend) and the
`file_win32.cpp` / `file_linux.cpp` read implementations are shared by host
targets and never include OpenOrbis headers.  The embedded OpenOrbis toolchain
`lib/libkernel.so` exports all 31 `sce*` symbols used by `dg_platform` (981
dynamic symbols total), and `ld.lld` resolves the PIE with `DT_NEEDED`
`libkernel.so`.  A full link test pulling `readFile`, `DynamicLibrary`,
`Thread`, `Mutex`, `fatalError` and timer/path calls from `libdg_platform.a`
also succeeded with only `sce*`/`pthread_*` dynamic imports.

### 5.2 Verified vs assumed (and next verification steps)

| Item | Status | Evidence / next step |
| --- | --- | --- |
| API names, signatures, types, error constants | **Verified** offline | All symbols compiled with `-Wall -Wextra` against OpenOrbis v0.5.4 headers (citations above); exported by `libkernel.so` |
| CMake PS4 compile/link integration | **Verified** offline | `cmake/toolchains/ps4.cmake` + `Orbis.cmake` build `dg_platform` and `drunken_goddess` ELF; see section 4 |
| `sceKernelGetProcessTime` unit is microseconds | **Verified** from public source, not measured on hardware | ps4-kit `runtime/ps4_runtime.cpp` compares deltas to 2,000,000 for 2 s and comments the clock is `us`; verify wrap/resolution with an on-console timer smoke test (`c12`) |
| `sceKernelPread` returns `size_t` but reports errors as negative `0x8002xxxx` values | **Assumed** (header declares `size_t`) | Code checks the high bit and rejects counts > chunk; verify on hardware by forcing a read error/EOF mid-file and checking `readFile` status + `error` text |
| `sceKernelLoadStartModule` handle is a positive non-zero id; `0`/`ORBIS_FAIL`/negative is failure; `.prx` modules load from `/app0/sce_module/` | **Partly verified** from samples, not on hardware | Samples use `int32_t` handles with `< 0` / `ORBIS_OK` checks and `/app0/sce_module/libExample.prx`; test a real PRX load/symbol call on a test kit |
| `/app0`, `/data`, `/temp0` mounts and `/app0/eboot.bin` executable path; no usable `getcwd` | **Verified** public docs / ps4-kit, not on hardware | `docs/ps4/runtime_constraints.md` 6.2, `docs/ps4/asset_pipeline.md` 3.1; smoke-test `resolveAppPaths`/`ensureAppDirectories`/`readFile` on console and confirm `/data` writability under the loader used by `c04` |
| `sceKernelDebugOutText(0, line)` emits plain text (no printf formatting) | **Verified** from OpenOrbis trophies sample and public code snippets; visibility unverified | `samples/trophies/trophies/util.h:32`; confirm output appears in the chosen debug channel (klog/net/on-screen) on hardware |
| `scePthread*` return `0` on success and negative `ORBIS_KERNEL_ERROR_*` on failure | **Assumed** (matches PS4 kernel convention and error constants) | Compare `rc == 0` / `rc < 0` handling with a hardware smoke test of lock/trylock/timeout; `scePthreadCondTimedwait` timeout uses `ETIMEDOUT`/`EBUSY` mapping |
| `Thread::hardwareConcurrency()` (via libc++ `std::thread::hardware_concurrency()`) and default stack sizes | **Assumed**; falls back to 8 when 0 | Print value on hardware; adjust if the PS4 loader reports a different core count |
| PS4 runtime execution of any test | **Not done** (no PS4 hardware/emulator on host) | Next step: boot the built ELF via the chosen loader (OpenOrbis/ps4-kit, `c04`/`c12`), run a console smoke program exercising timer, thread/condvar, mkdir/readFile, PRX load and fatal log |

## 6. Notes for consumers

- **Host build**: link `dg::platform`; do not include per-platform files
  directly.  Keep include paths as `"platform/<header>.h"`.
- **d01/build**: add `src/platform` via `add_subdirectory`.  For the console
  preset use `-DCMAKE_TOOLCHAIN_FILE=cmake/toolchains/ps4.cmake` with
  `-DPS4_TOOLCHAIN=<OpenOrbis root>` (which sets `CMAKE_SYSTEM_NAME=Orbis` and
  `DG_TARGET_PS4=ON`); `-DDG_PLATFORM_TARGET=ps4` on a Windows/Linux host is
  only a compile-check mode.
- **d04/renderer**: use `Window::create` with `Headless` for CI smoke tests;
  take `nativeHandle()` only after checking `isHeadless()`.  Native window
  ownership stays with the caller's thread.
- **d06/audio, d07/input**: use `Thread`, `Mutex`, `ConditionVariable` and
  `FrameTimer` instead of direct OS threading; call
  `platform::initialize()` once during startup and `shutdown()` at exit.
- **d08/d09 asset + save layers**: call `resolveAppPaths()` and
  `ensureAppDirectories()` for save/cache/log roots and `readFile()` for
  whole-file loads; on PS4 pass absolute `/app0/...`, `/data/...` or
  `/temp0/...` paths.  Honour `$DG_SAVE_DIR`/`$DG_CACHE_DIR` for tests and
  `$DG_PORTABLE=1` for portable runs.
- **Linux CI**: install `libx11-dev` to exercise native windows; otherwise
  headless mode and all other modules work without X11.
