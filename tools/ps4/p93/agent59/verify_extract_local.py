import hashlib
import json
import sys
from pathlib import Path

uroot = Path(sys.argv[1])
expected_path = Path(sys.argv[2])
out_path = Path(sys.argv[3]) if len(sys.argv) > 3 else None

expected = json.loads(expected_path.read_text(encoding="utf-8"))
files = {p.relative_to(uroot).as_posix(): p for p in uroot.rglob("*") if p.is_file()}


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(16 << 20), b""):
            h.update(c)
    return h.hexdigest()


actual = {}
for rel, p in files.items():
    actual[rel] = {"bytes": p.stat().st_size, "sha256": sha(p)}

mismatch = []
missing = []
extra = []
for rel, exp in expected.items():
    if rel not in actual:
        missing.append(rel)
        continue
    a = actual[rel]
    if a["sha256"] != exp["sha256"] or a["bytes"] != exp["bytes"]:
        mismatch.append({"path": rel, "expected": exp, "actual": a})
for rel in actual:
    if rel not in expected:
        extra.append(rel)

pins = {
    "analysis/gameplay/blueprint_probe.json": "f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9",
    "analysis/gameplay/extracted/event_scripts/title.json": "f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d",
    "analysis/video/video_inventory.json": "a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817",
}
pin_res = {rel: (actual.get(rel, {}).get("sha256") == h) for rel, h in pins.items()}
man_rels = [
    "analysis/video/prepared_movies_manifest.json",
    "movies/prepared_movies_manifest.json",
    "assets/prepared_movies_manifest.json",
]
man_sha = "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f"
man_res = {
    rel: {
        "ok": actual.get(rel, {}).get("sha256") == man_sha and actual.get(rel, {}).get("bytes") == 292017,
        "sha256": actual.get(rel, {}).get("sha256"),
        "bytes": actual.get(rel, {}).get("bytes"),
    }
    for rel in man_rels
}
shaders = {k: v for k, v in actual.items() if k.startswith("assets/shaders/")}
eb = actual.get("eboot.bin", {})
res = {
    "uroot": str(uroot),
    "file_count": len(actual),
    "total_bytes": sum(v["bytes"] for v in actual.values()),
    "expected_count": len(expected),
    "missing": missing,
    "mismatch": mismatch,
    "extra": extra,
    "boot_pins": pin_res,
    "manifests": man_res,
    "shader_count": len(shaders),
    "shaders": {k: v["sha256"] for k, v in sorted(shaders.items())},
    "eboot_bytes": eb.get("bytes"),
    "eboot_sha256": eb.get("sha256"),
    "movies_mp4": sum(1 for k in actual if k.startswith("movies/") and k.endswith(".mp4")),
    "assets_video_mp4": sum(1 for k in actual if k.startswith("assets/video/") and k.endswith(".mp4")),
}
app_files = {
    "eboot.bin",
    "sce_module/libc.prx",
    "sce_module/libSceFios2.prx",
    "sce_sys/keystone",
    "sce_sys/about/right.sprx",
}
unexpected_extra = sorted(set(extra) - app_files)
res["unexpected_extra"] = unexpected_extra
res["app_files_present"] = sorted(app_files & set(actual))
all_ok = (
    not missing
    and not mismatch
    and not unexpected_extra
    and app_files.issubset(set(actual))
    and all(pin_res.values())
    and all(v["ok"] for v in man_res.values())
    and len(shaders) == 7
)
res["all_ok"] = all_ok
print(json.dumps({k: v for k, v in res.items() if k != "shaders"}, indent=1))
if out_path:
    out_path.write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
sys.exit(0 if all_ok else 1)
