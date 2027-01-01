import json, sys
from pathlib import Path
W = Path(r"C:\dgps4-a57\work\tam22")
a = json.load(open(W / "ilspy_w3.json"))
cl = json.load(open(W / "cluster.json"))
pf = {k.replace("\\", "/").replace("ilspy_w3/", ""): v for k, v in a["per_file_errors"].items()}
mk = a["per_file_markers"]
rows = []
for f in cl:
    rows.append((f, pf.get(f, 0), mk.get(f, 0)))
for f, e, m in rows:
    print("%-55s isp_err=%3d mk=%4d" % (f, e, m))
print("TOTAL isp_err=%d mk=%d" % (sum(r[1] for r in rows), sum(r[2] for r in rows)))
