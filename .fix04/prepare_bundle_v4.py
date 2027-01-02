import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

base = Path(r"D:\fix02_v4")
uroot = base / "v21" / "extract" / "uroot"
bundle = base / "bundle_v2"
assets = uroot / "assets"
manifest_path = assets / "manifest.json"
m = json.loads(manifest_path.read_text(encoding="utf-8"))
print("manifest packs", len(m["packs"]), "entries", len(m["entries"]), flush=True)

if bundle.exists():
    shutil.rmtree(bundle)
(bundle / "packs").mkdir(parents=True)


def link(src: Path, dst: Path):
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        dst.unlink()
    os.link(src, dst)


def sha256_file(path: Path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            b = f.read(8 * 1024 * 1024)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


aux_dir = base / "bundle_meta"
if not aux_dir.is_dir():
    aux_dir = Path(r"C:\\dgps4-a56\\work\\fix02_v4\\elf\\src\\analysis\\bundle_v2")
for name in ("manifest.json", "bundle_lock.json", "sha256_index.json", "SHA256SUMS"):
    link(aux_dir / name, bundle / name)
for p in m["packs"]:
    src = assets / p["path"]
    dst = bundle / p["path"]
    assert src.is_file(), src
    link(src, dst)
loose = [e for e in m["entries"] if e.get("storage") == "loose"]
for e in loose:
    src = assets / e["path"]
    dst = bundle / e["path"]
    assert src.is_file(), src
    link(src, dst)
print("linked packs", len(m["packs"]), "loose", len(loose), flush=True)

bad = 0
for p in m["packs"]:
    path = bundle / p["path"]
    h = sha256_file(path)
    size = path.stat().st_size
    if h != p["sha256"] or size != p["bytes"]:
        print("PACK MISMATCH", p["id"], size, p["bytes"], h, p["sha256"], flush=True)
        bad += 1
for e in loose:
    path = bundle / e["path"]
    h = sha256_file(path)
    size = path.stat().st_size
    if h != e["sha256"] or size != e["size"]:
        print("LOOSE MISMATCH", e["path"], size, e["size"], h, e["sha256"], flush=True)
        bad += 1
print("bundle_mismatches", bad, flush=True)

tsv = base / "extra_files_313.local.tsv"
lines = [l for l in tsv.read_text(encoding="utf-8").splitlines() if l.strip()]
print("extra_tsv_lines", len(lines), flush=True)
missing = []
for l in lines:
    host, stage = l.split("\t")
    if not Path(host).is_file():
        missing.append((host, stage))
print("extra_missing_hosts", len(missing), missing[:3], flush=True)

shaders = assets / "shaders"
print("shaders", sorted(p.name for p in shaders.glob("*.sb")), flush=True)
print("prepared_sha256", sha256_file(assets / "prepared_movies_manifest.json"), flush=True)
sys.exit(1 if bad or missing else 0)
