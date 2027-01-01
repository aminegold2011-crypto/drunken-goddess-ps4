#!/usr/bin/env python3
"""P93 helper agent-18 - independent live-artifact crash-fix verifier (PKG v2.1).

Verifies, on bytes freshly downloaded by this helper from the live gofile links
(final https://gofile.io/d/shdjU7So / interim https://gofile.io/d/izfkEH6A),
that the canonical v2.1 package carries the crash fix that the interim TEST
package lacks:

  * final PKG pin:     c1d9a22a...  2,784,952,320 B, single .pkg, magic 7f434e54
  * final eboot pin:   38ff5b9e...  6,904,240 B, clean NUL-wrapped
                       /app0/assets/shaders, no host 'C:/Program Files/Git'
                       token; embedded ELF segments == canonical ELF a1b86d9f
  * final payload:     3 boot pins (blueprint_probe f65d1295, title f393fbe3,
                       video_inventory a706f8b9), 3x uniform720 manifest
                       370f53cf (semantic pack digest a670e088), 7 GNM shaders
  * interim PKG pin:   6c411665...  2,783,248,384 B, lacks the 3 boot pins,
                       stale action-policy manifest 1df0c144, host-mangled
                       shader dir inside eboot 7922a2a2
  * differential:      final vs interim extracted trees
  * executed host boot slice (clean 5ad3c14a build dg_boot_slice_cli):
       final uroot   -> exit 0, reached_title=true, ticks=2482,
                        trace_hash=f476557f2ade1144 (== committed golden)
       interim uroot -> exit 1, AssetMissing: missing asset: Boot.umap
       final minus ONLY the 3 boot pins (hardlinks) -> exit 1 same error
  * original/source comparison against canonical tree 5ad3c14a

Stdlib only.  Exit 0 only when every REQUIRED check passes; expected interim
defects are asserted as part of the pass criteria (a verifier that passes the
interim package fails).  Advisory residual gaps (OpenH264 decoder OFF, repo
manifest drift, console PENDING) are reported but do not fake a pass.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

SCHEMA = "dgps4.p93.agent18-live-crashfix-audit/1"
TOOL = "tools/ps4/p93/agent18/verify_live_crashfix_agent18.py"

FINAL_PINS = {
    "pkg_sha256": "c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755",
    "pkg_bytes": 2784952320,
    "pkg_md5": "2ff15c6578807a96f54cb398f18ca41a",
    "eboot_sha256": "38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70",
    "eboot_bytes": 6904240,
    "elf_sha256": "a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7",
    "elf_bytes": 8561560,
    "extract_files": 422,
}
INTERIM_PINS = {
    "pkg_sha256": "6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191",
    "pkg_bytes": 2783248384,
    "eboot_sha256": "7922a2a2d695c710905ce5bf7639705bba3fbe6f680b4c6b3022d599732f716f",
    "eboot_bytes": 6372928,
    "extract_files": 419,
}
BOOT_PINS = [
    ("analysis/gameplay/blueprint_probe.json", 119926,
     "f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9"),
    ("analysis/gameplay/extracted/event_scripts/title.json", 8457,
     "f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d"),
    ("analysis/video/video_inventory.json", 491557,
     "a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817"),
]
MANIFEST_PATHS = [
    "analysis/video/prepared_movies_manifest.json",
    "assets/prepared_movies_manifest.json",
    "movies/prepared_movies_manifest.json",
]
FINAL_MANIFEST_SHA = "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f"
FINAL_MANIFEST_BYTES = 292017
INTERIM_MANIFEST_SHA = "1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab"
INTERIM_MANIFEST_BYTES = 165744
PACK_DIGEST_PIN = "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa"
MANIFEST_OUTPUT_BYTES = 118386369
MANIFEST_INPUT_BYTES = 484012981
MANIFEST_MOVIES = 85
SHADERS = [
    "clear.frag.sb", "dg_2d.frag.sb", "dg_2d.vert.sb",
    "dg_scene3d.frag.sb", "dg_scene3d.vert.sb",
    "tri_static.frag.sb", "tri_static.vert.sb",
]
GOLDEN_TRACE_HASH = "f476557f2ade1144"
GOLDEN_TICKS = 2482
ELF_SLICE_OFFSET = 0x3940
ELF_SLICE_LEN = 0x634000
ELF_SLICE_SRC = 0x4000
P87_MARKERS = ["p87_agent43", "get_reroll_cost", "MultiplyGlassAlcohol",
               "refresh_recovered_level_state"]
OPENH264_MARKERS = ["WelsCreateDecoder", "ISVCDecoder",
                    "PS4 decode hook factory returned null"]


def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(8 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def md5_file(path: Path) -> str:
    h = hashlib.md5()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(8 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_pkgtool_validate(path: Path) -> dict:
    text = path.read_text(encoding="utf-8", errors="replace")
    ok = re.findall(r"^\[OK\]\s+\((\w+)\)", text, re.M)
    fail = re.findall(r"^\[FAIL\]\s+\((\w+)\)", text, re.M)
    types: dict[str, int] = {}
    for t in ok:
        types[t] = types.get(t, 0) + 1
    return {"ok_lines": len(ok), "fail_lines": len(fail), "ok_types": types,
            "log_sha256": sha256_bytes(text.encode("utf-8", "replace"))}


def parse_listentries(path: Path) -> dict:
    lines = [l for l in path.read_text(encoding="utf-8", errors="replace").splitlines()
             if re.match(r"^0x[0-9A-Fa-f]+\s", l)]
    names = []
    for l in lines:
        parts = l.split()
        if parts:
            names.append(parts[-1])
    return {"entries": len(lines), "names": names}


def inventory(root: Path) -> dict:
    files = {}
    for dp, _dn, fn in os.walk(root):
        for name in fn:
            p = Path(dp) / name
            rel = p.relative_to(root).as_posix()
            files[rel] = {"bytes": p.stat().st_size, "sha256": sha256_file(p)}
    return files


def scan_tokens(data: bytes, tokens: list[str]) -> dict:
    out = {}
    for tok in tokens:
        b = tok.encode("ascii")
        out[tok] = data.count(b)
    return out


def find_token_contexts(data: bytes, token: str, limit: int = 4) -> list[dict]:
    b = token.encode("ascii")
    res = []
    start = 0
    while len(res) < limit:
        i = data.find(b, start)
        if i < 0:
            break
        ctx = data[i:i + 96].split(b"\x00", 1)[0]
        res.append({"offset": i, "context": ctx.decode("ascii", "replace")})
        start = i + 1
    return res


def run_boot_slice(exe: Path, root: Path, out_dir: Path, timeout: int = 300) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    cmd = [str(exe), "--repo-root", str(root), "--output-dir", str(out_dir),
           "--no-write-outputs", "--max-ticks", "12000"]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    kv = {}
    for line in proc.stdout.splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            kv[k.strip()] = v.strip()
    return {"cmd": cmd, "rc": proc.returncode, "stdout": proc.stdout,
            "stderr": proc.stderr[-2000:], "parsed": kv}


def parse_golden(path: Path) -> dict:
    kv = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        kv[k.strip()] = v.strip()
    return kv


def hardlink_clone_excluding(src_root: Path, dst_root: Path, exclude: set[str]) -> dict:
    if dst_root.exists():
        shutil.rmtree(dst_root)
    dst_root.mkdir(parents=True)
    linked = 0
    skipped = []
    for dp, _dn, fn in os.walk(src_root):
        for name in fn:
            p = Path(dp) / name
            rel = p.relative_to(src_root).as_posix()
            if rel in exclude:
                skipped.append(rel)
                continue
            q = dst_root / rel
            q.parent.mkdir(parents=True, exist_ok=True)
            try:
                os.link(p, q)
            except OSError:
                shutil.copy2(p, q)
            linked += 1
    return {"dst": str(dst_root), "linked_files": linked, "excluded": sorted(skipped)}


def manifest_summary(path: Path) -> dict:
    m = json.loads(path.read_text(encoding="utf-8"))
    s = m.get("summary", {})
    videos = m.get("videos", [])
    lines = []
    for v in sorted(videos, key=lambda x: x.get("index", 0)):
        lines.append(f"{v['index']}\t{v['action']}\t{v['input']['sha256']}\t"
                     f"{v['output']['sha256']}\t{v['output']['bytes']}\n")
    digest = sha256_bytes("".join(lines).encode("ascii"))
    actions: dict[str, int] = {}
    for v in videos:
        actions[v.get("action", "?")] = actions.get(v.get("action", "?"), 0) + 1
    profiles = sorted({f"{v['output'].get('profile')}@L{int(v['output'].get('level', 0)) // 10}.{int(v['output'].get('level', 0)) % 10}" for v in videos})
    resolutions = sorted({f"{v['output'].get('width')}x{v['output'].get('height')}" for v in videos})
    return {
        "bytes": path.stat().st_size,
        "sha256": sha256_file(path),
        "policy": (m.get("policy") or {}).get("name") if isinstance(m.get("policy"), dict) else m.get("policy"),
        "policy_raw": m.get("policy"),
        "videos": len(videos),
        "actions": actions,
        "resolutions": resolutions,
        "profiles": profiles,
        "input_bytes": s.get("input_bytes"),
        "output_bytes": s.get("output_bytes"),
        "declared_pack_digest": s.get("pack_digest_sha256"),
        "recomputed_pack_digest": digest,
        "pack_digest_matches": digest == s.get("pack_digest_sha256"),
        "declared_output_resolutions": s.get("output_resolutions"),
        "declared_output_video_profiles": s.get("output_video_profiles"),
    }


def verify_movies_against_manifest(root: Path, manifest_path: Path) -> dict:
    m = json.loads(manifest_path.read_text(encoding="utf-8"))
    ok = 0
    bad = []
    for v in m.get("videos", []):
        rel = v.get("output_relpath")
        p = root / rel
        if p.is_file() and p.stat().st_size == v["output"]["bytes"] and \
                sha256_file(p) == v["output"]["sha256"]:
            ok += 1
        else:
            bad.append(rel)
    return {"matched": ok, "mismatched": len(bad), "mismatch_sample": bad[:6]}


def compare_tree_to_candidate(root: Path, cand: Path) -> dict:
    present = equal = differ = absent = 0
    diffs = []
    for dp, _dn, fn in os.walk(root):
        for name in fn:
            p = Path(dp) / name
            rel = p.relative_to(root).as_posix()
            c = cand / rel
            if c.is_file():
                present += 1
                if sha256_file(p) == sha256_file(c):
                    equal += 1
                else:
                    differ += 1
                    diffs.append(rel)
            else:
                absent += 1
    return {"files_present_in_candidate": present, "byte_identical": equal,
            "content_different": differ, "different_paths": diffs,
            "not_in_candidate_tree": absent}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--final-pkg", required=True)
    ap.add_argument("--interim-pkg", required=True)
    ap.add_argument("--final-root", required=True, help="extracted final uroot (dir with eboot.bin)")
    ap.add_argument("--interim-root", required=True)
    ap.add_argument("--elf", required=True, help="canonical standalone ELF a1b86d9f")
    ap.add_argument("--candidate-tree", required=True, help="canonical 5ad3c14a source tree")
    ap.add_argument("--boot-slice-exe", required=True)
    ap.add_argument("--validate-sb-py", required=True)
    ap.add_argument("--pkgtool-dir-final", required=True, help="dir with pkgtool logs")
    ap.add_argument("--pkgtool-dir-interim", required=True)
    ap.add_argument("--work-dir", required=True)
    ap.add_argument("--json-out", required=True)
    ap.add_argument("--md-out", required=True)
    args = ap.parse_args()

    fp = Path(args.final_pkg)
    ip = Path(args.interim_pkg)
    froot = Path(args.final_root)
    iroot = Path(args.interim_root)
    elf_path = Path(args.elf)
    cand = Path(args.candidate_tree)
    exe = Path(args.boot_slice_exe)
    work = Path(args.work_dir)
    work.mkdir(parents=True, exist_ok=True)

    checks: list[dict] = []

    def chk(cid: str, ok: bool, detail: str = "") -> bool:
        checks.append({"id": cid, "ok": bool(ok), "detail": detail})
        return bool(ok)

    # 1. PKG file pins
    fstat = fp.stat()
    istat = ip.stat()
    f_md5 = md5_file(fp)
    f_file = {
        "path_name": fp.name, "bytes": fstat.st_size, "sha256": sha256_file(fp),
        "md5": f_md5,
        "magic": fp.open("rb").read(4).hex(),
        "is_single_file": fp.is_file(),
        "filename_tokens": [t for t in ("split", "part-", "TEST", "INTERIM", "INCOMPLETE") if t.lower() in fp.name.lower()],
    }
    i_file = {
        "path_name": ip.name, "bytes": istat.st_size, "sha256": sha256_file(ip),
        "md5": md5_file(ip),
        "magic": ip.open("rb").read(4).hex(),
        "filename_tokens": [t for t in ("split", "part-", "TEST", "INTERIM", "INCOMPLETE") if t.lower() in ip.name.lower()],
    }
    chk("final_pkg.bytes", f_file["bytes"] == FINAL_PINS["pkg_bytes"], f"{f_file['bytes']}")
    chk("final_pkg.sha256", f_file["sha256"] == FINAL_PINS["pkg_sha256"], f_file["sha256"])
    chk("final_pkg.md5", f_file["md5"] == FINAL_PINS["pkg_md5"], f_file["md5"])
    chk("final_pkg.magic", f_file["magic"] == "7f434e54", f_file["magic"])
    chk("final_pkg.single_file_clean_name", f_file["filename_tokens"] == [] and fp.is_file(),
        f"tokens={f_file['filename_tokens']}")
    chk("interim_pkg.is_interim", i_file["bytes"] == INTERIM_PINS["pkg_bytes"] and
        i_file["sha256"] == INTERIM_PINS["pkg_sha256"] and
        "TEST" in i_file["filename_tokens"], f"{i_file['sha256']} tokens={i_file['filename_tokens']}")
    chk("interim_pkg.magic", i_file["magic"] == "7f434e54", i_file["magic"])

    # 2. PkgTool logs
    pdir_f = Path(args.pkgtool_dir_final)
    pdir_i = Path(args.pkgtool_dir_interim)

    def pkgtool_block(d: Path) -> dict:
        blk = {}
        for key, fname in (("validate", "validate.txt"), ("listentries", "listentries.txt"),
                           ("extract_log", "extract.log")):
            p = d / fname
            if p.is_file():
                if key == "validate":
                    blk[key] = parse_pkgtool_validate(p)
                elif key == "listentries":
                    blk[key] = parse_listentries(p)
                else:
                    txt = p.read_text(encoding="utf-8", errors="replace")
                    blk[key] = {"bytes": p.stat().st_size, "sha256": sha256_bytes(txt.encode("utf-8", "replace")),
                                "tail": txt.strip().splitlines()[-3:]}
        return blk

    pt_f = pkgtool_block(pdir_f)
    pt_i = pkgtool_block(pdir_i)
    chk("final_pkgtool.validate_28_ok_0_fail",
        pt_f.get("validate", {}).get("ok_lines") == 28 and pt_f.get("validate", {}).get("fail_lines") == 0,
        json.dumps(pt_f.get("validate", {})))
    chk("final_pkgtool.listentries_14", pt_f.get("listentries", {}).get("entries") == 14,
        str(pt_f.get("listentries", {}).get("entries")))
    chk("interim_pkgtool.validate_28_ok_0_fail",
        pt_i.get("validate", {}).get("ok_lines") == 28 and pt_i.get("validate", {}).get("fail_lines") == 0,
        json.dumps(pt_i.get("validate", {})))

    # 3. Extracted trees
    inv_f = inventory(froot)
    inv_i = inventory(iroot)
    bytes_f = sum(v["bytes"] for v in inv_f.values())
    bytes_i = sum(v["bytes"] for v in inv_i.values())
    chk("final_extract.file_count_422", len(inv_f) == FINAL_PINS["extract_files"], f"{len(inv_f)} files, {bytes_f} B")
    chk("interim_extract.file_count_419", len(inv_i) == INTERIM_PINS["extract_files"], f"{len(inv_i)} files, {bytes_i} B")

    # 4. Boot pins
    boot_final = []
    boot_interim = []
    for rel, wbytes, wsha in BOOT_PINS:
        pf = froot / rel
        pi = iroot / rel
        ef = {"rel": rel, "want_bytes": wbytes, "want_sha256": wsha,
              "exists": pf.is_file()}
        if pf.is_file():
            ef["bytes"] = pf.stat().st_size
            ef["sha256"] = sha256_file(pf)
            ef["ok"] = ef["bytes"] == wbytes and ef["sha256"] == wsha
        else:
            ef["ok"] = False
        boot_final.append(ef)
        ei = {"rel": rel, "exists": pi.is_file()}
        if pi.is_file():
            ei["bytes"] = pi.stat().st_size
            ei["sha256"] = sha256_file(pi)
        boot_interim.append(ei)
    chk("final.boot_pins_3_of_3", all(e["ok"] for e in boot_final),
        json.dumps([(e["rel"], e["ok"]) for e in boot_final]))
    chk("interim.boot_pins_missing_3_of_3", all(not e["exists"] for e in boot_interim),
        json.dumps([(e["rel"], e["exists"]) for e in boot_interim]))

    # 5. Manifests: 3 copies in final, stale in interim
    man_final = []
    for rel in MANIFEST_PATHS:
        p = froot / rel
        e = {"rel": rel, "exists": p.is_file()}
        if p.is_file():
            e["bytes"] = p.stat().st_size
            e["sha256"] = sha256_file(p)
            e["ok"] = e["bytes"] == FINAL_MANIFEST_BYTES and e["sha256"] == FINAL_MANIFEST_SHA
        else:
            e["ok"] = False
        man_final.append(e)
    chk("final.movie_manifest_3_copies_pin", all(e["ok"] for e in man_final),
        json.dumps([(e["rel"], e["ok"]) for e in man_final]))
    man_interim = []
    for rel in MANIFEST_PATHS:
        p = iroot / rel
        e = {"rel": rel, "exists": p.is_file()}
        if p.is_file():
            e["bytes"] = p.stat().st_size
            e["sha256"] = sha256_file(p)
            e["is_stale_action_policy"] = e["bytes"] == INTERIM_MANIFEST_BYTES and e["sha256"] == INTERIM_MANIFEST_SHA
        else:
            e["is_stale_action_policy"] = False
        man_interim.append(e)
    chk("interim.movie_manifest_stale_action_policy", all(e["is_stale_action_policy"] for e in man_interim),
        json.dumps([(e["rel"], e.get("sha256", "")[:16]) for e in man_interim]))
    man_sem_final = manifest_summary(froot / MANIFEST_PATHS[1])
    man_sem_interim = manifest_summary(iroot / MANIFEST_PATHS[1])
    movies_final = verify_movies_against_manifest(froot, froot / MANIFEST_PATHS[1])
    movies_interim = verify_movies_against_manifest(iroot, iroot / MANIFEST_PATHS[1])
    chk("final.manifest_semantic_uniform720",
        man_sem_final["policy"] == "uniform720" and man_sem_final["videos"] == MANIFEST_MOVIES and
        man_sem_final["resolutions"] == ["1280x720"] and man_sem_final["profiles"] == ["High@L4.0"] and
        man_sem_final["input_bytes"] == MANIFEST_INPUT_BYTES and
        man_sem_final["output_bytes"] == MANIFEST_OUTPUT_BYTES and
        man_sem_final["pack_digest_matches"] and man_sem_final["recomputed_pack_digest"] == PACK_DIGEST_PIN,
        f"policy={man_sem_final['policy']} videos={man_sem_final['videos']} digest={man_sem_final['recomputed_pack_digest']}")
    chk("final.movie_payloads_85_of_85_match_manifest",
        movies_final["matched"] == 85 and movies_final["mismatched"] == 0, json.dumps(movies_final))
    chk("interim.movie_payloads_mismatch_manifest",
        movies_interim["mismatched"] > 0, json.dumps(movies_interim)[:400])

    # 6. Shaders
    fsh = {}
    ish = {}
    for name in SHADERS:
        pf = froot / "assets" / "shaders" / name
        pi = iroot / "assets" / "shaders" / name
        fsh[name] = {"bytes": pf.stat().st_size, "sha256": sha256_file(pf)} if pf.is_file() else None
        ish[name] = {"bytes": pi.stat().st_size, "sha256": sha256_file(pi)} if pi.is_file() else None
    val = subprocess.run([sys.executable, args.validate_sb_py, "--sb-dir",
                          str(froot / "assets" / "shaders"), "--target", "base"],
                         capture_output=True, text=True, timeout=120)
    val_ok = val.returncode == 0 and val.stdout.count("OK ") == 7
    chk("final.shaders_7_valid_gnm", len([v for v in fsh.values() if v]) == 7 and val_ok,
        f"rc={val.returncode} lines={len(val.stdout.splitlines())}")
    chk("shaders_identical_final_vs_interim",
        all(fsh[n] and ish[n] and fsh[n]["sha256"] == ish[n]["sha256"] for n in SHADERS),
        "7/7 identical" if all(fsh[n] and ish[n] and fsh[n]["sha256"] == ish[n]["sha256"] for n in SHADERS) else "diff")

    # 7. eboot + standalone ELF token scans
    def scan_binary(data: bytes) -> dict:
        tokens = ["/app0/assets/shaders", "Program Files", "C:/Program Files", "Git/app0",
                  "C:/", "dgps4-a"]
        return {
            "bytes": len(data),
            "sha256": sha256_bytes(data),
            "token_counts": scan_tokens(data, tokens),
            "clean_nul_wrapped_shader_token": data.count(b"\x00/app0/assets/shaders\x00"),
            "cdrive_contexts": find_token_contexts(data, "C:/", 4),
        }

    eb_f = (froot / "eboot.bin").read_bytes()
    eb_i = (iroot / "eboot.bin").read_bytes()
    elf_b = elf_path.read_bytes()
    scan_f = scan_binary(eb_f)
    scan_i = scan_binary(eb_i)
    scan_elf = scan_binary(elf_b)
    scan_elf["p87_markers"] = scan_tokens(elf_b, P87_MARKERS)
    scan_elf["openh264_markers"] = scan_tokens(elf_b, OPENH264_MARKERS)
    scan_f["openh264_markers"] = scan_tokens(eb_f, OPENH264_MARKERS)
    scan_f["p87_markers"] = scan_tokens(eb_f, P87_MARKERS)
    scan_f["embedded_elf_magic_at_0x120"] = eb_f[0x120:0x124] == b"\x7fELF"
    scan_f["embedded_elf_e_type_le"] = int.from_bytes(eb_f[0x120 + 16:0x120 + 18], "little")
    slice_eq = eb_f[ELF_SLICE_OFFSET:ELF_SLICE_OFFSET + ELF_SLICE_LEN] == \
        elf_b[ELF_SLICE_SRC:ELF_SLICE_SRC + ELF_SLICE_LEN]
    scan_f["embedded_elf_slice_match"] = {
        "eboot_offset": ELF_SLICE_OFFSET, "eboot_len": ELF_SLICE_LEN,
        "elf_src_offset": ELF_SLICE_SRC, "equal": slice_eq}

    chk("final.elf_sha256_a1b86d9f", len(elf_b) == FINAL_PINS["elf_bytes"] and
        sha256_bytes(elf_b) == FINAL_PINS["elf_sha256"], sha256_bytes(elf_b))
    chk("final.elf_clean_shader_token_no_host_paths",
        scan_elf["clean_nul_wrapped_shader_token"] == 1 and
        scan_elf["token_counts"]["Program Files"] == 0 and
        scan_elf["token_counts"]["C:/"] == 0 and
        scan_elf["token_counts"]["Git/app0"] == 0,
        f"nul_token={scan_elf['clean_nul_wrapped_shader_token']}")
    chk("final.elf_p87_markers_present",
        all(scan_elf["p87_markers"][k] > 0 for k in P87_MARKERS[:3]),
        json.dumps(scan_elf["p87_markers"]))
    chk("final.eboot_sha256_38ff5b9e", scan_f["sha256"] == FINAL_PINS["eboot_sha256"] and
        len(eb_f) == FINAL_PINS["eboot_bytes"], scan_f["sha256"])
    chk("final.eboot_clean_shader_token_and_no_host_path",
        scan_f["clean_nul_wrapped_shader_token"] == 1 and
        scan_f["token_counts"]["/app0/assets/shaders"] == 1 and
        scan_f["token_counts"]["Program Files"] == 0 and
        scan_f["token_counts"]["Git/app0"] == 0,
        json.dumps(scan_f["token_counts"]))
    chk("final.eboot_embedded_elf_is_a1b86d9f_slice",
        scan_f["embedded_elf_magic_at_0x120"] and slice_eq,
        f"e_type=0x{scan_f['embedded_elf_e_type_le']:04x} slice_equal={slice_eq}")
    chk("interim.eboot_sha256_7922a2a2_and_host_mangled_shader",
        scan_i["sha256"] == INTERIM_PINS["eboot_sha256"] and
        len(eb_i) == INTERIM_PINS["eboot_bytes"] and
        scan_i["token_counts"]["Program Files"] > 0 and
        scan_i["token_counts"]["Git/app0"] > 0 and
        scan_i["clean_nul_wrapped_shader_token"] == 0,
        f"host_tokens={scan_i['token_counts'].get('Program Files')} clean_nul={scan_i['clean_nul_wrapped_shader_token']}")

    # 8. Executed host boot slice: final, interim, final-minus-3-boot-pins
    golden_path = cand / "tests" / "bootslice" / "golden" / "boot_slice_golden.txt"
    golden = parse_golden(golden_path) if golden_path.is_file() else {}
    bs_final = run_boot_slice(exe, froot, work / "boot_final")
    bs_interim = run_boot_slice(exe, iroot, work / "boot_interim")
    neg_root = work / "final_minus_3_boot_pins"
    neg_clone = hardlink_clone_excluding(froot, neg_root, {p[0] for p in BOOT_PINS})
    bs_neg = run_boot_slice(exe, neg_root, work / "boot_final_minus_3")

    golden_keys = {
        "ok": golden.get("ok"), "reached_title": golden.get("reached_title"),
        "final_phase": golden.get("final_phase"),
        "entered_states": golden.get("entered_states"), "ticks": golden.get("ticks"),
        "trace_hash": golden.get("trace.hash"),
    }
    final_kv = bs_final["parsed"]
    golden_match = all(final_kv.get(k) == v for k, v in golden_keys.items() if v is not None)
    chk("final.boot_slice_reaches_title_and_matches_golden",
        bs_final["rc"] == 0 and final_kv.get("ok") == "true" and
        final_kv.get("reached_title") == "true" and final_kv.get("final_phase") == "title" and
        final_kv.get("ticks") == str(GOLDEN_TICKS) and
        final_kv.get("trace_hash") == GOLDEN_TRACE_HASH and golden_match,
        f"rc={bs_final['rc']} ticks={final_kv.get('ticks')} trace={final_kv.get('trace_hash')} golden_match={golden_match}")
    chk("interim.boot_slice_reproduces_crash_class",
        bs_interim["rc"] != 0 and bs_interim["parsed"].get("ok") == "false" and
        bs_interim["parsed"].get("error_code") == "AssetMissing" and
        "Boot.umap" in bs_interim["parsed"].get("error", ""),
        f"rc={bs_interim['rc']} error={bs_interim['parsed'].get('error')}")
    chk("negative_control.minus_3_boot_pins_fails_same_class",
        bs_neg["rc"] != 0 and bs_neg["parsed"].get("ok") == "false" and
        bs_neg["parsed"].get("error_code") == "AssetMissing" and
        "Boot.umap" in bs_neg["parsed"].get("error", ""),
        f"rc={bs_neg['rc']} error={bs_neg['parsed'].get('error')} linked={neg_clone['linked_files']}")

    # 9. Differential final vs interim extracted trees
    only_final = sorted(set(inv_f) - set(inv_i))
    only_interim = sorted(set(inv_i) - set(inv_f))
    differing = []
    identical = 0
    for rel in sorted(set(inv_f) & set(inv_i)):
        if inv_f[rel] != inv_i[rel]:
            differing.append({"rel": rel, "interim": inv_i[rel], "final": inv_f[rel]})
        else:
            identical += 1
    chk("diff.exactly_3_boot_pins_added",
        only_final == [p[0] for p in BOOT_PINS] and only_interim == [],
        f"only_final={only_final} only_interim={only_interim}")
    chk("diff.exactly_4_files_changed_3manifest_eboot",
        len(differing) == 4 and
        sorted(d["rel"] for d in differing) == sorted(MANIFEST_PATHS + ["eboot.bin"]) and
        identical == len(inv_f) - 3 - 4,
        f"differing={[d['rel'] for d in differing]} identical={identical}")

    # 10. Source/canonical-tree comparison (original-derived pins)
    src_boot = []
    for rel, wbytes, wsha in BOOT_PINS:
        p = cand / rel
        e = {"rel": rel, "exists": p.is_file(), "matches_pin": p.is_file() and p.stat().st_size == wbytes and sha256_file(p) == wsha}
        src_boot.append(e)
    tree_cmp = compare_tree_to_candidate(froot, cand)
    chk("source.boot_pins_equal_5ad3c14a_tree", all(e["matches_pin"] for e in src_boot),
        json.dumps([(e["rel"], e["matches_pin"]) for e in src_boot]))
    chk("source.extracted_tracked_files_identical_except_repo_manifest_drift",
        tree_cmp["content_different"] == 1 and
        tree_cmp["different_paths"] == ["analysis/video/prepared_movies_manifest.json"],
        f"present={tree_cmp['files_present_in_candidate']} equal={tree_cmp['byte_identical']} diff={tree_cmp['different_paths']}")

    # Advisory gaps (reported, not hidden)
    gaps = []
    if all(v == 0 for v in scan_elf["openh264_markers"].values() if True) or scan_elf["openh264_markers"].get("WelsCreateDecoder") == 0:
        gaps.append({
            "id": "OPENH264_DECODE_OFF",
            "detail": "ELF a1b86d9f / eboot 38ff5b9e contain 0 WelsCreateDecoder and 0 ISVCDecoder; "
                      "the decode hook factory returns null. Boot/title/boot-slice pass, but PS4 "
                      "movie/cut-in decode playback is non-functional in this canonical artifact "
                      "(peer agent-29 built OPENH264=ON ELF 8a3b199b; owner decision pending).",
            "markers": scan_elf["openh264_markers"],
        })
    gaps.append({
        "id": "REPO_MANIFEST_DRIFT",
        "detail": "canonical source tree 5ad3c14a still commits analysis/video/prepared_movies_manifest.json "
                  "sha 1df0c144 (165,744 B action policy) while the PKG payload carries uniform720 370f53cf "
                  "(292,017 B). 179/180 tracked extracted files match; only this manifest differs and the "
                  "packaged copy is the verified one.",
    })
    gaps.append({
        "id": "CONSOLE_PS4_TEST_PENDING",
        "detail": "No PS4 hardware console is attached to the fleet; the crash fix is verified on host "
                  "(executed boot slice + payload pins on live-downloaded bytes). Console boot/title/GNM "
                  "first-light remains PENDING and must be confirmed by a user/console test of the final PKG.",
    })

    required_fail = [c for c in checks if not c["ok"]]
    summary = {
        "verdict": "PASS" if not required_fail else "FAIL",
        "required_checks": len(checks),
        "required_passed": len(checks) - len(required_fail),
        "required_failed": len(required_fail),
        "failed_ids": [c["id"] for c in required_fail],
        "advisory_gap_ids": [g["id"] for g in gaps],
    }

    evidence = {
        "schema": SCHEMA,
        "tool": TOOL,
        "generated_utc": utc_now(),
        "host": {"python": sys.version.split()[0], "platform": sys.platform},
        "inputs": {
            "final_pkg": str(fp), "interim_pkg": str(ip),
            "final_root": str(froot), "interim_root": str(iroot),
            "elf": str(elf_path), "candidate_tree": str(cand),
            "boot_slice_exe": str(exe),
        },
        "pkg_files": {"final": f_file, "interim": i_file},
        "pkgtool": {"final": pt_f, "interim": pt_i},
        "extracted": {
            "final": {"files": len(inv_f), "bytes": bytes_f},
            "interim": {"files": len(inv_i), "bytes": bytes_i},
        },
        "boot_pins": {"final": boot_final, "interim": boot_interim},
        "movie_manifests": {
            "final_copies": man_final, "interim_copies": man_interim,
            "final_semantics": man_sem_final, "interim_semantics": man_sem_interim,
            "final_movies_vs_manifest": movies_final,
            "interim_movies_vs_manifest": movies_interim,
        },
        "shaders": {"final": fsh, "interim": ish,
                    "validate_sb_rc": val.returncode,
                    "validate_sb_lines": val.stdout.strip().splitlines()},
        "eboot_and_elf": {"elf": scan_elf, "eboot_final": scan_f, "eboot_interim": scan_i},
        "boot_slice": {
            "final": {"rc": bs_final["rc"], "parsed": bs_final["parsed"], "cmd": bs_final["cmd"]},
            "interim": {"rc": bs_interim["rc"], "parsed": bs_interim["parsed"], "cmd": bs_interim["cmd"]},
            "negative_control_minus_3_boot_pins": {
                "rc": bs_neg["rc"], "parsed": bs_neg["parsed"], "cmd": bs_neg["cmd"],
                "clone": neg_clone},
            "golden": {"path": str(golden_path), "keys": golden_keys, "match": golden_match},
        },
        "differential_final_vs_interim": {
            "only_final": [{"rel": r, "bytes": inv_f[r]["bytes"], "sha256": inv_f[r]["sha256"]} for r in only_final],
            "only_interim": only_interim,
            "identical_files": identical,
            "differing_files": differing,
        },
        "source_comparison": {
            "candidate_tree": str(cand),
            "boot_pins_in_tree": src_boot,
            "extracted_vs_tree": tree_cmp,
        },
        "checks": checks,
        "summary": summary,
        "advisory_gaps": gaps,
    }

    out_json = Path(args.json_out)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(evidence, indent=2, sort_keys=False) + "\n", encoding="utf-8")

    # Markdown summary
    md = []
    md.append("# p93 helper agent-18 - live-downloaded final vs interim crash-fix audit\n")
    md.append(f"- Generated: {evidence['generated_utc']}")
    md.append(f"- Tool: `{TOOL}`")
    md.append(f"- Verdict: **{summary['verdict']}** ({summary['required_passed']}/{summary['required_checks']} required checks passed)")
    md.append("")
    md.append("## Artifacts (freshly downloaded by this helper)\n")
    md.append("| Artifact | bytes | sha256 | md5 | magic |")
    md.append("|---|---:|---|---|---|")
    md.append(f"| final `{f_file['path_name']}` | {f_file['bytes']} | `{f_file['sha256']}` | `{f_file['md5']}` | `{f_file['magic']}` |")
    md.append(f"| interim `{i_file['path_name']}` | {i_file['bytes']} | `{i_file['sha256']}` | `{i_file['md5']}` | `{i_file['magic']}` |")
    md.append("")
    md.append("## Executed host boot slice (clean 5ad3c14a build)\n")
    md.append("| Extracted uroot | exit | ok | reached_title | phase | ticks | trace_hash | error |")
    md.append("|---|---:|---|---|---|---:|---|---|")
    for label, blk in (("final", bs_final), ("interim", bs_interim), ("final minus 3 boot pins", bs_neg)):
        kv = blk["parsed"]
        md.append(f"| {label} | {blk['rc']} | {kv.get('ok','')} | {kv.get('reached_title','')} | "
                  f"{kv.get('final_phase','')} | {kv.get('ticks','')} | `{kv.get('trace_hash','')}` | {kv.get('error','')} |")
    md.append("")
    md.append(f"- Committed golden `{golden_path}`: ok={golden_keys['ok']} ticks={golden_keys['ticks']} "
              f"trace_hash={golden_keys['trace_hash']} -> match={golden_match}")
    md.append("")
    md.append("## Differential final vs interim extracted payloads\n")
    md.append(f"- identical files: {identical}; only-in-final: {len(only_final)}; only-in-interim: {len(only_interim)}; differing: {len(differing)}")
    for d in differing:
        md.append(f"  - `{d['rel']}`: interim {d['interim']['bytes']} B `{d['interim']['sha256'][:16]}...` -> final {d['final']['bytes']} B `{d['final']['sha256'][:16]}...`")
    md.append("")
    md.append("## Checks\n")
    for c in checks:
        md.append(f"- [{'x' if c['ok'] else ' '}] `{c['id']}` {c['detail']}")
    md.append("")
    md.append("## Advisory residual gaps (not hidden)\n")
    for g in gaps:
        md.append(f"- **{g['id']}**: {g['detail']}")
    md.append("")
    Path(args.md_out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.md_out).write_text("\n".join(md) + "\n", encoding="utf-8")

    print(f"VERDICT={summary['verdict']} passed={summary['required_passed']}/{summary['required_checks']} failed={summary['failed_ids']}")
    return 0 if not required_fail else 1


if __name__ == "__main__":
    sys.exit(main())
