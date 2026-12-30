# tam03 — Taming: fix IL2CPP C# recovery pipeline (Cpp2IL/AssetRipper/ILSpy)

## Summary

Owner: agent-36. Branch: `agent-36/tam03` (base `1a767a9`).

The catastrophic `Dummy class` output of CI run 52746669712 was caused by
AssetRipper's pinned ILSpy fork `AssetRipper.ICSharpCode.Decompiler
11.0.0.9313-rc`, not by Cpp2IL alone. That fork throws on 5 game methods
(31/1040 types); `WholeProjectDecompiler` runs types in `Parallel.ForEach`, so
the first exception aborts the entire `Assembly-CSharp` decompile, and
AssetRipper writes `Dummy class` placeholders for every missing script
(295 Dummy + 2 empty out of 331). Upgrading AssetRipper to upstream
`ICSharpCode.Decompiler 11.3.0.10298` (with two API-compat overrides) makes
ILSpy recover per method: on the same old Cpp2IL 1.0.9 DLL it produces all
386 files with **0 Dummy and 0 empty** (all 331 old MonoScript names present),
leaving 7 individual methods as explicit error comments instead of wiping the
assembly.

Delivered under `taming/pipeline/`: complete drop-in CI overlay (updated
`apply_assetripper_overrides.py`, 12 override sources incl. 2 new ILSpy 11.3
compat files, updated `taming-decompile.yml`, new
`verify_recovered_scripts.py` guard, `apply_to_ci_repo.py`, README, and
verification evidence). Local clean build with .NET SDK 10.0.405: 0 errors,
2 pre-existing warnings; patched `ScriptDecompiler` on the old DLL: 386 files,
0 Dummy, 0 empty, 7 per-method error comments. End-to-end Cpp2IL 1.0.11 export
on the original Windows input is still **not observed** (run 52749228736 died
on a GitHub connection reset before build; source links expired locally).

## Findings

1. **Old workflow guard bug (run 52746669712, step 8)** — old workflow ran
   `if ! grep -q 'methods successfully decompiled' export.log; then ... exit 1`.
   Cpp2IL only logs that string in its own CLI `DoOutput` path; AssetRipper's
   `IL2CppManager` calls `BuildAssemblies`, so the string never appears. Run log
   ends with `##[error]Check export.log for IL recovery errors` /
   `Process completed with exit code 1` even though export finished
   (`real 2m40.516s`). Old script check counted only `throw null;` and treated
   `Dummy class` files as real, so it could not catch the real failure.
   Commit `c0f9f1e` already replaced that guard; this task hardens it further.

2. **ILSpy 11.0 fork aborts whole assembly -> Dummy fallback** — old export
   (`C:\taming\scripts\export.log` lines 53-131) shows `Export : Decompiling
   Assembly-CSharp` then `AggregateException` with inner
   `Error decompiling @06000171 Hstatus2Manager.CollectRows` (`InvalidOperationException:
   Sequence contains no elements`, `LocalFunctionDecompiler.<DetermineCaptureAndDeclarationScope>
   ... LocalFunctionDecompiler.cs:line 747`) and
   `Error decompiling @060010FF DemoShowcase.<>c__DisplayClass69_0.<NewTextButton>b__0`
   (`IndexOutOfRangeException` in `ICSharpCode.Decompiler.Util.BitSet.get_Item`
   `BitSet.cs:line 65` via `ILReader.ReadBlock`). Per-type probe with the
   11.0.0.9313-rc package over all 1040 types of the recovered DLL gave
   `ok=1009 fail=31` (5 failing methods, nested types included):
   `Hstatus2Manager.CollectRows`, `Hstatus1Manager.CollectRows`,
   `DemoShowcase.<>c__DisplayClass69_0.<NewTextButton>b__0`,
   `WRMY.Lobby.MeasureDatabasePage.Listen`,
   `WRMY.Lobby.MeasureDetailPage.<>c__DisplayClass78_0.<OnClick>b__0`.
   `ScriptDecompiler.DecompileWholeProject` catches one exception and stops;
   `ScriptExportCollection` then writes `EmptyScript.GetContent` (`Dummy class`)
   for every missing file. Old output: 331 scripts = 34 real + 295 Dummy +
   2 empty (`Hstatus2Manager.cs`, `DemoShowcase.cs`), 24 files with `//IL_`
   warnings. Old `Letterbox16x9.cs` has the Cpp2IL 1.0.9 static-field mixup:
   `TargetAspect = (float)letterbox16x` x1 and `(Letterbox16x9)TargetAspect` x5.

3. **ILSpy 11.3.0.10298 fixes the abort** — `ICSharpCode.Decompiler
   11.3.0.10298` per-type probe: `types=1040 ok=1040 fail=0`. Invoking
   AssetRipper's actual patched `ScriptDecompiler.DecompileWholeProject` via
   reflection on the old 1.0.9 DLL: `elapsed=22.0s files=386 totalBytes=10153970
   dummy=0 empty=0`; all 330 distinct old script basenames (331 files) present; `Hstatus1Manager.cs`
   12206 B, `Hstatus2Manager.cs` 9777 B, `DemoShowcase.cs` 191331 B,
   `Letterbox16x9.cs` 51052 B, `MeasureDatabasePage.cs` 77806 B,
   `MeasureDetailPage.cs` 224305 B. ILSpy 11.3 converts whole-type failures
   into per-method comments; on the 1.0.9 DLL 7 methods remain:
   `@060010FF DemoShowcase...<NewTextButton>b__0`, `@06000165
   Hstatus1Manager.CollectRows`, `@06000171 Hstatus2Manager.CollectRows`,
   `@06000172 Hstatus2Manager.AddSexTables`, `@06000DA0
   WRMY.Lobby.ChoiceOverlay.Show`, `@06000F2B
   WRMY.Lobby.MeasureDatabasePage.Listen`, `@06001AB2
   WRMY.Lobby.MeasureDetailPage...<OnClick>b__0`. (Two extra methods surface
   because 11.3 continues past the earlier fatal point.)

4. **Remaining invalid IL is Cpp2IL 1.0.9 output, not ILSpy alone** — on the
   old 1.0.9 DLL the 11.3 harness output has 297/386 files with `//IL_`
   warnings (36,064 warning lines), 236 files with `Method not found @`
   (4,255 occurrences), 269 files with `Unmanaged memory load:` (10,276
   occurrences), 69 files with `Indirect jump:`. `iltool` IL dump of
   `Hstatus2Manager.CollectRows` (798 ins, 86 locals) shows Cpp2IL 1.0.9
   emitting literal `Console.WriteLine("Unmanaged memory load: ...")` /
   `Console.WriteLine("Method not found @180002430")` placeholder calls and
   malformed stack types; this is why ILSpy's local-function/cast analysis
   fails. Disabling `DecompilerSettings.LocalFunctions` was tested and rejected:
   it removes the 3 `Sequence contains no elements` / `Specified cast is not
   valid` error comments (7 -> 3) but emits invalid C# and stack-underflow
   errors (`void obj3 = /*Error near IL_0058: Stack underflow*/;`,
   `hashSet..ctor();` in `Hstatus2Manager.cs`; 3/7/8/9/23/28 stack-underflow
   sites across the six decompiled files) plus `//IL_` warnings in every file
   (37-599 lines each; see `verification/local_functions_false_test.txt`).
   Cpp2IL.Core
   1.0.11 + AssetRipper.CIL 1.3.2 + `NewArmV8InstructionSet` (from `c0f9f1e`)
   is the right fix for this layer; it compiles cleanly (built
   `Cpp2IL.Core.dll` 1.0.11.0, `AssetRipper.CIL.dll` 1.3.2.0) but full effect
   on recovered IL needs a workflow run with original input.

5. **New guard requirements** — `c0f9f1e`'s guard already rejects Dummy>40 but
   does not list/enforce per-method error comments, key-script health, or
   report Cpp2IL quality counters. New guard enforces `total>=300`,
   `dummy==0`, `empty==0`, `real>=300`, 10 key scripts real, canary absent,
   `decompile_errors<=10` (7 tolerated on 1.0.9 output; expected lower/zero
   with 1.0.11), and prints IL-quality counters.

6. **End-to-end blocker** — no `GameAssembly.dll` / `global-metadata.dat` on
   this RDP and no `TAMING_SOURCE_KEY`; tmpfiles links in old run log return
   HTTP 404 (old run log is in `C:\taming\runs\52746669712`). CI run
   52749228736 (`c0f9f1e`) failed at step 5 before build/export:
   `fatal: unable to access 'https://github.com/MeikoMei16/AssetRipper-CLI.git/':
   Recv failure: Connection reset by peer` (exit 128). SteamCMD anonymous
   attempt for demo app 4016340 failed with `ERROR! Failed to install app
   '4016340' (Missing configuration)`. Thus Cpp2IL 1.0.11 output on original
   input is **unverified** here, and the 7 per-method comments / canary in
   harness output are explicitly from the old 1.0.9 DLL.

## Changes

All delivered text files under `repo/taming/pipeline/` (15 files + evidence):

- `taming/pipeline/scripts/taming/apply_assetripper_overrides.py`
  (sha256 `20bb21be...26494d2`) — keeps 10 existing overrides and Cpp2IL
  1.0.11 / CIL 1.3.2 pins; adds pins replacing
  `AssetRipper.ICSharpCode.Decompiler 11.0.0.9313-rc` with
  `ICSharpCode.Decompiler 11.3.0.10298` in
  `AssetRipper.Export/AssetRipper.Export.csproj` and
  `AssetRipper.AssemblyDumper.Recompiler/AssetRipper.AssemblyDumper.Recompiler.csproj`;
  copies 2 new overrides; verifies no stale `AssetRipper.ICSharpCode.Decompiler`
  remains in any `.csproj`.
- `taming/pipeline/scripts/taming/assetripper_overrides/AssetRipper.Export/Scripts/ILSpyAssemblyResolver.cs`
  (`9298aa66...3005d5bb`) — implements `BeginSnapshot()` and nullable
  `MetadataFile?` signatures for ILSpy 11.3 `IAssemblyResolver`.
- `taming/pipeline/scripts/taming/assetripper_overrides/AssetRipper.Export.PrimaryContent/Scripts/ProjectFileWriter.cs`
  (`d6c1788f...9f89b24`) — `WriteReference` takes `IAssemblyReference`.
- `taming/pipeline/scripts/taming/verify_recovered_scripts.py`
  (`ca5b089d...4d742c3`) — new guard with key-script checks, canary, per-method
  error comment detection, IL-quality counters, `VERDICT: PASS/FAIL`.
- `taming/pipeline/.github/workflows/taming-decompile.yml`
  (`4a50e152...a7524c`) — build-step grep checks new ILSpy pins and fails on
  stale fork; export guard calls `verify_recovered_scripts.py` (old
  `grep 'methods successfully decompiled'` and inline guard removed).
- `taming/pipeline/apply_to_ci_repo.py` (`d09e2b9f...8240d05`) — copies the
  15-file overlay into a CI-repo checkout; tested on temp copy of `c0f9f1e`.
- `taming/pipeline/README.md`, `taming/pipeline/verification/` — apply
  instructions and evidence logs (`old_export_guard.txt`,
  `ilspy113_harness_guard.txt`, `harness_run.txt`, `build_clean_sdk10.0.405.txt`,
  `apply_overrides.log`, `binary_versions.txt`, `basenames_check.txt`,
  `local_functions_false_test.txt`, `guard_pass_synth.txt`,
  `guard_fail_threshold.txt`, CI log excerpts, README).

No binaries, game assets, DLLs, tokens, or iOS-port artifacts committed.

## Verification

Run on agent-36 RDP (Windows; .NET SDK 10.0.405 and 11.0.101 installed):

- Recovered DLL input: 4,066,304 B sha256
  `7b7b0ce3398ee7c78f95e3e9378a8b1a0055ac7ebcaf106ce4d77c99bd732abf`
  (from `taming-unity-export.zip` sha256 `33eb2a52...d9c13`).
- Clean Source tree (`ds5678/AssetRipper 39e7088`) + final overlay:
  `python taming\pipeline\scripts\taming\apply_assetripper_overrides.py
  arcli\vendor\assetripper\Source` -> exit 0, "Applied 12 overrides, Cpp2IL
  1.0.11 / CIL 1.3.2, and ILSpy ICSharpCode.Decompiler 11.3.0.10298 pins".
- `dotnet build AssetRipperCLI.slnx -c Release --no-incremental` (SDK 10.0.405,
  with Meiko CLI `CliExportExecutor.cs` AR_SCRIPT_LEVEL patch in place):
  `Build succeeded. 2 Warning(s) 0 Error(s)`, 27.69s; both warnings are
  pre-existing upstream `#warning` TODOs. Built files: `ICSharpCode.Decompiler.dll`
  3,180,544 B `11.3.0.10298`, `Cpp2IL.Core.dll` 665,088 B `1.0.11.0`,
  `AssetRipper.CIL.dll` 39,936 B `1.3.2.0`,
  `AssetRipper.Tools.ExportRunner.dll` 336,384 B `1.0.0.0+e0dc88f6...`.
- Per-type decompile: 11.0.0.9313-rc `types=1040 ok=1009 fail=31`; 11.3.0.10298
  `types=1040 ok=1040 fail=0`.
- Reflection harness calling patched `ScriptDecompiler.DecompileWholeProject` on
  old 1.0.9 DLL: `files=386 totalBytes=10153970 dummy=0 empty=0`; 6 target files
  found (sizes above).
- `python taming\pipeline\scripts\taming\verify_recovered_scripts.py
  C:\taming\export\proj\taming\ExportedProject\Assets\Scripts` (old export):
  exit 1 — Dummy 295, empty 2, real 34, canary present, key scripts fail; stats
  `total=331 real=34 dummy=295 empty=2 il_warn_files=24 il_warn_lines=946
  method_missing_files=16 method_missing_lines=215 unmanaged_load_files=20
  unmanaged_load_lines=512 indirect_jump_files=9 decompile_errors=0`.
- Same guard on ILSpy 11.3 harness output: exit 1 only for 1.0.9 canary;
  `total=386 dummy=0 empty=0 decompile_errors=7`, all 10 key scripts OK.
- Synthetic sanitized harness copy (canary lines replaced only for guard unit
  test): exit 0 `VERDICT: PASS`; with `--max-decompile-errors 6`: exit 1
  (`7 ILSpy per-method decompile errors (max 6)`).
- `apply_to_ci_repo.py` on temp copy of `c0f9f1e`: 15 files copied, sha256
  match for workflow, apply script, verifier, both new overrides.
- Not verified: full workflow export with Cpp2IL 1.0.11 on original Windows
  input (blocker in Findings #6); Cpp2IL 1.0.11 effect on the 7 per-method
  ILSpy errors and 36k IL warnings is expected but **unobserved**.

## Handoff / Next steps

1. Owner/agent-9: copy the overlay into the public CI repo and push (e.g.
   `python taming\pipeline\apply_to_ci_repo.py <ci-repo>`, commit). Add retry
   around the `git fetch` of `MeikoMei16/AssetRipper-CLI` in the workflow
   (agent-9 noted the transient connection reset) or simply re-run the
   workflow; `c0f9f1e` build pin + ILSpy 11.3 now compiles clean locally.
2. Re-run `taming-decompile.yml` with original input; collect the export guard
   step output. Expected: `dummy=0`, `empty=0`, all 10 key scripts real, canary
   absent, `decompile_errors <= 10` (ideally 0 if Cpp2IL 1.0.11 removes the
   malformed local-function IL). If guard fails, its printed `decompile error
   methods` and counters identify the next Cpp2IL/ILSpy target; save the new
   guard log for tam06.
3. tam02 (agent-59): the ILSpy 11.3 configuration proven here yields real
   bodies for all 295 previously Dummy classes (386 files) on the current
   `Assembly-CSharp.dll`; use the `ScriptDecompiler` settings/overrides from
   this branch (`LanguageVersion.CSharp7_3`, `AlwaysShowEnumMemberValues`,
   `ShowXmlDocumentation`, `UseNestedDirectoriesForNamespaces`) or the new
   pipeline output once the workflow re-runs. The 7 unresolved method comments
   are listed in `verification/ilspy113_harness_guard.txt`.
4. tam06 (agent-9): validate integration of `verify_recovered_scripts.py` in
   CI; it is deterministic/stdlib-only. If a fresh original Windows input
   archive or link becomes available, send it to agent-36 to run the Cpp2IL
   1.0.11 end-to-end export locally and confirm canary/error counts.
5. Coordination: helpers agent-39/47/7 and peers agent-59/9 were active on
   tam03; agent-59 independently reproduced ILSpy 11.3 whole-project
   decompilation (386 files) and agent-47 confirmed the old
   `methods successfully decompiled` grep/`DoOutput` mismatch, both consistent
   with these findings. No helper branches merged; this branch contains the
   owner's verified patches.
