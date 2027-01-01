import os, shutil, json
rdir = r"C:\dgps4-a30\work\p93_a42_verify"
uroot = os.path.join(rdir, "extract", "uroot")
shadow = os.path.join(rdir, "neg_shadow", "uroot")
if os.path.isdir(os.path.join(rdir, "neg_shadow")):
    shutil.rmtree(os.path.join(rdir, "neg_shadow"))
os.makedirs(shadow)

tamper_replace = {
    "assets/shaders/clear.frag.sb",
    "analysis/gameplay/extracted/event_scripts/title.json",
    "movies/prepared_movies_manifest.json",
    "analysis/fonts/atlas/font_atlas_000.r8",
    "movies/movie_05.mp4",
}
tamper_remove = {"assets/packs/core.dgpack"}

nlink = 0
nrep = 0
nrm = 0
for root, dirs, files in os.walk(uroot):
    for fn in files:
        src = os.path.join(root, fn)
        rel = os.path.relpath(src, uroot).replace(os.sep, "/")
        dst = os.path.join(shadow, rel.replace("/", os.sep))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if rel in tamper_remove:
            nrm += 1
            continue
        if rel in tamper_replace:
            if rel.endswith(".r8"):
                # keep same size (1 MiB) but zero content -> hash mismatch
                open(dst, "wb").write(bytes(1048576))
            elif rel == "movies/movie_05.mp4":
                data = bytearray(open(src, "rb").read())
                data[-1] ^= 0xFF
                open(dst, "wb").write(data)
            else:
                data = bytearray(open(src, "rb").read())
                data[-1] ^= 0xFF
                open(dst, "wb").write(data)
            nrep += 1
        else:
            os.link(src, dst)
            nlink += 1
print("shadow files linked", nlink, "replaced", nrep, "removed", nrm)

# tampered work dir logs
nw = os.path.join(rdir, "neg_workdir")
os.makedirs(nw, exist_ok=True)
for nm in ("pkg_validate.agent42.log", "pkg_listentries.agent42.log", "pkg_extract.agent42.log", "fresh_tool_runs.json"):
    shutil.copyfile(os.path.join(rdir, nm), os.path.join(nw, nm))
# append synthetic FAIL to validate log
p = os.path.join(nw, "pkg_validate.agent42.log")
txt = open(p, encoding="ascii").read()
txt = txt + "[FAIL]  (Hash) SYNTHETIC NEGATIVE CONTROL\n"
open(p, "w", encoding="ascii", newline="\n").write(txt)
# drop ICON0_PNG line from listentries log
p2 = os.path.join(nw, "pkg_listentries.agent42.log")
lines = open(p2, encoding="ascii").read().splitlines()
lines = [l for l in lines if "ICON0_PNG" not in l]
open(p2, "w", encoding="ascii", newline="\n").write("\n".join(lines) + "\n")
# tampered fresh_tool_runs exit code
fr = json.load(open(os.path.join(nw, "fresh_tool_runs.json")))
fr["extract_exit"] = 1
json.dump(fr, open(os.path.join(nw, "fresh_tool_runs.json"), "w"))
print("neg workdir ready")
