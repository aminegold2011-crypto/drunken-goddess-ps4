# tools/rdp — RDP tool doctor

Inventory and verify the reverse-engineering/build toolchain installed on an agent
RDP, emit a compact text or JSON report with safe install hints, and optionally
aggregate the same report across fleet agents over SSH.

| File | Purpose |
| --- | --- |
| `doctor.ps1` | Per-RDP tool checker (Windows PowerShell 5.1 + PowerShell 7 compatible). Never prints secrets or raw tool output. |
| `test_doctor.py` | Offline/self-test harness: AST parse, schema, text/JSON, `-Require` exit codes, cross-host parity, fake-secret leak check, sample validation. |
| `peer_inventory.py` | Runs `doctor.ps1` on agents `1-60` over SSH (`scp` script to temp, run with Windows PowerShell, parse JSON) and builds a compact coverage matrix + Markdown summary. |

Full documentation and install recipes: [`docs/rdp/tool_doctor.md`](../../docs/rdp/tool_doctor.md).

## Quick start

```powershell
# human-readable report on this RDP (works in Windows PowerShell 5.1 or pwsh 7)
powershell -NoProfile -ExecutionPolicy Bypass -File tools\rdp\doctor.ps1
pwsh -NoProfile -File tools\rdp\doctor.ps1 -Format Text

# machine-readable JSON (or Both / -OutputPath)
pwsh -NoProfile -File tools\rdp\doctor.ps1 -Format Json -OutputPath build\doctor.json

# fail with exit 2 if a required tool is missing (exit 3 for unknown tool names)
pwsh -NoProfile -File tools\rdp\doctor.ps1 -Require git,python,cmake
pwsh -NoProfile -File tools\rdp\doctor.ps1 -Require ghidra,rea,ffmpeg -Format Json
```

Exit codes: `0` report emitted (and `-Require` satisfied), `2` a `-Require`d tool
is missing (report is still emitted), `3` unknown `-Require` name, `4` could not
write `-OutputPath`.

## Tests

```powershell
python tools\rdp\test_doctor.py          # add -v for every check
```

The harness runs `doctor.ps1` under both `powershell.exe` (5.1) and `pwsh`
(7.x) when present, verifies identical found/version results across hosts,
injects fake secret environment values and asserts they never appear in
stdout/stderr, and validates the committed sample reports.

## Fleet inventory over SSH

```powershell
# query all 60 agents (uses the existing Tailscale SSH config; no keys printed)
python tools\rdp\peer_inventory.py --agents 1-60 --concurrency 12 `
  --output docs\rdp\samples\fleet_inventory_<date>.json `
  --markdown docs\rdp\fleet_inventory_<date>.md

# single agent / subset
python tools\rdp\peer_inventory.py --agents 7,44 --concurrency 2
```

The remote runner copies `doctor.ps1` to
`C:\Users\RDP\AppData\Local\Temp\dgps4_doctor.ps1` with `scp`, invokes Windows
PowerShell with `-Format Json -Agent agent-<N>`, and aggregates only parsed tool
names/versions, missing lists, warnings and summary counts. Unreachable agents
are recorded as `status: "error"`; the tool exits 1 if any requested agent failed.

## What the doctor checks

Core (required) tools: `git`, `python`, `node`, `npm`, `java`, `ghidra`, `rea`,
`radare2` (`r2`), `llvm-objdump`, `dotnet`, `ffmpeg`, `7zip` (`7z`), `cmake`,
`clang`, `cl` (MSVC via `vswhere`), `winget`, `choco`, `scoop`.

Optional extras: `pip`, `ffprobe`, `ninja`, `make`, `gcc`, `g++`, `cargo`,
`rustc`, `git-lfs`, `curl`, `tar`, `x64dbg`, `windbg`, `ida`, `opencode`, `gh`,
`ssh`.

Detection checks `PATH`, explicit standard install paths, environment directory
hints (`GHIDRA_HOME`, `GHIDRA_INSTALL_DIR`, `JAVA_HOME`), Visual Studio via
`vswhere`, the npm global prefix for REA, and `C:\dgps4-cache\tools` for ffmpeg.
For `java`, alternative JDK installations found under `C:\hostedtoolcache`,
`C:\tools\jdk*`, Adoptium/Java/Microsoft JDK folders are version-probed and
listed as `alternatives` so Ghidra users can see a suitable JDK even when the
PATH `java` is old.

## Committed evidence

- `docs/rdp/samples/agent-44.json`, `agent-44.txt` — real report from agent-44
  (Windows Server 2022, PowerShell 7.6.11 + Windows PowerShell 5.1).
- `docs/rdp/samples/fleet_inventory_2026-12-30.json` and
  `docs/rdp/fleet_inventory_2026-12-30.md` — live snapshot: 58/60 agents
  reported OK (agent-45/agent-51 unreachable at snapshot time); 8 agents have
  Ghidra 12.2, 1 has ffmpeg, 0 have radare2/winget/scoop/x64dbg. See
  `docs/rdp/tool_doctor.md` for the summary and rerun/merge command.
