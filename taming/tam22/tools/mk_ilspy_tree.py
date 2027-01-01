import json, shutil, re
from pathlib import Path
W = Path(r"C:\dgps4-a57\work\tam22")
IL = Path(r"C:\taming\ilspy_all")
src = W / "baseline_w3"
dst = W / "ilspy_w3"
if dst.exists():
    shutil.rmtree(dst)
shutil.copytree(src, dst)
cl = json.load(open(W / "cluster.json"))
idx = {p.name: p for p in IL.rglob("*.cs")}
for f in cl:
    shutil.copyfile(idx[Path(f).name], dst / f)
# marker breakdown
brk = {}
for f in cl:
    p = [x for x in idx.values() if x.name == Path(f).name][0]
    t = p.read_text(encoding="utf-8", errors="replace")
    brk[f] = {
        "il_comments": len(re.findall(r"//\s*IL_", t)),
        "note_calls": t.count("NoteDecompilerIssue("),
        "method_not_found": t.count("Method not found @"),
        "refcast": len(re.findall(r"\([A-Za-z_][\w<>\[\], .]*\)\(ref ", t)),
    }
json.dump(brk, open(W / "ilspy_markers.json", "w"), indent=1)
for f in cl:
    b = brk[f]
    print(f"{f:55s} IL={b['il_comments']:3d} Note={b['note_calls']:3d} MNF={b['method_not_found']:3d} refcast={b['refcast']:2d}")
