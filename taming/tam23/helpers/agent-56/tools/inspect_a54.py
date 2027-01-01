import hashlib, json, sys
from pathlib import Path

cand = Path(sys.argv[1] if len(sys.argv) > 1 else r"C:\dgps4-a56\work\tam23\a54_candidates")
base = Path(r"C:\dgps4-a56\work\tam23\baseline_src")
base_m = json.load(open(r"C:\dgps4-a56\work\tam23\baseline_manifest.json"))["files"]

def h(q):
    return hashlib.sha256(q.read_bytes()).hexdigest()[:12]

for p in sorted(cand.rglob("*.cs")):
    rel = p.relative_to(cand).as_posix()
    b = base / rel
    ct = p.read_text(encoding="utf-8", errors="replace")
    bt = b.read_text(encoding="utf-8", errors="replace") if b.exists() else ""
    e = base_m[rel]["errors"]
    m = base_m[rel]["markers"]
    print(f"{rel:52s} base={e:3d}/{m:3d} lines {len(ct.splitlines()):4d} vs {len(bt.splitlines()):4d} sha {h(p)}/{h(b)} note={ct.count('NoteDecompilerIssue')} il={ct.count('//IL_')} notfound={ct.count('Method not found @')} hyp={ct.count('HYPOTHESIS')}")
