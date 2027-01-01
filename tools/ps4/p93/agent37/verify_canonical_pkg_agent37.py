#!/usr/bin/env python3
"""p93 agent-37: independent verifier for the canonical fixed-ELF PKG v2.1.

Recomputes from bytes (never trusts producer metadata blindly):

  1. local artifact hashes (SHA256SUMS, build-info, package-report app pins);
  2. PKG sha256/bytes/magic and, if --pkg is given, fresh PkgTool.Core
     pkg_validate / pkg_listentries / pkg_extract into --extract-dir;
  3. staging closure: report extras (321, 191,388,946 B) and assets (96) vs the
     extracted uroot tree; every bytes/sha256 recomputed from extracted files;
     bundle packs (10, sha256 + bytes), loose videos (85, sha256 + bytes),
     assets/manifest.json (e74af7a2), boot pins, 3x uniform720 movie manifest
     (370f53cf, 292,017 B), 7 shader .sb;
  4. host boot-slice on the freshly extracted uroot (dg_boot_slice_cli.exe).

Expected pins default to the a44 canonical candidate (PKG c1d9a22a, ELF
a1b86d9f, eboot 38ff5b9e); override with --expect-* for another candidate.

Usage:
  python tools/ps4/p93/agent37/verify_canonical_pkg_agent37.py \
      --files-dir work/p93_a37/cand_a44 \
      --pkg work/p93_a37/cand_a44/IV0000-...pkg \
      --pkgtool work/p93_a37/pkqtool/PkgTool.Core.exe \
      --extract-dir work/p93_a37/extract_a37 \
      --uroot-list work/p93_a37/uroot_a44_files.txt \
      --manifests work/p93_a37/uroot_key \
      --boot-slice work/a37/build-p95-a900566a/bin/dg_boot_slice_cli.exe \
      --out reports/evidence/p93/agent37/canonical_pkg_a44_verify.json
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
from typing import Any

SCHEMA = "dgps4.p93.agent37.canonical-pkg-verify/1"

DEFAULTS = {
    "pkg_sha256": "c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755",
    "pkg_bytes": 2784952320,
    "elf_sha256": "a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7",
    "elf_bytes": 8561560,
    "eboot_sha256": "38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70",
    "eboot_bytes": 6904240,
    "oelf_sha256": "8314eaeba6144850505aae63d02a4accfa29255fc767f51527ca830ab3013ae3",
    "movie_manifest_sha256": "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f",
    "movie_manifest_bytes": 292017,
    "asset_manifest_sha256": "e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953",
    "asset_manifest_bytes": 1131680,
    "boot_pin_blueprint": "f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9",
    "boot_pin_title": "f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d",
    "boot_pin_video_inventory": "a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817",
}

BOOT_PINS = {
    "analysis/gameplay/blueprint_probe.json": "boot_pin_blueprint",
    "analysis/gameplay/extracted/event_scripts/title.json": "boot_pin_title",
    "analysis/video/video_inventory.json": "boot_pin_video_inventory",
}
MANIFEST_PATHS = [
    "movies/prepared_movies_manifest.json",
    "assets/prepared_movies_manifest.json",
    "analysis/video/prepared_movies_manifest.json",
]
SHADER_DIR = "assets/shaders/"


def sha256_file(path: Path, chunk: int = 8 * 1024 * 1024) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


class Checks:
    def __init__(self) -> None:
        self.items: list[dict[str, Any]] = []

    def add(self, cid: str, ok: bool, detail: Any = "") -> bool:
        self.items.append({"id": cid, "ok": bool(ok), "detail": detail})
        return bool(ok)

    def eq(self, cid: str, got: Any, want: Any) -> bool:
        return self.add(cid, got == want, {"got": got, "want": want})

    def summary(self) -> dict[str, Any]:
        passed = sum(1 for x in self.items if x["ok"])
        failed = [x for x in self.items if not x["ok"]]
        return {
            "total": len(self.items),
            "passed": passed,
            "failed": len(failed),
            "failures": failed,
            "ok": not failed,
        }


def run(cmd: list[str], env: dict[str, str] | None = None, timeout: int = 1200):
    p = subprocess.run(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        env=env,
        timeout=timeout,
    )
    return p.returncode, p.stdout.decode("utf-8", errors="replace")


def load_uroot_list(path: Path) -> dict[str, int]:
    out = {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if "|" not in line:
            continue
        rel, size = line.rsplit("|", 1)
        rel = rel.replace("\\", "/").strip("/").lower()
        if rel:
            out[rel] = int(size)
    return out


def scan_tree(root: Path) -> dict[str, int]:
    out = {}
    for p in root.rglob("*"):
        if p.is_file():
            rel = p.relative_to(root).as_posix().lower()
            out[rel] = p.stat().st_size
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--files-dir", required=True)
    ap.add_argument("--pkg", default="")
    ap.add_argument("--pkgtool", default="")
    ap.add_argument("--extract-dir", default="")
    ap.add_argument("--uroot-list", default="")
    ap.add_argument("--manifests", default="")
    ap.add_argument("--boot-slice", default="")
    ap.add_argument("--boot-out", default="")
    ap.add_argument("--out", required=True)
    ap.add_argument("--expect-pkg-sha256", default=DEFAULTS["pkg_sha256"])
    ap.add_argument("--expect-pkg-bytes", type=int, default=DEFAULTS["pkg_bytes"])
    ap.add_argument("--expect-elf-sha256", default=DEFAULTS["elf_sha256"])
    ap.add_argument("--expect-eboot-sha256", default=DEFAULTS["eboot_sha256"])
    args = ap.parse_args()

    ck = Checks()
    files_dir = Path(args.files_dir)
    report: dict[str, Any] = {"schema": SCHEMA, "files_dir": str(files_dir)}

    # ------------------------------------------------------------------ 1. local files
    local: dict[str, Any] = {}
    for fn in [
        "drunken_goddess.elf",
        "drunken_goddess.eboot.bin",
        "drunken_goddess.oelf",
        "build-info.txt",
        "package-report.json",
        "SHA256SUMS.txt",
        "pkg-listentries.txt",
        "package-full.log",
    ]:
        p = files_dir / fn
        if p.is_file():
            local[fn] = {"bytes": p.stat().st_size, "sha256": sha256_file(p)}
        else:
            local[fn] = {"missing": True}
    report["local_files"] = local

    elf_p = files_dir / "drunken_goddess.elf"
    eboot_p = files_dir / "drunken_goddess.eboot.bin"
    ck.eq("local.elf.sha256", local["drunken_goddess.elf"].get("sha256"), args.expect_elf_sha256)
    ck.eq("local.elf.bytes", local["drunken_goddess.elf"].get("bytes"), DEFAULTS["elf_bytes"])
    ck.eq("local.eboot.sha256", local["drunken_goddess.eboot.bin"].get("sha256"), args.expect_eboot_sha256)
    ck.eq("local.eboot.bytes", local["drunken_goddess.eboot.bin"].get("bytes"), DEFAULTS["eboot_bytes"])
    ck.eq("local.oelf.sha256", local["drunken_goddess.oelf"].get("sha256"), DEFAULTS["oelf_sha256"])

    # SHA256SUMS self-check (the .pkg entry is verified in section 2 from --pkg)
    sums_bad = []
    sums_missing = []
    sums_n = 0
    sums_skipped = []
    sums_path = files_dir / "SHA256SUMS.txt"
    if sums_path.is_file():
        for line in sums_path.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if not line or " *" not in line:
                continue
            want, name = line.split(" *", 1)
            if name.lower().endswith(".pkg"):
                sums_skipped.append(name)
                continue
            sums_n += 1
            fp = files_dir / name
            if not fp.is_file():
                sums_missing.append(name)
            elif sha256_file(fp) != want:
                sums_bad.append(name)
    report["sha256sums"] = {
        "checked": sums_n,
        "skipped_pkg": sums_skipped,
        "missing_local": sums_missing,
        "bad": sums_bad,
    }
    ck.add(
        "SHA256SUMS.all_match",
        sums_n > 0 and not sums_bad and not sums_missing,
        {"entries": sums_n, "missing_local": sums_missing, "bad": sums_bad},
    )

    # build-info.txt self-check
    bi: dict[str, str] = {}
    bi_path = files_dir / "build-info.txt"
    if bi_path.is_file():
        for line in bi_path.read_text(encoding="utf-8", errors="replace").splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                bi[k.strip()] = v.strip()
    report["build_info"] = bi
    ck.eq("build-info.elf_sha256", bi.get("elf_sha256"), args.expect_elf_sha256)
    ck.eq("build-info.eboot_sha256", bi.get("eboot_sha256"), args.expect_eboot_sha256)
    ck.eq("build-info.pkg_sha256", bi.get("pkg_sha256"), args.expect_pkg_sha256)
    ck.eq("build-info.pkg_bytes", bi.get("pkg_bytes"), str(args.expect_pkg_bytes))
    ck.eq("build-info.package_mode", bi.get("package_mode"), "full")
    ck.eq("build-info.render_ps4_gnm", bi.get("render_ps4_gnm"), "ON")
    ck.eq("build-info.extra_file_count", bi.get("extra_file_count"), "321")
    ck.eq("build-info.extra_asset_file_count", bi.get("extra_asset_file_count"), "321")
    ck.eq("build-info.extra_asset_total_bytes", bi.get("extra_asset_total_bytes"), "191388946")
    ck.eq("build-info.packaging", bi.get("packaging"), "ok")
    ck.eq("build-info.split_release", bi.get("split_release"), "0")
    ck.eq("build-info.prepared_movies_manifest_sha256", bi.get("prepared_movies_manifest_sha256"), DEFAULTS["movie_manifest_sha256"])
    ck.eq("build-info.bundle_manifest_sha256", bi.get("bundle_manifest_sha256"), DEFAULTS["asset_manifest_sha256"])
    ck.eq("build-info.bundle_pack_bytes", bi.get("bundle_pack_bytes"), "2444803422")
    ck.eq("build-info.bundle_entries", bi.get("bundle_entries"), "2681")
    ck.eq("build-info.bundle_loose_entries", bi.get("bundle_loose_entries"), "85")
    ck.eq("build-info.pkg_validate", (bi.get("pkg_validate_ok_checks"), bi.get("pkg_validate_fail_checks")), ("28", "0"))
    ck.eq("build-info.pkg_extract", (bi.get("pkg_extract_checked_files"), bi.get("pkg_extract_matched_files")), ("421", "421"))

    # package-report.json
    pr = json.loads((files_dir / "package-report.json").read_text(encoding="utf-8"))
    report["report_pins"] = {
        "schema": pr.get("schema"),
        "status": pr.get("status"),
        "mode": pr.get("mode"),
        "dry_run": pr.get("dry_run"),
        "app.elf": pr["app"]["elf"].get("sha256"),
        "app.eboot": pr["app"]["eboot"].get("sha256"),
        "package": {k: pr["package"].get(k) for k in ("name", "bytes", "sha256", "magic")},
        "metadata": pr.get("metadata"),
    }
    ck.eq("report.status", pr.get("status"), "ok")
    ck.eq("report.mode", pr.get("mode"), "full")
    ck.eq("report.dry_run", pr.get("dry_run"), False)
    ck.eq("report.app.elf.sha256", pr["app"]["elf"]["sha256"], args.expect_elf_sha256)
    ck.eq("report.app.elf.bytes", pr["app"]["elf"]["bytes"], DEFAULTS["elf_bytes"])
    ck.eq("report.app.eboot.sha256", pr["app"]["eboot"]["sha256"], args.expect_eboot_sha256)
    ck.eq("report.app.eboot.bytes", pr["app"]["eboot"]["bytes"], DEFAULTS["eboot_bytes"])
    ck.eq("report.package.sha256", pr["package"]["sha256"], args.expect_pkg_sha256)
    ck.eq("report.package.bytes", pr["package"]["bytes"], args.expect_pkg_bytes)
    ck.eq("report.package.magic", pr["package"]["magic"], "7f434e54")
    ck.eq("report.package.name", pr["package"]["name"], "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg")
    ck.eq("report.extra_asset_file_count", pr.get("extra_asset_file_count"), 321)
    ck.eq("report.extra_asset_total_bytes", pr.get("extra_asset_total_bytes"), 191388946)

    st = pr["staging"]
    extras = st["extras"]
    assets = st["assets"]
    files = st["files"]
    ck.eq("staging.extras.count", len(extras), 321)
    ck.eq("staging.extras.bytes_sum", sum(e["bytes"] for e in extras), 191388946)
    ck.eq("staging.extras.unique_paths", len({e["path"] for e in extras}), 321)
    ck.eq("staging.assets.count", len(assets), 96)
    ck.eq("staging.assets.bytes_sum", sum(a["bytes"] for a in assets), 2564321471)
    ck.eq("staging.assets.unique_paths", len({a["path"] for a in assets}), 96)
    ck.eq("staging.files.count", len(files), 423)
    ck.eq("staging.files.unique_paths", len({f["path"] for f in files}), 423)
    ck.add(
        "staging.extras_disjoint_assets",
        not ({e["path"] for e in extras} & {a["path"] for a in assets}),
        len({e["path"] for e in extras} & {a["path"] for a in assets}),
    )

    ex_by_path = {e["path"]: e for e in extras}
    as_by_path = {a["path"]: a for a in assets}

    # boot pins in extras
    boot_pin_results = {}
    for path, key in BOOT_PINS.items():
        e = ex_by_path.get(path)
        want = DEFAULTS[key]
        ok = bool(e and e.get("sha256") == want)
        boot_pin_results[path] = {"want": want, "got": e.get("sha256") if e else None, "ok": ok}
        ck.add("boot_pin." + path, ok, boot_pin_results[path])
    report["boot_pins"] = boot_pin_results

    # 3 uniform720 manifests
    man_results = {}
    for path in MANIFEST_PATHS:
        e = ex_by_path.get(path)
        ok = bool(
            e
            and e.get("sha256") == DEFAULTS["movie_manifest_sha256"]
            and e.get("bytes") == DEFAULTS["movie_manifest_bytes"]
        )
        man_results[path] = {"entry": e, "ok": ok}
        ck.add("movie_manifest." + path, ok, {"bytes": e.get("bytes") if e else None, "sha256": e.get("sha256") if e else None})
    report["movie_manifests"] = man_results
    shader_entries = {p: e for p, e in ex_by_path.items() if p.startswith(SHADER_DIR) and p.endswith(".sb")}
    ck.eq("shaders.count", len(shader_entries), 7)
    ck.eq("shaders.bytes_sum", sum(e["bytes"] for e in shader_entries.values()), 2052)
    report["shader_entries"] = {p: {"bytes": e["bytes"], "sha256": e["sha256"]} for p, e in sorted(shader_entries.items())}

    # bundle + validation fields
    b = pr["bundle"]
    report["bundle"] = {
        "build_id": b["manifest"].get("build_id"),
        "manifest_sha256": b["manifest"].get("sha256"),
        "manifest_bytes": b["manifest"].get("bytes"),
        "counts": b["counts"],
        "totals": b["totals"],
        "packs_sum_bytes": sum(p["bytes"] for p in b["packs"]),
        "packs_count": len(b["packs"]),
        "loose_count": len(b["loose"]),
    }
    ck.eq("bundle.build_id", b["manifest"].get("build_id"), "game-bundle-v2")
    ck.eq("bundle.manifest_sha256", b["manifest"].get("sha256"), DEFAULTS["asset_manifest_sha256"])
    ck.eq("bundle.manifest_bytes", b["manifest"].get("bytes"), DEFAULTS["asset_manifest_bytes"])
    ck.eq("bundle.counts", b["counts"], {"entries": 2681, "loose_entries": 85, "loose_hashes_verified": 85, "packed_entries": 2596, "packs": 10})
    ck.eq("bundle.totals", b["totals"], {"budget_bytes": 2684354560, "budget_compliant": True, "budget_headroom": 121164769, "loose_bytes": 118386369, "pack_bytes": 2444803422, "total_bytes": 2563189791})
    ck.eq("bundle.packs_sum", sum(p["bytes"] for p in b["packs"]), 2444803422)
    ck.eq("bundle.loose_sum", sum(x["bytes"] for x in b["loose"]), 118386369)
    ck.eq("bundle.packs_count", len(b["packs"]), 10)
    ck.eq("bundle.loose_count", len(b["loose"]), 85)
    ck.eq("bundle.manifest_entry_in_assets", as_by_path.get("assets/manifest.json", {}).get("sha256"), DEFAULTS["asset_manifest_sha256"])

    v = pr["validation"]
    report["producer_validation"] = {
        "pkg_validate": {k: v["pkg_validate"].get(k) for k in ("exit_code", "ok_checks", "fail_checks", "ok_types")},
        "pkg_listentries": {k: v["pkg_listentries"].get(k) for k in ("entries", "has_icon0_png", "has_param_sfo")},
        "pkg_extract": {k: v["pkg_extract"].get(k) for k in ("exit_code", "checked_files", "matched_files", "mismatches")},
    }
    ck.eq("producer.pkg_validate", (v["pkg_validate"].get("exit_code"), v["pkg_validate"].get("ok_checks"), v["pkg_validate"].get("fail_checks")), (0, 28, 0))
    ck.eq("producer.pkg_listentries", v["pkg_listentries"].get("entries"), 14)
    ck.eq("producer.pkg_extract", (v["pkg_extract"].get("exit_code"), v["pkg_extract"].get("checked_files"), v["pkg_extract"].get("matched_files")), (0, 421, 421))

    # reference uroot listing
    uroot_ref = None
    if args.uroot_list:
        uroot_ref = load_uroot_list(Path(args.uroot_list))
        report["uroot_ref_files"] = len(uroot_ref)
        ck.eq("uroot_ref.files", len(uroot_ref), 422)
        ck.eq("uroot_ref.bytes", sum(uroot_ref.values()), 2762823233)
        # extras all in reference uroot with same size
        ex_missing = [p for p in ex_by_path if p.lower() not in uroot_ref]
        ex_size_bad = [p for p, e in ex_by_path.items() if p.lower() in uroot_ref and uroot_ref[p.lower()] != e["bytes"]]
        ck.add("extras.present_in_uroot", not ex_missing, ex_missing[:10])
        ck.add("extras.size_match_uroot", not ex_size_bad, ex_size_bad[:10])
        # extras excluding the 3 manifests + 7 shaders? the rest are uroot extras too
        staged_top_non_assets = [
            f["path"] for f in files if "/" not in f["path"] or f["path"].startswith(("sce_sys/", "sce_module/"))
        ]
        report["staging_top_files"] = sorted(staged_top_non_assets)
        # uroot top-level files
        report["uroot_top_files"] = sorted(p for p in uroot_ref if "/" not in p or p.startswith(("sce_sys/", "sce_module/")))
        # closure: uroot == staging files minus header-only entries
        staged_paths = {f["path"].lower() for f in files}
        uroot_paths = set(uroot_ref)
        report["staging_minus_uroot"] = sorted(staged_paths - uroot_paths)
        report["uroot_minus_staging"] = sorted(uroot_paths - staged_paths)
        # icon0.png + param.sfo are PKG header entries (checked via listentries);
        # keystone is attached/extracted by PkgTool but not part of the staged
        # inner-PFS file list. Everything else must be a 1:1 closure.
        ck.eq(
            "closure.staging_minus_uroot_header_entries",
            sorted(staged_paths - uroot_paths),
            ["sce_sys/icon0.png", "sce_sys/param.sfo"],
        )
        ck.eq(
            "closure.uroot_minus_staging_keystone",
            sorted(uroot_paths - staged_paths),
            ["sce_sys/keystone"],
        )

    # ------------------------------------------------------------------ 2. PKG bytes
    pkg_path = Path(args.pkg) if args.pkg else None
    extracted_root = Path(args.extract_dir) / "uroot" if args.extract_dir else None
    if pkg_path and pkg_path.is_file():
        pbytes = pkg_path.stat().st_size
        psha = sha256_file(pkg_path)
        with open(pkg_path, "rb") as f:
            magic = f.read(4).hex()
        report["pkg"] = {"path": str(pkg_path), "bytes": pbytes, "sha256": psha, "magic": magic}
        ck.eq("pkg.bytes", pbytes, args.expect_pkg_bytes)
        ck.eq("pkg.sha256", psha, args.expect_pkg_sha256)
        ck.eq("pkg.magic", magic, "7f434e54")
        if args.pkgtool and os.path.isfile(args.pkgtool):
            env = dict(os.environ)
            env.update(
                {
                    "DOTNET_ROLL_FORWARD": "Major",
                    "DOTNET_SYSTEM_GLOBALIZATION_INVARIANT": "1",
                    "DOTNET_CLI_TELEMETRY_OPTOUT": "1",
                }
            )
            out_dir = pkg_path.parent
            rc_v, out_v = run([args.pkgtool, "pkg_validate", str(pkg_path)], env, timeout=1800)
            (out_dir / "agent37_pkg_validate.txt").write_text(out_v, encoding="utf-8")
            ok_n = out_v.count("[OK]")
            fail_n = out_v.count("[FAIL]")
            report["pkgtool_validate"] = {"rc": rc_v, "ok": ok_n, "fail": fail_n, "log": str(out_dir / "agent37_pkg_validate.txt")}
            ck.eq("pkgtool.validate.rc", rc_v, 0)
            ck.add("pkgtool.validate.28_ok_0_fail", ok_n == 28 and fail_n == 0, {"ok": ok_n, "fail": fail_n})
            rc_l, out_l = run([args.pkgtool, "pkg_listentries", str(pkg_path)], env, timeout=600)
            (out_dir / "agent37_pkg_listentries.txt").write_text(out_l, encoding="utf-8")
            entry_lines = [ln for ln in out_l.splitlines() if ln.strip() and ln.strip()[0].isdigit() and "0x" in ln]
            report["pkgtool_listentries"] = {
                "rc": rc_l,
                "entries": len(entry_lines),
                "has_param_sfo": "PARAM_SFO" in out_l,
                "has_icon0_png": "ICON0_PNG" in out_l,
                "log": str(out_dir / "agent37_pkg_listentries.txt"),
            }
            ck.eq("pkgtool.listentries.rc", rc_l, 0)
            ck.eq("pkgtool.listentries.entries", len(entry_lines), 14)
            ck.add("pkgtool.listentries.param_sfo_icon0", "PARAM_SFO" in out_l and "ICON0_PNG" in out_l, "")
            if args.extract_dir:
                ex_root_parent = Path(args.extract_dir)
                if ex_root_parent.exists():
                    shutil.rmtree(ex_root_parent)
                ex_root_parent.mkdir(parents=True, exist_ok=True)
                rc_e, out_e = run([args.pkgtool, "pkg_extract", "--verbose", str(pkg_path), str(ex_root_parent)], env, timeout=3600)
                (out_dir / "agent37_pkg_extract.txt").write_text(out_e, encoding="utf-8")
                report["pkgtool_extract"] = {"rc": rc_e, "log": str(out_dir / "agent37_pkg_extract.txt"), "root": str(ex_root_parent / "uroot")}
                ck.eq("pkgtool.extract.rc", rc_e, 0)
                ck.add("pkgtool.extract.uroot_exists", (ex_root_parent / "uroot").is_dir(), str(ex_root_parent / "uroot"))

    # ------------------------------------------------------------------ 3. extracted tree content
    if extracted_root and extracted_root.is_dir():
        tree = scan_tree(extracted_root)
        report["extracted_tree_files"] = len(tree)
        report["extracted_tree_bytes"] = sum(tree.values())
        ck.eq("extract.files", len(tree), 422)
        ck.eq("extract.bytes", sum(tree.values()), 2762823233)
        if uroot_ref is not None:
            diff_a = {k: (tree.get(k), uroot_ref.get(k)) for k in set(tree) | set(uroot_ref) if tree.get(k) != uroot_ref.get(k)}
            ck.add("extract.matches_reference_listing", not diff_a, dict(list(diff_a.items())[:10]))

        def hash_rel(rel: str) -> str:
            return sha256_file(extracted_root / rel)

        # eboot
        eb_sha = hash_rel("eboot.bin")
        report["extracted_eboot_sha256"] = eb_sha
        ck.eq("extract.eboot.sha256", eb_sha, args.expect_eboot_sha256)

        # extras: full content sha256 recompute
        bad_ex = []
        for p, e in ex_by_path.items():
            got = hash_rel(p.lower())
            if got != e["sha256"]:
                bad_ex.append(p)
        ck.add("extract.extras_321_sha256_match", not bad_ex, bad_ex[:10])
        report["extras_hashed"] = len(ex_by_path)

        # assets: manifest + packs + loose
        bad_as = []
        for p, a in as_by_path.items():
            got = hash_rel(p.lower())
            if got != a["sha256"]:
                bad_as.append(p)
        ck.add("extract.assets_96_sha256_match", not bad_as, bad_as[:10])
        report["assets_hashed"] = len(as_by_path)

        # bundle packs sha256 explicit
        bad_packs = []
        for pk in b["packs"]:
            rel = "assets/" + pk["path"].lstrip("/")
            got = hash_rel(rel.lower())
            if got != pk["sha256"]:
                bad_packs.append(rel)
        ck.add("extract.bundle_packs_10_sha256_match", not bad_packs, bad_packs[:10])
        # bundle loose sha256 explicit
        bad_loose = []
        for lo in b["loose"]:
            rel = "assets/" + lo["path"].lstrip("/")
            got = hash_rel(rel.lower())
            if got != lo["sha256"]:
                bad_loose.append(rel)
        ck.add("extract.bundle_loose_85_sha256_match", not bad_loose, bad_loose[:10])

        # boot pins bytes from extract
        for path in BOOT_PINS:
            got = hash_rel(path)
            ck.eq("extract.boot_pin." + path, got, DEFAULTS[BOOT_PINS[path]])
        # manifest copies bytes identical
        man_shas = {path: hash_rel(path) for path in MANIFEST_PATHS}
        ck.add(
            "extract.manifests_3_identical_370f53cf",
            all(s == DEFAULTS["movie_manifest_sha256"] for s in man_shas.values())
            and len({hash_rel(p.lower()) for p in MANIFEST_PATHS}) == 1,
            man_shas,
        )
        # shader hashes from extract
        shas = {p: hash_rel(p.lower()) for p in shader_entries}
        ck.add(
            "extract.shaders_7_sha256_match",
            all(shas[p] == e["sha256"] for p, e in shader_entries.items()),
            shas,
        )

        # informational: host-path tokens inside shipped payload text files
        host_pats = {
            "C:/": re.compile(r"C:/"),
            "C:\\": re.compile(r"C:\\"),
            "Program Files": re.compile(r"Program Files"),
            "/c/": re.compile(r"/c/"),
            "/home/": re.compile(r"/home/"),
            "dgps4-": re.compile(r"dgps4-"),
            "D:/": re.compile(r"D:/"),
        }
        scan_files = 0
        scan_bytes = 0
        scan_hits: list[dict[str, Any]] = []
        hit_counts = {k: 0 for k in host_pats}
        for p in sorted(extracted_root.rglob("*")):
            if not p.is_file():
                continue
            if p.suffix.lower() not in (".json", ".txt", ".md", ".tsv", ".xml", ".ini", ".cfg", ".yaml", ".yml"):
                continue
            rel = p.relative_to(extracted_root).as_posix()
            try:
                s = p.read_text(encoding="utf-8", errors="strict")
            except UnicodeDecodeError:
                continue
            scan_files += 1
            scan_bytes += len(s)
            for k, rx in host_pats.items():
                m = rx.search(s)
                if m:
                    hit_counts[k] += 1
                    if len(scan_hits) < 60:
                        a = max(0, m.start() - 50)
                        z = min(len(s), m.end() + 90)
                        scan_hits.append(
                            {
                                "path": rel,
                                "pattern": k,
                                "context": s[a:z].replace("\n", " ")[:180],
                            }
                        )
        report["payload_host_path_scan"] = {
            "note": "informational: provenance/metadata fields in shipped JSON embed host paths; "
            "these are not runtime-opened paths (runtime closure is checked above)",
            "text_files_scanned": scan_files,
            "text_bytes_scanned": scan_bytes,
            "files_with_hits": hit_counts,
            "hit_samples": scan_hits,
        }
        ck.eq("payload_host_scan.program_files_zero", hit_counts["Program Files"], 0)
        ck.eq("payload_host_scan.msys_c_zero", hit_counts["/c/"], 0)
        ck.eq("payload_host_scan.home_zero", hit_counts["/home/"], 0)

        # ------------------------------------------------------------------ 4. boot slice
        if args.boot_slice and os.path.isfile(args.boot_slice):
            boot_out = Path(args.boot_out) if args.boot_out else Path(args.extract_dir) / "bootslice"
            cmd = [
                args.boot_slice,
                "--repo-root",
                str(extracted_root),
                "--output-dir",
                str(boot_out),
                "--fresh",
                "--max-ticks",
                "12000",
            ]
            rc_b, out_b = run(cmd, timeout=900)
            kv: dict[str, str] = {}
            for ln in out_b.splitlines():
                if "=" in ln:
                    k, v2 = ln.split("=", 1)
                    kv[k.strip()] = v2.strip()
            report["boot_slice"] = {
                "cmd": cmd,
                "rc": rc_b,
                "keys": kv,
                "summary_json": str(boot_out / "summary.json"),
                "has_summary": (boot_out / "summary.json").is_file(),
            }
            ck.eq("boot_slice.rc", rc_b, 0)
            ck.eq("boot_slice.reached_title", kv.get("reached_title"), "true")
            ck.eq("boot_slice.ok", kv.get("ok"), "true")
            ck.eq("boot_slice.final_phase", kv.get("final_phase"), "title")
            ck.eq("boot_slice.ticks", kv.get("ticks"), "2482")
            ck.eq("boot_slice.logo_played", kv.get("logo_played"), "true")
            ck.add(
                "boot_slice.assets_loaded_12_12",
                kv.get("assets_loaded", "").endswith("/12") and kv.get("assets_loaded", "").split("/")[0] in ("12",),
                kv.get("assets_loaded"),
            )
            if (boot_out / "summary.json").is_file():
                sj = json.loads((boot_out / "summary.json").read_text(encoding="utf-8"))
                report["boot_slice"]["summary"] = {
                    k: sj.get(k)
                    for k in ("reached_title", "final_phase", "ticks", "trace_hash", "assets_loaded", "logo_played")
                    if k in sj
                }
                if "trace_hash" in sj:
                    ck.add("boot_slice.trace_hash_present", bool(sj.get("trace_hash")), sj.get("trace_hash"))

    # write
    summary = ck.summary()
    report["checks"] = {"summary": summary, "items": ck.items}
    report["verdict"] = "PASS" if summary["ok"] else "FAIL"
    outp = Path(args.out)
    outp.parent.mkdir(parents=True, exist_ok=True)
    outp.write_text(json.dumps(report, indent=1, sort_keys=True) + "\n", encoding="utf-8")

    print("VERDICT %s  checks %d/%d passed, failures=%d" % (report["verdict"], summary["passed"], summary["total"], summary["failed"]))
    for f in summary["failures"]:
        print("  FAIL %s %s" % (f["id"], json.dumps(f["detail"])[:300]))
    if "pkg" in report:
        print("pkg %s bytes=%d sha256=%s magic=%s" % (report["pkg"]["path"], report["pkg"]["bytes"], report["pkg"]["sha256"], report["pkg"]["magic"]))
    if "boot_slice" in report:
        print("boot_slice rc=%s %s" % (report["boot_slice"]["rc"], json.dumps(report["boot_slice"]["keys"])))
    if "pkgtool_validate" in report:
        print("pkg_validate", report["pkgtool_validate"])
    print("wrote %s (%d bytes)" % (outp, outp.stat().st_size))
    return 0 if summary["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
