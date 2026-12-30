# PS4 input/save smoke sample (task p65)

`p65` delivers a real PS4 input/persistence smoke payload for the faithful port:
it drives the **real OpenOrbis `scePad`/`sceUserService` glue** in `src/input`
through the DualShock 4 (DS4) → recovered-action pipeline, and it drives the
**real `dg::persistence::PersistenceService`** over real files under the console
save root (typed round-trips, backup rotation, corrupt backup recovery,
double-corruption quarantine, newer-schema refusal, slot lifecycle, language
sync). Both phases are exercised by host unit tests (against the real SCE glue
translation units compiled with `tests/input/fake_orbis` + fake
`scePad`/`sceUserService` sources) and linked into a reproducible PS4
executable + fake PKG.

**Status:** implementation, host tests, PS4 cross-build and fake-PKG
validation are complete and verified locally. **Running the payload on real
PS4 hardware is PENDING** — this fleet has no console, so every hardware claim
below is explicitly marked `[HARDWARE-PENDING]`.

## Evidence labels

| Label | Meaning |
|---|---|
| `[VDF]` | Shipped original Windows release Steam Input VDFs (`Config/SteamInput/game_actions_4150720.vdf` sha256 `008b6a2e…`, `ps4_controller.vdf` sha256 `5cf44683…`), derived into `analysis/input/ps4_mapping.json` (sha256 `bf5fc7b252fc914a1cce62bce5fac2ffcfcf64a63afa1af1ce7ba3e0f7a2bd75`). |
| `[OPENORBIS]` | OpenOrbis v0.5.4 (`b458dfd9d2f5c40aa249b127c9b9b4488afdc686`, release archive SHA-256 `3c7cd5bb593ca74fa1c13fd59f3938dc0fc07985167f7275063019e63abe4526`) headers `include/orbis/_types/pad.h`, `include/orbis/Pad.h`, `include/orbis/UserService.h` and the `libScePad.so`/`libSceUserService.so` stubs. |
| `[REPO]` | Existing merged repository code consumed unchanged: `src/input`, `src/save`, `src/persistence`, `src/platform`. |
| `[HOST-TEST]` | Observed on this Windows host with GCC 14.2.0 / CMake 3.31.6 (host tests + ad-hoc host CLI run). |
| `[LOCAL-BUILD]` | Observed on this Windows host with Git Bash + LLVM 20.1.8 + OpenOrbis v0.5.4 + PkgTool.Core. |
| `[HARDWARE-PENDING]` | Requires a real PS4 console; not executed here. |

The DS4 mapping is currently the `c07` VDF-derived table `[VDF]`; the
native-exe/recovered mapping work of `p11`/`p46` may refine bindings. The
smoke is data-driven (`Ps4PadLayout` + `analysis/input/ps4_mapping.json` +
`src/input` tables), so a binding correction lands in one place and the smoke
self-test follows it. No recovered-mapping change has been observed on `main`
at the time of writing.

## 1. Deliverables

| Path | Purpose |
|---|---|
| `src/ps4_smoke/ps4_input_save_smoke.hpp/.cpp` | SDK-free smoke core: mapping self-test (34 checks), live `Ps4RuntimeInput` probe with transition log/stats, `PersistenceService` save-root smoke (27 checks + artifact SHA-256 listing), root guard/cleanup, CLI parser and `run_smoke_cli()` (exit codes 0 pass, 1 usage, 2 input failure, 3 save failure). |
| `src/ps4_smoke/ps4_input_save_smoke_main.cpp` | PS4 entry point (`main` calls `dg::ps4smoke::run_smoke_cli`). |
| `src/ps4_smoke/CMakeLists.txt` | PS4-only executable `dg_ps4_input_save_smoke` (links `dg_input dg_persistence dg_save dg_platform dg_warnings`; `dg_input` supplies `ps4_input.cpp`, `ps4_user_service_sce.cpp`, `ps4_runtime_input_sce.cpp` and `ScePad`/`SceUserService` on PS4 targets). |
| `tests/ps4_smoke/test_ps4_smoke.cpp`, `CMakeLists.txt` | Host CTest `dg_ps4_smoke_tests` (11 tests / 339 checks): compiles the same `ps4_input_save_smoke.cpp` plus the real SCE glue TUs against `tests/input/fake_orbis` and fake `scePad`/`sceUserService` sources. Added to `tools/ci/host_test_inventory.py` (`ps4_smoke` module) and root `CMakeLists.txt`. |
| `scripts/ps4/ci/build-ps4-input-save-smoke.sh` | Reproducible build: CMake configure/build → readelf/import/marker audit → `create-fself` (`.oelf`, `.eboot.bin`) → fake PKG via `scripts/ps4/build_pkg.py` (`DGOD00005`) → `build-info.txt` + `SHA256SUMS.txt`. |
| `.github/workflows/build-ps4.yml` (`ps4-input-save` job) | CI job on `ubuntu-latest` (30 min) running the script and uploading `ps4-input-save-<run>-<attempt>` artifacts; console execution stays PENDING. |
| `scripts/ps4/ci/validate-workflow.py` | Extended jobs/scripts/artifact-prefix expectations and builder needle checks for `ps4-input-save`. |
| `reports/tasks/p65.md` | Task evidence and handoff report. |

## 2. Smoke CLI

```text
usage: dg_ps4_input_save_smoke [--save-root <dir>] [--input-seconds <0..600>] [--require-live]
```

* `--save-root <dir>` — base save root; the smoke writes only under
  `<dir>/p65-smoke`. Default (empty) resolves `dg::persistence::resolve_persistence_paths`
  with `app_name = "DrunkenGoddessReflux"` (the p27 production wiring).
* `--input-seconds <n>` — live `scePad` probe window at 60 Hz (default 10 s,
  0..600; 0 disables the live phase so the persistence smoke can run solo).
* `--require-live` — turn "no fresh hardware pad sample" from `PENDING` into an
  input failure (exit 2); default reports PENDING and continues.
* `-h`/`--help` — usage, exit 0.

Output lines are greppable: check lines are `[ OK ] p65:<group> <name> -- <detail>`
or `[FAIL] p65:<group> <name> -- <detail>` (groups `input`/`save`), info lines
are `p65: <text>`, and the run ends with
`p65: RESULT PASS|FAIL checks=N failures=N input_failures=N save_failures=N`.
The first line is the payload marker `p65: DG-PS4-INPUT-SAVE-SMOKE-v1 (task p65)`,
which the build script also asserts is embedded in the ELF.

## 3. Phase 1 — DS4 mapping self-test (34 checks, deterministic)

Runs entirely through the real repository pipeline
`Ps4PadSample → ps4_pad_sample_to_gamepad() → GamepadMapper/InputManager` and
makes no SCE calls.

| DS4 physical | OpenOrbis mask `[OPENORBIS]` | Neutral mapping `[REPO]` | `GameControls` `[VDF]` | `SearchControls` `[VDF]` |
|---|---:|---|---|---|
| Cross | `ORBIS_PAD_BUTTON_CROSS` `0x4000` | `ButtonA` | `Interact` → logical **Confirm** | `Search_Interact` → logical **Confirm** |
| Circle | `ORBIS_PAD_BUTTON_CIRCLE` `0x2000` | `ButtonB` | `Back` → **Cancel** | `Search_Back` → **Cancel** |
| D-pad Up | `0x0010` | `DpadNorth` | `Up` | `Search_Up` |
| D-pad Down | `0x0040` | `DpadSouth` | `Down` | `Search_Down` |
| D-pad Left | `0x0080` | `DpadWest` | `Left` | `Search_Left` |
| D-pad Right | `0x0020` | `DpadEast` | `Right` | `Search_Right` |
| Options | `0x0008` | `ButtonEscape` | `Menu` | `Search_Menu` |
| L1 | `0x0400` | `LeftBumper` | `TabLeft` | `Search_TabLeft` |
| R1 | `0x0800` | `RightBumper` | `TabRight` | `Search_TabRight` |
| Left stick | raw bytes `0..255` | `Stick` (+y up) + digital D-pad gate (GameControls) | `Up/Down/Left/Right`; analog `MoveStick` in SearchControls | `Move` → analog `MoveStick` |
| Right stick | raw bytes `0..255` | `Stick` (+y up) | analog `CameraStick` | analog `CameraStick` (`Search_Camera`) |
| Square / Triangle | `0x8000` / `0x1000` | `ButtonX` / `ButtonY` | unbound | unbound |
| L3 / R3 | `0x0002` / `0x0004` | `LeftStickClick` / `RightStickClick` | unbound | unbound |
| L2 / R2 | bits `0x0100`/`0x0200`; triggers raw bytes | dropped from VDF buttons; analog `left_trigger`/`right_trigger` = raw/255 | unbound | unbound |
| Touchpad | `0x100000` | not in `GamepadState` | unbound | unbound |

Conversion and policy `[REPO]`:

* Sticks: `x = clamp((raw-128)/127, -1, 1)`, `y = clamp((128-raw)/127, -1, 1)`
  (PS4 raw Y grows downward, neutral `GamepadState` +y is up); triggers
  `raw/255`; `connected == 0` produces a neutral non-connected `GamepadState`.
* Deadzone: inner `0.20`, outer `0.95` radial rescale, then `0.50` per-axis
  gate for the left-stick digital D-pad in `GameControls`.
* Auto-repeat: delay 12 frames, interval 4 frames → `held_frames` 13, 17, 21…
  (verified in `menu_auto_repeat_schedule`).
* Action-set switch suppresses edges on the next update while the frame index
  is non-zero and resets `held_frames` to 1 (verified in
  `action_set_switch_suppresses_edges_while_held`).
* Layout is data-driven: `custom_layout_override_is_data_driven` proves a
  caller-supplied `Ps4PadLayout` replaces the masks without code edits.

The 34 checks cover: OpenOrbis mask equality (16 masks), 9 mapped DS4 buttons,
unbound controls, stick/trigger conversion, disconnected sample, 9 button
mappings × both action sets (18 checks), unbound controls ignored in both sets,
left stick in both sets, right stick camera in both sets, action-set switch,
auto-repeat schedule, disconnect release, custom layout override, and analog
trigger preservation.

## 4. Phase 2 — live OpenOrbis `scePad`/`sceUserService` probe

`run_live_input_probe()` drives the real `dg::input::Ps4RuntimeInput`:

1. `input.start()` → `sceUserServiceInitialize` +
   `sceUserServiceGetInitialUser` (fallback foreground), `scePadInit`, then
   `Ps4PadBackend::open` → `scePadOpen(user_id, ORBIS_PAD_PORT_TYPE_STANDARD, 0, nullptr)`.
2. Each poll: `scePadReadState` (or `scePadRead` if configured),
   `scePadGetControllerInformation`, conversion + `InputManager` update; logs
   `GameControls:<Action>+/-` transitions, `input: live stats ...` (polls,
   fresh frames, transitions, `user_ready`, `user_id`, `user_method`, backend
   `polls/read_ok/read_failures/open_attempts/open_failures`, integration
   `fresh/idle` frames).
3. A `connected == 0` sample closes the pad handle and schedules a retry after
   60 polls; the next successful `scePadOpen` is a reconnect. A failed
   `sceUserServiceInitialize`/`GetInitialUser` or `scePadOpen` at start is
   retried through `poll()` on the same schedule.
4. No fresh sample within the window reports
   `input: PENDING no fresh scePad sample within N polls ...` and still runs
   the persistence phase; with `--require-live` it records a failed
   `live_pad_fresh_sample` check (exit 2).
5. `input.stop()` applies an idle frame, closes the pad handle, and terminates
   the user service only if this resolver initialized it; the check
   `live_stop_releases_actions` asserts no pad connection and no held actions.

Host verification `[HOST-TEST]` compiles the real `ps4_input.cpp`,
`ps4_user_service_sce.cpp`, `ps4_runtime_input_sce.cpp` against
`tests/input/fake_orbis` and the fake SCE sources:

| Test | Scenario |
|---|---|
| `LiveProbeObservesTransitionsDisconnectAndReconnect` | 70 polls: Cross frames 1–3, Cross+Circle frame 3, neutral frame 4, disconnect frame 5 (handle closed, retry), reconnect+Cross frame 65. Fresh frames = 10 (frames 0–4 + 65–69), transitions = `GameControls:Confirm+`, `GameControls:Cancel+`, `GameControls:Confirm-`, `GameControls:Cancel-`, `GameControls:Confirm+`; `scePadOpen` ×2, `scePadClose` ×2, user id 3, port type 0, index 0, null param; `stop()` closes handle and terminates user service. |
| `LiveProbePendingWithoutPadReportsButPasses` | `scePadOpen` fails (`rc=-1`) → `result=pending`, 0 fresh frames, `live_stop_releases_actions` OK, user service terminated, exit pass. |
| `LiveProbePendingFailsWhenRequireFreshIsSet` | Same with `require_fresh=true` → 1 input failure, `result=pending`. |
| `LiveProbeRetriesOpenAfterStartFailure` | `scePadOpen` fails at start (open_failures=1), retry succeeds at poll frame 59; fresh frames 59–63, transition `GameControls:Confirm+`. |

### Console run (`[HARDWARE-PENDING]`)

No PS4 hardware was available. Intended invocation once deployed (e.g. via
GoldHEN/fake-PKG installer or `make_fself`/`send` tooling):

```text
# default: platform-resolved root, 10 s live probe, PENDING tolerated
dg_ps4_input_save_smoke

# explicit root + strict controller requirement
dg_ps4_input_save_smoke --save-root /data/DrunkenGoddessReflux --input-seconds 10 --require-live
```

Expected on console with a DS4 and writable `/data`: 34 mapping checks OK,
`live_pad_fresh_sample` + `live_sce_pad_read_path` + `live_stop_releases_actions`
OK with `user_ready=1 user_id=<n> user_method=InitialUser|ForegroundUser`,
28 save checks OK, `RESULT PASS checks=62 failures=0`. Without a DS4 the live
phase reports `result=pending` and the persistence phase must still pass.
Whether `/data/DrunkenGoddessReflux` is writable by a homebrew fake-PKG
process on retail/GoldHEN firmware is unverified `[HARDWARE-PENDING]`; use
`--save-root` to point at a writable location if needed.

## 5. Phase 3 — save-root persistence smoke (27 checks + artifact digests)

The core calls the real `dg::persistence::PersistenceService` over real files:

* Layout under a root (r04/r28 DGRS): `<root>/save/profile.sav`,
  `challenge.sav`, `system.sav`, `<root>/save/slots/slot_<0..15>.sav`,
  `<root>/config/settings.sav`, `achievements.sav`, with siblings `.bak`,
  `.corrupt`, `.bak.corrupt`, `.tmp`, `.lock`. Envelope magic `DGRS`, schema
  versions: profile v2, challenge/system/achievements/slot v1, settings v2.
* **Root resolution / p27 alignment.** Default base root is
  `resolve_persistence_paths({app_name="DrunkenGoddessReflux"})`, printing
  `platform_resolved_root` and the production `profile/settings/slot0` paths.
  On `main` at this branch point `platformDefaultSaveRoot` still returns
  `/data/<app>/save`, so the printed production profile is
  `/data/DrunkenGoddessReflux/save/save/profile.sav`; agent-49 (p27) has
  implemented the canonical root `/data/DrunkenGoddessReflux`
  (`platformDefaultSaveRoot=/data/<app>`, `kPs4DgrsSaveRoot` matching) on
  branch `agent-49/p27`. Once that merges, the same default resolves to
  `/data/DrunkenGoddessReflux` with no `save/save`; on console pass
  `--save-root /data/DrunkenGoddessReflux` to force it now.
* **Safety.** Destructive checks never touch real saves: everything runs under
  `<base>/p65-smoke` (and `<base>/p65-smoke/newer` for newer-schema fixtures).
  `""`, `/`, `//` and `C:/`-style roots are rejected
  (`base_save_root_available` fails; exit 3). `clean_smoke_root()` removes only
  the known store/slot files and the six sibling suffixes; unrelated files and
  directories survive (tested).
* **27 checks** (all observed OK on host, 28 including
  `base_save_root_available`): `ensure_directories`,
  `initial_profile_defaults_missing` (`DefaultsFileMissing`),
  `initial_snapshot_empty`, `bootstrap_first_launch` (settings language `en`),
  five typed round-trips (`profile_roundtrip` coins=1234 schema v2,
  `challenge_roundtrip` battle_round=3, `system_roundtrip` language=ja
  boot_flow_played=1, `settings_roundtrip` master=73 text_speed=Fast,
  `achievements_roundtrip` 2 records + 1 stat),
  `profile_atomic_save_and_backup_rotation` (`.bak` equals previous primary
  bytes, no `.tmp`/`.lock`),
  `profile_corrupt_primary_recovers_backup` (`RecoveredFromBackup` coins=1234,
  `.corrupt` kept, primary rewritten),
  `profile_double_corruption_quarantined` (`DefaultsAfterCorruption`, both
  `.corrupt`/`.bak.corrupt` kept, primary/`.bak` removed),
  `profile_resave_after_quarantine` (coins=3456),
  `language_sync_set_and_validate` (`set_language("fr")` mirrored to
  system+settings; `set_language("zz")` rejected),
  `newer_root_directories`, `newer_system_schema_preserved`
  (`encode_dgrs` schemaVersion 77 → `UnsupportedNewerVersion`, save/update
  refused, bytes untouched), `newer_slot_schema_preserved` (slot 7 schemaVersion
  42 → `UnsupportedVersion`, update/save refused, bytes untouched),
  `slots_initial_empty_16`, `slot0_create_and_duplicate_guard` (coins=555,
  duplicate → `AlreadyExists`), `slot0_save_update_list` (`.bak` rotation,
  `update_slot` coins=667, `list_slots` Valid summary),
  `slot0_corrupt_primary_recovers_backup` (coins=666),
  `slot0_double_corruption_quarantined`, `slot0_recreate_after_quarantine`
  (coins=888), `slot15_create_delete_and_range_check` (second delete
  `NotFound`, slot 16 `ValidationFailed`), `load_all_snapshot_consistent`
  (profile coins=3456, system/settings `fr`, slot 0 Valid coins=888, 14 slots
  Empty), `no_temp_or_lock_files_left` (stray=0), and
  `smoke_artifacts_listed_with_sha256` (9 artifacts, all `DGRS` magic + 64-hex
  SHA-256).
* **Artifacts** (deterministic host run; identical across repeated runs and
  re-verified by `PersistenceSmokePassesAndListsArtifacts` `[HOST-TEST]`):

| Relative path | Bytes | SHA-256 |
|---|---:|---|
| `save/profile.sav` | 1646 | `c02320185186c0fe294fc5b93ab7f21221a9a68e7d9270da8d08492f29fe4360` |
| `save/challenge.sav` | 216 | `a99d56c19be1df365a01b6307e9ecf746f72710607992861e5c2d50ba1a43219` |
| `save/system.sav` | 172 | `736e2929041a58f5ac2460636790c13d671895d70f136bb80ad36bf0821d2e7b` |
| `save/system.sav.bak` | 172 | `42abffa3d2cce43ee36ef5a97ea99d06f095828adca18ea8b79bceb21d19d2ab` |
| `config/settings.sav` | 1138 | `3c37eddeb925922330d69df5cc947c1524a013c87506389688fbec068e8fc04a` |
| `config/achievements.sav` | 397 | `59d6d1c9a8dacb347cdcdc3d29737c1bc855aa01fcd062b6c6f08876f6aabed1` |
| `save/slots/slot_0.sav` | 1816 | `5a94a85a75877a72d005c8c05326ee093636ad76a0456e6bdf6d3b24bf4a5b20` |
| `newer/save/system.sav` | 179 | `c0d6f996db8d46f1319ee5b35e823d2156de574f56dc2ec38e21aa953ffd4eba` |
| `newer/save/slots/slot_7.sav` | 86 | `3f44b62e739d4bd35b8ff1d23df96e117d2c2265735bbd90d6ad7efcd787b294` |

**Codec caveat (honest scope):** the current `dg_save`/`dg_persistence` stack
on `main` is the clean-room DGRS envelope, **not** the original UE GVAS /
`MySaveModule` format being recovered by `p12`/`p73`. This smoke validates the
production `PersistenceService` API, atomic-I/O/backup/quarantine/newer-schema
behavior and the on-disk layout that p27 wires. When p12/p73 land the real
codec, keep the `PersistenceService` contract and update the two `newer`
fixtures (`encode_dgrs` schemaVersion 77/42) and the `DGRS` magic assertion if
the envelope changes; all other checks are codec-agnostic through the typed
API.

`save_io.cpp`: on `main` at this branch point the POSIX path calls libkernel
POSIX exports (`open/read/write/close/fsync/rename/mkdir/stat/fstat`, all
present in `dg_ps4_input_save_smoke.imports.txt` via `libkernel.so`); p27's
branch adds an explicit `DG_SAVE_ORBIS` branch over `sceKernel*`
(`sceKernelGetProcessTime`, `sceKernelMkdir`, `sceKernelNanosleep`,
`sceKernelStat`, also visible in the import list). Both link; rebuilding after
p27 merges exercises the explicit Orbis branch.

## 6. Build, CI and artifact evidence `[LOCAL-BUILD]`

`scripts/ps4/ci/build-ps4-input-save-smoke.sh`:
CMake (`cmake/toolchains/ps4.cmake`, `DG_BUILD_TESTS=OFF`,
`DG_RENDER_PS4_GNM=OFF`, OpenOrbis `PS4_TOOLCHAIN`, LLVM clang/clang++/ld.lld)
→ target `dg_ps4_input_save_smoke` → ELF checks (magic, ELF64, x86-64, DYN,
`main`, `libkernel.so`, `libScePad.so`, `libSceUserService.so`, nine
`scePad*`/`sceUserService*` undefined imports, embedded marker
`DG-PS4-INPUT-SAVE-SMOKE-v1`) → `create-fself --paid 0x3800000000000011`
(ELF magic + fSELF magic `4f153d1d`, `readoelf` header: `SCE Executable
(ASLR) - 0xFE10`, `EM_X86_64`) → stage `eboot.bin` + `right.sprx` +
`libc.prx` + `libSceFios2.prx` + `icon0.png` → `scripts/ps4/build_pkg.py`
(`DGOD00005`, content ID `IV0000-DGOD00005_00-DRUNKENGODDESS00`, expects 28
`[OK]`/no `[FAIL]`, PKG magic `7f434e54`) → `build-info.txt` +
`SHA256SUMS.txt`.

Local build command (Git Bash on Windows):

```bash
export OPENORBIS_ROOT=/c/Users/RDP/AppData/Local/Temp/opencode/openorbis
export PS4_OUT_DIR=/c/Users/RDP/AppData/Local/Temp/opencode/p65-artifacts
export PS4_BUILD_ROOT=/c/Users/RDP/AppData/Local/Temp/opencode/p65-ps4build
export PATH="/c/Program Files/LLVM/bin:/c/mingw64/bin:$PATH"
bash scripts/ps4/ci/build-ps4-input-save-smoke.sh
```

Observed results (compiler `clang version 20.1.8`, `LLD 20.1.8`, CMake
3.31.6, Ninja, OpenOrbis v0.5.4, 0 compiler warnings):

| Artifact | Bytes | SHA-256 |
|---|---:|---|
| `dg_ps4_input_save_smoke.elf` | 1,692,736 | `4cf58a499bdd37f7e97eec4119a59d8f4a458a73f22416940644798c4be76e80` |
| `dg_ps4_input_save_smoke.oelf` | 1,750,064 | `3b8440b5e462a14c1d8552ffd65de504ddf3f511cec3a778b8c8a6326d677277` |
| `dg_ps4_input_save_smoke.eboot.bin` | 1,258,592 | `bd61b4503b6a1afe2578629688eb5ce07456cdf6e7e4fbd32ce014fc50eb5a4b` |
| `IV0000-DGOD00005_00-DRUNKENGODDESS00.pkg` (fake PKG) | 6,619,136 | `1e196b14c11900846cc901c1c92ddc027a43d52a770e1be65fba82449b3a85b3` (this build) |

`dg_ps4_input_save_smoke.elf/.oelf/.eboot.bin` produced byte-identical
SHA-256s across three clean rebuilds; the fake PKG hash differs between
builds because `pkg_build` generates a fresh random key/signature (the PKG is
unsigned test-only, validated by `pkg_validate` 28/28 each time).

`dg_ps4_input_save_smoke.imports.txt` (`elf_bytes=1692736`): `DT_NEEDED`
`[libkernel.so]`, `[libScePad.so]`, `[libSceUserService.so]`; undefined
imports include `scePadInit`, `scePadOpen`, `scePadReadState`, `scePadRead`,
`scePadClose`, `scePadGetControllerInformation`, `sceUserServiceInitialize`,
`sceUserServiceGetInitialUser`, `sceUserServiceGetForegroundUser`,
`sceUserServiceTerminate`, plus libkernel file/timer symbols.

CI: `.github/workflows/build-ps4.yml` job `ps4-input-save` installs/verifies
OpenOrbis v0.5.4, clang-18/lld-18/binutils/ninja and the PkgTool.Core
libssl1.1 compat package, runs the script with
`PS4_COMPAT_LIBDIR=${LIBSSL11_ROOT}/usr/lib/x86_64-linux-gnu`, uploads
`ps4-input-save-<run_id>-<run_attempt>`, and publishes `build-info.txt`,
`SHA256SUMS.txt` and the PKG log tail. `scripts/ps4/ci/validate-workflow.py`
passes with 0 errors (61 steps, 4 pinned actions) and now requires the
`ps4-input-save` job, script, artifact prefix and builder needles. The Linux
CI run has not been executed from this Windows host; it is the standard
ubuntu-latest flow shared with the other PS4 jobs.

## 7. Verification summary

| Command | Result |
|---|---|
| `cmake --build <temp>/p65-host --target dg_ps4_smoke_tests` + run | `tests=11 failed=0 checks=339 assertion_failures=0` |
| `python tools/ci/host_test_inventory.py --build-dir <temp>/p65-host --cxx-standard 20` | `OK 23 modules, 132 required, 142 registered, C++20` |
| Ad-hoc host CLI run `p65-smoke-host.exe --save-root <tmp> --input-seconds 0` (rerun ×2) | `RESULT PASS checks=62 failures=0 input_failures=0 save_failures=0`; 9 artifact digests identical across runs |
| `python tools/input/run_tests.py` | `tests=72 failed=0 checks=2698 assertion_failures=0`, `RESULT == PASS` |
| `python tools/input/ps4_mapping.py --check` | `OK ps4 mapping up to date ... sha256=bf5fc7b2…` |
| `python scripts/ps4/ci/validate-workflow.py` | `0 error(s)`, `validate-workflow: OK` |
| `bash scripts/ps4/ci/build-ps4-input-save-smoke.sh` (Git Bash) | exit 0; 28/28 `pkg_validate` `[OK]`; hashes above |
| `python -m unittest tools.ci.test_audit_repo` | 18/19 pass; only `test_cli_working_tree_clean` fails while the working tree is dirty (expected before commit; re-run after delivery) |

## 8. Console-PENDING checklist and handoff

- `[HARDWARE-PENDING]` Install the fake PKG on a PS4 (GoldHEN/BD-J or
  app-installer flow) and launch `DGOD00005`; confirm the process starts and
  stdout/stderr is captured (e.g. via `nc`/klog or GoldHEN payload log). The
  fake PKG has not been installed on a console.
- `[HARDWARE-PENDING]` Confirm `sceUserServiceInitialize` +
  `sceUserServiceGetInitialUser`/`GetForegroundUser` return a usable user id
  and `scePadOpen(user_id, 0, 0, nullptr)` returns a valid handle with a DS4
  attached; observe `live_pad_fresh_sample` and `live_sce_pad_read_path` OK.
- `[HARDWARE-PENDING]` Confirm real DS4 transitions are logged by pressing
  Cross/Circle/Options/D-pad/L1/R1/left stick/right stick, then disconnect and
  reconnect the pad (expect the disconnect/reconnect retry path and stats
  counters to advance). `--require-live` should pass only with a pad.
- `[HARDWARE-PENDING]` Confirm `/data/DrunkenGoddessReflux` is writable and the
  `p65: save: smoke_root=...` tree persists across a cold reboot with the same
  artifact digests (or pass `--save-root <writable>` if `/data` is restricted).
- Non-blocking follow-ups: align with `p27` after `agent-49/p27` merges
  (platform root `/data/DrunkenGoddessReflux`, explicit `DG_SAVE_ORBIS`
  `sceKernel*` branch); adopt `p11`/`p46` recovered DS4 mapping changes when
  they land (re-run the 34-check self-test); swap the two newer-schema fixtures
  and magic assertion if `p12`/`p73` replace the DGRS codec with the recovered
  original save format.
