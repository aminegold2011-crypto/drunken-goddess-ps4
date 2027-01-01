import hashlib, json, os, glob
root = r"C:\dgps4-a30\work\p93_agent16_verify\work_p95\extract\uroot"
def sha(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for c in iter(lambda:f.read(1<<20),b''): h.update(c)
    return h.hexdigest()
out={"root":root,"movies":{},"files":{}}
for p in sorted(glob.glob(os.path.join(root,"movies","*.mp4"))):
    out["movies"][os.path.basename(p)]={"sha256":sha(p),"bytes":os.path.getsize(p)}
interesting=["blueprint_probe.json","title.json","video_inventory.json","eboot.bin"]
for d,_,fs in os.walk(root):
    for f in fs:
        rel=os.path.relpath(os.path.join(d,f),root).replace(os.sep,'/')
        if f=="prepared_movies_manifest.json" or f in interesting or ("shader" in f.lower()) or f=="shader_manifest.json":
            p=os.path.join(d,f)
            out["files"][rel]={"sha256":sha(p),"bytes":os.path.getsize(p)}
print(json.dumps(out,indent=1))
