import json, sys, hashlib, difflib

old_path, new_path = sys.argv[1], sys.argv[2]
old = [l for l in open(old_path, encoding="utf-8").read().splitlines() if l.strip()]
new = [l for l in open(new_path, encoding="utf-8").read().splitlines() if l.strip()]
print(f"old_lines={len(old)} new_lines={len(new)}")
print("old_sha256=", hashlib.sha256(open(old_path,'rb').read()).hexdigest())
print("new_sha256=", hashlib.sha256(open(new_path,'rb').read()).hexdigest())
print("header line1 equal?", old[0] == new[0])
o0, n0 = json.loads(old[0]), json.loads(new[0])
print("header diffs:", {k: (o0.get(k), n0.get(k)) for k in set(o0) | set(n0) if o0.get(k) != n0.get(k)})
# align body lines 2.. via SequenceMatcher
sm = difflib.SequenceMatcher(a=old[1:], b=new[1:], autojunk=False)
print("opcodes:")
for tag, i1, i2, j1, j2 in sm.get_opcodes():
    if tag != "equal":
        print(f"  {tag} old[{i1+2}:{i2+2}] new[{j1+2}:{j2+2}] len_old={i2-i1} len_new={j2-j1}")
        if tag == "insert":
            for k in range(j1, j2):
                print("    + new_line", k+2, new[1+k][:260])
        if tag == "delete":
            for k in range(i1, i2):
                print("    - old_line", k+2, old[1+k][:260])
        if tag == "replace":
            for k in range(max(i2-i1, j2-j1)):
                a = old[1+i1+k] if i1+k < i2 else "<none>"
                b = new[1+j1+k] if j1+k < j2 else "<none>"
                print(f"    ~ old_line {i1+k+2 if i1+k<i2 else '-'} new_line {j1+k+2 if j1+k<j2 else '-'}")
                print("      old:", a[:340])
                print("      new:", b[:340])
