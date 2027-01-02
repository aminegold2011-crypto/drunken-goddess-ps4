import hashlib, os, sys
from pathlib import Path
new = Path(r"D:\fix02_v4\pkg\work\package-work\extract\uroot")
ref = Path(r"D:\fix02_v4\v21\extract\uroot")
def table(root):
    out = {}
    for dp, _dn, fns in os.walk(root):
        for fn in fns:
            p = Path(dp) / fn
            rel = p.relative_to(root).as_posix()
            out[rel] = (p.stat().st_size, hashlib.sha256(p.read_bytes()).hexdigest())
    return out
a = table(new); b = table(ref)
print("new files", len(a), "ref files", len(b))
print("only_new", sorted(set(a)-set(b)))
print("only_ref", sorted(set(b)-set(a)))
diffs = [(k, a[k], b[k]) for k in sorted(set(a)&set(b)) if a[k] != b[k]]
print("diffs", len(diffs))
for k, x, y in diffs[:20]: print(k, x, y)
eb = (new / "eboot.bin").read_bytes()
print("eboot size", len(eb), "sha", hashlib.sha256(eb).hexdigest())
print("eboot bad path", eb.find(b"C:/Program Files/Git"), "good path", eb.find(b"/app0/assets/shaders\x00"))
assert len(a)==422 and not (set(a)^set(b))
assert len(diffs)==1 and diffs[0][0]=="eboot.bin"
assert eb.find(b"C:/Program Files/Git") < 0 and eb.find(b"/app0/assets/shaders\x00") >= 0
print("VERIFY_BUILT_V4_OK")
