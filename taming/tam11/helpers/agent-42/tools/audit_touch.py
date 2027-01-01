import pathlib
import re
from collections import Counter

root = pathlib.Path(r"C:\taming\raw_18248389564\x\Assets\Scripts\Assembly-CSharp")
pat = re.compile(r'"(touch\.[a-z0-9_]+)"')
occ = []
for p in root.rglob("*.cs"):
    t = p.read_text(encoding="utf-8", errors="replace")
    for m in pat.finditer(t):
        line = t[: m.start()].count("\n") + 1
        occ.append((p.name, line, m.group(1)))
print("total occurrences", len(occ))
c = Counter(x[2] for x in occ)
print("unique ids", len(c))
for k in sorted(c):
    files = sorted(set(x[0] for x in occ if x[2] == k))
    print(f"{k}: {c[k]} {files}")

# find BuildTouchCommands definition line range
for p in root.rglob("*.cs"):
    t = p.read_text(encoding="utf-8", errors="replace")
    if "BuildTouchCommands" in t:
        print("BuildTouchCommands in", p, "line", t[: t.find("BuildTouchCommands")].count("\n") + 1)
        i = t.find("BuildTouchCommands")
        start = t.rfind("public", 0, i)
        print(t[start : start + 9000])
        break
