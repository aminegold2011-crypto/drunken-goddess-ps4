# PS4 hardware testing and telemetry protocol

Task: `c12` (owner agent-57). Status: **workflow and helpers prepared; not yet
executed on a physical PS4** (no console was available in the build
environment). Public facts below were checked against public upstream sources
on 2026-12-29; anything that depends on the user's console, network, or
GoldHEN build is labelled **CONFIRM** and must be verified before relying on it.

Labels used in this document:

* **PUBLIC** - documented by public project sources (links in
  [Public references](#public-references)).
* **CONFIRM** - environment-specific; must be confirmed with the user's console
  firmware/setup before a hardware run.
* **HYPOTHESIS** - reasonable assumption that has not been verified yet.
* **MOCK-VERIFIED** - helper behaviour was tested locally against loopback mock
  servers (`scripts/ps4/device/selftest.py`), not against real hardware.

## 1. What must be confirmed with the user's console firmware/setup

Answer these before scheduling the first hardware test session. Do not guess
defaults, and do not update or downgrade the console firmware to match a
workflow.

| # | Item | Why it matters | How to confirm / question for the user |
| --- | --- | --- | --- |
| 1 | Console model (`CUH-xxxx`) and region | Hardware differences, UART access, capture setup | Ask user / console sticker |
| 2 | Exact system firmware version (e.g. `9.00`, `11.00`, `12.02`) | Determines which exploit chain and GoldHEN build can load; never assume | Settings > System > System Information (or ask user; record exactly) |
| 3 | Exploit entry point and current state | WebKit browser host vs PPPwn (network/USB) vs other; how HEN is re-applied after reboot | Ask user; confirm `GoldHEN` icon/menu is present after boot |
| 4 | GoldHEN build and version | Port set, PayLoader ELF support, menu names, config behaviour differ by build | Ask user for exact release/filename; check console `GoldHEN` menu/about |
| 5 | GoldHEN built-in FTP status, port, and auth policy | Default is port 2121 with anonymous login commonly accepted; custom builds/config could differ | Ask user; run `ps4_probe.py`; try `ps4_ftp.py ls --anonymous` (or user's auth setup) |
| 6 | PayLoader/BinLoader enabled and protocol mode | Port 9090; public tools send raw TCP, some use 4-byte length framing, 2.4b18.x also exposes HTTP `POST /status` and `POST /` | Ask user; probe 9090; try `ps4_payload.py --status --mode http` and confirm with user before sending a test payload |
| 7 | Klog server enabled | GoldHEN README lists Klog on TCP 3232; stream is plain text; menu/settings names vary | Ask user to enable Klog server/redirect in GoldHEN menu; probe 3232 and capture a short sample |
| 8 | ps4debug availability | ps4debug is a separate payload (port 744), not part of GoldHEN itself; version/firmware support differs | Ask user which ps4debug `.bin`/version is approved; load via loader; run `ps4debug_probe.py` |
| 9 | Console LAN IP, subnet, and link type | Needed for every helper argument; Wi-Fi/AP isolation can block console-to-PC traffic while Internet works | Ask user; read IP from Settings > Network; test with `ps4_probe.py` from the test PC |
| 10 | Console Internet access and payload hosting | Browser-exploit consoles may need a self-hosted HTTP page (no HTTPS) or offline cached exploit | Ask user how they normally load GoldHEN; never assume Internet access |
| 11 | Writable filesystem paths and free space | Proposed staging root `/data/dgps4/<run-id>/` must be writable via FTP; `/data/GoldHEN` is used publicly | Ask user / test `mkdir` and `put` small file via `ps4_ftp.py --anonymous`; confirm free space |
| 12 | Launch format for our build | Direct ELF via PayLoader (requires ELF-capable GoldHEN build), FakeSelf, or PKG install via `/data/pkg` / Debug Settings Package Installer | Cross-check `docs/ps4/packaging.md` (task c04) with user and GoldHEN version |
| 13 | Test PC / operator workstation OS and tools | Helper scripts need Python 3.9+ (stdlib only; tested on 3.12.10); CI download may use `gh` CLI or a browser | Ask user which machine sits on the console LAN and confirm `python --version` |
| 14 | Display and capture route | Screenshots via PS4 Share / GoldHEN "Never Disable Screenshot"; video via Share recording or HDMI capture card | Ask user what is connected and whether captures may be pulled over FTP |
| 15 | Capture storage path and layout | Public tools describe `/user/av_contents/{photo,video}/<app>/<TITLE ID>/...`; actual layout must be confirmed | Run `ps4_ftp.py ls <ip> /user/av_contents --anonymous` on the console |
| 16 | UART/serial adapter availability | PS4 UART requires hardware access/modification; GoldHEN has a "UART Enabler" feature but most test consoles have no serial adapter | Ask user explicitly; assume unavailable unless confirmed |
| 17 | Update-block / no-update policy | Firmware updates can remove the exploit path | Confirm GoldHEN "FW Update Block" / offline setup; user must agree not to update firmware |
| 18 | Recovery expectations | Hard power cycle, safe mode, or re-jailbreak steps may be needed after a crash | Confirm with user that reboot/power-cycle is allowed and how to recover the exploit |
| 19 | Evidence sharing/privacy rules | Logs may include IPs, MAC addresses, serial numbers, account names, or game content | Agree what may be committed to git (text summary + hashes) vs kept externally (screenshots/video/raw logs) |

## 2. Public knowledge vs environment-specific assumptions

### 2.1 GoldHEN and loader services (PUBLIC)

* GoldHEN README feature list (public repo `GoldHEN/GoldHEN`, `master`):
  FTP Server on **2121**, BinLoader Server on **9090**, Klog Server on **3232**,
  plus Debug Settings, plugins, FPS counter, internal pkg installation
  (`/data/pkg`), "Never Disable Screenshot", and "UART Enabler".
* GoldHEN config path is publicly documented as `/data/GoldHEN/config.ini`
  (changelog v2.1); plugins live under `/data/GoldHEN/plugins`.
* Latest GitHub release found on 2026-12-29: `v2.4b18` (published
  2024-10-28). Its notes mention PPPwn support via a custom stage2
  (`SiSTR0/PPPwn`) and firmware 11.00 support in the 2.4b17.x line. The public
  community payload index `hippie68/hippie68.github.io` lists a newer
  `GoldHEN v2.4b18.8` (dated 2026-01-29 in that repo) whose notes mention game
  patch menu, improved FTP speed, **ELF support in PayLoader Server
  (ex-BinLoader)**, and a Remote Play fix for 12.2. Exact release naming and
  firmware coverage vary; treat the build on the user's console as **CONFIRM**. 
* GoldHEN 2.4b18.x PayLoader/BinLoader behaviour seen in `hippie68.github.io`:
  web UI checks `POST http://localhost:9090/status` (JSON response with a
  `status` field) and sends payloads with `POST http://localhost:9090` carrying
  the raw payload bytes. Many public desktop/mobile payload senders instead
  open a raw TCP connection to port 9090 and write the payload file bytes.
  Older loaders/tools may expect a 4-byte big-endian length prefix; that is
  why `ps4_payload.py` offers `--framing raw|be32|le32` and `--mode tcp|http`.
* Alternative public payload `ftp.bin` (hippie68 collection) starts an
  improved FTP server on port **1337**, separate from GoldHEN's built-in 2121.
* GoldHEN `README.md` warns that BinLoader is experimental and bad payloads
  can crash the console; send payloads only when the loader is armed and never
  double-send.

### 2.2 ps4debug and logs (PUBLIC)

* `jogolden/ps4debug` / `GoldHEN/ps4debug` is a separate debugger payload
  (latest README version `v1.1.19`, supports firmware families listed from
  5.05 through 12.02 in the current public README; confirm the exact build for
  the user's console).
* ps4debug server constants from public source
  (`debugger/include/server.h`, `protocol.h`): TCP port **744**, UDP broadcast
  port **1010**; 12-byte request header `{magic=0xFFAABBCC, cmd, datalen}`
  little-endian; `CMD_VERSION = 0xBD000001` replies with `uint32 length` plus a
  version string (`PACKET_VERSION "1.2"` in source); `CMD_CONSOLE_NOTIFY =
  0xBDDD0004` takes `{messageType, textLength}` + UTF-8 text and replies with
  status `0x80000000` on success. `ps4debug_probe.py` implements only version
  query and the benign on-screen notification marker; it does not reboot or
  write memory.
* GoldHEN Klog server on TCP 3232 streams the kernel log as plain text
  (confirmed by GoldHEN README and public dashboard code comments). A log
  capture should start before launching the game to include early boot output.
* Serial/UART: PS4 UART output is not exposed on a standard external port; it
  requires board access (HYPOTHESIS for the user's specific model/revision).
  GoldHEN's "UART Enabler" is public, but availability of a physical adapter
  and baud/pinout details are **CONFIRM**. Until confirmed, rely on Klog and
  ps4debug over the network.

### 2.3 Captures and screenshots (PUBLIC / CONFIRM)

* Public dashboard code (`hiya1985/ps-homebrew-dashboard`) documents console
  captures under
  `/user/av_contents/{photo,video}/<app>/<TITLE ID>/<folder>/<YYYYMMDD_HHMMSS_xxxxxxxx>.<ext>`
  with thumbnails under `/user/av_contents/thumbnails/...`; that layout is a
  **CONFIRM** item for the user's firmware. `ps4_ftp.py pull-latest` scans
  `<root>/photo` and/or `<root>/video` bounded by `--max-depth` (default 4) and
  returns the newest matching file.
* PS4 Share button screenshots/recordings are the fallback when FTP paths
  differ; an HDMI capture card is the fallback for boot/crash evidence where no
  in-console capture is possible (**CONFIRM** hardware).

### 2.4 Firmware constraints (PUBLIC / CONFIRM)

* Exploit availability is firmware-specific; never update the console or assume
  an exploit exists for an arbitrary version. Record the exact version and the
  working exploit path per console.
* GoldHEN provides "FW Update Block"; keep update-block active and confirm with
  the user before any network feature that might trigger system updates.
* Public guides warn never to enter `Debug Settings > System > IDU Mode`
  (brick risk). This workflow never touches Debug Settings > System.
* Homebrew network services (FTP/loader/Klog/ps4debug) have no meaningful
  authentication/encryption. Keep console and test PC on a trusted isolated
  LAN; never port-forward these services or bridge them to the public Internet.

## 3. Pre-flight checklist (complete before touching the console)

### 3.1 User/console facts

- [ ] CONFIRM items 1-19 in section 1 are answered and recorded in the run
      notes (no secrets committed).
- [ ] Console is on a trusted LAN with the test PC; `ps4_probe.py` sees the
      expected ports; no AP/client isolation.
- [ ] Exact firmware version, exploit entry point, GoldHEN version/build, and
      whether the build has ELF-capable PayLoader are written down.
- [ ] User agrees that the build artifacts to test are unsigned homebrew, that
      crashes are possible, and knows the recovery procedure.

### 3.2 Workstation and evidence folder

- [ ] Python 3.9+ works on the LAN workstation (`python --version`).
- [ ] A per-run evidence directory outside git is created, e.g.
      `C:\dgps4-cache\device-evidence\<run-id>\` (repo `.gitignore` and
      `ps4-git.py deliver` forbid committing images/videos/raw dumps).
- [ ] `scripts/ps4/device/selftest.py` passes on the workstation (optional
      sanity check of the helpers themselves).
- [ ] Test artifact downloaded from CI (or built locally) and SHA-256 verified
      against the CI checksum file.

### 3.3 Console services

- [ ] Exploit + GoldHEN loaded; console is at the home screen.
- [ ] GoldHEN FTP enabled (default 2121) and reachable.
- [ ] GoldHEN PayLoader/BinLoader enabled (default 9090) if we need to send a
      payload (e.g. ps4debug).
- [ ] GoldHEN Klog enabled (default 3232) if log capture is required.
- [ ] ps4debug loaded only if the test plan needs it (port 744).
- [ ] Capture path confirmed (`/user/av_contents` listing) or fallback
      Share/HDMI capture ready.

## 4. Verification workflow

### Phase 0 - Prepare variables (per session, not committed)

Use placeholders in documentation and shell history; substitute the real LAN
IP only at runtime. Example for PowerShell (Linux/macOS uses the same Python
commands):

```powershell
$PS4 = "192.0.2.10"            # replace with the console's LAN IP (CONFIRM)
$RunId = "run-" + (Get-Date -Format "yyyyMMdd-HHmmss")
$Evidence = "C:\dgps4-cache\device-evidence\$RunId"
New-Item -ItemType Directory -Force -Path $Evidence | Out-Null
```

Proposed staging convention (**CONFIRM** writability with user):
`/data/dgps4/<run-id>/` for build artifacts, `/data/dgps4/logs/` optional.

### Phase 1 - Discover services and record baseline

```powershell
python scripts\ps4\device\ps4_probe.py $PS4 --ports 2121,9090,3232,744 --json |
  Tee-Object -FilePath "$Evidence\probe.json"
```

Interpretation:

| Port | Expected service (public default) | If closed |
| --- | --- | --- |
| 2121 | GoldHEN FTP | Check GoldHEN FTP setting; confirm custom port/auth; alt `ftp.bin` uses 1337 |
| 9090 | GoldHEN PayLoader/BinLoader | Enable BinLoader in GoldHEN menu; confirm port |
| 3232 | GoldHEN Klog | Enable Klog server in GoldHEN settings/menu |
| 744 | ps4debug payload | Load approved ps4debug `.bin` through the loader first |

Record `probe.json` and the console facts (firmware/GoldHEN/build SHA) in the
run note. Stop and ask the user if an expected port behaves unexpectedly; do
not port-scan beyond the agreed ports.

### Phase 2 - Transfer CI artifacts to the console

CI runners are GitHub-hosted and cannot reach a console on a home LAN. The
transfer path is:

```text
GitHub Actions (ubuntu-latest) --upload-artifact--> GitHub artifact storage
      --> operator workstation on the console LAN (gh run download / browser)
      --> SHA-256 verification --> ps4_ftp.py put (TCP 2121) --> console /data/dgps4/<run-id>/
      --> launch via GoldHEN PayLoader / PKG installer (per c04 packaging doc)
```

Recommended artifact contract for the future PS4 CI workflow (coordinate with
tasks c04/c11 when they land; HYPOTHESIS until those docs exist):

* Artifact name: `dgps4-ps4-<short-git-sha>` containing the launchable build
  (`*.elf` / FakeSelf / `*.pkg` per `docs/ps4/packaging.md`), runtime asset pack
  if separate, `SHA256SUMS`, and `build-info.json` (git SHA, toolchain
  versions, UTC time). No original game files or credentials belong in CI
  artifacts that are shared publicly; check repository artifact visibility.
* Workstation download example (authentication uses the operator's existing
  `gh auth login` session or `GH_TOKEN` env; never store tokens in the repo):

```text
gh run download <run-id> -R aminegold2011-crypto/drunken-goddess-ps4 -n dgps4-ps4-<sha7> -D artifacts/<sha7>
```

* Verify checksums before transfer (Linux `sha256sum -c SHA256SUMS`; Windows
  PowerShell loop using `Get-FileHash -Algorithm SHA256`). Compare with the
  SHA-256 printed in the CI run log/report.
* Upload to the console over FTP with `ps4_ftp.py put ... --makedirs` using the
  user-confirmed auth mode. Large runtime packs may take time and an FTP
  connection slot; upload one file at a time and check free space first.
* Optional integrity spot-check: `ps4_ftp.py get` one staged file back to a
  temp path and compare its SHA-256 with the local file.

### Phase 3 - Start telemetry capture before launch

```powershell
# Klog capture in the background/side terminal (stop with Ctrl+C or --seconds)
python scripts\ps4\device\ps4_log_capture.py $PS4 --port 3232 --seconds 120 `
  --out "$Evidence\klog.txt"

# Optional ps4debug liveness + on-screen marker (also visible in video evidence)
python scripts\ps4\device\ps4debug_probe.py $PS4 --port 744
python scripts\ps4\device\ps4debug_probe.py $PS4 --port 744 --notify "DGPS4 $RunId test marker"
```

If `--seconds 120` is too short for boot/load, use a longer value or stop the
capture manually; the summary prints bytes, newline count, stop reason, and
SHA-256.

Netcat alternative (only if `nc`/`ncat` is already installed and the user
prefers it): the Klog port is a raw TCP text stream, so on Linux/macOS
`nc <console-ip> 3232 > klog.txt` works; on Windows use `ncat` or WSL. The
helper is preferred because it is cross-platform, enforces `--seconds` /
`--idle-timeout` / `--max-bytes`, and reports size plus SHA-256. Do not use
netcat for FTP credentials or as an automatic payload sender.

### Phase 4 - Launch the build

1. Confirm the artifact format/launch path with the user and
   `docs/ps4/packaging.md` (task c04). Never assume an ELF launches directly
   unless the GoldHEN build supports it.
2. For a `.bin` payload (e.g. ps4debug), use the loader only after checking
   status where HTTP mode is available:

```powershell
python scripts\ps4\device\ps4_payload.py $PS4 --port 9090 --status --mode http
python scripts\ps4\device\ps4_payload.py $PS4 ps4debug.bin --port 9090 --mode tcp
```

   `ps4_payload.py` streams raw bytes by default (matching common public
   GoldHEN senders), supports `--framing be32` for loaders that expect a
   4-byte big-endian length prefix, and `--mode http` for GoldHEN 2.4b18.x
   HTTP endpoints. It never retries after connecting.
3. For PKG installation, use the method confirmed for the user's setup
   (GoldHEN internal installer with `/data/pkg` or Debug Settings > Game >
   Package Installer from external USB); do not enter IDU Mode.
4. Record launch timestamp (UTC) and any on-screen errors; note them against
   the klog capture window.

### Phase 5 - Observe and capture telemetry

* Watch console output/behavior for the test cases listed in the run plan
  (boot to title, input, rendering, audio, video, save, exit).
* Keep the klog capture running; if the console crashes or hangs, note the
  time, last visible frame, and stop the capture as soon as the stream ends or
  after a bounded wait. Do not repeatedly send payloads to a wedged console.
* Optional ps4debug markers (e.g. notification) correlate on-screen video with
  timestamps; only version query and notification are scripted here.
* Serial/UART (only if user confirmed adapter): capture with the adapter's
  documented tool on the user-confirmed COM port and settings, e.g. PuTTY/
  Tera Term serial log on Windows or `picocom`/`screen` with `--logfile` on
  Linux. Record the exact command and settings in the run note; treat these
  settings as CONFIRM, not assumed.

### Phase 6 - Visual evidence

1. Take a screenshot on the console (Share button; GoldHEN's "Never Disable
   Screenshot" avoids blocking captures) or record a short clip with Share, or
   capture the HDMI output with the agreed capture card.
2. Pull the newest capture over FTP (after confirming `/user/av_contents`
   layout):

```powershell
python scripts\ps4\device\ps4_ftp.py pull-latest $PS4 --kind photo --dest $Evidence --anonymous
# or --kind video / --kind any
```

   Images/videos must stay outside the git repo (`.gitignore` blocks
   `*.png`, `*.jpg`, `*.mp4` and `ps4-git.py deliver` refuses them). Keep them
   in `C:\dgps4-cache\device-evidence\<run-id>\` or another user-approved
   location; commit only the text summary and manifest/hashes.
3. Record for each capture: source (Share/FTP/HDMI), remote path, timestamp,
   bytes, SHA-256 (printed by `ps4_ftp.py`), and what it proves.

### Phase 7 - End of run and recovery

* Stop klog capture; export ps4debug version/notification results.
* If the console is stable, exit the game normally to check clean shutdown.
* If hung/crashed: wait a short bounded interval, then power-cycle/reboot per
  the user-confirmed recovery procedure and re-apply the exploit. Record what
  happened before retrying.
* Redact or omit console serial numbers, MAC addresses, account names, and any
  personal network details from committed files.

### Phase 8 - Evidence manifest and report

```powershell
python scripts\ps4\device\evidence_manifest.py $Evidence --run-id $RunId `
  --note "firmware=<ver> goldhen=<ver> artifact=<sha256>"
```

The manifest is JSON (`schema: dgps4.evidence.v1`) with relative paths, file
sizes, SHA-256 hashes, run id, and timestamp. Commit the manifest and a concise
Markdown run report (test result per case, failure symptoms, log excerpts,
hashes, next steps); do not commit raw game content, screenshots/video, or
secrets. Suggested run record fields:

```json
{
  "run_id": "run-YYYYMMDD-HHMMSS",
  "utc_started": "2026-12-29T12:00:00Z",
  "operator": "<initials>",
  "console_model": "<CUH-xxxx>",
  "firmware": "<exact version>",
  "exploit": "<webkit|ppwn|other>",
  "goldhen_version": "<build string>",
  "loader_mode": "<tcp-raw|tcp-be32|http>",
  "artifact_git_sha": "<40-hex>",
  "artifact_sha256": "<64-hex>",
  "network_note": "isolated LAN, wired",
  "result": "pass|fail|blocked",
  "cases": [
    {"id": "boot-to-title", "result": "pass", "notes": "..."}
  ],
  "logs": [{"file": "klog.txt", "bytes": 0, "sha256": "<64-hex>"}]
}
```

## 5. Telemetry protocol summary

| Channel | Transport | Default port | Helper | Evidence format |
| --- | --- | --- | --- | --- |
| Service reachability | TCP connect only | 2121, 9090, 3232, 744 | `ps4_probe.py` | JSON/human lines |
| GoldHEN Klog | TCP plain text stream | 3232 | `ps4_log_capture.py` (or `nc`/`ncat` if installed) | raw `.txt` + SHA-256 |
| ps4debug liveness | ps4debug binary protocol | 744 | `ps4debug_probe.py` | version string / JSON; optional notification marker |
| Loader/payload | TCP raw/length or HTTP POST | 9090 | `ps4_payload.py` | byte count + SHA-256; HTTP status |
| FTP transfer | FTP (passive) | 2121 (alt 1337) | `ps4_ftp.py` | SHA-256 of transferred file |
| Captures | FTP from `/user/av_contents` | 2121 | `ps4_ftp.py pull-latest` | file + SHA-256, kept outside git |
| Serial/UART | Hardware adapter (if present) | n/a | external terminal tool | CONFIRM with user |
| Evidence record | Local filesystem | n/a | `evidence_manifest.py` | `evidence_manifest.json` (`dgps4.evidence.v1`) |

Time correlation: record UTC timestamps for capture start/stop and run steps;
ps4debug notification markers can label the recorded video timeline. All
hashes are SHA-256 hex digests.

## 6. Helper scripts

All helpers are Python 3.9+ stdlib-only, ASCII, take host and port arguments,
and never hardcode credentials, IPs, or tokens. See
[`scripts/ps4/device/README.md`](../../scripts/ps4/device/README.md) for full
argument lists and examples.

| Script | Key arguments | Notes |
| --- | --- | --- |
| `ps4_probe.py` | `HOST`, `--ports`, `--timeout`, `--json` | connect-only check; exit 0 if any open, 2 if none |
| `ps4_payload.py` | `HOST [FILE]`, `--port`, `--mode tcp|http`, `--framing raw|be32|le32`, `--status` | no retry after connect; rejects empty files |
| `ps4_ftp.py` | subcommands `ls/get/put/mkdir/pull-latest`, `--port`, `--anonymous` or `--user`/`--password-env`/`--prompt-password` | closes connections promptly; `--makedirs` for `put`; never prints passwords |
| `ps4_log_capture.py` | `HOST`, `--port`, `--out`, `--seconds`, `--idle-timeout`, `--max-bytes` | raw capture; prints bytes/newlines/SHA-256 |
| `ps4debug_probe.py` | `HOST`, `--port`, `--notify TEXT` | version query + optional notification; no memory/reboot operations |
| `evidence_manifest.py` | `DIR`, `--out`, `--run-id`, `--note` | relative-path SHA-256 manifest; excludes itself |
| `selftest.py` | none | loopback mock integration test (31 checks) |

Credential handling for named FTP login: pass `--user USER` (or set
`PS4_FTP_USER`) and provide the password through the env variable named by
`--password-env` (default `PS4_FTP_PASS`) or pass `--prompt-password` for an
interactive prompt. Passwords are never accepted as command-line arguments.
GoldHEN's built-in FTP commonly accepts anonymous login; use `--anonymous`
explicitly after confirming with the user.

## 7. Security, safety, and privacy rules

* Only test on hardware the user owns and has authorized; this is a homebrew
  testing workflow, not an exploit delivery service.
* Never commit or log tokens, passwords, SSH keys, console serial numbers, MAC
  addresses, or personal IPs. Use documentation IPs like `192.0.2.10` in docs
  and redact real values from reports.
* Never commit original game files, screenshots, videos, audio, or large raw
  dumps to the repo; keep evidence under `C:\dgps4-cache\device-evidence\` and
  commit text summaries/manifests only.
* Do not expose FTP, BinLoader/PayLoader, Klog, or ps4debug to the Internet.
* Do not enter Debug Settings > System > IDU Mode and do not accept system
  firmware updates or downgrades without the user's explicit decision.
* Do not automatically retry payload uploads after a connection is made;
  recover the console deliberately and record what happened.

## 8. Open questions for the user

The section 1 table is the authoritative checklist. The highest-priority
questions for the first hardware session are:

1. Exact PS4 model and firmware version, and how GoldHEN is currently loaded
   (WebKit host/PPPwn/other) and recovered after reboot?
2. Exact GoldHEN version/build, and are FTP (2121), BinLoader/PayLoader (9090),
   and Klog (3232) enabled? Does FTP require anonymous login or custom
   credentials (do not send credentials in chat; use a secure channel/prompt)?
3. Is the test build expected to launch as ELF via PayLoader, FakeSelf, or PKG?
   Confirm `/data/dgps4/` is writable and has free space.
4. Is ps4debug approved/available for the console, and is a UART adapter
   available (usually no)?
5. Where may screenshots/video/raw logs be stored, and what may be committed
   to the repository?

## 9. What was verified locally (MOCK-VERIFIED)

* `python scripts/ps4/device/selftest.py` passes 31/31 checks on Windows with
  Python 3.12.10 against loopback mock FTP, TCP payload, HTTP payload, Klog and
  ps4debug servers. This validates helper protocol/CLI logic only; it does not
  replace a real console run.
* No physical PS4 was contacted, no payload was sent to hardware, and no
  console firmware/GoldHEN behaviour was observed in this task. Public facts
  were checked via the public URLs below and are dated 2026-12-29.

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
