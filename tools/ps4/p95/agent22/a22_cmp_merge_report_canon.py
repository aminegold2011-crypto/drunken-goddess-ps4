import json, hashlib
from pathlib import Path
P95 = Path(r"C:/dgps4-a22/work/p95")
P93 = Path(r"C:/dgps4-a22/work/p93")
can = json.loads((P93/"can_a44_package-report.json").read_text(encoding="utf-8"))
new = json.loads((P95/"out_merge_canon/package-report.json").read_text(encoding="utf-8"))

def sha(p):
    h=hashlib.sha256()
    with open(p,"rb") as f:
        for c in iter(lambda: f.read(8<<20), b""): h.update(c)
    return h.hexdigest()

cs, ns = can["staging"], new["staging"]
cmap = {e["path"]: (e["bytes"], e["sha256"]) for e in cs["files"]}
nmap = {e["path"]: (e["bytes"], e["sha256"]) for e in ns["files"]}
print("staging files canon/new:", len(cmap), len(nmap), "only_canon:", sorted(set(cmap)-set(nmap))[:10], "only_new:", sorted(set(nmap)-set(cmap))[:10])
diff = [k for k in sorted(set(cmap)&set(nmap)) if cmap[k]!=nmap[k]]
print("staging content diff count:", len(diff), diff[:30])
for key in ("assets","extras"):
    ca = [{k:v for k,v in e.items() if k!="source" and k!="method"} for e in cs[key]]
    na = [{k:v for k,v in e.items() if k!="source" and k!="method"} for e in ns[key]]
    print(key, "canon/new:", len(ca), len(na), "equal_ignoring_source_method:", ca==na)
    if ca!=na:
        for i,(a,b) in enumerate(zip(ca,na)):
            if a!=b:
                print(" first diff idx", i, a, b); break
print("counts canon:", cs["asset_file_count"], cs["extra_asset_file_count"], cs["file_count"], cs["total_bytes"], cs["asset_total_bytes"], cs["extra_asset_total_bytes"])
print("counts new  :", ns["asset_file_count"], ns["extra_asset_file_count"], ns["file_count"], ns["total_bytes"], ns["asset_total_bytes"], ns["extra_asset_total_bytes"])
# gp4 normalize
cg = (P93/"can_a44_pkg.gp4").read_bytes()
ng = (P95/"out_merge_canon/pkg.gp4").read_bytes()
import re
def norm(g):
    g = re.sub(rb"<volume_ts>[^<]+</volume_ts>", b"<volume_ts>VOL</volume_ts>", g)
    return g
print("gp4 sizes:", len(cg), len(ng), "equal_after_volume_ts_norm:", norm(cg)==norm(ng))
print("canon volume_ts:", re.search(rb"<volume_ts>([^<]+)</volume_ts>", cg).group(1).decode())
print("new   volume_ts:", re.search(rb"<volume_ts>([^<]+)</volume_ts>", ng).group(1).decode())
if norm(cg)!=norm(ng):
    cl=cg.decode("utf-8", "replace").splitlines(); nl=ng.decode("utf-8","replace").splitlines()
    import difflib
    d=[l for l in difflib.unified_diff(cl,nl,lineterm="",n=0) if l.startswith(("+","-")) and not l.startswith(("+++","---"))]
    print("gp4 diff lines:", len(d)); print("\n".join(x[:200] for x in d[:20]))
# output artifact hashes
for f in ("IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg","package-report.json","pkg.gp4","reproduce.sh","build-info.txt","SHA256SUMS.txt"):
    p=P95/"out_merge_canon"/f
    print("ART", f, p.stat().st_size, sha(p))
# canonical v2.1 PKG identity (c1d9a22a... 2,784,952,320 B; local copy was omitted by RDP restore)
CANON_SHA = "c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755"
cp = P93/"canon_pkg/IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg"
if cp.is_file():
    print("CANON_PKG", cp.stat().st_size, sha(cp))
else:
    print("CANON_PKG_RECORDED", 2784952320, CANON_SHA)
np = P95/"out_merge_canon/IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg"
print("NEW_PKG", np.stat().st_size, sha(np))
