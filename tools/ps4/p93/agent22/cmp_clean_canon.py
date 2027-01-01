import difflib
import hashlib
import json
import re
from pathlib import Path

P = Path(r"C:\dgps4-a22\work\p93")


def lines(p):
    return p.read_text(encoding="utf-8").splitlines()


for a, b, tag in [
    (P / "can_a44_build-info.txt", P / "out_clean/build-info.txt", "build-info"),
    (P / "can_a44_SHA256SUMS.txt", P / "out_clean/SHA256SUMS.txt", "sums"),
]:
    x, y = lines(a), lines(b)
    print("==", tag, "canon lines", len(x), "clean lines", len(y))
    for l in difflib.unified_diff(x, y, "canon", "clean", lineterm="", n=0):
        if l.startswith(("---", "+++", "@@")):
            continue
        print("  ", l[:180])

print("== reproduce.sh normalized structure diff")
def norm(ls):
    out = []
    for l in ls:
        l = re.sub(r"C:/dgps4-a(?:22|30)/[^\s'\"]+", "<PATH>", l)
        l = re.sub(r"2027-01-01T\d\d:\d\d:\d\dZ", "<UTC>", l)
        l = re.sub(r"\b[0-9a-f]{64}\b", "<SHA>", l)
        out.append(l)
    return out

x = norm(lines(P / "can_a44_reproduce.sh"))
y = norm(lines(P / "out_clean/reproduce.sh"))
d = list(difflib.unified_diff(x, y, "canon", "clean", lineterm="", n=0))
print("canon lines", len(x), "clean lines", len(y), "diff lines", len(d))
for l in d[:40]:
    if l.startswith(("---", "+++")):
        continue
    print("  ", l[:170])

print("== clean vs r2 build-info diff")
x = lines(P / "out_final/build-info.txt")
y = lines(P / "out_clean/build-info.txt")
for l in difflib.unified_diff(x, y, "r2", "clean", lineterm="", n=0):
    if l.startswith(("---", "+++", "@@")):
        continue
    print("  ", l[:180])

# clean staging vs canonical extras/assets equality and files diff
c = json.loads((P / "can_a44_package-report.json").read_text(encoding="utf-8"))
cl = json.loads((P / "out_clean/package-report.json").read_text(encoding="utf-8"))
cmap = {e["path"]: (e["sha256"], e["bytes"]) for e in c["staging"]["files"]}
smap = {e["path"]: (e["sha256"], e["bytes"]) for e in cl["staging"]["files"]}
diff = [k for k in sorted(set(cmap) | set(smap)) if cmap.get(k) != smap.get(k)]
print("clean staging vs canon: files", len(smap), "diff", diff)
print("assets list equal:", c["staging"]["assets"] == cl["staging"]["assets"])
print("extras list equal:", c["staging"]["extras"] == cl["staging"]["extras"])
# file source path differences count
src_map = {e["path"]: e.get("source") for e in cl["staging"]["files"]}
src_c = {e["path"]: e.get("source") for e in c["staging"]["files"]}
same_src = sum(1 for k in src_map if src_map[k] == src_c.get(k))
print("source field same count", same_src, "of", len(src_map), "sample r2/clean/Canon:")
for k in ["eboot.bin", "assets/manifest.json", "analysis/gameplay/blueprint_probe.json", "analysis/fonts/atlas/font_atlas_000.r8"]:
    print("  ", k)
    print("     clean:", src_map.get(k))
    print("     canon:", src_c.get(k))

# file hashes of out_clean pkg & metadata
for f in ["out_clean/IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg", "out_clean/package-report.json", "out_clean/build-info.txt", "out_clean/reproduce.sh", "out_clean/pkg.gp4"]:
    p = P / f
    print(f, p.stat().st_size, hashlib.sha256(p.read_bytes()).hexdigest())
