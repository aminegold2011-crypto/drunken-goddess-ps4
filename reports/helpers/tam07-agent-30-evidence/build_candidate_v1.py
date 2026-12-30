#!/usr/bin/env python3
"""Build the tam07 candidate overlay from pushed tam02/tam04/tam05 branches."""
import json, os, shutil, sys, hashlib
from pathlib import Path

SRC = Path(r"C:\dgps4-a30\work\src")
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else r"C:\dgps4-a30\work\cand")
TAM02 = SRC / "taming_overrides" / "taming" / "overrides" / "Assets"
TAM04 = SRC / "taming_project" / "taming" / "project"
TAM05 = SRC / "taming_assets" / "taming" / "assets"
EXCLUDE_TAM02 = {
    "Scripts/Assembly-CSharp/Properties/AssemblyInfo.cs",
    "Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs",
}
EXCLUDE_TAM04 = set(json.loads(os.environ.get("EXCLUDE_TAM04", "[]")))
TAM05_FULL = TAM05 / "overlay"
TAM05_MANIFEST = json.loads((TAM05 / "tam05_manifest.json").read_text(encoding="utf-8"))

if OUT.exists():
    shutil.rmtree(OUT)
OUT.mkdir(parents=True)

stats = {"tam02": 0, "tam04": 0, "tam05_copy": 0, "tam05_applier_only": 0}
# tam02
for dp, _, fs in os.walk(TAM02):
    for f in sorted(fs):
        src = Path(dp) / f
        rel = src.relative_to(TAM02).as_posix()
        if rel in EXCLUDE_TAM02:
            continue
        dst = OUT / "Assets" / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        stats["tam02"] += 1
# tam04 (Assets, Packages, ProjectSettings only; README/manifest are metadata)
for top in ("Assets", "Packages", "ProjectSettings"):
    base = TAM04 / top
    for dp, _, fs in os.walk(base):
        for f in sorted(fs):
            src = Path(dp) / f
            rel = src.relative_to(TAM04).as_posix()
            if rel in EXCLUDE_TAM04:
                continue
            dst = OUT / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dst)
            stats["tam04"] += 1
# tam05: only file-mode entries that are pure adds/replacements with matching preimage or create-on-absent
for rec in TAM05_MANIFEST["files"]:
    tgt = rec["target"]
    mode = rec.get("apply_mode", "file")
    src = TAM05_FULL / tgt
    if mode == "file":
        # skip fixed-GUID fresh support .meta? Those are fine (collision checked at apply time)
        dst = OUT / tgt
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        stats["tam05_copy"] += 1
    else:
        stats["tam05_applier_only"] += 1

print(json.dumps(stats, indent=1))
# manifest of overlay files
entries = []
for dp, _, fs in os.walk(OUT):
    for f in sorted(fs):
        p = Path(dp) / f
        rel = p.relative_to(OUT).as_posix()
        data = p.read_bytes()
        entries.append({"path": rel, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})
entries.sort(key=lambda x: x["path"])
(OUT.parent / (OUT.name + ".manifest.json")).write_text(json.dumps({"files": entries, "count": len(entries)}, indent=1) + "\n", encoding="utf-8")
print("overlay files:", len(entries), "bytes:", sum(e["bytes"] for e in entries))
