import re, json, hashlib, os
root = r"D:\par14-pkg\uroot\uroot"
eb = open(os.path.join(root, "eboot.bin"), "rb").read()
print("eboot size", len(eb), "sha256", hashlib.sha256(eb).hexdigest())
# find printable strings containing path-ish tokens
strs = re.findall(rb"[\x20-\x7e]{6,}", eb)
pats = [b"C:/dgps4-", b"/app0/assets/shaders", b"OpenH264", b"OPENH264", b"decode hook", b"factory", b"Program Files", b"/c/", b"C:\\\\"]
for p in pats:
    print("== token", p)
    n=0
    start=0
    while True:
        i = eb.find(p, start)
        if i < 0: break
        a=max(0,i-90); b=min(len(eb), i+len(p)+120)
        ctx = eb[a:b]
        txt = ''.join(chr(c) if 32<=c<127 else '.' for c in ctx)
        print(f"  off=0x{i:x}: {txt}")
        start=i+1; n+=1
        if n>=6: print("  ..."); break
# any C:/ or C:\ strings
hosts = sorted(set(s for s in strs if (b"C:/" in s or b"C:\\" in s or b"/c/" in s or b"Program Files" in s or b"dgps4" in s)))
print("== host-path-like strings:", len(hosts))
for s in hosts[:40]: print("  ", s[:220])
# manifest details
mj = json.load(open(os.path.join(root, "assets/prepared_movies_manifest.json"), encoding="utf-8"))
print("== manifest summary:", json.dumps(mj.get("summary"), indent=1)[:1500])
print("policy:", mj.get("policy"), "output:", json.dumps(mj.get("output"))[:500])
vids = mj.get("videos") or []
print("videos:", len(vids), "first keys:", list(vids[0].keys()) if vids else None)
if vids:
    print(json.dumps(vids[0], indent=1)[:900])
    dims = sorted(set((v.get("width"), v.get("height")) for v in vids))
    print("dims:", dims)
    print("all have outputs?", sum(1 for v in vids if v.get("output") or v.get("out") or v.get("prepared")))
