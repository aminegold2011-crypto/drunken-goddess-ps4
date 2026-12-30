# PS4 emulator feasibility and hardware-validation harness (p68)

Status: **host feasibility recorded; hardware run PENDING (no PS4 console was
available)**. Emulator runs below are host-side feasibility evidence only and
are never PS4 hardware evidence. Every emulator result carries
`hardware_evidence: false`; no console pass marker was fabricated.

Related documents: [device_testing.md](device_testing.md) (full device test
plan and marker catalog), [device_run_checklist.md](device_run_checklist.md)
(run template), [release_signoff.md](release_signoff.md) (gate definitions),
and [`scripts/ps4/device/README.md`](../../scripts/ps4/device/README.md)
(helper CLI reference).

## 1. Host environment tested

Collected by `scripts/ps4/device/emulator_probe.py host` on 2026-12-30 (raw
JSON: `analysis/ps4/emu_feasibility/host_probe.json`):

| Fact | Value |
| --- | --- |
| OS | Windows Server 2022, build 10.0.20348 (`Windows-2022Server-10.0.20348-SP0`) |
| CPU | 4 logical CPUs (Hyper-V VM on AMD EPYC 7763; probe reports `AMD64 Family 25 Model 1 Stepping 1`) |
| RAM | 15.99 GB |
| Display adapter | `Microsoft Hyper-V Video`, driver 10.0.20348.1 (no hardware GPU passthrough) |
| System Vulkan ICD | none before test setup |
| Test Vulkan ICD | Mesa 26.3.3 lavapipe registered at `HKLM\SOFTWARE\Khronos\Vulkan\Drivers` (`lvp_icd.x86_64.json=0`) |
| `vulkaninfo --summary` | Vulkan Instance 1.4.370; one `PHYSICAL_DEVICE_TYPE_CPU` device `llvmpipe (LLVM 23.1.8, 256 bits)`, API 1.4.363, driver 26.3.3, `VK_KHR_win32_surface` present |
| Local Linux runtime | none: no WSL distribution, Docker daemon is Windows-containers only, `gh` unauthenticated |
| Console session | interactive RDP session available (required for windowed emulators) |

The Vulkan summary log is
`analysis/ps4/emu_feasibility/raw_logs/vulkaninfo_lavapipe_summary.txt`.
The probe's `display_env.SESSIONNAME` was empty when run through the tool
service; the emulators did open windows/swapchains from the active desktop
session (shadPS4 reached swapchain creation before failing on present).

## 2. Emulator requirement matrix

| Emulator | Host requirement | Result on this RDP VM | Real-console/hardware relevance |
| --- | --- | --- | --- |
| **fpPS4 v0.0.1** (upstream release binary) | Windows x64; DirectX `xinput1_3.dll`; OpenGL/Vulkan via `vulkan-1.dll`; app folder + extracted/dumped ELF | **Blocked on guest import:** boots to `platform_ready`, then hangs on unimplemented `libkernel:25A86C9E1E0A2A48:madvise`. `/temp0` mkdir returns `EACCES (0x8002000D)`. | None; host feasibility only |
| **fpPS4 trunk `04cefd4`** (2024-10-01, built locally with Lazarus 3.6 / FPC 3.2.2) | Same; built natively from source | **Blocked on same import:** identical `madvise` hang. Usage/CLI exits 0. | None; confirms v0.0.1 hang is not fixed in last trunk |
| **fpPS4 trunk + local diagnostic `madvise` no-op stub** | Same; experimental 2-file patch | **Boots to interactive on software renderer:** `interactive_ready`/`startup_complete`, 1280x720 software renderer, 6 `FRAME_STATS` in 50 s (300..1,800 frames), 3,300 frames in 75 s (~353-368 fps), audio `paDeviceUnavailable`, `/temp0` `EACCES`, no `RESULT PASS` markers. | **Experimental only**, not upstream, not a port deliverable and not hardware validation |
| **shadPS4 0.22.1.0 win64 pre-release** (`c8cca1063f9f821761dde6dbda08a19781f121de`) | Windows x64 or Linux; Vulkan 1.3+ GPU/ICD; Qt/windowing for present | **Host Vulkan swapchain blocked:** loads extracted `eboot.bin` and creates a lavapipe device (11,869 MiB budget), then PresentThread aborts at `vk_swapchain.cpp:144`: `Assertion Failed! Swapchain presentation failed: ErrorMemoryMapFailed` (exit `0x80000003`). `-g <pkg>` is not a PKG installer: `kern_execve failed for /app0/<pkg>: 8`, then the same swapchain abort. | A real GPU with proper Vulkan present support could unblock the host path; console evidence still requires a PS4 |

### 2.1 Exact attempts

All attempts used the v1.0 fake PKG
`IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` (2,554,134,528 bytes, SHA-256
`976f30c696a20faef6b45b78d9b17e6c00834aa4af8c2b644b5bab8095bd0467`), extracted
with OpenOrbis `PkgTool.Core.exe` to `pkg_extract_v1/uroot` (eboot
`eboot.bin`, 2,991,904 bytes, SHA-256
`6c87d559044c25bc99a0ee08ecd9c04981b728c7f82e2a7782265fe80150d8d1`; runtime
mounts 2,633 asset entries from 10 dgpack files).

| # | Tool / subject | Timeout | Classification | Exit | Duration | Key output |
| -: | --- | ---: | --- | --- | ---: | --- |
| 1 | fpPS4 v0.0.1, no args | 10 s | `exited_ok` | `0x0` | 0.01 s | Usage/options, 671 B stdout |
| 2 | fpPS4 v0.0.1 + eboot (initial batch) | 25 s | `nonzero_exit` | `0xE0465043` | 0.05 s | Transient early exit before `mapCodeInit`; retry below succeeded |
| 3 | fpPS4 v0.0.1 + eboot (retry) | 15 s | `blocked_unimplemented_import_hang` | `0x1` (after terminate) | 15.00 s | `process_start`, `platform_ready`, then `nop nid:libkernel:25A86C9E1E0A2A48:madvise`; `/temp0` EACCES |
| 4 | fpPS4 trunk, no args | 10 s | `exited_ok` | `0x0` | 0.05 s | Usage, 1,014 B stdout |
| 5 | fpPS4 trunk + eboot | 25 s | `blocked_unimplemented_import_hang` | `0x1` (after terminate) | 25.00 s | Same `madvise` hang; `/temp0` EACCES |
| 6 | fpPS4 diagnostic + eboot | 50 s | `booted_interactive_timeout` | `0x1` (after terminate) | 50.19 s | `interactive_ready` + `startup_complete`; 6 `FRAME_STATS`; audio unavailable; `/temp0` EACCES; no RESULT markers |
| 7 | shadPS4 `--help` | 10 s | `exited_ok` | `0x0` | 0.03 s | CLI help (`-g/--game` path or ID) |
| 8 | shadPS4 `-g <extracted folder>` | 20 s | `crash_assertion` | `0x80000003` | 0.62 s | Loads `eboot.bin`, creates device on llvmpipe, then swapchain `ErrorMemoryMapFailed` assertion |
| 9 | shadPS4 `-g <v1.0 .pkg>` | 20 s | `crash_assertion` | `0x0` | 0.51 s | `kern_execve failed ...: 8`, then the same swapchain assertion; shadPS4 catches it and exits 0 |

Observed details for the strongest result (attempt 6):

* Telemetry milestones in order: `process_start`, `platform_ready` (t=0),
  `package_ready` (t=13,593 ms), `title_ready`, `interactive_ready`,
  `startup_complete` (all at t=13,593 ms); asset mount took ~12-13.6 s.
* Renderer line: `render: renderer backend=software size=1280x720`.
* `FRAME_STATS` lines in the 50 s probe: 300, 600, 900, 1,200, 1,500, 1,800
  frames; `mean_ms` 3.2-3.6, reported fps 280-311 in that window. An earlier
  manual 75 s run reached 3,300 frames (`fps=353.18`, `over_budget=293`).
* Audio: `Pa_GetErrorText:paDeviceUnavailable:Device unavailable` (no audio
  device in the VM).
* `/temp0` mkdir fails `0x8002000D (EACCES)`; telemetry falls back to echoing
  on stderr/TTY.
* Video: `no prepared movie manifest found under /app0; video service idle`.
* **No canonical pass markers** (`first-light: RESULT PASS`, `ui_2d: RESULT
  PASS`, `video: RESULT PASS`, etc.) were observed. No screenshot/pixel output
  was verified.

### 2.2 Diagnostic `madvise` patch (experimental, not upstream)

Stock fpPS4 lacks `libkernel:madvise` (NID `25A86C9E1E0A2A48`). To determine
whether that import alone blocked the v1.0 eboot, a local diagnostic build was
made:

* `kernel/ps4_map_mm.pas`: add `ps4_madvise` that logs `[DIAG]:madvise ...`
  and returns 0.
* `kernel/ps4_libkernel.pas`: register
  `lib^.set_proc($25A86C9E1E0A2A48,@ps4_madvise)`.
* `tag.inc`: set build tag to `'04cefd4'`.

Patch: `analysis/ps4/emu_feasibility/raw_logs/fpps4_diag_madvise.patch`.
Binary SHA-256:
`08ee56b008a3a0c5807dcd2ee055d798b02a9e74c3bf0a395f2d4ccdbea59d45`.
This is strictly a diagnostic probe. A faithful `madvise` implementation still
needs to be designed and verified before fpPS4 could be considered a usable
development emulator; it cannot produce PS4 hardware validation.

### 2.3 Evidence files

* `analysis/ps4/emu_feasibility/attempts.json` - machine-readable matrix
  (`dgps4.emulator_feasibility_attempts.v1`), tool/subject hashes, exact argv,
  hashes of stdout/stderr per attempt, Linux CI hypothesis.
* `analysis/ps4/emu_feasibility/probe_results/*.result.json` -
  `dgps4.emulator_run_probe.v1` JSON for each attempt.
* `analysis/ps4/emu_feasibility/raw_logs/` - selected raw stdout/stderr logs
  (largest 21 KB), diagnostic patch, vulkaninfo summary.
* `analysis/ps4/emu_feasibility/fpps4_trunk_build_tail.txt`,
  `fpps4_diag_build_tail.txt` - build tails; full local logs (448,819 B and
  88,114 B) remain in `C:\dgps4-cache\p68\logs` with SHA-256 recorded in
  `attempts.json`.
* `analysis/ps4/emu_feasibility/selftest/` - offline test outputs.

No emulator binaries, game files, or large logs are committed.

## 3. Linux CI feasibility (unverified hypothesis)

No Linux runtime was available on this VM, so **no Linux CI run was
attempted**. A hosted Ubuntu runner is unlikely to help without a display and
Vulkan software stack; a container on a Linux host is testable later:

* Install `vulkan-tools mesa-vulkan-drivers xvfb` (lavapipe) or provide a real
  Vulkan GPU; shadPS4 Linux also needs its Qt/windowing runtime libraries.
* shadPS4 has Linux builds; fpPS4 has no official Linux release (Wine not
  attempted).
* Candidate probe command:
  `xvfb-run -a -s '-screen 0 1280x720x24' ./shadPS4 -g /app0`.
* Even if shadPS4 reaches interactive under Xvfb+lavapipe, the result is host
  emulator feasibility evidence, never hardware validation. Do not gate
  release signoff on emulator output.

## 4. Hardware-validation harness

### 4.1 What was added

| File | Purpose |
| --- | --- |
| `scripts/ps4/device/emulator_probe.py` | `host` (GPU/Vulkan/host fingerprint + suitability), `run` (timeout-bounded emulator runner with `.out`/`.err`/`.result.json`, markers, signals, classification, `hardware_evidence: false`), `selftest` |
| `scripts/ps4/device/hw_run.py` | GoldHEN/device workflow wrapper: `preflight`, `stage-pkg`, `mark`, `capture`, `finalize`, one-command `goldhen`, `selftest`; every subcommand supports `--dry-run` |
| `scripts/ps4/device/harness_selftest.py` | Offline loopback + synthetic tests for the new wrapper using `selftest.py` mocks (mock FTP, loader HTTP, Klog TCP sink, ps4debug) |
| `scripts/ps4/device/README.md` | Adds the new tools, workflow commands and exit codes |

Existing helpers are reused unchanged: `device_run.py` (run init, evaluate,
signoff), `evidence_manifest.py`, `ps4_probe.py`, `ps4_payload.py`,
`ps4_ftp.py`, `ps4_log_capture.py`, `ps4debug_probe.py`, and the original
`selftest.py`.

### 4.2 Console prerequisites (confirm on the real console)

From `docs/ps4/device_testing.md`, confirmed before a run:

1. Console owned/authorized, recovery route known, update-block enabled;
   isolated/trusted LAN only (never expose FTP/PayLoader/Klog/ps4debug to the
   Internet).
2. Record exact firmware, exploit entry, GoldHEN build, loader protocol mode,
   display/capture route, and save root.
3. GoldHEN services enabled: FTP `2121` (default login often anonymous -
   confirm), PayLoader/BinLoader `9090`, Klog `3232`.
4. `ps4debug` is a separate payload on TCP `744`; it is optional (only needed
   for on-screen notification markers) and firmware-dependent.
5. Share screenshot/video capture enabled ("Never Disable Screenshot" in
   GoldHEN); storage layout under `/user/av_contents/{photo,video}/...`.
6. PKG installed via Package Installer or XMB; or approved ELF launch route.
   `hw_run.py stage-pkg` only uploads the PKG to the console; it does not
   install it.

### 4.3 One-command GoldHEN workflow

Replace `<CONSOLE_IP>` with the console's LAN IP. Keep the run directory
**outside git** (for example `C:\dgps4-cache\device-evidence\run1`) because it
contains raw screenshots/logs.

```powershell
# 0. Offline sanity, once per workstation
python scripts\ps4\device\selftest.py
python scripts\ps4\device\harness_selftest.py

# 1. Preflight only (optional; creates run_record.json and probes ports/loader)
python scripts\ps4\device\hw_run.py preflight <CONSOLE_IP> `
  --run-dir C:\dgps4-cache\device-evidence\run1 --run-id run1 --json
# Add --user ps4 --password-env PS4_FTP_PASS (and set the env var) if FTP is
# not anonymous. Never pass a password as a CLI argument.

# 2. Stage the PKG (does NOT install it; install on console before launch)
python scripts\ps4\device\hw_run.py stage-pkg <CONSOLE_IP> `
  C:\path\to\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg `
  --remote-path /data/pkg/IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg `
  --run-dir C:\dgps4-cache\device-evidence\run1 --anonymous --json

# 3. One command: preflight -> capture window -> manifest/verify/evaluate/signoff/archive
#    During the capture window launch the app on the console and press Share
#    to take a screenshot. Klog capture starts before the window opens.
python scripts\ps4\device\hw_run.py goldhen <CONSOLE_IP> `
  --run-dir C:\dgps4-cache\device-evidence\run1 --run-id run1 `
  --anonymous --seconds 120 --media photo --canonical-name boot_title.png `
  --notify-marker "DGPS4 run1 capture" `
  --archive C:\dgps4-cache\device-evidence\run1-evidence.zip --json
```

Notes:

* Omit `--notify-marker` (and add `--probe-ports 2121,9090,3232` if desired)
  when ps4debug is not loaded. `goldhen` preflight succeeds if at least one
  probed port is reachable; loader `/status` is recorded but not gating.
* `--pkg` can be added to `goldhen` to stage during the command, but package
  installation is manual and would consume the capture window; prefer
  separate `stage-pkg` + install first.
* `--canonical-name` must be a plain basename; the pulled capture is renamed
  inside `<run-dir>/captures/`. Other capture names (for example
  `gnm_firstlight.png`, `ui_2d.png`, `video.mp4`) can be collected in later
  `capture` runs.
* `--media photo|video|any|none` pulls the newest capture of that kind from
  `/user/av_contents` via FTP (recursive depth 4, max 5,000 entries). A missing
  capture is recorded in `capture_summary.json` as `no_capture` and does not
  fail the capture step; it leaves capture-dependent subsystems pending.
* Do **not** pass `--skip-klog` with `goldhen` if the capture window is needed;
  with Klog skipped the capture step does not wait before pulling media.

### 4.4 Step-by-step fallback (or adding captures to an existing run)

```powershell
# Capture Klog while launching the app (bounded: --seconds, --idle-timeout or --max-bytes)
python scripts\ps4\device\hw_run.py capture <CONSOLE_IP> `
  --run-dir C:\dgps4-cache\device-evidence\run1 --run-id run1 `
  --seconds 90 --media photo --canonical-name ui_2d.png --anonymous --json
# Optional on-screen marker at any point (appends to <run-dir>/markers.jsonl)
python scripts\ps4\device\hw_run.py mark <CONSOLE_IP> `
  --run-dir C:\dgps4-cache\device-evidence\run1 --text "DGPS4 run1 marker" --json

# Finalize: manifest + verify + evaluate + signoff + optional deterministic archive
python scripts\ps4\device\hw_run.py finalize C:\dgps4-cache\device-evidence\run1 `
  --run-id run1 --archive C:\dgps4-cache\device-evidence\run1-evidence.zip --json
```

`finalize` sequence and guarantees:

1. `evidence_manifest.py <run-dir> --run-id <id> [--note]` hashes all files
   and writes `evidence_manifest.json`; the manifest hash is printed.
2. `evidence_manifest.py <run-dir> --verify --json` must report `ok: true`.
3. `device_run.py evaluate <run-dir> --require-manifest [--strict-frames]
   --json` classifies the 10 subsystems from real captured logs/captures only.
4. `device_run.py signoff <run-dir> --out signoff.md` writes the markdown gate
   table.
5. If `--archive` is given, a deterministic zip is written **outside** the run
   directory: entries sorted by POSIX relative path, fixed timestamp
   1980-01-01 00:00:00, mode 0644, deflate level 9. Re-running on identical
   contents yields identical bytes/SHA-256 on the same Python/zlib. Extracting
   the archive and running `evidence_manifest.py --verify` succeeds because
   manifest control files (for example `signoff.md`) are excluded by the
   manifest tool.

### 4.5 Exit codes and gate semantics

| Command | Exit codes |
| --- | --- |
| `emulator_probe.py host` | `0` probe completed; `2` explicit `--vulkaninfo` missing/unusable; `1` usage |
| `emulator_probe.py run` | `0` attempt recorded (even if emulator crashed/timed out); `2` exe missing/launch failed; `1` usage/IO |
| `emulator_probe.py selftest` | `0` all checks passed; `1` failed |
| `hw_run.py preflight` | `0` at least one probed port open + run dir initialized; `2` no reachable ports or init-run failed; `1` validation |
| `hw_run.py stage-pkg` | `0` FTP put succeeded; `2` upload failed or run dir uninitialized; `1` validation |
| `hw_run.py mark` | `0` notify accepted; `2` ps4debug failure; `1` validation |
| `hw_run.py capture` | `0` Klog + media + optional marker steps succeeded (no capture found is allowed); `2` capture/notify failed or run dir uninitialized; `1` validation |
| `hw_run.py finalize` | evaluator gate code: `0` pass, `3` pending (mapped to `0` with `--allow-pending`), `2` fail/helper error; `1` validation (for example archive inside run dir) |
| `hw_run.py goldhen` | finalize gate code on success; `2` if preflight/stage/capture fails; `1` validation |
| `harness_selftest.py` / `hw_run.py selftest` | `0` all checks passed; `1` failed |

Pending (`3`) is expected until all ten subsystems have real console evidence.
`signoff.md` is written for pending/fail states as well; do not treat it as a
hardware pass unless `overall=pass`.

### 4.6 Offline verification (already run)

* `python scripts\ps4\device\selftest.py` - **90/90 checks passed** (includes
  ASCII/syntax and secret-literal scan over all `scripts/ps4/device/*.py`).
* `python scripts\ps4\device\emulator_probe.py selftest` - **16/16 checks
  passed** (synthetic child processes: usage exit, madvise hang, assertion
  crash with exit 3 and exit 0, interactive boot under timeout, markers,
  dry-run, missing exe, vulkaninfo parser, host shape, ASCII).
* `python scripts\ps4\device\harness_selftest.py` - **31/31 checks passed**
  against loopback mock FTP/loader/Klog/ps4debug: preflight live/dry-run,
  existing run-dir ID mismatch rejection, canonical-name path traversal
  rejection, marker notify, stage-pkg upload, full `goldhen` run with Klog
  bytes captured exactly, screenshot pulled and renamed, `markers.jsonl`,
  staging record, manifest verify, archive deterministic fixed metadata +
  extracted verify, gate exit propagation (`pending` -> 3 without
  `--allow-pending`, 0 with), archive-inside-run-dir rejection, deterministic
  zip reproducibility.
* Logs: `analysis/ps4/emu_feasibility/selftest/`.

### 4.7 Security and evidence hygiene

* No password is accepted on the command line by these scripts; FTP uses
  `--anonymous` or `--user` + password from the environment variable named by
  `--password-env` (default `PS4_FTP_PASS`). Credentials are never printed or
  written to run evidence.
* Keep raw evidence and screenshots/videos outside git (`*.log` is ignored by
  git, but captured media is not for commit). Commit only text summaries and
  hashes.
* Do not put real console IPs, serial numbers, MAC addresses, account names or
  tokens into committed files; use test-net placeholders (`192.0.2.10`) in
  docs.
* `hw_run.py` never invents pass markers: markers in the evaluator are read
  only from captured console logs/captures. Emulator probe classifications are
  host feasibility only.

## 5. What remains PENDING and exact next commands

**No PS4 hardware gate has passed.** Everything below requires a real GoldHEN
console:

1. Confirm the prerequisites in section 4.2 and record them in
   `docs/ps4/device_run_checklist.md` (copy kept with the evidence outside
   git).
2. Run offline tests on the workstation:
   `python scripts\ps4\device\selftest.py` and
   `python scripts\ps4\device\harness_selftest.py`.
3. Preflight the console:
   `python scripts\ps4\device\hw_run.py preflight <CONSOLE_IP> --run-dir C:\dgps4-cache\device-evidence\run1 --run-id run1 --json`
   (Use `SET PS4_FTP_PASS=...` + `--user <ftp-user>` in place of `--anonymous`
   only if the console requires login.)
4. Stage and install the PKG, then run the one-command capture in section 4.3
   with `--seconds 120` and take a Share screenshot during the window.
5. If captures/markers arrive across multiple captures, repeat
   `hw_run.py capture` and then `hw_run.py finalize`; inspect
   `<run-dir>/signoff.md` and `<run-dir>/capture_summary.json`.
6. For each subsystem still `pending`, collect the specific evidence required
   by `docs/ps4/device_testing.md` (`first-light: RESULT PASS`,
   `ui_2d: RESULT PASS`, audio telemetry keys, `video/pad/saves/
   console_commands/cleanup: RESULT PASS`, `probe: RESULT PASS`) from device
   runs only, then re-run `finalize`.
7. Only after real console evidence exists should the hardware gate be
   reported as pass; attach the manifest hash, archive hash and signoff.

Host blockers and unblock steps:

* **fpPS4 stock:** implement a real `libkernel:madvise` (NID
  `25A86C9E1E0A2A48`) and fix `/temp0` directory permissions in fpPS4 or launch
  with a guest-writable root; rebuild and retest. The local no-op stub already
  showed the title reaches `interactive_ready`.
* **shadPS4 on this RDP:** requires a Vulkan device whose swapchain present
  does not fail with `ErrorMemoryMapFailed` (real/virtual GPU with a working
  display driver, or a different present path). A Linux host with real GPU or
  Xvfb+lavapipe is the next environment to test; no Linux run has been done.
* **Real console run:** blocked only on hardware access and authorized GoldHEN
  setup; scripts and offline tests are ready.

## 6. Evidence index

* `analysis/ps4/emu_feasibility/README.md` - human-readable attempt narrative
* `analysis/ps4/emu_feasibility/attempts.json` - machine-readable matrix
* `analysis/ps4/emu_feasibility/host_probe.json` - host fingerprint
* `analysis/ps4/emu_feasibility/probe_results/` - 9 probe result JSONs
* `analysis/ps4/emu_feasibility/raw_logs/` - selected raw logs/patch/vulkaninfo
* `analysis/ps4/emu_feasibility/selftest/` - offline test outputs
* `reports/tasks/p68.md` - task report and verification transcript
