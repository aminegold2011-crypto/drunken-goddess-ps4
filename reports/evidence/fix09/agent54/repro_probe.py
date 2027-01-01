import copy, hashlib, json, pathlib, sys
sys.path.insert(0, "tools/ps4")
import prepare_movies as pm, build_movie_pack as bmp
mp = pathlib.Path("analysis/video/prepared_movies_manifest.json")
raw = mp.read_bytes()
canon = json.loads(raw.decode("utf-8"))
print("top keys canonical:", list(canon.keys()))
print("output keys:", list(canon["output"].keys()))
print("summary keys:", list(canon["summary"].keys()))
print("tools keys:", list(canon["tools"].keys()))
print("recipe keys:", list(canon["recipe"].keys()))
print("video0 keys:", list(canon["videos"][0].keys()))
print("input keys:", list(canon["videos"][0]["input"].keys()))
print("output0 keys:", list(canon["videos"][0]["output"].keys()))
print("verify0 keys:", list(canon["videos"][0]["verify"].keys()))
# Try to reconstruct from canonical records with monkeypatched tools/sha
src_path = pathlib.Path("analysis/video/extracted_manifest.json")
src_sha = bmp.sha256_file(src_path)
print("src sha", src_sha, src_sha == canon["source_manifest"]["sha256"])
src_manifest = json.loads(src_path.read_text(encoding="utf-8"))
orig_tv, orig_sha = pm.tool_version, pm.sha256_file
pm.tool_version = lambda p: canon["tools"]["ffmpeg"] if "ffmpeg" in str(p) else canon["tools"]["ffprobe"]
pm.sha256_file = lambda p, *a, **k: canon["tools"]["ffmpeg_sha256"] if "ffmpeg" in str(p) else canon["tools"]["ffprobe_sha256"]
try:
    doc = pm.build_manifest(src_path, src_sha, src_manifest, "uniform720", pathlib.Path(canon["output"]["out_dir"]), "ffmpeg", "ffprobe", 1, copy.deepcopy(canon["videos"]), canon["summary"]["wall_seconds"], canon["generated_utc"])
finally:
    pm.tool_version, pm.sha256_file = orig_tv, orig_sha
out_bytes = pm.serialize_manifest_bytes(doc)
print("reconstructed bytes", len(out_bytes), hashlib.sha256(out_bytes).hexdigest(), "equals canonical:", out_bytes == raw)
if out_bytes != raw:
    a = json.loads(out_bytes); b = canon
    print("top keys equal order?", list(a.keys()) == list(b.keys()))
    for k in a:
        if a[k] != b.get(k):
            print("DIFF key", k)
            if k != "videos":
                print("  got ", json.dumps(a[k])[:500])
                print("  want", json.dumps(b[k])[:500])
            else:
                for i,(x,y) in enumerate(zip(a[k], b[k])):
                    if x != y:
                        print("  video diff", i, set(x)^set(y), {kk:(x.get(kk),y.get(kk)) for kk in set(x)|set(y) if x.get(kk)!=y.get(kk)})
                        break
    # find first byte diff
    for i,(x,y) in enumerate(zip(out_bytes, raw)):
        if x != y:
            print("first byte diff at", i, repr(out_bytes[max(0,i-80):i+80]), repr(raw[max(0,i-80):i+80])); break
# Fragment reconstruction
frag = json.loads(pathlib.Path("analysis/video/video_fragment.json").read_text(encoding="utf-8"))
doc2 = bmp.build_fragment_doc(canon, pathlib.Path(canon["output"]["out_dir"]), frag["generated_utc"])
print("fragment equal parsed:", doc2 == frag)
print("validate_fragment_doc errors:", bmp.validate_fragment_doc(frag, canon, None, check_payloads=False))
fbytes = json.dumps(doc2, indent=2, ensure_ascii=True).encode() + b"\n"
print("fragment bytes equal (LF):", fbytes == pathlib.Path("analysis/video/video_fragment.json").read_bytes(), len(fbytes))
# wall/out_dir sensitivity
recs = copy.deepcopy(canon["videos"])
def mk(wall, outdir, gen=canon["generated_utc"]):
    pm.tool_version = lambda p: canon["tools"]["ffmpeg"] if "ffmpeg" in str(p) else canon["tools"]["ffprobe"]
    pm.sha256_file = lambda p, *a, **k: canon["tools"]["ffmpeg_sha256"] if "ffmpeg" in str(p) else canon["tools"]["ffprobe_sha256"]
    try:
        d = pm.build_manifest(src_path, src_sha, src_manifest, "uniform720", pathlib.Path(outdir), "ffmpeg", "ffprobe", 1, copy.deepcopy(recs), wall, gen)
        return hashlib.sha256(pm.serialize_manifest_bytes(d)).hexdigest()
    finally:
        pm.tool_version, pm.sha256_file = orig_tv, orig_sha
print("hash wall 14.341 720:", mk(14.341, canon["output"]["out_dir"]))
print("hash wall 15.000 720:", mk(15.0, canon["output"]["out_dir"]))
print("hash wall 14.341 video_prepared:", mk(14.341, "C:/dgps4-cache/analysis/video_prepared"))
print("default outdir module:", pm.DEFAULT_OUT_DIR.as_posix())
