# `ui_asset_hash_probe` (task p53)

Small C#/.NET 10 companion probe that hashes the original cooked UI packages
through the shipping IoStore/pak containers using CUE4Parse `1.2.2.202612`.
It writes only derived metadata (`dgps4.ui_asset_hashes/1`): package path,
payload SHA-256, byte size, and the pak/container/chunk provenance recorded in
`analysis/iostore/packages.jsonl`. No package bytes are written to disk.

Build outputs (`bin/`, `obj/`) are git-ignored and never committed.

## Build

```powershell
dotnet build tools\ue5\ui_asset_hash_probe\UiAssetHashProbe.csproj -c Release -o C:\dgps4-cache\tools\ui_asset_hash_probe
```

Requires the .NET SDK that supports `net10.0` (`dotnet --version` observed:
`11.0.101` on agent-41) and the NuGet package `CUE4Parse 1.2.2.202612` (restored
during build). Original cache must exist (`python bin\ps4-fetch.py ensure`).

## Package list (deterministic, 279 packages)

`--packages` takes a newline-separated package list. The list committed to the
manifest is the sorted union of:

1. the 101 widget packages in `analysis/ui/layouts/index.json`,
2. every non-`/Script/` package path referenced by their layout JSON
   `asset_refs[]`,
3. every non-`/Script/` package path in `object_consts[]` and
   `soft_object_consts[]` of `analysis/ui/blueprint_evidence.json`.

```powershell
@'
import json, os
root = r"C:\dgps4-a41\repo"
idx = json.load(open(os.path.join(root, "analysis/ui/layouts/index.json"), encoding="utf-8"))
pkgs = {p["package"] for p in idx["packages"]}
for p in idx["packages"]:
    d = json.load(open(os.path.join(root, "analysis/ui/layouts", p["widget_output"]), encoding="utf-8"))
    for r in d.get("asset_refs", []):
        path = r.get("package") or r.get("path")
        if path and path.startswith("/") and not path.startswith("/Script/"):
            pkgs.add(path.split(".")[0])
ev = json.load(open(os.path.join(root, "analysis/ui/blueprint_evidence.json"), encoding="utf-8"))
for p in ev["packages"]:
    for cat in ("object_consts", "soft_object_consts"):
        for o in p.get(cat, []):
            pkg = o.get("package")
            if pkg and not pkg.startswith("/Script/"):
                pkgs.add(pkg)
open(r"C:\Users\RDP\AppData\Local\Temp\opencode\p53\hash_packages.txt", "w", encoding="utf-8", newline="\n").write("\n".join(sorted(pkgs)) + "\n")
print(len(pkgs))
'@ | python -
```

Result: 279 packages (101 widget + 178 referenced), 279/279 hashed,
69,362,107 payload bytes, 0 missing in IoStore index, 0 missing in provider,
0 failed. `analysis/ui/ui_asset_hashes.json` records
`inputs.packages_list.sha256 = 8fc13bcc93b6c35017d709cb1916a894cc86bd33147139576c7d27295da1038a`.

## Run

```powershell
C:\dgps4-cache\tools\ui_asset_hash_probe\UiAssetHashProbe.exe `
  --iostore-packages analysis\iostore\packages.jsonl `
  --packages C:\Users\RDP\AppData\Local\Temp\opencode\p53\hash_packages.txt `
  --out analysis\ui\ui_asset_hashes.json
```

Options: `--paks <dir>` (default
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks`),
`--game GAME_UE5_8`. Exit code 0 on success, 3 on missing inputs.

Then regenerate/verify the joined outputs:

```powershell
python tools\ue5\build_recovered_ui.py build --repo-root .
python tools\ue5\build_recovered_ui.py check --repo-root .
```

See `docs/ui/widget_inventory.md` for counts, screens, gaps and provenance.
