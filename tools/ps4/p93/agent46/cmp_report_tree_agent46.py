import hashlib, json, os, sys
report_path, uroot, pkg = sys.argv[1], sys.argv[2], sys.argv[3]

def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(8 << 20), b""):
            h.update(c)
    return h.hexdigest()

rep = json.load(open(report_path, encoding="utf-8"))
pk = rep.get("package") or {}
out = {"report_status": rep.get("status"), "schema": rep.get("schema")}
out["report_pkg"] = {k: pk.get(k) for k in ("name", "bytes", "sha256", "magic")}
out["actual_pkg_bytes"] = os.path.getsize(pkg)
out["actual_pkg_sha256"] = sha(pkg)
out["report_pkg_matches_actual"] = (pk.get("bytes") == out["actual_pkg_bytes"] and
                                    str(pk.get("sha256", "")).lower() == out["actual_pkg_sha256"])
out["validation"] = rep.get("validation")
app = rep.get("app") or {}
out["app"] = {"elf": app.get("elf"), "eboot": app.get("eboot"), "fself": app.get("fself")}
files = (rep.get("staging") or {}).get("files") or []
extras = (rep.get("staging") or {}).get("extras") or []
assets = (rep.get("staging") or {}).get("assets") or []
out["counts"] = {"files": len(files), "extras": len(extras), "assets": len(assets)}
# icon0.png and param.sfo are generated outer-PFS entries: PkgTool pkg_extract
# writes them under the package extract dir (not under the inner-PFS uroot).
OUTER_GENERATED = {"sce_sys/icon0.png", "sce_sys/param.sfo"}
outer_meta = []
inner_files = []
for e in files:
    if e.get("path") in OUTER_GENERATED:
        outer_meta.append({"path": e.get("path"), "bytes": e.get("bytes"),
                           "sha256": e.get("sha256"), "kind": e.get("kind")})
    else:
        inner_files.append(e)
out["outer_generated_entries"] = outer_meta
out["counts"]["inner_pfs_files"] = len(inner_files)
ok = bad = missing = 0
mism = []
missing_list = []
for e in inner_files:
    p = e.get("path")
    fp = os.path.join(uroot, p.replace("/", os.sep))
    if not os.path.isfile(fp):
        missing += 1
        if len(missing_list) < 10:
            missing_list.append(p)
        continue
    sz = os.path.getsize(fp)
    dg = sha(fp)
    if sz == e.get("bytes") and dg == str(e.get("sha256", "")).lower():
        ok += 1
    else:
        bad += 1
        if len(mism) < 10:
            mism.append({"path": p, "want": [e.get("bytes"), e.get("sha256")], "got": [sz, dg]})
out["files_match"] = ok
out["files_mismatch"] = bad
out["files_missing"] = missing
out["mismatch_sample"] = mism
out["missing_sample"] = missing_list
# extras/assets path listings check
for nm, lst in (("extras", extras), ("assets", assets)):
    present = sum(1 for e in lst if os.path.isfile(os.path.join(uroot, e["path"].replace("/", os.sep))))
    out["%s_present" % nm] = present
out["PASS"] = (out["report_pkg_matches_actual"] and ok == len(inner_files) and bad == 0 and missing == 0)
print(json.dumps(out, indent=1))
