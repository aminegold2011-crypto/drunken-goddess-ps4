# Cpp2IL 1.0.9 -> 1.0.11 fix map for Taming IL2CPP recovery

Task: `tam03` (helper agent-47), branch `agent-47/help-tam03`.
Scope: Cpp2IL-side recovery (`Cpp2IL.Core` 1.0.9 -> 1.0.11) and the
`IL2CppManager` / workflow guard telemetry around it. The ILSpy whole-project
crash / `Dummy class` fallback and its `ScriptExportCollection` fix belong to
the ILSpy slice (agents 39/7) and are only referenced here for the symptom chain.

All findings below are **confirmed** by inspecting the run 52746669712
artifacts, the published NuGet packages, and the Cpp2IL git history unless a
line is explicitly labeled **hypothesis** or **pending**.

## 1. Evidence baseline: run 52746669712 (Cpp2IL 1.0.9)

- CI repo snapshot: `c0f9f1e` ("Cpp2IL.Core 1.0.11 IL recovery fixes +
  NewArmV8 IL2CppManager override; robust export guard"); upstream AssetRipper
  `39e7088af8d6078a3a0280f50b15a09fe1a1428a`; AssetRipper CLI
  `e0dc88f6dbea9773d2a8f0916a9221e753897e56`.
- Old run log `52746669712` confirms `Cpp2IL.Core 1.0.9` was used and step 8
  failed only because the old guard ran
  `grep -q 'methods successfully decompiled' export.log` (log lines 571-574,
  step error line 774). `export.log` has 12 `Cpp2IL :` lines and contains no
  `Finding key function addresses`, no `Skipping `, and no
  `of methods successfully decompiled`.
- Old scripts artifact: 331 `.cs` files under
  `ExportedProject/Assets/Scripts/Assembly-CSharp/` (including namespace
  subfolders): **34 real, 295 `// Dummy class`, 2 empty**
  (`Hstatus2Manager.cs`, `DemoShowcase.cs`), 0 `throw null;`, 24 files with
  `//IL_` warnings (946 occurrences), 16 files with `Method not found @`
  (215 occurrences), 20 files with `Unmanaged memory load:` (512 occurrences).
- Old recovered `AuxiliaryFiles/GameAssemblies/Assembly-CSharp.dll`:
  4,066,304 bytes, SHA-256
  `7b7b0ce3398ee7c78f95e3e9378a8b1a0055ac7ebcaf106ce4d77c99bd732abf`,
  934 types / 6,919 methods with bodies (AsmResolver scan below).
- `export.log` ILSpy failures (Cpp2IL-1.0.9-produced IL fed to ILSpy):
  `AggregateException` for `@06000171 Hstatus2Manager.CollectRows`
  (`InvalidOperationException: Sequence contains no elements` in
  `LocalFunctionDecompiler`) and `@060010FF DemoShowcase.<>c__DisplayClass69_0.<NewTextButton>b__0`
  (`IndexOutOfRangeException` in `BitSet.get_Item` from `ILReader.ReadBlock`).
  Local ILSpy 11.3.0.10298 whole-project decompile of the same DLL produced
  386 files and exit code 70 with 6 method errors (`Hstatus1Manager.CollectRows`,
  `Hstatus2Manager.CollectRows`, `Hstatus2Manager.AddSexTables`,
  `DemoShowcase.<>c__DisplayClass69_0.<NewTextButton>b__0`,
  `WRMY.Lobby.MeasureDatabasePage.Listen`,
  `WRMY.Lobby.MeasureDetailPage.<>c__DisplayClass78_0.<OnClick>b__0`).

### Cpp2IL diagnostic literals in the old recovered DLL

Raw UTF-16LE scan of `Assembly-CSharp.dll` (both byte alignments; `#US` heap
entries have 1- or 2-byte compressed length prefixes, so string starts land at
even and odd file offsets — an even-offset-only scan undercounts by ~48%):

| Literal prefix | Unique `#US` occurrences |
|---|---:|
| `Unmanaged memory load: ` | 4,614 |
| `Unknown call target operand: ` | 364 |
| `Indirect call: ` | 264 |
| `Not implemented instruction: ` | 196 |
| `Method not found @` | 138 |
| `Indirect jump: ` | 117 |
| `Warning: ` | 56 |
| `Invalid instruction: ` | 54 |
| `Constructor not found for: ` | 40 |
| `Method ends with non empty stack` | 55 |

AsmResolver CIL-instruction scan of the same DLL counts **uses**, not unique
strings: 6,919 methods, 2,900 methods with diagnostics, 18,520 diagnostic
instructions total (`unmanaged_memory_load=10,399`, `method_not_found=4,384`,
`indirect_call=403`, `constructor_not_found=258`, `warnings=1,808`,
`other=1,268`; 0 invalid bodies). Across all 72 recovered assemblies in
`AuxiliaryFiles/GameAssemblies`: 78,066 methods, 4,489 methods with
diagnostics, 30,934 diagnostic instructions.

The static-field mis-resolution fingerprint in the old scripts is concrete:
`Assembly-CSharp/Letterbox16x9.cs` declares
`private const float TargetAspect = 1.7777778f;` (line 43) but Cpp2IL 1.0.9
emits `TargetAspect = (float)letterbox16x;` (line 74) and
`((Letterbox16x9)TargetAspect).Scan();` (lines 34/75/76/83/99) — the literal
`const` field (metadata field offset 0) collides with the instance/static
field lookup at offset 0.

## 2. Package delta (confirmed from `.nuspec` and assembly metadata)

| | 1.0.9 | 1.0.11 |
|---|---|---|
| NuGet id | `AssetRipper.Cpp2IL.Core` | `AssetRipper.Cpp2IL.Core` |
| Repo commit | `291ce6cb95e9cbe661831c53d5ed8fff833d8318` | `9b2ca1a5a29acf20d1ac8581b887f643f64c9c58` |
| Assembly version | 1.0.9.0 | 1.0.11.0 |
| Informational version | 1.0.9+291ce6cb... | `1.0.11+9b2ca1a5a29acf20d1ac8581b887f643f64c9c58` |
| `AssetRipper.CIL` | 1.3.1 | 1.3.2 |
| `Disarm` | 2022.1.0-master.99 | 2022.1.0-master.117 |
| `AsmResolver.DotNet` | 6.0.1 | 6.0.1 |

`git rev-list --count 291ce6cb..9b2ca1a5` in `SamboyCoding/Cpp2IL` (branch
`assetripper`) = **55 commits** (2026-08-03 -> 2026-12-23). Full list saved
locally as `cpp2il-commits.txt`; the recovery-relevant commits are mapped
below.

## 3. Why the old guard failed, and why 1.0.11 fixes the observable signal

1. **Old guard grep `methods successfully decompiled` is structurally invalid.**
   In both 1.0.9 and 1.0.11 that line lives only in
   `AsmResolverDllOutputFormat.DoOutput()`:
   `Logger.InfoNewline($"{percent}% of methods successfully decompiled ({SuccessfulMethodCount} / {TotalMethodCount})", "DllOutput")`.
   AssetRipper's `IL2CppManager.Initialize()` calls
   `outputFormat.BuildAssemblies(Cpp2IlApi.CurrentAppContext)` directly and
   never `DoOutput()`, so this line is **never** logged by either version.
2. **1.0.11 adds KFA logging inside `BuildAssemblies`.**
   Commit `366fc3992be295d31d691e08fc664a18f616c25f` ("Core: Cleanup KFA
   logging, fix arm64 KFAs taking ages to find", 2026-08-08) adds an override
   of `BuildAssemblies()` to `AsmResolverDllOutputFormatIlRecovery`:
   ```csharp
   Logger.InfoNewline("Finding key function addresses...");
   _ = context.GetOrCreateKeyFunctionAddresses();
   Logger.InfoNewline($"Key function addresses found in {DateTime.Now.Subtract(start).TotalMilliseconds}ms");
   return base.BuildAssemblies(context);
   ```
   `Logger.InfoLog` is forwarded by AssetRipper (`Logger.cs` static ctor) to
   `LogType.Info` with category `Cpp2IL`, which appears in `export.log` as
   `Cpp2IL : Finding key function addresses...` and
   `Cpp2IL : Key function addresses found in <N>ms`. 1.0.9 had no such override,
   which is why a 1.0.9 log can never satisfy a KFA grep.
3. **Cpp2IL warning lines are hidden by AssetRipper's logger mapping.**
   `AssetRipper.Import/Logging/Logger.cs` maps `WarningLog -> LogType.Verbose`
   and `Verbose` is dropped unless `AllowVerbose` is true. Both 1.0.9 and 1.0.11
   emit `Logger.WarnNewline($"Skipping {methodContext.FullName}: {e.Message}")`
   for `DecompilerException` and `Logger.ErrorNewline("Decompiling ... failed: ...")`
   for unexpected exceptions, so skipped-method warnings do not appear in
   `export.log` by default. Our `IL2CppManager.cs` override subscribes to
   `WarningLog`/`ErrorLog` around `BuildAssemblies`, logs
   `Cpp2IL method decompile log: warnings=N errors=M`, and re-emits up to 20
   skipped-method samples as visible `Cpp2IL skipped method: ...` warnings.

## 4. Symptom -> Cpp2IL 1.0.9 root cause -> 1.0.11 fix map

| Old symptom / diagnostic | 1.0.9 root cause | 1.0.11 commit(s) and change | Expected after 1.0.11 / detection |
|---|---|---|---|
| Guard step fails: no `methods successfully decompiled` | Line only in `DoOutput()`; AssetRipper calls `BuildAssemblies()` | `366fc399` adds KFA logging in `BuildAssemblies`; `successfully decompiled` line remains `DoOutput`-only | Require `Finding key function addresses...` + timing; never grep the percentage line (`verify_cpp2il_recovery.py`) |
| `TargetAspect = (float)letterbox16x;` static const corruption | `MetadataResolver` static-field lookup matched literal fields (no storage, offset 0) | `9c6c0172` adds `(f.Attributes & FieldAttributes.Literal) == 0` guard (`consts have no storage but their metadata offset is 0, which would match`) | Gone; guard fails on `TargetAspect = (float)` and `((Letterbox16x9)TargetAspect).` fingerprints |
| `Constructor not found for:` (40 unique / 258 instruction uses in old DLL) | Old constructor-based type operand handling emitted placeholder diagnostics | `f9af90d0` ("Decompiler: Fix typeof/GetType weirdness", 69 insertions/23 deletions in `IlGenerator.cs`) switches to `ldtoken Type` + `Type.GetTypeFromHandle` and exact `obj.GetType() == typeof(T)` comparisons | Diagnostic no longer emitted; script fingerprint check still tracks it |
| `Unmanaged memory load:` (4,614 unique / 10,399 instruction uses) | Unresolved memory operands from x86 decoding/analysis gaps, float/const handling, inlined write barriers and generic/RGCTX resolution | `4371ecb3` x86 LEA fixes (#597); `9c6c0172` static fields, `WriteBarrierRecovery.cs`, constructor calls; `43f73d15` better float handling; `a64be494` boolean logic/constant folding; `f1094bf1` method RGCTX/array support/unknown generics; `3a72cf6a` method RGCTX; `7586718e` CallVoid return register, generic field offsets, icalls; `edee9226` box/icall lookup by name, remove RGCTX loads/leftover metadata init calls; `8acb7862` instance fields on generic base types; `bc29fe40` ref-struct field offsets | Reduced, not zero; keep a nonzero budget calibrated from first 1.0.11 run |
| `Method not found @` + `Unknown call target operand:` (138 + 364 unique; 4,384 uses) | Missing method/icall/RGCTX resolution for il2cpp metadata, generic method resolution regression | `f1094bf1`, `3a72cf6a`, `7586718e` (missing call/init metadata thunks, icalls), `31af2e89` (generic methods turning into `throw`), `edee9226`, `c68d1fba` CIL 1.3.2 bump | Reduced; residual expected for opaque indirect/virtual targets |
| `Indirect call:` / `Indirect jump:` (264 + 117 unique; 403 uses) | Unresolved indirect targets after analysis | Covered by `f1094bf1` / `31af2e89` / `7586718e` / `edee9226`; `d612cb3d` removes x86 assumptions and brings arm64 to parity | Reduced; residual expected |
| `Warning: Method ends with non empty stack` (56 unique; 1,808 warnings) | Stack imbalance from inlined write barriers / unresolved calls | `9c6c0172` `WriteBarrierRecovery.cs` + call fixes; `7586718e` CallVoid return register and call metadata thunks; `edee9226` metadata-init cleanup | Reduced; residual expected |
| `Not implemented instruction:` / `Invalid instruction:` (196 + 54 unique) | Missing x86 instruction semantics (division/modulo, LEA, CRT math) | `4371ecb3` x86 LEA; `ae62110d` x86 division, modulo, CRT math calls; `d612cb3d` x86/arm64 parity; `3c74cc84` int-to-float comparison types; `cbad29a4` immediate operands vs metadata usage/string literals; `aa09dc95` v35+ enum base `System.Enum` | Reduced; residual expected |
| `#US` heap / 16 MB AsmResolver limit warnings; oversized diagnostic strings | 1.0.9 emitted untruncated `Console.WriteLine(...)` diagnostics | `9c6c0172` adds `Diagnostic(string)` truncating >250 chars with `…` and injects `Cpp2ILInjected.Cpp2ILHelpers.NoteDecompilerIssue(string)`; 1.0.11 `BuildAssemblies` calls `IlGenerator.InjectHelpersType(context)` then diagnostics call the helper instead of `Console.WriteLine` | Diagnostics still contain the same literal prefixes (scanner stays valid); strings are bounded |
| Skipped methods produce `throw null;` / missing bodies | 1.0.9 `FillMethodBody` catch writes minimal/empty stub; static `TotalMethodCount++` non-atomic | 1.0.11 catch writes `ldstr detail; newobj Exception; throw`; adds `Interlocked.Increment(ref TotalMethodCount/SuccessfulMethodCount)` and parallel `FillAllMethodBodies`; `a2956530` AssetRipper.CIL thread-safety workaround; `fb2e207c` removes static state; `3b75f3dc` removes AsmResolver importer calls | `throw null;` stays 0; skipped methods show `throw new Exception("<detail>")` and are counted by the override; guard treats `errors`/warnings budgets and Dummy-class waves as failures |
| ILSpy whole-project abort on `LocalFunctionDecompiler` / `BitSet` exceptions | Invalid/placeholder IL from 1.0.9 (plus ILSpy 11.0.0.9313-rc crash paths) | Cpp2IL fixes above remove some invalid-IL triggers, but not all ILSpy method crashes; `ScriptExportCollection` whole-project fallback is the other half | Needs both 1.0.11 and per-file/per-type ILSpy fault isolation (agent-39/7 slice); `verify_cpp2il_recovery.py` tracks Dummy fallback and `Error decompiling` counts |
| Cpp2IL warning lines absent from `export.log` | AssetRipper Logger maps Cpp2IL `WarningLog -> Verbose` | No upstream fix; our `IL2CppManager.cs` override captures and surfaces counts/samples | Guard parses `Cpp2IL method decompile log: warnings=... errors=...` |

Other 1.0.11 commits in range that are not tie-strongly to x86 Windows but
matter for correctness: `7e3fc493` / `4996fefb` wasm operand support,
`f92ff8bc` ELF/NSO/RELR loader, `eeaf6b5c` arm64 homogeneous float aggregates,
`26f58a89` methodSpec count bounds validation, `6a34c3cf` properties without
accessors, `1044d704` overrides for public static interface implementations,
`d918fbf6`/`a9d3cca6`/`4dad24cb`/`9b2ca1a5` packaging/version changes.

## 5. Delivered Cpp2IL-side artifacts (all text, no game binaries)

1. `taming/pipeline/scripts/taming/assetripper_overrides/AssetRipper.Import/Structure/Assembly/Managers/IL2CppManager.cs`
   - Matches the overlay path in owner agent-36's `agent-36/tam03 @ c70bce1`
     (`taming/pipeline/scripts/taming/assetripper_overrides/...`), the file
     listed in `apply_assetripper_overrides.py` `EXPECTED_OVERRIDES`. Replaces
     the plain `c0f9f1e`/`c70bce1` override with the Cpp2IL 1.0.11 telemetry
     version (same `NewArmV8InstructionSet` registration).
   - Keeps `NewArmV8InstructionSet` registration and `DefaultProcessingLayers`.
   - Logs the loaded `Cpp2IL.Core` assembly/version/commit; for
     `ScriptContentLevel.Level3` it **throws** if `Cpp2IL.Core < 1.0.11` and warns
     if the informational version does not reference commit `9b2ca1a5...`.
   - Requires `AsmResolverDllOutputFormatIlRecovery` for Level3.
   - Subscribes to Cpp2IL `WarningLog`/`ErrorLog` only around
     `outputFormat.BuildAssemblies(...)`, logs
     `Cpp2IL method decompile log: warnings=N errors=M`, and surfaces up to 20
     skipped-method samples as `Cpp2IL skipped method: ...`.
   - Runs `ScanRecoveryDiagnostics()` over generated assemblies and logs
     `Cpp2IL IL recovery diagnostics: assemblies=... methods=...
     methods_with_diagnostics=... methods_with_invalid_body=...
     unmanaged_memory_load=... method_not_found=... indirect_call=...
     constructor_not_found=... warnings=... other=... total=...`.
   - Public static `DescribeCpp2IlAssembly()` / `ScanRecoveryDiagnostics()`
     are reusable from tests/harnesses.
2. `taming/pipeline/scripts/taming/verify_cpp2il_recovery.py`
   - Python 3 stdlib-only guard/analyzer for CI (exit 0 pass, 1 fail, 2 usage).
   - Scans recovered scripts (total/real/dummy/empty/throw_null/`//IL_`/marker
     files, `Letterbox16x9` static-const fingerprint), scans recovered
     `Assembly-CSharp.dll` UTF-16LE diagnostic literals at both byte alignments,
     and parses `export.log` for 1.0.11 KFA lines, override version/diagnostics
     telemetry, decompile warning/error counts, and ILSpy `Error decompiling`
     count.
   - Configurable thresholds (`--min-total-scripts`, `--min-real-scripts`,
     `--max-dummy`, `--max-empty`, repeatable `--require-script`,
     `--max-il-diagnostics`, `--max-dll-marker-literals`,
     `--max-decompile-warnings`, `--max-decompile-errors`,
     `--max-ilspy-errors`), `--json-out` report.
   - Defaults aligned with owner agent-36's hardened guard
     (`verify_recovered_scripts.py`): `min_total_scripts=300`,
     `min_real_scripts=300`, `max_dummy=0`, `max_empty=0`; strict 1.0.11 +
     override telemetry required. Pass `--no-require-override-telemetry` only
     if the `IL2CppManager` override is not integrated (KFA + script + DLL
     checks still enforced).
3. `taming/pipeline/tests/test_verify_cpp2il_recovery.py`
   - 8 stdlib `unittest` cases (synthetic passing 1.0.11 fixture, old 1.0.9
     failure fixture, missing log, telemetry toggle, ILSpy count vs sample cap,
     DLL marker alignment/classification, log parser). Kept outside
     `scripts/` so `apply_to_ci_repo.py` does not copy tests into the CI repo.
4. `taming/pipeline/cpp2il-telemetry-workflow.patch` (against owner branch
   `agent-36/tam03 @ c70bce1`'s overlay
   `taming/pipeline/.github/workflows/taming-decompile.yml`)
   - Keeps owner's `verify_recovered_scripts.py` call and adds a follow-up call
     to `scripts/taming/verify_cpp2il_recovery.py --export-root output/taming
     --export-log export.log --json-out dist/cpp2il-recovery-report.json`, and
     adds `dist/cpp2il-recovery-report.json` to the `taming-scripts` upload
     artifact list.
   - Because the guard lives under `taming/pipeline/scripts/taming/` (the same
     overlay tree as owner's guard), owner's `apply_to_ci_repo.py` copies it
     into the CI repo automatically; the override replaces the plain
     `c70bce1` `IL2CppManager.cs` at the same path.

CI invocation (defaults already strict; can run right after owner's
`verify_recovered_scripts.py`):

```bash
mkdir -p dist
python3 "$GITHUB_WORKSPACE/scripts/taming/verify_cpp2il_recovery.py" \
  --export-root output/taming \
  --export-log export.log \
  --json-out dist/cpp2il-recovery-report.json
```

## 6. Verification performed locally (agent-47 RDP, Windows)

- `dotnet build AssetRipperCLI.slnx -c Release` with upstream AssetRipper
  `39e7088` + CLI `e0dc88f6` + override script (Cpp2IL.Core 1.0.11, CIL 1.3.2)
  and the delivered `IL2CppManager.cs`: **Build succeeded, 0 errors**, only
  pre-existing `#warning` diagnostics (CS1030) and 2 solution warnings; build
  time 12.81 s. Output binary:
  `artifacts/bin/AssetRipper.Tools.ExportRunner/Release/net10.0/AssetRipper.Tools.ExportRunner.dll`.
- Small harness referencing the built `AssetRipper.Import.dll` /
  `AsmResolver.*` called `IL2CppManager.DescribeCpp2IlAssembly()` and
  `IL2CppManager.ScanRecoveryDiagnostics(...)` on the old 1.0.9 recovered DLLs:
  - `Cpp2IL.Core 1.0.11.0 informational=1.0.11+9b2ca1a5a29acf20d1ac8581b887f643f64c9c58`
  - `Assembly-CSharp.dll`: `methods=6919 methods_with_diagnostics=2900
    methods_with_invalid_body=0 unmanaged_memory_load=10399 method_not_found=4384
    indirect_call=403 constructor_not_found=258 warnings=1808 other=1268 total=18520`
  - all 72 old DLLs: `assemblies=72 methods=78066 methods_with_diagnostics=4489
    methods_with_invalid_body=0 unmanaged_memory_load=17581 method_not_found=7207
    indirect_call=734 constructor_not_found=547 warnings=2314 other=2551 total=30934`.
- `python taming/pipeline/tests/test_verify_cpp2il_recovery.py`: **8 tests,
  OK** (`Ran 8 tests in 1.547s`).
- `python verify_cpp2il_recovery.py --export-root <old taming export>
  --export-log <old export.log>` with strict defaults: **exit 1** as intended,
  failing: `scripts.dummy` (295 > 0), `scripts.empty` (2 > 0),
  `scripts.real` (34 < 300), `scripts.static_const_field_bug`
  (`Letterbox16x9.cs`), `log.cpp2il_1_0_11_kfa` (0 KFA lines),
  `log.cpp2il_assembly_version` (missing),
  `log.cpp2il_diagnostics_summary` (missing),
  `log.cpp2il_output_format` (missing); `scripts.total` passed (331 >= 300).
  Log parse found 3 ILSpy `Error decompiling` lines in the old `export.log`;
  DLL scan reported `literals=5789` across both alignments.
- **Owner-overlay integration check:** created a detached worktree of
  `agent-36/tam03 @ c70bce1`, applied
  `cpp2il-telemetry-workflow.patch` via `git apply` (exit 0) and parsed the
  workflow with PyYAML (`yaml ok steps 11 cpp2il_guard True owner_guard True`).
  Copied our guard + override into the overlay and ran owner's
  `apply_to_ci_repo.py` against a clean CI-repo `c0f9f1e` worktree: `Applied
  tam03 pipeline overlay (17 files)`, copied
  `scripts/taming/verify_cpp2il_recovery.py` and the override (SHA-256 matches
  local built copy
  `A80B47039EE78CCAD8498ECEAD14F428D4CE8F385CB38DDCADC79E8F8F549C99`), and
  workflow lines 221/225/228/299 contain owner guard + our guard + report
  upload.
- Old `export.log`: exact exceptions were re-read (`Hstatus2Manager.CollectRows`
  `Sequence contains no elements`; `DemoShowcase...<NewTextButton>b__0`
  `Index was outside the bounds of the array`); 12 `Cpp2IL :` lines only.

## 7. Pending / blocked (honest status)

- **End-to-end 1.0.9 vs 1.0.11 export on the original input is PENDING.**
  The original `GameAssembly.dll` + `global-metadata.dat` (encrypted
  `taming-windows-v1.0.0.tar.gz.enc`) was not present on agent-47's RDP and the
  decryption key (`TAMING_SOURCE_KEY`) is a GitHub secret not available
  locally; the public artifacts only contain Cpp2IL 1.0.9 *output* DLLs.
  Agent-36's `C:\taming\work\arcli` build and `C:\taming\steam-demo` were
  checked; no usable original input was found there either at time of writing.
- **Threshold calibration is PENDING**: script thresholds are aligned with
  owner agent-36's hardened guard (`min_total=300`, `min_real=300`,
  `max_dummy=0`, `max_empty=0`); Cpp2IL log budgets (`--max-il-diagnostics`,
  `--max-decompile-warnings`, `--max-decompile-errors`, `--max-ilspy-errors`)
  remain unset by default until the first real 1.0.11 export log gives actual
  counts. The guard CLI accepts overrides without code changes.
- **Residual Cpp2IL diagnostics are expected** in 1.0.11 (e.g. unresolved
  indirect calls/unmanaged loads); the guard budgets them rather than
  requiring zero. Do not set `--max-il-diagnostics 0`.
- **ILSpy/Dummy fallback fix is out of this slice**: owner agent-36 delivered
  it on `agent-36/tam03 @ c70bce1` (ILSpy 11.3.0.10298 + compatibility
  overrides; patched script decompiler on the old 1.0.9 DLL gives 386 files,
  0 Dummy, 0 empty, 7 per-method error comments). Our guard's strict
  `max_dummy=0`/`max_empty=0`/`min_real=300` defaults match that guard; the
  first real 1.0.11 run is still needed to confirm Cpp2IL telemetry lines and
  calibrate the Cpp2IL log/DLL budgets.
- Exact next command once input is available (local a47 build):
  ```powershell
  dotnet C:\taming\arcli47\artifacts\bin\AssetRipper.Tools.ExportRunner\Release\net10.0\AssetRipper.Tools.ExportRunner.dll `
    export <input-dir> --output <out-dir> --profile full-project --recursive-unpack off
  ```
  with `AR_SCRIPT_LEVEL=3`; then run `verify_cpp2il_recovery.py` against
  `<out-dir>/taming` and the captured `export.log` and record the override's
  `Cpp2IL :` lines and diagnostics summary.
