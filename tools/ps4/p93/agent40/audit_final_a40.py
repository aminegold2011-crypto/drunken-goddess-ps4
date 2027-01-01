#!/usr/bin/env python3
"""agent-40 independent audit of the final single-file PS4 PKG v2.1 candidate.

Runs against a freshly downloaded PKG (hash re-checked here) and a fresh
PkgTool extract produced by agent-40 on agent-40. Independent of peers' audit
scripts: hashes every extracted file, verifies canonical pins, payload parity
against local canonical sources (313-row extras TSV + bundle_v2 manifest),
uniform720 manifest semantics/pack digest, 85 movie payloads (movies/ +
assets/video/), 7 GNM shaders (re-validated + manifest regenerated), 3 boot
pins, embedded eboot tokens and ELF header.
"""
import hashlib
import json
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

# Defaults are agent-40's local layout under C:\dgps4-a40\work\p93.
# Override with env A40_P93_ROOT and/or CLI flags; the release metadata dir
# (RELEASE) must contain build-info.txt, package-report.json, reproduce.sh,
# SHA256SUMS.txt, drunken_goddess.elf, drunken_goddess.eboot.bin copied from
# the build out dir. ROOT must contain the local canonical sources used for
# payload parity: runtime_inputs/, tree/, bundle_v2/video/, bundle_meta/manifest.json,
# final_inputs/extra_files_313.agent12.tsv, validate_sb_main.py (origin/main
# scripts/ps4/opengnm/validate_sb.py).
ROOT = Path(os.environ.get("A40_P93_ROOT", r"C:\dgps4-a40\work\p93"))
PKG = Path(os.environ.get("A40_PKG", str(ROOT / r"dl_final_a25\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg")))
EXPECT_PKG_SHA = "c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755"
EXPECT_PKG_BYTES = 2784952320
UROOT = Path(os.environ.get("A40_UROOT", str(ROOT / r"a40_extract\extract\uroot")))
RELEASE = Path(os.environ.get("A40_RELEASE", str(ROOT / r"release44")))
TSV = Path(os.environ.get("A40_TSV", str(ROOT / r"final_inputs\extra_files_313.agent12.tsv")))
OUT = Path(os.environ.get("A40_OUT", str(ROOT / r"audit_final_a40.json")))

BOOT_PINS = {
    "analysis/gameplay/blueprint_probe.json": ("f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9", 119926),
    "analysis/gameplay/extracted/event_scripts/title.json": ("f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d", 8457),
    "analysis/video/video_inventory.json": ("a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817", 491557),
}
MANIFEST_SHA = "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f"
MANIFEST_BYTES = 292017
MANIFEST_COPIES = (
    "movies/prepared_movies_manifest.json",
    "assets/prepared_movies_manifest.json",
    "analysis/video/prepared_movies_manifest.json",
)
PACK_DIGEST = "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa"
SHADER_PINS = {
    "assets/shaders/clear.frag.sb": ("be391a2b3606e4bc9d4142727384b420062429ca7346000ea4d17cfdaf1c2630", 240),
    "assets/shaders/dg_2d.frag.sb": ("411de9fafa40b7ab4b07e1575cb021db0677ad91e871522bd7fef83167030192", 340),
    "assets/shaders/dg_2d.vert.sb": ("7a93aa8f021362e376cd1f69c23a68f162e2526c58df1ce1d2b25f7dd459540d", 228),
    "assets/shaders/dg_scene3d.frag.sb": ("3bde95459652b1471b6728f2da925dfcb42bb1a06cc32a3281b7a50b0a3e12fb", 384),
    "assets/shaders/dg_scene3d.vert.sb": ("7842340086b0fd04ed37654515e40b6696b5ed60f60e5280306f9ccf47abc9e3", 308),
    "assets/shaders/tri_static.frag.sb": ("a85b5ac8f4fd4089d3a8943e11f22c597705de02da05ea24567d046bdb93200f", 248),
    "assets/shaders/tri_static.vert.sb": ("dbc2c7f4d19c29a23c5361049cd7dac299ed6c40f36dfc0e153ced7a9e13183c", 304),
}
SHADER_MANIFEST_SHA = "8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2"
EBOOT_SHA = "38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70"
EBOOT_BYTES = 6904240
ELF_SHA = "a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7"
ELF_BYTES = 8561560
META_PINS = {
    "build-info.txt": "2f973fc08064ad81e73277c2a3b7f681da523a23ce2077e4524194f5923181dc",
    "package-report.json": "acecfb6f088d771f5ef8d450c4e1787115f9dc003564967214cf70bce8cf8d51",
    "reproduce.sh": "7f539d3abfed7ecc0e49f8297d17907ff3d958964d04ba1f30d02d4c4b1ec30c",
    "SHA256SUMS.txt": "769eb36cdfbba95a3f2b825a502f6e9fececa3098af33e4fbda3738407109023",
    "drunken_goddess.elf": ELF_SHA,
    "drunken_goddess.eboot.bin": EBOOT_SHA,
}
BUNDLE_MANIFEST_SHA = "e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953"
REMAP = [
    ("C:/dgps4-a30/work/p93/runtime_inputs/", str(ROOT / "runtime_inputs") + "/"),
    ("C:/dgps4-a30/work/p93/bundle_v2/", str(ROOT / "bundle_v2") + "/"),
    ("C:/dgps4-a30/work/p93/final_inputs/", str(ROOT / "final_inputs") + "/"),
    ("C:/dgps4-a30/work/p93_a48/tree/", str(ROOT / "tree") + "/"),
]


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(4 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    ev = {"schema": "dgps4.p93.agent40.independent_final_audit.v1", "checks": []}
    checks = ev["checks"]

    def add(name, ok, detail=""):
        checks.append({"name": name, "ok": bool(ok), "detail": str(detail)[:700]})

    # ---- 1. PKG identity ----
    pkg_bytes = PKG.stat().st_size if PKG.is_file() else 0
    pkg_sha = sha256(PKG) if PKG.is_file() else ""
    magic = ""
    if PKG.is_file():
        with PKG.open("rb") as f:
            magic = f.read(4).hex()
    ev["pkg"] = {"path": str(PKG), "bytes": pkg_bytes, "sha256": pkg_sha, "magic": magic}
    add("pkg.bytes", pkg_bytes == EXPECT_PKG_BYTES, f"{pkg_bytes}")
    add("pkg.sha256", pkg_sha == EXPECT_PKG_SHA, pkg_sha)
    add("pkg.magic_7f434e54", magic == "7f434e54", magic)

    # ---- 2. full extracted tree hash pass ----
    files = {}
    for p in sorted(UROOT.rglob("*")):
        if p.is_file():
            rel = p.relative_to(UROOT).as_posix()
            files[rel] = {"bytes": p.stat().st_size, "sha256": sha256(p)}
    top = Counter()
    top_bytes = Counter()
    for rel, info in files.items():
        k = rel.split("/")[0]
        top[k] += 1
        top_bytes[k] += info["bytes"]
    ev["uroot"] = {
        "path": str(UROOT),
        "file_count": len(files),
        "total_bytes": sum(v["bytes"] for v in files.values()),
        "top_counts": dict(top),
        "top_bytes": dict(top_bytes),
        "files": files,
    }
    add("uroot.file_count_422", len(files) == 422, len(files))
    add("uroot.top_counts", top.get("analysis") == 184 and top.get("data") == 43 and top.get("movies") == 86 and top.get("assets") == 104 and top.get("sce_module") == 2 and top.get("sce_sys") == 2, dict(top))
    add("uroot.root_eboot", files.get("eboot.bin", {}).get("bytes") == EBOOT_BYTES and files.get("eboot.bin", {}).get("sha256") == EBOOT_SHA, files.get("eboot.bin"))

    # ---- 3. staging report parity ----
    report = json.loads((RELEASE / "package-report.json").read_text(encoding="utf-8"))
    staging = report["staging"]
    stage_files = {e["path"]: e for e in staging["files"]}
    mism = []
    for rel, e in stage_files.items():
        u = files.get(rel)
        if u is None:
            if rel in ("sce_sys/icon0.png", "sce_sys/param.sfo"):
                continue  # PKG header entries, not in uroot extract
            mism.append([rel, "missing_in_uroot"])
        elif u["sha256"] != e["sha256"] or u["bytes"] != e["bytes"]:
            mism.append([rel, "mismatch", e["sha256"], u["sha256"]])
    add("staging.all_423_entries_match_or_header", not mism, mism[:10])
    extra_uroot = sorted(set(files) - set(stage_files))
    add("uroot.extra_vs_staging_only_keystone", extra_uroot == ["sce_sys/keystone"], extra_uroot)
    ev["staging"] = {
        "files_len": len(staging["files"]),
        "assets_len": len(staging["assets"]),
        "extras_len": len(staging["extras"]),
        "extra_asset_total_bytes": staging.get("extra_asset_total_bytes"),
        "asset_total_bytes": staging.get("asset_total_bytes"),
        "uroot_only": extra_uroot,
    }
    add("staging.counts", len(staging["files"]) == 423 and len(staging["assets"]) == 96 and len(staging["extras"]) == 321, f"files={len(staging['files'])} assets={len(staging['assets'])} extras={len(staging['extras'])}")
    add("staging.extras_bytes_191388946", staging.get("extra_asset_total_bytes") == 191388946, staging.get("extra_asset_total_bytes"))
    add("staging.keystone_96b", files.get("sce_sys/keystone", {}).get("bytes") == 96 and files.get("sce_sys/keystone", {}).get("sha256") == "d09eb8ab5f3b700164fc8ad85c54c2acbad71244e942aeedf7e3e7eb56408aac", files.get("sce_sys/keystone"))

    # ---- 4. boot pins ----
    boot_res = {}
    for rel, (want_sha, want_bytes) in BOOT_PINS.items():
        u = files.get(rel, {})
        ok = u.get("sha256") == want_sha and u.get("bytes") == want_bytes
        boot_res[rel] = {"ok": ok, "bytes": u.get("bytes"), "sha256": u.get("sha256")}
        add(f"boot.{rel}", ok, f"bytes={u.get('bytes')} sha={u.get('sha256')}")
    ev["boot_pins"] = boot_res

    # ---- 5. uniform720 manifest: 3 copies + semantics + pack digest ----
    copies = {}
    for rel in MANIFEST_COPIES:
        u = files.get(rel, {})
        copies[rel] = {"bytes": u.get("bytes"), "sha256": u.get("sha256"), "ok": u.get("sha256") == MANIFEST_SHA and u.get("bytes") == MANIFEST_BYTES}
        add(f"manifest.copy.{rel}", copies[rel]["ok"], f"bytes={u.get('bytes')} sha={u.get('sha256')}")
    add("manifest.three_identical_copies", len({(c["bytes"], c["sha256"]) for c in copies.values()}) == 1, copies)
    m = json.loads((UROOT / "movies/prepared_movies_manifest.json").read_bytes().decode("utf-8"))
    add("manifest.schema", m.get("schema") == "dgps4.prepared-movies.v1", m.get("schema"))
    add("manifest.policy_uniform720", m.get("policy") == "uniform720", m.get("policy"))
    s = m.get("summary", {})
    add("manifest.summary", s.get("inputs") == 85 and s.get("outputs") == 85 and s.get("passed") == 85 and s.get("failed") == 0 and s.get("escalated") == 0 and s.get("actions") == {"transcode": 85} and s.get("output_resolutions") == {"1280x720": 85} and s.get("output_bytes") == 118386369 and s.get("input_bytes") == 484012981, json.dumps({k: s.get(k) for k in ("inputs", "outputs", "passed", "failed", "escalated", "actions", "output_resolutions", "output_bytes", "input_bytes")}))
    add("manifest.source_manifest_sha", m.get("source_manifest", {}).get("sha256") == "5a3c8e2bcfc87cea16d02f59fcb49260259365f12ca03a1c0518b3669f0f7a9b", m.get("source_manifest", {}).get("sha256"))
    videos = m.get("videos", [])
    add("manifest.videos_len_85", len(videos) == 85, len(videos))
    add("manifest.index_0_84", [v.get("index") for v in videos] == list(range(85)), "index seq")
    h = hashlib.sha256()
    for v in sorted(videos, key=lambda x: x["index"]):
        line = f"{v['index']}\t{v['action']}\t{v['input']['sha256']}\t{v['output']['sha256']}\t{v['output']['bytes']}\n"
        h.update(line.encode("ascii"))
    digest = h.hexdigest()
    add("manifest.pack_digest_recomputed", digest == PACK_DIGEST and s.get("pack_digest_sha256") == PACK_DIGEST, digest)
    man_bad = []
    for v in videos:
        o = v["output"]
        if o.get("width") != 1280 or o.get("height") != 720 or not v.get("ok") or v.get("errors") or not o.get("faststart") or o.get("has_ctts") is not False:
            man_bad.append(v["index"])
    add("manifest.videos_all_1280x720_ok", not man_bad, man_bad)

    # ---- 6. movie payloads: movies/ + assets/video/ + local bundle_v2 ----
    local_video = ROOT / r"bundle_v2\video"
    mov_bad = []
    asset_vid_bad = []
    local_bad = []
    out_bytes = 0
    for v in videos:
        i = v["index"]
        want = v["output"]
        out_bytes += want["bytes"]
        u_m = files.get(f"movies/movie_{i:02d}.mp4")
        if not u_m or u_m["sha256"] != want["sha256"] or u_m["bytes"] != want["bytes"]:
            mov_bad.append([i, "movies", u_m and u_m["sha256"], want["sha256"]])
        u_a = files.get(f"assets/video/movie_{i:02d}.mp4")
        if not u_a or u_a["sha256"] != want["sha256"] or u_a["bytes"] != want["bytes"]:
            asset_vid_bad.append([i, "assets/video", u_a and u_a["sha256"], want["sha256"]])
        lp = local_video / f"movie_{i:02d}.mp4"
        if not lp.is_file() or lp.stat().st_size != want["bytes"] or sha256(lp) != want["sha256"]:
            local_bad.append([i, str(lp), lp.is_file()])
    add("movies.movies_dir_85_match_manifest", not mov_bad, mov_bad[:8])
    add("movies.assets_video_85_match_manifest", not asset_vid_bad, asset_vid_bad[:8])
    add("movies.local_bundle_v2_85_match", not local_bad, local_bad[:8])
    add("movies.output_bytes_sum_118386369", out_bytes == 118386369, out_bytes)
    add("movies.dir_has_exactly_86", top.get("movies") == 86, top.get("movies"))

    # ---- 7. shaders ----
    for rel, (sha, b) in SHADER_PINS.items():
        u = files.get(rel, {})
        ok = u.get("sha256") == sha and u.get("bytes") == b
        add(f"shader.{rel}", ok, f"bytes={u.get('bytes')} sha={u.get('sha256')}")
    shader_dir_files = sorted(k for k in files if k.startswith("assets/shaders/"))
    add("shader.dir_exactly_7_sb", shader_dir_files == sorted(SHADER_PINS), shader_dir_files)
    # 8cfd506e is a build-time derived manifest (not shipped in /app0). Regenerate
    # it from the 7 extracted .sb files with repo validate_sb.py (origin/main).
    regen_manifest = ROOT / "shader-manifest.regen.a40.json"
    if regen_manifest.exists():
        regen_manifest.unlink()
    vrc = subprocess.run([sys.executable, str(ROOT / "validate_sb_main.py"), "--sb-dir", str(UROOT / "assets/shaders"), "--target", "base", "--manifest", str(regen_manifest)], capture_output=True, text=True)
    regen_sha = sha256(regen_manifest) if regen_manifest.is_file() else ""
    ev["shader_manifest_regen"] = {"rc": vrc.returncode, "bytes": regen_manifest.stat().st_size if regen_manifest.is_file() else None, "sha256": regen_sha, "stdout_tail": vrc.stdout[-400:], "stderr_tail": vrc.stderr[-300:]}
    add("shader.validate_sb_rc0", vrc.returncode == 0, vrc.stdout[-200:])
    add("shader.regenerated_manifest_8cfd506e", regen_sha == SHADER_MANIFEST_SHA, regen_sha)

    # ---- 8. TSV 313 rows parity against local sources and extracted uroot ----
    tsv_rows = []
    tsv_missing_local = []
    tsv_missing_uroot = []
    tsv_mismatch = []
    for ln, line in enumerate(TSV.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        host, stage = line.split("\t")
        local = None
        for src, dst in REMAP:
            if host.startswith(src):
                local = Path(dst + host[len(src):])
                break
        if local is None or not local.is_file():
            tsv_missing_local.append([ln, host, stage])
        u = files.get(stage)
        if u is None:
            tsv_missing_uroot.append(stage)
        elif local is not None and local.is_file():
            if local.stat().st_size != u["bytes"] or sha256(local) != u["sha256"]:
                tsv_mismatch.append([stage, str(local)])
        tsv_rows.append(stage)
    dup = [k for k, c in Counter(tsv_rows).items() if c > 1]
    add("tsv.rows_313", len(tsv_rows) == 313, len(tsv_rows))
    add("tsv.no_dup_stage_paths", not dup, dup[:5])
    add("tsv.all_313_mapped_to_local_sources", not tsv_missing_local, tsv_missing_local[:5])
    add("tsv.all_313_present_in_uroot", not tsv_missing_uroot, tsv_missing_uroot[:5])
    add("tsv.all_313_bytes_sha_match_local_sources", not tsv_mismatch, tsv_mismatch[:5])
    ev["tsv"] = {"rows": len(tsv_rows), "prefix_counts": dict(Counter(p.split("/")[0] for p in tsv_rows)), "missing_local": tsv_missing_local[:10], "missing_uroot": tsv_missing_uroot[:10], "mismatch": tsv_mismatch[:10]}

    # ---- 9. assets (96): canonical bundle-v2 manifest parity ----
    bundle_bad = []
    em = files.get("assets/manifest.json", {})
    local_bm = ROOT / r"bundle_meta\manifest.json"
    add("assets.manifest_sha_e74af7a2", em.get("sha256") == BUNDLE_MANIFEST_SHA and em.get("bytes") == 1131680, f"{em.get('bytes')} {em.get('sha256')}")
    add("assets.manifest_equals_local_bundle_meta_copy", local_bm.is_file() and sha256(local_bm) == em.get("sha256"), str(local_bm))
    bm = json.loads((UROOT / "assets/manifest.json").read_bytes().decode("utf-8"))
    loose_entries = [e for e in bm.get("entries", []) if e.get("storage") == "loose"]
    add("assets.manifest_entries_2681_packs_10_loose_85", len(bm.get("entries", [])) == 2681 and len(bm.get("packs", [])) == 10 and len(loose_entries) == 85, f"entries={len(bm.get('entries', []))} packs={len(bm.get('packs', []))} loose={len(loose_entries)}")
    expected_asset_paths = {"assets/manifest.json", "assets/prepared_movies_manifest.json"}
    pack_res = []
    for pk in bm.get("packs", []):
        rel = "assets/" + pk["path"]
        expected_asset_paths.add(rel)
        u = files.get(rel, {})
        ok = u.get("sha256") == pk["sha256"] and u.get("bytes") == pk["bytes"]
        pack_res.append({"path": rel, "bytes": pk["bytes"], "ok": ok})
        if not ok:
            bundle_bad.append([rel, "pack_mismatch", u.get("sha256"), pk["sha256"], u.get("bytes"), pk["bytes"]])
    loose_res = []
    loose_bytes = 0
    for e in loose_entries:
        rel = "assets/" + e["path"]
        expected_asset_paths.add(rel)
        u = files.get(rel, {})
        loose_bytes += e["size"]
        ok = u.get("sha256") == e["sha256"] and u.get("bytes") == e["size"]
        loose_res.append({"path": rel, "size": e["size"], "ok": ok})
        if not ok:
            bundle_bad.append([rel, "loose_mismatch", u.get("sha256"), e["sha256"]])
    actual_asset_paths = set(k for k in files if k.startswith("assets/") and not k.startswith("assets/shaders/"))
    add("assets.10_packs_match_bundle_manifest", all(x["ok"] for x in pack_res) and len(pack_res) == 10, pack_res[:12])
    add("assets.85_loose_videos_match_bundle_manifest", all(x["ok"] for x in loose_res) and len(loose_res) == 85 and loose_bytes == 118386369, f"n={len(loose_res)} bytes={loose_bytes}")
    add("assets.file_set_matches_manifest_96", actual_asset_paths == expected_asset_paths, sorted(actual_asset_paths - expected_asset_paths)[:5])
    add("assets.no_bundle_mismatches", not bundle_bad, bundle_bad[:8])
    ev["assets"] = {"manifest_sha256": em.get("sha256"), "packs": pack_res, "loose_count": len(loose_res), "loose_bytes": loose_bytes, "mismatches": bundle_bad[:20]}

    # ---- 10. eboot tokens + ELF/eboot identity ----
    eboot = (UROOT / "eboot.bin").read_bytes()
    tok = b"/app0/assets/shaders"
    occ = [mm.start() for mm in re.finditer(re.escape(tok), eboot)]
    nul_wrapped = [o for o in occ if eboot[o - 1:o] == b"\x00" and eboot[o + len(tok):o + len(tok) + 1] == b"\x00"]
    eb = {
        "bytes": len(eboot), "sha256": hashlib.sha256(eboot).hexdigest(), "magic": eboot[:4].hex(),
        "count_C_colon_slash": eboot.count(b"C:/"), "count_Program_Files": eboot.count(b"Program Files"),
        "count_Users_backslash": eboot.count(b"Users\\"),
        "clean_shader_token_total": len(occ), "clean_shader_token_nul_wrapped": len(nul_wrapped),
        "clean_token_offsets": [hex(o) for o in occ],
    }
    ev["eboot"] = eb
    add("eboot.sha256", eb["sha256"] == EBOOT_SHA and eb["bytes"] == EBOOT_BYTES, f"{eb['bytes']} {eb['sha256']}")
    add("eboot.magic_4f153d1d", eb["magic"] == "4f153d1d", eb["magic"])
    add("eboot.no_program_files_or_users_path", eb["count_Program_Files"] == 0 and eb["count_Users_backslash"] == 0, f"pf={eb['count_Program_Files']} users={eb['count_Users_backslash']}")
    add("eboot.clean_shader_token_once_nul_wrapped", len(occ) == 1 and len(nul_wrapped) == 1, f"occ={len(occ)} nul={len(nul_wrapped)}")
    add("eboot.single_C_colon_is_create_fself_metadata", eb["count_C_colon_slash"] == 1 and b"C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf" in eboot, eb["count_C_colon_slash"])
    elf = (RELEASE / "drunken_goddess.elf").read_bytes()
    elf_occ = [mm.start() for mm in re.finditer(re.escape(tok), elf)]
    ev["elf"] = {
        "bytes": len(elf), "sha256": hashlib.sha256(elf).hexdigest(),
        "count_C_colon_slash": elf.count(b"C:/"), "count_Program_Files": elf.count(b"Program Files"),
        "count_Users_backslash": elf.count(b"Users\\"), "count_D_colon_slash": elf.count(b"D:/"),
        "clean_shader_token_total": len(elf_occ),
        "clean_shader_token_nul_wrapped": len([o for o in elf_occ if elf[o - 1:o] == b"\x00" and elf[o + len(tok):o + len(tok) + 1] == b"\x00"]),
        "clean_token_offsets": [hex(o) for o in elf_occ],
        "DG_PS4_SHADER_DIR_count": elf.count(b"DG_PS4_SHADER_DIR"),
        "OPENH264_strings": [mm.group(0).decode("latin1")[:90] for mm in re.finditer(rb"[ -~]{0,20}OPENH264[ -~]{0,40}", elf)][:4],
        "has_null_decode_hook_msg": b"PS4 decode hook factory returned null" in elf,
        "has_wels_decoder": any(x in elf for x in (b"WelsCreateDecoder", b"ISVCDecoder")),
    }
    add("elf.sha256_bytes", ev["elf"]["sha256"] == ELF_SHA and ev["elf"]["bytes"] == ELF_BYTES, f"{ev['elf']['bytes']} {ev['elf']['sha256']}")
    add("elf.no_host_tokens", ev["elf"]["count_C_colon_slash"] == 0 and ev["elf"]["count_Program_Files"] == 0 and ev["elf"]["count_Users_backslash"] == 0 and ev["elf"]["count_D_colon_slash"] == 0, ev["elf"])
    add("elf.clean_shader_token_once_nul_wrapped", ev["elf"]["clean_shader_token_total"] == 1 and ev["elf"]["clean_shader_token_nul_wrapped"] == 1, ev["elf"]["clean_shader_token_total"])
    hdr_eb = eboot[0x120:0x120 + 64]
    hdr_elf = elf[:64]
    diff = [i for i in range(64) if hdr_eb[i] != hdr_elf[i]]
    add("eboot.embedded_elf_header_at_0x120", hdr_eb[:4] == b"\x7fELF" and set(diff) <= {7, 16, 17}, f"diff_offsets={diff}")
    seg = elf[0x4000:0x638000]
    add("eboot.elf_code_rodata_slice_byte_exact_present", seg in eboot, f"len={len(seg)}")

    # ---- 11. release metadata pins + SHA256SUMS ----
    meta = {}
    for name, want in META_PINS.items():
        p = RELEASE / name
        got = sha256(p) if p.is_file() else ""
        meta[name] = {"bytes": p.stat().st_size if p.is_file() else None, "sha256": got, "ok": got == want}
        add(f"meta.{name}", got == want, f"bytes={meta[name]['bytes']} sha={got}")
    ev["meta"] = meta
    bi = (RELEASE / "build-info.txt").read_text(encoding="utf-8", errors="replace")
    bi_map = dict(line.split("=", 1) for line in bi.splitlines() if "=" in line and not line.startswith("#"))
    ev["build_info_keys"] = {k: bi_map.get(k) for k in ("elf_sha256", "elf_bytes", "eboot_sha256", "eboot_bytes", "pkg_sha256", "pkg_bytes", "pkg_name", "packaging", "split_release", "extra_file_count", "extra_file_list_count", "prepared_movies_manifest_sha256", "report_status", "render_ps4_gnm", "app_fself", "pkg_validate_ok_checks", "pkg_validate_fail_checks", "pkg_listentries_entries", "pkg_extract_checked_files", "pkg_extract_matched_files", "content_id", "title_id", "version")}
    add("build_info.identity", bi_map.get("elf_sha256") == ELF_SHA and bi_map.get("eboot_sha256") == EBOOT_SHA and bi_map.get("pkg_sha256") == EXPECT_PKG_SHA and bi_map.get("pkg_bytes") == str(EXPECT_PKG_BYTES), ev["build_info_keys"])
    add("build_info.packaging_ok_split0_extras321_manifest", bi_map.get("packaging") == "ok" and bi_map.get("split_release") == "0" and bi_map.get("extra_file_count") == "321" and bi_map.get("prepared_movies_manifest_sha256") == MANIFEST_SHA and bi_map.get("report_status") == "ok" and bi_map.get("render_ps4_gnm") == "ON", f"packaging={bi_map.get('packaging')} split={bi_map.get('split_release')} extras={bi_map.get('extra_file_count')} manifest={bi_map.get('prepared_movies_manifest_sha256')}")
    sums = (RELEASE / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines()
    sums_bad = []
    pkg_entry = None
    for line in sums:
        m2 = re.match(r"^([0-9a-f]{64}) \*(.+)$", line.strip())
        if not m2:
            sums_bad.append([line, "format"])
            continue
        hh, name = m2.groups()
        fp = RELEASE / name
        if name == PKG.name:
            pkg_entry = {"sha256": hh, "matches_fresh_download": hh == EXPECT_PKG_SHA}
            if hh != EXPECT_PKG_SHA:
                sums_bad.append([name, "pkg_entry_hash_mismatch"])
            continue
        if not fp.is_file():
            sums_bad.append([name, "missing"])
        elif sha256(fp) != hh:
            sums_bad.append([name, "hash_mismatch"])
    ev["sha256sums"] = {"entries": len(sums), "bad": sums_bad, "pkg_entry": pkg_entry, "file": "SHA256SUMS.txt"}
    add("sha256sums.all_entries_match_release_files", len(sums) == 17 and not sums_bad and bool(pkg_entry and pkg_entry["matches_fresh_download"]), f"entries={len(sums)} bad={sums_bad[:5]} pkg_entry={pkg_entry}")
    rep_txt = (RELEASE / "reproduce.sh").read_text(encoding="utf-8", errors="replace")
    add("reproduce.repo_commit_5ad3c14a", "repo_commit_at_build='5ad3c14af19980e608cbaf7f840f82773c52d967'" in rep_txt, "repo_commit_at_build")
    add("reproduce.split_release_0_full", "PS4_SPLIT_RELEASE='0'" in rep_txt and "PS4_PACKAGE_MODE='full'" in rep_txt and "PS4_PACKAGE_DRY_RUN='0'" in rep_txt, "split/full")
    add("reproduce.uniform720_manifest_370f53cf", "prepared_movies_manifest.uniform720.agent12-370f53cf.json" in rep_txt and "PS4_PREPARED_MOVIES_MANIFEST" in rep_txt, "manifest")
    add("reproduce.no_TEST_INCOMPLETE_label", "TEST-INCOMPLETE" not in rep_txt and "NOT-RELEASE" not in rep_txt, "labels")
    mrep = re.search(r"export PS4_EXTRA_FILES=\$\'(.*?)\'\n", rep_txt, re.S)
    rep_rows = []
    if mrep:
        rep_rows = mrep.group(1).replace("\\t", "\t").replace("\\n", "\n").splitlines()
    tsv_lines = [l for l in TSV.read_text(encoding="utf-8").splitlines() if l.strip()]
    add("reproduce.extra_files_block_equals_313_tsv", len(rep_rows) == 313 and rep_rows == tsv_lines, f"rep_rows={len(rep_rows)} tsv={len(tsv_lines)}")
    add("reproduce.extra_files_3_boot_rows_present", all(any(row.endswith("\t" + boot) for row in rep_rows) for boot in BOOT_PINS), "boot rows")
    add("reproduce.assets_manifest_via_prepared_env", "export PS4_PREPARED_MOVIES_MANIFEST=" in rep_txt and "prepared_movies_manifest.uniform720.agent12-370f53cf.json" in rep_txt, "PS4_PREPARED_MOVIES_MANIFEST")

    # ---- 12. package-report truth ----
    pkgsec = report.get("package") or {}
    pv = (report.get("validation", {}) or {}).get("pkg_validate") or {}
    pe = (report.get("validation", {}) or {}).get("pkg_extract") or {}
    pr = {
        "status": report.get("status"), "mode": report.get("mode"),
        "pkg_sha256": pkgsec.get("sha256"), "pkg_bytes": pkgsec.get("bytes"), "pkg_name": pkgsec.get("name"),
        "pkg_validate": {k: v for k, v in pv.items() if not isinstance(v, (list, dict))},
        "pkg_extract": {k: v for k, v in pe.items() if not isinstance(v, (list, dict))},
        "elf_sha256": (report.get("app", {}).get("elf") or {}).get("sha256"),
        "eboot_sha256": (report.get("app", {}).get("eboot") or {}).get("sha256"),
        "fself": report.get("app", {}).get("fself"),
        "extra_asset_file_count": staging.get("extra_asset_file_count"),
        "asset_file_count": staging.get("asset_file_count"),
        "file_count": staging.get("file_count"),
    }
    ev["package_report"] = pr
    add("report.identity_ok", pr["status"] == "ok" and pr["pkg_sha256"] == EXPECT_PKG_SHA and pr["pkg_bytes"] == EXPECT_PKG_BYTES and pr["elf_sha256"] == ELF_SHA and pr["eboot_sha256"] == EBOOT_SHA and pr["fself"] == "created-from-elf", json.dumps({k: pr[k] for k in ("status", "pkg_sha256", "pkg_bytes", "elf_sha256", "eboot_sha256", "fself")}))
    add("report.pkgtool_counts", pr["extra_asset_file_count"] == 321 and pr["asset_file_count"] == 96 and pr["file_count"] == 423, f"{pr['extra_asset_file_count']}/{pr['asset_file_count']}/{pr['file_count']}")
    add("report.validation_fields", pv.get("ok_checks") == 28 and pv.get("fail_checks") == 0 and pv.get("exit_code") == 0 and pe.get("checked_files") == 421 and pe.get("matched_files") == 421 and pe.get("exit_code") == 0, f"validate={pv.get('ok_checks')}/{pv.get('fail_checks')} extract={pe.get('checked_files')}/{pe.get('matched_files')}")

    # ---- finalize ----
    passed = sum(1 for c in checks if c["ok"])
    failed = [c for c in checks if not c["ok"]]
    ev["summary"] = {"total": len(checks), "passed": passed, "failed": len(failed)}
    ev["verdict"] = "PASS" if not failed else "FAIL"
    OUT.write_text(json.dumps(ev, indent=1), encoding="utf-8")
    print(f"AUDIT_A40_FINAL {ev['verdict']} checks={passed}/{len(checks)} failed={len(failed)}")
    for c in failed:
        print("FAIL", c["name"], c["detail"])
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
