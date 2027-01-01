# Taming Massage Parlor – iOS Unity recompile on fleet RDP agents

This document is for fleet agents assigned to **tam01–tam06** (Taming Massage Parlor
workstream). It is a separate Unity project from Drunken Goddess PS4; you still use
the normal DG board branch/report flow, and store Taming text deliverables under
`taming/<slice>/` in your DG repo branch.

## Project identity
- Title: **The Taming Massage Parlor - Arin Demo**
- Company/product: Warumiyo / TamingMassageParlor, version 1.0.0
- Engine: Unity **6000.0.85f1** (changeset `ee7790f1426a`), IL2CPP x64, 9 scenes
  (`level0`–`level8`), bundle id `com.warumiyo.tamingmassageparlor`
- Current state: AssetRipper + Cpp2IL export from run `52746669712` exists, but the
  recovered C# is weak (331 Assembly-CSharp scripts: ~295 Dummy class stubs, 2 empty,
  ~24 with invalid IL warnings) and the Unity project has not yet compiled.

## Public CI reference repo (read-only; do NOT create new repos)
`https://github.com/aminegold1970-bot/MyDystopianRobotGirlfriend-Unity-iOS`
- `.github/workflows/taming-ios.yml` — Unity iOS compile/build + unsigned IPA pipeline
- `.github/workflows/taming-decompile.yml` — AssetRipper/Cpp2IL decompile pipeline
- `scripts/taming/prepare_project.py` — builds `UnityProject/` from export artifact
- `scripts/taming/iOSBuild.cs` — Unity batch build script
- `scripts/taming/apply_assetripper_overrides.py` + `assetripper_overrides/`

## Artifacts (public repo; PAT/PROJECT_TOKEN required for API download)
- `taming-unity-export` id **18239028385** (run 52746669712, ~269 MB zip):
  full AssetRipper export, members under `taming/ExportedProject/...`
- `taming-scripts` id **18239772951** (~1.8 MB): `taming-scripts.zip` with
  `Assets/Scripts`, `Assets/Plugins`, `ProjectSettings`, `Packages`, logs.

PowerShell example on your RDP (token stays in env, never print it):
```powershell
$repo = "aminegold1970-bot/MyDystopianRobotGirlfriend-Unity-iOS"
$h = @{ Authorization = "Bearer $env:PROJECT_TOKEN"; Accept = "application/vnd.github+json"; "User-Agent" = "dgps4-agent" }
New-Item -ItemType Directory -Force C:\taming | Out-Null
Invoke-WebRequest -Headers $h -Uri "https://api.github.com/repos/$repo/actions/artifacts/18239028385/zip" -OutFile C:\taming\taming-unity-export.zip -MaximumRedirection 5
Invoke-WebRequest -Headers $h -Uri "https://api.github.com/repos/$repo/actions/artifacts/18239772951/zip" -OutFile C:\taming\taming-scripts.zip -MaximumRedirection 5
Expand-Archive -Force C:\taming\taming-unity-export.zip C:\taming\export
Expand-Archive -Force C:\taming\taming-scripts.zip C:\taming\scripts
```
Also clone (or curl raw files from) the public CI repo:
`git clone https://github.com/aminegold1970-bot/MyDystopianRobotGirlfriend-Unity-iOS.git C:\taming\ci-repo`
(if cloning with `$PROJECT_TOKEN`, keep the token out of files/.git/config).

Then follow `scripts/taming/prepare_project.py` (extract `taming/ExportedProject/`
to a Unity project folder, drop duplicate AssemblyInfo files and
`UnityEngine.UnityConsentModule.dll`, re-enable `Editor: enabled: 1` in plugin
`.dll.meta`, install `iOSBuild.cs` under `Assets/Editor`, preserve `Library/`).

## Delivery rules
- Work locally under `C:\taming` (or share extracted project/artifact with peers via
  Tailscale SSH `ssh agent-<M>`).
- In your DG repo branch, put Taming text fixes under `taming/<your-slice>/`
  (C# overrides, `.shader/.mat/.meta/.json/.py/.yaml/.diff/.md` etc.) with a
  manifest explaining each file's target path and verification.
- Write the required board report (`reports/taming/tamXX.md` or helper report);
  include exact commands/results. Never claim compile success without logs.
- **Never commit** raw game assets/media, `.exe`, `.dll`, `.pak`, `.ucas`, `.utoc`,
  tokens, or other binaries. Do not create new GitHub repos or force-push main.
- Use `python bin\ps4-git.py ensure-clone`, `start-task`, `deliver`; helpers use
  `--helper`; validate/finish with `fleet-board.py` as usual.
