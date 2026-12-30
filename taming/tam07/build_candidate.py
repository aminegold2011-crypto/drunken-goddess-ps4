#!/usr/bin/env python3
"""Build the unified tam07 MDRG candidate taming-overrides/ payload.

Usage:
  python build_candidate.py --tam02 DIR --tam04 DIR --pristine DIR --post-tam05 DIR \
      --out DIR [--tam05-manifest FILE]

Inputs:
  --tam02         tam02 deliverable root containing Assets/ (agent-59/tam02)
  --tam04         tam04 deliverable root containing Assets/ Packages/ ProjectSettings/
                  (agent-56/tam04)
  --pristine      freshly prepared UnityProject from export run 52770793666
                  (scripts/taming/prepare_project.py on taming-unity-export.zip)
  --post-tam05    same project after `apply_tam05.py --project DIR --apply`
  --out           output directory for the overlay payload (Default: ./candidate/taming-overrides)
  --tam05-manifest  tam05_manifest.json (for the 6 removed stub paths; Default: ../src/tam05/...)

The payload contains only text files under Assets/, Packages/ and ProjectSettings/,
plus root README.md, manifest.json and deletions.json. It requires the patched
scripts/taming/apply_taming_overlay.py (deletions.json support) from this candidate.
"""
import argparse
import hashlib
import json
import os
import shutil
import sys

EXPORT_RUN_ID = 52770793666
MDRG_BASE_COMMIT = "4fcdb108046176bd626e7ed0981ce727f546e13f"
OVERLAY_REVISION = 2
TAM02_EXCLUDE = {
    "Assets/Scripts/Assembly-CSharp/Properties/AssemblyInfo.cs",
    "Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs",
}
TAM04_EXCLUDE = {
    "Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs.meta",
    "Assets/Scenes/MassageRoom.unity",
}
TOP_DIRS = ("Assets", "Packages", "ProjectSettings")
ALLOWED_ROOT_IGNORED = {"README.md", "manifest.json", "deletions.json"}


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def walk_top(base):
    out = {}
    for top in TOP_DIRS:
        root_dir = os.path.join(base, top)
        if not os.path.isdir(root_dir):
            continue
        for root, dirs, files in os.walk(root_dir):
            dirs.sort()
            for name in sorted(files):
                full = os.path.join(root, name)
                rel = os.path.relpath(full, base).replace(os.sep, "/")
                out[rel] = full
    return out


def main(argv=None):
    here = os.path.dirname(os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--tam02", required=True)
    ap.add_argument("--tam04", required=True)
    ap.add_argument("--pristine", required=True)
    ap.add_argument("--post-tam05", required=True)
    ap.add_argument("--out", default=os.path.join(here, "candidate", "taming-overrides"))
    ap.add_argument("--tam05-manifest", default=None)
    args = ap.parse_args(argv)

    tam05_manifest_path = args.tam05_manifest or os.path.join(
        here, "..", "..", "..", "..", "src", "tam05", "taming", "assets", "tam05_manifest.json"
    )
    if not os.path.isfile(tam05_manifest_path):
        ap.error("tam05 manifest not found: " + tam05_manifest_path)

    pristine = walk_top(args.pristine)
    post = walk_top(args.post_tam05)
    tam02 = walk_top(args.tam02)
    tam04 = walk_top(args.tam04)

    tam02_files = sorted(set(tam02) - TAM02_EXCLUDE)
    tam04_files = sorted(set(tam04) - TAM04_EXCLUDE)
    tam05_created = sorted(k for k in post if k not in pristine)
    tam05_changed = sorted(k for k in post if k in pristine and sha256_file(post[k]) != sha256_file(pristine[k]))
    tam05_files = sorted(set(tam05_created) | set(tam05_changed))

    # Each overlay file must come from exactly one source.
    source_map = {}
    for rel in tam02_files:
        source_map[rel] = ("tam02", tam02[rel])
    for rel in tam04_files:
        if rel in source_map:
            raise SystemExit("collision tam04 vs %s: %s" % (source_map[rel][0], rel))
        source_map[rel] = ("tam04", tam04[rel])
    for rel in tam05_files:
        if rel in source_map:
            raise SystemExit("collision tam05 vs %s: %s" % (source_map[rel][0], rel))
        src = post[rel]
        label = "tam05" if rel != "Assets/Scenes/MassageRoom.unity" else "tam05-scene"
        source_map[rel] = (label, src)

    # Collect tam05 removed stub paths.
    with open(tam05_manifest_path, encoding="utf-8") as handle:
        t5m = json.load(handle)
    deletions = sorted(r["target"] for r in t5m["removed_files"])

    # Verify no source file is binary/NUL and all live under allowed top dirs.
    records = []
    total_bytes = 0
    for rel in sorted(source_map):
        label, src = source_map[rel]
        top = rel.split("/", 1)[0]
        if top not in TOP_DIRS:
            raise SystemExit("file outside allowed top dirs: " + rel)
        with open(src, "rb") as handle:
            data = handle.read()
        if b"\x00" in data[:8192]:
            raise SystemExit("NUL bytes in overlay file: " + rel)
        digest = hashlib.sha256(data).hexdigest()
        action = "replace" if rel in pristine else "add"
        records.append({
            "path": rel,
            "action": action,
            "bytes": len(data),
            "sha256": digest,
            "source": label,
        })
        total_bytes += len(data)

    out = os.path.abspath(args.out)
    if os.path.isdir(out):
        shutil.rmtree(out)
    os.makedirs(out)
    for rec in records:
        _, src = source_map[rec["path"]]
        dst = os.path.join(out, *rec["path"].split("/"))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copyfile(src, dst)
        if sha256_file(dst) != rec["sha256"]:
            raise SystemExit("copy hash mismatch: " + rec["path"])

    deletions_doc = {
        "schema": "taming-overlay-deletions/1",
        "note": (
            "tam05 replaces 3 AssetRipper stub .shader files with .shadergraph assets that reuse "
            "the same GUIDs; the superseded stub .shader + .shader.meta files must be removed by "
            "the patched scripts/taming/apply_taming_overlay.py (root deletions.json support)."
        ),
        "delete": deletions,
    }
    with open(os.path.join(out, "deletions.json"), "w", encoding="utf-8", newline="\n") as handle:
        json.dump(deletions_doc, handle, indent=2)
        handle.write("\n")

    manifest = {
        "schema": "taming-override-manifest/1",
        "task": "tam07",
        "export_run_id": EXPORT_RUN_ID,
        "mdrg_base_commit": MDRG_BASE_COMMIT,
        "overlay_revision": OVERLAY_REVISION,
        "generated_by": "taming/tam07/build_candidate.py",
        "sources": {
            "tam02": "agent-59/tam02 @ 3955171 (234 Assembly-CSharp .cs; excludes Properties/AssemblyInfo.cs and _PrivateImplementationDetails_.cs)",
            "tam04": "agent-56/tam04 @ a794459 (94 curated files; excludes stale _PrivateImplementationDetails_.cs.meta and old-baseline MassageRoom.unity)",
            "tam05": "agent-52/tam05 @ b4bf454 (apply_tam05.py --apply on run 52770793666 export: 91 overlay files + 1 scene prune)",
        },
        "summary": {
            "files": len(records),
            "bytes": total_bytes,
            "add": sum(1 for r in records if r["action"] == "add"),
            "replace": sum(1 for r in records if r["action"] == "replace"),
            "deletions": len(deletions),
            "by_source": {
                "tam02": len(tam02_files),
                "tam04": len(tam04_files),
                "tam05": len(tam05_files),
            },
        },
        "deletions": deletions,
        "files": records,
    }
    with open(os.path.join(out, "manifest.json"), "w", encoding="utf-8", newline="\n") as handle:
        json.dump(manifest, handle, indent=2, sort_keys=False)
        handle.write("\n")

    readme = f"""# Taming repair overlay (tam07 candidate, overlay revision {OVERLAY_REVISION})

Unified text-only overlay for export run `{EXPORT_RUN_ID}` (MDRG main
`{MDRG_BASE_COMMIT[:7]}`). Generated deterministically by
`taming/tam07/build_candidate.py` in the DG fleet repo.

## Contents ({len(records)} files, {total_bytes} bytes)

- `Assets/Scripts/Assembly-CSharp/**/*.cs` - **{len(tam02_files)}** recovered
  scripts from tam02 (`agent-59/tam02`); excludes `Properties/AssemblyInfo.cs`
  and `_PrivateImplementationDetails_.cs` (dropped by `prepare_project.py`).
- **{len(tam04_files)}** curated project/settings/plugin-meta/scene-meta fixes from
  tam04 (`agent-56/tam04`); excludes the stale
  `Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs.meta` and the
  old-baseline `Assets/Scenes/MassageRoom.unity` (GUID-randomised vs run
  {EXPORT_RUN_ID}).
- **{len(tam05_files)}** files from tam05 (`agent-52/tam05`, `apply_tam05.py` on a
  fresh run-{EXPORT_RUN_ID} project): 56 replacement `.shader` files, 3 TMP
  `.shadergraph` + 3 `.shadergraph.meta` (same GUIDs as the removed stubs),
  9 `.cginc`, 2 `.hlsl`, 7 semantic material patches and the pruned
  `Assets/Scenes/MassageRoom.unity` (sha256
  `9173c31bcb6150a2641b4c52516d7b7b89fe4fbd275593ccb20767f4b48fbddd`,
  GUID-normalised `0f3d295e786b2f3197fe6b8fd524966f21a9d5ca6ac88d603b05147ff230fd78`,
  removing uncalled `MassageDebugTool`/`LanguageDebugSwitcher` components).
- `deletions.json` - the 3 superseded stub `.shader` files and their `.shader.meta`
  files (6 paths) replaced by the `.shadergraph` assets (same GUIDs).

## Apply

Requires the patched `scripts/taming/apply_taming_overlay.py` in this candidate
(optional root `deletions.json` support; old script rejects the root file):

```sh
python3 scripts/taming/apply_taming_overlay.py taming-overrides UnityProject --manifest overlay-manifest.json
python3 scripts/taming/validate_taming_project.py UnityProject --json-out project-preflight.json
```

The workflow `.github/workflows/taming-ios.yml` defaults are bumped to
`export_run_id: {EXPORT_RUN_ID}` and `overlay_revision: {OVERLAY_REVISION}` so the UI
cache key is invalidated.

## Verification status

On a freshly prepared run-{EXPORT_RUN_ID} project the overlay applies cleanly
and tam05 verification passes 15/15 checks (59/59 stub GUIDs resolved, 0
unresolved YAML GUID references). `validate_taming_project.py` still reports
**1 error (4 files)**: `ActionEntryButton.cs`, `ArinNextPanel.cs`,
`Reception/Controllers/CommandExecutor.cs` (2 markers) and `WRMY/Lobby/HStatusPage.cs`
retain raw Cpp2IL hard markers because tam02 did not deliver clean overrides for
them; Unity Editor import/compile is therefore expected to fail preflight until
tam08-tam11/tam12 overrides land. `validate_taming_project.py` also emits a
non-fatal warning for 2 shaders whose header comments mention the generator
string `DummyShaderTextExporter` (bytes are tam05-exact; verify_overlay reports
0 dummy markers).
"""
    with open(os.path.join(out, "README.md"), "w", encoding="utf-8", newline="\n") as handle:
        handle.write(readme)

    print(json.dumps({
        "out": out,
        "files": len(records),
        "bytes": total_bytes,
        "add": manifest["summary"]["add"],
        "replace": manifest["summary"]["replace"],
        "deletions": len(deletions),
        "by_source": manifest["summary"]["by_source"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
