# PS4 device helpers (`scripts/ps4/device/`)

Minimal, dependency-free Python 3.9+ helpers (tested on 3.12.10) used by the device test workflow
in [`docs/ps4/device_testing.md`](../../../docs/ps4/device_testing.md).

Every network helper takes the console IP/hostname and port(s) on the command line.
Nothing here hardcodes credentials, console IPs, or firmware-specific secrets.
The default ports are public defaults of the tools named below; override them
with `--port` / `--ports` if the console setup differs.

All console/network helpers support `--dry-run` (and `--json`): arguments, local
files, auth configuration and payload hashes are validated and a plan is printed
without opening any socket or creating any file. `device_run.py plan` is
always a dry-run workflow plan.

| Script | Purpose | Default port |
| --- | --- | --- |
| `ps4_probe.py` | TCP connect check for GoldHEN FTP / PayLoader / Klog / ps4debug | `2121,9090,3232,744` |
| `ps4_payload.py` | Send one payload (raw TCP, 4-byte length framing, or HTTP) or query loader `/status` | `9090` |
| `ps4_ftp.py` | `ls`, `get`, `put`, `mkdir`, `rm`, `rmdir`, `pull-latest` (screenshots/videos) over FTP | `2121` |
| `ps4_log_capture.py` | Stream a TCP text log (e.g. GoldHEN Klog) to a raw evidence file with SHA-256 | `3232` |
| `ps4debug_probe.py` | Query ps4debug version and optionally display a notification marker | `744` |
| `telemetry_check.py` | Offline parser/validator for telemetry.log or Klog captures (milestones, budgets, FRAME_STATS, memory, FATAL) | n/a |
| `evidence_manifest.py` | Deterministic SHA-256 manifest (`dgps4.evidence.v1`) creation, `--verify`, `--dry-run` | n/a |
| `device_run.py` | Workflow: `plan`, `init-run`, `evaluate` (per-subsystem pass/fail/pending), `signoff` | n/a |
| `probe_run.py` | `dg_ps4_probe` harness: `offline`, `plan`, `parse`, `ingest`, `selftest` (offline only, no network) | n/a |
| `emulator_probe.py` | Host GPU/Vulkan probe + timeout-bounded emulator runner (`host`, `run`, `selftest`); host feasibility evidence only | n/a |
| `hw_run.py` | GoldHEN workflow wrapper: `preflight`, `stage-pkg`, `mark`, `capture`, `finalize`, one-command `goldhen`, `selftest` | 2121/9090/3232/744 |
| `harness_selftest.py` | Offline loopback + synthetic self-test for `emulator_probe.py` and `hw_run.py` (no PS4 needed) | n/a |
| `selftest.py` | Offline loopback integration test for all helpers (no PS4 needed) | n/a |

Public default ports reference (see the design doc for source links):
GoldHEN FTP `2121`, GoldHEN PayLoader/BinLoader `9090`, GoldHEN Klog `3232`,
ps4debug `744` (separate payload). An alternative community `ftp.bin` payload
uses `1337`.

## Quick start

All examples are from the repository root. Use `python` (Windows) or
`python3` (Linux/macOS). Run `--help` on any script or subcommand for details.

```text
# 0. Offline dry-run of the complete bring-up workflow (no network)
python scripts/ps4/device/device_run.py plan 192.0.2.10 --run-id run1 --json
python scripts/ps4/device/device_run.py plan 192.0.2.10 --run-id run1 --pkg path/to/IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg

# 1. Pre-flight: which services are reachable? (no login, no data sent)
python scripts/ps4/device/ps4_probe.py 192.0.2.10 --dry-run --json
python scripts/ps4/device/ps4_probe.py 192.0.2.10 --ports 2121,9090,3232,744 --json

# 2. Check the GoldHEN PayLoader / status endpoint (HTTP mode, port 9090)
python scripts/ps4/device/ps4_payload.py 192.0.2.10 --port 9090 --status --mode http
python scripts/ps4/device/ps4_payload.py 192.0.2.10 --port 9090 --status --dry-run --json

# 3. Send a ps4debug payload (.bin) over TCP (raw framing, no retry after connect)
python scripts/ps4/device/ps4_payload.py 192.0.2.10 ps4debug.bin --port 9090 --dry-run --json
python scripts/ps4/device/ps4_payload.py 192.0.2.10 ps4debug.bin --port 9090

# 4. Verify ps4debug, optionally show a marker notification on screen
python scripts/ps4/device/ps4debug_probe.py 192.0.2.10 --port 744 --dry-run --json
python scripts/ps4/device/ps4debug_probe.py 192.0.2.10 --port 744
python scripts/ps4/device/ps4debug_probe.py 192.0.2.10 --port 744 --notify "DGPS4 test marker"

# 5. Capture GoldHEN Klog for 60 seconds to a raw log file
python scripts/ps4/device/ps4_log_capture.py 192.0.2.10 --port 3232 --seconds 60 --out logs/klog.txt --dry-run
python scripts/ps4/device/ps4_log_capture.py 192.0.2.10 --port 3232 --seconds 60 --out logs/klog.txt

# 6. FTP (GoldHEN built-in FTP commonly allows anonymous login; pass --anonymous explicitly)
python scripts/ps4/device/ps4_ftp.py ls 192.0.2.10 /data --anonymous --port 2121 --dry-run
python scripts/ps4/device/ps4_ftp.py put 192.0.2.10 build/app.pkg /data/pkg/app.pkg --anonymous --makedirs --dry-run --json
python scripts/ps4/device/ps4_ftp.py put 192.0.2.10 build/app.pkg /data/pkg/app.pkg --anonymous --makedirs
python scripts/ps4/device/ps4_ftp.py get 192.0.2.10 /data/pkg/app.pkg local/app.pkg --anonymous
python scripts/ps4/device/ps4_ftp.py pull-latest 192.0.2.10 --kind photo --dest evidence/run-001 --anonymous
python scripts/ps4/device/ps4_ftp.py rm 192.0.2.10 /data/pkg/app.pkg --anonymous
python scripts/ps4/device/ps4_ftp.py rmdir 192.0.2.10 /data/pkg --anonymous

# 7. Named FTP login: password comes from an env var or an explicit prompt,
#    never from the command line. Use --prompt-password interactively, or set
#    PS4_FTP_PASS (or the variable named by --password-env) in the environment.
python scripts/ps4/device/ps4_ftp.py ls 192.0.2.10 / --user someuser --prompt-password
python scripts/ps4/device/ps4_ftp.py ls 192.0.2.10 / --user someuser --password-env PS4_FTP_PASS

# 8. Run record + evidence evaluation + sign-off
python scripts/ps4/device/device_run.py init-run runs/run1 --run-id run1 --host 192.0.2.10
python scripts/ps4/device/telemetry_check.py runs/run1/logs/telemetry.log --json
python scripts/ps4/device/evidence_manifest.py runs/run1 --run-id run1 --note "first boot smoke"
python scripts/ps4/device/evidence_manifest.py runs/run1 --verify --json
python scripts/ps4/device/device_run.py evaluate runs/run1 --json
python scripts/ps4/device/device_run.py signoff runs/run1 --out runs/run1/signoff.md --strict

# 9. Standalone dg_ps4_probe validation (host offline + dry-run hardware plan)
#    Host offline output is NOT hardware evidence; parse/ingest reject it.
python scripts/ps4/device/probe_run.py selftest
python scripts/ps4/device/probe_run.py offline --probe build/host/bin/dg_ps4_probe.exe
python scripts/ps4/device/probe_run.py plan 192.0.2.10 --run-id run1 --json
python scripts/ps4/device/probe_run.py parse path/to/klog_probe.log --json
python scripts/ps4/device/probe_run.py ingest path/to/klog_probe.log --run-dir runs/run1 --json

# 10. Offline helper verification (loopback mocks, ~5-15 seconds)
python scripts/ps4/device/selftest.py

# 11. Emulator feasibility probe (host evidence only; never a hardware pass)
python scripts/ps4/device/emulator_probe.py selftest
python scripts/ps4/device/emulator_probe.py host --json --out host_probe.json
python scripts/ps4/device/emulator_probe.py run --exe path/to/emulator.exe \
  --cwd path/to/emulator/dir --out-dir logs/emu --label attempt1 --timeout 25 --json -- \
  -e path/to/eboot.bin -f path/to/app0 -s path/to/savedata

# 12. GoldHEN hardware validation workflow (start here once a console is reachable)
python scripts/ps4/device/hw_run.py preflight 192.0.2.10 --run-dir runs/run1 --run-id run1 --json
python scripts/ps4/device/hw_run.py stage-pkg 192.0.2.10 build/app.pkg \
  --remote-path /data/pkg/app.pkg --run-dir runs/run1 --anonymous --json
python scripts/ps4/device/hw_run.py mark 192.0.2.10 --run-dir runs/run1 \
  --text "DGPS4 run1 launch" --json
python scripts/ps4/device/hw_run.py capture 192.0.2.10 --run-dir runs/run1 --run-id run1 \
  --seconds 90 --media photo --anonymous --notify-marker "DGPS4 run1 capture" --json
python scripts/ps4/device/hw_run.py finalize runs/run1 --run-id run1 \
  --archive runs/run1-evidence.zip --json

# One command: preflight -> optional --pkg stage -> capture window (launch app +
# take screenshot during the window) -> manifest/verify/evaluate/signoff/archive
python scripts/ps4/device/hw_run.py goldhen 192.0.2.10 --run-dir runs/run1 --run-id run1 \
  --anonymous --seconds 90 --media photo --canonical-name gnm_firstlight.png \
  --notify-marker "DGPS4 run1 capture" --archive runs/run1-evidence.zip --json

# Offline verification of the new wrappers/probe (~10-20 seconds)
python scripts/ps4/device/emulator_probe.py selftest
python scripts/ps4/device/harness_selftest.py
```

All `hw_run.py` subcommands accept `--dry-run` (validates arguments, prints the
planned helper commands, opens no socket and writes no files). `finalize` exits
`0` pass, `3` pending, `2` fail (`--allow-pending` maps pending to `0`);
`goldhen` propagates the finalize gate code after archiving. `capture` and
`mark` never fabricate markers: only real helper output/captured console bytes
are recorded. Emulator runs are host feasibility evidence only (`hardware_evidence:
false`) and must never be ingested as device-run console evidence.

## `device_run.py` run record and evidence layout

`init-run DIR --run-id ID --host HOST` creates:

```text
runs/<run-id>/
  run_record.json      # schema dgps4.device_run.v1, 10 subsystems, initially pending
  checklist.md         # generated checklist with per-subsystem criteria
  logs/                # telemetry.log, klog.log, firstlight.log, <subsystem>.log ...
  captures/            # gnm_firstlight.png, ui_2d.png, video*.png|mp4, ...
```

`evaluate DIR` scans `logs/*.log|*.txt` and `captures/*` and writes per-subsystem
status (`pass`, `fail` or `pending`) to `run_record.json`. A subsystem with no
relevant evidence yet stays `pending`; evidence that is present but fails a
criterion becomes `fail`. Evidence is checked against `evidence_manifest.json`
when present; control files at the evidence root (`evidence_manifest.json`,
`run_record.json`, `checklist.md`, `signoff.md`) are excluded from the manifest
so re-evaluating does not invalidate it.

Canonical evidence markers (documented in `docs/ps4/device_testing.md`):
`first-light: RESULT PASS`, `ui_2d: RESULT PASS`, audio telemetry keys
`open=true running=true sampleRate=48000 channels=2 deviceErrors=0`,
`video: RESULT PASS`, `pad: RESULT PASS`, `saves: RESULT PASS`,
`console_commands: RESULT PASS`, `cleanup: RESULT PASS`. `dg_ps4_probe` device
output adds `probe: schema=dgps4.probe.v1`,
`probe: mode=device platform=ps4-orbis device_backends=1`, a `probe: RESULT PASS|FAIL`
line, and `probe_run.py ingest` writes the canonical lines to `logs/probe.log`
(only for real device output; host offline/refusal output is refused).

## Credential rules

* No username/password is ever stored in these scripts or required by default.
* `ps4_ftp.py --anonymous` performs the standard FTP anonymous login. This is
  common on GoldHEN's built-in FTP server, but confirm on your console.
* Named login uses `--user USER` (or `PS4_FTP_USER`) plus a password read from
  the environment variable named by `--password-env` (default `PS4_FTP_PASS`).
  Add `--prompt-password` to type the password interactively instead.
  Scripts never block on a hidden prompt unless `--prompt-password` is passed,
  and never print the password.
* Do not put passwords, tokens, or console serial numbers in committed logs or
  reports. See the redaction/telemetry section in `docs/ps4/device_testing.md`.

## Exit codes

* `ps4_probe.py`: `0` if at least one port is open (or `--dry-run`), `2` if none
  are open, `1` usage error.
* `ps4_payload.py`: `0` sent/status ready (or `--dry-run`), `1` usage/input
  error, `2` connect/transfer error, `3` loader `/status` non-200 or non-ready.
* `ps4_ftp.py`: `0` success (or `--dry-run`), `1` usage/auth configuration
  error, `2` FTP/network error, `3` `pull-latest` found no matching capture.
* `ps4_log_capture.py`: `0` capture finished on EOF/limit/Ctrl+C (or
  `--dry-run`), `1` usage error, `2` connect/I/O error.
* `ps4debug_probe.py`: `0` version query/notify ok (or `--dry-run`), `1` usage
  error, `2` connection/protocol error, `3` notify rejected.
* `evidence_manifest.py`: `0` manifest written/verified/dry-run, `2` `--verify`
  mismatch/missing/extra file, `1` usage/IO error.
* `telemetry_check.py`: `0` checks passed, `2` check failed, `1` usage/IO error.
* `device_run.py`: `plan`/`init-run` `0` ok / `1` validation error;
  `evaluate` `0` all pass, `3` pending without failures, `2` any failure
  (including manifest mismatch or `--require-manifest` with no manifest), `1`
  usage/IO error; `signoff` `0` rendered (with `--strict`: `0` pass, `3` pending,
  `2` fail), `1` error.
* `probe_run.py`: `offline` `0` all host checks passed, `2` probe contract
  check failed, `1` usage/IO; `plan` `0` plan built (or `--out` written), `1`
  validation/usage; `parse` `0` hardware-pass, `2` hardware-fail or invalid,
  `3` non-evidence (host offline/refusal), `1` usage/IO; `ingest` `0` hardware
  pass evidence written, `2` hardware-fail written, `3` non-evidence refused
  (nothing written), `1` usage/IO; `selftest` `0` all checks passed, `1` a
  check failed.
* `selftest.py`: `0` all checks passed, `1` a check failed.
* `emulator_probe.py`: `host` `0` probe completed, `2` explicit `--vulkaninfo`
  missing/unusable, `1` usage; `run` `0` probe recorded (even on emulator
  crash/timeout), `2` emulator exe missing/launch failed, `1` usage/IO;
  `selftest` `0` passed, `1` failed.
* `hw_run.py`: `0` success / gate pass (or allowed pending), `3` gate pending,
  `2` helper/network failure or gate fail, `1` validation error. `goldhen`
  returns the finalize gate code; `finalize` rejects archive paths inside the
  run directory so the manifest stays verifiable.
* `harness_selftest.py`: `0` all checks passed, `1` a check failed.

## Notes and limits

* `ps4_payload.py` never retries after a TCP connection is established, to
  avoid delivering a payload twice. Confirm the loader is armed before sending.
* Payload/ELF/PKG launch formats depend on the GoldHEN build and on the
  packaging task (`docs/ps4/packaging.md`); confirm with the console owner.
* FTP servers on homebrew consoles often have few connection slots; the helper
  closes each connection after one operation.
* `rm`/`rmdir` are explicit single-path cleanup operations; there is no
  recursive delete.
* `pull-latest` scans `<root>/photo` and/or `<root>/video` up to
  `--max-depth 4` and picks the newest file by filename timestamp
  (`YYYYMMDD_HHMMSS`) with remote mtime/name as tiebreaker.
* `telemetry_check.py` evaluates the last launch session in an append-only log
  (from the last `MILESTONE name=process_start` record) and ignores earlier
  sessions; `sessions` is reported in its output.
* Serial/UART capture is hardware- and adapter-specific and is not scripted
  here; the design doc lists recommended capture commands and what to confirm.
