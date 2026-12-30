# Taming Unity export bootstrap (`taming/tam01-verify/bootstrap_a45/`)

> Independent implementation by agent-45 (tam01 helper) used to cross-check the
> owner's `taming/bootstrap/`. It is intentionally kept outside `taming/bootstrap/`
and `taming/tam01/` so the two implementations can be compared.

Reproducible, fail-closed bootstrap for the Taming Massage Parlor Unity export
workstream (board task `tam01`, helper deliverable of agent-45).

It reproduces the `taming-ios.yml` "Prepare Unity project" step on a clean
machine from the two public artifacts, with every input hash pinned:

| input | size (bytes) | sha256 |
| --- | ---: | --- |
| outer artifact `taming-unity-export` id `18239028385` (run `52746669712`) | 269133563 | `33eb2a52cd7fe92503a73131803a1295b984d2d75b5d41b2efab88c4c51d9c13` |
| outer artifact `taming-scripts` id `18239772951` | 1812178 | `306623d1d7cc2c01d5d78635ddc95f3739ec83102254d1d46f4a3eff17054862` |
| inner `taming-unity-export.zip` (nested in the export artifact) | 266940036 | `af45c31ca0628933db5eff291edd0de1eefb25551ce207baf899e6fb274f4016` |
| inner `taming-scripts.zip` (nested in both artifacts) | 2137841 | `222bc0ee585fb1c4085a8e0b7ab42cc2b7b4998162f5bca8b11be478d7dd8c40` |
| public CI repo commit `c0f9f1e38e36bbff98a52f58dc1d636683dffc9c` `scripts/taming/prepare_project.py` (LF) | 12309 | `dd3355ba9cb999dbf83bb7657db10b22bfb9b2030b6662b9c2852401cc1fe387` |
| patched `prepare_project.py` (see `patches/prepare_project_windows.patch`) | 12344 | `5ee4fc5e8ffa9d4612363af8fef3e09ce563a2969378d3d34ddf78f1423cffea` |
| `scripts/taming/iOSBuild.cs` (LF) | 11237 | `bdd7fc37f16650c5d4b29a6cd66017877676a3382ba64b97afe5a9a4d305bebf` |
| `AuxiliaryFiles/GameAssemblies/Assembly-CSharp.dll` (in full export) | 4066304 | `7b7b0ce3398ee7c78f95e3e9378a8b1a0055ac7ebcaf106ce4d77c99bd732abf` |

The GitHub Actions artifact zips are **wrappers**: `taming-unity-export.zip`
contains logs plus the nested `taming-unity-export.zip` and
`taming-scripts.zip`; `taming-scripts.zip` contains logs plus the same nested
`taming-scripts.zip`. The bootstrap unwraps both levels and verifies the inner
hashes independently.

## Usage

```powershell
$env:PROJECT_TOKEN = "<github token with actions:read on the public CI repo>"   # never printed/logged
python taming\tam01-verify\bootstrap_a45\bootstrap.py --work-dir C:\taming
```

Offline / cached artifacts (e.g. after artifact retention expiry, or on a peer
that already downloaded the two outer zips named `taming-unity-export.zip` and
`taming-scripts.zip` in one directory):

```powershell
python taming\tam01-verify\bootstrap_a45\bootstrap.py --work-dir C:\taming --artifacts-dir C:\taming\downloads
# reuse an existing CI repo clone (normalized to LF internally):
python taming\tam01-verify\bootstrap_a45\bootstrap.py --work-dir C:\taming --artifacts-dir C:\taming\downloads --ci-repo-dir C:\taming\ci-repo
```

Verify an existing workspace without changing anything (hashes, layout,
post-conditions, and project-tree equality against the recorded report):

```powershell
python taming\tam01-verify\bootstrap_a45\bootstrap.py --work-dir C:\taming --check-only
```

Unit tests for the helper logic (no game data needed):

```powershell
python -m unittest discover -s taming\tam01-verify\bootstrap_a45 -p "test_*.py" -v
```

## What it does

1. Downloads (or copies from `--artifacts-dir`) the two outer artifact zips into
   `<work>/artifacts/raw/` and checks size + sha256. The GitHub token is only
   sent to `api.github.com`; the redirect handler strips `Authorization` on the
   cross-host redirect to the signed blob URL. Tokens are never logged.
2. Extracts the outer wrappers into `<work>/artifacts/taming-unity-export/` and
   `<work>/artifacts/taming-scripts/` and verifies the inner zips.
3. Clones the public CI repo into `<work>/ci-repo` (or reuses `--ci-repo-dir`)
   and checks out the pinned commit `c0f9f1e38e36bbff98a52f58dc1d636683dffc9c`.
   Files are normalized to LF before hashing, so Windows `core.autocrlf=true`
   checkouts still verify against the committed (LF) sha256.
4. Writes the patched `prepare_project.py` (plus `iOSBuild.cs`) into
   `<work>/tools/` and verifies the patched sha256.
5. Runs `prepare_project.py --selftest` and then
   `prepare_project.py <inner taming-unity-export.zip> <work>/UnityProject`.
   (If `<work>/UnityProject/Library` exists, `prepare_project.py` preserves it
   across the clean re-extract, same as CI's Library cache.)
6. Extracts the full inner export (including
   `AuxiliaryFiles/GameAssemblies/`, 72 DLLs) into `<work>/full/` and the inner
   scripts zip into `<work>/scripts-full/`; these are inputs for tam02/tam03.
7. Runs post-condition checks (counts, scene list, dropped files, 24 plugin
   metas Editor-enabled and LF-only, exact 11 missing `.cs.meta`, 72 auxiliary
   assemblies, pinned `Assembly-CSharp.dll`) and hashes the prepared
   `UnityProject` tree (excluding `Library/`), writing
   `<work>/reports/bootstrap_report.json`. Exit code 0 only if all pass.

## Upstream Windows bugs fixed by the patch

`patches/prepare_project_windows.patch` is applied to the copied script only
(the pinned public CI checkout is never modified):

1. `selftest()` compares `os.path.relpath()` output against
   `"Assets/Plugins/Test.dll.meta"`. On Windows `relpath` returns backslashes,
   so upstream `prepare_project.py --selftest` fails with `AssertionError:
   ['Assets\\Plugins\\Test.dll.meta']`. The patch normalizes `os.sep` to `/`.
2. `enable_editor_for_plugins()` rewrites the 24 patched `.dll.meta` files via
   `open(path, "w", encoding="utf-8")` without `newline="\n"`. On Windows text
   mode this converts all 28 LF lines to CRLF (563 -> 591 bytes), diverging
   from the macOS/Linux CI checkout. The patch writes with `newline="\n"`.

## Output layout (`<work>/`)

```text
artifacts/raw/{taming-unity-export.zip,taming-scripts.zip}   outer wrappers (pinned)
artifacts/taming-unity-export/                               extracted wrapper + inner zips + logs
artifacts/taming-scripts/                                    extracted wrapper + inner scripts zip + logs
ci-repo/                                                     public CI repo at pinned commit
tools/{prepare_project.py,iOSBuild.cs}                       patched CI scripts (LF)
UnityProject/                                                prepared Unity project (331 scripts, 24 DLLs, 9 scenes)
full/taming/{ExportedProject,AuxiliaryFiles/GameAssemblies}  full inner export (72 DLLs incl. Assembly-CSharp.dll)
scripts-full/                                                extracted inner scripts zip
reports/bootstrap_report.json                                hashes, checks, project tree digest
```

## Known environment notes

- Artifacts created 2026-12-30 have 14-day retention; after they expire the API
  download returns HTTP 410/404. Use `--artifacts-dir` with cached copies or
  re-run the public `taming-decompile.yml` workflow (not allowed for agents to
  create repos/runs; ask integrator) and update the pinned hashes only with
  fresh evidence.
- `AuxiliaryFiles/GameAssemblies/Assembly-CSharp.dll` (4,066,304 B) is the
  Cpp2IL-recovered assembly (real method bodies, see tam02/tam03); the
  `Assembly-CSharp/*.cs` under `ExportedProject` are the weaker AssetRipper
  script export (295 Dummy stubs).
