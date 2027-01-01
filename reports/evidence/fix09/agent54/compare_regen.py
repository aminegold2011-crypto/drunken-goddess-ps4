import hashlib, json, pathlib
regen = pathlib.Path(r"C:\dgps4-a54\work\fix09_a54\regen_owner")
canon_dir = pathlib.Path(r"C:\dgps4-cache\analysis\video_prepared_720")
canon = json.loads(pathlib.Path(r"C:\dgps4-a54\work\wt_fix09_owner\analysis\video\prepared_movies_manifest.json").read_text(encoding="utf-8"))
new = json.loads((regen / "prepared_movies_manifest.json").read_text(encoding="utf-8"))
def h(p): return hashlib.sha256(p.read_bytes()).hexdigest()
diffs = []
for c in canon["videos"]:
    i = c["index"]
    rel = c["output_relpath"]
    p_c = canon_dir / rel
    p_n = regen / rel
    if not p_n.exists():
        diffs.append({"index": i, "missing": rel}); continue
    hc, hn = h(p_c), h(p_n)
    if hc != hn:
        cc = c["output"]; nn = new["videos"][i]["output"]
        diffs.append({"index": i, "filename": c["filename"], "canon_sha": hc, "new_sha": hn, "canon_bytes": p_c.stat().st_size, "new_bytes": p_n.stat().st_size, "canon_out": {k: cc.get(k) for k in ("bytes","width","height","fps","nb_frames","duration","audio","level","profile")}, "new_out": {k: nn.get(k) for k in ("bytes","width","height","fps","nb_frames","duration","audio","level","profile")}})
print("payload diffs:", len(diffs))
for d in diffs[:20]:
    print(json.dumps(d))
# top-level / entry manifest diffs ignoring wall_seconds/out_dir/tools
def clean(doc):
    d = json.loads(json.dumps(doc))
    d["summary"].pop("wall_seconds", None)
    d["output"]["out_dir"] = "<OUT>"
    d["tools"] = "<TOOLS>"
    d.pop("generated_utc", None)
    for v in d["videos"]:
        v["output"]["output_relpath"] = "<REL>"
        v["output"]["app0_path"] = "<APP0>"
    return d
cd_, nd_ = clean(canon), clean(new)
def walk(a, b, path=""):
    out = []
    if type(a) != type(b): out.append((path, a, b)); return out
    if isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            out += walk(a.get(k), b.get(k), f"{path}.{k}")
    elif isinstance(a, list):
        if len(a) != len(b): out.append((path + ".len", len(a), len(b)))
        for i, (x, y) in enumerate(zip(a, b)):
            out += walk(x, y, f"{path}[{i}]")
    elif a != b:
        out.append((path, a, b))
    return out
wd = walk(cd_, nd_)
print("manifest field diffs excluding wall_seconds/out_dir/tools/generated_utc/relpaths:", len(wd))
for p, a, b in wd[:60]:
    print(p, "|", str(a)[:90], "=>", str(b)[:90])
print("new summary:", json.dumps(new["summary"], sort_keys=True)[:800])
print("canon summary:", json.dumps(canon["summary"], sort_keys=True)[:800])
print("new out_dir:", new["output"]["out_dir"])
print("new generated_utc:", new.get("generated_utc"))
print("canon generated_utc:", canon.get("generated_utc"))
print("new tools:", json.dumps(new["tools"], sort_keys=True))
print("canon tools:", json.dumps(canon["tools"], sort_keys=True))
