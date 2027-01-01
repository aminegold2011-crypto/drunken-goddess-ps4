# PS4 hardware bring-up, testing and telemetry runbook

Status: **c12 workflow baseline, hardened by `q06` and `s15`; wave-5 marker/telemetry
reconciliation (`p29`) applied; offline-verified only (no physical PS4 executed any step yet).**
All scripts/selftests pass on the host, including the standalone `dg_ps4_probe` payload,
offline runner and tests; every console action below is marked **PENDING** until run on a real
test kit. This runbook targets the real wave-5 PS4 ELF (original UE 5.8 logic/assets + recovered
game logic, OpenOrbis/OpenGNM) and the 12 hardware gates in
[`release_signoff.md`](release_signoff.md).

Companion files:

* [`scripts/ps4/device/README.md`](../../scripts/ps4/device/README.md) - helper CLI reference and exit codes.
* [`docs/ps4/device_run_checklist.md`](device_run_checklist.md) - filled copy of the pre-flight/run checklist.
* [`docs/ps4/release_signoff.md`](release_signoff.md) - release sign-off table and gates.
* [`docs/ps4/packaging.md`](packaging.md), [`docs/ps4/runtime_constraints.md`](runtime_constraints.md),
  [`docs/architecture/telemetry.md`](../architecture/telemetry.md) - packaging, budgets and telemetry schema.

Evidence labels used below:

* **PUBLIC** - documented by public project sources (links in [Public references](#public-references)).
* **CONFIRM** - environment-specific; must be confirmed on the user's console before a hardware run.
* **HYPOTHESIS** - reasonable assumption not yet verified.
* **OFFLINE-VERIFIED** (`MOCK-VERIFIED`) - helper/workflow behaviour tested locally against loopback
  mock servers and synthetic logs (`scripts/ps4/device/selftest.py`), not against real hardware.
* **PENDING** - requires the physical PS4 test kit and/or a not-yet-wired runtime harness.

## 1. Prerequisites and console facts to confirm

Answer these before scheduling the first hardware session. Do not guess defaults, and do not
update or downgrade the console firmware to match a workflow.

| # | Item | Why it matters | How to confirm / question for the user |
| --- | --- | --- | --- |
| 1 | Console model (`CUH-xxxx`) and region | Hardware differences, UART access, capture setup | Ask user / console sticker |
| 2 | Exact system firmware version (e.g. `9.00`, `11.00`, `12.02`) | Determines exploit chain and GoldHEN build; never assume | Settings > System > System Information (record exactly) |
| 3 | Exploit entry point and state | WebKit browser host vs PPPwn (network/USB) vs other; how HEN is re-applied after reboot | Ask user; confirm GoldHEN menu/icon after boot |
| 4 | GoldHEN build and version | Ports, PayLoader ELF support, menu names, config differ by build | Ask user for exact release/filename; GoldHEN menu/about |
| 5 | GoldHEN built-in FTP status, port, auth policy | Default port 2121, anonymous commonly accepted; custom builds differ | `ps4_probe.py`; try `ps4_ftp.py ls --anonymous` (or user's auth) |
| 6 | PayLoader/BinLoader enabled and protocol mode | Port 9090; raw TCP, some 4-byte length framing, 2.4b18.x has HTTP `POST /status` + `POST /` | Probe 9090; `ps4_payload.py --status --mode http`; confirm before sending payloads |
| 7 | Klog server enabled | GoldHEN Klog on TCP 3232, plain text stream; menu names vary | Enable in GoldHEN menu; probe 3232; capture short sample |
| 8 | ps4debug availability | Separate payload (TCP 744), not part of GoldHEN; firmware support differs | Ask which `.bin`/version is approved; load via loader; `ps4debug_probe.py` |
| 9 | Console LAN IP, subnet, link type | Needed for every helper; AP isolation can block PC-to-console traffic | Settings > Network; test with `ps4_probe.py` |
| 10 | Console Internet access and payload hosting | Browser-exploit consoles may need self-hosted HTTP page or offline cache | Ask how GoldHEN is normally loaded |
| 11 | Writable filesystem paths and free space | `/data/pkg/<pkg>` install route and `/data/` staging must be writable via FTP | `ps4_ftp.py mkdir`/`put` small probe file; confirm free space; `/data` is case-sensitive |
| 12 | Launch format for our build | Fake PKG install (`/data/pkg` / USB Package Installer), direct ELF via PayLoader, or separate payload | Cross-check [packaging.md](packaging.md) and GoldHEN build; confirm on console |
| 13 | Operator workstation and Python | Helpers need Python 3.9+ (stdlib only; tested on 3.12.10) | `python --version` on the LAN workstation |
| 14 | Display and capture route | PS4 Share screenshots/video, Remote Play, or HDMI capture card | Ask user what is connected; confirm Share capture is not disabled |
| 15 | Capture storage path and layout | Public layout `/user/av_contents/{photo,video}/<app>/<TITLE ID>/...` | `ps4_ftp.py ls <ip> /user/av_contents --anonymous` |
| 16 | UART/serial adapter availability | PS4 UART needs board access/modification; GoldHEN "UART Enabler" exists | Ask explicitly; assume unavailable unless confirmed |
| 17 | Update-block / no-update policy | Firmware updates can remove the exploit path | Confirm GoldHEN FW Update Block; user must agree no updates |
| 18 | Recovery expectations | Hard power cycle/safe mode/re-jailbreak may be needed after a crash | Confirm reboot/recovery is allowed and how to re-apply exploit |
| 19 | Evidence sharing/privacy rules | Logs/captures may contain IPs, MACs, serials, account names | Agree text summaries + hashes in git vs external raw evidence |
| 20 | Runtime `<logDir>/telemetry.log` console path | Telemetry is appended to `<paths.logDir>/telemetry.log`; default on PS4 is under `/temp0/...` (**CONFIRM** exact path) | Run once and `ps4_ftp.py ls` probable paths, or rely on Klog echo fallback |
| 21 | Save directory writability | Runtime persistence resolves `/data/DrunkenGoddessReflux/save` (appName `DrunkenGoddessReflux`); legacy read-only source `/data/drunken-goddess-reflux`; separate `dg::save` DGRS helper root `/data/DGR-PS4`; inherited `save/save` composition (`.../save/save/...`) is unresolved (p27/p28) | `ps4_ftp.py mkdir`/`ls` after first run; confirm which root the runtime writes and whether `save/save` is settled; `sceSaveData` availability |
| 22 | Package Installer debug setting | GoldHEN Debug Settings > Package Installer (`/data/pkg` internal install) vs XMB USB install | Confirm exact menu path on console; never enter Debug Settings > System > IDU Mode |

## 2. Public knowledge, formats and readiness

### 2.1 GoldHEN, loaders and logs (PUBLIC / CONFIRM)

* GoldHEN README features: FTP **2121**, BinLoader/PayLoader **9090**, Klog **3232**, Debug
  Settings, plugins, internal PKG installation (`/data/pkg`), "Never Disable Screenshot", "UART
  Enabler". Config path `/data/GoldHEN/config.ini`; plugins under `/data/GoldHEN/plugins`.
* GoldHEN release line: public `v2.4b18` (2024-10-28); community index lists `v2.4b18.8` with
  ELF support in PayLoader Server (ex-BinLoader) and improved FTP. Exact build/firmware coverage
  is **CONFIRM**.
* PayLoader/BinLoader 2.4b18.x web UI: `POST http://<host>:9090/status` returns JSON with a
  `status` field; payloads sent with `POST http://<host>:9090` raw bytes. Many senders use raw TCP
  to 9090; older tools expect a 4-byte big-endian length prefix (`ps4_payload.py --framing
  raw|be32|le32`, `--mode tcp|http`). GoldHEN warns bad payloads can crash the console; send only
  when armed and never double-send.
* Alternative public `ftp.bin` payload starts FTP on TCP 1337, separate from GoldHEN 2121.
* ps4debug (`GoldHEN/ps4debug`, latest README v1.1.19) is a separate payload: TCP **744**, UDP
  broadcast 1010; 12-byte little-endian header `{magic=0xFFAABBCC, cmd, datalen}`;
  `CMD_VERSION=0xBD000001` replies `uint32 length` + version string; `CMD_CONSOLE_NOTIFY=0xBDDD0004`
  sends `{messageType, textLength}` + UTF-8 text and returns `0x80000000` on success.
  `ps4debug_probe.py` implements only version query + benign notification (no memory/reboot).
* GoldHEN Klog on TCP 3232 is a raw plain-text kernel log stream; start capture before launching
  the app. Serial/UART requires board access and is **CONFIRM**; default to Klog + ps4debug.

### 2.2 Build artifacts and fake PKG metadata (OFFLINE-VERIFIED in repo)

The Linux CI job `ps4-runtime` (`.github/workflows/build-ps4.yml` ->
`scripts/ps4/ci/build-ps4-runtime.sh`) builds the `drunken_goddess` PS4 runtime ELF with OpenOrbis
v0.5.4, LLVM clang/lld, and packages a fake PKG. Artifact name:
`ps4-runtime-<run_id>-<run_attempt>`. The s12 `ps4-runtime` script pins
`-DDG_RENDER_PS4_GNM=OFF` and still links the software-shell runtime; the wave-5 real
GNM/game-flow runtime replaces it (p28), while the `ps4-gnm` job
(`scripts/ps4/ci/build-ps4-gnm.sh`) builds the GNM smoke drivers `dg_ps4_firstlight`,
`dg_ps4_ui2d` and `dg_ps4_video_smoke`.

| Artifact / field | Value |
| --- | --- |
| Launchable ELF | `drunken_goddess.elf` (PS4 ELF, magic `7f 45 4c 46`) |
| Intermediate | `drunken_goddess.oelf`, `drunken_goddess.eboot.bin` (fSELF magic `4f 15 3d 1d`) |
| Fake PKG | `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` (magic `7f 43 4e 54` = `\x7fCNT`) |
| `TITLE_ID` | `DGOD00001` |
| `CONTENT_ID` | `IV0000-DGOD00001_00-DRUNKENGODDESS00` |
| `TITLE` / `VERSION` | `Drunken Goddess Reflux` / `1.00` |
| Metadata files | `build-info.txt`, `SHA256SUMS.txt`, `drunken_goddess.pkg-build.txt`, `*-header.txt`, `create-fself.log`, `icon.log` |

The fake PKG is unsigned homebrew built with LibOrbisPkg's public fake keyset; installation
requires a homebrew enabler (GoldHEN). Golden GNm first-light driver `dg_ps4_firstlight.elf`
(`src/render/ps4/ps4_firstlight_main.cpp`) is built separately and needs PSBC shader binaries
(`clear.frag.sb`, `dg_2d.vert.sb`, `dg_2d.frag.sb` under `/app0/assets/shaders/`). PSBC `.sb`
generation is **PENDING** (no `opengnm-psbc` build yet). The `drunken_goddess` PS4 ELF entry is
`src/ps4_app/ps4_entry.cpp` (`RuntimeFacade` + `Ps4RuntimePorts`), not host `src/main.cpp`; the
current s12 port code still selects the Software 1280x720 shell and loads no game flow, and the
wave-5 real GNM runtime flow is **PENDING (p28)**. Task `p29` wired the device-marker/telemetry
harness into that same entry (`src/ps4_app/device_markers.{h,cpp}`): canonical `audio:`, `pad:`,
`video:`, `saves:` and `cleanup:` log lines, `--console-commands-check` (gate 9), `--simulate-fatal`
(gate 8), measured executable `MEMORY` snapshots and `--max-frames N`; on-console execution
remains **PENDING**.

### 2.3 Telemetry grammar and budgets (PUBLIC / repo contract)

Every record is one `\n`-terminated line:

```text
<YYYY-MM-DDTHH:MM:SSZ> [<LEVEL>] <category>: <message>
```

Structured payloads are space-separated `key=value` fields (no spaces in values).

| Record | Example / fields | Validation in `telemetry_check.py` |
| --- | --- | --- |
| Startup milestone | `MILESTONE name=platform_ready seq=2 t_ms=42 delta_ms=42 frames=0 mem_total_bytes=56623104 over_budget=0` | required milestones in order, monotonic `seq`/`t_ms`, `delta_ms == t_ms - prev_t_ms`, no `over_budget=1`/WARN, hard caps below |
| Frame timing | `FRAME_STATS frames=120 ... p95_ms=16.667 p99_ms=16.667 max_ms=22.000 fps=59.96 over_budget=1 budget_ms=16.667` | `max_over_budget` reported; `over_budget > 0` fails only with `--strict-frames` |
| Memory | `MEMORY_TOTAL current_bytes=... peak_bytes=...` and `MEMORY category=<name> current_bytes=... peak_bytes=...` | total peak vs cap (default 2496 MiB video-active hard cap), per-category caps |
| Fatal | `2026-12-29T12:00:00Z [FATAL] crash: FATAL message=<text>` | any `[FATAL]` or `FATAL message=` fails `telemetry_fatal` and `boot` |

Startup milestone hard caps (from `docs/architecture/telemetry.md` section 2, planning budgets
to be validated on hardware):

| Milestone | Field | Target ms | Hard cap ms |
| --- | --- | ---: | ---: |
| `process_start` | `delta_ms` | 0 | 0 (never over budget) |
| `platform_ready` | `delta_ms` | 150 | 400 |
| `package_ready` | `delta_ms` | 100 | 250 |
| `title_ready` | `delta_ms` | 800 | 1500 |
| `interactive_ready` | `delta_ms` | 300 | 700 |
| `startup_complete` | `t_ms` (total) | 1500 | 3000 |

Memory hard caps checked per category (MiB; from `docs/ps4/runtime_constraints.md` section 3):
`executable` 160, `runtime` 96, `gpu_driver` 256, `render_targets` 64, `textures` 1024,
`geometry` 256, `audio` 64, `video` 128, `gameplay` 256, `streaming` 128, `file_cache` 64;
`MEMORY_TOTAL` default cap 2496 MiB (`--memory-cap-mib` override).

Runtime CLI flags (`docs/architecture/telemetry.md` section 5): telemetry is on by default,
appends to `<logDir>/telemetry.log`, echoes telemetry records to stderr/Klog and installs the
fatal handler; `--telemetry-file PATH`, `--no-telemetry` (conflicts with `--telemetry-file`),
`--log-file PATH`, `--version`, `--help`, `--self-test`, `--console-commands-check` (runs the six
console-command checks before logger/telemetry init and prints/appends the canonical
`console_commands:` marker; exit 0/1), `--simulate-fatal` (calls the installed fatal handler with
`simulated fatal: --simulate-fatal`; use a dedicated `--telemetry-file` so the FATAL record never
contaminates the normal session log) and `--max-frames N` (bounds the PS4 frame loop; 0/unset =
run until system termination; conflicts with `--console-commands-check`). The host core CLI
binary (`src/main.cpp`) runs the recovered host runtime session (`dg::app::run_runtime_session`),
emits three host-path milestones (`process_start`, `platform_ready`, `startup_complete`) and
supports the device harness flags for offline verification only; the PS4
ELF (`src/ps4_app/ps4_entry.cpp` via `RuntimeFacade`/`RuntimePorts`) emits all six built-in
milestones on normal startup (`process_start`, `platform_ready`, `package_ready`, `title_ready`,
`interactive_ready`, `startup_complete`), `FRAME_STATS` every 300 frames, and one `MEMORY_TOTAL`
+ per-category snapshot after startup and every 300 frames (`executable` set from the measured
`/app0/eboot.bin` size via `measure_file_bytes`; other categories stay zero until a subsystem
reports real allocations - no figures are invented). Host-only `dg_telemetry_demo --fatal --out
PATH` exercises `[FATAL] crash: FATAL message=simulated fatal: demo crash path`; it is not valid
PS4 console fatal evidence (`drunken_goddess --simulate-fatal` is the ELF path).

`telemetry_check.py` evaluates the **last launch session** in an append-only log (starting at the
last `MILESTONE name=process_start`), ignoring previous sessions; non-telemetry Klog lines are
ignored. `--full-startup` requires all six built-in milestones; default `skeleton` profile
requires `process_start`, `platform_ready`, `startup_complete`.

### 2.4 Subsystem implementation status (what exists vs PENDING)

| Area | Repo status (offline) | On-console status |
| --- | --- | --- |
| Boot/telemetry | PS4 ELF (`ps4_entry.cpp` + `RuntimeFacade`) emits all six milestones, `FRAME_STATS` every 300 frames, measured executable `MEMORY` snapshots at startup and every 300 frames, and `--simulate-fatal` fatal-handler injection; host `src/main.cpp` emits its 3 host-path milestones around the recovered runtime session; `dg_telemetry_demo` emits 6 + fatal demo; host CTests exist | **PENDING**: install PKG, run on console, capture Klog/telemetry.log (`--full-startup` for release) |
| GNM first-light | `dg_ps4_firstlight` host-built/linked (`reports/tasks/s06.md`); SPIR-V compile passes; PSBC `.sb` binaries not generated; exit 0/2/3; prints canonical `first-light: RESULT PASS` / `FAIL` | **PENDING**: build PSBC shaders, run `dg_ps4_firstlight` on console, capture frame |
| UI 2D render/text | `dg_ps4_ui2d` (PS4 GNM smoke driver, `src/ui/ps4/ps4_ui2d_main.cpp`) prints canonical `ui_2d: RESULT PASS` / `RESULT FAIL` / `ui_2d: ... failed`; host implementations/tests (`docs/architecture/ui_text.md`, d04/d05) | **PENDING**: run `dg_ps4_ui2d` (or runtime UI path) on console and capture `captures/ui_2d.png` |
| Audio (PS4 `sceAudioOut`) | `Ps4RuntimePorts::prepareTitle` opens/starts `Ps4AudioRuntime` 48 kHz stereo and emits the canonical `audio:` key line (or `audio: RESULT FAIL reason=...`) from real `isOpen()/isRunning()/deviceSpec()/telemetry()` state; `Ps4AudioOutBackend` host smoke (`reports/tasks/s11.md`); `dg_ps4_probe --mode device` also emits the canonical keys | **PENDING**: install PKG, capture the runtime `audio:` line, run the 48 kHz stereo tone checks (section 5.3) |
| Video (FFmpeg + `sceVideoOut`) | `dg_ps4_video_smoke` prints canonical `video:` markers (incl. `video: RESULT FAIL`); `Ps4RuntimePorts::stepFrame` emits `video: RESULT PASS` / `video: RESULT FAIL reason=...` from real `VideoService` playback/upload stats (manifest-probe logs use the `video_service` category so an idle runtime never triggers the `video:` gate); `dg_ps4_probe --mode device` emits `video: RESULT PASS`; host backend building blocks (`docs/ps4/video_backend.md`); real Orbis FFmpeg build + surface upload still needs console bring-up | **PENDING**: play a real movie on console, complete the `video_backend.md` section 7 checks, and capture `captures/video*` |
| DualShock 4 input | Host tests + OpenOrbis compile/link smoke (`docs/input_ps4_hookup.md`); `prepareTitle` creates/starts `make_ps4_runtime_input()`; `stepFrame` emits `pad: RESULT PASS` on the first real fresh hardware sample from `Ps4InputIntegration::stats()`, or `pad: RESULT FAIL reason=...` at shutdown when none arrived (and on input-unavailable at creation); `dg_ps4_probe --mode device` also emits the marker | **PENDING**: user-id/Pad module wiring on real hardware, runtime `pad:` marker capture, physical mapping/deadzone test (section 5.5) |
| Saves | Host save store/tests; runtime default root `/data/DrunkenGoddessReflux/save` (inherited `save/save` composition unresolved, p27/p28); legacy read-only `/data/drunken-goddess-reflux`; DGRS helper root `/data/DGR-PS4`; `enterInteractive()` runs `run_saves_self_check` (slot 0 save->load round-trip, second save rotates `.bak`, corrupt primary quarantined + backup recovery) in isolated scratch root `/temp0/DrunkenGoddessReflux/p29_saves_check` and emits `saves: RESULT PASS` / `saves: RESULT FAIL reason=...` | **PENDING**: settle root and verify the user `/data` save root round-trip/recovery on console |
| Console CLI commands | Host CTests for `--version`, `--help`, `--self-test`, `--telemetry-file`, `--no-telemetry`, `--log-file`; `drunken_goddess --console-commands-check [--log-file PATH]` (PS4 ELF and host) runs all six checks through real `parse_cli`, `run_self_tests()`, `AppTelemetry` and `Logger` probes before any service starts, prints/appends the canonical `console_commands: RESULT PASS/FAIL` line and exits 0/1 | **PENDING**: run on console, capture `logs/console_commands.log` |
| Standalone device probe (`dg_ps4_probe`) | Host offline mode + fakes + tests; PS4 device backends compiled when targeting Orbis; registered in cross-compile matrix (s15); `probe_run.py` offline/plan/parse/ingest/selftest; device mode emits canonical `audio:` keys, `pad:`, `video:`, `cleanup:` markers | **PENDING**: build ELF, deploy, run `--mode device`, capture Klog + screenshot |
| Capture/cleanup helpers | All helpers + dry-run + verify + workflow offline-tested (90/90 selftests); `dg_device_markers_tests` covers the marker formatters, console-command helper and scratch save self-check | **PENDING**: execute on console |

## 3. Pre-flight checklist (offline workstation + console services)

A fillable copy is in [`docs/ps4/device_run_checklist.md`](device_run_checklist.md). Complete
before touching the console:

| Check | Status |
| --- | --- |
| CONFIRM items 1-22 recorded in run notes (no secrets committed) | TODO |
| Console on trusted isolated LAN with workstation; `ps4_probe.py` sees expected ports; no AP isolation | TODO |
| Firmware version, exploit entry, GoldHEN version/build, PayLoader ELF support recorded | TODO |
| User agrees unsigned homebrew may crash; recovery/power-cycle procedure confirmed | TODO |
| Python 3.9+ on LAN workstation (`python --version`) | TODO |
| `python scripts/ps4/device/selftest.py` passes (90/90 expected; optional sanity check) | TODO |
| CI artifact downloaded and SHA-256 matches `SHA256SUMS.txt` / CI log | TODO |
| Evidence directory outside git (e.g. `C:\dgps4-cache\device-evidence\<run-id>\`) prepared | TODO |
| GoldHEN loaded at XMB; FTP 2121, PayLoader 9090, Klog 3232 reachable as planned | TODO |
| ps4debug loaded only if needed (744); capture path confirmed or Share/HDMI fallback ready | TODO |
| Update-block active; no firmware update/downgrade; never enter Debug Settings > System > IDU Mode | TODO |

## 4. Device workflow phases 0-8 (exact commands)

All examples run from the repository root. Use `python` (Windows) or `python3` (Linux/macOS).
Use documentation IP `192.0.2.10` in docs; substitute the real LAN IP only at runtime, never
commit it. PowerShell variables:

```powershell
$PS4 = "192.0.2.10"                 # CONFIRM real console LAN IP
$RunId = "run-" + (Get-Date -Format "yyyyMMdd-HHmmss")
$RunDir = "runs\$RunId"             # keep raw evidence outside git, e.g. C:\dgps4-cache\device-evidence\$RunId
```

`device_run.py` never opens a socket. Every helper accepts `--dry-run` (plus `--json`) to validate
arguments/local files and print the plan without contacting the console.

### Phase 0 - Plan, pre-flight probe and console facts

```powershell
# Deterministic bring-up plan (network-free; validates optional PKG/ELF headers and hashes)
python scripts\ps4\device\device_run.py plan $PS4 --run-id $RunId --json
python scripts\ps4\device\device_run.py plan $PS4 --run-id $RunId `
  --pkg IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg --elf drunken_goddess.elf --out plan.json

# Reachability probe (connect-only; exit 0 if any open, 2 if none)
python scripts\ps4\device\ps4_probe.py $PS4 --ports 2121,9090,3232,744 --json |
  Tee-Object -FilePath "$RunDir\probe.json"

# Loader status endpoint (HTTP mode, port 9090) - confirm with user before sending payloads
python scripts\ps4\device\ps4_payload.py $PS4 --port 9090 --status --mode http --json

# ps4debug liveness + on-screen marker (visible in screenshots/video)
python scripts\ps4\device\ps4debug_probe.py $PS4 --port 744 --json
python scripts\ps4\device\ps4debug_probe.py $PS4 --port 744 --notify "DGPS4 $RunId start" --json
```

| Port | Expected service (public default) | If closed |
| --- | --- | --- |
| 2121 | GoldHEN FTP | Check GoldHEN FTP setting; confirm custom port/auth; alt `ftp.bin` uses 1337 |
| 9090 | GoldHEN PayLoader/BinLoader | Enable BinLoader/PayLoader in GoldHEN menu; confirm port |
| 3232 | GoldHEN Klog | Enable Klog server in GoldHEN settings/menu |
| 744 | ps4debug payload | Load approved ps4debug `.bin` through the loader first |

### Phase 1 - Artifacts, fake PKG build and install/launch route

**Artifact verification** (Linux `sha256sum -c SHA256SUMS.txt`; Windows loop):

```powershell
Get-Content SHA256SUMS.txt | ForEach-Object {
  $hash, $name = $_ -split '\s+\*?', 2
  $actual = (Get-FileHash -Algorithm SHA256 $name).Hash.ToLower()
  "{0}  {1}" -f $(if ($actual -eq $hash.ToLower()) { "OK" } else { "FAIL" }), $name
}
```

Expected `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`, `drunken_goddess.elf`, `drunken_goddess.oelf`,
`drunken_goddess.eboot.bin`, `build-info.txt`, `SHA256SUMS.txt`; PKG first 4 bytes `7f 43 4e 54`
(`device_run.py plan --pkg ...` / `--elf ...` validates magic + SHA-256 offline). If the fake PKG
is missing from CI artifacts (`packaging_status != ok` in `build-info.txt`), use the ELF route or
rebuild the PKG locally with `scripts/ps4/build_pkg.py` per [packaging.md](packaging.md).

**Route A - fake PKG over FTP + internal Package Installer (CONFIRM console menu path):**

```powershell
# Create run record/checklist first
python scripts\ps4\device\device_run.py init-run $RunDir --run-id $RunId --host $PS4

# Upload PKG to the public GoldHEN internal install folder
python scripts\ps4\device\ps4_ftp.py put $PS4 IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg `
  /data/pkg/IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg --anonymous --makedirs --json
```

On the console (PENDING, CONFIRM exact labels): exit any running app, open GoldHEN Debug Settings
> Package Installer, select `/data/pkg/IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`, install, then
launch **Drunken Goddess Reflux** from the XMB. Do not enter Debug Settings > System > IDU Mode.

**Route B - USB install**: copy the same fake PKG to the root of an exFAT/FAT32 USB drive, insert
it, and install via the console's Package Installer / Debug Settings route confirmed for the
GoldHEN build (PENDING).

**Route C - payload / ELF**: for `ps4debug.bin` or `dg_ps4_firstlight.elf`-style payloads, send
through the loader only after checking status and confirming with the user:

```powershell
python scripts\ps4\device\ps4_payload.py $PS4 --port 9090 --status --mode http --json
python scripts\ps4\device\ps4_payload.py $PS4 payload.bin --port 9090 --mode tcp --framing raw --json
# HTTP mode (GoldHEN 2.4b18.x): --mode http; 4-byte length prefix loaders: --framing be32|le32
```

`ps4_payload.py` validates local files, prints the payload SHA-256, and never retries after a TCP
connection is established (a retry could deliver a second copy of a partially executed payload).
ELF/PKG launch format depends on the GoldHEN build; confirm before relying on direct ELF loading.

### Phase 2 - Run directory and capture setup

`device_run.py init-run $RunDir --run-id $RunId --host $PS4 [--full-startup]` creates
`run_record.json` (`schema: dgps4.device_run.v1`, all 10 subsystems `pending`), `checklist.md`,
`logs/` and `captures/`. Use `--dry-run` to preview, `--force` to overwrite an existing record.
Use `--full-startup` if package/title/interactive milestones are expected (full boot profile).

### Phase 3 - Start capture before launch

```powershell
# Klog capture in a side terminal (stop with Ctrl+C or --seconds); start BEFORE launching
python scripts\ps4\device\ps4_log_capture.py $PS4 --port 3232 `
  --out "$RunDir\logs\klog.log" --seconds 120 --json

# Optional on-screen launch marker (also visible in video evidence)
python scripts\ps4\device\ps4debug_probe.py $PS4 --port 744 --notify "DGPS4 $RunId launch" --json
```

Launch the installed app from XMB (or approved payload route). Record the UTC launch time and
any on-screen error. If the console hangs/crashes, note the time and last visible frame; stop the
capture after a bounded wait and do not re-send payloads to a wedged console.

Optional netcat alternative (only if installed and preferred): `nc <console-ip> 3232 > klog.txt`
on Linux/macOS; the helper is preferred because it enforces `--seconds` / `--idle-timeout` /
`--max-bytes` and prints bytes/newlines/SHA-256.

### Phase 4 - Capture screenshots/video and pull evidence

1. Take a screenshot on the console (Share button; GoldHEN "Never Disable Screenshot" avoids
   blocking captures) or record a short clip / HDMI capture (CONFIRM hardware).
2. Pull the newest capture over FTP (after confirming `/user/av_contents` layout):

```powershell
python scripts\ps4\device\ps4_ftp.py pull-latest $PS4 --dest "$RunDir\captures" `
  --kind photo --anonymous --json
# or --kind video / --kind any; --root /user/av_contents (default)
```

3. Rename the downloaded file to the canonical evidence name expected by the evaluator:
   * `captures/gnm_firstlight.png` (or `.jpg`) - GNM first-light frame.
   * `captures/ui_2d.png` - 2D UI first render.
   * `captures/video.<ext>` or `captures/video_<name>.<ext>` - video playback capture.
   * `captures/boot_title.png` - optional boot/title screenshot.
4. Pull `telemetry.log` over FTP if the console `<logDir>` path is confirmed (PENDING):

```powershell
python scripts\ps4\device\ps4_ftp.py get $PS4 <logDir>/telemetry.log "$RunDir\logs\telemetry.log" --anonymous --json
```

   If the path is unknown, use the Klog capture (`logs/klog.log`) as fallback: telemetry records
   are echoed to stderr/Klog with the same line grammar. Do not guess `<logDir>`; confirm via
   FTP listing. Captures/videos/raw logs stay outside git; commit only summaries, manifests and
   hashes.

### Phase 5 - Boot/telemetry verification

```powershell
python scripts\ps4\device\telemetry_check.py "$RunDir\logs\telemetry.log" --json
# fallback: "$RunDir\logs\klog.log"; add --full-startup for all six milestones,
# --strict-frames to fail on FRAME_STATS over_budget > 0, --memory-cap-mib N to override cap
python scripts\ps4\device\device_run.py evaluate $RunDir --json
```

`telemetry_check.py` exits `0` pass, `2` failure (missing milestones, fatal, budget/memory
violation, parse error), `1` usage/IO error. `device_run.py evaluate` writes `run_record.json` and
exits `0` overall pass, `3` pending without failures, `2` any failure.

### Phase 6 - GNM first-light

Preconditions (PENDING): `dg_ps4_firstlight` packaged/loadable and PSBC shader binaries
generated (`python3 src/render/ps4/scripts/compile_shaders.py --require-psbc --ps4-target base ...`
per `reports/tasks/s06.md`) staged under `/app0/assets/shaders/`:
`clear.frag.sb`, `dg_2d.vert.sb`, `dg_2d.frag.sb`.

```powershell
# Capture Klog while launching dg_ps4_firstlight (payload or package, per approved route)
python scripts\ps4\device\ps4_log_capture.py $PS4 --port 3232 `
  --out "$RunDir\logs\firstlight.log" --seconds 30 --json
python scripts\ps4\device\ps4_ftp.py pull-latest $PS4 --dest "$RunDir\captures" `
  --kind photo --anonymous --json
# rename newest photo to captures\gnm_firstlight.png
```

Expected console output / Klog markers (from `ps4_firstlight_main.cpp`): `first-light: backend=...
WxH frames=N`, one `first-light: frame <i> presented (frame_index=... draw_calls=... triangles=...
rejected=0)` line per frame, and `first-light: RESULT PASS`; exit code 0 success, 2 init failed,
3 frame command/stats check failed. Visual: dark blue clear (`RGB 16,32,64` = `#102040`) plus one
alpha-blended RGB triangle (red/green/blue vertices). Marker/capture failure is evaluated by
`device_run.py evaluate` as described in section 5.2.

### Phase 7 - Per-subsystem checks (UI 2D, audio, video, pad, saves)

The evaluator's evidence contract is fixed (canonical marker namespaces `ui_2d:`, `video:`,
`saves:`/`save:`, `console_commands:`, `cleanup:` and the audio key line). Canonical emitters
on this branch:

* `dg_ps4_ui2d` (`src/ui/ps4/ps4_ui2d_main.cpp`): `ui_2d: RESULT PASS` / `ui_2d: RESULT FAIL`
  plus `ui_2d: ... failed` diagnostics (dedicated PS4 GNM smoke driver; runtime UI flow is p28);
* `dg_ps4_video_smoke` (`src/render/ps4/ps4_video_smoke_main.cpp`): `video: RESULT PASS` /
  `video: RESULT FAIL` plus `video: ... failed` diagnostics;
* `dg_ps4_probe --mode device` (`src/probe/ps4_probe_core.cpp`): `audio:` keys
  (`open=true running=true sampleRate=48000 channels=2 deviceErrors=0`), `pad: RESULT PASS`,
  `video: RESULT PASS`, `cleanup: RESULT PASS`;
* PS4 ELF runtime (`src/ps4_app/ps4_entry.cpp` + `ps4_runtime_ports.cpp` +
  `device_markers.{h,cpp}`), compiled only for the real PS4 target:
  * audio (gate 4): `prepareTitle()` emits `audio: open=true running=true sampleRate=48000
    channels=2 deviceErrors=0 ...` after real `Ps4AudioRuntime::openWithMixer()`/`start()`, or
    `audio: RESULT FAIL reason=...` on open/start/spec/device-error failure;
  * pad (gate 6): `stepFrame()` emits `pad: RESULT PASS mapping=automated
    physical_mapping=manual polls=N fresh_frames=M` after the first real fresh hardware sample;
    `prepareTitle()`/`shutdownTitle()` emit `pad: RESULT FAIL reason=...` if input is unavailable
    or no fresh sample arrives;
  * video (gate 5): `stepFrame()` emits `video: RESULT PASS width=W height=H uploads=U
    uploaded_frames=F upload_failures=0` after real `VideoService` playback/upload presents
    frames, or `video: RESULT FAIL reason=...` on real error/upload failure; manifest probing logs
    under `video_service`, not `video:`;
  * saves (gate 7): `enterInteractive()` emits `saves: RESULT PASS roundtrip=ok recovery=ok` (or
    `saves: RESULT FAIL reason=...`) from `run_saves_self_check()` using real
    `PersistenceService` slot 0 in isolated scratch root
    `/temp0/DrunkenGoddessReflux/p29_saves_check` (user `/data` slots untouched);
  * cleanup (gate 10): end of `shutdownTitle()` emits `cleanup: RESULT PASS audio_closed=1
    pad_closed=1 video_closed=1 renderer_closed=1` (or `cleanup: RESULT FAIL
    reason=teardown-incomplete ...`) after verifying real teardown;
  * console commands (gate 9): `--console-commands-check [--log-file PATH]` short-circuits before
    services and emits `console_commands: RESULT PASS ...` / `RESULT FAIL reason=...`;
  * fatal path (gate 8): `--simulate-fatal` triggers the real installed fatal handler after
    `process_start`; see Phase 8.

Write each harness/test output to
`logs/<name>.log` (or combine in `klog.log`) and save screenshots under `captures/` with the
canonical names. Required markers/keys are listed per subsystem in section 5 (API/log fields
come from the existing docs: audio telemetry keys from `docs/audio/ps4_audio_runtime.md`, DS4
mapping from `docs/input_ps4_hookup.md`, video checks from `docs/ps4/video_backend.md` section 7,
save roots from `src/persistence/include/dg/persistence/paths.hpp`,
`src/save/include/dg/save/paths.hpp` and `docs/ps4/runtime_constraints.md` section 6.2).

### Phase 8 - Fatal path, console commands, cleanup and sign-off

**Fatal path** (PENDING on console): run the PS4 ELF with a dedicated telemetry file so the
crash record never enters the normal session log:

```powershell
python scripts\ps4\device\ps4_payload.py $PS4 <ps4-elf-payload> --port 9090 --mode tcp --framing raw --json
# or launch the packaged ELF with argument: --simulate-fatal --telemetry-file /data/<run>/fatal_injection.log
```

`--simulate-fatal` calls the real installed fatal handler after `process_start`; the telemetry
sink writes `<UTC> [FATAL] crash: FATAL message=simulated fatal: --simulate-fatal`, the handler
mirrors `[FATAL] simulated fatal: --simulate-fatal` to stderr/Klog, and the process aborts.
Capture that log as `logs/fatal_injection.log`; it must contain `[FATAL] crash: FATAL message=`.
Normal `logs/telemetry.log` (without `--simulate-fatal`) must have zero FATAL records. The
host-only `dg_telemetry_demo --fatal` binary cannot run on a PS4 and is **not** console evidence
(host `drunken_goddess --simulate-fatal --telemetry-file <scratch>` exercises the same handler
offline only).

**Console CLI commands** (PENDING on console): the PS4 ELF implements a one-shot gate-9 check:

```powershell
# On console: launch drunken_goddess with --console-commands-check --log-file /data/<run>/console_commands.log
# (before logger/telemetry/services init; prints + appends the canonical marker, exit 0 pass / 1 fail)
```

It runs `--version`, `--help`, `--self-test`, `--telemetry-file` (real `AppTelemetry` file write +
readback), `--no-telemetry` (disabled hook writes nothing; conflict with `--telemetry-file`
rejected both orders) and `--log-file` (real `Logger` file sink write + readback), then emits
`console_commands: RESULT PASS --version --help --self-test --telemetry-file --no-telemetry
--log-file` or `console_commands: RESULT FAIL reason=<token>`. Also verify the individual
commands `drunken_goddess --version`, `--help`, `--self-test`, `--telemetry-file
/data/<run>/telemetry.log`, `--no-telemetry`, `--log-file /data/<run>/app.log` on console and
archive stdout/Klog in `logs/console_commands.log`.

**Cleanup** (PENDING on console/workstation):

```powershell
# Remove the uploaded PKG and empty staging dir (single-path cleanup only; no recursive delete)
python scripts\ps4\device\ps4_ftp.py rm $PS4 /data/pkg/IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg --anonymous --json
python scripts\ps4\device\ps4_ftp.py rmdir $PS4 /data/pkg --anonymous --json
# Stop Klog capture; exit app normally if stable; if hung/crashed follow user-confirmed recovery
```

Record `cleanup: RESULT PASS` in `logs/cleanup.log` once staging files are removed, captures are
closed, and the console is back at XMB with no background upload. Redact serial numbers, MACs,
account names and personal network details from committed files.

**Manifest, evaluation and sign-off**:

```powershell
python scripts\ps4\device\evidence_manifest.py $RunDir --run-id $RunId --note "firmware=<ver> goldhen=<ver> artifact=<sha256>"
python scripts\ps4\device\evidence_manifest.py $RunDir --verify --json
python scripts\ps4\device\device_run.py evaluate $RunDir --json
python scripts\ps4\device\device_run.py signoff $RunDir --out "$RunDir\signoff.md" --strict
```

`evidence_manifest.json` (`schema: dgps4.evidence.v1`) stores relative paths, sizes, SHA-256,
run id and UTC timestamp; it excludes itself and workflow control files at the evidence root
(`evidence_manifest.json`, `run_record.json`, `checklist.md`, `signoff.md`) so re-evaluation does
not invalidate it. `--verify` exits `2` on missing/mismatched/extra files. A tampered or missing
manifest makes `evaluate` fail when present-but-invalid (`--require-manifest` also fails on a
missing manifest).

## 5. Per-subsystem pass/fail criteria

`device_run.py evaluate` implements these rules deterministically over `logs/*.log|*.txt` and
`captures/*`:

* **pending** - no relevant evidence recorded yet (hardware step not executed).
* **fail** - relevant evidence exists but a required marker/key/file is missing or invalid, or a
  failure marker/fatal/budget violation is present.
* **pass** - all required evidence for the subsystem is present and valid.

| Subsystem | Required evidence | PASS | FAIL | Status |
| --- | --- | --- | --- | --- |
| `boot` | `logs/telemetry.log` (or `logs/klog.log` fallback) | Telemetry parses; skeleton: `process_start`, `platform_ready`, `startup_complete` (with `--full-startup`: all 6 built-ins) in order; `seq`/`delta_ms`/`t_ms` consistent; no FATAL; no milestone budget violation | Missing milestones, order/seq/delta error, FATAL record, milestone `over_budget=1`/WARN or hard-cap exceeded, zero telemetry records | PENDING hardware |
| `telemetry_fatal` | same telemetry file (+ optional `logs/fatal_injection.log`) | Telemetry parses; 0 FATAL records; no milestone or frame budget violations (`--strict-frames` optional); `MEMORY_TOTAL` peak <= 2496 MiB and category caps; if `fatal_injection.log` exists it contains `[FATAL] crash: FATAL message=` | FATAL record, budget/memory violation, parse error, invalid fatal-injection file | PENDING hardware |
| `gnm_firstlight` | `logs/firstlight.log` (or any log) + `captures/gnm_firstlight.png|jpg` valid image | `first-light: RESULT PASS` and at least one `first-light: frame N presented ... rejected=0`; valid PNG/JPEG capture | `first-light: ... failed` / `stats check failed` / `RESULT FAIL`, missing marker/frame line, missing/invalid capture | PENDING (PSBC + console run) |
| `ui_2d` | log marker (`dg_ps4_ui2d` or runtime) + `captures/ui_2d.png|jpg` valid image | `ui_2d: RESULT PASS` + valid capture | `ui_2d: RESULT FAIL`/`ui_2d: ... failed`, missing marker or capture | PENDING console run (`dg_ps4_ui2d` emitter canonical; runtime UI flow p28) |
| `audio` | logs/telemetry text | `open=true`, `running=true`, `sampleRate=48000`, `channels=2`, `deviceErrors=0`; no non-zero `deviceErrors`; no `audio: RESULT FAIL` | Non-zero `deviceErrors`, failure marker, any missing key | PENDING console run (runtime `prepareTitle` + probe emit keys; hardware tone checks pending) |
| `video` | log marker (`dg_ps4_video_smoke`/probe/runtime) + `captures/video*.png|jpg|mp4|webm|mkv` valid capture | `video: RESULT PASS` + valid capture | `video: RESULT FAIL`/`video: ... failed`, missing marker or valid capture | PENDING console run (smoke/probe + runtime `VideoService` emitters wired; real Orbis decode/upload pending) |
| `pad` | logs | `pad: RESULT PASS` | `pad: RESULT FAIL`/`pad: ... failed` | PENDING console run (probe + runtime `stepFrame`/shutdown emitters wired; physical mapping pending) |
| `saves` | logs | `saves: RESULT PASS` or `save: RESULT PASS` | `saves: RESULT FAIL` / `save: ... failed` | PENDING console run (runtime scratch-root self-check wired; user `/data` save root to verify) |
| `console_commands` | logs | `console_commands: RESULT PASS` | `console_commands: RESULT FAIL`/`... failed` | PENDING console run (`--console-commands-check` wired; execute on console) |
| `cleanup` | logs | `cleanup: RESULT PASS` | `cleanup: RESULT FAIL`/`... failed` | PENDING console run (probe + runtime `shutdownTitle` teardown marker wired; staging cleanup/restore operator steps pending) |

### 5.1 Boot and startup criteria detail

* Host core CLI (`src/main.cpp`, host CTests only, not the PS4 ELF) emits `process_start`,
  `platform_ready` (after platform init), app log lines (`drunken_goddess <ver> starting`,
  `runtime session ticks=120 final_state=...`, `startup complete`) after running the recovered
  host runtime session, then `startup_complete`; that is the `skeleton` profile (bring-up only).
* The PS4 ELF (`src/ps4_app/ps4_entry.cpp` + `RuntimeFacade`/`Ps4RuntimePorts`) emits all six
  built-in milestones: `process_start`, `platform_ready`, `package_ready`, `title_ready`,
  `interactive_ready`, `startup_complete` on a normal startup. Release sign-off requires
  `--full-startup`; `dg_telemetry_demo` and `dg_headless_loop` also emit all six on the host.
* Startup times are measured against the `[ASSUMED]` targets/hard caps in section 2.3; any
  `over_budget=1`/WARN or hard-cap exceed is a failure until budgets are re-validated on
  hardware and docs updated.
* Correlate capture start/stop UTC with telemetry timestamps and ps4debug notification markers.

### 5.2 GNM first-light criteria detail

* Exit code `0`; `2` = renderer init failed (check PSBC shader files under
  `/app0/assets/shaders/` and OpenGNM/VideoOut init); `3` = frame command or stats check failed.
* `first-light: frame <i> presented (... rejected=0)` lines count equals `--frames`; final
  `first-light: RESULT PASS`.
* Capture shows dark blue `#102040` clear and the RGB triangle; save as
  `captures/gnm_firstlight.png` (or `.jpg`) with non-zero size and valid image magic.

### 5.3 Audio criteria detail (`docs/audio/ps4_audio_runtime.md`)

Prerequisites: `Ps4RuntimePorts::prepareTitle` opens/starts `Ps4AudioRuntime` 48 kHz stereo and
emits the canonical `audio:` key line from live runtime state (wired in p29); synthetic 48 kHz
stereo test tone (never original game audio). Console checks (PENDING):

| # | Check | Expected evidence |
| --- | --- | --- |
| 1 | Open/start 48 kHz stereo tone (port 0) 10 s | Telemetry JSON/log keys `open=true`, `running=true`, `sampleRate=48000`, `channels=2`, `deviceErrors=0`, `framesSubmitted` ~48,000/s, `blocksSubmitted` ~46.875/s (1024-frame blocks), `framesRendered - framesSubmitted <= blockFrames`; clean continuous audible tone |
| 2 | Invalid open requests (`4000`/`44100`/`96000`/mono) | Fail with `ConversionRequired`/`Unsupported`, no device call |
| 3 | Pause/resume + seek(10.0) | Silence while paused, `paused=true`, `pausedBlocks` increases, `pauses=1`, clock frozen; resume `resumes=1`, clock continues; seek `seeks=1`, `baseSeconds ~= 10.0` |
| 4 | Mute/gain | `setMuted(true)` exact silence with `blocksSubmitted` advancing; `setOutputGain(0.5f)` -6 dB; invalid `NaN`/`-1` rejected |
| 5 | Hardware volume `setVolume` | `(0,0)` silence, `(32768,32768)` full scale, `(-1,0)`/`(40000,40000)` rejected; telemetry hardwareVolume reflects values |
| 6 | Stop/drain/close/restart x10 | `stop()` returns within ~1-2 block periods, drain completes, no hang/leak, `deviceErrors=0` |
| 7 | Command queue / `CueController` | `commandsEnqueued == commandsApplied` after a few blocks, `commandsDropped=0`, bus mute preserves gain |
| 8 | A/V sync clock observer | Observer frames ~48,000/s, stop while paused, `mediaTimeSeconds` tracks audible tone/seek |
| 9 | 10 min stress + suspend/resume/routing | No sustained `deviceErrors`, `commandsDropped=0`, no audible glitches/drift; document suspend/resume behavior |

Pending hardware unknowns: `sceAudioOutOutput` blocking cadence for 256..2048-frame blocks, drain
semantics, underrun observability (no device counter), hardware volume range/concurrency, thread
priority/affinity, suspend/resume/route changes, r20 integration (`docs/audio/ps4_audio_runtime.md`
"Pending hardware checks").

### 5.4 Video criteria detail (`docs/ps4/video_backend.md` section 7)

The runtime marker is wired: `Ps4RuntimePorts::stepFrame` emits `video: RESULT PASS
width=W height=H uploads=U uploaded_frames=F upload_failures=0` only after real `VideoService`
playback presents uploaded frames (width/height from the prepared movie output/input stream
info), and `video: RESULT FAIL reason=...` on real `VideoServiceState::Error`/upload failure;
manifest probing logs under `video_service` so an idle service never emits `video:`. PENDING
steps before a hardware pass: real Orbis build with `DG_VIDEO_PS4_ORBIS=ON` (no host shim, check
imports), cross-built static FFmpeg with `DG_VIDEO_ENABLE_FFMPEG=ON`, integrate scanned-out
surface with the app render path (VideoOut opened once per user/bus), on-device 720p H.264
baseline/high software decode, color range (`0x80000000` word / `A8B8G8R8_SRGB`), triple buffer
flip timing at 24/30/60 fps, audio clock sync/underrun, pause/seek/end hold, fail-closed paths,
and wiring `Ps4VideoOutUploader` + `Ps4VideoDecodeSource` into `VideoPlayer`/app entry.

### 5.5 Pad criteria detail (`docs/input_ps4_hookup.md`)

The runtime marker is wired: `Ps4RuntimePorts::prepareTitle` creates/starts
`make_ps4_runtime_input()` (logging `pad: RESULT FAIL reason=input-unavailable` if null);
`stepFrame` polls every frame, reads `Ps4InputIntegration::stats()` (`polls`, `fresh_frames`),
`started()` and `connected()`, and emits `pad: RESULT PASS mapping=automated
physical_mapping=manual polls=N fresh_frames=M` on the first real fresh hardware sample;
`shutdownTitle` emits `pad: RESULT FAIL reason=...` if input never produced one. PENDING steps
before a hardware pass: confirm `OrbisPadData` ABI/layout and `state.connected`, verify whether
`scePadReadState` fills analog sticks/triggers (fallback `Ps4PadReadApi::Read` →
`scePadRead(handle, &state, 1)`), resolve `user_id` via `sceUserServiceGetInitialUser`/foreground
flow, ensure Pad module loaded before `scePadInit`, capture the runtime `pad:` marker on console,
and verify physical mapping with a DS4: Cross→Confirm, Circle→Cancel, D-pad directions,
L1→TabLeft, R1→TabRight, OPTIONS→Menu, left stick D-pad in `GameControls` / `Move` in
`SearchControls`, right stick `Camera`; measure stick drift/range and tune deadzones
(0.20/0.95), stick-as-D-pad threshold 0.50, repeat frames 12/4.

### 5.6 Save criteria detail

PENDING on hardware: verify the runtime save root `/data/DrunkenGoddessReflux/save` (from
`resolveAppPaths`/`PersistencePaths`) is writable under GoldHEN and settle the inherited
`save/save` composition (`/data/DrunkenGoddessReflux/save/save/...` vs single root; p27/p28);
the legacy read-only migration source `/data/drunken-goddess-reflux` is skipped when empty; the
separate `dg::save` DGRS helpers use `/data/DGR-PS4` (`$DG_SAVE_DIR` overrides that helper path,
not `PersistencePaths`). Also verify `sceSaveData` mount/unmount behavior (OpenOrbis struct
details partly unknown), atomic temp+rename + CRC32 round-trip, corrupt/old save
fallback/migration, permissions and recovery, save size <= 1 MiB target (8 MiB cap).

The runtime emits `saves: RESULT PASS roundtrip=ok recovery=ok` (or `saves: RESULT FAIL
reason=...`) from `Ps4RuntimePorts::enterInteractive()` via `run_saves_self_check()`
(`src/ps4_app/device_markers.cpp`): real `PersistenceService` slot 0 is created, saved, reloaded
and compared; a second save rotates `.bak`; the primary is overwritten with garbage and
`load_slot(0)` must quarantine it, recover the backup (`LoadStatus::RecoveredFromBackup`,
`used_defaults=false`) and restore the first-save values. The check uses an isolated scratch root
`<tempDirectory>/DrunkenGoddessReflux/p29_saves_check` (PS4 `/temp0/...`) and deletes its
artifacts; it never touches `/data` user save slots. Console PENDING: verify the actual user save
root `/data/DrunkenGoddessReflux/save` (and settle the inherited `save/save` composition) with a
save -> exit -> relaunch -> load round-trip and corrupt-save recovery on hardware.

## 6. Capture, telemetry protocol and evidence rules

| Channel | Transport | Default port | Helper | Evidence format |
| --- | --- | --- | --- | --- |
| Service reachability | TCP connect only | 2121, 9090, 3232, 744 | `ps4_probe.py` | JSON/human lines |
| GoldHEN Klog | TCP plain text stream | 3232 | `ps4_log_capture.py` (or `nc`/`ncat`) | raw `.log` + SHA-256 |
| ps4debug liveness | ps4debug binary protocol | 744 | `ps4debug_probe.py` | version string / JSON; optional notification marker |
| Loader/payload | TCP raw/length or HTTP POST | 9090 | `ps4_payload.py` | byte count + SHA-256; HTTP status |
| FTP transfer | FTP (passive) | 2121 (alt 1337) | `ps4_ftp.py` | SHA-256 of transferred file |
| Captures | FTP from `/user/av_contents` | 2121 | `ps4_ftp.py pull-latest` | file + SHA-256, kept outside git |
| Telemetry | `<logDir>/telemetry.log` + stderr/Klog echo | n/a | `ps4_ftp.py get` / `ps4_log_capture.py` | plain-text records validated by `telemetry_check.py` |
| Serial/UART | Hardware adapter (if present) | n/a | external terminal tool | CONFIRM with user |
| Run record / sign-off | Local filesystem | n/a | `device_run.py` | `run_record.json` (`dgps4.device_run.v1`), `signoff.md` |
| Evidence record | Local filesystem | n/a | `evidence_manifest.py` | `evidence_manifest.json` (`dgps4.evidence.v1`) |

Time correlation: record UTC timestamps for capture start/stop and run steps; ps4debug
notification markers label the recorded video timeline. All hashes are SHA-256 hex digests.

**Evidence directory layout** (`runs/<run-id>/`, kept outside git):

```text
run_record.json           # schema dgps4.device_run.v1, 10 subsystems, summary/overall/manifest
checklist.md              # generated checklist with criteria
evidence_manifest.json    # schema dgps4.evidence.v1 (control files excluded)
signoff.md                # generated release sign-off table
logs/
  telemetry.log           # pulled telemetry or klog.log fallback
  klog.log                # raw Klog capture before launch
  firstlight.log          # GNM first-light Klog window
  audio.log, ui2d.log, video.log, pad.log, saves.log,
  fatal_injection.log, console_commands.log, cleanup.log
captures/
  gnm_firstlight.png, ui_2d.png, video*.png|mp4, boot_title.png
```

Raw captures/screenshots/videos/telemetry dumps remain outside the repo (`.gitignore` blocks
`*.png`, `*.jpg`, `*.mp4` and `ps4-git.py deliver` refuses media/original dumps); commit only text
summaries, manifests and hashes in reports.

## 7. Helper scripts reference

All helpers are Python 3.9+ stdlib-only, ASCII, take host/port arguments, never hardcode
credentials/IPs/tokens, and support `--dry-run` + `--json` where meaningful. Full CLI details and
exit codes: [`scripts/ps4/device/README.md`](../../scripts/ps4/device/README.md).

| Script | Key arguments / subcommands | Notes |
| --- | --- | --- |
| `ps4_probe.py` | `HOST`, `--ports`, `--timeout`, `--dry-run`, `--json` | connect-only; exit 0 if any open (or dry-run), 2 if none |
| `ps4_payload.py` | `HOST [FILE]`, `--port`, `--mode tcp|http`, `--framing raw|be32|le32`, `--status`, `--dry-run` | no retry after connect; rejects empty files; dry-run prints SHA-256/wire bytes |
| `ps4_ftp.py` | `ls/get/put/mkdir/rm/rmdir/pull-latest`, `--port`, `--anonymous` or `--user`/`--password-env`/`--prompt-password`, `--makedirs`, `--dry-run` | closes connections promptly; single-path cleanup only; never prints passwords |
| `ps4_log_capture.py` | `HOST`, `--port`, `--out`, `--seconds`, `--idle-timeout`, `--max-bytes`, `--dry-run` | raw capture; prints bytes/newlines/SHA-256/stop reason; dry-run creates no file |
| `ps4debug_probe.py` | `HOST`, `--port`, `--notify TEXT`, `--notify-type`, `--dry-run` | version query + optional notification; no memory/reboot operations |
| `telemetry_check.py` | `FILE`, `--full-startup`, `--require-milestone NAME`, `--strict-frames`, `--memory-cap-mib N`, `--json` | offline telemetry/Klog validator; last-session scope; exit 0/2 |
| `evidence_manifest.py` | `DIR`, `--out`, `--run-id`, `--note`, `--verify`, `--dry-run`, `--json` | SHA-256 manifest; verify exits 2 on mismatch/missing/extra; excludes root control files |
| `device_run.py` | `plan`, `init-run`, `evaluate`, `signoff` | workflow orchestration/evaluation; never touches network; see README |
| `probe_run.py` | `offline`, `plan`, `parse`, `ingest`, `selftest` | `dg_ps4_probe` host offline runner, dry-run hardware plan, strict device-only evidence parse/ingest; no network |
| `selftest.py` | none | loopback mock integration + dry-run + workflow + probe tests (90 checks) |

Credential handling for named FTP login: pass `--user USER` (or set `PS4_FTP_USER`) and provide
the password through the env variable named by `--password-env` (default `PS4_FTP_PASS`) or pass
`--prompt-password` for an interactive prompt. Passwords are never accepted as command-line
arguments. GoldHEN's built-in FTP commonly accepts anonymous login; use `--anonymous` explicitly
after confirming with the user.

## 8. Release sign-off

Use [`docs/ps4/release_signoff.md`](release_signoff.md) for the release gate table; a populated
per-run table is produced by:

```powershell
python scripts\ps4\device\device_run.py signoff $RunDir --out "$RunDir\signoff.md" --strict
```

Rules:

* A subsystem is **PASS** only when `device_run.py evaluate` verifies its on-console evidence in
  an `evidence_manifest.json` that still passes `--verify`. **PENDING is not a pass.**
* `signoff --strict` exits `0` only when overall is pass, `3` if anything is pending, `2` if any
  subsystem failed or the evidence manifest failed verification.
* Hardware items remain explicitly **PENDING** in [release_signoff.md](release_signoff.md) until
  a real PS4 run produces the required logs/captures; do not sign off a release on offline
  selftests alone.

## 9. Security, safety and privacy rules

* Only test on hardware the user owns and has authorized; this is a homebrew testing workflow,
  not an exploit delivery service.
* Never commit or log tokens, passwords, SSH keys, console serial numbers, MAC addresses, or
  personal IPs. Use documentation IPs like `192.0.2.10` in docs and redact real values from
  reports.
* Never commit original game files, screenshots, videos, audio, or large raw dumps to the repo;
  keep evidence under `C:\dgps4-cache\device-evidence\` and commit text summaries/manifests only.
* Do not expose FTP, BinLoader/PayLoader, Klog, or ps4debug to the Internet.
* Do not enter Debug Settings > System > IDU Mode and do not accept system firmware updates or
  downgrades without the user's explicit decision.
* Do not automatically retry payload uploads after a connection is made; recover the console
  deliberately and record what happened.
* If a console hangs/crashes: wait a short bounded interval, power-cycle/reboot per the
  user-confirmed recovery procedure, re-apply the exploit, record what happened before retrying.

## 10. Pending hardware steps and open questions

Section 1 table is the authoritative console-facts checklist. Exact remaining steps to complete
hardware validation (all **PENDING**, no PS4 was contacted for q06):

1. Record CONFIRM items 1-22 (console model/firmware/exploit/GoldHEN build/ports/auth/`logDir`/
   save paths/recovery/privacy).
2. Execute `ps4_probe.py`, loader status, ps4debug version + markers against the console.
3. Install `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` via confirmed Package Installer route and
   launch from XMB; confirm title/icon and any loader warnings.
4. Capture Klog/telemetry before launch, collect screenshot, pull `telemetry.log` if `<logDir>`
   path is confirmed; run `telemetry_check.py --full-startup` and `device_run.py evaluate
   --full-startup --strict-frames` on the real PS4 ELF run.
5. Build PSBC shaders (`opengnm-psbc`) and package `dg_ps4_firstlight` + shaders; run on console;
   capture `first-light: RESULT PASS` and `captures/gnm_firstlight.png`; evaluate.
6. Run the UI 2D path (`dg_ps4_ui2d` or the runtime UI path); record `ui_2d: RESULT PASS` +
   `captures/ui_2d.png`.
7. Wire `Ps4AudioRuntime` into the PS4 ELF marker path and run the 9 console audio checks in
   section 5.3; record telemetry keys (`open=true running=true sampleRate=48000 channels=2
   deviceErrors=0`).
8. Complete `docs/ps4/video_backend.md` section 7 items (real Orbis FFmpeg build, VideoOut
   integration, on-device decode/color/timing/seek/fail-closed); run `dg_ps4_video_smoke` / the
   runtime video path and record `video: RESULT PASS` + capture.
9. Wire `src/input` into root PS4 build, resolve user id/Pad module, verify DS4 mapping/deadzones
   and `scePadReadState` vs `scePadRead` analog behavior; record `pad: RESULT PASS`.
10. Run save/load round-trip + corrupt-save recovery on `/data/DrunkenGoddessReflux/save` (settle
    `save/save`, legacy path read-only); record `saves: RESULT PASS`.
11. Run the PS4 ELF fatal-injection path (not host `dg_telemetry_demo --fatal`) and console CLI
    commands; record `logs/fatal_injection.log`, `console_commands: RESULT PASS`.
12. Clean up `/data/pkg/<pkg>` / staging, restore XMB, record `cleanup: RESULT PASS`; create
    manifest, verify, evaluate and render strict sign-off; update
    [`docs/ps4/release_signoff.md`](release_signoff.md) with verified run evidence.
13. Build `dg_ps4_probe.elf` from the PS4 cross-compile matrix (CI/pinned OpenOrbis v0.5.4),
    deploy it through the confirmed launch route and execute the standalone probe runbook in
    section 12; capture Klog evidence and a VideoOut screenshot, ingest with
    `probe_run.py ingest`, then evaluate. **PENDING** on real hardware.

Open questions for the user: exact model/firmware/exploit/recovery; exact GoldHEN build and
ports/auth; launch format (PKG vs ELF payload); ps4debug/UART availability; where captures/raw
logs may be stored and what may be committed; console `<logDir>`/save path and Package Installer
menu labels.

## 11. Offline verification (q06)

* `python scripts/ps4/device/selftest.py` passes **90/90** checks on Windows Python 3.12.10
  against loopback mock FTP/TCP/HTTP/Klog/ps4debug servers, covering: existing live protocol
  tests plus FTP `rm`/`rmdir` cleanup (non-empty directory rejected, delete file, remove empty
  directory), `--dry-run` for all five network helpers, manifest `--verify`
  (ok/extra/mismatch/control files), `telemetry_check.py` (full/skeleton/strict-frames/
  multi-session/fatal/budget/memory), `device_run.py` (`plan` determinism/artifact validation,
  `init-run` dry-run/overwrite, `evaluate` pending exit 3/pass exit 0/failure exit 2/tamper
  exit 2, `signoff` strict exits), and `probe_run.py` (`selftest`, deterministic dry-run plan,
  strict parse of device pass/fail/Klog-prefixed logs, host offline/refusal rejection,
  ingest refusal for non-evidence, and ingested evidence evaluated by `device_run.py`).
* `python scripts/ps4/device/probe_run.py selftest` passes 18/18 synthetic checks with no host
  binary; `probe_run.py offline --probe <host dg_ps4_probe>` passes 18/18 checks against a
  host-built binary. Both are offline-only and never open a socket.
* Dry-run output for every helper plus `device_run.py plan`/`init-run`/`evaluate`/`signoff` is
  captured in `reports/evidence/q06_dryrun.txt` (reproducible offline; no sockets opened).
* `tools/ci/validate_repo.py` (including its `device-helper-selftest` check) passes on the q06
  branch; see `reports/tasks/q06.md` for exact commands, counts and hashes.
* No physical PS4 was contacted, no payload was sent to hardware, and no console
  firmware/GoldHEN/package behaviour was observed in this task. Public facts were checked via
  the public URLs below and dated 2026-12-29.

## 12. Standalone device validation probe (`dg_ps4_probe`, s15)

Status: **OFFLINE-VERIFIED on host; PS4 on-console execution PENDING.** No PS4 was contacted
for s15. The payload (`src/probe/`), host tests (`tests/probe/`), offline runner
(`scripts/ps4/device/probe_run.py`) and CI cross-compile registration are committed; the PS4
ELF has not been built or run on hardware in this task.

`dg_ps4_probe` is a standalone PS4 payload executable that exercises three device backends and
then proves teardown, printing only marker-safe `probe:` lines in offline mode and canonical
device evidence lines in PS4 device mode:

* audio: `Ps4AudioRuntime` opens 48 kHz stereo `sceAudioOut` with a generated tone callback,
  checks progress/format/errors and closes;
* pad: `dg_input` session polls a DS4 (scePad + UserService) through the integration layer,
  checks Cross/Circle mapping and closes without leaking UserService;
* video: `Ps4OrbisVideoOutDevice` + `Ps4VideoOutUploader` allocates 1280x720 triple-buffered
  memory, uploads 4 frames, submits/completes flips, verifies scanout pixels and tears down;
* cleanup: confirms audio/pad/video resources were released.

Host builds compile `ps4_probe_host_fakes.cpp`, print fakes-only `probe: offline ...` lines,
and refuse `--mode device` with exit `2` (`probe: RESULT FAIL
reason=device-backends-unavailable`). Neither host offline output nor the host refusal is
hardware evidence: `probe_run.py parse` exits `3` and `probe_run.py ingest` refuses to write
anything (`classification` is `offline-non-evidence` or `device-refused-non-evidence`).

### 12.1 Test matrix

| ID | Scope | Check | Expected evidence | Hardware |
| --- | --- | --- | --- | --- |
| T0 | host | `dg_ps4_probe --mode offline` (and `--json`) | exit 0; `probe: schema=dgps4.probe.v1`; 4 offline checks PASS; `probe: RESULT PASS`; no `audio:`/`pad:`/`video:`/`cleanup:` device triggers; deterministic bytes | NOT REQUIRED |
| T1 | host | `dg_ps4_probe --mode offline --skip-video --json` | exit 0; `skip_video=true`; video check `skipped=true,executed=false`; other checks PASS | NOT REQUIRED |
| T2 | host | `dg_ps4_probe --mode device` | exit 2; `device_backends=0`; `probe: RESULT FAIL reason=device-backends-unavailable`; no device markers, no fabricated pass | NOT REQUIRED |
| T3 | host | `probe_run.py selftest` and `scripts/ps4/device/selftest.py` | `probe_run.py`: 18/18; device selftest: 90/90; no sockets | NOT REQUIRED |
| T4 | host/CI | `ctest -R dg_ps4_probe_tests` + `host_test_inventory.py` | CTest pass; probe module registered; CI cross-compile builds `dg_ps4_probe.elf` and audits stub libs | NOT REQUIRED |
| D1 | PS4 | AudioOut 48 kHz stereo tone + teardown | `audio: open=true running=true sampleRate=48000 channels=2 deviceErrors=0 callbacks=... blocks_submitted=... frames_rendered=... device_errors=0 media_frames=...` | **PENDING** |
| D2 | PS4 | scePad/UserService session + DS4 mapping | `pad: RESULT PASS mapping=automated physical_mapping=manual polls=3 fresh_frames=3 ...` plus the manual DS4 mapping checklist in section 5.5 | **PENDING** |
| D3 | PS4 | 720p VideoOut upload/flip/pixel check + capture | `video: RESULT PASS width=1280 height=720 uploads=4 uploaded_frames=4 upload_failures=0 ...` and a valid `captures/video*.png|jpg` screenshot | **PENDING** |
| D4 | PS4 | Resource teardown | `cleanup: RESULT PASS audio_closed=1 pad_closed=1 video_closed=1` (runtime adds `renderer_closed=1`) | **PENDING** |
| D5 | PS4 | Overall device probe result | `probe: mode=device platform=ps4-orbis device_backends=1 skip_video=0` and `probe: RESULT PASS` | **PENDING** |

Device-mode pass markers use `upload_failures=0` (not `failed_uploads`) so the generic
`video:.*failed` failure pattern in `device_run.py` cannot misclassify a passing video line.

### 12.2 Host verification and dry-run plan (offline, no console)

```powershell
# Host build (from a configured DG_BUILD_TESTS=ON build directory, e.g. build\host)
cmake --build build\host --target dg_ps4_probe dg_ps4_probe_tests --parallel
ctest --test-dir build\host -R dg_ps4_probe_tests --output-on-failure
python tools\ci\host_test_inventory.py --build-dir build\host --cxx-standard 17

# Host offline contract checks (no sockets; host output is NOT hardware evidence)
python scripts\ps4\device\probe_run.py selftest
python scripts\ps4\device\probe_run.py offline --probe build\host\bin\dg_ps4_probe.exe --json
python scripts\ps4\device\selftest.py

# Deterministic hardware runbook plan (network-free; validates ELF magic + SHA-256 if given)
$RunId = "probe-" + (Get-Date -Format "yyyyMMdd-HHmmss")
$RunDir = "C:\dgps4-cache\device-evidence\$RunId"
python scripts\ps4\device\probe_run.py plan 192.0.2.10 --run-id $RunId --run-dir $RunDir --json
python scripts\ps4\device\probe_run.py plan 192.0.2.10 --run-id $RunId --run-dir $RunDir `
  --elf build\ps4-cross\bin\dg_ps4_probe.elf --out "$RunDir\probe_plan.json"
```

The PS4 `dg_ps4_probe.elf` comes from the pinned OpenOrbis v0.5.4 cross-compile matrix
(`scripts/ps4/ci/build-ps4-cross-compile.sh`, target `dg_ps4_probe`), which also audits its
`DT_NEEDED` stub libraries (`libkernel.so`, `libSceAudioOut.so`, `libSceUserService.so`,
`libScePad.so`, `libSceVideoOut.so`, `libSceGnmDriver.so`). If no local toolchain is installed,
run the PS4 CI workflow or set `OO_PS4_TOOLCHAIN`/`OPENORBIS_ROOT` and rerun the cross-compile
script; do not fabricate the ELF.

### 12.3 On-console runbook (PENDING on real hardware)

Complete section 1 CONFIRM items first, then run the generated step list from
`probe_run.py plan` (it never opens a socket). The equivalent exact commands with the
documentation IP are:

```powershell
$PS4 = "192.0.2.10"                 # CONFIRM real console LAN IP
$RunId = "probe-20261229-120000"    # substitute actual run id
$RunDir = "C:\dgps4-cache\device-evidence\$RunId"
$Elf = "build\ps4-cross\bin\dg_ps4_probe.elf"

# 0. Pre-flight: reachability, loader status, artifact check, run directory
python scripts\ps4\device\ps4_probe.py $PS4 --ports 2121,9090,3232 --json
python scripts\ps4\device\ps4_payload.py $PS4 --port 9090 --status --mode http --json
python scripts\ps4\device\device_run.py plan $PS4 --run-id $RunId --elf $Elf --json
python scripts\ps4\device\device_run.py init-run $RunDir --run-id $RunId --host $PS4

# 1. Deploy the ELF over FTP (confirm the launch route accepts ELF payloads)
python scripts\ps4\device\ps4_ftp.py put $PS4 $Elf /data/dg_probe/dg_ps4_probe.elf --anonymous --makedirs --json

# 2. Start Klog capture in a second terminal BEFORE launching the probe
python scripts\ps4\device\ps4_log_capture.py $PS4 --port 3232 `
  --out "$RunDir\logs\klog_probe.log" --seconds 30 --json

# 3. Launch the probe (`--mode device` is the default on a PS4 payload build).
#    Raw TCP send is one candidate route; confirm loader framing first and never double-send.
python scripts\ps4\device\ps4_payload.py $PS4 $Elf --port 9090 --mode tcp --framing raw --json

# 4. Capture a screenshot of the probe's 720p test frame (Share screenshot or capture card),
#    pull it over FTP and rename it to captures\video.png (or .jpg).
python scripts\ps4\device\ps4_ftp.py pull-latest $PS4 --dest "$RunDir\captures" --kind photo --anonymous --json
#    rename the downloaded file to "$RunDir\captures\video.png"

# 5. Parse/classify the captured Klog, then ingest genuine device output as logs\probe.log
python scripts\ps4\device\probe_run.py parse "$RunDir\logs\klog_probe.log" --json
python scripts\ps4\device\probe_run.py ingest "$RunDir\logs\klog_probe.log" --run-dir $RunDir --json

# 6. Hash evidence, evaluate, render strict sign-off (other subsystems remain pending,
#    so strict sign-off is expected to exit 3 until they are separately validated)
python scripts\ps4\device\evidence_manifest.py $RunDir --run-id $RunId --note "dg_ps4_probe $RunId"
python scripts\ps4\device\device_run.py evaluate $RunDir --json
python scripts\ps4\device\device_run.py signoff $RunDir --out "$RunDir\signoff.md" --strict

# 7. Cleanup staging files and leave the console at XMB
python scripts\ps4\device\ps4_ftp.py rm $PS4 /data/dg_probe/dg_ps4_probe.elf --anonymous --json
python scripts\ps4\device\ps4_ftp.py rmdir $PS4 /data/dg_probe --anonymous --json
```

Expected console evidence (all **PENDING** until observed):

```text
probe: schema=dgps4.probe.v1
probe: mode=device platform=ps4-orbis device_backends=1 skip_video=0
audio: open=true running=true sampleRate=48000 channels=2 deviceErrors=0 callbacks=... blocks_submitted=... frames_rendered=... device_errors=0 media_frames=...
pad: RESULT PASS mapping=automated physical_mapping=manual polls=3 fresh_frames=3 ...
video: RESULT PASS width=1280 height=720 uploads=4 uploaded_frames=4 upload_failures=0 ...
cleanup: RESULT PASS audio_closed=1 pad_closed=1 video_closed=1
probe: RESULT PASS
```

`probe_run.py parse` exits `0` only for `hardware-pass` (`mode=device`,
`device_backends=true`, non-host platform, internally consistent pass markers); `2` for
`hardware-fail` or invalid/tampered reports; `3` for host offline/refusal output. `ingest` only
writes canonical probe lines to `<run-dir>/logs/probe.log` for genuine hardware evidence and
returns `0`/`2`/`3` matching pass/fail/non-evidence. Video evidence additionally requires a valid
`captures/video*.png|jpg`; `pad: RESULT PASS` covers automated mapping only, so complete the
manual physical DS4 mapping checklist in section 5.5 before treating the pad subsystem as fully
signed off. Record the probe result and raw evidence hashes in the task report only after a real
console run; do not mark section 12 hardware rows PASS from host output.

## Public references

Accessed 2026-12-29:

* `GoldHEN/GoldHEN` README (features and ports 2121/9090/3232):
  <https://github.com/GoldHEN/GoldHEN>
* `GoldHEN/GoldHEN` releases (v2.4b18, 2024-10-28) and CHANGELOG:
  <https://github.com/GoldHEN/GoldHEN/releases>,
  <https://github.com/GoldHEN/GoldHEN/blob/master/CHANGELOG.md>
* `hippie68/hippie68.github.io` payload list and browser BinLoader usage
  (GoldHEN 2.4b18.8 notes, port 9090 HTTP `/status` and `POST /`, alt FTP 1337):
  <https://github.com/hippie68/hippie68.github.io>,
  <https://raw.githubusercontent.com/hippie68/hippie68.github.io/main/900/index.html>,
  <https://raw.githubusercontent.com/hippie68/hippie68.github.io/main/900/payloads.js>
* `GoldHEN/ps4debug` README (firmware list, v1.1.19):
  <https://github.com/GoldHEN/ps4debug>
* `jogolden/ps4debug` protocol/server source (port 744, broadcast 1010,
  `PACKET_MAGIC 0xFFAABBCC`, `CMD_VERSION`, `CMD_CONSOLE_NOTIFY`, console.c):
  <https://github.com/jogolden/ps4debug/tree/master/debugger>
* `hiya1985/ps-homebrew-dashboard` public comments on Klog port 3232 and
  capture paths `/user/av_contents/...` (third-party public client):
  <https://github.com/hiya1985/ps-homebrew-dashboard>
* `valentinbreiz/PS4-Payload-Sender` (raw TCP payload sending example):
  <https://github.com/valentinbreiz/PS4-Payload-Sender>
* `justhagi11/PS4-Payload-Sender-CLI` (raw TCP payload sending example):
  <https://github.com/justhagi11/PS4-Payload-Sender-CLI>
