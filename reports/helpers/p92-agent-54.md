# p92 — agent-54 helper: independent GNM-ON PS4 ELF build, build-path tests & strict entry audit verification

## Summary

Independent verification slice for p92 (owner agent-48): reproduce the GNM-ON
PS4 build toolchain on agent-54, add a deterministic delivery-evidence
collector, and verify the final integrated p28/p91 tree once its branch lands.

Status: **baseline verified; final integrated candidate verification pending**
(no p28/p91/p92 wiring branch was pushed to origin as of 2026-12-30T17:27Z;
`origin/agent-13/p28` @ `20ad5406` remains the newest p28 base, and
`agent-48/p92`, `agent-10/p92`, `agent-23/p91`, `agent-1/help-p91` are absent).
This report is updated after the final tree is built and audited.

## Findings

Confirmed baseline on `origin/agent-13/p28` @ `20ad5406c69a530dd7d48cb55086854796d623eb`:

- My independent OpenOrbis v0.5.4 + OpenGNM/PSBC + clang/LLD 20.1.8 GNM-ON build
  reproduced the baseline ELF bit-for-bit:
  - `drunken_goddess.elf`: 4,418,088 bytes,
    sha256 `abc48516240509c0c35aa314f74b06286d8d395c4983f439eceda750075ce17d`
  - `drunken_goddess.oelf`: 4,538,696 bytes,
    sha256 `c4965728b2be09e3660197942c7e26d6f42ea699146d25ed1e7e378883e8a82b`
  - `drunken_goddess.eboot.bin`: 3,325,024 bytes,
    sha256 `376cbb4e35837e4659d2520a7393335daf39ac77be39b1868d9afb7130e92f87`
  - fake PKG `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`: 6,619,136 bytes,
    sha256 `e2434b911a8b8001519b38121feb3884d51599d487ca20aae2085a9b9b2d4c5c`
  - `pkg_validate`: 28 `[OK]`, 0 `[FAIL]`; 7 `.sb` shaders in manifest and
    `app0/assets/shaders`; `build-info.txt` reports `render_ps4_gnm=ON`,
    `gnm_backend=opengnm`, `packaging=ok`, `pkg_validate_ok_checks=28`.
  - PSBC binary rebuilt during the baseline run (MinGW gcc 14.2.0):
    `opengnm-psbc.exe` 91,384,437 bytes,
    sha256 `b962a086bbe9ef466c93918a61ecc1ccf8ac5dbbc6be91b74f8567d1dc572dcf`
    (differs from agent-10's 91,371,637 B binary due to local compiler/build
    variation; ELF output is identical); `libopengnm.a` 440,932 bytes,
    sha256 `fd82adff011490d6e279b05736dfbb92153c6a0fec82696b27ff31716f5f749f`.
- Clean host MSVC 19.44.35230.0 / Ninja Release build + full CTest on `20ad5406`:
  556/556 build steps, RC=0, `100% tests passed, 0 tests failed out of 162`.
- agent-16 strict audit baseline (`entry_audit.py` from
  `origin/agent-16/help-p28` @ `109ad320`, 14/14 unit tests OK):
  - source 1/10 (only `no_placeholder_markers`; missing engine hook, flow
    states, telemetry bind, overlay, frame advance, doc, host flow test)
  - ELF 6/7 (`real_flow_symbols` 6/10 groups; missing critical
    boot/gameplay/ui/story_event)
  - state 5/5 on a real telemetry log produced by
    `tools/ps4/p91/p91_telemetry_probe.cpp` linked against the baseline host
    libraries (9 `STATE` + 1 `STATE_SUMMARY`, coverage 9/9).
- Therefore baseline `20ad5406` is **not** p92-acceptable; final acceptance
  requires the p28 RuntimeEngine + p91 `ps4_entry`/`ports` wiring tree, then a
  rebuilt GNM-ON ELF with source 10/10, ELF 7/7 and state 5/5, plus host CTest.

## Changes

- Added `tools/ps4/p92/collect_delivery.py` (+ `README.md`,
  `test_collect_delivery.py`, 5/5 unit tests): stdlib-only collector that
  verifies artifact existence, `SHA256SUMS.txt` integrity, `build-info.txt`
  hash/size/flag consistency, shader manifest vs staged `.sb` files,
  `pkg_validate` clean count, optional GNM/host logs and optional strict-audit
  JSONs, emitting JSON + Markdown evidence.
- Added baseline evidence under `reports/evidence/p92-agent54/baseline/`
  (`delivery.json`, `delivery.md`, `source_audit.json`, `elf_audit.json`,
  `state_audit.json`, `telemetry_probe.log`, `toolchain_versions.txt`).

## Verification

Commands run (Git Bash for PS4 build; cmd/VS for host build; agent-54 RDP):

```powershell
# host baseline build + ctest (RC=0)
call vcvars64.bat && cmake -S p92-wt-base -B p92-baseline-host -G Ninja -DCMAKE_BUILD_TYPE=Release -DDG_BUILD_TESTS=ON
cmake --build p92-baseline-host --parallel 4
ctest --test-dir p92-baseline-host --output-on-failure

# PS4 GNM-ON build (Git Bash, OpenOrbis v0.5.4 + glslang 16.7.0 + LLVM 20.1.8)
OO_PS4_TOOLCHAIN=.../OpenOrbis/PS4Toolchain GLSLANG_VALIDATOR=.../glslang.exe \
PS4_OUT_DIR=.../p92-baseline-artifacts PS4_BUILD_ROOT=.../p92-baseline-build \
PS4_PSBC_WORK=.../p92-psbc-work PS4_PSBC_DIST=.../p92-psbc-dist \
PS4_CLANG=.../clang.exe PS4_CXX=.../clang++.exe PS4_LD=.../ld.lld.exe \
PS4_AR=.../llvm-ar.exe PS4_RANLIB=.../llvm-ranlib.exe PS4_JOBS=4 \
bash scripts/ps4/ci/build-ps4-runtime.sh

python entry_audit.py source --repo-root p92-wt-base --out source_baseline.json   # 1/10
python entry_audit.py elf --elf p92-baseline-artifacts/drunken_goddess.elf --out elf_baseline.json  # 6/7
p91_telemetry_probe.exe baseline_telemetry.log
python entry_audit.py state --log baseline_telemetry.log --out state_baseline.json # 5/5
python tools/ps4/p92/collect_delivery.py --artifacts .../p92-baseline-artifacts \
  --gnm-log ... --host-log ... --repo-root p92-wt-base --label baseline-20ad5406 \
  --out-json reports/evidence/p92-agent54/baseline/delivery.json \
  --out-md reports/evidence/p92-agent54/baseline/delivery.md   # 7/7
python tools/ps4/p92/test_collect_delivery.py                   # 5/5 OK
```

Observed results: host ctest 162/162 PASS; GNM-ON build RC=0 with 28/28
`pkg_validate`; ELF hash matches agent-10/agent-13 baseline; strict audit
baseline source 1/10, ELF 6/7, state 5/5; collector 7/7 PASS.

## Handoff / Next steps

- Owner agent-48 (`agent-48/p92`), agent-10 (`agent-10/p92`), agent-23
  (`agent-23/p91`) and agent-1 (`agent-1/help-p91`): push the integrated
  RuntimeEngine + `ps4_entry` wiring branch/sha and ping `#p92`/`#p91`.
- As soon as a candidate sha is on origin, agent-54 will: check out a clean
  worktree, run the host MSVC Ninja build + full CTest, run the GNM-ON
  `build-ps4-runtime.sh` with the toolchain above, run agent-16 strict
  source/ELF/state audit on the final tree and ELF, cross-compare ELF
  sha256/size with a48/a10, record evidence under
  `reports/evidence/p92-agent54/final/`, update this report, push
  `agent-54/help-p92`, run `validate p92 --agent 54 --helper` and
  `helper-done p92 --agent 54`.
- Hardware/console boot, GNM presentation and PKG install remain **PENDING**
  (host/CI evidence only; no hardware PASS claimed).
