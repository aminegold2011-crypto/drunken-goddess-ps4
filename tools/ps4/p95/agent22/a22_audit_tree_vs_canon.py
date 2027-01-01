import hashlib, json, os, sys
from pathlib import Path
WT = Path(r"C:/dgps4-a22/work/p95/wt_new")
CANON = Path(r"C:/dgps4-a22/work/p93/canon_pkg_extract/uroot")
OUT = Path(r"C:/dgps4-a22/work/p95")

def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

canon_files = {}
for p in sorted(CANON.rglob("*")):
    if p.is_file():
        rel = p.relative_to(CANON).as_posix()
        canon_files[rel] = (p.stat().st_size, sha(p))

identical, mismatched, missing, generated = {}, {}, {}, {}
for rel, (sz, h) in canon_files.items():
    if rel in ("eboot.bin", "sce_sys/keystone"):
        generated[rel] = {"bytes": sz, "sha256": h}
        continue
    wp = WT / rel
    if not wp.is_file():
        missing[rel] = {"canon_bytes": sz, "canon_sha256": h}
        continue
    wsz = wp.stat().st_size
    wh = sha(wp)
    if wh == h and wsz == sz:
        identical[rel] = {"bytes": sz, "sha256": h}
    else:
        mismatched[rel] = {"canon_bytes": sz, "canon_sha256": h, "tree_bytes": wsz, "tree_sha256": wh}

def by_top(d):
    out = {}
    for rel in d:
        top = rel.split("/")[0] if "/" in rel else "(root)"
        out[top] = out.get(top, 0) + 1
    return dict(sorted(out.items()))

# extras inventory from canonical package-report.json
report = json.load(open(r"C:/dgps4-a22/work/p93/canon_pkg_extract/package-report.json", encoding="utf-8")) if Path(r"C:/dgps4-a22/work/p93/canon_pkg_extract/package-report.json").is_file() else None
res = {
    "schema": "dg.ps4.p95.a22.tree_vs_canonical_payload.v1",
    "canonical_pkg_sha256": sha(r"C:/dgps4-a22/work/p93/canon_pkg/IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg") if Path(r"C:/dgps4-a22/work/p93/canon_pkg/IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg").is_file() else "c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755",
    "canonical_uroot_files": len(canon_files),
    "tree": "work/p95/wt_new @ 07703f4e40b39704dd3208cbb33dabf0b5e9e9ba",
    "identical_count": len(identical),
    "mismatched_count": len(mismatched),
    "missing_count": len(missing),
    "generated_count": len(generated),
    "identical_by_top": by_top(identical),
    "mismatched_by_top": by_top(mismatched),
    "missing_by_top": by_top(missing),
    "mismatched": mismatched,
    "missing": missing,
    "generated": generated,
}
(OUT / "audit_tree_vs_canon.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
print("canon_files", len(canon_files), "identical", len(identical), "mismatched", len(mismatched), "missing", len(missing), "generated", len(generated))
print("mismatched_by_top", by_top(mismatched))
print("missing_by_top", by_top(missing))
for rel in list(mismatched)[:40]:
    print("MISMATCH", rel, mismatched[rel]["canon_sha256"][:12], mismatched[rel]["tree_sha256"][:12], mismatched[rel]["tree_bytes"])
for rel in list(missing)[:20]:
    print("MISSING", rel)

