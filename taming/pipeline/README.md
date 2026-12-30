# tam03 — Taming IL2CPP C# recovery pipeline patches

Drop-in overlay for the Taming decompile workflow in the public CI repo
(`aminegold1970-bot/MyDystopianRobotGirlfriend-Unity-iOS`, base `c0f9f1e`).
Files here mirror their CI-repo paths so the whole `scripts/` and `.github/`
trees can be copied over a CI-repo checkout.

## Changes vs `c0f9f1e`

1. **ILSpy 11.3 upgrade (new, root-cause fix for `Dummy class` fallback)**
   - `scripts/taming/apply_assetripper_overrides.py` now also replaces
     `AssetRipper.ICSharpCode.Decompiler 11.0.0.9313-rc` with upstream
     `ICSharpCode.Decompiler 11.3.0.10298` in
     `AssetRipper.Export/AssetRipper.Export.csproj` and
     `AssetRipper.AssemblyDumper.Recompiler/AssetRipper.AssemblyDumper.Recompiler.csproj`,
     copies two compatibility overrides, and fails if any `.csproj` still
     references the stale fork.
   - `scripts/taming/assetripper_overrides/AssetRipper.Export/Scripts/ILSpyAssemblyResolver.cs`
     implements `IAssemblyResolver.BeginSnapshot()` and the nullable
     `MetadataFile?` signatures required by ILSpy 11.3.
   - `scripts/taming/assetripper_overrides/AssetRipper.Export.PrimaryContent/Scripts/ProjectFileWriter.cs`
     changes `WriteReference` to take `IAssemblyReference` (11.3 signature).
   - `AssetRipper.Import` keeps Cpp2IL.Core 1.0.11 + AssetRipper.CIL 1.3.2 and
     the `NewArmV8InstructionSet` `IL2CppManager.cs` override from `c0f9f1e`.

2. **Robust export guard**
   - `scripts/taming/verify_recovered_scripts.py` replaces the inline guard in
     `.github/workflows/taming-decompile.yml`.
   - Hard failures: fewer than 300 scripts, any `Dummy class` file, any empty
     file, missing/empty/Dummy key scripts (`Hstatus1Manager`, `Hstatus2Manager`,
     `DemoShowcase`, `Letterbox16x9`, `WRMY/Lobby/ChoiceOverlay`,
     `MeasureDatabasePage`, `MeasureDetailPage`, `ArinController`,
     `DialogueManager`, `PlayerData`), the Cpp2IL 1.0.9 Letterbox16x9 canary
     (`TargetAspect = (float)` / `(Letterbox16x9)TargetAspect`), or more than 10
     `// ILSpy could not decompile this member` error comments.
   - Reports Cpp2IL IL-quality counters (`//IL_` warning lines,
     `Method not found @`, `Unmanaged memory load:`, `Indirect jump:`).

3. **Workflow**
   - `.github/workflows/taming-decompile.yml` verifies the new package pins
     during the build step and invokes `verify_recovered_scripts.py`.

## Apply

```powershell
python taming\pipeline\apply_to_ci_repo.py C:\path\to\MyDystopianRobotGirlfriend-Unity-iOS
git -C C:\path\to\MyDystopianRobotGirlfriend-Unity-iOS diff --stat
```

Then commit/push the CI repo and re-run the `taming-decompile.yml` workflow
(workflow_dispatch with the same inputs / `TAMING_SOURCE_KEY`). Pipeline run
52749228736 (commit `c0f9f1e`) never reached the build or export because the
runner hit `Recv failure: Connection reset by peer` fetching
`MeikoMei16/AssetRipper-CLI`; a fresh run is required for end-to-end evidence
with Cpp2IL 1.0.11.

## Local verification (see `verification/`)

Built from upstream AssetRipper `39e7088` + Meiko CLI `e0dc88f6` with these
patches using .NET SDK 10.0.405/11.x: 0 errors. Running the patched
`ScriptDecompiler` against the old Cpp2IL 1.0.9 `Assembly-CSharp.dll`
(4,066,304 bytes, SHA-256 in `verification/README.md`) produced
`files=386, dummy=0, empty=0` (all 330 distinct old script basenames across 331
files present), versus 295 Dummy + 2 empty files out of 331 in the old export. Seven methods still get
ILSpy error comments and 297 files carry `//IL_` warnings because the 1.0.9 DLL
itself contains bogus `Unmanaged memory load` / `Method not found @` IL
placeholders; that is what Cpp2IL 1.0.11 must reduce and the guard reports.
