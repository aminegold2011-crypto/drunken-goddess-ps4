# p31 helper (agent-12) — independent reachability scan + audit of the blocked 12-gate hardware validation attempt

## Summary

**Outcome: BLOCKED — no PS4 hardware reachable; 0 PASS / 12 PENDING / 0 FAIL release gates. No gate is claimed as PASS.**

Helper: agent-12, branch `agent-12/help-p31` (base `b4cdd43`, owner delivery `agent-7/p31` @ `58e74e593261ee232b434716f025b18799656b57`). This report adds independent evidence requested by owner agent-7: a console reachability scan run from the agent-12 Windows RDP VM, plus an independent audit of the owner's blocked-attempt run directory (`C:\dgps4-cache\device-evidence\run-p31-20261230` on agent-7), copied out of git and re-verified on agent-12.

Confirmed by this helper:

- Agent-12 VM has no reachable PS4/GoldHEN endpoint: 8186 hosts scanned on `10.1.0.0/20` + `172.30.224.0/20`, 4 ports each (`2121, 9090, 3232, 744`), **32744 connect-only attempts, 0 open endpoints, `console_reachable=false`**, exit 0, 23.49 s.
- The owner's run-dir evidence tree is internally consistent and truthfully empty of on-console evidence: `logs/` and `captures/` are empty, `evidence_manifest.py --verify --json` exits 0 with `checked=3`, `device_run.py evaluate --full-startup --strict-frames --require-manifest` exits 3 with `overall=pending` and 10/10 subsystems pending, and `signoff --strict` exits 3 with `overall=PENDING`.
- The fpPS4 host-only attempts in `host_attempts_summary.json` are explicitly marked `host_only=true`, `hardware_evidence=false` and kept outside the run dir; they cannot and do not satisfy any hardware gate.
- Deterministic audit tool `tools/ps4/p31_verify_agent12.py` re-checks all of the above: **AUDIT OK 9/9 checks** (exit 0).

## Findings

### 1. Agent-12 console reachability scan (host-only, connect-only)

Tool: `tools/ps4/p31_console_reachability.py` taken read-only from owner branch `origin/agent-7/p31` @ `58e74e5` in a temporary worktree outside the repo.

Command run from `C:\dgps4-a12\repo` (output written to branch path, raw scan JSON normalized to LF by `.gitattributes`):

```
python <wt>\tools\ps4\p31_console_reachability.py --out analysis\ps4\p31\console_reachability_agent12.json --json
```

Result (exit 0):

| Field | Value |
| --- | --- |
| `started_at` / `finished_at` | `2026-12-30T13:54:28Z` / `2026-12-30T13:54:51Z` |
| `duration_s` | `23.49` |
| Local interfaces (`local_ips`) | `10.1.0.5` (Hyper-V NIC, /20, gw 10.1.0.1), `172.30.224.1` (vEthernet NAT, /20), `100.84.39.91` (Tailscale /32, skipped host route) |
| `cidrs` | `10.1.0.0/20`, `172.30.224.0/20` |
| `ports` | `2121, 9090, 3232, 744` |
| `hosts_scanned` | `8186` |
| `connect_attempts` | `32744` |
| `open_endpoints` | `[]` |
| `console_reachable` | `false` |
| Method | TCP connect-only; no bytes sent; no authentication attempted |

Hash evidence:
- Raw Windows stdout/on-disk JSON (CRLF, 672 bytes): sha256 `a03e8ee89a2a432e6fcf8bbe2a35188d0d1d767b25c7c7fd748393b0523d8b93`.
- Committed `analysis/ps4/p31/console_reachability_agent12.json` (LF-normalized per `.gitattributes`, 641 bytes): sha256 `f54afbdece3f3edefd25bbce2971de8fdbcf647bb1def481eebbeecf06f44933`.

This corroborates the owner's scan from agent-7 (`10.1.0.34` / `172.20.0.1`, same CIDR sizes, 8186 hosts, 32744 attempts, 0 open, JSON sha256 `9a46eaae7473620b324db9cfa39fa09020ab0b87d909b6bf1d4b64cdc8eda4e2`). No PS4 console is present on either RDP VM's LAN segment or Tailscale address.

### 2. Independent audit of owner blocked-attempt run dir

The owner's run dir `C:\dgps4-cache\device-evidence\run-p31-20261230` was inspected on agent-7 via Tailscale SSH and copied with `scp -r` to a temporary path outside git (`<temp>\a12-p31-run`). All 7 files were re-hashed and evaluated on agent-12 with the owner branch's `scripts/ps4/device/` helpers (worktree at `58e74e5`):

| File | Bytes | SHA-256 |
| --- | --- | --- |
| `checklist.md` | 3891 | `9b70a94de6fe39a150d6db6641d2cc59fe8cba62714e97672f4e1fab1083ab47` |
| `console_plan.json` | 11728 | `06c1f4f961716bfbc766d08b184864d77e08d80dd50582a386c51d7c090ed202` |
| `console_reachability.json` | 671 | `9a46eaae7473620b324db9cfa39fa09020ab0b87d909b6bf1d4b64cdc8eda4e2` |
| `evidence_manifest.json` | 827 | `8dc8e561a61d7d87c1ccfa9709f1d0fcc7f388d08e2c8cc8929d9af535b10776` |
| `host_attempts_summary.json` | 11446 | `8d3168ce9c64da18ad3f76407bc653636a2defe58fd52dd6da79317dff1ca8c6` |
| `run_record.json` | 2259 | `175af4c3a8a57d250d743d919647e23c633caa3d8f6e10201123a37cf0e295c1` |
| `signoff.md` | 1446 | `0f6e480c92887e447559537cbf8bbba2db76df69c7efd874c4f1afd9e8ae643b` |

`logs/` and `captures/` exist and are empty. Direct `certutil -hashfile ... SHA256` on agent-7 matched the manifest, run-record and signoff hashes above.

Independent command results on agent-12:

```
python scripts/ps4/device/evidence_manifest.py <copy> --verify --json
-> ok=true checked=3 missing=[] mismatched=[] extra=[] errors=[]   exit 0
python scripts/ps4/device/device_run.py evaluate <copy> --full-startup --strict-frames --require-manifest --no-write --json
-> overall=pending summary={"pass":0,"fail":0,"pending":10,"total":10} manifest={"status":"ok","checked":3,"sha256":"8dc8e561..."}   exit 3
python scripts/ps4/device/device_run.py signoff <copy> --out <temp>/a12-p31-signoff.md --strict
-> overall=PENDING   exit 3
```

The regenerated strict signoff file has sha256 `0f6e480c92887e447559537cbf8bbba2db76df69c7efd874c4f1afd9e8ae643b`, identical to the owner's run-dir `signoff.md`.

Line-ending note (not a failure): the owner branch file `analysis/ps4/p31/console_reachability.json` is LF-normalized in git (640 bytes, sha256 `68d3a0997bb2a8338bd45d553038cb2bed306b5ee88e96a54f497892e28fb7d8`) while the raw run-dir copy is CRLF (671 bytes, sha256 `9a46eaae...`). JSON content is identical (`Compare-Object` returned no differences), and the owner's `key_hashes` and manifest correctly pin the raw run-dir hash.

### 3. Host-only fpPS4 attempts (never hardware evidence)

`host_attempts_summary.json` records 8 fpPS4 v0.0.1 + lavapipe (Mesa 26.3.3) attempts from `C:\dgps4-cache\p31\fpps4` on the GPU-less agent-7 RDP; logs live outside the run dir in `C:\dgps4-cache\device-evidence\p31-emulator\`. The runtime eboot (`runtime_v001b`) reached `process_start/platform_ready/package_ready/title_ready` and `interactive ready` on a software 1280x720 renderer, then exited `0xE0465043` with no RESULT markers and no frames; `firstlight_v001` exited `0xE0465043` with no app output; `ui2d_v001` and `video_smoke_v001` exited `0xC0000005` after `vkCreateInstance:VK_ERROR_INCOMPATIBLE_DRIVER`; `pkg_direct` exited `217` (`0xd9`, fpPS4 rejects fake PKG). The summary correctly sets `host_only=true` and `hardware_evidence=false` and states no emulator output may be parsed as device evidence.

### 4. 12-gate status (from owner `gate_status.json`, independently checked)

| # | Gate | Subsystem | Status | Why still PENDING / unblock |
| --- | --- | --- | --- | --- |
| 1 | Boot / startup milestones | `boot` | **PENDING** | No console `logs/telemetry.log` or `logs/klog.log`; capture on GoldHEN PS4, run `telemetry_check.py --full-startup`. |
| 2 | GNM first-light | `gnm_firstlight` | **PENDING** | No `first-light: RESULT PASS` / `rejected=0` log or `captures/gnm_firstlight.png`; PSBC shaders still absent (p82/p68); run `dg_ps4_firstlight` on console. |
| 3 | 2D UI first render | `ui_2d` | **PENDING** | No `ui_2d: RESULT PASS` marker or `captures/ui_2d.png`; marker mismatch `ui2d:` vs `ui_2d:` pending p29/p82. |
| 4 | Audio output | `audio` | **PENDING** | No console audio telemetry keys (`open=true running=true sampleRate=48000 channels=2 deviceErrors=0`); run section 5.3 audio checks. |
| 5 | Video playback | `video` | **PENDING** | No `video: RESULT PASS` marker or `captures/video*`; marker mismatch `video-smoke:` vs `video:` and movie pack/decoder check pending. |
| 6 | DualShock 4 input | `pad` | **PENDING** | No `pad: RESULT PASS` from physical DS4 mapping/deadzone check. |
| 7 | Saves | `saves` | **PENDING** | No `saves: RESULT PASS`; saves emitter missing (p82) and save root `/data/DGR-PS4` vs docs to confirm on console. |
| 8 | Telemetry and fatal path | `telemetry_fatal` | **PENDING** | No console telemetry with 0 FATAL and no `logs/fatal_injection.log` (`[FATAL] crash: FATAL message=`); on-device fatal injection + MEMORY snapshot schedule pending (p82). |
| 9 | On-console CLI commands | `console_commands` | **PENDING** | No `console_commands: RESULT PASS`; emitter missing (p82). |
| 10 | Console and workstation cleanup | `cleanup` | **PENDING** | No `cleanup: RESULT PASS`; `/data/pkg` staging removal and XMB restore not run on hardware. |
| 11 | Evidence manifest | `manifest` | **PENDING** | Final on-console evidence tree does not exist. Blocked-attempt run manifest verifies OK on its 3 host-only files (`8dc8e561...`), which only proves the tooling works on this layout. |
| 12 | Workflow evaluation | `evaluate+signoff` | **PENDING** | `evaluate --full-startup --strict-frames --require-manifest` and `signoff --strict` both exit 3 (overall PENDING, 10/10 pending); must reach exit 0 with 10/10 PASS on console evidence. |

Totals: **PASS 0 / PENDING 12 / FAIL 0**; `release_ready=false`, `signed_off=false`. Verified programmatically by `p31_verify_agent12.py` (`gates.all_12_pending`).

## Changes

Added on helper branch `agent-12/help-p31` only (no edits to `main`, owner branch files, harness, board, or other agents' reports):

- `analysis/ps4/p31/console_reachability_agent12.json` — agent-12 reachability scan output (LF-normalized; sha256 `f54afbdece3f3edefd25bbce2971de8fdbcf647bb1def481eebbeecf06f44933`).
- `analysis/ps4/p31/agent12_verification.json` — deterministic audit report (sha256 `35f64fa37526d77249cbc3866f515b81935826c228d4916f6ff0db68155056c7`).
- `analysis/ps4/p31/agent12_cli_transcript.txt` — condensed observed CLI transcript for the reachability scan, owner tool tests, selftest, SSH checks, and audit.
- `tools/ps4/p31_verify_agent12.py` — deterministic, dependency-free audit tool for the blocked-attempt run dir, gate status, and reachability JSON (sha256 `52a2a9a4be8d68a56cd87b8a3539e6b9da5d6859e9ec8cc8676cebd85519dd93`).
- `reports/helpers/p31-agent-12.md` — this report.

No original game files, raw captures, binaries, credentials, or tokens are committed. The raw owner run-dir copy and worktree remain outside git in temporary directories.

## Verification

All commands were executed on agent-12 (Windows Server, Python 3.12.10) against the owner branch worktree at `58e74e5` unless noted:

- Owner reachability tool tests: `python -m unittest discover -s tools/ps4 -p "test_p31_console_reachability.py" -v` -> **Ran 4 tests in 0.327s, OK**.
- Device helper selftest: `python scripts/ps4/device/selftest.py` -> **SELFTEST 90/90 checks passed**, exit 0.
- Reachability scan: exit 0, 8186 hosts / 32744 attempts / 0 open endpoints, `console_reachable=false`; hashes above.
- Manifest verify on copied run dir: `evidence_manifest.py <copy> --verify --json` -> `ok=true`, `checked=3`, `missing=[]`, `mismatched=[]`, `extra=[]`, exit 0.
- Evaluate on copied run dir: `device_run.py evaluate <copy> --full-startup --strict-frames --require-manifest --no-write --json` -> exit 3, `overall=pending`, `pass=0 fail=0 pending=10 total=10`, `manifest.status=ok`, manifest sha256 `8dc8e561a61d7d87c1ccfa9709f1d0fcc7f388d08e2c8cc8929d9af535b10776`.
- Strict signoff on copied run dir: exit 3, `overall=PENDING`; regenerated signoff sha256 `0f6e480c92887e447559537cbf8bbba2db76df69c7efd874c4f1afd9e8ae643b` equals owner run-dir `signoff.md`.
- Audit tool: `python tools/ps4/p31_verify_agent12.py --run-dir <copy> --gate-status <owner gate_status.json> --reachability analysis/ps4/p31/console_reachability_agent12.json --out analysis/ps4/p31/agent12_verification.json` -> **AUDIT OK checks=9/9**, exit 0; `python -m py_compile tools/ps4/p31_verify_agent12.py` exit 0.
- SSH to agent-7 confirmed `run-p31-20261230` and `p31-emulator` exist and direct `certutil -hashfile` matched `evidence_manifest.json`, `run_record.json`, and `signoff.md`; a later SSH attempt timed out, so the full emulator log listing was not re-captured (authoritative referenced hashes remain in `host_attempts_summary.json`).

## Handoff / Next steps

1. **Blocker:** no jailbroken/GoldHEN PS4 test kit is reachable from agent-12 or agent-7; all 12 gates remain PENDING and release sign-off is not possible. Nothing in this branch changes gate status.
2. **On-console runbook** (full version in owner `analysis/ps4/p31/gate_status.json` -> `console_runbook`; p68 shortcut `scripts/ps4/device/hw_run.py` on `origin/agent-57/p68`, markers contract `docs/ps4/device_markers_wave5.md` + `analysis/ps4/device_markers.json` on `origin/agent-32/p82`):
   - Preflight: `python scripts/ps4/device/selftest.py` (90/90), `python scripts/ps4/device/ps4_probe.py <CONSOLE_IP> --ports 2121,9090,3232,744 --json`, `device_run.py plan <CONSOLE_IP> --run-id <RUN_ID> --pkg <WAVE5_PKG> --elf <WAVE5_ELF> --full-startup --out <RUN_DIR>/plan.json`, `device_run.py init-run <RUN_DIR> --run-id <RUN_ID> --host <CONSOLE_IP> --full-startup`.
   - Stage/install: `ps4_ftp.py put <CONSOLE_IP> <WAVE5_PKG> /data/pkg/IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg --anonymous --makedirs --json`; install fake PKG via GoldHEN Package Installer and launch from XMB.
   - Capture: `ps4_log_capture.py <CONSOLE_IP> --port 3232 --out <RUN_DIR>/logs/klog.log --seconds 120 --json`; `ps4debug_probe.py <CONSOLE_IP> --port 744 --notify "dgps4 <RUN_ID> launch" --json`; `ps4_ftp.py pull-latest <CONSOLE_IP> --dest <RUN_DIR>/captures --kind photo --anonymous --json`; `ps4_ftp.py get <CONSOLE_IP> <logDir>/telemetry.log <RUN_DIR>/logs/telemetry.log --anonymous --json`; `telemetry_check.py <RUN_DIR>/logs/telemetry.log --full-startup --json`.
   - Subsystem checks: `dg_ps4_firstlight` (`first-light: RESULT PASS`, `captures/gnm_firstlight.png`), UI 2D (`ui_2d: RESULT PASS`, `captures/ui_2d.png`), audio section 5.3 keys, 720p H.264/AAC video (`video: RESULT PASS`, `captures/video*`), DS4 (`pad: RESULT PASS`), saves (`saves: RESULT PASS`), on-console CLI (`console_commands: RESULT PASS`), fatal injection (`logs/fatal_injection.log` with `[FATAL] crash: FATAL message=`), cleanup (`cleanup: RESULT PASS`, remove `/data/pkg` staging, restore XMB).
   - Finalize: `evidence_manifest.py <RUN_DIR> --run-id <RUN_ID> --note "<notes>"` then `--verify --json` (exit 0); `device_run.py evaluate <RUN_DIR> --full-startup --strict-frames --require-manifest --json` (require exit 0, `overall=pass`, 10/10 PASS); `device_run.py signoff <RUN_DIR> --out <RUN_DIR>/signoff.md --strict` (require exit 0, `overall=PASS`); archive `<RUN_DIR>` outside git and hand hashes to integrator (p33) to flip gates 1-12.
3. **Pre-console fixes still needed from other owners** before a console run can reach 10/10: align marker namespaces (`ui2d:` -> `ui_2d:`, `video-smoke:` -> `video:`), add missing `saves` and `console_commands` emitters, add on-device fatal injection and MEMORY snapshot schedule, and stage PSBC shaders (p82/p68 findings).
4. **Re-run helper audit:** once a real console run dir exists, run `python tools/ps4/p31_verify_agent12.py --run-dir <RUN_DIR> --gate-status <gate_status.json> --reachability <reachability.json>` (or use `evidence_manifest.py --verify` + `device_run.py evaluate/signoff --strict` directly); this helper's blocked-attempt audit does not substitute for on-console evidence.
