#!/usr/bin/env python3
"""Agent-10 par01 P01-A: independent verification of the canonical /app0 uroot
inventory (D:\\p01a_a10\\uroot, scp'd from agent-37's extraction of canonical
PKG c1d9a22a...) against its own manifests and against the original-game
requirements derived directly from C:\\dgps4-cache\\original.

Writes a JSON evidence record. Stdlib only.
"""
import hashlib
import json
import os
import sys

UROOT = r"D:\p01a_a10\uroot"
OUT = sys.argv[1] if len(sys.argv) > 1 else r"D:\p01a_a10\work\check_canonical.json"


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def walk_files(base):
    out = []
    for r, _, fs in os.walk(base):
        for f in fs:
            p = os.path.join(r, f)
            out.append(os.path.relpath(p, base).replace("\\", "/"))
    return sorted(out)


def main():
    ev = {"uroot": UROOT}
    allf = walk_files(UROOT)
    ev["file_count"] = len(allf)
    ev["total_bytes"] = sum(os.path.getsize(os.path.join(UROOT, p)) for p in allf)
    ev["top_level"] = sorted(os.listdir(UROOT))

    # --- assets/manifest.json self-consistency ---
    man_path = os.path.join(UROOT, "assets", "manifest.json")
    man = json.load(open(man_path, encoding="utf-8"))
    ev["assets_manifest"] = {
        "sha256": sha256(man_path),
        "schema": man.get("schema"),
        "build_id": man.get("build_id"),
        "asset_root": man.get("asset_root"),
        "packs": [],
        "entry_count": len(man.get("entries", [])),
    }
    packs_ok = True
    for p in man.get("packs", []):
        fp = os.path.join(UROOT, "assets", p["path"].replace("/", os.sep))
        exists = os.path.exists(fp)
        actual_size = os.path.getsize(fp) if exists else -1
        actual_sha = sha256(fp) if exists else None
        ok = exists and actual_size == p.get("bytes") and actual_sha == p.get("sha256")
        packs_ok = packs_ok and ok
        ev["assets_manifest"]["packs"].append({
            "id": p.get("id"), "path": p.get("path"), "bytes": p.get("bytes"),
            "sha256": p.get("sha256"), "actual_sha256": actual_sha,
            "actual_bytes": actual_size, "match": ok,
        })
    ev["assets_manifest"]["packs_all_match"] = packs_ok
    # entries: bounds vs pack bytes, count per pack, duplicates, sha fields
    pack_sizes = {p["id"]: p["bytes"] for p in man.get("packs", [])}
    per_pack = {}
    oob = []
    has_entry_sha = 0
    entry_sha_alg = set()
    for i, e in enumerate(man.get("entries", [])):
        pid = e.get("pack")
        per_pack[pid] = per_pack.get(pid, 0) + 1
        if e.get("storage") == "pack":
            end = e.get("offset", 0) + e.get("size", 0)
            if pid not in pack_sizes or end > pack_sizes[pid]:
                oob.append({"path": e.get("path"), "pack": pid, "end": end, "pack_size": pack_sizes.get(pid)})
        for k in ("sha256", "raw_sha256"):
            if e.get(k):
                has_entry_sha += 1
                entry_sha_alg.add(k)
    ev["assets_manifest"]["entries_per_pack"] = per_pack
    ev["assets_manifest"]["entries_out_of_bounds"] = oob[:10]
    ev["assets_manifest"]["entry_sha_fields_present"] = sorted(entry_sha_alg)
    # spot check entry records for boot-required data configs
    spot = {}
    for e in man.get("entries", []):
        if e.get("path") in ("data/config/boot_config", "data/config/index",
                             "data/audio/audio_cue_manifest", "data/ui/font_manifest"):
            spot[e["path"]] = {k: e.get(k) for k in ("path", "pack", "offset", "size", "raw_size", "format", "storage", "sha256", "raw_sha256")}
    ev["assets_manifest"]["spot_entries"] = spot

    # --- movies manifest vs actual files (both copies) ---
    mm_path = os.path.join(UROOT, "movies", "prepared_movies_manifest.json")
    mm = json.load(open(mm_path, encoding="utf-8"))
    videos = mm.get("videos", [])
    ev["movies"] = {
        "manifest_sha256": sha256(mm_path),
        "policy": mm.get("policy"),
        "summary": mm.get("summary"),
        "count": len(videos),
        "mismatches": [], "missing": [],
        "logo_entries": [],
    }
    for v in videos:
        fn = os.path.basename(v.get("output_relpath", v.get("filename", "")))
        # manifest output_relpath is movies/movie_NN.mp4 relative /app0
        rel = v.get("output_relpath", "")
        rel = rel[len("/app0/"):] if rel.startswith("/app0/") else rel
        fp = os.path.join(UROOT, rel.replace("/", os.sep)) if rel else os.path.join(UROOT, "movies", fn)
        if not os.path.exists(fp):
            ev["movies"]["missing"].append({"index": v.get("index"), "rel": rel})
            continue
        sz = os.path.getsize(fp)
        sha = sha256(fp)
        out = v.get("output", {})
        if sz != out.get("bytes") or sha != out.get("sha256"):
            ev["movies"]["mismatches"].append({
                "index": v.get("index"), "rel": rel, "actual_bytes": sz,
                "manifest_bytes": out.get("bytes"), "actual_sha": sha,
                "manifest_sha": out.get("sha256")})
        name = v.get("filename", "")
        if any(k in name for k in ("T_PRERENDER_OP", "T_FAM_STANDBY_A_TYPEC_07")):
            ev["movies"]["logo_entries"].append({
                "index": v.get("index"), "filename": name, "category": v.get("category"),
                "source_relpath": v.get("source_relpath"), "output_relpath": v.get("output_relpath"),
                "action": v.get("action"),
                "input": {k: v.get("input", {}).get(k) for k in ("bytes", "sha256", "width", "height", "video_codec", "profile", "level", "fps", "nb_frames", "duration", "has_audio")},
                "output": {k: out.get(k) for k in ("bytes", "sha256", "width", "height", "video_codec", "profile", "level", "fps", "nb_frames", "duration", "has_audio")},
            })

    # duplicates: assets/video vs movies, assets/prepared_movies_manifest vs movies/
    dup = {"assets_video_vs_movies": {}, "manifests_equal": None, "assets_shaders": []}
    av = os.path.join(UROOT, "assets", "video")
    if os.path.isdir(av):
        av_files = sorted(os.listdir(av))
        dup["assets_video_count"] = len(av_files)
        dup["assets_video_names_sample"] = av_files[:4]
        # check same-named file in movies
        same = 0
        diff = []
        for f in av_files:
            mf = os.path.join(UROOT, "movies", f)
            if os.path.exists(mf):
                if os.path.getsize(mf) == os.path.getsize(os.path.join(av, f)) and sha256(mf) == sha256(os.path.join(av, f)):
                    same += 1
                else:
                    diff.append(f)
            else:
                diff.append("missing-in-movies:" + f)
        dup["assets_video_vs_movies"] = {"identical": same, "diff_or_missing": diff[:10]}
    m2 = os.path.join(UROOT, "assets", "prepared_movies_manifest.json")
    if os.path.exists(m2):
        dup["manifests_equal"] = sha256(m2) == sha256(mm_path)
    sh = os.path.join(UROOT, "assets", "shaders")
    if os.path.isdir(sh):
        for f in sorted(os.listdir(sh)):
            fp = os.path.join(sh, f)
            if os.path.isfile(fp):
                dup["assets_shaders"].append({"name": f, "bytes": os.path.getsize(fp), "sha256": sha256(fp)})
    ev["duplicates"] = dup

    # --- boot-required pins / files existence ---
    required = [
        "eboot.bin",
        "data/config/boot_config.json",
        "analysis/gameplay/blueprint_probe.json",
        "analysis/gameplay/extracted/event_scripts/title.json",
        "analysis/video/video_inventory.json",
        "analysis/fonts/font_atlas_manifest.json",
        "analysis/fonts/atlas",
        "data/ui/font_manifest.json",
        "analysis/ui/runtime/ui_texture_index.json",
        "analysis/ui/runtime/p18_flow_bindings.json",
        "analysis/ui/layouts",
        "analysis/gameplay/story_bundle.json",
        "data/audio/audio_cue_manifest.json",
        "data/config/index.json",
        "data/config/input_map.json",
        "movies/prepared_movies_manifest.json",
        "assets/manifest.json",
        "assets/shaders",
        "sce_sys/param.sfo",
        "sce_module/libSceFios2.prx",
    ]
    req_out = {}
    for r in required:
        fp = os.path.join(UROOT, r.replace("/", os.sep))
        if os.path.isdir(fp):
            req_out[r] = {"kind": "dir", "files": len(walk_files(fp))}
        elif os.path.exists(fp):
            req_out[r] = {"kind": "file", "bytes": os.path.getsize(fp), "sha256": sha256(fp)}
        else:
            req_out[r] = {"kind": "MISSING"}
    ev["required_inputs"] = req_out

    # gentle source-referenced literal check
    src_root = r"D:\p01a_a10\cand\src"
    literals = set()
    for r, _, fs in os.walk(src_root):
        for f in fs:
            if f.endswith((".cpp", ".h", ".hpp", ".c")):
                t = open(os.path.join(r, f), encoding="utf-8", errors="replace").read()
                for token in t.replace('"', " ").replace("\\n", " ").split():
                    for prefix in ("analysis/", "data/", "assets/", "movies/"):
                        if token.startswith(prefix) and len(token) > len(prefix) + 2 and " " not in token:
                            literals.add(token.strip(");,"))
    lit_out = {}
    for lit in sorted(literals):
        fp = os.path.join(UROOT, lit.replace("/", os.sep))
        lit_out[lit] = "dir" if os.path.isdir(fp) else ("file" if os.path.exists(fp) else "MISSING")
    ev["source_literals_in_uroot"] = lit_out

    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(ev, f, indent=1)
    # summary
    print("uroot files:", ev["file_count"], "bytes:", ev["total_bytes"])
    print("assets manifest sha256:", ev["assets_manifest"]["sha256"], "entries:", ev["assets_manifest"]["entry_count"],
          "packs:", len(ev["assets_manifest"]["packs"]), "all_match:", ev["assets_manifest"]["packs_all_match"])
    print("entries per pack:", ev["assets_manifest"]["entries_per_pack"])
    print("entries out of bounds:", len(ev["assets_manifest"]["entries_out_of_bounds"]))
    print("movies:", ev["movies"]["count"], "missing:", len(ev["movies"]["missing"]), "mismatches:", len(ev["movies"]["mismatches"]))
    for le in ev["movies"]["logo_entries"]:
        print("  logo:", le["index"], le["filename"], le["action"], "in", le["input"]["width"], "x", le["input"]["height"],
              le["input"]["bytes"], "-> out", le["output"]["width"], "x", le["output"]["height"], le["output"]["bytes"])
    print("duplicates:", json.dumps(ev["duplicates"], indent=1)[:1200])
    miss = [k for k, v in ev["required_inputs"].items() if v["kind"] == "MISSING"]
    print("required inputs missing:", miss)
    print("source literals missing in uroot:", [k for k, v in ev["source_literals_in_uroot"].items() if v == "MISSING"])
    print("source literals total:", len(ev["source_literals_in_uroot"]))


if __name__ == "__main__":
    main()
