import json, sys

a = json.load(open(sys.argv[1], encoding="utf-8"))
b = json.load(open(sys.argv[2], encoding="utf-8"))
d = []

def walk(x, y, p=""):
    if type(x) != type(y):
        d.append((p, x, y)); return
    if isinstance(x, dict):
        for k in sorted(set(x) | set(y)):
            if k not in x or k not in y:
                d.append((p + "/" + k, x.get(k, "<missing>"), y.get(k, "<missing>")))
            else:
                walk(x[k], y[k], p + "/" + k)
    elif isinstance(x, list):
        if len(x) != len(y):
            d.append((p + "/len", len(x), len(y)))
        for i, (u, v) in enumerate(zip(x, y)):
            walk(u, v, p + "[%d]" % i)
    elif x != y:
        d.append((p, x, y))

walk(a, b)
sem = []
for p, x, y in d:
    sx, sy = str(x), str(y)
    if "par07_a23" in sx or "par07_a23" in sy:
        continue
    if "Ran 73 tests" in sx and "Ran 73 tests" in sy:
        continue
    if p.endswith("/cmd[0]") and "dg_runtime.exe" in sx and "dg_runtime.exe" in sy:
        continue
    sem.append((p, x, y))
print("all diffs", len(d), "semantic diffs", len(sem))
for p, x, y in sem[:60]:
    print(p, "|", repr(x)[:200], "|", repr(y)[:200])
