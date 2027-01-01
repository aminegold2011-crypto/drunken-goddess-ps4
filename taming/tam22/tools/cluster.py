import json, os, sys
from pathlib import Path
W = Path(r"C:\dgps4-a57\work\tam22")
base = json.load(open(W / "baseline_w3.json"))

def norm(d, prefix):
    out = {}
    for k, v in d.items():
        k = k.replace("\\", "/")
        if k.startswith(prefix + "/"):
            k = k[len(prefix) + 1:]
        out[k] = v
    return out

pfe = norm(base["per_file_errors"], "baseline_w3")
pfm = norm(base["per_file_markers"], "baseline_w3")
items = sorted(pfe.items(), key=lambda kv: (-kv[1], kv[0]))
cluster = [f for i, (f, e) in enumerate(items, 1) if 46 <= i <= 75]
assert len(cluster) == 30 and sum(pfe[f] for f in cluster) == 2399, (len(cluster), sum(pfe[f] for f in cluster))
json.dump(cluster, open(W / "cluster.json", "w"), indent=1)
for i, f in enumerate(cluster, 46):
    print(f"{i:3d} {f:55s} base err={pfe[f]:4d} mk={pfm.get(f,0):4d}")
print("sum", sum(pfe[f] for f in cluster), "markers", sum(pfm.get(f, 0) for f in cluster))
