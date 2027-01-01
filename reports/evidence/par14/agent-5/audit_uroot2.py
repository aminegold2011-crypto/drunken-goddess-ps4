import json, hashlib, os, sys, struct

root = r"D:\\par14-pkg\\uroot\\uroot"
report_path = r"C:\dgps4-a5\work\p93-candidate\reports\evidence\p93\release_metadata\package-report.json"
rep = json.load(open(report_path, encoding="utf-8"))
files = rep["staging"]["files"]
exp = {f["path"].replace("\\", "/"): f for f in files}
print("report staging files:", len(files), "unique paths:", len(exp))

def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()

actual = {}
for dp, dn, fn in os.walk(root):
    for n in fn:
        p = os.path.join(dp, n)
        rel = os.path.relpath(p, root).replace("\\", "/")
        actual[rel] = (os.path.getsize(p), sha256(p))
print("extracted files:", len(actual), "bytes:", sum(v[0] for v in actual.values()))

match, mismatch, notreport = [], [], []
for rel, (sz, h) in sorted(actual.items()):
    e = exp.get(rel)
    if not e:
        notreport.append(rel)
    elif e.get("sha256") == h and e.get("bytes") == sz:
        match.append(rel)
    else:
        mismatch.append((rel, sz, h, e.get("bytes"), e.get("sha256")))
missing = sorted(set(exp) - set(actual))
print("match:", len(match), "mismatch:", len(mismatch), "in_extract_not_report:", notreport, "in_report_not_extract:", missing)
if mismatch:
    for m in mismatch[:20]: print("MISMATCH", m)

boot = {
 "analysis/gameplay/blueprint_probe.json": "f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9",
 "analysis/gameplay/extracted/event_scripts/title.json": "f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d",
 "analysis/video/video_inventory.json": "a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817",
}
print("--- boot pins in PKG extract:")
for p, h in boot.items():
    sz, got = actual.get(p, (None, None))
    print(("PASS" if got == h else "FAIL"), p, sz, got)

m370 = "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f"
m1df = "1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab"
print("--- prepared manifest copies in PKG extract:")
for rel, (sz, h) in sorted(actual.items()):
    if rel.endswith("prepared_movies_manifest.json"):
        print(("PASS370" if h == m370 else "FAIL"), rel, sz, h)
print("any file exactly stale 1df0c144:", [r for r,(s,h) in actual.items() if h == m1df])
mj = json.load(open(os.path.join(root, "assets/prepared_movies_manifest.json"), encoding="utf-8"))
print("manifest keys:", list(mj.keys())[:12], "policy:", mj.get("policy"), "outputs:", len(mj.get("outputs", [])), "pack_digest:", mj.get("pack_digest"))
outs = mj.get("outputs", [])
print("manifest outputs width/height distinct:", sorted(set((o.get("width"), o.get("height")) for o in outs)))

print("--- shaders:")
sh = {r: h for r, (s, h) in actual.items() if r.startswith("assets/shaders/")}
for r in sorted(sh): print(" ", r, actual[r][0], sh[r])
print("shader count:", len(sh))

print("--- movies:")
mv = [r for r in actual if r.startswith("movies/") and r.endswith(".mp4")]
av = [r for r in actual if r.startswith("assets/video/") and r.endswith(".mp4")]
print("movies/*.mp4:", len(mv), "assets/video/*.mp4:", len(av))

print("--- eboot token scan:")
eb = open(os.path.join(root, "eboot.bin"), "rb").read()
print("eboot bytes:", len(eb), "sha256:", hashlib.sha256(eb).hexdigest())
for tok in [b"C:/Program Files/Git", b"/app0/assets/shaders", b"C:/dgps4-", b"C:/", b"WelsCreateDecoder", b"PS4 decode hook factory returned null", b"Wels", b"OPENH264", b"OpenH264"]:
    c = eb.count(tok)
    print(" ", tok, "count=", c)
print("magic:", eb[:4].hex())
print("--- non-UTF8/odd check done")
print("RESULT all_match:", len(mismatch) == 0 and not missing)

