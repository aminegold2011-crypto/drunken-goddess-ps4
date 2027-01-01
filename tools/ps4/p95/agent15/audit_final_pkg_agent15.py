#!/usr/bin/env python3
"""p95 helper agent-15: independent final-package + crash-fix + original-game audit.

Fail-closed audit of the OFFICIAL final v2.1 single-file PKG (fresh-downloaded
from the owner-published gofile link) against:

  1. build/delivery pins (sha256, bytes, PKG magic, PkgTool validate log),
  2. /app0 payload invariants that close the user's interim TEST-only crash
     (3 boot pins, 3x uniform720 movie manifest, 7 GNM shaders, clean ELF/eboot
     shader default), compared A/B against a real extraction of the interim
     TEST package 6c411665,
  3. original Windows game provenance (exe sha 9c657b78, pak sha 5ce71aed,
     85 movie entries mapped input sha/size -> packaged uniform720 output),
  4. source-tree fidelity (packaged files vs git blobs at the declared build
     commit and at the latest p95 candidate head),
  5. truthfulness blockers that must keep p95 BLOCKED (p16 post-closure delta
     absent from build commit -> U10 CanAdvanceChallenge diverges from the
     original exe; OpenH264 hook returns false in the shipped ELF -> PS4 movie
     decode OFF; package build commit not on main; console 12/12 pending).

Usage:
  python tools/ps4/p95/agent15/audit_final_pkg_agent15.py \
    --repo repo --final-uroot <extracted>/uroot --interim-uroot <extracted>/uroot \
    --final-pkg <file.pkg> --interim-pkg <file.pkg> \
    --standalone-elf <a30 copy drunken_goddess.elf> --orig-cache C:/dgps4-cache/original \
    --validate-log <pkg_validate.txt> --json-out <out.json>

Exit codes: 0 all package/crash-fix/original-provenance checks PASS and zero
release blockers remain, 1 any FAIL or release blocker, 2 usage/setup error.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import struct
import subprocess
import sys

# ---- pinned identities of the official final v2.1 package ------------------
FINAL_SHA = "c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755"
FINAL_BYTES = 2_784_952_320
FINAL_ELF_SHA = "a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7"
FINAL_ELF_BYTES = 8_561_560
FINAL_EBOOT_SHA = "38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70"
FINAL_EBOOT_BYTES = 6_904_240
FINAL_ASSET_MANIFEST_SHA = "e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953"
BUILD_COMMIT = "5ad3c14af19980e608cbaf7f840f82773c52d967"
P16_FIX_COMMIT = "e8abe700"  # U10 overflow fix (p16 agent-20)

INTERIM_SHA = "6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191"
INTERIM_BYTES = 2_783_248_384
INTERIM_EBOOT_SHA_PREFIX = "7922a2a2"  # observed by this helper's own extraction; names the defect below

ORIG_EXE_SHA = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
ORIG_PAK_SHA = "5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb"
ORIG_PAK_BYTES = 592_471_391

BOOT_PINS = {
    "analysis/gameplay/blueprint_probe.json": (
        119926, "f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9"),
    "analysis/gameplay/extracted/event_scripts/title.json": (
        8457, "f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d"),
    "analysis/video/video_inventory.json": (
        491557, "a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817"),
}
MANIFEST_PIN = ("370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f", 292017)
STALE_MANIFEST_SHA = "1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab"
STALE_MANIFEST_BYTES = 165744
MANIFEST_COPIES = ("movies/prepared_movies_manifest.json",
                   "assets/prepared_movies_manifest.json",
                   "analysis/video/prepared_movies_manifest.json")
PACK_DIGEST = "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa"
UNIFORM_INPUT_BYTES = 484_012_981
UNIFORM_OUTPUT_BYTES = 118_386_369
SHADERS = {
    "clear.frag.sb": (240, "be391a2b3606e4bc9d4142727384b420062429ca7346000ea4d17cfdaf1c2630"),
    "dg_2d.frag.sb": (340, "411de9fafa40b7ab4b07e1575cb021db0677ad91e871522bd7fef83167030192"),
    "dg_2d.vert.sb": (228, "7a93aa8f021362e376cd1f69c23a68f162e2526c58df1ce1d2b25f7dd459540d"),
    "dg_scene3d.frag.sb": (384, "3bde95459652b1471b6728f2da925dfcb42bb1a06cc32a3281b7a50b0a3e12fb"),
    "dg_scene3d.vert.sb": (308, "7842340086b0fd04ed37654515e40b6696b5ed60f60e5280306f9ccf47abc9e3"),
    "tri_static.frag.sb": (248, "a85b5ac8f4fd4089d3a8943e11f22c597705de02da05ea24567d046bdb93200f"),
    "tri_static.vert.sb": (304, "dbc2c7f4d19c29a23c5361049cd7dac299ed6c40f36dfc0e153ced7a9e13183c"),
}
SHADER_MANIFEST_SHA = "8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2"

HOST_TOKEN = b"C:/Program Files/Git"
CLEAN_TOKEN_RAW = b"/app0/assets/shaders"
CLEAN_TOKEN_NUL = b"\x00/app0/assets/shaders\x00"

# Original exe U10 CanAdvanceChallenge sequence (0x144e08212..0x144e08241),
# independently disassembled by agent-15 (capstone) for this audit.
U10_EXE_SEQ = [
    (0x144e08212, "mov", "eax, dword ptr [rdi + 0x274]"),
    (0x144e08218, "inc", "eax"),
    (0x144e0821A, "cmp", "eax, 1"),
    (0x144e0821D, "jl", "0x144e081f0"),
    (0x144e0821F, "test", "ebx, ebx"),
    (0x144e08221, "jle", "0x144e081f0"),
    (0x144e08223, "cmp", "dword ptr [rdi + 0x238], ecx"),
    (0x144e08229, "jl", "0x144e081f0"),
    (0x144e0822B, "movsxd", "rdx, dword ptr [rsi + 0xa8]"),
    (0x144e08232, "test", "edx, edx"),
    (0x144e08234, "jle", "0x144e081f0"),
    (0x144e08236, "movsxd", "rcx, eax"),
    (0x144e08239, "add", "rcx, rbx"),
    (0x144e0823C, "cmp", "rcx, rdx"),
    (0x144e0823F, "jg", "0x144e081f0"),
]


def sha256_file(path, bufsize=4 * 1024 * 1024):
    h = hashlib.sha256()
    n = 0
    with open(path, "rb") as f:
        while True:
            b = f.read(bufsize)
            if not b:
                break
            h.update(b)
            n += len(b)
    return h.hexdigest(), n


def git_blob_sha1(path):
    h = hashlib.sha1()
    n = os.path.getsize(path)
    h.update(b"blob %d\0" % n)
    with open(path, "rb") as f:
        while True:
            b = f.read(4 * 1024 * 1024)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def git_out(repo, *args, check=True):
    r = subprocess.run(["git", "-C", repo, *args], capture_output=True)
    if check and r.returncode != 0:
        raise RuntimeError("git %s failed rc=%d %s" % (" ".join(args), r.returncode,
                                                        r.stderr.decode("utf-8", "replace")[:300]))
    return r


def git_tree(repo, rev):
    r = git_out(repo, "ls-tree", "-r", rev)
    out = {}
    for line in r.stdout.decode("utf-8", "replace").splitlines():
        meta, path = line.split("\t", 1)
        parts = meta.split()
        out[path] = parts[2]
    return out


def is_ancestor(repo, a, b):
    return git_out(repo, "merge-base", "--is-ancestor", a, b, check=False).returncode == 0


def exists_in_commit(repo, rev, path):
    return git_out(repo, "cat-file", "-e", "%s:%s" % (rev, path), check=False).returncode == 0


def mp4_top_boxes(data):
    boxes = []
    off = 0
    n = len(data)
    while off + 8 <= n:
        size = struct.unpack_from(">I", data, off)[0]
        typ = data[off + 4:off + 8].decode("latin1")
        hdr = 8
        if size == 1:
            if off + 16 > n:
                break
            size = struct.unpack_from(">Q", data, off + 8)[0]
            hdr = 16
        elif size == 0:
            size = n - off
        if size < hdr:
            break
        boxes.append((typ, off, size))
        off += size
    return boxes


def mp4_tkhd_dimensions(data):
    # walk moov -> trak -> tkhd
    for typ, off, size in mp4_top_boxes(data):
        if typ != "moov":
            continue
        moov = data[off + 8:off + size]
        moff = 0
        while moff + 8 <= len(moov):
            msize = struct.unpack_from(">I", moov, moff)[0]
            mtyp = moov[moff + 4:moff + 8].decode("latin1")
            if msize < 8:
                break
            if mtyp == "trak":
                trak = moov[moff + 8:moff + msize]
                toff = 0
                while toff + 8 <= len(trak):
                    tsize = struct.unpack_from(">I", trak, toff)[0]
                    ttyp = trak[toff + 4:toff + 8].decode("latin1")
                    if tsize < 8:
                        break
                    if ttyp == "tkhd":
                        body = trak[toff + 8:toff + tsize]
                        ver = body[0]
                        # width/height are the last 8 bytes of tkhd body (16.16 fixed)
                        w = struct.unpack_from(">I", body, len(body) - 8)[0] / 65536.0
                        h = struct.unpack_from(">I", body, len(body) - 4)[0] / 65536.0
                        return w, h, ver
                    toff += tsize
            moff += msize
    return None, None, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--final-uroot", required=True)
    ap.add_argument("--interim-uroot", required=True)
    ap.add_argument("--final-pkg", required=True)
    ap.add_argument("--interim-pkg", required=True)
    ap.add_argument("--standalone-elf", required=True)
    ap.add_argument("--orig-cache", required=True)
    ap.add_argument("--validate-log", default="")
    ap.add_argument("--interim-validate-log", default="")
    ap.add_argument("--listentries-log", default="")
    ap.add_argument("--build-info", default="")
    ap.add_argument("--candidate-rev", default="origin/agent-2/p95")
    ap.add_argument("--json-out", required=True)
    a = ap.parse_args()

    checks = []
    findings = []

    def chk(name, ok, detail=""):
        checks.append({"name": name, "ok": bool(ok), "detail": str(detail)[:500]})
        print(("PASS " if ok else "FAIL ") + name + ((" :: " + str(detail)[:300]) if detail else ""))

    def find(name, ok, detail="", warn=False):
        sev = "OK" if ok else ("WARN" if warn else "BLOCKER")
        findings.append({"name": name, "ok": bool(ok), "severity": sev, "detail": str(detail)[:900]})
        label = "FINDING-OK " if ok else ("FINDING-WARN " if warn else "FINDING-BLOCKER ")
        print(label + name + ((" :: " + str(detail)[:300]) if detail else ""))

    def xp(root, rel):
        return os.path.join(root, *rel.split("/"))

    def func_block(src, sig):
        i = src.find(sig)
        if i < 0:
            return ""
        j = src.find("\n}", i)
        return src[i:j + 2] if j >= 0 else ""

    # ---------- 1. delivery / package pins ----------
    fsha, fsize = sha256_file(a.final_pkg)
    with open(a.final_pkg, "rb") as f:
        fmagic = f.read(4)
    chk("final_pkg.sha256", fsha == FINAL_SHA, fsha)
    chk("final_pkg.bytes", fsize == FINAL_BYTES, fsize)
    chk("final_pkg.magic_7f434e54", fmagic == b"\x7fCNT", fmagic.hex())
    fname = os.path.basename(a.final_pkg)
    chk("final_pkg.filename_no_TEST_INTERIM",
        all(t not in fname.upper() for t in ("TEST", "INTERIM", "INCOMPLETE", "DRAFT")), fname)

    isha, isize = sha256_file(a.interim_pkg)
    chk("interim_pkg.sha256", isha == INTERIM_SHA, isha)
    chk("interim_pkg.bytes", isize == INTERIM_BYTES, isize)

    if a.validate_log and os.path.isfile(a.validate_log):
        txt = open(a.validate_log, encoding="utf-8", errors="replace").read()
        okn = len(re.findall(r"^\s*\[OK\]", txt, re.M))
        failn = len(re.findall(r"FAIL|\[FAIL\]", txt))
        chk("pkgtool_validate_28_ok_0_fail", okn == 28 and failn == 0, "ok=%d fail=%d" % (okn, failn))
    if a.interim_validate_log and os.path.isfile(a.interim_validate_log):
        txt = open(a.interim_validate_log, encoding="utf-8", errors="replace").read()
        iok = len(re.findall(r"^\s*\[OK\]", txt, re.M))
        ifail = len(re.findall(r"FAIL|\[FAIL\]", txt))
        chk("pkgtool_interim_validate_28_ok_0_fail", iok == 28 and ifail == 0, "ok=%d fail=%d" % (iok, ifail))
    if a.listentries_log and os.path.isfile(a.listentries_log):
        txt = open(a.listentries_log, encoding="utf-8", errors="replace").read()
        entries = re.findall(r"^\s*0x[0-9A-Fa-f]+\s+0x[0-9A-Fa-f]+", txt, re.M)
        names = [n for n in ("PARAM_SFO", "ICON0_PNG", "PLAYGO_MANIFEST_XML", "LICENSE_DAT", "METAS",
                             "ENTRY_NAMES") if n in txt]
        chk("pkgtool_listentries_14_entries", len(entries) == 14 and len(names) == 6,
            "entries=%d named=%s" % (len(entries), names))

    build_info = {}
    if a.build_info and os.path.isfile(a.build_info):
        for line in open(a.build_info, encoding="utf-8", errors="replace"):
            if "=" in line:
                k, v = line.rstrip("\n").split("=", 1)
                build_info[k.strip()] = v.strip()
        b_exp = {
            "package_mode": "full", "package_dry_run": "0", "render_ps4_gnm": "ON",
            "elf_bytes": str(FINAL_ELF_BYTES), "elf_sha256": FINAL_ELF_SHA,
            "eboot_bytes": str(FINAL_EBOOT_BYTES), "eboot_sha256": FINAL_EBOOT_SHA,
            "pkg_name": fname, "pkg_bytes": str(FINAL_BYTES), "pkg_sha256": FINAL_SHA,
            "pkg_magic": "7f434e54", "split_release": "0", "packaging": "ok",
            "bundle_build_id": "game-bundle-v2", "bundle_manifest_sha256": FINAL_ASSET_MANIFEST_SHA,
            "bundle_packs": "10", "bundle_entries": "2681", "bundle_loose_entries": "85",
            "extra_asset_file_count": "321", "extra_asset_total_bytes": "191388946",
            "prepared_movies_manifest_sha256": MANIFEST_PIN[0],
            "pkg_validate_ok_checks": "28", "pkg_validate_fail_checks": "0",
            "pkg_extract_checked_files": "421", "pkg_extract_matched_files": "421",
            "app_fself": "created-from-elf", "report_status": "ok",
        }
        b_bad = {k: (build_info.get(k), v) for k, v in b_exp.items() if build_info.get(k) != v}
        chk("build_info.pinned_fields_match_package", not b_bad, b_bad)

    # ---------- 2. extraction inventory ----------
    R = a.final_uroot
    if os.path.basename(R.rstrip("/\\")) == "uroot" and os.path.isdir(os.path.join(R, "uroot")):
        R = os.path.join(R, "uroot")
    I = a.interim_uroot
    if os.path.basename(I.rstrip("/\\")) == "uroot" and os.path.isdir(os.path.join(I, "uroot")):
        I = os.path.join(I, "uroot")

    def inventory(root):
        files = []
        for dp, _dn, fn in os.walk(root):
            for n in fn:
                p = os.path.join(dp, n)
                files.append(os.path.relpath(p, root).replace("\\", "/"))
        counts = {}
        for rel in files:
            top = rel.split("/", 1)[0] if "/" in rel else "."
            counts[top] = counts.get(top, 0) + 1
        extras = []
        asset_payload = []
        for rel in files:
            if rel.startswith(("analysis/", "data/", "movies/")):
                extras.append(rel)
            elif rel.startswith("assets/"):
                if rel.startswith("assets/packs/") or rel.startswith("assets/video/") or rel == "assets/manifest.json":
                    asset_payload.append(rel)
                else:
                    extras.append(rel)
        return files, counts, extras, asset_payload

    ffiles, fcounts, fextras, fpayload = inventory(R)
    ifiles, icounts, iextras, ipayload = inventory(I)
    chk("final_extract_files_422", len(ffiles) == 422, len(ffiles))
    chk("final_extras_321", len(fextras) == 321, len(fextras))
    chk("final_assets_payload_96", len(fpayload) == 96, len(fpayload))
    chk("final_top_counts", fcounts == {"analysis": 184, "assets": 104, "data": 43, "movies": 86,
                                        "sce_module": 2, "sce_sys": 2, ".": 1}, fcounts)
    chk("interim_extract_files_419", len(ifiles) == 419, len(ifiles))
    chk("interim_extras_318", len(iextras) == 318, len(iextras))
    chk("final_packs_10", fcounts.get("assets", 0) >= 10 and
        len([x for x in ffiles if x.startswith("assets/packs/")]) == 10,
        len([x for x in ffiles if x.startswith("assets/packs/")]))
    chk("final_video_both_dirs_85_each",
        len([x for x in ffiles if re.match(r"^movies/movie_\d\d\.mp4$", x)]) == 85 and
        len([x for x in ffiles if re.match(r"^assets/video/movie_\d\d\.mp4$", x)]) == 85, "")

    # ---------- 3. crash-fix A/B: boot pins / manifest / eboot tokens ----------
    present_final = 0
    for rel, (sz, hx) in BOOT_PINS.items():
        p = xp(R, rel)
        ok = os.path.isfile(p) and os.path.getsize(p) == sz
        h = sha256_file(p)[0] if ok else None
        chk("final_bootpin." + os.path.basename(rel), ok and h == hx, "%s %s" % (h, sz))
        present_final += 1 if ok and h == hx else 0
    chk("final_boot_pins_3_of_3", present_final == 3, present_final)

    present_interim = 0
    for rel, (_sz, _hx) in BOOT_PINS.items():
        if os.path.isfile(xp(I, rel)):
            present_interim += 1
    chk("interim_boot_pins_0_of_3_confirming_crash_cause", present_interim == 0, present_interim)

    for rel in MANIFEST_COPIES:
        p = xp(R, rel)
        h, n = sha256_file(p) if os.path.isfile(p) else (None, -1)
        chk("final_manifest." + rel, h == MANIFEST_PIN[0] and n == MANIFEST_PIN[1], "%s %d" % (h, n))
        pi = xp(I, rel)
        hi, ni = sha256_file(pi) if os.path.isfile(pi) else (None, -1)
        chk("interim_stale_manifest." + rel, hi == STALE_MANIFEST_SHA and ni == STALE_MANIFEST_BYTES,
            "%s %d" % (hi, ni))

    m = json.load(open(xp(R, MANIFEST_COPIES[0]), encoding="utf-8"))
    vids = m.get("videos", [])
    summ = m.get("summary", {})
    chk("manifest.policy_uniform720", m.get("policy") == "uniform720", m.get("policy"))
    chk("manifest.85_videos", len(vids) == 85, len(vids))
    chk("manifest.summary_85_pass", summ.get("inputs") == 85 and summ.get("outputs") == 85 and
        summ.get("failed") == 0, "%s/%s/%s" % (summ.get("inputs"), summ.get("outputs"), summ.get("failed")))
    chk("manifest.input_output_bytes",
        summ.get("input_bytes") == UNIFORM_INPUT_BYTES and summ.get("output_bytes") == UNIFORM_OUTPUT_BYTES and
        summ.get("pack_digest_sha256") == PACK_DIGEST,
        "%s %s %s" % (summ.get("input_bytes"), summ.get("output_bytes"), summ.get("pack_digest_sha256")))
    chk("manifest.resolutions_profiles",
        summ.get("output_resolutions") == {"1280x720": 85} and
        summ.get("output_video_profiles") == {"High@L4.0": 85},
        "%s %s" % (summ.get("output_resolutions"), summ.get("output_video_profiles")))
    rec_lines = "".join("%d\t%s\t%s\t%s\t%d\n" % (
        v["index"], v["action"], v["input"]["sha256"], v["output"]["sha256"], v["output"]["bytes"])
        for v in sorted(vids, key=lambda x: x["index"]))
    rec_digest = hashlib.sha256(rec_lines.encode("ascii")).hexdigest()
    chk("manifest.pack_digest_recomputed_from_recipe", rec_digest == PACK_DIGEST and
        rec_digest == summ.get("pack_digest_sha256"), rec_digest)
    chk("manifest.all_85_transcode_actions", len(vids) == 85 and all(v.get("action") == "transcode" for v in vids),
        sorted({v.get("action") for v in vids}))

    # movie payloads match manifest output hashes/sizes + original input hashes
    vi = json.load(open(xp(R, "analysis/video/video_inventory.json"), encoding="utf-8"))
    inv_by_name = {x["name"]: x for x in vi["movies"]}
    movie_problems = []
    total_out = 0
    matched_names = 0
    for v in vids:
        fn = v["filename"]
        fpath = xp(R, v["output_relpath"])
        apath = xp(R, v["output_relpath"].replace("movies/", "assets/video/"))
        if not (os.path.isfile(fpath) and os.path.isfile(apath)):
            movie_problems.append("missing " + fn)
            continue
        h1, n1 = sha256_file(fpath)
        h2, n2 = sha256_file(apath)
        if h1 != v["output"]["sha256"] or n1 != v["output"]["bytes"]:
            movie_problems.append("manifest mismatch " + fn)
        if (h1, n1) != (h2, n2):
            movie_problems.append("assets/video copy differs " + fn)
        total_out += n1
        stem = fn[:-4] if fn.endswith(".mp4") else fn
        inv = inv_by_name.get(stem)
        if (inv is not None and inv.get("sha256") == v["input"]["sha256"]
                and inv.get("data_size") == v["input"]["bytes"]
                and inv.get("pak_path_relative_to_mount") == v.get("source_relpath")):
            matched_names += 1
        else:
            movie_problems.append("original input sha/size/path mismatch " + fn)
        if v["output"].get("width") != 1280 or v["output"].get("height") != 720:
            movie_problems.append("manifest dims != 1280x720 " + fn)
    chk("movies.85_outputs_match_manifest_and_dual_locations", not movie_problems,
        "matched_original_inputs=%d total_out=%d problems=%s" % (matched_names, total_out, movie_problems[:3]))
    chk("movies.total_output_bytes", total_out == UNIFORM_OUTPUT_BYTES, total_out)
    chk("movies.85_map_to_original_video_inventory", matched_names == 85 and len(inv_by_name) == 85,
        "%d/%d" % (matched_names, len(inv_by_name)))

    # sample MP4 structural checks on ALL files (fast byte scan of top boxes + tkhd)
    mp4_bad = []
    for idx in range(85):
        p = xp(R, "movies/movie_%02d.mp4" % idx)
        data = open(p, "rb").read()
        boxes = mp4_top_boxes(data)
        types = [b[0] for b in boxes]
        if not types or types[0] != "ftyp" or "moov" not in types or "mdat" not in types:
            mp4_bad.append((idx, "boxes %s" % types[:5]))
            continue
        if types.index("moov") > types.index("mdat"):
            mp4_bad.append((idx, "moov after mdat"))
        w, h, ver = mp4_tkhd_dimensions(data)
        if (w, h) != (1280.0, 720.0):
            mp4_bad.append((idx, "tkhd %sx%s" % (w, h)))
    chk("movies.mp4_all_faststart_1280x720", not mp4_bad, mp4_bad[:4])

    # shaders
    sh_bad = []
    for fn, (sz, hx) in SHADERS.items():
        p = xp(R, "assets/shaders/" + fn)
        if not os.path.isfile(p):
            sh_bad.append(fn + ":missing")
            continue
        h, n = sha256_file(p)
        if h != hx or n != sz:
            sh_bad.append("%s:%s/%d" % (fn, h[:8], n))
    actual_sh = sorted(os.listdir(os.path.join(R, "assets", "shaders")))
    chk("shaders.7_pinned_files_only", not sh_bad and actual_sh == sorted(SHADERS), (sh_bad, actual_sh))
    chk("assets.manifest_pin", sha256_file(xp(R, "assets/manifest.json"))[0] == FINAL_ASSET_MANIFEST_SHA,
        sha256_file(xp(R, "assets/manifest.json"))[0])

    # eboot / ELF token scans
    feb = open(xp(R, "eboot.bin"), "rb").read()
    chk("final_eboot.bytes_sha", len(feb) == FINAL_EBOOT_BYTES and
        hashlib.sha256(feb).hexdigest() == FINAL_EBOOT_SHA, "%d %s" % (len(feb), hashlib.sha256(feb).hexdigest()[:16]))
    chk("final_eboot.self_magic", feb[:4] == bytes([0x4F, 0x15, 0x3D, 0x1D]), feb[:4].hex())
    host_n = feb.count(HOST_TOKEN)
    nul_n = feb.count(CLEAN_TOKEN_NUL)
    cdrive = feb.count(b"C:/")
    chk("final_eboot.no_host_shader_path_token", host_n == 0, "host=%d" % host_n)
    chk("final_eboot.NUL_wrapped_clean_shader_token_once", nul_n == 1, "nul=%d" % nul_n)
    chk("final_eboot.only_C_drive_is_create_fself_metadata",
        cdrive == 1 and b"C:/dgps4-a30/work/" in feb, "C:/=%d" % cdrive)

    ieb = open(xp(I, "eboot.bin"), "rb").read()
    ih = ieb.count(HOST_TOKEN)
    inul = ieb.count(CLEAN_TOKEN_NUL)
    chk("interim_eboot.host_mangled_shader_dir_present",
        ih == 1 and inul == 0 and b"C:/Program Files/Git/app0/assets/shaders" in ieb,
        "host=%d nul=%d size=%d" % (ih, inul, len(ieb)))

    elf = open(a.standalone_elf, "rb").read()
    esha = hashlib.sha256(elf).hexdigest()
    chk("standalone_elf.pin_a1b86d9f", esha == FINAL_ELF_SHA and len(elf) == FINAL_ELF_BYTES,
        "%s %d" % (esha, len(elf)))
    chk("standalone_elf.no_host_token_clean_token_once",
        elf.count(HOST_TOKEN) == 0 and elf.count(CLEAN_TOKEN_NUL) == 1 and elf.count(b"C:/") == 0,
        "host=%d nul=%d C:=%d" % (elf.count(HOST_TOKEN), elf.count(CLEAN_TOKEN_NUL), elf.count(b"C:/")))
    chk("final_eboot.embedded_elf_header",
        feb[0x120:0x124] == b"\x7fELF" and struct.unpack_from("<H", feb, 0x120 + 16)[0] == 0xFE10 and
        struct.unpack_from("<H", feb, 0x120 + 18)[0] == 62,
        feb[0x120:0x130].hex())
    # SELF data payload segment vs standalone ELF text range
    seg = feb[0x3940:0x3940 + 0x634000]
    chk("final_eboot.self_payload_equals_standalone_elf_0x4000_0x638000",
        seg == elf[0x4000:0x638000], "len=%d" % len(seg))

    # OpenH264 hook status from shipped ELF (independent disassembly)
    try:
        import capstone
        md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        e_phoff = struct.unpack_from("<Q", elf, 32)[0]
        e_phentsize = struct.unpack_from("<H", elf, 54)[0]
        e_phnum = struct.unpack_from("<H", elf, 56)[0]
        segs = []
        for i in range(e_phnum):
            o = e_phoff + i * e_phentsize
            if struct.unpack_from("<I", elf, o)[0] == 1:
                po, pv, _pp, pf, _pm = struct.unpack_from("<QQQQQ", elf, o + 8)
                segs.append((pv, pf, po))

        def v2o(v):
            for va, sz, off in segs:
                if va <= v < va + sz:
                    return off + (v - va)
            return None

        hook_off = v2o(0x4B8E10)
        hook_bytes = elf[hook_off:hook_off + 8] if hook_off else b""
        hook_ret = next((i for i in md.disasm(hook_bytes, 0x4B8E10) if i.mnemonic == "xor" and i.op_str == "eax, eax"), None)
        chk("elf.ps4OpenH264HookCompiled_symbol_present", hook_off is not None, hex(hook_off or 0))
        # ps4OpenH264HookCompiled@0x4b8e10 = push rbp; mov rbp,rsp; xor eax,eax; pop rbp; ret
        # -> returns false (xor eax,eax) => OpenH264 decode hook NOT compiled in shipped ELF
        openh264_off = hook_ret is not None
        find("elf.openh264_decode_hook_compiled", not openh264_off,
             "bytes=%s -> ps4OpenH264HookCompiled returns %s => OpenH264 %s in shipped ELF; "
             "85 uniform720 H.264 movies cannot be decoded on PS4"
             % (hook_bytes.hex(), "false" if openh264_off else "true",
                "OFF (BLOCKER)" if openh264_off else "ON"))
    except Exception as exc:  # pragma: no cover
        find("elf.openh264_decode_hook_compiled", False, "capstone/ELF parse error: %r" % (exc,))

    # ---------- 4. original game provenance ----------
    exe = os.path.join(a.orig_cache, "PUKEY_GODDESS_SHOT_TRICK", "Binaries", "Win64",
                       "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe")
    pak = os.path.join(a.orig_cache, "PUKEY_GODDESS_SHOT_TRICK", "Content", "Paks",
                       "PUKEY_GODDESS_SHOT_TRICK-Windows.pak")
    exe_ok = os.path.isfile(exe) and sha256_file(exe)[0] == ORIG_EXE_SHA
    # pak hash is 592 MB: compute only when --slow-original is passed? keep always for truthfulness
    pak_ok = os.path.isfile(pak) and os.path.getsize(pak) == ORIG_PAK_BYTES and sha256_file(pak)[0] == ORIG_PAK_SHA
    chk("original.exe_sha_9c657b78", exe_ok, ORIG_EXE_SHA[:16])
    chk("original.pak_sha_matches_video_inventory_source", pak_ok and
        vi.get("source", {}).get("pak", {}).get("sha256") == ORIG_PAK_SHA and
        vi["source"]["pak"].get("size_bytes") == ORIG_PAK_BYTES, ORIG_PAK_SHA[:16])
    chk("original.video_inventory_85_total_bytes",
        vi["summary"]["movie_count"] == 85 and vi["summary"]["total_bytes"] == UNIFORM_INPUT_BYTES,
        "%s %s" % (vi["summary"]["movie_count"], vi["summary"]["total_bytes"]))
    title = json.load(open(xp(R, "analysis/gameplay/extracted/event_scripts/title.json"), encoding="utf-8"))
    tnames = sorted(x.get("name") for x in title.get("assets", []))
    chk("original.title_scripts_4", tnames == ["CS_Title_Continue", "CS_Title_Exit", "CS_Title_NewGame",
                                               "CS_Title_Settings"], tnames)

    # U10 CanAdvanceChallenge: original exe disassembly vs source at build commit vs p16 fixed head
    u10_ok = False
    u10_detail = ""
    try:
        import capstone
        md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        eb = open(exe, "rb").read()
        pe = struct.unpack_from("<I", eb, 0x3C)[0]
        nsec = struct.unpack_from("<H", eb, pe + 6)[0]
        optsz = struct.unpack_from("<H", eb, pe + 20)[0]
        imgbase = struct.unpack_from("<Q", eb, pe + 24 + 24)[0]
        secs = []
        for i in range(nsec):
            o = pe + 24 + optsz + i * 40
            vsz, va, rsz, ro = struct.unpack_from("<IIII", eb, o + 8)
            secs.append((va, max(vsz, rsz), ro))

        def r2o(rva):
            for va, sz, ro in secs:
                if va <= rva < va + sz:
                    return ro + (rva - va)
            return None

        start = U10_EXE_SEQ[0][0]
        end = 0x144E08241
        o = r2o(start - imgbase)
        got = [(i.address, i.mnemonic, i.op_str) for i in md.disasm(eb[o:o + (end - start)], start)]
        # match the prefix of the gate sequence through the jg at 0x144e0823f
        exp = U10_EXE_SEQ
        u10_ok = len(got) >= len(exp) and all(got[k] == exp[k] for k in range(len(exp))) and got[len(exp) - 1][0] == 0x144E0823F
        u10_detail = "exe_seq=%d/%d first=%s last=%s" % (
            sum(1 for k in range(min(len(got), len(exp))) if got[k] == exp[k]), len(exp),
            got[0][2] if got else "?", got[len(exp) - 1][0] if len(got) >= len(exp) else "?")
    except Exception as exc:
        u10_detail = "exe parse error: %r" % (exc,)
    chk("original.exe_u10_can_advance_64bit_sum_after_32bit_wrap", u10_ok, u10_detail)

    src_build = git_out(a.repo, "show", "%s:src/gameplay/search_collection.cpp" % BUILD_COMMIT).stdout.decode("utf-8", "replace")
    src_p16 = git_out(a.repo, "show", "origin/agent-28/help-p16:src/gameplay/search_collection.cpp", check=False)
    p16_txt = src_p16.stdout.decode("utf-8", "replace") if src_p16.returncode == 0 else ""
    src_head_r = git_out(a.repo, "show", "%s:src/gameplay/search_collection.cpp" % a.candidate_rev, check=False)
    src_head = src_head_r.stdout.decode("utf-8", "replace") if src_head_r.returncode == 0 else ""
    OLD_U10 = "if ((win + 1) + rounds > it->second.required_wins) return false;"
    SIG_CAN = "bool native_can_advance_challenge("
    SIG_ADV = "NativeAdvanceRoundsOutcome native_advance_challenge_rounds("
    build_can = func_block(src_build, SIG_CAN)
    build_adv = func_block(src_build, SIG_ADV)
    p16_can = func_block(p16_txt, SIG_CAN)
    head_can = func_block(src_head, SIG_CAN)
    built_has_old_u10 = OLD_U10 in build_can and "win_plus_one_bits" not in build_can
    build_adv_fixed = "win_plus_one_bits" in build_adv and "win_sum" in build_adv
    p16_has_fix = "win_plus_one_bits" in p16_can and "win_sum" in p16_can and OLD_U10 not in p16_can
    head_has_old_u10 = OLD_U10 in head_can and "win_plus_one_bits" not in head_can
    chk("build_commit.can_advance_source_has_old_32bit_int_gate", built_has_old_u10,
        "build=%s len(block)=%d" % (BUILD_COMMIT[:8], len(build_can)))
    chk("build_commit.advance_rounds_source_already_uses_wrap_plus_64bit", build_adv_fixed,
        "len(block)=%d" % len(build_adv))
    chk("p16_head.can_advance_source_has_u10_wrap_plus_64bit_fix", p16_has_fix, "origin/agent-28/help-p16")
    find("provenance.p16_postclosure_u10_fix_in_package_source",
         not built_has_old_u10 and not head_has_old_u10,
         "build %s can_advance has old 32-bit gate=%s; candidate %s head still has old gate=%s; "
         "p16 fix %s is ancestor of build=%s -> shipped ELF a1b86d9f keeps pre-fix U10 gate that diverges from original exe"
         % (BUILD_COMMIT[:8], built_has_old_u10, a.candidate_rev, head_has_old_u10,
            P16_FIX_COMMIT[:8], is_ancestor(a.repo, P16_FIX_COMMIT, BUILD_COMMIT)))

    # ancestry / provenance
    anc_p95 = is_ancestor(a.repo, BUILD_COMMIT, a.candidate_rev)
    anc_main = is_ancestor(a.repo, BUILD_COMMIT, "origin/main")
    anc_cand_main = is_ancestor(a.repo, a.candidate_rev, "origin/main")
    p16_fix_in_build = is_ancestor(a.repo, P16_FIX_COMMIT, BUILD_COMMIT)
    p87_in_build = is_ancestor(a.repo, "385fbe40", BUILD_COMMIT)
    chk("provenance.build_commit_is_ancestor_of_latest_p95_candidate", anc_p95, "%s -> %s" % (BUILD_COMMIT[:8], a.candidate_rev))
    find("provenance.build_commit_merged_to_main", anc_main,
         "build commit %s in origin/main: %s; candidate %s in origin/main: %s"
         % (BUILD_COMMIT[:8], anc_main, a.candidate_rev, anc_cand_main))
    find("provenance.p87_slice_in_package_source", p87_in_build, "p87 385fbe40 ancestor of %s: %s" % (BUILD_COMMIT[:8], p87_in_build))

    # ---------- 5. source-tree fidelity (packaged files vs git blobs) ----------
    def compare_tree(rev):
        try:
            tree = git_tree(a.repo, rev)
        except Exception as exc:
            return {"rev": rev, "error": str(exc)}
        matched = 0
        differ = []
        not_in_git = []
        for rel in ffiles:
            if rel.startswith(("sce_module/", "sce_sys/")) or rel in ("eboot.bin",) or \
               rel.startswith(("assets/packs/", "assets/video/")) or rel.endswith(".mp4"):
                continue
            if rel not in tree:
                not_in_git.append(rel)
                continue
            bsha = git_blob_sha1(xp(R, rel))
            if bsha == tree[rel]:
                matched += 1
            else:
                differ.append(rel)
        return {"rev": rev, "matched": matched, "differ_count": len(differ), "differ": differ[:60],
                "not_in_git_count": len(not_in_git), "not_in_git": not_in_git[:70]}

    cmp_build = compare_tree(BUILD_COMMIT)
    cmp_cand = compare_tree(a.candidate_rev)
    chk("source_tree.build_commit_tracked_files_match_except_manifest_override",
        "error" not in cmp_build and cmp_build["matched"] == 179
        and cmp_build["differ"] == ["analysis/video/prepared_movies_manifest.json"]
        and cmp_build["not_in_git_count"] == 57,
        json.dumps({k: cmp_build[k] for k in ("matched", "differ_count", "not_in_git_count") if k in cmp_build})
        + " differ=" + str(cmp_build.get("differ", [])))

    # git-tracked manifest at build commit vs packaged manifest (override source)
    gm = git_out(a.repo, "show", "%s:analysis/video/prepared_movies_manifest.json" % BUILD_COMMIT, check=False)
    gm_sha = hashlib.sha256(gm.stdout).hexdigest() if gm.returncode == 0 else ""
    gm_head = git_out(a.repo, "show", "%s:analysis/video/prepared_movies_manifest.json" % a.candidate_rev, check=False)
    gm_head_sha = hashlib.sha256(gm_head.stdout).hexdigest() if gm_head.returncode == 0 else ""
    gm_head_blob = git_out(a.repo, "rev-parse", "%s:analysis/video/prepared_movies_manifest.json" % a.candidate_rev, check=False).stdout.decode().strip()
    gm_build_blob = git_out(a.repo, "rev-parse", "%s:analysis/video/prepared_movies_manifest.json" % BUILD_COMMIT, check=False).stdout.decode().strip()
    chk("source_tree.build_commit_tracked_manifest_is_stale_1df0c144",
        gm_sha == STALE_MANIFEST_SHA and len(gm.stdout) == STALE_MANIFEST_BYTES,
        "%s %d blob=%s" % (gm_sha, len(gm.stdout), gm_build_blob))
    chk("source_tree.candidate_head_tracked_manifest_also_stale",
        gm_head_sha == STALE_MANIFEST_SHA and len(gm_head.stdout) == STALE_MANIFEST_BYTES,
        "%s %d blob=%s" % (gm_head_sha, len(gm_head.stdout), gm_head_blob))
    find("source_tree.repo_default_manifest_stale_rebuild_hazard", False,
         "tracked analysis/video/prepared_movies_manifest.json at build %s and candidate %s is STALE action-policy "
         "1df0c144 (%d B); final PKG carries uniform720 370f53cf (%d B) in all 3 copies only because the packaging "
         "override staged an external host file for assets/ + movies/ + analysis/video/ (a30 final_inputs + "
         "extra_files TSV lines 181/310 + reproduce.sh); a rebuild using repo defaults re-embeds 1df0c144 "
         "(the interim 6c411665 defect). Commit 370f53cf into the tracked path and pin it in build/verify."
         % (BUILD_COMMIT[:8], a.candidate_rev, STALE_MANIFEST_BYTES, MANIFEST_PIN[1]))
    find("source_tree.generated_runtime_inputs_staged_from_external_host_paths", False,
         "57 of 237 non-payload packaged files are not tracked in git at build commit %s: 47 analysis/fonts/atlas/*.r8, "
         "7 assets/shaders/*.sb, assets/manifest.json, assets/prepared_movies_manifest.json, "
         "movies/prepared_movies_manifest.json; they were injected from host staging dirs (a30 PS4_EXTRA_FILES TSV + "
         "PS4_SHADER_DIR + PS4_PREPARED_MOVIES_MANIFEST; binary game-derived font/atlas/shaders are excluded from git "
         "by policy). They are hash-verified in this audit where pinned (shaders 7/7, asset manifest, 3x manifest, "
         "font atlas manifest) but the external staging list is not in-repo -> clean CI rebuild from repo alone is "
         "not reproducible without regenerating them from the original cache."
         % BUILD_COMMIT[:8], warn=True)

    # data/gameplay self-consistency of packaged index.json
    dg_index = json.load(open(xp(R, "data/gameplay/index.json"), encoding="utf-8"))
    dg_bad = []
    for d in dg_index.get("datasets", []):
        p = xp(R, d["path"])
        if not os.path.isfile(p):
            dg_bad.append(d["path"] + ":missing")
            continue
        h, n = sha256_file(p)
        if h != d["sha256"] or n != d["bytes"]:
            dg_bad.append("%s:%s/%d!=%s/%d" % (d["path"], h[:8], n, d["sha256"][:8], d["bytes"]))
    chk("data_gameplay.index_self_hashes_match_packaged_files",
        len(dg_index.get("datasets", [])) == 25 and not dg_bad, dg_bad[:3])

    # candidate post-build pin refresh: data/gameplay content identical when source pins stripped
    def strip_pins(rel, obj):
        def scrub(o, path=""):
            if isinstance(o, dict):
                out = {}
                for k, v in o.items():
                    if k in ("censusSha256", "extractedIndexSha256"):
                        continue
                    if path == "/data/census" and k in ("sha256", "bytes"):
                        continue
                    out[k] = scrub(v, path + "/" + k)
                return out
            if isinstance(o, list):
                return [scrub(v, path) for v in o]
            return o

        o = scrub(obj)
        o.pop("source", None)
        if rel.endswith("/index.json"):
            for d in o.get("datasets", []):
                d.pop("sha256", None)
        return o

    meta_only = []
    content_changed = []
    untracked_changed = []
    for rel in cmp_cand.get("differ", []):
        if rel == "analysis/video/prepared_movies_manifest.json":
            continue
        if not rel.startswith("data/gameplay/"):
            untracked_changed.append(rel)
            continue
        g = git_out(a.repo, "show", "%s:%s" % (a.candidate_rev, rel), check=False)
        if g.returncode != 0:
            content_changed.append(rel + ":not-in-candidate")
            continue
        try:
            pkg_obj = json.load(open(xp(R, rel), encoding="utf-8"))
            cand_obj = json.loads(g.stdout.decode("utf-8"))
            if strip_pins(rel, pkg_obj) == strip_pins(rel, cand_obj):
                meta_only.append(rel)
            else:
                content_changed.append(rel)
        except Exception as exc:
            content_changed.append("%s:%r" % (rel, exc))
    chk("candidate_refresh.data_gameplay_content_identical_ignoring_source_pins",
        not content_changed and not untracked_changed and len(meta_only) == cmp_cand.get("differ_count", 0) - 1,
        "metadata_only=%d content_changed=%s other_changed=%s" % (len(meta_only), content_changed[:5], untracked_changed[:5]))
    find("source_tree.candidate_head_ahead_of_shipped_build", cmp_cand.get("differ_count") == 1,
         "candidate %s vs package build %s: %d files differ (%d data/gameplay pin-only files + stale manifest); "
         "package data/gameplay/index.json self-consistent at build commit; candidate refresh not built into the official PKG"
         % (a.candidate_rev, BUILD_COMMIT[:8], cmp_cand.get("differ_count", -1), len(meta_only)), warn=True)

    # runtime input presence (paths consumed by RuntimeEngine/BootSlice in 5ad3c14a)
    required = [
        "analysis/fonts/font_atlas_manifest.json", "data/ui/font_manifest.json",
        "analysis/ui/runtime/ui_texture_index.json", "analysis/ui/runtime/p18_flow_bindings.json",
        "analysis/gameplay/story_bundle.json", "data/audio/audio_cue_manifest.json",
        "analysis/video/prepared_movies_manifest.json", "data/config/boot_config.json",
        "assets/manifest.json",
    ] + list(BOOT_PINS.keys())
    missing_req = [r for r in required if not os.path.isfile(xp(R, r))]
    atlas_files = [x for x in ffiles if x.startswith("analysis/fonts/atlas/")]
    chk("runtime_inputs.required_files_present", not missing_req, missing_req)
    chk("runtime_inputs.font_atlas_nonempty", len(atlas_files) > 0, len(atlas_files))
    chk("runtime_inputs.packs_present",
        len([x for x in ffiles if x.startswith("assets/packs/")]) == 10, "")

    # console evidence cannot exist on a Windows host; record it as an explicit release blocker
    find("console.ps4_hardware_boot_and_crash_fix_verified", False,
         "no physical PS4 console run evidence for c1d9a22a (or any candidate) exists in this audit; "
         "crash-fix closure is proven only at payload/ELF/host-boot-slice level, so the user-reported "
         "PS4 crash cannot be declared console-verified from a Windows host")

    # ---------- verdict ----------
    failed = [c for c in checks if not c["ok"]]
    blockers = [f for f in findings if not f["ok"] and f.get("severity") != "WARN"]
    warnings = [f for f in findings if not f["ok"] and f.get("severity") == "WARN"]
    checks_verdict = "PASS" if not failed else "FAIL"
    verdict = "BLOCKED" if blockers else ("PASS" if not failed else "FAIL")
    advisory = {
        "console_ps4_boot_crash_fix_verified": False,
        "note": "Payload-level crash causes are fixed in c1d9a22a (A/B vs interim 6c411665); "
                "physical PS4 console run evidence remains PENDING and cannot be produced on Windows hosts.",
    }
    result = {
        "schema": "dgps4.p95.agent15-final-pkg-audit/1",
        "tool": "tools/ps4/p95/agent15/audit_final_pkg_agent15.py",
        "final_pkg": {"path": os.path.basename(a.final_pkg), "sha256": fsha, "bytes": fsize},
        "interim_pkg": {"path": os.path.basename(a.interim_pkg), "sha256": isha, "bytes": isize},
        "build_commit": BUILD_COMMIT,
        "candidate_rev": a.candidate_rev,
        "verdict": verdict,
        "checks_verdict": checks_verdict,
        "checks_total": len(checks),
        "checks_passed": len(checks) - len(failed),
        "checks_failed": len(failed),
        "checks": checks,
        "release_findings": findings,
        "release_blockers": blockers,
        "release_warnings": warnings,
        "advisory": advisory,
        "source_tree_vs_build_commit": cmp_build,
        "source_tree_vs_candidate": cmp_cand,
    }
    os.makedirs(os.path.dirname(os.path.abspath(a.json_out)), exist_ok=True)
    with open(a.json_out, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=1, sort_keys=False)
    print("\nSUMMARY checks=%d passed=%d failed=%d release_blockers=%d warnings=%d checks_verdict=%s verdict=%s"
          % (len(checks), len(checks) - len(failed), len(failed), len(blockers), len(warnings),
             checks_verdict, verdict))
    for b in blockers:
        print("  RELEASE_BLOCKER: %s :: %s" % (b["name"], b["detail"][:200]))
    for w in warnings:
        print("  WARNING: %s :: %s" % (w["name"], w["detail"][:200]))
    # fail-closed: exit 0 only if every package check passed AND zero release blockers
    return 0 if (not failed and not blockers) else 1


if __name__ == "__main__":
    sys.exit(main())
