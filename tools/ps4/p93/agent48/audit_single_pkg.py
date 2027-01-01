#!/usr/bin/env python3
"""Independent audit of the canonical p93 final single-file PKG (ELF a1b86d9f).

Runs PkgTool.Core validate/listentries/extract, then audits the extracted
/app0 tree end-to-end: package/build-report truth, packaged fSELF eboot and
shader-dir hygiene, 3 boot pins, canonical uniform720 manifest (3 copies,
content digest, original-game inventory inputs, 85 movies in both dirs),
47 atlas pages, 101 UI layouts, 17 text tables, 7 shaders (validate_sb.py),
assets manifest + 10 packs, 313 TSV extras (source hashes when sources exist)
+ 7 shaders + manifest = 321 extras, and runtime-tree accounting.

Read-only on the package; writes evidence JSON + extracted inventory.
Artifact/package content verification only: PS4 console boot remains PENDING.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

# Canonical p93 final v2.1 candidate (owner decision 2027-01-01 00:27Z):
# origin/agent-1/help-p95 @ 5ad3c14a (p95 a900566a + p87) clean-shader ELF.
FINAL_ELF_SHA = "a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7"
FINAL_ELF_BYTES = 8561560
EXPECT_PKG_SHA = "c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755"
EXPECT_PKG_BYTES = 2784952320
SHADER_MANIFEST_SHA = "8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2"
EXPECT_MANIFEST_SHA = "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f"
EXPECT_MANIFEST_BYTES = 292017
EXPECT_PACK_DIGEST = "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa"
EXPECT_SFO_SHA = "f8b6ad254decbdbdddb9cf96baa23f2a96b72efa62ca31181c2f80a991a5925a"
EXPECT_MOVIES = 85
EXPECT_MOVIE_BYTES = 118386369
EXPECT_INPUT_BYTES = 484012981
EXPECT_EXTRAS = 321
EXPECT_EXTRAS_BYTES = 191388946
EXPECT_ATLAS_PAGES = 47
EXPECT_ATLAS_BYTES = 49283072
EXPECT_LAYOUTS = 101
EXPECT_TEXT_TABLES = 17
EXPECT_PACKS = 10
EXPECT_PACK_BYTES = 2444803422
EXPECT_MANIFEST_ENTRIES = 2681
EXPECT_LOOSE_ENTRIES = 85
PKG_MAGIC = "7f434e54"
FSELF_MAGIC = "4f153d1d"
HOST_TOKENS = (
    b"C:/", b"C:\\", b"D:/", b"Program Files", b"/Git/", b"\\Users\\",
    b"/Users/", b"AppData", b"OneDrive", b"dgps4-a", b"/c/",
)
CLEAN_SHADER_DIR = b"/app0/assets/shaders"
MANGLE_SHADER_DIR = b"C:/Program Files/Git/app0/assets/shaders"
SHADER_NAMES = (
    "clear.frag.sb",
    "dg_2d.frag.sb",
    "dg_2d.vert.sb",
    "dg_scene3d.frag.sb",
    "dg_scene3d.vert.sb",
    "tri_static.frag.sb",
    "tri_static.vert.sb",
)
BOOTS = {
    "analysis/gameplay/blueprint_probe.json": ("f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9", 119926),
    "analysis/gameplay/extracted/event_scripts/title.json": ("f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d", 8457),
    "analysis/video/video_inventory.json": ("a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817", 491557),
}
MANIFEST_COPIES = (
    "movies/prepared_movies_manifest.json",
    "assets/prepared_movies_manifest.json",
    "analysis/video/prepared_movies_manifest.json",
)


def sha256_file(path: Path, block: int = 8 * 1024 * 1024) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            b = fh.read(block)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def pkgtool_env() -> dict[str, str]:
    env = dict(os.environ)
    env["DOTNET_ROLL_FORWARD"] = "Major"
    env["DOTNET_SYSTEM_GLOBALIZATION_INVARIANT"] = "1"
    return env


def scan_elf_hygiene(data: bytes) -> dict:
    counts = {t.decode("latin1"): data.count(t) for t in HOST_TOKENS}
    occ = [m.start() for m in re.finditer(re.escape(CLEAN_SHADER_DIR), data)]
    wrapped = [
        i for i in occ
        if i > 0 and data[i - 1] == 0 and i + len(CLEAN_SHADER_DIR) < len(data)
        and data[i + len(CLEAN_SHADER_DIR)] == 0
    ]
    return {
        "bytes": len(data),
        "host_token_counts": counts,
        "host_token_total": sum(counts.values()),
        "shader_dir_occurrences": len(occ),
        "shader_dir_offsets": [hex(i) for i in occ],
        "shader_dir_nul_wrapped": len(wrapped),
        "mangled_shader_dir": data.count(MANGLE_SHADER_DIR),
        "app0_refs": data.count(b"/app0/"),
    }


def scan_eboot_hygiene(data: bytes) -> dict:
    """fSELF carries one create-fself build-path string in its metadata table
    (NUL-terminated `C:/.../drunken_goddess.elf`); it is not the shader dir.
    Verify the runtime shader string is the NUL-wrapped clean /app0 path and
    that no other host-path tokens exist outside that single metadata string.
    """
    basic = scan_elf_hygiene(data)
    c_slash = [m.start() for m in re.finditer(re.escape(b"C:/"), data)]
    meta_str = ""
    outside_total = None
    benign = False
    if len(c_slash) == 1:
        i = c_slash[0]
        start = data.rfind(b"\0", 0, i) + 1
        end = data.find(b"\0", i)
        if start >= 0 and end > i:
            raw = data[start:end]
            meta_str = raw.decode("latin1", "replace")
            outside = data[:start] + data[end:]
            outside_total = sum(outside.count(t) for t in HOST_TOKENS)
            benign = (
                meta_str.startswith("C:/dgps4-a")
                and meta_str.endswith("/drunken_goddess.elf")
                and outside_total == 0
            )
    return {
        **basic,
        "c_slash_occurrences": len(c_slash),
        "metadata_path_string": meta_str,
        "host_tokens_outside_metadata": outside_total,
        "metadata_path_benign": benign,
    }


def run_tool(exe: Path, args: list[str], log: Path, timeout: int = 2400) -> tuple[int, str]:
    proc = subprocess.run(
        [str(exe), *args], capture_output=True, text=True, encoding="utf-8",
        errors="replace", env=pkgtool_env(), timeout=timeout,
    )
    out = (proc.stdout or "") + (proc.stderr or "")
    log.write_text(out, encoding="utf-8")
    return proc.returncode, out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pkg", required=True)
    ap.add_argument("--work-dir", required=True)
    ap.add_argument("--toolbin", required=True)
    ap.add_argument("--elf", required=True)
    ap.add_argument("--repo", required=True)
    ap.add_argument("--tsv", required=True, help="313-line extra_files TSV")
    ap.add_argument("--json-out", required=True)
    ap.add_argument("--out-dir", required=True, help="build out dir with build-info.txt + package-report.json")
    ap.add_argument("--expect-pkg-sha256", default=EXPECT_PKG_SHA)
    ap.add_argument("--expect-pkg-bytes", type=int, default=EXPECT_PKG_BYTES)
    ap.add_argument("--expect-elf-sha256", default=FINAL_ELF_SHA)
    ap.add_argument("--expect-elf-bytes", type=int, default=FINAL_ELF_BYTES)
    ap.add_argument("--expect-manifest-sha256", default=EXPECT_MANIFEST_SHA)
    args = ap.parse_args()

    pkg = Path(args.pkg)
    work = Path(args.work_dir)
    toolbin = Path(args.toolbin)
    repo = Path(args.repo)
    out_dir = Path(args.out_dir)
    work.mkdir(parents=True, exist_ok=True)
    checks: list[dict] = []

    def add(cid: str, ok: bool, detail: str) -> bool:
        checks.append({"id": cid, "ok": bool(ok), "detail": detail})
        return bool(ok)

    # --- package identity ---
    size = pkg.stat().st_size
    digest = sha256_file(pkg)
    with pkg.open("rb") as fh:
        magic = fh.read(4).hex()
    add("pkg.identity", size == args.expect_pkg_bytes and digest == args.expect_pkg_sha256,
        f"bytes={size} sha256={digest} magic={magic} expected_bytes={args.expect_pkg_bytes} expected_sha256={args.expect_pkg_sha256}")
    add("pkg.magic", magic == PKG_MAGIC, f"magic={magic}")
    parts = sorted(p.name for p in pkg.parent.glob("*.part-*"))
    pkgs_in_dir = sorted(p.name for p in pkg.parent.glob("*.pkg"))
    add("pkg.single_file", not parts and pkgs_in_dir == [pkg.name],
        f"split_parts={parts} pkgs_in_out_dir={pkgs_in_dir} (PS4_SPLIT_RELEASE=0)")

    # --- ELF anchor + hygiene ---
    elf = Path(args.elf)
    elf_exists = elf.is_file()
    elf_size = elf.stat().st_size if elf_exists else None
    elf_sha = sha256_file(elf) if elf_exists else "MISSING"
    add("elf.anchor", elf_exists and elf_size == args.expect_elf_bytes and elf_sha == args.expect_elf_sha256,
        f"file={elf} bytes={elf_size} sha256={elf_sha} expected={args.expect_elf_sha256}/{args.expect_elf_bytes}")
    elf_hyg = scan_elf_hygiene(elf.read_bytes()) if elf_exists else {}
    add("elf.hygiene",
        bool(elf_hyg) and elf_hyg["host_token_total"] == 0 and elf_hyg["shader_dir_occurrences"] == 1
        and elf_hyg["shader_dir_nul_wrapped"] == 1 and elf_hyg["mangled_shader_dir"] == 0,
        f"host_tokens={elf_hyg.get('host_token_total')} shader_dir={elf_hyg.get('shader_dir_offsets')} "
        f"nul_wrapped={elf_hyg.get('shader_dir_nul_wrapped')} mangled={elf_hyg.get('mangled_shader_dir')} "
        f"app0_refs={elf_hyg.get('app0_refs')}")

    # --- build metadata (out dir) ---
    bi: dict[str, str] = {}
    report: dict = {}
    bip = out_dir / "build-info.txt"
    if bip.is_file():
        for line in bip.read_text(encoding="utf-8", errors="replace").splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                bi[k.strip()] = v.strip()
    rp = out_dir / "package-report.json"
    if rp.is_file():
        try:
            report = json.loads(rp.read_text(encoding="utf-8"))
        except Exception:
            report = {}
    rep_pkg = report.get("package", {}) if isinstance(report.get("package"), dict) else {}
    report_ok = bool(report) and bool(bi)
    add("out.report_core",
        report_ok and report.get("status") == "ok" and report.get("mode") == "full"
        and report.get("dry_run") is False and report.get("extra_asset_file_count") == EXPECT_EXTRAS
        and rep_pkg.get("sha256") == digest and rep_pkg.get("bytes") == size
        and rep_pkg.get("magic") == PKG_MAGIC,
        f"report_present={bool(report)} build_info_present={bool(bi)} status={report.get('status')} "
        f"mode={report.get('mode')} dry_run={report.get('dry_run')} extra_count={report.get('extra_asset_file_count')} "
        f"pkg_sha_match={rep_pkg.get('sha256') == digest} pkg_bytes={rep_pkg.get('bytes')}")

    rep_val = report.get("validation", {}) if isinstance(report.get("validation"), dict) else {}
    rep_pv = rep_val.get("pkg_validate", {}) if isinstance(rep_val.get("pkg_validate"), dict) else {}
    rep_pl = rep_val.get("pkg_listentries", {}) if isinstance(rep_val.get("pkg_listentries"), dict) else {}
    rep_px = rep_val.get("pkg_extract", {}) if isinstance(rep_val.get("pkg_extract"), dict) else {}
    rep_bud = rep_val.get("budget", {}) if isinstance(rep_val.get("budget"), dict) else {}
    rep_bm = rep_val.get("bundle_manifest", {}) if isinstance(rep_val.get("bundle_manifest"), dict) else {}
    rep_stg = report.get("staging", {}) if isinstance(report.get("staging"), dict) else {}
    add("out.report_tools",
        rep_pv.get("exit_code") == 0 and rep_pv.get("fail_checks") == 0 and rep_pv.get("ok_checks") == 28
        and rep_pv.get("ok_types") == {"Hash": 25, "Limit": 1, "Signature": 2}
        and rep_pl.get("entries") == 14 and rep_pl.get("has_param_sfo") is True
        and rep_pl.get("has_icon0_png") is True,
        f"pkg_validate={rep_pv} pkg_listentries={rep_pl}")

    extract_summary = {k: rep_px.get(k) for k in ("exit_code", "checked_files", "matched_files")}
    add("out.report_validation",
        rep_px.get("exit_code") == 0 and rep_px.get("checked_files") == 421
        and rep_px.get("matched_files") == 421 and rep_px.get("mismatches") == []
        and rep_bud.get("compliant") is True and rep_bud.get("total_bytes") == 2563189791
        and rep_bud.get("budget_bytes") == 2684354560 and rep_bud.get("headroom_bytes") == 121164769
        and rep_bm.get("exit_code") == 0 and rep_bm.get("verify_payloads") is True
        and rep_val.get("reference_verified") is True
        and rep_stg.get("file_count") == 423 and rep_stg.get("extra_asset_file_count") == EXPECT_EXTRAS
        and rep_stg.get("extra_asset_total_bytes") == EXPECT_EXTRAS_BYTES,
        f"extract={extract_summary} "
        f"budget={rep_bud} bundle_manifest_exit={rep_bm.get('exit_code')} "
        f"reference_verified={rep_val.get('reference_verified')} staging_files={rep_stg.get('file_count')} "
        f"extra_bytes={rep_stg.get('extra_asset_total_bytes')}")

    app = report.get("app", {}) if isinstance(report.get("app"), dict) else {}
    app_elf = app.get("elf", {}) if isinstance(app.get("elf"), dict) else {}
    app_eb = app.get("eboot", {}) if isinstance(app.get("eboot"), dict) else {}
    raw_fs = app.get("fself")
    fs_status = raw_fs.get("status") if isinstance(raw_fs, dict) else raw_fs
    add("out.report_elf",
        app_elf.get("sha256") == args.expect_elf_sha256 and app_elf.get("bytes") == args.expect_elf_bytes
        and bi.get("elf_sha256") == args.expect_elf_sha256 and bi.get("elf_bytes") == str(args.expect_elf_bytes)
        and app_elf.get("magic") == "7f454c46"
        and app_eb.get("magic") == FSELF_MAGIC and fs_status == "created-from-elf",
        f"report_elf={app_elf.get('sha256')}/{app_elf.get('bytes')} "
        f"build_info_elf={bi.get('elf_sha256')}/{bi.get('elf_bytes')} "
        f"report_eboot={app_eb.get('sha256')}/{app_eb.get('bytes')} fself={raw_fs}")
    eboot_expect_sha = app_eb.get("sha256") or bi.get("eboot_sha256")
    eboot_expect_bytes = app_eb.get("bytes") or (int(bi["eboot_bytes"]) if bi.get("eboot_bytes", "").isdigit() else None)
    eboot_meta_consistent = (
        bool(eboot_expect_sha) and eboot_expect_bytes is not None
        and bi.get("eboot_sha256") == eboot_expect_sha and bi.get("eboot_bytes") == str(eboot_expect_bytes)
        and bi.get("app_eboot_sha256") == eboot_expect_sha
    )

    sfo = rep_pkg.get("sfo", {}) if isinstance(rep_pkg.get("sfo"), dict) else {}
    sfo_fields = sfo.get("fields", {}) if isinstance(sfo.get("fields"), dict) else {}
    sfo_text = json.dumps(sfo_fields).upper()
    add("out.report_sfo",
        sfo_fields.get("TITLE") == "Drunken Goddess Reflux"
        and sfo_fields.get("TITLE_ID") == "DGOD00001"
        and sfo_fields.get("CONTENT_ID") == "IV0000-DGOD00001_00-DRUNKENGODDESS00"
        and sfo_fields.get("APP_VER") == "1.00" and sfo_fields.get("VERSION") == "1.00"
        and sfo_fields.get("CATEGORY") == "gd" and sfo.get("sha256") == EXPECT_SFO_SHA
        and not any(tok in sfo_text for tok in ("TEST", "INCOMPLETE", "INTERIM", "PLACEHOLDER")),
        f"fields={sfo_fields} sha256={sfo.get('sha256')}")

    add("out.build_info",
        bi.get("packaging") == "ok" and bi.get("split_release") == "0" and bi.get("split_chunk_bytes") == "1992294400"
        and bi.get("pkg_name") == pkg.name and bi.get("pkg_sha256") == digest and bi.get("pkg_bytes") == str(size)
        and bi.get("pkg_magic") == PKG_MAGIC and bi.get("pkg_report_sha256") == digest
        and bi.get("extra_file_count") == str(EXPECT_EXTRAS) and bi.get("extra_file_list_count") == "313"
        and bi.get("prepared_movies_manifest_sha256") == args.expect_manifest_sha256
        and bi.get("extra_asset_file_count") == str(EXPECT_EXTRAS)
        and bi.get("extra_asset_total_bytes") == str(EXPECT_EXTRAS_BYTES)
        and bi.get("render_ps4_gnm") == "ON" and bi.get("package_mode") == "full" and bi.get("package_dry_run") == "0"
        and eboot_meta_consistent,
        f"packaging={bi.get('packaging')} split={bi.get('split_release')} extra={bi.get('extra_file_count')} "
        f"list={bi.get('extra_file_list_count')} manifest={bi.get('prepared_movies_manifest_sha256')} "
        f"pkg_match={bi.get('pkg_sha256') == digest} eboot={bi.get('eboot_sha256')} "
        f"eboot_meta_consistent={eboot_meta_consistent}")

    add("out.build_info_bundle",
        bi.get("bundle_build_id") == "game-bundle-v2"
        and bi.get("bundle_manifest_sha256") == "e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953"
        and bi.get("bundle_packs") == "10" and bi.get("bundle_entries") == "2681"
        and bi.get("bundle_loose_entries") == "85" and bi.get("bundle_loose_hashes_verified") == "85"
        and bi.get("bundle_pack_bytes") == str(EXPECT_PACK_BYTES)
        and bi.get("bundle_loose_bytes") == str(EXPECT_MOVIE_BYTES)
        and bi.get("bundle_total_bytes") == "2563189791"
        and bi.get("bundle_budget_bytes") == "2684354560"
        and bi.get("bundle_budget_headroom") == "121164769"
        and bi.get("bundle_budget_compliant") == "true"
        and bi.get("bundle_reference_verified") == "true"
        and bi.get("bundle_reference_label") == "bundle-uniform720-v2",
        f"manifest={bi.get('bundle_manifest_sha256')} packs={bi.get('bundle_packs')} entries={bi.get('bundle_entries')} "
        f"pack_bytes={bi.get('bundle_pack_bytes')} loose_bytes={bi.get('bundle_loose_bytes')} "
        f"total_bytes={bi.get('bundle_total_bytes')} budget_compliant={bi.get('bundle_budget_compliant')} "
        f"label={bi.get('bundle_reference_label')}")

    add("out.build_info_extract",
        bi.get("pkg_validate_ok_checks") == "28" and bi.get("pkg_validate_fail_checks") == "0"
        and bi.get("pkg_listentries_entries") == "14"
        and bi.get("pkg_extract_checked_files") == "421" and bi.get("pkg_extract_matched_files") == "421"
        and bi.get("app_fself") == "created-from-elf" and bi.get("report_status") == "ok",
        f"validate={bi.get('pkg_validate_ok_checks')}/{bi.get('pkg_validate_fail_checks')} "
        f"listentries={bi.get('pkg_listentries_entries')} extract={bi.get('pkg_extract_checked_files')}/"
        f"{bi.get('pkg_extract_matched_files')} fself={bi.get('app_fself')} report_status={bi.get('report_status')}")

    # --- PkgTool ---
    pkgtool = toolbin / "PkgTool.Core.exe"
    add("pkgtool.present", pkgtool.is_file(), str(pkgtool))
    rc, out = run_tool(pkgtool, ["pkg_validate", str(pkg)], work / "pkg_validate.log")
    ok_n = len(re.findall(r"\[OK\]", out))
    fail_n = len(re.findall(r"\[FAIL\]", out))
    types: dict[str, int] = {}
    for m in re.finditer(r"\[OK\]\s*\(([^)]+)\)", out):
        types[m.group(1)] = types.get(m.group(1), 0) + 1
    add("pkgtool.validate", rc == 0 and ok_n == 28 and fail_n == 0 and types == {"Limit": 1, "Hash": 25, "Signature": 2},
        f"rc={rc} ok={ok_n} fail={fail_n} types={types}")

    rc, out = run_tool(pkgtool, ["pkg_listentries", str(pkg)], work / "pkg_listentries.log")
    entries_n = len(re.findall(r"^\s*0x[0-9A-Fa-f]+\s+0x[0-9A-Fa-f]+\s+[0-9A-Fa-f]{8}\s+\d+", out, re.M))
    add("pkgtool.listentries", rc == 0 and "PARAM_SFO" in out and "ICON0_PNG" in out and entries_n == 14,
        f"rc={rc} parsed_entries={entries_n} has_PARAM_SFO={'PARAM_SFO' in out} has_ICON0_PNG={'ICON0_PNG' in out}")
    (work / "pkg_listentries.raw.txt").write_text(out, encoding="utf-8")

    extract_dir = work / "extract_a48"
    if extract_dir.exists():
        shutil.rmtree(extract_dir)
    rc, out = run_tool(pkgtool, ["pkg_extract", "--verbose", str(pkg), str(extract_dir)], work / "pkg_extract.log")
    uroot = extract_dir / "uroot"
    if not uroot.is_dir() and (extract_dir / "eboot.bin").is_file():
        uroot = extract_dir
    add("pkgtool.extract", rc == 0 and uroot.is_dir(), f"rc={rc} root={uroot} exists={uroot.is_dir()}")
    if not uroot.is_dir():
        json.dump({"checks": checks, "verdict": "FAIL"}, Path(args.json_out).open("w", encoding="utf-8"), indent=1)
        return 2
    add("extract.layout", sorted(p.name for p in extract_dir.iterdir()) == ["uroot"],
        f"extract_dir_top_level={sorted(p.name for p in extract_dir.iterdir())} "
        f"(PARAM_SFO/ICON0_PNG are PKG header entries listed by pkg_listentries)")

    # --- full extracted file inventory ---
    inv: dict[str, dict] = {}
    for p in sorted(uroot.rglob("*")):
        if p.is_file():
            rel = p.relative_to(uroot).as_posix()
            inv[rel] = {"bytes": p.stat().st_size, "sha256": sha256_file(p)}
    add("extract.file_count",
        len(inv) == 422 and "sce_sys/keystone" in inv
        and "sce_sys/param.sfo" not in inv and "sce_sys/icon0.png" not in inv,
        f"files={len(inv)} keystone_present={'sce_sys/keystone' in inv} "
        f"(423 stage files - 2 header entries + extracted keystone = 422)")

    # --- packaged eboot fSELF + hygiene ---
    eb = inv.get("eboot.bin")
    eb_head = (uroot / "eboot.bin").open("rb").read(4).hex() if (uroot / "eboot.bin").is_file() else ""
    add("eboot.fself",
        eb is not None and eboot_meta_consistent and eb["sha256"] == eboot_expect_sha
        and eb["bytes"] == eboot_expect_bytes and eb_head == FSELF_MAGIC,
        f"bytes={eb['bytes'] if eb else None} sha256={eb['sha256'] if eb else None} magic={eb_head} "
        f"expected={eboot_expect_sha}/{eboot_expect_bytes}")
    if (uroot / "eboot.bin").is_file():
        eb_hyg = scan_eboot_hygiene((uroot / "eboot.bin").read_bytes())
        add("eboot.hygiene",
            eb_hyg["mangled_shader_dir"] == 0 and eb_hyg["shader_dir_occurrences"] == 1
            and eb_hyg["shader_dir_nul_wrapped"] == 1 and eb_hyg["metadata_path_benign"],
            f"host_tokens_total={eb_hyg['host_token_total']} host_token_counts={eb_hyg['host_token_counts']} "
            f"metadata_path_benign={eb_hyg['metadata_path_benign']} metadata_path={eb_hyg['metadata_path_string']} "
            f"outside_metadata_tokens={eb_hyg['host_tokens_outside_metadata']} "
            f"shader_dir={eb_hyg['shader_dir_offsets']} nul_wrapped={eb_hyg['shader_dir_nul_wrapped']} "
            f"mangled={eb_hyg['mangled_shader_dir']} app0_refs={eb_hyg['app0_refs']}")

    # --- boot files ---
    for rel, (want_sha, want_bytes) in BOOTS.items():
        rec = inv.get(rel)
        add(f"boot.{rel}", rec is not None and rec["sha256"] == want_sha and rec["bytes"] == want_bytes,
            f"exists={rec is not None} bytes={rec['bytes'] if rec else None} "
            f"sha256={rec['sha256'] if rec else None}")

    # --- manifest copies + movie payloads ---
    copies = {rel: inv.get(rel) for rel in MANIFEST_COPIES}
    add("manifest.copies",
        all(c is not None and c["sha256"] == args.expect_manifest_sha256
            and c["bytes"] == EXPECT_MANIFEST_BYTES for c in copies.values()),
        json.dumps({k: (v["sha256"][:12] + "/" + str(v["bytes"])) if v else None for k, v in copies.items()})
        + f" expected={args.expect_manifest_sha256}")
    man = json.loads((uroot / MANIFEST_COPIES[0]).read_text(encoding="utf-8"))
    vids = man.get("videos", [])
    add("manifest.schema",
        man.get("schema") == "dgps4.prepared-movies.v1" and man.get("policy") == "uniform720"
        and len(vids) == EXPECT_MOVIES,
        f"schema={man.get('schema')} policy={man.get('policy')} videos={len(vids)}")
    ms = man.get("summary", {}) if isinstance(man.get("summary"), dict) else {}
    add("manifest.summary",
        ms.get("inputs") == 85 and ms.get("outputs") == 85 and ms.get("passed") == 85 and ms.get("failed") == 0
        and ms.get("actions") == {"transcode": 85} and ms.get("escalated") == 0
        and ms.get("input_audio_tracks") == 84 and ms.get("input_bytes") == EXPECT_INPUT_BYTES
        and ms.get("output_bytes") == EXPECT_MOVIE_BYTES
        and ms.get("output_resolutions") == {"1280x720": 85}
        and ms.get("output_video_profiles") == {"High@L4.0": 85}
        and ms.get("checks") == {
            "probe_ok": 85, "faststart_ok": 85, "decode_ok": 85, "frames_ok": 85,
            "fps_ok": 85, "duration_ok": 85, "audio_ok": 85, "no_ctts_ok": 85,
        },
        json.dumps(ms)[:420])

    vinv = json.loads((uroot / "analysis/video/video_inventory.json").read_text(encoding="utf-8"))
    inv_movies = vinv.get("movies", []) if isinstance(vinv.get("movies"), list) else []
    by_path = {m.get("pak_path_relative_to_mount"): m for m in inv_movies if isinstance(m, dict)}
    inv_bad: list[str] = []
    inv_matched = 0
    inv_bytes = 0
    for v in vids:
        inp = v.get("input", {}) if isinstance(v.get("input"), dict) else {}
        src = v.get("source_relpath")
        i = by_path.get(src)
        if i is None:
            inv_bad.append(f"missing {v.get('index')} {src}")
            continue
        inv_bytes += int(i.get("data_size", 0))
        if i.get("data_size") != inp.get("bytes") or i.get("sha256") != inp.get("sha256"):
            inv_bad.append(f"diff {v.get('index')} {src}")
        else:
            inv_matched += 1
    add("manifest.original_inputs",
        len(inv_movies) == 85 and vinv.get("summary", {}).get("movie_count") == 85
        and vinv.get("summary", {}).get("all_mp4_entries_in_pak") is True
        and inv_matched == 85 and not inv_bad and inv_bytes == EXPECT_INPUT_BYTES
        and vinv.get("summary", {}).get("total_bytes") == EXPECT_INPUT_BYTES,
        f"inventory_movies={len(inv_movies)} matched={inv_matched} bad={inv_bad[:3]} "
        f"inventory_total_bytes={inv_bytes} summary_total={vinv.get('summary', {}).get('total_bytes')}")

    bad: list[str] = []
    referenced: set[str] = set()
    digest_lines: list[str] = []
    total_bytes = 0
    bad_uniform: list[str] = []
    for pos, v in enumerate(vids):
        out_rel = v.get("output_relpath", "")
        outd = v.get("output", {}) if isinstance(v.get("output"), dict) else {}
        name = out_rel[len("movies/"):] if out_rel.startswith("movies/") else ""
        if not name or "/" in name or out_rel != f"movies/movie_{pos:02d}.mp4" or v.get("index") != pos:
            bad.append(f"bad rel/index {v.get('index')}/{out_rel}")
            continue
        referenced.add(name)
        for rel in (out_rel, f"assets/video/{name}"):
            r = inv.get(rel)
            if r is None or r["bytes"] != outd.get("bytes") or r["sha256"] != outd.get("sha256"):
                bad.append(rel)
        if v.get("app0_path") != "/app0/" + out_rel:
            bad.append(f"app0 {name}")
        if not (v.get("ok") is True and v.get("errors") == [] and v.get("action") == "transcode"
                and outd.get("width") == 1280 and outd.get("height") == 720
                and outd.get("video_codec") == "h264" and outd.get("profile") == "High"
                and outd.get("level") == 40 and outd.get("pix_fmt") == "yuv420p"
                and outd.get("faststart") is True):
            bad_uniform.append(str(v.get("index")))
        total_bytes += int(outd.get("bytes", 0))
        digest_lines.append(
            f"{v.get('index')}\t{v.get('action')}\t{(v.get('input') or {}).get('sha256')}\t"
            f"{outd.get('sha256')}\t{outd.get('bytes')}\n"
        )
    add("movies.files",
        len(vids) == EXPECT_MOVIES and not bad and len(referenced) == EXPECT_MOVIES
        and total_bytes == EXPECT_MOVIE_BYTES,
        f"videos={len(vids)} bad={len(bad)} {bad[:5]} total_bytes={total_bytes}")
    add("movies.uniform720", not bad_uniform and len(vids) == EXPECT_MOVIES,
        f"bad_uniform720={bad_uniform[:8]} count={len(vids)} policy=1280x720 High@L4.0 yuv420p h264 faststart")
    mp4s_movies = sorted(k[len("movies/"):] for k in inv if k.startswith("movies/") and k.endswith(".mp4"))
    mp4s_assets = sorted(k[len("assets/video/"):] for k in inv if k.startswith("assets/video/") and k.endswith(".mp4"))
    add("movies.dirs",
        len(mp4s_movies) == 85 and len(mp4s_assets) == 85
        and set(mp4s_movies) == set(mp4s_assets) == {f"movie_{i:02d}.mp4" for i in range(85)},
        f"movies_dir={len(mp4s_movies)} assets_video={len(mp4s_assets)} "
        f"names_match={set(mp4s_movies) == set(mp4s_assets)}")
    rec_recipe = ms.get("pack_digest_recipe", "")
    if digest_lines:
        sha = hashlib.sha256("".join(digest_lines).encode("ascii")).hexdigest()
        add("manifest.pack_digest",
            sha == EXPECT_PACK_DIGEST and ms.get("pack_digest_sha256") == EXPECT_PACK_DIGEST,
            f"recomputed={sha} manifest={ms.get('pack_digest_sha256')} recipe={rec_recipe[:96]}")

    # --- font atlas ---
    atlas = json.loads((uroot / "analysis/fonts/font_atlas_manifest.json").read_text(encoding="utf-8"))
    pages = atlas.get("pages", [])
    bad_atlas: list[str] = []
    atlas_bytes = 0
    for pg in pages:
        fp = inv.get("analysis/fonts/atlas/" + str(pg.get("file")))
        if fp is None or fp["bytes"] != pg.get("bytes") or fp["sha256"] != pg.get("sha256"):
            bad_atlas.append(str(pg.get("file")))
        else:
            atlas_bytes += fp["bytes"]
    add("atlas.pages",
        len(pages) == EXPECT_ATLAS_PAGES and not bad_atlas and atlas_bytes == EXPECT_ATLAS_BYTES,
        f"pages={len(pages)} bad={bad_atlas[:5]} bytes={atlas_bytes}")

    # --- UI layouts and text tables ---
    idx = json.loads((uroot / "analysis/ui/layouts/index.json").read_text(encoding="utf-8"))
    pkgs = idx.get("packages", [])
    miss_ui = []
    for pkgrec in pkgs:
        rel = pkgrec.get("widget_output") if isinstance(pkgrec, dict) else None
        rec = inv.get("analysis/ui/layouts/" + rel) if isinstance(rel, str) else None
        if rec is None or rec["bytes"] == 0:
            miss_ui.append(rel)
    add("ui.layouts", len(pkgs) == EXPECT_LAYOUTS and not miss_ui,
        f"packages={len(pkgs)} missing={miss_ui[:5]}")
    ui_runtime_ok = all(
        inv.get(k) is not None and inv[k]["bytes"] > 0
        for k in (
            "analysis/ui/runtime/ui_texture_index.json",
            "analysis/ui/runtime/p18_flow_bindings.json",
            "analysis/ui/layouts/screens.json",
            "analysis/ui/widget_inventory.json",
        )
    )
    add("ui.runtime_files", ui_runtime_ok, "screens/widget_inventory/ui_texture_index/p18_flow_bindings")

    tidx = json.loads((uroot / "analysis/gameplay/extracted/text/index.json").read_text(encoding="utf-8"))
    tables = tidx.get("tables", [])
    miss_t = [
        t.get("file") for t in tables
        if inv.get("analysis/gameplay/extracted/text/" + Path(str(t.get("file"))).name) is None
    ]
    add("text.tables", len(tables) == EXPECT_TEXT_TABLES and not miss_t,
        f"tables={len(tables)} missing={miss_t[:5]}")

    # --- shaders ---
    present_shaders = sorted(k[len("assets/shaders/"):] for k in inv if k.startswith("assets/shaders/") and k.endswith(".sb"))
    add("shaders.present", tuple(present_shaders) == SHADER_NAMES, f"present={present_shaders}")
    validate_sb = repo / "scripts/ps4/opengnm/validate_sb.py"
    sb_manifest = work / "shader_manifest_a48.json"
    if sb_manifest.exists():
        sb_manifest.unlink()
    proc = subprocess.run(
        [sys.executable, str(validate_sb), "--sb-dir", str(uroot / "assets/shaders"),
         "--target", "base", "--manifest", str(sb_manifest)],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180,
    )
    (work / "validate_sb.log").write_text((proc.stdout or "") + (proc.stderr or ""), encoding="utf-8")
    sb_sha = sha256_file(sb_manifest) if sb_manifest.is_file() else ""
    add("shaders.validate_sb", proc.returncode == 0 and sb_sha == SHADER_MANIFEST_SHA,
        f"rc={proc.returncode} manifest_sha256={sb_sha}")

    # --- assets manifest + packs ---
    am = json.loads((uroot / "assets/manifest.json").read_text(encoding="utf-8"))
    packs = am.get("packs", [])
    bad_packs = []
    pack_bytes = 0
    for pk in packs:
        rel = "assets/" + str(pk.get("path"))
        rec = inv.get(rel)
        if rec is None or rec["bytes"] != pk.get("bytes") or rec["sha256"] != pk.get("sha256"):
            bad_packs.append(rel)
        else:
            pack_bytes += rec["bytes"]
    add("assets.packs",
        am.get("schema") == "dg.asset-manifest/1" and len(packs) == EXPECT_PACKS
        and not bad_packs and pack_bytes == EXPECT_PACK_BYTES,
        f"packs={len(packs)} bad={bad_packs} pack_bytes={pack_bytes}")
    entries = am.get("entries", [])
    loose = [e for e in entries if e.get("storage") != "pack"]
    bad_loose = []
    loose_bytes = 0
    for e in loose:
        rel = "assets/" + str(e.get("path"))
        rec = inv.get(rel)
        want_sha = e.get("sha256") or e.get("raw_sha256")
        sz = e.get("size") if e.get("size") is not None else e.get("raw_size")
        loose_bytes += int(sz or 0)
        if rec is None or (sz is not None and rec["bytes"] != sz) or (want_sha and rec["sha256"] != want_sha):
            bad_loose.append(rel)
    add("assets.manifest_entries",
        len(entries) == EXPECT_MANIFEST_ENTRIES and len(loose) == EXPECT_LOOSE_ENTRIES
        and not bad_loose and loose_bytes == EXPECT_MOVIE_BYTES,
        f"entries={len(entries)} loose={len(loose)} bad_loose={bad_loose[:5]} loose_bytes={loose_bytes}")

    # --- 313 TSV + 7 shaders + manifest = 321 extras ---
    tsv_rows = []
    for line in Path(args.tsv).read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        src, dst = line.split("\t", 1)
        tsv_rows.append((src.strip(), dst.strip()))
    missing_tsv = [dst for _, dst in tsv_rows if dst not in inv]
    add("extras.tsv313",
        len(tsv_rows) == 313 and len({dst for _, dst in tsv_rows}) == 313 and not missing_tsv,
        f"tsv_rows={len(tsv_rows)} unique_dst={len({dst for _, dst in tsv_rows})} missing={missing_tsv[:5]}")
    src_missing = []
    src_bad = []
    src_checked = 0
    for src, dst in tsv_rows:
        sp = Path(src)
        if not sp.is_file():
            src_missing.append(dst)
            continue
        rec = inv.get(dst)
        if rec is None or rec["sha256"] != sha256_file(sp) or rec["bytes"] != sp.stat().st_size:
            src_bad.append(dst)
        else:
            src_checked += 1
    add("extras.tsv_source_hashes",
        len(tsv_rows) == 313 and src_checked == 313 and not src_missing and not src_bad,
        f"checked_match={src_checked}/313 source_missing={len(src_missing)} {src_missing[:3]} "
        f"hash_mismatch={len(src_bad)} {src_bad[:3]}")
    shader_set = {f"assets/shaders/{n}" for n in SHADER_NAMES}
    extras_set = {dst for _, dst in tsv_rows} | shader_set | {"assets/prepared_movies_manifest.json"}
    extras_bytes = sum(inv[r]["bytes"] for r in extras_set if r in inv)
    add("extras.count321",
        len(extras_set) == EXPECT_EXTRAS and all(r in inv for r in extras_set)
        and extras_bytes == EXPECT_EXTRAS_BYTES,
        f"extras={len(extras_set)} missing={sorted(r for r in extras_set if r not in inv)[:5]} "
        f"bytes={extras_bytes}")
    app_files = {"eboot.bin", "sce_sys/about/right.sprx", "sce_module/libSceFios2.prx", "sce_module/libc.prx"}
    others = sorted(set(inv) - extras_set - app_files - {"sce_sys/keystone"})
    add("extras.others",
        set(app_files).issubset(set(inv)) and len(extras_set) == EXPECT_EXTRAS and len(others) == 96
        and len(extras_set) + len(others) + len(app_files) + 1 == len(inv),
        f"extras={len(extras_set)} app_files={len(app_files)} runtime_tree_files={len(others)} "
        f"keystone=1 total={len(inv)}")

    # --- summary ---
    failed = [c["id"] for c in checks if not c["ok"]]
    result = {
        "schema": "dgps4.p93.agent48-single-pkg-audit/2",
        "pkg": {"path": str(pkg), "bytes": size, "sha256": digest, "magic": magic,
                "expected_bytes": args.expect_pkg_bytes, "expected_sha256": args.expect_pkg_sha256},
        "elf": {"path": str(elf), "bytes": elf_size, "sha256": elf_sha,
                "expected_bytes": args.expect_elf_bytes, "expected_sha256": args.expect_elf_sha256,
                "hygiene": elf_hyg},
        "out_dir": str(out_dir),
        "eboot": {"sha256": eboot_expect_sha, "bytes": eboot_expect_bytes},
        "extract_root": str(uroot),
        "extract_file_count": len(inv),
        "extract_total_bytes": sum(r["bytes"] for r in inv.values()),
        "extras_count": len(extras_set),
        "extras_total_bytes": extras_bytes,
        "runtime_other_count": len(others),
        "movie_total_bytes": total_bytes,
        "movie_inputs_matched": inv_matched,
        "atlas_total_bytes": atlas_bytes,
        "pack_total_bytes": pack_bytes,
        "manifest_entries": len(entries),
        "checks": checks,
        "failed": failed,
        "verdict": "PASS" if not failed else "FAIL",
        "note": "Artifact/package-content verification only; PS4 console boot remains PENDING.",
    }
    Path(args.json_out).write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    (work / "extract_inventory.json").write_text(json.dumps(inv, indent=1) + "\n", encoding="utf-8")
    for c in checks:
        print(f"[{'PASS' if c['ok'] else 'FAIL'}] {c['id']} :: {c['detail']}")
    print(f"SUMMARY total={len(checks)} failed={len(failed)} verdict={result['verdict']} "
          f"files={len(inv)} bytes={result['extract_total_bytes']}")
    return 0 if not failed else 2


if __name__ == "__main__":
    raise SystemExit(main())
