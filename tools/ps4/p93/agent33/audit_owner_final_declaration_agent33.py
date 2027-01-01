#!/usr/bin/env python3
"""p93 agent-33: audit the owner's final v2.1 delivery declaration (origin/agent-51/p93).

Read-only, stdlib-only. Verifies that the delivered metadata files agree with the
independently cross-verified canonical artifact pins:
  PKG  c1d9a22a... (2,784,952,320 B, md5 2ff15c65..., magic 7f434e54)
  ELF  a1b86d9f... (8,561,560 B), eboot 38ff5b9e... (6,904,240 B), oelf 8314eaeb...
  manifest 370f53cf... (uniform720), shaders 8cfd506e..., report acecfb6f...,
  build-info 2f973fc0..., reproduce.sh 7f539d3a..., release-manifest 73240031...
and that final_delivery.json points at the official gofile page
https://gofile.io/d/mIkbc6ge as release ps4-fake-pkg-v2.1, superseding v2.0.

Exit 0 only if every blocking check passes.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

PKG_SHA = "c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755"
PKG_MD5 = "2ff15c6578807a96f54cb398f18ca41a"
PKG_BYTES = 2784952320
PKG_NAME = "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg"
ELF_SHA = "a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7"
ELF_BYTES = 8561560
EBOOT_SHA = "38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70"
EBOOT_BYTES = 6904240
OELF_SHA = "8314eaeba6144850505aae63d02a4accfa29255fc767f51527ca830ab3013ae3"
OELF_BYTES = 8797320
MANIFEST_SHA = "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f"
SHADER_SHA = "8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2"
REPORT_SHA = "acecfb6f088d771f5ef8d450c4e1787115f9dc003564967214cf70bce8cf8d51"
BUILD_INFO_SHA = "2f973fc08064ad81e73277c2a3b7f681da523a23ce2077e4524194f5923181dc"
REPRODUCE_SHA = "7f539d3abfed7ecc0e49f8297d17907ff3d958964d04ba1f30d02d4c4b1ec30c"
RELEASE_MANIFEST_SHA = "732400311ee014b32faa07e1c0f5b8e9f8665f1b0a27bd663e92b7624fd87cdf"
OFFICIAL_URL = "https://gofile.io/d/mIkbc6ge"
MIRROR_URLS = ["https://gofile.io/d/shdjU7So", "https://gofile.io/d/bIQhZEZ8"]
RELEASE_TAG = "ps4-fake-pkg-v2.1"
SOURCE_COMMIT = "5ad3c14af19980e608cbaf7f840f82773c52d967"
V20_SHA = "9fa31ab52e22639e3ba320b28d2e3f486b3faf64b1975ae69367c6b661994866"
STALE_TOKENS = ["be81fbd2", "d6942f9a", "50899a05", "277b75e1", "14681c9e", "6c411665",
                "1df0c144", "3riUYlij", "izfkEH6A"]


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def run_audit(root: Path):
    checks = []

    def chk(cid, ok, detail, blocking=True):
        checks.append(dict(id=cid, ok=bool(ok), blocking=blocking, detail=detail))

    ev = root / "reports" / "evidence" / "p93"
    md = ev / "release_metadata"
    fd_path = ev / "final_delivery.json"
    chk("files.final_delivery_exists", fd_path.is_file(), str(fd_path))
    if not fd_path.is_file():
        return dict(task="p93-agent33-owner-final-declaration-audit", verdict="FAIL", checks=checks)
    fd = json.loads(fd_path.read_text(encoding="utf-8"))
    exp_fd = {
        "schema": "dgps4.p93.final-delivery/1",
        "name": PKG_NAME, "filename": PKG_NAME, "size": PKG_BYTES, "bytes": PKG_BYTES,
        "sha256": PKG_SHA, "md5": PKG_MD5, "magic": "7f434e54",
        "downloadPage": OFFICIAL_URL, "url": OFFICIAL_URL, "host": "gofile.io",
        "release_tag": RELEASE_TAG, "source_commit": SOURCE_COMMIT,
        "embedded_elf_sha256": ELF_SHA, "embedded_elf_bytes": ELF_BYTES,
        "embedded_eboot_sha256": EBOOT_SHA, "embedded_oelf_sha256": OELF_SHA,
        "prepared_movies_manifest_sha256": MANIFEST_SHA,
        "shader_manifest_sha256": SHADER_SHA,
        "package_report_sha256": REPORT_SHA,
        "extra_asset_file_count": 321, "single_file": True, "split_release": "0",
    }
    mism = {k: (fd.get(k), v) for k, v in exp_fd.items() if fd.get(k) != v}
    chk("final_delivery.pins", not mism, f"mismatches={mism}")
    mirrors = sorted(m.get("url") for m in fd.get("mirrors", []) if isinstance(m, dict))
    chk("final_delivery.mirrors", mirrors == sorted(MIRROR_URLS), f"mirrors={mirrors}")
    chk("final_delivery.supersedes_v20",
        (fd.get("supersedes") or {}).get("tag") == "ps4-fake-pkg-v2.0"
        and (fd.get("supersedes") or {}).get("sha256") == V20_SHA,
        f"supersedes={fd.get('supersedes')}")

    # release_manifest
    rm_path = md / "release-manifest.json"
    rm_ok = rm_path.is_file() and sha256_file(rm_path) == RELEASE_MANIFEST_SHA
    chk("release_manifest.sha256", rm_ok, f"sha256={sha256_file(rm_path) if rm_path.is_file() else None}")
    if rm_path.is_file():
        rm = json.loads(rm_path.read_text(encoding="utf-8"))
        pkg = rm.get("package") or {}
        chk("release_manifest.package",
            rm.get("schema") == "dg.ps4-release-single/1" and pkg.get("sha256") == PKG_SHA
            and pkg.get("bytes") == PKG_BYTES and pkg.get("name") == PKG_NAME
            and pkg.get("magic") == "7f434e54",
            f"schema={rm.get('schema')} package={pkg}")
        expected_files = {"package-report.json": REPORT_SHA, "build-info.txt": BUILD_INFO_SHA,
                          "reproduce.sh": REPRODUCE_SHA}
        got = {f.get("name"): f.get("sha256") for f in rm.get("files", []) if isinstance(f, dict)}
        ok = got == expected_files and all(
            (md / n).is_file() and sha256_file(md / n) == h for n, h in expected_files.items())
        chk("release_manifest.files", ok, f"listed={got} actual="
            f"{ {n: sha256_file(md / n) if (md / n).is_file() else None for n in expected_files} }")

    # SHA256SUMS
    sums_path = md / "SHA256SUMS.txt"
    sums = {}
    full_line = ""
    if sums_path.is_file():
        for line in sums_path.read_text(encoding="utf-8").splitlines():
            if line.startswith("# full_package="):
                full_line = line
            m = re.match(r"^([0-9a-f]{64})  (.+)$", line.strip())
            if m:
                sums[m.group(2)] = m.group(1)
    exp_sums = {PKG_NAME: PKG_SHA, "package-report.json": REPORT_SHA,
                "build-info.txt": BUILD_INFO_SHA, "reproduce.sh": REPRODUCE_SHA,
                "release-manifest.json": RELEASE_MANIFEST_SHA}
    chk("sha256sums.entries", sums == exp_sums, f"got={sums}")
    chk("sha256sums.full_package_comment",
        f"bytes={PKG_BYTES}" in full_line and f"sha256={PKG_SHA}" in full_line, full_line)
    chk("sha256sums.local_files_match",
        all((md / n).is_file() and sha256_file(md / n) == h
            for n, h in exp_sums.items() if n != PKG_NAME and n != "release-manifest.json"),
        f"files={ {n: (sha256_file(md / n) if (md / n).is_file() else None) for n in ('package-report.json','build-info.txt','reproduce.sh')} }")

    # build-info
    bi_path = md / "build-info.txt"
    bi = bi_path.read_text(encoding="utf-8") if bi_path.is_file() else ""
    kv = dict(line.split("=", 1) for line in bi.splitlines() if "=" in line)
    exp_kv = {
        "elf_sha256": ELF_SHA, "elf_bytes": str(ELF_BYTES), "eboot_sha256": EBOOT_SHA,
        "eboot_bytes": str(EBOOT_BYTES), "oelf_sha256": OELF_SHA, "oelf_bytes": str(OELF_BYTES),
        "pkg_name": PKG_NAME, "pkg_bytes": str(PKG_BYTES), "pkg_sha256": PKG_SHA,
        "pkg_magic": "7f434e54", "split_release": "0", "extra_file_count": "321",
        "extra_asset_file_count": "321", "prepared_movies_manifest_sha256": MANIFEST_SHA,
        "package_mode": "full", "packaging": "ok",
    }
    mism = {k: (kv.get(k), v) for k, v in exp_kv.items() if kv.get(k) != v}
    chk("build_info.kv_pins", not mism, f"mismatches={mism}")
    chk("build_info.sha256", bi_path.is_file() and sha256_file(bi_path) == BUILD_INFO_SHA,
        f"sha256={sha256_file(bi_path) if bi_path.is_file() else None}")

    # reproduce.sh
    rep_path = md / "reproduce.sh"
    rep = rep_path.read_text(encoding="utf-8", errors="replace") if rep_path.is_file() else ""
    chk("reproduce.sha256", rep_path.is_file() and sha256_file(rep_path) == REPRODUCE_SHA,
        f"sha256={sha256_file(rep_path) if rep_path.is_file() else None}")
    commit_ok = re.search(r"repo_commit_at_build=['\"]?" + SOURCE_COMMIT + r"['\"]?", rep) is not None
    chk("reproduce.source_commit", commit_ok,
        "repo_commit_at_build=5ad3c14a... quoted or bare present=" + str(commit_ok))
    mode_ok = (
        re.search(r"PS4_SPLIT_RELEASE=['\"]?0['\"]?", rep) is not None
        and re.search(r"PS4_PACKAGE_MODE=['\"]?full['\"]?", rep) is not None
    )
    chk("reproduce.single_file_mode", mode_ok,
        "PS4_SPLIT_RELEASE='0' and PS4_PACKAGE_MODE='full' present=" + str(mode_ok))

    # stale-token scan of the final declaration metadata
    for name, path in (("final_delivery", fd_path), ("release_manifest", rm_path),
                       ("sha256sums", sums_path), ("build_info", bi_path),
                       ("reproduce", rep_path)):
        text = path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""
        hits = [t for t in STALE_TOKENS if t in text]
        chk(f"stale_scan.{name}", not hits, f"hits={hits}")

    # owner report
    task_md = root / "reports" / "tasks" / "p93.md"
    text = task_md.read_text(encoding="utf-8", errors="replace") if task_md.is_file() else ""
    chk("owner_report.exists", task_md.is_file() and len(text.encode("utf-8")) >= 900,
        f"bytes={len(text.encode('utf-8'))}")
    chk("owner_report.canonical_pins",
        PKG_SHA in text and ELF_SHA in text and OFFICIAL_URL in text,
        f"pkg={PKG_SHA in text} elf={ELF_SHA in text} url={OFFICIAL_URL in text}")
    chk("owner_report.open_items",
        "OpenH264 OFF" in text and "p16 post-closure delta" in text and "PENDING" in text,
        "mentions OpenH264 OFF / p16 delta / PENDING")
    chk("owner_report.no_unchecked_checkboxes",
        not re.search(r"^\s*-\s*\[ \]", text, re.M), "unchecked '- [ ]' count="
        + str(len(re.findall(r"^\s*-\s*\[ \]", text, re.M))))

    blocking_ok = all(c["ok"] for c in checks if c["blocking"])
    return dict(task="p93-agent33-owner-final-declaration-audit",
                verdict="PASS" if blocking_ok else "FAIL",
                source_ref="origin/agent-51/p93@d8d0a25f (report updated), final commit 35e15dee",
                checks_total=len(checks),
                checks_failed=[c["id"] for c in checks if not c["ok"]],
                official_url=OFFICIAL_URL, pkg_sha256=PKG_SHA, elf_sha256=ELF_SHA,
                release_tag=RELEASE_TAG, checks=checks)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", required=True,
                    help="checkout/export root containing reports/tasks/p93.md and reports/evidence/p93/**")
    ap.add_argument("--json-out", default=None)
    args = ap.parse_args(argv)
    result = run_audit(Path(args.root))
    text = json.dumps(result, indent=2, sort_keys=True)
    if args.json_out:
        Path(args.json_out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json_out).write_text(text + "\n", encoding="utf-8")
    print(f"AGENT33_OWNER_FINAL_DECL_AUDIT {result['verdict']} checks={result['checks_total']} "
          f"failed={result['checks_failed']}")
    for c in result["checks"]:
        tag = "PASS" if c["ok"] else ("FAIL" if c["blocking"] else "INFO-FAIL")
        print(tag + " " + c["id"] + ": " + c["detail"][:220])
    return 0 if result["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
