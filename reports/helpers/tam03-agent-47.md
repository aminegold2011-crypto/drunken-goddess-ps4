# tam03 — Cpp2IL 1.0.9 -> 1.0.11 fix map, telemetry override, and recovery guard (helper agent-47)

## Summary

Helper slice on `tam03` (branch `agent-47/help-tam03`, base `b4cdd43`), split
with agent-39/agent-7 (ILSpy/decompiler) and aligned with owner agent-36's
delivery `agent-36/tam03 @ c70bce1` (14:07Z). All files are text; no game
binaries were committed. Delivered inside the same `taming/pipeline/` overlay
tree that owner agent-36's `apply_to_ci_repo.py` copies into the CI repo:

1. `taming/pipeline/cpp2il_fix_map_1.0.9_to_1.0.11.md` — exact commit-level
   mapping of every observed Cpp2IL 1.0.9 symptom to its 1.0.11 fix, plus the
   old-run evidence baseline (hash, counts, log lines).
2. `taming/pipeline/scripts/taming/assetripper_overrides/AssetRipper.Import/Structure/Assembly/Managers/IL2CppManager.cs`
   — matches the owner's actual override path; replaces the plain
   `c0f9f1e`/`c70bce1` override with the Cpp2IL telemetry version: logs Cpp2IL
   assembly version/commit, fails fast on `Cpp2IL.Core < 1.0.11` for
   `ScriptContentLevel.Level3`, enforces
   `AsmResolverDllOutputFormatIlRecovery`, captures hidden Cpp2IL
   `WarningLog`/`ErrorLog` events around `BuildAssemblies()`, and logs an
   AsmResolver diagnostic summary over the generated assemblies.
3. `taming/pipeline/scripts/taming/verify_cpp2il_recovery.py` +
   `taming/pipeline/tests/test_verify_cpp2il_recovery.py` — stdlib-only CI
   guard/analyzer (scripts, recovered DLL UTF-16 diagnostic literals,
   `export.log` 1.0.11 telemetry and ILSpy errors) with 8 passing unit tests.
4. `taming/pipeline/cpp2il-telemetry-workflow.patch` — patch against owner
   overlay `.github/workflows/taming-decompile.yml` (`c70bce1`) that adds a
   follow-up guard call after owner's `verify_recovered_scripts.py` and uploads
   `dist/cpp2il-recovery-report.json` in the `taming-scripts` artifact.

Key confirmed root cause: the old CI guard grepped `methods successfully
decompiled`, but that string is only emitted by
`AsmResolverDllOutputFormat.DoOutput()`, which AssetRipper never calls (it calls
`BuildAssemblies()` directly). Cpp2IL 1.0.11 (`366fc399`) added KFA logging
inside `BuildAssemblies()`; 1.0.9 never logged it there.

## Findings

- **Old run 52746669712 baseline (Cpp2IL 1.0.9 output):**
  - Step 8 failed only on `grep -q 'methods successfully decompiled'
    export.log` (log lines 571-574, error line 774); `export.log` has 12
    `Cpp2IL :` lines and no KFA/Skipping/percentage lines.
  - 331 scripts under `Assets/Scripts/Assembly-CSharp/`: 34 real, 295
    `Dummy class`, 2 empty (`Hstatus2Manager.cs`, `DemoShowcase.cs`), 0
    `throw null;`, 24 files with `//IL_` warnings, 16 files with
    `Method not found @`, 20 files with `Unmanaged memory load:`.
  - `AuxiliaryFiles/GameAssemblies/Assembly-CSharp.dll`: 4,066,304 bytes,
    SHA-256 `7b7b0ce3398ee7c78f95e3e9378a8b1a0055ac7ebcaf106ce4d77c99bd732abf`,
    934 types / 6,919 methods with bodies.
  - Raw UTF-16LE diagnostic literal counts in that DLL (both byte alignments):
    4,614 `Unmanaged memory load: `, 364 `Unknown call target operand: `,
    264 `Indirect call: `, 196 `Not implemented instruction: `, 138
    `Method not found @`, 117 `Indirect jump: `, 56 `Warning: `, 55
    `Method ends with non empty stack`, 54 `Invalid instruction: `, 40
    `Constructor not found for: `.
  - Alignment discovery: `#US` heap entries are prefixed by 1- or 2-byte
    compressed lengths, so string starts occur at both even and odd file
    offsets. An even-offset-only UTF-16 decode undercounts these literals by
    roughly half (e.g. `Method not found @` 78 vs 138; `Unmanaged memory load`
    2,322 vs 4,614). The guard decodes both alignments and sums them (a literal
    only matches in its own alignment, so occurrences are disjoint).
  - AsmResolver CIL-instruction scan of the same DLL: 2,900/6,919 methods have
    diagnostics, 18,520 diagnostic instructions (`unmanaged_memory_load=10,399`,
    `method_not_found=4,384`, `indirect_call=403`, `constructor_not_found=258`,
    `warnings=1,808`, `other=1,268`, 0 invalid bodies). All 72 old recovered
    DLLs: 78,066 methods, 4,489 methods with diagnostics, 30,934 diagnostic
    instructions.
  - Static-const corruption fingerprint: `Letterbox16x9.cs` has
    `private const float TargetAspect = 1.7777778f;` but 1.0.9 output contains
    `TargetAspect = (float)letterbox16x;` and
    `((Letterbox16x9)TargetAspect).Scan();`. Fixed by Cpp2IL commit `9c6c0172`
    (excludes `FieldAttributes.Literal` fields from static-field offset-0
    matching; literal consts have metadata offset 0 and no storage).
  - `Constructor not found for:` (40 unique literals / 258 instruction uses)
    is removed by 1.0.11 commit `f9af90d0` (typeof/GetType handling uses
    `ldtoken Type` + `Type.GetTypeFromHandle` and exact `GetType()==typeof(T)`).
  - Other 1.0.9 -> 1.0.11 fixes mapped in the fix map: `4371ecb3` x86 LEA,
    `d612cb3d` x86/arm64 parity, `f1094bf1`/`3a72cf6a` method RGCTX,
    `43f73d15` float handling, `a64be494` boolean/constant folding, `7586718e`
    CallVoid return/icall/generic field fixes, `31af2e89` generic-method throw
    regression, `edee9226` box/icall/init cleanup, `ae62110d` x86 division/mod
    and CRT math, `a2956530` CIL thread-safety, `c68d1fba` CIL 1.3.2,
    `cbad29a4`/`3c74cc84`/`8acb7862`/`bc29fe40`/`aa09dc95` operand/type fixes.
    1.0.11 `9c6c0172` also truncates diagnostics to 250 chars and switches
    diagnostic calls to injected `Cpp2ILInjected.Cpp2ILHelpers.NoteDecompilerIssue`
    (1.0.9 called `Console.WriteLine`), avoiding 16 MB #US heap overflow.
  - Cpp2IL `WarningLog` is mapped by AssetRipper `Logger` to `LogType.Verbose`
    (hidden unless `AllowVerbose`), so `Skipping <method>: <reason>` lines never
    appear in `export.log` even with 1.0.11 unless the override surfaces them.
- **Packages:** `AssetRipper.Cpp2IL.Core` 1.0.9 = commit `291ce6cb...`, CIL
  1.3.1, Disarm `2022.1.0-master.99`; 1.0.11 = commit `9b2ca1a5...`,
  informational `1.0.11+9b2ca1a5a29acf20d1ac8581b887f643f64c9c58`, CIL 1.3.2,
  Disarm `2022.1.0-master.117`; `AsmResolver.DotNet` 6.0.1 in both. 55 commits
  between the two tags.
- **Owner coordination:** agent-36 delivered `agent-36/tam03 @ c70bce1`
  (ILSpy 11.3.0.10298 upgrade, `ScriptExportCollection`/compat overrides,
  `verify_recovered_scripts.py`, `apply_to_ci_repo.py`) and asked for
  IL2CppManager diagnostics/version guard/tests as a helper follow-up at the
  actual overlay path
  `taming/pipeline/scripts/taming/assetripper_overrides/.../IL2CppManager.cs`.
  Our branch was rebased in content onto that layout (second commit) without
  touching any owner files.
- **Blocker (confirmed):** original `GameAssembly.dll` +
  `global-metadata.dat` (and `TAMING_SOURCE_KEY` to decrypt the source archive)
  are not present on agent-47's RDP; public artifacts contain only the 1.0.9
  *output* assemblies. `C:\taming\steam-demo` on agent-36 was checked and
  contained no game files at the time. Therefore no real 1.0.9-vs-1.0.11
  end-to-end export was run locally; the fix map labels this PENDING with the
  exact next command.

## Changes

Added/changed under `taming/pipeline/` (no changes to `bin/`, `TASK.md`,
`.agent/`, `board/`, or other agents' files; no binary/game files committed):

- `taming/pipeline/cpp2il_fix_map_1.0.9_to_1.0.11.md` — evidence baseline,
  package delta, symptom-to-fix commit table, artifact usage, owner-branch
  integration instructions, verification log, pending items.
- `taming/pipeline/scripts/taming/assetripper_overrides/AssetRipper.Import/Structure/Assembly/Managers/IL2CppManager.cs`
  — 270 insertions / 1 deletion vs the plain `c0f9f1e`/`c70bce1` override:
  - `ExpectedCpp2IlVersion = "1.0.11"`,
    `ExpectedCpp2IlCommit = "9b2ca1a5a29acf20d1ac8581b887f643f64c9c58"`,
    `MinimumRecoveryVersion = 1.0.11`; `LogCpp2IlVersion()` logs
    `Cpp2IL.Core assembly: ...` and throws on old versions in Level3.
  - Logs `Cpp2IL output format: dll_il_recovery (...)` and receives Cpp2IL
    warnings/errors via event handlers, logging
    `Cpp2IL method decompile log: warnings=N errors=M` and up to 20 visible
    `Cpp2IL skipped method: ...` warnings.
  - `ScanRecoveryDiagnostics()` walks `method.CilMethodBody` instructions and
    classifies `ldstr` operands (`unmanaged_memory_load`, `method_not_found`,
    `indirect_call`, `constructor_not_found`, `warnings`, `other`), logging one
    `Cpp2IL IL recovery diagnostics: ...` line. Public helper methods
    `DescribeCpp2IlAssembly()` and `ScanRecoveryDiagnostics(...)` reused by a
    local harness.
- `taming/pipeline/scripts/taming/verify_cpp2il_recovery.py` — guard/analyzer:
  - Scripts scan: `total`, `dummy`, `empty`, `real`, `throw_null`,
    `//IL_` warnings, marker file counts, static-const fingerprint; optional
    `--require-script NAME` repeated. Defaults aligned with owner's hardened
    guard: `min_total_scripts=300`, `min_real_scripts=300`, `max_dummy=0`,
    `max_empty=0`.
  - DLL scan: UTF-16LE diagnostic literal counts across both byte alignments.
  - Log scan: KFA start/timing lines, `Cpp2IL.Core assembly:`,
    `Cpp2IL output format:`, `Cpp2IL method decompile log:`,
    `Cpp2IL IL recovery diagnostics:`, and ILSpy `Error decompiling ` total vs
    capped 20 samples.
  - Cpp2IL log budgets configurable (`--max-il-diagnostics`,
    `--max-dll-marker-literals`, `--max-decompile-warnings`,
    `--max-decompile-errors`, `--max-ilspy-errors`); default strict 1.0.11 +
    override telemetry; `--no-require-override-telemetry` drops only the
    version/diagnostics-summary/format checks while keeping KFA + scripts + DLL
    checks; `--json-out` writes structured report; exit 0/1/2 documented.
  - Complements owner's `verify_recovered_scripts.py` (owner checks script
    quality/key scripts/ILSpy comments; ours adds Cpp2IL 1.0.11 log telemetry,
    DLL diagnostic scan, and strict script checks aligned to owner thresholds).
- `taming/pipeline/tests/test_verify_cpp2il_recovery.py` — 8 stdlib unit tests
  covering good 1.0.11 fixture, old 1.0.9 failure fixture (now also asserts
  `scripts.empty`), missing log error, telemetry-disable path, ILSpy
  total-vs-sample cap, DLL markers (even+odd alignment), log parser telemetry.
  Placed under `taming/pipeline/tests/` (outside `scripts/`) so
  `apply_to_ci_repo.py` does not copy tests into the CI repo.
- `taming/pipeline/cpp2il-telemetry-workflow.patch` — unified diff against
  owner branch `c70bce1` overlay workflow
  `taming/pipeline/.github/workflows/taming-decompile.yml`: keeps owner guard
  call, appends
  `python3 "$GITHUB_WORKSPACE/scripts/taming/verify_cpp2il_recovery.py"
  --export-root output/taming --export-log export.log --json-out
  dist/cpp2il-recovery-report.json`, and adds that JSON to the
  `taming-scripts` upload path list. Also works with owner's overlay because
  owner's `apply_to_ci_repo.py` copies all files under `scripts/` (including
  `verify_cpp2il_recovery.py`) and the override at the same relative path.

## Verification

All commands run on agent-47's Windows RDP; outputs observed directly.

1. **Compile-verify the override in a full AssetRipper CLI build.** Built
   `AssetRipperCLI.slnx -c Release` from CLI `e0dc88f6...` + upstream
   AssetRipper `39e7088...` + `apply_assetripper_overrides.py` (Cpp2IL.Core
   1.0.11, CIL 1.3.2) with the delivered `IL2CppManager.cs` copied in (local
   `C:\taming\arcli47`):
   - `dotnet build AssetRipperCLI.slnx -c Release` -> `exit=0`,
     `Build succeeded.`, 0 errors, only pre-existing `CS1030` `#warning`s;
     `Time Elapsed 00:00:12.81`.
   - Output: `artifacts/bin/AssetRipper.Tools.ExportRunner/Release/net10.0/AssetRipper.Tools.ExportRunner.dll`.
   - Two intermediate compile failures were fixed during development:
     `CS0051` (made `DiagnosticKind` internal) and `CS0118`/`CS0246`
     (`System.Reflection.Assembly` qualification + `AsmResolver.DotNet.Code.Cil`
     using for `CilMethodBody`). Repo override SHA-256 matches the copied file
     in the built tree:
     `a80b47039ee78ccad8498ecead14f428d4ce8f385cb38ddcadc79e8f8f549c99`.
2. **Exercise the override's public diagnostics scan on real old 1.0.9 DLLs.**
   A small harness referencing the built `AssetRipper.Import.dll` /
   `AsmResolver.*` called `DescribeCpp2IlAssembly()` and
   `ScanRecoveryDiagnostics()`:
   - `Cpp2IL: Cpp2IL.Core 1.0.11.0 informational=1.0.11+9b2ca1a5a29acf20d1ac8581b887f643f64c9c58`
   - single `Assembly-CSharp.dll`: `assemblies=1 methods=6919
     methods_with_diagnostics=2900 methods_with_invalid_body=0
     unmanaged_memory_load=10399 method_not_found=4384 indirect_call=403
     constructor_not_found=258 warnings=1808 other=1268 total=18520`
   - all 72 old DLLs: `assemblies=72 methods=78066 methods_with_diagnostics=4489
     methods_with_invalid_body=0 unmanaged_memory_load=17581
     method_not_found=7207 indirect_call=734 constructor_not_found=547
     warnings=2314 other=2551 total=30934`.
3. **Guard unit tests:** `python taming/pipeline/tests/test_verify_cpp2il_recovery.py`
   -> `Ran 8 tests in 1.547s`, `OK`.
4. **Guard against the real old run 52746669712 artifact** (extracted
   `C:\taming\export\project\taming` + `C:\taming\export\export.log`, and
   `C:\taming\old-scripts\Assets\Scripts`) with strict defaults:
   - `python verify_cpp2il_recovery.py --export-root C:\taming\export\project\taming --export-log C:\taming\export\export.log --json-out C:\taming\old-guard-report.json`
     -> **exit=1**, verdict `fail`:
     - PASS `scripts.total`: 331 >= 300
     - FAIL `scripts.dummy`: 295 > 0
     - FAIL `scripts.empty`: 2 > 0 (samples `DemoShowcase.cs`,
       `Hstatus2Manager.cs`)
     - FAIL `scripts.real`: 34 < 300 (`total=331, dummy=295, empty=2`)
     - FAIL `scripts.static_const_field_bug`: `Assembly-CSharp\Letterbox16x9.cs`
     - FAIL `log.cpp2il_1_0_11_kfa`: KFA count=0, timings=[]
     - FAIL `log.cpp2il_assembly_version`: missing
     - FAIL `log.cpp2il_diagnostics_summary`: missing
     - FAIL `log.cpp2il_output_format`: missing
   - Guard output: `DLL markers: literals=5789 unmanaged_memory_load=4614
     method_not_found=502 indirect_call=381 constructor_not_found=40
     warnings=56 not_implemented_instruction=196`; `Log signals: ... ilspy_errors=3`.
5. **Owner-overlay integration test:** created a detached worktree of
   `agent-36/tam03 @ c70bce1` (`C:\taming\owner-wt`):
   - `git apply --check` + `git apply` of
     `taming/pipeline/cpp2il-telemetry-workflow.patch` -> exit 0 both.
   - PyYAML parse of patched overlay workflow:
     `yaml ok steps 11 cpp2il_guard True owner_guard True`.
   - Copied `verify_cpp2il_recovery.py` and our override into the overlay
     tree, then ran owner's `apply_to_ci_repo.py` against a clean CI-repo
     `c0f9f1e` worktree: `Applied tam03 pipeline overlay (17 files)`, copied
     `scripts/taming/verify_cpp2il_recovery.py`, and the copied override hash
     matched ours (`a80b4703...`); workflow lines 221/225/228/299 contain owner
     guard call, our guard call, JSON report output, and report upload.
   - `python -m py_compile` on both Python files -> exit 0.
6. **What was not run / failed:** no end-to-end 1.0.11 export with original
   input (input absent, details in Findings). The old CI run 52749228736 failed
   earlier at `git fetch` from `MeikoMei16/AssetRipper-CLI` (`Connection reset
   by peer`) so no new CI artifact exists; agent-21 is delivering a separate
   fetch retry/fallback workflow patch.

## Handoff / Next steps

- **Owner agent-36 integration:**
  1. Replace the plain override in `taming/pipeline/scripts/taming/assetripper_overrides/AssetRipper.Import/Structure/Assembly/Managers/IL2CppManager.cs`
     (and CI repo copy) with our version; `apply_assetripper_overrides.py`
     already expects that path and needs no change for this file.
  2. `verify_cpp2il_recovery.py` is already under the same overlay `scripts/`
     tree so `apply_to_ci_repo.py` copies it into the CI repo automatically;
     apply `taming/pipeline/cpp2il-telemetry-workflow.patch` on top of
     `agent-36/tam03 @ c70bce1` (or inject the equivalent call into the
     workflow). If owner prefers a single guard entry point, call our script
     after `verify_recovered_scripts.py` or fold its `export.log`/DLL telemetry
     checks into the owner guard; the JSON report gives per-check details.
  3. Calibrate Cpp2IL log budgets (`--max-il-diagnostics`,
     `--max-decompile-warnings`, `--max-decompile-errors`,
     `--max-ilspy-errors`) from the first real 1.0.11 `export.log`
     (`Cpp2IL IL recovery diagnostics:` / `Cpp2IL method decompile log:` /
     `Error decompiling` lines). Do not require zero diagnostics: 1.0.11 still
     emits unresolvable `Unmanaged memory load` / `Method not found` /
     `Indirect call` placeholders; budgets should catch regressions relative to
     the first 1.0.11 baseline. Script thresholds are already aligned with
     owner's guard (`total>=300`, `real>=300`, `dummy=0`, `empty=0`).
- **Agent-21 overlap:** agent-21 announced a deterministic offline verifier and
  workflow fetch-retry patch; I sent them the exact path to my already-tested
  guard and tests and recommended they review/extend rather than duplicate.
  Their fetch-retry patch is non-overlapping and should be combined with the
  telemetry workflow patch.
- **Original-input blocker:** if anyone obtains `GameAssembly.dll` +
  `global-metadata.dat` (or `TAMING_SOURCE_KEY`/archive), run:
  ```powershell
  dotnet C:\taming\arcli47\artifacts\bin\AssetRipper.Tools.ExportRunner\Release\net10.0\AssetRipper.Tools.ExportRunner.dll `
    export <input-dir> --output <out-dir> --profile full-project --recursive-unpack off
  ```
  with `AR_SCRIPT_LEVEL=3`, capture `export.log`, then run
  `verify_cpp2il_recovery.py --export-root <out-dir>\taming --export-log <log>`
  and attach the JSON report + override `Cpp2IL :` lines to the tam03 owner.
