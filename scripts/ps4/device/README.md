# PS4 device helpers (`scripts/ps4/device/`)

Minimal, dependency-free Python 3.9+ helpers (tested on 3.12.10) used by the device test workflow
in [`docs/ps4/device_testing.md`](../../../docs/ps4/device_testing.md).

Every helper takes the console IP/hostname and port(s) on the command line.
Nothing here hardcodes credentials, console IPs, or firmware-specific secrets.
The default ports are public defaults of the tools named below; override them
with `--port` / `--ports` if the console setup differs.

| Script | Purpose | Default port |
| --- | --- | --- |
| `ps4_probe.py` | TCP connect check for GoldHEN FTP / PayLoader / Klog / ps4debug | `2121,9090,3232,744` |
| `ps4_payload.py` | Send one payload (raw TCP, 4-byte length framing, or HTTP) or query loader `/status` | `9090` |
| `ps4_ftp.py` | `ls`, `get`, `put`, `mkdir`, `pull-latest` (screenshots/videos) over FTP | `2121` |
| `ps4_log_capture.py` | Stream a TCP text log (e.g. GoldHEN Klog) to a raw evidence file with SHA-256 | `3232` |
| `ps4debug_probe.py` | Query ps4debug version and optionally display a notification marker | `744` |
| `evidence_manifest.py` | Deterministic SHA-256 manifest (`dgps4.evidence.v1`) for an evidence folder | n/a |
| `selftest.py` | Offline loopback integration test for all helpers (no PS4 needed) | n/a |

Public default ports reference (see the design doc for source links):
GoldHEN FTP `2121`, GoldHEN PayLoader/BinLoader `9090`, GoldHEN Klog `3232`,
ps4debug `744` (separate payload). An alternative community `ftp.bin` payload
uses `1337`.

## Quick start

All examples are from the repository root. Use `python` (Windows) or
`python3` (Linux/macOS). Run `--help` on any script or subcommand for details.

```text
# 1. Pre-flight: which services are reachable? (no login, no data sent)
python scripts/ps4/device/ps4_probe.py 192.0.2.10
python scripts/ps4/device/ps4_probe.py 192.0.2.10 --ports 2121,9090,3232,744 --json

# 2. Check the GoldHEN PayLoader / status endpoint (HTTP mode, port 9090)
python scripts/ps4/device/ps4_payload.py 192.0.2.10 --port 9090 --status --mode http

# 3. Send a ps4debug payload (.bin) over TCP (raw framing, no retry after connect)
python scripts/ps4/device/ps4_payload.py 192.0.2.10 ps4debug.bin --port 9090

# 4. Verify ps4debug, optionally show a marker notification on screen
python scripts/ps4/device/ps4debug_probe.py 192.0.2.10 --port 744
python scripts/ps4/device/ps4debug_probe.py 192.0.2.10 --port 744 --notify "DGPS4 test marker"

# 5. Capture GoldHEN Klog for 60 seconds to a raw log file
python scripts/ps4/device/ps4_log_capture.py 192.0.2.10 --port 3232 --seconds 60 --out logs/klog.txt

# 6. FTP (GoldHEN built-in FTP commonly allows anonymous login; pass --anonymous explicitly)
python scripts/ps4/device/ps4_ftp.py ls 192.0.2.10 /data --anonymous --port 2121
python scripts/ps4/device/ps4_ftp.py put 192.0.2.10 build/app.elf /data/dgps4/staging/app.elf --anonymous --makedirs
python scripts/ps4/device/ps4_ftp.py get 192.0.2.10 /data/dgps4/staging/app.elf local/app.elf --anonymous
python scripts/ps4/device/ps4_ftp.py pull-latest 192.0.2.10 --kind photo --dest evidence/run-001 --anonymous

# 7. Named FTP login: password comes from an env var or an explicit prompt,
#    never from the command line. Use --prompt-password interactively, or set
#    PS4_FTP_PASS (or the variable named by --password-env) in the environment.
python scripts/ps4/device/ps4_ftp.py ls 192.0.2.10 / --user someuser --prompt-password
python scripts/ps4/device/ps4_ftp.py ls 192.0.2.10 / --user someuser --password-env PS4_FTP_PASS

# 8. Evidence manifest for everything collected in evidence/run-001
python scripts/ps4/device/evidence_manifest.py evidence/run-001 --run-id run-001 --note "first boot smoke"

# 9. Offline helper verification (loopback mocks, ~3-10 seconds)
python scripts/ps4/device/selftest.py
```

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

* Most helpers: `0` success, `1` usage/auth configuration error, `2` network or
  service error, `3` service-specific non-success (`pull-latest` found no
  capture, loader `/status` not ready, ps4debug notification rejected).
* `ps4_probe.py`: `0` if at least one port is open, `2` if none are open.
* `ps4_log_capture.py`: `0` on EOF/limit/Ctrl+C after a successful connect.

## Notes and limits

* `ps4_payload.py` never retries after a TCP connection is established, to
  avoid delivering a payload twice. Confirm the loader is armed before sending.
* Payload/ELF/PKG launch formats depend on the GoldHEN build and on the
  packaging task (`docs/ps4/packaging.md`); confirm with the console owner.
* FTP servers on homebrew consoles often have few connection slots; the helper
  closes each connection after one operation.
* `pull-latest` scans `<root>/photo` and/or `<root>/video` up to
  `--max-depth 4` and picks the newest file by filename timestamp
  (`YYYYMMDD_HHMMSS`) with remote mtime/name as tiebreaker.
* Serial/UART capture is hardware- and adapter-specific and is not scripted
  here; the design doc lists recommended capture commands and what to confirm.
