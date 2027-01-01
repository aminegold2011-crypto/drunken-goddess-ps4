import os, shutil
base = r"C:\dgps4-a42\work\p93-a42\boot_payload_a44"
root = r"C:\dgps4-a42\work\p93-a42"
cases = {
    "missing3": [
        "analysis/gameplay/blueprint_probe.json",
        "analysis/gameplay/extracted/event_scripts/title.json",
        "analysis/video/video_inventory.json",
    ],
    "missing_blueprint": ["analysis/gameplay/blueprint_probe.json"],
    "missing_title": ["analysis/gameplay/extracted/event_scripts/title.json"],
    "missing_video_inventory": ["analysis/video/video_inventory.json"],
}
for name, removed in cases.items():
    dst = os.path.join(root, "neg_payload_" + name)
    if os.path.isdir(dst):
        shutil.rmtree(dst)
    os.makedirs(dst)
    removed_set = set(removed)
    n = 0
    for r, ds, fs in os.walk(base):
        for fn in fs:
            src = os.path.join(r, fn)
            rel = os.path.relpath(src, base).replace(os.sep, "/")
            if rel in removed_set:
                continue
            out = os.path.join(dst, rel.replace("/", os.sep))
            os.makedirs(os.path.dirname(out), exist_ok=True)
            os.link(src, out)
            n += 1
    print(name, "files", n, "removed", sorted(removed_set))
