# p92 agent-36 helper: host build + CTest + strict entry audit verifier

Deterministic, stdlib-only verification runner for task p92 ("GNM-ON PS4 ELF
build, build-path tests & strict entry audit"). It is additive helper tooling:
it never edits the application tree, and it consumes the existing p28 helper
harnesses rather than reimplementing their checks.

## What it runs (one candidate tree)

1. Records the candidate git HEAD + dirty state and host tool versions
   (MSVC `cl`, CMake, Ninja, git, LLVM clang).
2. Clean host configure + build: `cmake -G Ninja -DCMAKE_BUILD_TYPE=Release
   -DDG_BUILD_TESTS=ON` and `cmake --build --parallel N` inside a `vcvars64.bat`
   environment (via a generated `.cmd` to avoid `cmd /c call "..." && ...`
   subprocess quoting bugs).
3. Full `ctest --output-on-failure` and parses the summary
   (`% tests passed`, failed test names, total time).
4. Unit tests of the harnesses themselves: `tools/ps4/p28/test_verify_p28.py`,
   `test_entry_audit.py` (next to `--entry-audit`) and
   `test_verify_p91_entry.py` (next to `--verify-p91`).
5. Source audits on the candidate tree:
   - `tools/ps4/p28/verify_p28.py source-audit` (agent-6 harness)
   - `tools/ps4/p28/agent16/entry_audit.py source` (agent-16 strict audit)
6. Optional strict ELF audits when `--elf` is given:
   - `verify_p28.py elf-audit --profile p28`, `entry_audit.py elf`
   - ELF sha256/bytes + `build-info.txt` consistency (`elf_sha256`, `elf_bytes`)
   - optional `--toolchain-dir` hashes (OpenOrbis `link.x`/`crt1.o`, glslang,
     `opengnm-psbc.exe`, OpenGNM `gnmdriver.h`)
7. Optional telemetry audits when `--telemetry-log` is given:
   `verify_p28.py state-audit` + `entry_audit.py state`.
8. Optional p91 helper verifier (`--verify-p91 verify_p91_entry.py verify ...`,
   delegating to the agent-16 strict audit).

Outputs `<out-dir>/host_audit.json`, `<out-dir>/host_audit.md` and raw logs
under `<out-dir>/logs/`. Exit code `0` only when every gated check passes
(`--report-only` always exits `0` after writing evidence for baseline runs).

## Usage

```powershell
# unit tests of this tool (13 tests)
python tools\ps4\p92\agent36\test_verify_host_audit.py

python tools\ps4\p92\agent36\verify_host_audit.py run `
  --repo-root C:\work\wt-candidate --label <sha-or-name> `
  --out-dir C:\work\evidence-candidate `
  --entry-audit C:\work\wt-a16\tools\ps4\p28\agent16\entry_audit.py `
  --verify-p91 C:\work\p91-verifier\verify_p91_entry.py `
  --elf C:\work\ps4-out\drunken_goddess.elf `
  --telemetry-log C:\work\logs\telemetry.log `
  --toolchain-dir C:\dgps4-a36\toolchain `
  --jobs 4
```

`--skip-configure`, `--skip-build`, `--skip-ctest` allow re-running only the
audit portion against an existing build tree. `--report-only` is for baseline
runs that are expected to fail the final p92 gate.

## Evidence layout

Committed p92 agent-36 evidence lives under
`reports/evidence/p92-agent36/<label>/` (`host_audit.json`, `host_audit.md`,
strict audit JSONs, `verify_p91.json`, ctest/source logs, toolchain hashes).
Raw host build trees and PS4 artifact directories are never committed.
