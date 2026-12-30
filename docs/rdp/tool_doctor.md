# RDP tool doctor (`tools/rdp/doctor.ps1`)

Status: delivered by agent-44 (task `p83`), 2026-12-30.

The fleet's 60 Windows RDP agents each have full local admin control but drift in
what is installed (chocolatey base image + per-agent downloads). `doctor.ps1`
gives every agent (and the coordinator) a fast, deterministic inventory of the
core RE/build/media tools, parsed versions, and safe install hints for anything
missing, without ever printing tokens, keys, credential config, or raw tool
output.

## Usage

```powershell
# default text report
powershell -NoProfile -ExecutionPolicy Bypass -File tools\rdp\doctor.ps1
pwsh -NoProfile -File tools\rdp\doctor.ps1

# JSON report to stdout and/or file (UTF-8, no BOM)
pwsh -NoProfile -File tools\rdp\doctor.ps1 -Format Json
pwsh -NoProfile -File tools\rdp\doctor.ps1 -Format Both -OutputPath build\doctor.txt

# machine gate: exit 2 if any listed tool is missing, exit 3 for unknown names
pwsh -NoProfile -File tools\rdp\doctor.ps1 -Require git,python,rea,cmake
pwsh -NoProfile -File tools\rdp\doctor.ps1 -Require ghidra,java -Format Json

# override auto-detected label (default derived from C:\dgps4-a<N> / DGPS4_AGENT)
pwsh -NoProfile -File tools\rdp\doctor.ps1 -Agent agent-44 -Format Json
```

Parameters: `-Format Text|Json|Both` (default `Text`), `-OutputPath <file>`,
`-Require <names>` (comma-separated or array; aliases `7z`, `r2`, `python3`,
`msvc`), `-Agent <label>`, `-TimeoutSec <2..120>` (default 15).

Exit codes: `0` success (report emitted, `-Require` satisfied), `2` a required
tool is missing (report still emitted and `summary.required_missing` lists it),
`3` unknown `-Require` tool name, `4` `-OutputPath` could not be written.

The script targets Windows PowerShell 5.1 and PowerShell 7+ (tested on both on
agent-44: `powershell.exe` 5.1.20348.6016 and `pwsh` 7.6.11, identical
found/version results for all 35 rows).

## What is checked

Core/required rows (18): `git`, `python`, `node`, `npm`, `java`, `ghidra`,
`rea`, `radare2`, `llvm-objdump`, `dotnet`, `ffmpeg`, `7zip`, `cmake`, `clang`,
`cl`, `winget`, `choco`, `scoop`.

Optional rows (17): `pip`, `ffprobe`, `ninja`, `make`, `gcc`, `g++`, `cargo`,
`rustc`, `git-lfs`, `curl`, `tar`, `x64dbg`, `windbg`, `ida`, `opencode`, `gh`,
`ssh`.

| Tool | Detection | Version probe / source |
| --- | --- | --- |
| git, curl, tar, ssh, gh | PATH + `Program Files` / `System32` paths | `--version` / `-V` regex |
| python | `python`, `python3`, then `py -3` fallback; common install dirs | `--version` |
| node, npm | PATH (`npm.cmd` preferred over `.ps1` shim), `Program Files\nodejs` | `--version` |
| java | PATH `java` + `JAVA_HOME` + hostedtoolcache/`C:\tools\jdk*`/Adoptium/Java/Microsoft JDK globs | `-version` (stderr regex), all discovered JDKs listed in `alternatives` with `major` |
| ghidra | PATH `analyzeHeadless`/`ghidraRun`, `GHIDRA_HOME`/`GHIDRA_INSTALL_DIR`, `C:\tools\ghidra*\*\support\analyzeHeadless.bat`, other tools/cache/choco locations | `<home>\Ghidra\application.properties`: `application.version`, `requires_java_min/max` |
| rea | PATH `rea`/`rea-agents`, package `node_modules\rea-agents\package.json` under npm prefix/APPDATA | `package.json` version; booleans `mcp_configured`, `skill_installed` (config content never emitted) |
| radare2 | `r2`, `radare2` on PATH, `C:\tools\radare2*`, choco lib | `radare2 -v` regex |
| llvm-objdump, clang | PATH + `C:\Program Files\LLVM\bin` | `--version` (`LLVM version` / `clang version`) |
| cl | `vswhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64`, then `VC\Tools\MSVC\*\bin\Hostx64\x64\cl.exe`; PATH fallback | MSVC toolset directory name; records `vcvars64.bat` if present (does not run `cl` bare, which fails without the VC env) |
| dotnet | PATH + `Program Files\dotnet\dotnet.exe` | `--version` |
| ffmpeg, ffprobe | PATH, `C:\dgps4-cache\tools\ffmpeg\...\bin`, `C:\tools\ffmpeg*`, choco bin, bounded recursive scan of cache tools | `-version` regex |
| 7zip (7z/7za/7zz) | PATH, `Program Files\7-Zip`, choco bin | `7z i` (`7-Zip <ver>`) |
| cmake | PATH, `Program Files\CMake`, choco bin | `--version` |
| winget | PATH + `%LOCALAPPDATA%\Microsoft\WindowsApps\winget.exe` | `--version` |
| choco, scoop | PATH + choco bin / `~\scoop\shims` | `--version` |
| x64dbg, windbg, ida | optional: PATH + common portable/SDK paths, bounded choco/WindowsApps scan | file version info, else `present` |
| pip, ninja, make, gcc, g++, cargo, rustc, git-lfs, opencode | PATH + known install dirs | `--version` |

## Report formats

JSON schema `dgps4.rdp_tool_doctor.v1`:

```json
{
  "schema": "dgps4.rdp_tool_doctor.v1",
  "generated_at_utc": "2026-12-30T02:17:17Z",
  "host": "runnervm4wwbs",
  "agent": "agent-44",
  "platform": { "os": "Windows Server 2022 Datacenter 21H2 (build 20348)",
                "powershell": "7.6.11", "powershell_edition": "Core", "is_windows": true },
  "summary": { "required_total": 18, "required_found": 13,
               "required_missing": ["ghidra", "radare2", "ffmpeg", "winget", "scoop"],
               "optional_total": 17, "optional_found": 14,
               "optional_missing": ["ffprobe", "x64dbg", "ida"],
               "total": 35, "found": 27, "missing": 8 },
  "warnings": ["..."],
  "tools": [
    { "name": "git", "category": "vcs", "required": true, "found": true,
      "path": "C:\\Program Files\\Git\\bin\\git.exe", "version": "2.56.1.windows.2", "source": "path" },
    { "name": "ghidra", "category": "re", "required": true, "found": false,
      "path": null, "version": null, "source": "missing",
      "install_hint": "Install Ghidra PUBLIC zip ..." }
  ]
}
```

- `source` is `path`, `search` (explicit/glob location outside PATH) or
  `missing`. Missing tools carry `install_hint`; found tools do not. Found tools
  always have a parsed non-empty `version` (or `timeout` / `unknown (exit N)` if
  a probe misbehaves, which is visible in the report rather than hidden).
- Special fields: `java.alternatives[]` (`path`, `version`, `major`),
  `java.primary_major`, `java.alternate_jdk_note`; `ghidra.home`,
  `ghidra.requires_java_min/max`; `rea.mcp_configured`, `rea.skill_installed`,
  `rea.package_json`; `cl.vs_install_path`, `cl.vcvars64`.
- `warnings[]` adds cross-tool diagnostics: Ghidra requires Java >=
  `application.java.min` but PATH java is older (and whether a suitable alternate
  JDK exists), Ghidra missing, REA package present but MCP config missing, old
  default Java with a newer JDK available.
- Text output lists `FOUND:` lines (`[ok] name version path`, alternates, REA
  flags), `MISSING:` lines (`[--] name (REQUIRED|optional) hint: ...`),
  `WARNINGS:`, and a `SUMMARY:` line. See `docs/rdp/samples/agent-44.txt`.

## Security / no-secrets guarantee

- Tool version probes capture output only to extract a regex version token; raw
  stdout/stderr is never placed in the report. A failing probe becomes `unknown`
  plus exit code, never raw output.
- Environment variables are never printed. Only path-valued hints (`JAVA_HOME`,
  `GHIDRA_HOME`, `GHIDRA_INSTALL_DIR`) are read to locate binaries.
- `git config`, credential helpers, SSH keys, token env vars and `rea` config
  contents are never read/emitted. For REA, the opencode config JSON is parsed
  only to set booleans `mcp_configured` (whether `mcp.servers.rea`/`mcp.rea`
  exists) and `skill_installed`; values are discarded.
- `test_doctor.py` injects fake `PROJECT_TOKEN`, `GITHUB_TOKEN` and
  `DGPS4_DOCTOR_TEST_SECRET` values into the environment and fails if any
  sentinel appears in stdout, stderr, or the `-OutputPath` file. It also fails
  if the script source contains token/key/credential patterns (`PROJECT_TOKEN`,
  `GITHUB_TOKEN`, `id_ed25519`, `credential.helper`, `PRIVATE KEY`, ...).

## Install recipes (safe, no secrets)

Recipes below are hints, not auto-installs; run them per-agent as needed. On
these RDPs `choco` is already present, `winget`/`scoop` are usually absent and
optional, and `C:\hostedtoolcache\windows\Java_Temurin-Hotspot_jdk\` already
contains Temurin 8/11/17/21/25 builds (PATH default is 8).

### Ghidra + JDK (verified layout on agent-7, 2026-12-30)

Agent-7 has `C:\tools\ghidra\ghidra_12.2_PUBLIC\support\analyzeHeadless.bat`
and `C:\tools\jdk25\jdk-25.0.5.1+2\bin\java.exe`. Its
`Ghidra\application.properties` reports `application.version=12.2`,
`application.java.min=25`, `application.java.compiler=25` (Java 8/21 will not
run Ghidra 12.2). Recipe:

```powershell
New-Item -ItemType Directory -Force C:\tools\ghidra, C:\tools\jdk25 | Out-Null
# Download the Ghidra PUBLIC zip from https://github.com/NationalSecurityAgency/ghidra/releases
Expand-Archive C:\Users\RDP\Downloads\ghidra_12.2_PUBLIC.zip C:\tools\ghidra
# JDK 25 (Temurin); alternatively reuse C:\hostedtoolcache\windows\Java_Temurin-Hotspot_jdk\25.0.5-100000002.0\x64
Expand-Archive C:\Users\RDP\Downloads\OpenJDK25U-jdk_x64_windows_hotspot_*.zip C:\tools\jdk25
$env:JAVA_HOME = (Get-ChildItem C:\tools\jdk25 -Directory | Select-Object -First 1).FullName
& C:\tools\ghidra\ghidra_12.2_PUBLIC\support\analyzeHeadless.bat C:\temp\proj probe -import C:\path\to\target.exe -noanalysis
```

`doctor.ps1` finds `C:\tools\ghidra\<dist>\support\analyzeHeadless.bat`, reads
`application.version` and `requires_java_min`, and warns if PATH Java is older
than required while listing suitable `alternatives`.

### Java

```powershell
choco install temurin25 -y            # or temurin21; verify with: java -version
# or portable: extract Temurin zip to C:\tools\jdk25, set JAVA_HOME (machine or session)
# on these RDPs an installed copy may already exist at:
#   C:\hostedtoolcache\windows\Java_Temurin-Hotspot_jdk\<ver>\x64\bin\java.exe
```

Ghidra 12.2 needs JDK 25; Ghidra 11.3/11.4 need JDK 21. Do not point Ghidra at
the PATH default Java 8.

### x64dbg

```powershell
# portable snapshot (no installer): download from https://x64dbg.com/ and extract
Expand-Archive C:\Users\RDP\Downloads\snapshot_*.zip C:\tools\x64dbg
& C:\tools\x64dbg\release\x64\x64dbg.exe
# or: choco install x64dbg -y
```

### ffmpeg / ffprobe

```powershell
choco install ffmpeg -y               # puts ffmpeg.exe/ffprobe.exe on PATH (choco bin shims)
# or portable essentials build from https://www.gyan.dev/ffmpeg/builds/
# extract to C:\dgps4-cache\tools\ffmpeg\ffmpeg-<ver>-essentials_build\bin
# optional env overrides recognized by repo scripts: DGPS4_FFMPEG / FFMPEG_PATH, and
# doctor.ps1 also scans C:\dgps4-cache\tools\ffmpeg\**\bin\ffmpeg.exe
```

### radare2 / LLVM / dotnet / cmake / 7-Zip

```powershell
choco install radare2 llvm dotnet-sdk cmake.install 7zip.install -y
# or portable radare2 zip -> C:\tools\radare2\bin\radare2.exe
```

### Visual Studio C++ (`cl`, `msbuild`)

The base image already has VS 2022 Enterprise with MSVC tools (agent-44 found
`VC\Tools\MSVC\14.29.30133\bin\Hostx64\x64\cl.exe` via `vswhere`); `cl` is not
on the default PATH, so use an x64 Native Tools prompt or prepend the MSVC bin
directory to PATH for builds. For other RDPs:

```powershell
choco install visualstudio2022buildtools visualstudio2022-workload-vctools -y
# or: vs_buildtools.exe --add Microsoft.VisualStudio.Workload.VCTools --includeRecommended
```

### Package managers

```powershell
# choco (already installed on these RDPs: C:\ProgramData\chocolatey\bin\choco.exe)
# winget on Windows Server (optional; not installed by default):
#   download msixbundle + dependencies from https://github.com/microsoft/winget-cli/releases
# scoop (optional):
Set-ExecutionPolicy RemoteSigned -Scope CurrentUser
irm get.scoop.sh | iex
```

### REA

The RDP base image has `rea-agents` 7.2.0 installed at
`C:\npm\prefix\node_modules\rea-agents` with `C:\npm\prefix\rea.cmd`.
`scripts/windows-rdp/configure-rea.ps1` runs `rea.mjs setup --yes --client
opencode` and normalizes the OpenCode config; it never prints tokens. Re-run it
if `mcp_configured` is false in the doctor report:

```powershell
pwsh -NoProfile -File scripts\windows-rdp\configure-rea.ps1
```

## Testing

`tools/rdp/test_doctor.py` runs under the currently available PowerShell hosts
(Windows PowerShell 5.1 and pwsh 7 on Windows). It checks: clean AST parse;
JSON schema/fields/types; every core tool listed; every missing tool has a
non-empty `install_hint`; found tools have path+version and no hint; summary
counts match tool rows; text output sections; `-Format Both -OutputPath` file;
`-Require` exit codes 0/2/3; cross-host parity of found/version state; fake
secret environment values never appear in output; committed samples validate.

```powershell
python tools\rdp\test_doctor.py -v
```

## Agent-44 baseline (from `docs/rdp/samples/agent-44.json`)

- Host `runnervm4wwbs`, Windows Server 2022 Datacenter 21H2 (build 20348),
  `pwsh` 7.6.11 + Windows PowerShell 5.1.20348.6016.
- Required: **13/18 found**; missing `ghidra`, `radare2`, `ffmpeg`, `winget`,
  `scoop` (all with hints in text/JSON output).
- Found: git 2.56.1.windows.2, python 3.12.10, node 22.24.0, npm 10.9.9,
  java 1.8.0_514 on PATH (alternates: 11/17/21/25 under hostedtoolcache),
  rea 7.2.0 (mcp_configured=true, skill_installed=true), llvm-objdump 20.1.8,
  dotnet 11.0.101, 7zip 26.06, cmake 3.31.6, clang 20.1.8, cl 14.29.30133,
  choco 2.8.0, pip 26.3.1, ninja 1.13.2, make 4.4.1, gcc/g++ 14.2.0,
  cargo/rustc 1.100.1, git-lfs 3.8.1, curl 8.21.0, windbg 10.0.26100.4202,
  opencode 2.7.0, gh 2.107.0, ssh 9.5p2.
- Optional missing: `ffprobe` (comes with ffmpeg), `x64dbg`, `ida`.

## Fleet inventory (per-agent over SSH)

`tools/rdp/peer_inventory.py` copies `doctor.ps1` to each agent's temp directory
with `scp`, runs `powershell -NoProfile -ExecutionPolicy Bypass -File ... -Format
Json -Agent agent-<N>`, and aggregates only parsed versions/missing lists/host
info. No keys or tokens are read or written; the existing SSH config
(`Host agent-*` with `IdentityFile C:/ProgramData/opencode/fleet/id_ed25519`)
handles auth.

Snapshot: `docs/rdp/fleet_inventory_2026-12-30.md` and
`docs/rdp/samples/fleet_inventory_2026-12-30.json` (generated 2026-12-30, doctor
sha256 `b17b84c0d65ba9c3ef8b8fe4e320b62b2321e24f745a55db766e63e12cd32222`).

Results from the live run (`--agents 1-60`, merged retries):

- **58/60 agents reported OK**; `agent-45` and `agent-51` were unreachable
  (`scp: Connection closed` / SSH connect timeout) at snapshot time and are
  recorded as `status: "error"` in the JSON (rerun with
  `--agents 45,51 --merge-into ...`).
- Base image is extremely uniform across all 58 reachable agents: 48 agents
  match the agent-44 baseline profile (13/18 required), 8 agents have Ghidra
  12.2 (`agent-7,8,10,20,21,25,28,47`), 1 agent has ffmpeg
  (`agent-58`: `9.1-essentials_build-www.gyan.dev`, so ffprobe too), and
  `agent-37` matched baseline except `gh --version` hit the 15 s timeout
  (`version: "timeout"`), showing honest timeout reporting rather than a guess.
- Required-tool coverage over the 58 reachable agents: git/python/node/npm/java/
  rea/llvm-objdump/dotnet/7zip/cmake/clang/cl/choco **58/58**; ghidra **8/58**;
  ffmpeg **1/58**; radare2, winget, scoop, x64dbg **0/58** (no agent had
  installed them yet).
- Optional extras on all 58: pip, ninja, make, gcc, g++, cargo, rustc,
  git-lfs, curl, tar, windbg, opencode, gh, ssh. `ffprobe` 1/58 (agent-58),
  `ida` 0/58, `x64dbg` 0/58.
- All 58 agents had PATH Java `1.8.0_514`; hostedtoolcache also provides
  Temurin 11/17/21/25, so every report warns that Ghidra needs JDK >= 25
  (verified on the 8 Ghidra agents via `application.java.min=25`).
- Fleet-wide gaps to broadcast: **ffmpeg is only on 1/58 agents** even though
  video-prep scripts (p25/p56 etc.) need it; **x64dbg 0/58**; **radare2 0/58**
  (optional fallback for RE); **winget/scoop 0/58** (use choco).
- The raw report includes `docs/rdp/samples/fleet_inventory_2026-12-30.json`
  per-agent `versions`, `required_missing`, `optional_missing`, `warnings`, plus
  a tool coverage matrix (`present_on`/`missing_on`). No tokens, keys or config
  values are included.

## Limitations / next steps

- Detection is per user PATH + standard locations; tools installed in unusual
  paths can be made visible by adding them to PATH or setting `GHIDRA_HOME`/
  `JAVA_HOME`. The doctor does not auto-install tools.
- Version parsing accepts the first regex match; if a vendor changes its
  `--version` banner the row reports `unknown (exit 0)` (visible, not hidden) and
  the regex in `Get-ToolSpecs` should be updated.
- `cl` version is the MSVC toolset directory (the compiler cannot run outside a
  VC environment); `msbuild` is not a core row (VS presence is reported through
  `cl.vs_install_path`).
- The fleet snapshot is a point-in-time view; rerun `peer_inventory.py` before
  relying on it. Some agents may have installed tools after the snapshot.
