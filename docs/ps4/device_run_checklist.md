# PS4 device test run checklist (template)

Copy this file into the raw evidence directory for each hardware run (for example
`C:\dgps4-cache\device-evidence\<run-id>\checklist.md`), or generate it with
`python scripts/ps4/device/device_run.py init-run <run-dir> --run-id <id> --host <console-ip>`.
The generated `checklist.md` already lists the 10 subsystem criteria with their current
`PENDING`/`PASS`/`FAIL` status from `run_record.json`.

Runbook: [`docs/ps4/device_testing.md`](device_testing.md).
Release gate: [`docs/ps4/release_signoff.md`](release_signoff.md).

Do not write real console IPs, serial numbers, MAC addresses, account names, passwords or
tokens into this file before committing it anywhere. Keep raw evidence and screenshots outside git.

## Run metadata

| Field | Value |
| --- | --- |
| Run ID | `<run-id>` |
| Date (UTC) | `YYYY-MM-DDTHH:MM:SSZ` |
| Operator | `<name or callsign>` |
| Console model (`CUH-xxxx`) | `<CONFIRM>` |
| Firmware version (exact) | `<CONFIRM>` |
| Exploit entry (WebKit / PPPwn / other) | `<CONFIRM>` |
| GoldHEN build/version | `<CONFIRM>` |
| PayLoader protocol mode (TCP raw / length-prefixed / HTTP) | `<CONFIRM>` |
| Console LAN IP (kept out of git) | `<redacted>` |
| ps4debug payload/version (if used) | `<CONFIRM>` |
| Runtime `<logDir>/telemetry.log` path | `<CONFIRM>` |
| Save root verified | `/data/DrunkenGoddessReflux/save` (runtime default) / `/data/DGR-PS4` (DGRS helpers) / `/data/drunken-goddess-reflux` (legacy read-only) / `$DG_SAVE_DIR` (`dg::save` override) |
| Capture route | Share screenshot / video clip / Remote Play / HDMI |
| Startup profile | full-startup (6 milestones; release required) / skeleton (3 milestones; bring-up only) |
| Artifact `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` SHA-256 | `<from SHA256SUMS.txt>` |
| Artifact `drunken_goddess.elf` SHA-256 | `<from SHA256SUMS.txt>` |
| Evidence directory (outside git) | `C:\dgps4-cache\device-evidence\<run-id>` |

## Safety and authorization gates

- [ ] Operator owns/controls the console and has authorized homebrew testing.
- [ ] Recovery procedure confirmed (hard power cycle / safe mode / how to re-apply exploit).
- [ ] Console is on an isolated/trusted LAN; FTP/PayLoader/Klog/ps4debug are not exposed to the Internet.
- [ ] Update-block confirmed; no firmware update or downgrade will be attempted.
- [ ] Operator knows not to enter Debug Settings > System > IDU Mode.
- [ ] No secrets, tokens, private keys or console serial numbers will be written to logs or git.
- [ ] Raw evidence policy agreed (text summaries + SHA-256 only in git; raw captures local).

## Phase 0 - Pre-flight

- [ ] CONFIRM table recorded in run notes (model, firmware, exploit, GoldHEN, ports, auth, logDir, saves, capture).
- [ ] `python scripts/ps4/device/selftest.py` passes offline on the workstation.
- [ ] `python scripts/ps4/device/device_run.py plan <ip> --run-id <id> --json` captured.
- [ ] `ps4_probe.py <ip> --ports 2121,9090,3232,744 --json` result recorded (open/closed per port).
- [ ] `ps4_payload.py <ip> --port 9090 --status --mode http --json` result recorded.
- [ ] `ps4debug_probe.py <ip> --port 744 --json` (version) and `--notify` marker recorded.
- [ ] `device_run.py init-run <run-dir> --run-id <id> --host <ip>` created `run_record.json`, `logs/`, `captures/`.

## Phase 1 - Artifacts and deployment

- [ ] Download CI artifact `ps4-runtime-<run_id>-<run_attempt>`; run `SHA256SUMS.txt` verification.
- [ ] `device_run.py plan <ip> --pkg <pkg> --elf <elf>` reports `magic_ok=True` and matching SHA-256.
- [ ] `ps4_ftp.py put <ip> <pkg> /data/pkg/IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg --anonymous --makedirs --json` succeeded.
- [ ] Console Package Installer path confirmed and PKG installed; **Drunken Goddess Reflux** visible on XMB.
- [ ] Launch route documented (XMB title vs approved payload/ELF route).

## Phase 2 - Capture and launch

- [ ] `ps4_log_capture.py <ip> --port 3232 --out <run-dir>/logs/klog.log --seconds 120 --json` started before launch.
- [ ] UTC launch time recorded; ps4debug launch marker sent (optional).
- [ ] App launched; any on-screen error or hang recorded with timestamp and last visible screen.
- [ ] Screenshot/video captured on console; `ps4_ftp.py pull-latest` pulled it into `<run-dir>/captures/`.
- [ ] Capture renamed to canonical name (`boot_title.png`, `gnm_firstlight.png`, `ui_2d.png`, `video*.png|mp4`).
- [ ] `telemetry.log` pulled to `<run-dir>/logs/telemetry.log` if `<logDir>` path confirmed; else Klog fallback used.

## Phase 3 - Boot and telemetry

- [ ] `python scripts/ps4/device/telemetry_check.py <run-dir>/logs/telemetry.log --full-startup --json` exits `0`.
- [ ] Full-startup (release required): `process_start`, `platform_ready`, `package_ready`, `title_ready`, `interactive_ready`, `startup_complete` present in order, no FATAL, no budget violation.
- [ ] Skeleton profile (bring-up only): `process_start`, `platform_ready`, `startup_complete` present in order; not accepted for release sign-off.
- [ ] `--strict-frames` result recorded (FRAME_STATS `over_budget=0` target; non-zero is a WARN unless strict).
- [ ] `MEMORY_TOTAL` peak <= 2496 MiB and category caps within `docs/ps4/runtime_constraints.md`.
- [ ] `device_run.py evaluate <run-dir>` shows `boot` and `telemetry_fatal` PASS.

## Phase 4 - GNM first-light

- [ ] PSBC shader binaries `clear.frag.sb`, `dg_2d.vert.sb`, `dg_2d.frag.sb` built and staged under `/app0/assets/shaders/`.
- [ ] `dg_ps4_firstlight` launched with Klog capture to `<run-dir>/logs/firstlight.log`.
- [ ] Log shows `first-light: frame <i> presented (... rejected=0)` per frame and `first-light: RESULT PASS`; exit code `0`.
- [ ] Screenshot shows dark blue `#102040` clear and the RGB triangle; saved as `captures/gnm_firstlight.png|jpg`.
- [ ] `device_run.py evaluate <run-dir>` shows `gnm_firstlight` PASS.

## Phase 5 - Subsystem checks (runtime-ELF marker wiring in p29; console execution PENDING)

- [ ] UI 2D: `dg_ps4_ui2d` (or runtime UI path) run; `ui_2d: RESULT PASS` logged; `captures/ui_2d.png` valid.
- [ ] Audio: runtime `prepareTitle` emits `audio: ...` (or use `dg_ps4_probe --mode device`); `open=true running=true sampleRate=48000 channels=2 deviceErrors=0`; 9 checks in runbook section 5.3 executed; no `audio: RESULT FAIL`.
- [ ] Video: 720p H.264/AAC + VideoOut checks from `docs/ps4/video_backend.md` section 7 executed; run via `dg_ps4_video_smoke`/probe/runtime (`VideoService` marker in `stepFrame`); `video: RESULT PASS`; `captures/video*` valid.
- [ ] Pad: DS4 mapping (Cross=Confirm, Circle=Cancel, D-pad, L1/R1, OPTIONS, sticks) verified; `pad: RESULT PASS` (runtime emits on first real fresh sample; fail at shutdown if none).
- [ ] Saves: runtime `enterInteractive` emits `saves: RESULT PASS` from the isolated scratch-root round-trip/recovery self-check; additionally verify save -> exit -> relaunch -> load round-trip and corrupt-save recovery on `/data/DrunkenGoddessReflux/save` (settle inherited `save/save` composition; legacy `/data/drunken-goddess-reflux` is read-only migration source).

## Phase 6 - Fatal path, console commands, cleanup

- [ ] PS4 ELF fatal-injection path exercised: `drunken_goddess --simulate-fatal --telemetry-file <dedicated file>` (host `dg_telemetry_demo --fatal` is not console evidence); `logs/fatal_injection.log` contains `[FATAL] crash: FATAL message=`.
- [ ] Normal `logs/telemetry.log` contains zero FATAL records and measured `MEMORY` snapshots (startup + every 300 frames; `executable` category present).
- [ ] On-console CLI commands checked: `drunken_goddess --console-commands-check --log-file <path>` (runs `--version`, `--help`, `--self-test`, `--telemetry-file`, `--no-telemetry`, `--log-file` probes) and/or individually; `console_commands: RESULT PASS` logged.
- [ ] `ps4_ftp.py rm <ip> /data/pkg/IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg --anonymous` and `rmdir` staging cleanup done.
- [ ] Klog/telnet captures stopped; app exited or console recovered; XMB visible; no background upload.
- [ ] `cleanup: RESULT PASS` logged in `logs/cleanup.log`.

## Phase 7 - Evidence, evaluation and sign-off

- [ ] `python scripts/ps4/device/device_run.py evaluate <run-dir> --full-startup --strict-frames --require-manifest --json` reports 10/10 PASS (exit `0`).
- [ ] `python scripts/ps4/device/evidence_manifest.py <run-dir> --run-id <id> --note "<firmware/goldhen/artifact>"` written.
- [ ] `python scripts/ps4/device/evidence_manifest.py <run-dir> --verify --json` exits `0`.
- [ ] `python scripts/ps4/device/device_run.py signoff <run-dir> --out <run-dir>/signoff.md --strict` exits `0`.
- [ ] `docs/ps4/release_signoff.md` updated with run ID, manifest SHA-256 and subsystem statuses (raw evidence stays outside git).
- [ ] Report/release notes list only text summaries, counts and hashes; no raw captures or personal data.

## Outcome notes

| Item | Record |
| --- | --- |
| Overall result | `PENDING / PASS / FAIL` |
| Failed or blocked steps | `<describe with timestamps and error text>` |
| Console recovery needed | `none / reboot / re-apply exploit / other` |
| Follow-up task IDs | `<list>` |
