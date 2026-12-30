# Taming bootstrap (tam01)

Reproducible assembly of the Taming Massage Parlor Unity project from the public
GitHub Actions artifacts and the public CI reference repo. Everything committed
here is text (scripts + JSON + docs); the downloaded artifacts and the assembled
`UnityProject/` stay on the RDP under `C:\taming` and are never committed.

## Prerequisites

- Python 3.8+ (standard library only)
- `git` on `PATH`
- `PROJECT_TOKEN` in the environment for downloading the two GitHub Actions
  artifacts (sent only as an in-memory `Authorization` header to `api.github.com`;
  dropped on the cross-host redirect to blob storage; never printed or written to
  disk). The public CI repo is cloned over HTTPS without a token.

If artifacts and `ci-repo` are already cached in `<workdir>`, **no token or
network is needed**: `bootstrap.py` re-verifies SHA-256 pins and reuses them.

## One-command bootstrap

PowerShell (from the repo root):

```powershell
python taming\bootstrap\bootstrap.py --workdir C:\taming
```

POSIX:

```bash
PROJECT_TOKEN=... python3 taming/bootstrap/bootstrap.py --workdir ~/taming
```

What it does:

1. Downloads `taming-unity-export` (artifact id `18239028385`, run `52746669712`)
   and `taming-scripts` (id `18239772951`) from
   `aminegold1970-bot/MyDystopianRobotGirlfriend-Unity-iOS` if not already cached
   with the pinned hash.
2. Verifies outer and inner zip SHA-256/size and extracts:
   - `<workdir>/taming-unity-export.zip`, `<workdir>/taming-scripts.zip` (outer)
   - `<workdir>/export/` (outer export contents incl. `export.log` + inner zip)
   - `<workdir>/scripts/` (outer scripts contents incl. inner zip)
   - `<workdir>/scripts-extracted/` (inner `taming-scripts.zip`, 738 files)
3. Fetches the public CI repo at pinned commit
   `c0f9f1e38e36bbff98a52f58dc1d636683dffc9c` into `<workdir>/ci-repo` and
   verifies SHA-256 of `prepare_project.py`, `iOSBuild.cs`,
   `apply_assetripper_overrides.py`, `taming-ios.yml`, `taming-decompile.yml`.
4. Runs `scripts/taming/prepare_project.py <export>/taming-unity-export.zip
   <workdir>/UnityProject` and verifies its reported counts:
   `extracted=7136 dropped=3 plugin_metas_patched=24` and
   `331 scripts, 24 plugin DLLs, 9 scenes, Unity 6000.0.85f1`; re-checks that
   `Assets/Editor/iOSBuild.cs` matches the pinned hash and all 24 plugin
   `.dll.meta` have `Editor.enabled: 1` with none disabled.
5. Runs `inventory.py` against `UnityProject`, writes `<workdir>/inventory.json`,
   and checks it against `expected_inventory.json` (exact counts + file lists).
   It prints the blocker summary and exits non-zero if anything drifted.

## Output layout

```
<workdir>/
  taming-unity-export.zip        outer artifact (pinned SHA-256)
  taming-scripts.zip             outer artifact (pinned SHA-256)
  export/                        outer zip contents; export.log + inner taming-unity-export.zip
  scripts/                       outer scripts zip contents; inner taming-scripts.zip
  scripts-extracted/             inner scripts zip (738 files; diff vs UnityProject)
  ci-repo/                       pinned public CI repo (c0f9f1e)
  UnityProject/                  prepared project (not committed)
  prepare.log                    prepare_project.py output
  inventory.json                 full machine-readable inventory
  inventory.log                  inventory.py output
  .bootstrap_markers/            extraction reuse markers (sha256-based)
```

`prepare_project.py` drops three files from the export zip:
`Assets/Plugins/Assembly-CSharp-firstpass/Properties/AssemblyInfo.cs`,
`Assets/Plugins/UnityEngine.UnityConsentModule.dll` and its `.meta`; it patches
`Editor: enabled: 0` -> `1` in 24 plugin `.dll.meta` files; it copies
`iOSBuild.cs` to `Assets/Editor/iOSBuild.cs`. On a re-run with an existing
`UnityProject/Library`, `prepare_project.py` preserves `Library/` and prints
`library_preserved=True` (the bootstrap accepts either value).

## Verify without re-downloading

```powershell
# Re-run the inventory check against an already prepared project
python taming\bootstrap\bootstrap.py --workdir C:\taming --inventory-only

# Or directly (writes JSON + checks exact expected baseline)
python taming\bootstrap\inventory.py C:\taming\UnityProject `
  --export-log C:\taming\export\export.log `
  --out C:\taming\inventory.json `
  --check taming\bootstrap\expected_inventory.json

# Full cached/offline re-run (requires cached artifacts + ci-repo in workdir)
python taming\bootstrap\bootstrap.py --workdir C:\taming --offline
```

Optional: `--roslyn-json <roslyn_syntax.json>` embeds a Roslyn
`CSharpSyntaxTree.ParseText` summary in `inventory.json` (the bootstrap itself
does not download or require the .NET SDK; the static inventory detects the same
15 Assembly-CSharp syntax-error files via `/*Error near IL_...*/` markers and the
expected baseline pins them by exact file list).

## Pinned inputs

| Input | Size (bytes) | SHA-256 |
|---|---:|---|
| `taming-unity-export.zip` (outer) | 269133563 | `33eb2a52cd7fe92503a73131803a1295b984d2d75b5d41b2efab88c4c51d9c13` |
| `taming-unity-export.zip` (inner, 7395 entries) | 266940036 | `af45c31ca0628933db5eff291edd0de1eefb25551ce207baf899e6fb274f4016` |
| `taming-scripts.zip` (outer) | 1812178 | `306623d1d7cc2c01d5d78635ddc95f3739ec83102254d1d46f4a3eff17054862` |
| `taming-scripts.zip` (inner, 761 entries) | 2137841 | `222bc0ee585fb1c4085a8e0b7ab42cc2b7b4998162f5bca8b11be478d7dd8c40` |
| `scripts/taming/prepare_project.py` | 12583 | `4ec511e3f391741e19a9c2b830c59434bf5467eec994f76edc0f57cb67763f74` |
| `scripts/taming/iOSBuild.cs` | 11539 | `d5ce8f96911780eed7780cfea32d6d26da5c85cdd0ee04d8960c596c6c3b34aa` |
| `scripts/taming/apply_assetripper_overrides.py` | 5609 | `414e6f8b36767044fcf3c77e89c3edc9bb32a5e5884547036b8842bfc7d5756f` |
| `.github/workflows/taming-ios.yml` | 45560 | `fabf9b9e5b338833ba06428baebc1354cf3fde44c0ffbb0c37695bdfdeb2f399` |
| `.github/workflows/taming-decompile.yml` | 16162 | `c4b7673698287d27ad24240d1acf94931459b16f5a752b38f55c4cbac7eb4783` |

`manifest.json` is the source of truth for these pins; `expected_inventory.json`
is the exact baseline from the prepared project (see
`taming/tam01/BLOCKERS.md` and `reports/taming/tam01.md`).

## Known upstream note (not fixed here)

`python scripts/taming/prepare_project.py --selftest` fails on Windows at
`assert patched == ["Assets/Plugins/Test.dll.meta"]` because `os.path.relpath`
returns backslashes (`Assets\Plugins\Test.dll.meta`). The normal prepare path
succeeds on Windows and is what `bootstrap.py` uses; this is an upstream
`prepare_project.py` portability bug for CI/tam06 to fix, not a bootstrap
blocker. The `selftest` path is POSIX-clean.

## Sharing with peers

The prepared project lives at `C:\taming\UnityProject` on agent-33 and can be
used over the Tailscale mesh (`ssh agent-33`) or each peer can run this pinned
bootstrap on their own RDP. Never commit `UnityProject/`, `export/`,
`scripts-extracted/`, `ci-repo/`, `.dll`, media, or the token.
