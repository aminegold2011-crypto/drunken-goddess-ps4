import hashlib, json, os, subprocess, sys, time

B = r"C:\dgps4-a20\work\succ\bundle_v2"
BASE = "https://github.com/aminegold2011-crypto/drunken-goddess-ps4/releases/download/bundle-uniform720-v2/"
m = json.load(open(os.path.join(B, "manifest.json"), encoding="utf-8"))
need = []
for p in m["packs"]:
    name = os.path.basename(p["path"])
    dst = os.path.join(B, name)
    exp = p["sha256"]
    ok = False
    if os.path.exists(dst) and os.path.getsize(dst) == p["bytes"]:
        h = hashlib.sha256()
        with open(dst, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 22), b""):
                h.update(chunk)
        ok = h.hexdigest() == exp
    if not ok:
        need.append((name, p["bytes"], exp))
print("missing packs:", [(n, b) for n, b, _ in need], flush=True)
for name, size, exp in need:
    dst = os.path.join(B, name)
    t0 = time.time()
    rc = subprocess.call(["curl.exe", "-L", "--fail", "--retry", "3", "-sS", "-o", dst + ".part", BASE + name])
    if rc != 0:
        print("download failed", name, rc, flush=True); sys.exit(1)
    h = hashlib.sha256()
    with open(dst + ".part", "rb") as f:
        for chunk in iter(lambda: f.read(1 << 22), b""):
            h.update(chunk)
    got = h.hexdigest()
    if got != exp or os.path.getsize(dst + ".part") != size:
        print("HASH/SIZE MISMATCH", name, got, exp, os.path.getsize(dst + ".part"), size, flush=True); sys.exit(2)
    os.replace(dst + ".part", dst)
    print("OK", name, size, got, "%.1fs" % (time.time() - t0), flush=True)
print("ALL_PACKS_OK", flush=True)
