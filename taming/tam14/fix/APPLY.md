# tam14 fix — unblock Unity import after `-disable-assembly-updater` (MDRG `92e9bda107`)

## What failed in run 53132963988

- `-disable-assembly-updater` worked: Unity logged 24 `[Assembly Updater] warning:
  Ignoring assembly Assets/Plugins/<name> as requested by command line parameter.`
  and **zero** `Error 131` / Cecil `NotImplementedException` (wave-2 blocker gone).
- Unity import still failed at step 15 (`Unity import project and compile scripts`)
  in the Bee/Tundra graph: item **160/173**
  `MovedFromExtractor Library/Bee/artifacts/mvdfrm/Unity.RenderPipelines.Universal.Runtime.dll_F857119572CB24D4.mvfrm`
  exited 1 with
  `System.NullReferenceException` at
  `ApiUpdater.MovedFromOptimizer.Program.CollectMovedFromTypeNamesFromAssembly`
  `Program.cs:line 85`.
- Because script compilation never completed, Roslyn/csc never ran and the log
  contains **0 `error CS` lines** (the task's "real Unity compiler error counts"
  do not exist for this run; steps 17-23 were skipped, no IPA).

## Root cause (verified with the real Unity 6000.0.85f1 tool)

Decompiling `Editor/Data/Tools/Compilation/ApiUpdater/ApiUpdater.MovedFromExtractor.dll`
from the official Windows `UnitySetup64-6000.0.85f1.exe` shows `Program.cs:85` is
`string[] array = sourceNamespace.Split('.');` where `sourceNamespace` is
`(string)movedFromAttr.ConstructorArguments[0].Value` for the 1-parameter
`MovedFromAttribute(string sourceNamespace)` constructor.

The reconstructed `Assets/Plugins/Unity.RenderPipelines.Universal.Runtime.dll`
(from export run 52770793666, artifact 18248449635) encodes
`[MovedFrom("")]` on `UnityEngine.Rendering.Universal.FullScreenPassRendererFeature`
as `[MovedFrom(null)]` — the known AssetRipper/Cpp2IL empty-attribute-text bug.
`sourceNamespace` is `null` → `null.Split('.')` → NRE.

The CustomAttribute blob `05 01 00 FF 00 00` (prolog `01 00`, SerString null
`FF`, 0 named args) occurs exactly once in the DLL, at file offset 319534;
the `FF` byte is at offset 319536. It must be `05 01 00 00 00 00`
(`[MovedFrom("")]`, the real Unity URP source value).

- original sha256: `061dd3dce9c5f406048034d25ec60278f72066a643ed09ff459e37aea609c8a0`
- patched  sha256: `de625845260fed4d16fce27ef65e3893d90c20252c79e504e49d5b23801cfe87`

## Local verification with the real Unity 6000.0.85f1 extractor (Windows)

`netcorerun.exe ApiUpdater.MovedFromExtractor.dll <out.mvfrm> <dll>`:

| input | exit | stdout | mvfrm |
|---|---|---|---|
| original DLL | 1 | `System.NullReferenceException ... Program.cs:line 85` (identical to CI) | 99 bytes (partial) |
| 1-byte patched DLL | 0 | none | 133 bytes (`RenderObjectsPass`, ..., `FullScreenPassRendererFeature`, blank line, `RenderQueueType`, `RenderObjects`) |

Running the extractor over all 24 prepared plugin DLLs: original → 1 failure
(`Unity.RenderPipelines.Universal.Runtime.dll`), patched → 0 failures.
Full results in `taming/tam14/evidence/tool_matrix.json`.

## Fix for MDRG branch `tam12/candidate` (integrator applies; agent-5 does not push MDRG)

Apply `mdgr_92e9bda107_movedfrom.patch` on top of `92e9bda107`:

```
git apply taming/tam14/fix/mdgr_92e9bda107_movedfrom.patch
```

It contains two changes:

1. `scripts/taming/prepare_project.py`
   - adds `repair_empty_movedfrom_attribute(project)` (hash-guarded 1-byte blob
     repair of the extracted `Assets/Plugins/Unity.RenderPipelines.Universal.Runtime.dll`;
     idempotent; fails loudly on an unexpected DLL SHA-256),
   - calls it in `prepare()` after `enable_editor_for_plugins(project)`,
   - checks the patched SHA-256 in `validate()` when the DLL is present.
2. `.github/workflows/taming-ios.yml` — bumps `overlay_revision` default and
   `OVERLAY_REVISION` fallback from `'4'` to `'5'` to invalidate the Unity
   Library cache key (`Library-Taming-iOS-...-ov${{ env.OVERLAY_REVISION }}-v2`)
   because `prepare_project.py` changed. (No Library cache was saved by runs
   1-3 anyway because step 15 failed, but bumping keeps the cache lineage clean.)

Convenience full copies of the patched files are next to the patch:

- `prepare_project.py` → overwrite `scripts/taming/prepare_project.py`
- `taming-ios.yml` → overwrite `.github/workflows/taming-ios.yml`

Then re-dispatch the `taming-ios.yml` workflow on `tam12/candidate`. The next
step-15 outcome will finally be the real Unity/Roslyn compiler output (`error CS`
counts or success → IL2CPP/build steps 17-23).

Standalone tool for manual/offline use (same guards):
`python repair_empty_movedfrom.py <UnityProject dir>` or `--dll <path>`.

## Verification performed on this branch

See `taming/tam14/evidence/patch_verify.json` and `reports/taming/tam14.md`:
patch applies cleanly to a clean `92e9bda107` tree, patched
`prepare_project.py --selftest` passes, unpatched/patched prepare runs on the
real export artifact produce the original/patched DLL SHA-256, the real extractor
fails/passes respectively, and re-running the repair on an already-patched DLL is
idempotent.
