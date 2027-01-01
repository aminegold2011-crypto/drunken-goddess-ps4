#!/usr/bin/env python3
"""agent-46 independent p93 final-PKG verifier (stdlib only).

Runs either on a machine holding the candidate .pkg or against an already
extracted uroot.  It never trusts package-report.json/build-info.txt: every
value is recomputed from the PKG / extracted bytes.

Usage (full pkg mode):
  python a46_verify_pkg.py --pkg C:/path/foo.pkg --work C:/tmp/a46_extract \
      --pkgtool C:/.../PkgTool.Core.exe --create-fself C:/.../create-fself.exe \
      --toolchain-root C:/.../OO_PS4_TOOLCHAIN --elf C:/.../drunken_goddess.elf \
      --expect-elf-sha <sha> --tsv extra_files_313.agent12.tsv \
      --reference-eboot C:/.../out/drunken_goddess.eboot.bin \
      --reference-oelf C:/.../out/drunken_goddess.oelf --out report.json

Usage (already extracted):
  python a46_verify_pkg.py --uroot <uroot> --eboot <eboot.bin> ...
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

BOOT_PINS = {
    "analysis/gameplay/blueprint_probe.json": "f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9",
    "analysis/gameplay/extracted/event_scripts/title.json": "f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d",
    "analysis/video/video_inventory.json": "a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817",
}
MANIFEST_COPIES = (
    "assets/prepared_movies_manifest.json",
    "analysis/video/prepared_movies_manifest.json",
    "movies/prepared_movies_manifest.json",
)
MANIFEST_SHA = "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f"
PACK_DIGEST = "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa"
PACK_RECIPE = ("sha256 over ASCII lines 'index\\taction\\tinput_sha256\\t"
               "output_sha256\\toutput_bytes\\n' for index 0..84 in ascending order")
EXPECTED_OUTPUT_BYTES = 118386369
SHADERS = {
    "clear.frag.sb": "be391a2b3606e4bc9d4142727384b420062429ca7346000ea4d17cfdaf1c2630",
    "dg_2d.frag.sb": "411de9fafa40b7ab4b07e1575cb021db0677ad91e871522bd7fef83167030192",
    "dg_2d.vert.sb": "7a93aa8f021362e376cd1f69c23a68f162e2526c58df1ce1d2b25f7dd459540d",
    "dg_scene3d.frag.sb": "3bde95459652b1471b6728f2da925dfcb42bb1a06cc32a3281b7a50b0a3e12fb",
    "dg_scene3d.vert.sb": "7842340086b0fd04ed37654515e40b6696b5ed60f60e5280306f9ccf47abc9e3",
    "tri_static.frag.sb": "a85b5ac8f4fd4089d3a8943e11f22c597705de02da05ea24567d046bdb93200f",
    "tri_static.vert.sb": "dbc2c7f4d19c29a23c5361049cd7dac299ed6c40f36dfc0e153ced7a9e13183c",
}
SHADER_MANIFEST_SHA = "8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2"
HOST_TOKENS = [b"C:/", b"C:\\", b"D:/", b"Program Files", b"\\Users\\", b"/Users/",
               b"/Git/", b"\\Git\\", b"AppData", b"OneDrive", b"TEST-INCOMPLETE"]
ELF_HOST_TOKENS = [b"C:/", b"C:\\", b"D:/", b"Program Files", b"\\Users\\", b"/Users/",
                   b"/c/", b"dgps4-a", b"/Git/", b"\\Git\\", b"AppData", b"OneDrive",
                   b"TEST-INCOMPLETE", b"interim-"]
TEXT_EXT = {".json", ".txt", ".md", ".cfg", ".ini", ".yaml", ".yml", ".xml", ".csv",
            ".tsv", ".sh", ".py", ".lua", ".manifest"}
MAGIC_SELF = b"\x4f\x15\x3d\x1d"
MAGIC_ELF = b"\x7fELF"


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def find_all(data, token):
    out, start = [], 0
    while True:
        i = data.find(token, start)
        if i < 0:
            return out
        out.append(i)
        start = i + 1


def mp4_tkhd_dims(path):
    data = open(path, "rb").read()
    pos = 0
    while True:
        i = data.find(b"tkhd", pos)
        if i < 0:
            return None
        pos = i + 4
        if i < 4:
            continue
        size = struct.unpack(">I", data[i - 4:i])[0]
        if size < 84 or i + 4 + 84 > len(data):
            continue
        ver = data[i + 4]
        if ver == 0:
            w_off = i + 4 + 76
        elif ver == 1:
            w_off = i + 4 + 88
        else:
            continue
        w, h = struct.unpack(">II", data[w_off:w_off + 8])
        w >>= 16
        h >>= 16
        if 0 < w < 16384 and 0 < h < 16384:
            return [w, h]


def run(cmd, env=None, timeout=1800):
    t0 = time.time()
    p = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=timeout)
    return {"cmd": [str(c) for c in cmd], "rc": p.returncode,
            "seconds": round(time.time() - t0, 1),
            "stdout_tail": p.stdout[-3000:], "stderr_tail": p.stderr[-1500:],
            "stdout": p.stdout, "stderr": p.stderr}


def semantic_manifest(doc):
    d = json.loads(json.dumps(doc))
    d.pop("generated_utc", None)
    if isinstance(d.get("summary"), dict):
        d["summary"].pop("wall_seconds", None)
    return d


def manifest_digest(doc):
    h = hashlib.sha256()
    for v in sorted(doc["videos"], key=lambda x: x["index"]):
        line = "%d\t%s\t%s\t%s\t%d\n" % (
            v["index"], v["action"], v["input"]["sha256"],
            v["output"]["sha256"], v["output"]["bytes"])
        h.update(line.encode("ascii"))
    return h.hexdigest()


def check_manifest_doc(doc, uroot, movies_check):
    r = {"checks": {}, "errors": []}
    c = r["checks"]
    c["schema"] = doc.get("schema") == "dgps4.prepared-movies.v1"
    c["policy"] = doc.get("policy") == "uniform720"
    s = doc.get("summary") or {}
    c["summary_inputs_85"] = s.get("inputs") == 85
    c["summary_outputs_85"] = s.get("outputs") == 85
    c["summary_passed_85"] = s.get("passed") == 85
    c["summary_failed_0"] = s.get("failed") == 0
    c["summary_output_bytes"] = s.get("output_bytes") == EXPECTED_OUTPUT_BYTES
    c["summary_res_1280x720_85"] = s.get("output_resolutions") == {"1280x720": 85}
    c["summary_profile_High_L40_85"] = s.get("output_video_profiles") == {"High@L4.0": 85}
    c["pack_digest_field"] = s.get("pack_digest_sha256") == PACK_DIGEST
    c["pack_recipe_field"] = s.get("pack_digest_recipe") == PACK_RECIPE
    vids = doc.get("videos") or []
    c["videos_len_85"] = len(vids) == 85
    c["indices_0_84"] = sorted(v.get("index") for v in vids) == list(range(85))
    try:
        c["pack_digest_recomputed"] = manifest_digest(doc) == PACK_DIGEST
    except Exception as exc:  # noqa
        c["pack_digest_recomputed"] = False
        r["errors"].append("pack digest recompute: %r" % (exc,))
    out_ok = all((v.get("output") or {}).get("width") == 1280 and
                 (v.get("output") or {}).get("height") == 720 for v in vids)
    c["all_outputs_1280x720"] = out_ok
    files_ok = files_missing = sha_bad = size_bad = dims_bad = 0
    total_bytes = 0
    for v in vids:
        rel = v.get("output_relpath")
        if not rel or rel.startswith("/") or ".." in rel.split("/"):
            files_missing += 1
            continue
        p = uroot / rel
        if not p.is_file():
            files_missing += 1
            continue
        exp_bytes = v["output"]["bytes"]
        sz = p.stat().st_size
        total_bytes += sz
        if sz != exp_bytes:
            size_bad += 1
        if movies_check:
            if sha256_file(p) != v["output"]["sha256"]:
                sha_bad += 1
            dims = mp4_tkhd_dims(p)
            if dims != [1280, 720]:
                dims_bad += 1
            else:
                files_ok += 1
        else:
            files_ok += 1
    c["movie_files_present"] = files_missing == 0
    c["movie_files_bytes_match"] = size_bad == 0
    c["movie_total_bytes"] = total_bytes
    c["movie_total_bytes_eq_118386369"] = total_bytes == EXPECTED_OUTPUT_BYTES
    if movies_check:
        c["movie_sha256_all_match"] = sha_bad == 0
        c["movie_tkhd_all_1280x720"] = dims_bad == 0
    r["counts"] = {"ok": files_ok, "missing": files_missing, "size_bad": size_bad,
                   "sha_bad": sha_bad, "dims_bad": dims_bad}
    return r


def scan_elf(path, expect_sha=None):
    data = open(path, "rb").read()
    sha = hashlib.sha256(data).hexdigest()
    r = {"path": str(path), "bytes": len(data), "sha256": sha,
         "magic_elf": data[:4] == MAGIC_ELF}
    r["host_token_hits"] = {t.decode("utf-8", "replace"): len(find_all(data, t))
                            for t in ELF_HOST_TOKENS if data.find(t) >= 0}
    r["c_slash_count"] = data.count(b"C:/")
    r["program_files_count"] = data.count(b"Program Files")
    r["standalone_app0_shaders"] = data.count(b"\x00/app0/assets/shaders\x00")
    r["app0_assets_shaders_any"] = data.count(b"/app0/assets/shaders")
    r["dg_ps4_shader_dir_macro"] = data.count(b"DG_PS4_SHADER_DIR")
    # context of every assets/shaders hit
    r["shader_token_ctx"] = []
    for i in find_all(data, b"/app0/assets/shaders"):
        r["shader_token_ctx"].append(repr(data[max(0, i - 24):i + 40]))
    r["dgps4_schema_ids"] = sorted(set(m.group().decode("ascii", "replace")
                                       for m in re.finditer(rb"dgps4\.[a-z0-9_.\-]+", data)))
    r["ok_clean"] = (r["magic_elf"] and r["c_slash_count"] == 0 and
                     r["program_files_count"] == 0 and
                     r["standalone_app0_shaders"] == 1 and
                     r["app0_assets_shaders_any"] == 1 and
                     r["dg_ps4_shader_dir_macro"] == 1)
    if expect_sha:
        r["expected_sha256"] = expect_sha
        r["sha_matches_expected"] = sha == expect_sha.lower()
        r["ok_clean"] = r["ok_clean"] and r["sha_matches_expected"]
    return r


def scan_eboot(path):
    data = open(path, "rb").read()
    r = {"path": str(path), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
         "magic_self": data[:4] == MAGIC_SELF}
    r["host_token_hits"] = {t.decode("utf-8", "replace"): len(find_all(data, t))
                            for t in HOST_TOKENS if data.find(t) >= 0}
    r["c_slash_count"] = data.count(b"C:/")
    r["program_files_git_count"] = data.count(b"C:/Program Files/Git")
    r["app0_assets_shaders_any"] = data.count(b"/app0/assets/shaders")
    r["standalone_app0_shaders"] = data.count(b"\x00/app0/assets/shaders\x00")
    r["app0_shader_ctx"] = [repr(data[max(0, i - 24):i + 44])
                            for i in find_all(data, b"/app0/assets/shaders")]
    paths = set()
    for m in re.finditer(rb"[A-Za-z]:/[^\x00\r\n]{1,220}?\.elf", data):
        paths.add(m.group().decode("utf-8", "replace"))
    r["embedded_elf_paths"] = sorted(paths)
    r["c_slash_ctx"] = [repr(data[max(0, i - 40):i + 70]) for i in find_all(data, b"C:/")][:12]
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pkg")
    ap.add_argument("--work")
    ap.add_argument("--pkgtool")
    ap.add_argument("--create-fself")
    ap.add_argument("--toolchain-root")
    ap.add_argument("--uroot")
    ap.add_argument("--eboot")
    ap.add_argument("--elf")
    ap.add_argument("--expect-elf-sha")
    ap.add_argument("--tsv")
    ap.add_argument("--reference-eboot")
    ap.add_argument("--reference-oelf")
    ap.add_argument("--expect-pkg-bytes", type=int, default=None)
    ap.add_argument("--out", required=True)
    ap.add_argument("--skip-movie-sha", action="store_true")
    ap.add_argument("--skip-extract", action="store_true")
    args = ap.parse_args()

    rep = {"utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "sections": {}}

    if args.pkg:
        pkg = Path(args.pkg)
        sec = rep["sections"].setdefault("pkg", {})
        sec["path"] = str(pkg)
        sec["bytes"] = pkg.stat().st_size
        sec["sha256"] = sha256_file(pkg)
        env = dict(os.environ)
        env["DOTNET_ROLL_FORWARD"] = "Major"
        env["DOTNET_SYSTEM_GLOBALIZATION_INVARIANT"] = "1"
        if args.pkgtool:
            pt = Path(args.pkgtool)
            val = run([str(pt), "pkg_validate", "--verbose", str(pkg)], env=env)
            out = val["stdout"] + "\n" + val["stderr"]
            sec["validate"] = {
                "rc": val["rc"], "seconds": val["seconds"],
                "ok_count": len(re.findall(r"\[OK\]", out)),
                "fail_count": len(re.findall(r"\[FAIL\]|\[ERROR\]", out)),
                "tail": out[-1200:],
            }
            lst = run([str(pt), "pkg_listentries", str(pkg)], env=env)
            lines = [ln for ln in lst["stdout"].splitlines() if ln.strip()]
            entries = [ln for ln in lines if re.match(r"^0x[0-9A-Fa-f]+\s", ln)]
            sec["listentries"] = {"rc": lst["rc"], "lines": len(lines),
                                  "entries": len(entries),
                                  "tail": lst["stdout"][-1200:]}
            if not args.skip_extract:
                work = Path(args.work or tempfile.mkdtemp(prefix="a46_pkg_"))
                if work.exists():
                    shutil.rmtree(work, ignore_errors=True)
                work.mkdir(parents=True, exist_ok=True)
                ext = run([str(pt), "pkg_extract", "--verbose", str(pkg), str(work)], env=env)
                allfiles = [p for p in work.rglob("*") if p.is_file()]
                sec["extract"] = {"rc": ext["rc"], "seconds": ext["seconds"],
                                  "total_files": len(allfiles),
                                  "total_bytes": sum(p.stat().st_size for p in allfiles),
                                  "tail": ext["stdout"][-600:]}
                if not args.uroot:
                    # uroot is the directory that contains analysis/, assets/,
                    # data/, movies/, eboot.bin (the boot probe lives 3 levels
                    # below it at analysis/gameplay/blueprint_probe.json).
                    roots = [p.parents[3] for p in allfiles
                             if p.as_posix().endswith("analysis/gameplay/blueprint_probe.json")
                             and len(p.parents) > 3]
                    if roots:
                        args.uroot = str(sorted(set(roots), key=lambda p: len(str(p)))[0])
                eboots = [p for p in allfiles if p.name == "eboot.bin"]
                if eboots and not args.eboot:
                    args.eboot = str(eboots[0])
                sec["uroot_detected"] = args.uroot
                sec["eboot_detected"] = args.eboot
    elif args.uroot:
        # already extracted; locate uroot if a parent was passed
        cand = Path(args.uroot)
        if not (cand / "analysis/gameplay/blueprint_probe.json").is_file():
            hits = [p.parent for p in cand.rglob("blueprint_probe.json")]
            if hits:
                args.uroot = str(hits[0])
        if not args.eboot:
            hits = list(Path(args.uroot).rglob("eboot.bin"))
            if hits:
                args.eboot = str(hits[0])

    # ---- ELF scan ----
    if args.elf:
        rep["sections"]["elf"] = scan_elf(Path(args.elf), args.expect_elf_sha)

    # ---- eboot scan ----
    if args.eboot and Path(args.eboot).is_file():
        eb = scan_eboot(Path(args.eboot))
        if args.reference_eboot and Path(args.reference_eboot).is_file():
            eb["reference_eboot_sha256"] = sha256_file(Path(args.reference_eboot))
            eb["reference_eboot_match"] = eb["reference_eboot_sha256"] == eb["sha256"]
        if args.reference_oelf and Path(args.reference_oelf).is_file():
            eb["reference_oelf_sha256"] = sha256_file(Path(args.reference_oelf))
        rep["sections"]["eboot"] = eb

        # create-fself byte reproduction from the declared ELF at embedded -in path
        if args.create_fself and args.toolchain_root and args.elf and eb.get("embedded_elf_paths"):
            cr = {}
            cf = Path(args.create_fself)
            env = dict(os.environ)
            env["OO_PS4_TOOLCHAIN"] = str(args.toolchain_root)
            for ip in eb["embedded_elf_paths"]:
                td = Path(tempfile.mkdtemp(prefix="a46_fself_"))
                try:
                    in_path = Path(ip)
                    used_elf = None
                    cleanup_copy = False
                    if in_path.is_file():
                        used_elf = in_path
                    else:
                        # place the candidate ELF at the embedded path if the
                        # drive/parents exist; otherwise skip with reason
                        try:
                            in_path.parent.mkdir(parents=True, exist_ok=True)
                            shutil.copyfile(args.elf, in_path)
                            used_elf = in_path
                            cleanup_copy = True
                        except Exception as exc:  # noqa
                            cr[ip] = {"skipped": "cannot materialize embedded path: %r" % (exc,)}
                            continue
                    out_oelf = td / "drunken_goddess.oelf"
                    out_eboot = td / "drunken_goddess.eboot.bin"
                    res = run([str(cf), "-in=%s" % ip, "-out=%s" % out_oelf,
                               "-eboot=%s" % out_eboot, "--paid", "0x3800000000000011"],
                              env=env, timeout=600)
                    entry = {"rc": res["rc"], "seconds": res["seconds"],
                             "in_path": ip,
                             "in_path_used_elf_sha256": sha256_file(used_elf),
                             "stderr_tail": res["stderr"][-400:],
                             "stdout_tail": res["stdout"][-400:]}
                    if out_eboot.is_file():
                        entry["reproduced_eboot_sha256"] = sha256_file(out_eboot)
                        entry["reproduced_eboot_bytes"] = out_eboot.stat().st_size
                        entry["eboot_byte_identical"] = (
                            entry["reproduced_eboot_sha256"] == eb["sha256"])
                    if out_oelf.is_file():
                        entry["reproduced_oelf_sha256"] = sha256_file(out_oelf)
                        entry["reproduced_oelf_bytes"] = out_oelf.stat().st_size
                        if eb.get("reference_oelf_sha256"):
                            entry["oelf_matches_reference"] = (
                                entry["reproduced_oelf_sha256"] == eb["reference_oelf_sha256"])
                    cr[ip] = entry
                    if cleanup_copy:
                        try:
                            in_path.unlink()
                        except OSError:
                            pass
                finally:
                    shutil.rmtree(td, ignore_errors=True)
            rep["sections"]["create_fself_repro"] = cr

    # ---- extracted tree ----
    if args.uroot and Path(args.uroot).is_dir():
        uroot = Path(args.uroot)
        sec = rep["sections"]["tree"] = {"uroot": str(uroot)}
        files = {}
        for p in uroot.rglob("*"):
            if p.is_file():
                files[p.relative_to(uroot).as_posix()] = p
        sec["file_count"] = len(files)
        sec["total_bytes"] = sum(p.stat().st_size for p in files.values())
        sec["top_dirs"] = sorted({k.split("/")[0] for k in files})

        # boot pins
        bp = {}
        for rel, want in BOOT_PINS.items():
            p = files.get(rel)
            if not p:
                bp[rel] = {"exists": False, "ok": False}
                continue
            got = sha256_file(p)
            ok = got == want if len(want) == 64 else got.startswith(want)
            bp[rel] = {"exists": True, "bytes": p.stat().st_size, "sha256": got,
                       "expected": want, "ok": ok}
        sec["boot_pins"] = bp

        # manifests
        msec = sec["manifests"] = {"copies": {}}
        parsed = []
        for rel in MANIFEST_COPIES:
            p = files.get(rel)
            if not p:
                msec["copies"][rel] = {"exists": False}
                continue
            try:
                doc = json.loads(p.read_text(encoding="utf-8"))
            except Exception as exc:  # noqa
                msec["copies"][rel] = {"exists": True, "parse_error": repr(exc)}
                continue
            parsed.append((rel, doc))
            msec["copies"][rel] = {
                "exists": True, "bytes": p.stat().st_size, "sha256": sha256_file(p),
                "sha_eq_370f53cf": sha256_file(p) == MANIFEST_SHA,
            }
        if parsed:
            base_rel, base_doc = parsed[0]
            msec["semantic_equal_across_copies"] = all(
                semantic_manifest(d) == semantic_manifest(base_doc) for _, d in parsed[1:])
            msec["semantic_sha256"] = hashlib.sha256(
                json.dumps(semantic_manifest(base_doc), sort_keys=True,
                           separators=(",", ":")).encode()).hexdigest()
            msec["content"] = check_manifest_doc(base_doc, uroot,
                                                 movies_check=not args.skip_movie_sha)

        # shaders
        ssec = sec["shaders"] = {"present": {}, "extra_sb": []}
        for name, want in SHADERS.items():
            rel = "assets/shaders/" + name
            p = files.get(rel)
            if not p:
                ssec["present"][name] = {"exists": False, "ok": False}
            else:
                got = sha256_file(p)
                ssec["present"][name] = {"exists": True, "bytes": p.stat().st_size,
                                         "sha256": got, "ok": got == want}
        sb_all = sorted(k for k in files if k.startswith("assets/shaders/"))
        ssec["all_files_under_assets_shaders"] = sb_all
        ssec["extra_sb"] = [k for k in sb_all if k.split("/")[-1] not in SHADERS]
        shader_manifest = [k for k in files if "shader" in k.lower() and
                           (k.endswith("shader-manifest.json") or k.endswith("shader_manifest.json"))]
        ssec["shader_manifest_files"] = {k: {"bytes": files[k].stat().st_size,
                                             "sha256": sha256_file(files[k])}
                                         for k in shader_manifest}

        # fonts atlas pages
        r8 = sorted(k for k in files if re.fullmatch(
            r"analysis/fonts/atlas/font_atlas_\d{3}\.r8", k))
        sec["fonts"] = {
            "atlas_r8_count": len(r8),
            "pages_000_046_all_present": all(
                "analysis/fonts/atlas/font_atlas_%03d.r8" % i in files for i in range(47)),
            "atlas_total_bytes": sum(files[k].stat().st_size for k in r8),
        }

        # movies
        mp4 = sorted(k for k in files if k.endswith(".mp4"))
        m_mp4 = [k for k in mp4 if k.startswith("movies/")]
        v_mp4 = [k for k in mp4 if k.startswith("assets/video/")]
        sec["movies"] = {
            "mp4_count": len(mp4),
            "movies_dir_mp4_count": len(m_mp4),
            "movies_dir_mp4_total_bytes": sum(files[k].stat().st_size for k in m_mp4),
            "assets_video_mp4_count": len(v_mp4),
            "assets_video_mp4_total_bytes": sum(files[k].stat().st_size for k in v_mp4),
            "other_mp4": [k for k in mp4 if k not in set(m_mp4) and k not in set(v_mp4)],
            "mp4_total_bytes": sum(files[k].stat().st_size for k in mp4),
        }

        # assets count (files directly under assets/ excluding shaders/)
        assets = [k for k in files if k.startswith("assets/")]
        asset_no_shaders = [k for k in assets if not k.startswith("assets/shaders/")]
        asset_files_96 = [k for k in asset_no_shaders if k != "assets/prepared_movies_manifest.json"]
        sec["assets"] = {"total_files_under_assets": len(assets),
                         "excluding_shaders": len(asset_no_shaders),
                         "asset_files_excluding_shaders_and_prepared_manifest": len(asset_files_96)}

        # TSV extras check
        if args.tsv and Path(args.tsv).is_file():
            tsv = Path(args.tsv)
            rows = [ln for ln in tsv.read_text(encoding="utf-8").splitlines() if ln.strip()]
            missing, present = [], 0
            for ln in rows:
                parts = ln.split("\t")
                rel = parts[-1].strip().lstrip("/")
                if rel in files:
                    present += 1
                else:
                    missing.append(rel)
            sec["tsv_extras"] = {"rows": len(rows), "present": present,
                                 "missing_count": len(missing), "missing_sample": missing[:10]}

        # host-token hygiene scan on text files
        hits = {}
        text_scanned = 0
        for k, p in files.items():
            if p.suffix.lower() not in TEXT_EXT or p.stat().st_size > 4_000_000:
                continue
            if k.startswith("analysis/fonts/atlas/"):
                continue
            text_scanned += 1
            try:
                data = p.read_bytes()
            except OSError:
                continue
            found = {t.decode("utf-8", "replace"): data.count(t)
                     for t in HOST_TOKENS if data.find(t) >= 0}
            if found:
                hits[k] = found
        sec["text_hygiene"] = {"scanned": text_scanned, "files_with_host_tokens": len(hits),
                               "hits": hits}

    # summary verdict
    fails = []
    sec_pkg = rep["sections"].get("pkg", {})
    if "validate" in sec_pkg:
        v = sec_pkg["validate"]
        if v["rc"] != 0 or v["ok_count"] != 28 or v["fail_count"] != 0:
            fails.append("pkg.validate rc=%s ok=%s fail=%s" % (v["rc"], v["ok_count"], v["fail_count"]))
    if "listentries" in sec_pkg and sec_pkg["listentries"].get("entries") != 14:
        fails.append("pkg.listentries entries=%s" % sec_pkg["listentries"].get("entries"))
    if args.expect_pkg_bytes is not None and sec_pkg.get("bytes") != args.expect_pkg_bytes:
        fails.append("pkg.bytes=%s expected=%s" % (sec_pkg.get("bytes"), args.expect_pkg_bytes))
    eb = rep["sections"].get("eboot")
    if eb:
        if not eb["magic_self"]:
            fails.append("eboot.magic")
        benign = sum(p.count("C:/") for p in eb.get("embedded_elf_paths", []))
        eb["benign_embedded_path_c_slash"] = benign
        if eb["program_files_git_count"] or eb["c_slash_count"] > benign:
            fails.append("eboot.host_path_tokens C:/=%d benign=%d PFG=%d" % (
                eb["c_slash_count"], benign, eb["program_files_git_count"]))
        if eb["app0_assets_shaders_any"] != 1:
            fails.append("eboot.app0_shaders_any=%d" % eb["app0_assets_shaders_any"])
    for ip, e in rep["sections"].get("create_fself_repro", {}).items():
        if "skipped" in e:
            fails.append("create_fself_repro skipped for %s: %s" % (ip, e["skipped"]))
        elif e.get("rc") != 0 or not e.get("eboot_byte_identical"):
            fails.append("create_fself_repro mismatch for %s" % ip)
    elf = rep["sections"].get("elf")
    if elf and not elf["ok_clean"]:
        fails.append("elf.not_clean sha=%s" % elf["sha256"][:16])
    tree = rep["sections"].get("tree")
    if tree:
        for rel, b in tree["boot_pins"].items():
            if not b.get("ok"):
                fails.append("boot_pin %s" % rel)
        m = tree.get("manifests") or {}
        if len(m.get("copies", {})) != 3 or not all(
                c.get("exists") for c in m.get("copies", {}).values()):
            fails.append("manifests missing copies")
        if not m.get("semantic_equal_across_copies"):
            fails.append("manifests semantic mismatch")
        for k, ok in (m.get("content", {}).get("checks", {}) or {}).items():
            if not ok:
                fails.append("manifest.%s" % k)
        for name, s in tree.get("shaders", {}).get("present", {}).items():
            if not s.get("ok"):
                fails.append("shader %s" % name)
        if tree.get("shaders", {}).get("extra_sb"):
            fails.append("extra .sb files: %s" % tree["shaders"]["extra_sb"])
        f = tree.get("fonts", {})
        if f.get("atlas_r8_count") != 47 or not f.get("pages_000_046_all_present"):
            fails.append("fonts atlas %s/%s" % (f.get("atlas_r8_count"), f.get("pages_000_046_all_present")))
        mv = tree.get("movies", {})
        if mv.get("movies_dir_mp4_count") != 85 or mv.get("movies_dir_mp4_total_bytes") != EXPECTED_OUTPUT_BYTES:
            fails.append("movies dir %s/%s" % (mv.get("movies_dir_mp4_count"), mv.get("movies_dir_mp4_total_bytes")))
        if mv.get("other_mp4"):
            fails.append("unexpected mp4 locations: %s" % mv.get("other_mp4")[:5])
        avc, avb = mv.get("assets_video_mp4_count"), mv.get("assets_video_mp4_total_bytes")
        if avc not in (0, 85) or (avc == 85 and avb != EXPECTED_OUTPUT_BYTES):
            fails.append("assets/video mp4 %s/%s" % (avc, avb))
        if tree.get("assets", {}).get("asset_files_excluding_shaders_and_prepared_manifest") != 96:
            fails.append("asset_files count=%s" % tree.get("assets", {}).get("asset_files_excluding_shaders_and_prepared_manifest"))
        t = tree.get("tsv_extras")
        if t and (t["present"] != t["rows"] or t["rows"] != 313):
            fails.append("tsv_extras present=%s rows=%s" % (t["present"], t["rows"]))
    rep["FAILS"] = fails
    rep["PASS"] = not fails

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rep, indent=1), encoding="utf-8")
    # console summary without huge fields
    print("PASS" if rep["PASS"] else "FAIL", "fails=%d" % len(fails))
    for f in fails:
        print("  FAIL:", f)
    pk = sec_pkg
    if "sha256" in pk:
        print("pkg bytes=%s sha256=%s" % (pk.get("bytes"), pk.get("sha256")))
    return 0 if rep["PASS"] else 2


if __name__ == "__main__":
    sys.exit(main())
