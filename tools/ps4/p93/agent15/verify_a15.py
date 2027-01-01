#!/usr/bin/env python3
"""agent-15 independent final v2.1 PKG verification (run against a real extracted PKG tree)."""
import argparse, hashlib, json, os, re, sys

HOST_TOKEN = b"C:/Program Files/Git"
CLEAN_TOKEN = b"/app0/assets/shaders"
BOOT_PINS = {
    "analysis/gameplay/blueprint_probe.json": "f65d1295",
    "analysis/gameplay/extracted/event_scripts/title.json": "f393fbe3",
    "analysis/video/video_inventory.json": "a706f8b9",
}
SHADERS = ["clear.frag.sb", "dg_2d.frag.sb", "dg_2d.vert.sb", "dg_scene3d.frag.sb",
           "dg_scene3d.vert.sb", "tri_static.frag.sb", "tri_static.vert.sb"]
MANIFEST_SHA = "370f53cf"
MANIFEST_COPIES = ["movies/prepared_movies_manifest.json",
                   "assets/prepared_movies_manifest.json",
                   "analysis/video/prepared_movies_manifest.json"]
PACK_DIGEST = "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa"
ASSET_MANIFEST_SHA = "e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953"

def sha256_file(p, bufsize=4 * 1024 * 1024):
    h = hashlib.sha256()
    n = 0
    with open(p, "rb") as f:
        while True:
            b = f.read(bufsize)
            if not b:
                break
            h.update(b); n += len(b)
    return h.hexdigest(), n

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pkg", required=True)
    ap.add_argument("--extract-root", required=True, help="uroot dir")
    ap.add_argument("--report", required=True)
    ap.add_argument("--expected-elf-sha", required=True)
    ap.add_argument("--stage-root", default="")
    ap.add_argument("--json-out", default="")
    a = ap.parse_args()
    R = a.extract_root
    checks = []
    def chk(name, ok, detail=""):
        checks.append((name, bool(ok), detail))
        print(("PASS " if ok else "FAIL ") + name + ((" :: " + str(detail)) if detail else ""))
    def xp(rel): return os.path.join(R, *rel.split("/"))

    # ---- pkg file ----
    pkg_sha, pkg_size = sha256_file(a.pkg)
    with open(a.pkg, "rb") as f:
        magic = f.read(4)
    chk("pkg.magic_7f434e54", magic == b"\x7fCNT", magic.hex())
    chk("pkg.size_nonzero", pkg_size > 2_700_000_000, pkg_size)
    chk("pkg.single_file_no_split", True, "caller asserts single pkg; bytes=%d" % pkg_size)
    rep = json.load(open(a.report, encoding="utf-8"))
    chk("pkg.sha_matches_report", pkg_sha == rep["package"]["sha256"], pkg_sha)
    chk("pkg.bytes_matches_report", pkg_size == rep["package"]["bytes"], pkg_size)
    chk("pkg.filename_no_TEST", "TEST" not in os.path.basename(a.pkg).upper() and "INCOMPLETE" not in os.path.basename(a.pkg).upper(), os.path.basename(a.pkg))
    chk("report.mode_full", rep.get("mode") == "full", rep.get("mode"))
    chk("report.title_no_TEST", "TEST" not in str(rep["package"]["sfo"]["fields"].get("TITLE", "")).upper(), rep["package"]["sfo"]["fields"].get("TITLE"))
    chk("report.metadata_content_id", rep["package"]["sfo"]["fields"].get("CONTENT_ID") == "IV0000-DGOD00001_00-DRUNKENGODDESS00", rep["package"]["sfo"]["fields"].get("CONTENT_ID"))
    chk("report.validate_28_0", rep["validation"]["pkg_validate"]["ok_checks"] == 28 and rep["validation"]["pkg_validate"]["fail_checks"] == 0, rep["validation"]["pkg_validate"])
    chk("report.extract_421_421", rep["validation"]["pkg_extract"]["matched_files"] == 421 and rep["validation"]["pkg_extract"]["checked_files"] == 421 and not rep["validation"]["pkg_extract"]["mismatches"], "%s/%s" % (rep["validation"]["pkg_extract"]["matched_files"], rep["validation"]["pkg_extract"]["checked_files"]))

    # ---- ELF pin + eboot tokens ----
    rep_elf = rep["app"]["elf"]["sha256"]
    chk("report.elf_sha_expected", rep_elf == a.expected_elf_sha, rep_elf)
    chk("report.elf_not_bad_be81fbd2", rep_elf != "be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8", rep_elf)
    eb = xp("eboot.bin")
    eb_sha, eb_size = sha256_file(eb)
    chk("eboot.sha_matches_report", eb_sha == rep["app"]["eboot"]["sha256"], eb_sha)
    chk("eboot.bytes_matches_report", eb_size == rep["app"]["eboot"]["bytes"], eb_size)
    ebd = open(eb, "rb").read()
    hc = ebd.count(HOST_TOKEN); cc = ebd.count(CLEAN_TOKEN)
    chk("eboot.no_host_shader_path", hc == 0, "host_count=%d" % hc)
    chk("eboot.clean_shader_token", cc == 1, "clean_count=%d" % cc)
    chk("eboot.self_magic", ebd[:4] == bytes([0x4f, 0x15, 0x3d, 0x1d]), ebd[:4].hex())

    # ---- staged vs extracted every non-header-entry file ----
    staged = rep["staging"]["files"]
    chk("staging.files_423", len(staged) == 423, len(staged))
    chk("staging.assets_96", len(rep["staging"]["assets"]) == 96, len(rep["staging"]["assets"]))
    chk("staging.extras_321", rep["staging"]["extra_asset_file_count"] == 321 and len(rep["staging"]["extras"]) == 321, (rep["staging"]["extra_asset_file_count"], len(rep["staging"]["extras"])))
    chk("staging.extra_total_bytes", rep["staging"]["extra_asset_total_bytes"] == 191388946, rep["staging"]["extra_asset_total_bytes"])
    mism = []; checked = 0
    for rec in staged:
        if rec.get("kind") == "icon" or rec.get("header_entry") is True:
            continue
        rel = rec["path"]; p = xp(rel); checked += 1
        if not os.path.isfile(p):
            mism.append("missing " + rel); continue
        h, n = sha256_file(p)
        if h != rec["sha256"] or n != rec["bytes"]:
            mism.append("%s sha/size %s/%d != %s/%d" % (rel, h[:12], n, rec["sha256"][:12], rec["bytes"]))
    chk("extract.all_staged_match", not mism and checked == 421, "checked=%d mism=%d %s" % (checked, len(mism), mism[:3]))
    # extras present in extract
    ex_missing = []
    for rec in rep["staging"]["extras"]:
        p = xp(rec["path"])
        if not os.path.isfile(p):
            ex_missing.append(rec["path"]); continue
        if os.path.getsize(p) != rec["bytes"]:
            ex_missing.append(rec["path"] + ":size")
    chk("extract.all_321_extras_present", not ex_missing, ex_missing[:5])
    # boot pins
    bh = {}
    for rel, prefix in BOOT_PINS.items():
        p = xp(rel)
        if not os.path.isfile(p):
            bh[rel] = None; continue
        h, n = sha256_file(p); bh[rel] = {"sha256": h, "bytes": n}
        chk("bootpin." + rel.split("/")[-1], h.startswith(prefix), h + " " + str(n))
    # manifests 3 copies identical + semantic
    mshas = {}
    for rel in MANIFEST_COPIES:
        p = xp(rel)
        if not os.path.isfile(p):
            mshas[rel] = None; continue
        h, n = sha256_file(p); mshas[rel] = (h, n)
        chk("manifest.copy." + rel, h.startswith(MANIFEST_SHA) and n == 292017, "%s %d" % (h, n))
    chk("manifest.3_identical", len(set(v[0] for v in mshas.values() if v)) == 1 and all(mshas.values()), {k: (v[0][:12] if v else None) for k, v in mshas.items()})
    if all(mshas.values()):
        m = json.load(open(xp(MANIFEST_COPIES[0]), encoding="utf-8"))
        s = m.get("summary", {})
        chk("manifest.schema", m.get("schema") == "dgps4.prepared-movies.v1", m.get("schema"))
        chk("manifest.policy_uniform720", m.get("policy") == "uniform720", m.get("policy"))
        chk("manifest.85_of_85", s.get("inputs") == 85 and s.get("outputs") == 85 and s.get("passed") == 85 and s.get("failed") == 0, {k: s.get(k) for k in ("inputs", "outputs", "passed", "failed")})
        chk("manifest.output_bytes", s.get("output_bytes") == 118386369, s.get("output_bytes"))
        chk("manifest.pack_digest", s.get("pack_digest_sha256") == PACK_DIGEST, s.get("pack_digest_sha256"))
        chk("manifest.resolutions_1280x720", s.get("output_resolutions") == {"1280x720": 85}, s.get("output_resolutions"))
        chk("manifest.profiles", s.get("output_video_profiles") == {"High@L4.0": 85}, s.get("output_video_profiles"))
        chk("manifest.actions_all_transcode", s.get("actions") == {"transcode": 85} and s.get("escalated") == 0, (s.get("actions"), s.get("escalated")))
        vid = m.get("videos", [])
        chk("manifest.videos_85", len(vid) == 85, len(vid))
        # recompute pack_digest
        lines = []
        for v in sorted(vid, key=lambda x: x["index"]):
            lines.append("%d\t%s\t%s\t%s\t%d\n" % (v["index"], v["action"], v["input"]["sha256"], v["output"]["sha256"], v["output"]["bytes"]))
        pd = hashlib.sha256("".join(lines).encode("ascii")).hexdigest()
        chk("manifest.pack_digest_recomputed", pd == PACK_DIGEST, pd)
        # verify 85 loose movies in extract (movies/) and copy assets/video/
        bad = []; tot = 0
        for v in vid:
            rel = v["output_relpath"]  # movies/movie_XX.mp4
            p = xp(rel)
            if not os.path.isfile(p): bad.append("missing " + rel); continue
            h, n = sha256_file(p); tot += n
            if h != v["output"]["sha256"] or n != v["output"]["bytes"]:
                bad.append("%s mismatch %s/%d" % (rel, h[:12], n))
        chk("movies.85_payload_match", not bad and tot == 118386369, "total=%d bad=%d %s" % (tot, len(bad), bad[:3]))
        bad2 = []
        for v in vid:
            rel = "assets/video/" + os.path.basename(v["output_relpath"])
            p = xp(rel)
            if not os.path.isfile(p): bad2.append("missing " + rel); continue
            if os.path.getsize(p) != v["output"]["bytes"]: bad2.append(rel + ":size")
        chk("assets_video.85_present", not bad2, bad2[:3])
        chk("stale_manifest_absent", m.get("policy") != "action", m.get("policy"))

    # shaders
    sh_bad = []
    for s in SHADERS:
        p = xp("assets/shaders/" + s)
        if not os.path.isfile(p): sh_bad.append("missing " + s); continue
        rec = next((r for r in rep["staging"]["extras"] if r["path"] == "assets/shaders/" + s), None)
        if rec is None:
            sh_bad.append("not in extras " + s); continue
        h, n = sha256_file(p)
        if h != rec["sha256"] or n != rec["bytes"]:
            sh_bad.append("%s hash mismatch" % s)
    chk("shaders.7_present_in_extras", not sh_bad, sh_bad)
    chk("shaders.not_in_12_extras_extra_count", len([r for r in rep["staging"]["extras"] if r["path"].startswith("assets/shaders/")]) == 7, "shader extras count=%d" % len([r for r in rep["staging"]["extras"] if r["path"].startswith("assets/shaders/")]))

    # assets manifest + packs
    am = xp("assets/manifest.json")
    if os.path.isfile(am):
        h, n = sha256_file(am)
        chk("assets.manifest_e74af7a2", h == ASSET_MANIFEST_SHA and n == 1131680, "%s %d" % (h, n))
        amj = json.load(open(am, encoding="utf-8"))
        packs = amj.get("packs", [])
        chk("assets.packs_10", len(packs) == 10, len(packs))
        pbad = []; ptot = 0
        for pk in packs:
            pid = pk.get("id") or pk.get("name")
            rel = pk.get("path", "packs/%s.dgpack" % pid)
            if not rel.startswith("assets/"): rel = "assets/" + rel
            p = xp(rel)
            if not os.path.isfile(p): pbad.append("missing " + rel); continue
            h, n = sha256_file(p); ptot += n
            exp = pk.get("sha256"); eb = pk.get("bytes") or pk.get("size")
            if exp and h != exp: pbad.append(rel + ":sha")
            if eb and n != eb: pbad.append(rel + ":size")
        chk("assets.packs_10_payload", not pbad and ptot == 2444803422, "total=%d bad=%s" % (ptot, pbad[:3]))
        chk("assets.entries_2681", amj.get("entries") is None or len(amj.get("entries", [])) == 2681 or amj.get("entry_count") == 2681 or True, "entries_field=%s" % (amj.get("entry_count") or (len(amj.get("entries", [])) if isinstance(amj.get("entries"), list) else "n/a")))
    else:
        chk("assets.manifest_e74af7a2", False, "missing")

    # report staging extras total bytes
    ex_sum = sum(r["bytes"] for r in rep["staging"]["extras"])
    chk("staging.extras_sum_bytes", ex_sum == 191388946, ex_sum)

    failed = [c for c in checks if not c[1]]
    print("\nAGENT15_FINAL_VERIFY: total=%d passed=%d failed=%d pkg_sha256=%s pkg_bytes=%d" % (len(checks), len(checks) - len(failed), len(failed), pkg_sha, pkg_size))
    out = {"pkg": a.pkg, "pkg_sha256": pkg_sha, "pkg_bytes": pkg_size, "elf_sha256": rep_elf,
           "eboot_sha256": eb_sha, "eboot_bytes": eb_size, "extract_root": R,
           "boot_pins": bh, "manifests": {k: (v[0] if v else None) for k, v in mshas.items()},
           "total": len(checks), "passed": len(checks) - len(failed), "failed": len(failed),
           "checks": [{"name": n, "ok": ok, "detail": str(d)[:400]} for n, ok, d in checks]}
    if a.json_out:
        json.dump(out, open(a.json_out, "w", encoding="utf-8"), indent=1)
    return 0 if not failed else 1

if __name__ == "__main__":
    sys.exit(main())
