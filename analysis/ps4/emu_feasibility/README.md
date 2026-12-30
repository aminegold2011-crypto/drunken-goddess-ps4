# PS4 emulator feasibility evidence (host-only, p68)

This directory holds the small, text-only evidence for the p68 emulator
feasibility attempts. **None of this is PS4 hardware evidence.** Every result
here is host-side emulator feasibility data with `hardware_evidence: false`.
The authoritative machine-readable matrix is `attempts.json`; the full
narrative and runbook live in `docs/ps4/emulator_and_hw_harness.md`.

## Host under test (2026-12-30)

* Windows Server 2022 (`Windows-2022Server-10.0.20348-SP0`), 4 logical CPUs
  (AMD EPYC 7763 exposed as `AMD64 Family 25 Model 1 Stepping 1`), 15.99 GB RAM.
* No hardware Vulkan GPU: `Win32_VideoController` reports only
  `Microsoft Hyper-V Video` (driver 10.0.20348.1). There is no system Vulkan
  ICD; Mesa 26.3.3 lavapipe (`lvp_icd.x86_64.json`) was registered through
  `HKLM\SOFTWARE\Khronos\Vulkan\Drivers`.
* `vulkaninfo --summary` (Vulkan Instance 1.4.370) reports one
  `PHYSICAL_DEVICE_TYPE_CPU` device: `llvmpipe (LLVM 23.1.8, 256 bits)`,
  API 1.4.363, Mesa 26.3.3. Raw log: `raw_logs/vulkaninfo_lavapipe_summary.txt`.
* Host fingerprint JSON: `host_probe.json` (`dgps4.emulator_host_probe.v1`).

## Inputs

| Input | Bytes | SHA-256 |
| --- | ---: | --- |
| v1.0 fake PKG `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` | 2,554,134,528 | `976f30c696a20faef6b45b78d9b17e6c00834aa4af8c2b644b5bab8095bd0467` |
| Extracted `eboot.bin` (`pkg_extract_v1/uroot/eboot.bin`) | 2,991,904 | `6c87d559044c25bc99a0ee08ecd9c04981b728c7f82e2a7782265fe80150d8d1` |
| Extractable `uroot` tree | n/a | Runtime mounts 2,633 asset entries from 10 dgpack files; extracted tree also has 85 `.mp4` files (kept outside git) |

## Tools tested

| Tool | Bytes | SHA-256 | Provenance |
| --- | ---: | --- | --- |
| fpPS4 v0.0.1 `fpPS4.exe` | 10,819,584 | `ba25f9b0b410037e9aa1d43ec25450b6ad7ec43582ddb8a45974c3b88b28d8a5` | Upstream v0.0.1 release binary |
| fpPS4 trunk `fpPS4.exe` | 10,768,384 | `fb2bfad21a0e5a2f0e0d7c6d59da05a21a843aa70e8899ab80572c6ebdea0b32` | Built locally with Lazarus 3.6 / FPC 3.2.2 from source HEAD `04cefd43e6fddd1ab033e7980cd356d14c964905` (2024-10-01), `tag.inc` set to `04cefd4` |
| `fpPS4-diag-madvise.exe` | 10,768,384 | `08ee56b008a3a0c5807dcd2ee055d798b02a9e74c3bf0a395f2d4ccdbea59d45` | **Experimental local diagnostic** build of the trunk with a no-op `madvise` stub (`raw_logs/fpps4_diag_madvise.patch`). Not upstream, not a port deliverable, not hardware validation. |
| shadPS4 0.22.1.0 `shadPS4.exe` | 64,709,120 | `766ad65b81631d03d86c39f0634eb6e036b24c2d03c67f664536f9cf4e220be3` | Upstream win64 pre-release c8cca1063f9f821761dde6dbda08a19781f121de |

Build summaries: `fpps4_trunk_build_tail.txt` (full local log 448,819 bytes,
SHA-256 `01a11b93...`, 3,415 lines, 286,882 lines compiled) and
`fpps4_diag_build_tail.txt` (full local log 88,114 bytes, 12683 lines
compiled). No game binaries or emulator binaries are committed here.

## Attempt matrix

Run with `scripts/ps4/device/emulator_probe.py run` (timeout-bounded, records
raw stdout/stderr hashes and classifies output). Raw probe results are in
`probe_results/`; selected raw logs in `raw_logs/`.

| # | Tool / subject | Timeout | Result | Key observations |
| -: | --- | ---: | --- | --- |
| 1 | fpPS4 v0.0.1, no args | 10 s | `exited_ok`, exit `0x0`, 0.01 s | Prints usage/CLI flags (`-e`, `-f`, `-p`, `-s`, `-h`). |
| 2 | fpPS4 v0.0.1 + v1.0 eboot (initial batch) | 25 s | `nonzero_exit`, exit `0xE0465043`, 0.05 s | Transient early exit before `mapCodeInit`; no stderr. |
| 3 | fpPS4 v0.0.1 + v1.0 eboot (retry) | 15 s | `blocked_unimplemented_import_hang`, killed at 15.00 s (exit `0x1`) | Telemetry reaches `process_start` and `platform_ready`; hangs on `nop nid:libkernel:25A86C9E1E0A2A48:madvise`. Also `/temp0` mkdir `EACCES` (`0x8002000D`). Matches the earlier manual attempt (`e9aa807f...` stdout hash). |
| 4 | fpPS4 trunk `04cefd4`, no args | 10 s | `exited_ok`, exit `0x0`, 0.05 s | Prints usage. |
| 5 | fpPS4 trunk `04cefd4` + v1.0 eboot | 25 s | `blocked_unimplemented_import_hang`, killed at 25.00 s | Same hang on `libkernel:25A86C9E1E0A2A48:madvise`; `/temp0` mkdir `EACCES`. |
| 6 | **Experimental** `fpPS4-diag-madvise.exe` + v1.0 eboot | 50 s | `booted_interactive_timeout`, killed at 50.19 s | No-op `madvise` diagnostic stub lets the guest pass the import: reaches `package_ready`, `title_ready`, `interactive_ready`, `startup_complete`; software renderer `1280x720`; 6 `FRAME_STATS` lines (300 to 1,800 frames, ~280-311 fps); audio `paDeviceUnavailable`; `/temp0` `EACCES`; no `RESULT PASS` markers. Extended 75 s manual run reached 3,300 frames (~353-368 fps). |
| 7 | shadPS4 0.22.1.0, `--help` | 10 s | `exited_ok`, exit `0x0`, 0.03 s | CLI accepts `-g/--game` path or ID; no PKG install subcommand. |
| 8 | shadPS4 0.22.1.0, `-g <extracted v1.0 folder>` | 20 s | `crash_assertion`, exit `0x80000003`, 0.62 s | Loads module `eboot.bin` into memory (`LoadSelfImage`), creates Vulkan device on lavapipe (GPU budget 11,869 MiB), then PresentThread aborts at `vk_swapchain.cpp:144` with `Assertion Failed! Swapchain presentation failed: ErrorMemoryMapFailed`. Setting `GPU.null_gpu=true` / Fifo present did not bypass it. |
| 9 | shadPS4 0.22.1.0, `-g <v1.0 .pkg>` | 20 s | `crash_assertion`, exit `0x0`, 0.51 s | `-g` treats the PKG as a game path: `kern_execve failed for /app0/<pkg>: 8`, then the same swapchain assertion. shadPS4 catches the assertion and exits 0; the probe still classifies it as `crash_assertion`. Direct PKG launch is not supported this way. |

Hashes of every attempt's stdout/stderr are in `attempts.json`; the raw files
copied here are byte-identical to those recorded hashes.

### What this means (confidence)

* **Confirmed:** On this GPU-less Windows RDP VM, stock fpPS4 v0.0.1 and trunk
  (2024-10-01) both stop on an unimplemented `libkernel` `madvise` import. A
  local no-op diagnostic stub (`madvise -> 0`) is sufficient to let the v1.0
  PS4 ELF reach `interactive_ready` and render loop frames on the software
  fallback renderer. This is strong feasibility evidence that the fake PKG/ELF
  is structurally loadable by fpPS4, **not** a playable build: audio device is
  unavailable, `/temp0` is not writable, no screenshots/video were inspected,
  and no device `RESULT PASS` markers were emitted.
* **Confirmed:** shadPS4 0.22.1.0 on this VM reaches Vulkan device creation on
  lavapipe and loads the extracted `eboot.bin`, but its present thread
  aborts with `ErrorMemoryMapFailed` before any guest frame. No hardware GPU or
  Vulkan swapchain support exists here; this is a host environment blocker, not
  evidence that shadPS4 cannot run the game on a real GPU.
* **Hypothesis / unverified:** Linux CI (Ubuntu runner with Xvfb + lavapipe or
  a real GPU) might run shadPS4 or fpPS4 variants, but no Linux runtime was
  available locally (no WSL distribution; Docker daemon is Windows-containers
  only; `gh` unauthenticated), so no Linux run was executed. Exact candidate
  commands are recorded in `attempts.json` under `linux_ci`.
* **Not executed / pending:** Any real GoldHEN PS4 run. The hardware harness
  (`scripts/ps4/device/hw_run.py`) is offline-tested only; console gates remain
  PENDING until executed on hardware.

## Reproduce

From the repo root (paths outside git are local cache paths):

```powershell
# Host fingerprint (optional --vulkaninfo PATH)
python scripts/ps4/device/emulator_probe.py host `
  --vulkaninfo C:\dgps4-cache\p68\tools\vulkanrt\VulkanRT-X64-1.4.370.0-Components\x64\vulkaninfo.exe `
  --json --out C:\dgps4-cache\p68\logs\host_probe.json

# Stock fpPS4 on the extracted v1.0 folder
python scripts/ps4/device/emulator_probe.py run `
  --exe C:\dgps4-cache\p68\tools\fpPS4-trunk\fpPS4.exe `
  --cwd C:\dgps4-cache\p68\tools\fpPS4-trunk `
  --out-dir C:\dgps4-cache\p68\logs\probe_runs --label fpps4_trunk_v1_elf --timeout 25 --json -- `
  -e C:\dgps4-cache\p68\pkg_extract_v1\uroot\eboot.bin `
  -f C:\dgps4-cache\p68\pkg_extract_v1\uroot `
  -s C:\dgps4-cache\p68\savedata_probe_trunk

# shadPS4 on the extracted folder
python scripts/ps4/device/emulator_probe.py run `
  --exe C:\dgps4-cache\p68\tools\shadPS4\shadPS4.exe `
  --cwd C:\dgps4-cache\p68\tools\shadPS4 `
  --out-dir C:\dgps4-cache\p68\logs\probe_runs --label shadps4_v1_folder --timeout 20 --json -- `
  -g C:\dgps4-cache\p68\pkg_extract_v1\uroot
```

`emulator_probe.py run` exits 0 whenever the attempt was recorded (even if the
emulator crashed or timed out); 2 means the executable was missing/failed to
launch; 1 is a usage/IO error. It never emits hardware evidence.
