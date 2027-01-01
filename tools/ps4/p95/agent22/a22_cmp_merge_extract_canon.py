import hashlib, json
from pathlib import Path
CAN = Path(r"C:/dgps4-a22/work/p93/canon_pkg_extract/uroot")
NEW = Path(r"C:/dgps4-a22/work/p95/merge_extract/uroot")
def sha(p):
    h=hashlib.sha256()
    with open(p,"rb") as f:
        for c in iter(lambda: f.read(8<<20), b""): h.update(c)
    return h.hexdigest()
def m(root):
    return {p.relative_to(root).as_posix(): (p.stat().st_size, sha(p)) for p in root.rglob("*") if p.is_file()}
c=m(CAN); n=m(NEW)
print("canon files", len(c), "new files", len(n), "only_canon", sorted(set(c)-set(n)), "only_new", sorted(set(n)-set(c)))
diff = {k:(c[k],n[k]) for k in sorted(set(c)&set(n)) if c[k]!=n[k]}
print("diff count", len(diff))
for k,(a,b) in diff.items(): print("DIFF", k, "canon", a, "new", b)
# Check boot pins and manifests
keys = ["analysis/gameplay/blueprint_probe.json","analysis/gameplay/extracted/event_scripts/title.json","analysis/video/video_inventory.json",
        "assets/prepared_movies_manifest.json","analysis/video/prepared_movies_manifest.json","movies/prepared_movies_manifest.json",
        "eboot.bin"]
out = {}
for k in keys:
    out[k] = {"in_new": k in n, "new": n.get(k), "canon": c.get(k)}
    print("KEY", k, out[k]["new"])
# manifest stale check
stale = [k for k,(sz,h) in n.items() if h=="1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab"]
print("stale 1df0c144 occurrences in rebuilt:", stale)
print("uniform720 370f53cf occurrences:", [k for k,(sz,h) in n.items() if h=="370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f"])
shaders = sorted(k for k in n if k.startswith("assets/shaders/") and k.endswith(".sb"))
print("shaders", len(shaders), shaders)
tops = {}
for k in n:
    t = k.split("/")[0]
    tops[t] = tops.get(t,0)+1
print("tops", dict(sorted(tops.items())))
# eboot host token scan
eb = (NEW/"eboot.bin").read_bytes()
for tok in (b"C:/Program Files/Git", b"C:/dgps4-a22/work/p95", b"C:/dgps4-a22", b"/app0/assets/shaders"):
    print("eboot token", tok, eb.count(tok))
# payload summary
print("total files", len(n), "total bytes", sum(v[0] for v in n.values()))
