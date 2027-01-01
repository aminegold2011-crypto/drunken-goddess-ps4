import os, sys, shutil, json
src = sys.argv[1]
dst = sys.argv[2]
mode = sys.argv[3] if len(sys.argv) > 3 else "no3boot"
drop_sets = {
    "no3boot": {
        "analysis/gameplay/blueprint_probe.json",
        "analysis/gameplay/extracted/event_scripts/title.json",
        "analysis/video/video_inventory.json",
    },
    "only_blueprint": {
        "analysis/gameplay/extracted/event_scripts/title.json",
        "analysis/video/video_inventory.json",
    },
    "only_video_inv": {
        "analysis/video/video_inventory.json",
    },
}
drop = drop_sets[mode]
if os.path.exists(dst):
    shutil.rmtree(dst)
os.makedirs(dst)
n = 0
for root, dirs, files in os.walk(src):
    rel_root = os.path.relpath(root, src)
    if rel_root == ".":
        rel_root = ""
    for f in files:
        rel = (rel_root.replace("\\", "/") + "/" + f).lstrip("/")
        if rel in drop:
            continue
        s = os.path.join(root, f)
        d = os.path.join(dst, rel_root, f)
        os.makedirs(os.path.dirname(d), exist_ok=True)
        try:
            os.link(s, d)
        except OSError:
            shutil.copyfile(s, d)
        n += 1
print("linked", n, "files to", dst, "dropped", sorted(drop))
