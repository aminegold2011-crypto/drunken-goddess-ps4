# tam03 local verification evidence

Environment: Windows RDP agent-36; .NET SDK 10.0.405 (also 11.0.101 available);
ORIGINAL DLL unavailable (see blockers), so ILSpy/AssetRipper behavior was
tested against the Cpp2IL 1.0.9 recovered `Assembly-CSharp.dll` from CI run
52746669712 artifacts.

## Inputs

- `taming-unity-export.zip` sha256 `33eb2a52cd7fe92503a73131803a1295b984d2d75b5d41b2efab88c4c51d9c13`
- `taming-scripts.zip` sha256 `306623d1d7cc2c01d5d78635ddc95f3739ec83102254d1d46f4a3eff17054862`
- `taming/AuxiliaryFiles/GameAssemblies/Assembly-CSharp.dll` 4,066,304 bytes
  sha256 `7b7b0ce3398ee7c78f95e3e9378a8b1a0055ac7ebcaf106ce4d77c99bd732abf`
  (Cpp2IL 1.0.9 + AssetRipper IL recovery output)
- CI repo base: `c0f9f1e` (public repo local clone)
- AssetRipper CLI `e0dc88f6dbea9773d2a8f0916a9221e753897e56`; upstream
  AssetRipper `39e7088` (Source tree)

## Root cause: stale ILSpy fork aborts whole assembly

`AssetRipper.Export.csproj` and `AssetRipper.AssemblyDumper.Recompiler.csproj`
pinned `AssetRipper.ICSharpCode.Decompiler 11.0.0.9313-rc`. Decompiling every
type of the recovered DLL with that package (`CSharpDecompiler.DecompileTypeAsString`)
gave `types=1040 ok=1009 fail=31`; 31 types fail because of 5 bad methods:

- `Hstatus2Manager.CollectRows` (`InvalidOperationException: Sequence contains no elements`,
  `LocalFunctionDecompiler.cs:747`)
- `Hstatus1Manager.CollectRows` (same)
- `DemoShowcase.<>c__DisplayClass69_0.<NewTextButton>b__0` (`IndexOutOfRangeException`
  in `BitSet.get_Item` / `ILReader.ReadBlock`)
- `WRMY.Lobby.MeasureDatabasePage.Listen` (`IndexOutOfRangeException`)
- `WRMY.Lobby.MeasureDetailPage.<>c__DisplayClass78_0.<OnClick>b__0` (`IndexOutOfRangeException`)

`WholeProjectDecompiler.WriteCodeFilesInProject` runs `Parallel.ForEach` and
throws on any type failure; `ScriptDecompiler.DecompileWholeProject` catches
the exception once and gives up on the whole assembly. `ScriptExportCollection`
then writes `EmptyScript.GetContent` ("Dummy class") for every expected file
that was not written. Old export guard result (`old_export_guard.txt`):

```
total=331 real=34 dummy=295 empty=2 throw_null=0 il_warn_files=24 il_warn_lines=946
method_missing_files=16 method_missing_lines=215 unmanaged_load_files=20
unmanaged_load_lines=512 indirect_jump_files=9 decompile_errors=0
```

## Fix verified: ICSharpCode.Decompiler 11.3.0.10298

Clean Source tree copy (`39e7088`) -> `apply_assetripper_overrides.py` from
`taming/pipeline/scripts/taming` (`apply_overrides.log`): 12 overrides copied
and 4 csproj files patched, verifying:
- `AssetRipper.Import`: Cpp2IL.Core 1.0.11 + AssetRipper.CIL 1.3.2 +
  AsmResolver.DotNet 6.0.1
- `AssetRipper.Processing`: AssetRipper.CIL 1.3.2
- `AssetRipper.Export` and `AssetRipper.AssemblyDumper.Recompiler`:
  `ICSharpCode.Decompiler 11.3.0.10298` (no stale
  `AssetRipper.ICSharpCode.Decompiler` left)

Build: `dotnet build AssetRipperCLI.slnx -c Release --no-incremental` with
.NET SDK 10.0.405 -> `Build succeeded. 2 Warning(s) 0 Error(s)`, 27.69s
(`build_clean_sdk10.0.405.txt`; both warnings are pre-existing upstream
`#warning` TODOs in `SpriteMetaDataExtensions.cs` and `AnimatorControllerProcessor.cs`).
Built versions (`binary_versions.txt`):

```
ICSharpCode.Decompiler.dll size=3180544 filever=11.3.0.10298
Cpp2IL.Core.dll size=665088 filever=1.0.11.0
AssetRipper.CIL.dll size=39936 filever=1.3.2.0
AssetRipper.Tools.ExportRunner.dll size=336384 filever=1.0.0.0+e0dc88f6...
```

Per-type test with ILSpy 11.3.0.10298: `types=1040 ok=1040 fail=0`.
Actual patched `ScriptDecompiler.DecompileWholeProject` invoked via reflection
with a fake `IAssemblyManager` on the old 1.0.9 DLL (`harness_run.txt`):

```
elapsed=22.0s files=386 totalBytes=10153970 dummy=0 empty=0
FOUND Hstatus2Manager.cs bytes=9777
FOUND Hstatus1Manager.cs bytes=12206
FOUND DemoShowcase.cs bytes=191331
FOUND Letterbox16x9.cs bytes=51052
FOUND WRMY\Lobby\MeasureDatabasePage.cs bytes=77806
FOUND WRMY\Lobby\MeasureDetailPage.cs bytes=224305
```

All 330 distinct old script basenames (331 files) are present in the 386
generated files (`basenames_check.txt`).
ILSpy 11.3 now recovers per method instead of aborting the type/assembly, so 7
methods in the 1.0.9 DLL are left as `// ILSpy could not decompile this member`
comments (`ilspy113_harness_guard.txt`):

```
DemoShowcase.cs @060010FF DemoShowcase.<>c__DisplayClass69_0.<NewTextButton>b__0: Index was outside the bounds of the array.
Hstatus1Manager.cs @06000165 Hstatus1Manager.CollectRows: Sequence contains no elements
Hstatus2Manager.cs @06000171 Hstatus2Manager.CollectRows: Sequence contains no elements
Hstatus2Manager.cs @06000172 Hstatus2Manager.AddSexTables: Sequence contains no elements
WRMY/Lobby/ChoiceOverlay.cs @06000DA0 WRMY.Lobby.ChoiceOverlay.Show: Specified cast is not valid.
WRMY/Lobby/MeasureDatabasePage.cs @06000F2B WRMY.Lobby.MeasureDatabasePage.Listen: Index was outside the bounds of the array.
WRMY/Lobby/MeasureDetailPage.cs @06001AB2 WRMY.Lobby.MeasureDetailPage.<>c__DisplayClass78_0.<OnClick>b__0: Index was outside the bounds of the array.
```

Other counters from the same run: `il_warn_files=297 il_warn_lines=36064
method_missing_files=236 method_missing_lines=4255 unmanaged_load_files=269
unmanaged_load_lines=10276 indirect_jump_files=69`. These are properties of
the Cpp2IL 1.0.9 recovered IL (it emits literal `Console.WriteLine("Unmanaged
memory load: ...")` / `"Method not found @..."` calls and stack-invalid IL);
Cpp2IL 1.0.11 is expected to reduce them. Disabling `DecompilerSettings.LocalFunctions`
was tested and rejected (`local_functions_false_test.txt`): it removes the 3
`Sequence contains no elements` / `Specified cast is not valid` error comments
(7 -> 3) but emits invalid C# and stack-underflow errors (`void obj3 = /*Error
near IL_0058: Stack underflow*/;`, `hashSet..ctor();` in Hstatus2Manager.cs;
3/7/9/8/23/28 stack-underflow sites in the six files) plus `//IL_` warnings in
every file (37-599 lines each).

## Guard tests

- Old export (`old_export_guard.txt`): exit 1, fails Dummy=295, empty=2,
  real=34, key scripts Dummy/empty, Letterbox16x9 canary
  (`TargetAspect = (float)... x1`, `(Letterbox16x9)TargetAspect x5`).
- ILSpy 11.3 harness output (`ilspy113_harness_guard.txt`): exit 1, only
  remaining failure is the Cpp2IL 1.0.9 Letterbox16x9 canary (expected since
  DLL is 1.0.9); Dummy=0/empty=0, 7 error comments under max 10, all 10 key
  scripts OK.
- Synthetic sanitized copy of harness output (canary lines replaced, not a real
  export): exit 0 `VERDICT: PASS`; rerun with `--max-decompile-errors 6`:
  exit 1 (`7 ILSpy per-method decompile errors (max 6)`).
- `apply_to_ci_repo.py` on a temp copy of ci-repo `c0f9f1e`: 15 files copied,
  sha256 MATCH for workflow, apply script, verifier, and both new overrides.

## Blockers / not yet observed

- No `GameAssembly.dll` / `global-metadata.dat` locally; `TAMING_SOURCE_KEY`
  is not set; tmpfiles.org links in run 52746669712 log return HTTP 404.
- CI run 52749228736 (`c0f9f1e`) failed at step 5 before build/export:
  `fatal: unable to access 'https://github.com/MeikoMei16/AssetRipper-CLI.git/':
  Recv failure: Connection reset by peer` (exit 128).
- SteamCMD anonymous download of demo app 4016340 failed ("Missing
  configuration"); no itch.io/Steam public copy obtained.
- Therefore Cpp2IL 1.0.11 end-to-end output on original input is NOT yet
  observed. Next step: apply this overlay to the CI repo and re-run the
  workflow; the guard enforces Dummy=0, empty=0, key scripts real, canary
  absent, <=10 per-method error comments, and reports Cpp2IL quality counters.
