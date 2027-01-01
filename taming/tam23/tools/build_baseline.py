import json, shutil, sys, time
from pathlib import Path
sys.path.insert(0, r"C:\dgps4-a56\work\tam23\tools")
import tam23_lib as L
src = L.WORK / "baseline_src"
if src.exists(): shutil.rmtree(src)
shutil.copytree(L.RAW, src)
counts = {}
for label, root in [("fixtures", L.FIX)] + [(n, L.INPUTS / n) for n in L.BASELINES]:
    r = L.resolve_cs_root(root)
    applied, skipped = L.apply_tree(r, src, label, verbose=False)
    counts[label] = len(applied)
print("applied", counts)
t=time.time()
d = L.compile_tree(src, L.WORK / "baseline_out", "baseline")
print("compile sec", round(time.time()-t,1))
(L.WORK/"compile_after.json").write_text(json.dumps(d, indent=1), encoding="utf-8")
print("metrics", json.dumps({k:d[k] for k in ("rc","sources","refs","errors","files_with_errors","files_zero_error","files_zero_error_zero_markers","markers_total","hard_markers_total")}, indent=1))
man = json.load(open(r"C:\dgps4-a56\work\tam23\inputs\a56h\taming\tam23\helpers\agent-56\evidence\baseline_manifest.json", encoding="utf-8"))
mf = man["files"]
diffs=[]
allkeys=set(mf)|set(d["per_file_errors"])|set(d["per_file_markers"])
for k in sorted(allkeys):
    be = mf.get(k,{}).get("errors",0); bm = mf.get(k,{}).get("markers",0)
    ae = d["per_file_errors"].get(k,0); am = d["per_file_markers"].get(k,0)
    if be!=ae or bm!=am:
        diffs.append((k,be,ae,bm,am))
print("manifest diffs vs a56:", len(diffs))
for x in diffs[:20]: print(x)
