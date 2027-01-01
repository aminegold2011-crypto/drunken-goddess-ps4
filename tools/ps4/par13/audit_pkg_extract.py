#!/usr/bin/env python3
"""par13 P13-A: audit an extracted PS4 PKG (/app0 staging tree) against declared pins.

Usage:
  python tools/ps4/par13/audit_pkg_extract.py --extract-root <dir/extract/uroot> \
      [--pkg <pkg>] [--pkgtool <PkgTool.Core.exe>] [--sfo-entry-id 9] \
      [--json-out out.json]

Checks (read-only):
  * extracted file counts / bytes by top-level directory and packaging classes
    (extras vs asset files as declared by package-report staging), if --pkg-report given
  * eboot sha256/bytes and token scan (clean /app0 shader path vs host-mangled path,
    build-host path tokens)
  * 3 boot pins and 7 GNM shader blobs against declared sha256/bytes
  * 3 prepared_movies_manifest.json copies vs declared manifest sha
  * optional: raw PARAM_SFO entry (PSF) fields and sha vs package-report sfo.sha256

Exit code 0 when all declared pins found and matched, 1 otherwise.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

BOOT_PINS = {
    "analysis/gameplay/blueprint_probe.json": (
        "f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9", 119926),
    "analysis/gameplay/extracted/event_scripts/title.json": (
        "f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d", 8457),
    "analysis/video/video_inventory.json": (
        "a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817", 491557),
}
SHADERS = {
    "clear.frag.sb": ("be391a2b3606e4bc9d4142727384b420062429ca7346000ea4d17cfdaf1c2630", 240),
    "dg_2d.frag.sb": ("411de9fafa40b7ab4b07e1575cb021db0677ad91e871522bd7fef83167030192", 340),
    "dg_2d.vert.sb": ("7a93aa8f021362e376cd1f69c23a68f162e2526c58df1ce1d2b25f7dd459540d", 228),
    "dg_scene3d.frag.sb": ("3bde95459652b1471b6728f2da925dfcb42bb1a06cc32a3281b7a50b0a3e12fb", 384),
    "dg_scene3d.vert.sb": ("7842340086b0fd04ed37654515e40b6696b5ed60f60e5280306f9ccf47abc9e3", 308),
    "tri_static.frag.sb": ("a85b5ac8f4fd4089d3a8943e11f22c597705de02da05ea24567d046bdb93200f", 248),
    "tri_static.vert.sb": ("dbc2c7f4d19c29a23c5361049cd7dac299ed6c40f36dfc0e153ced7a9e13183c", 304),
}
MANIFEST_RELPATHS = [
    "movies/prepared_movies_manifest.json",
    "assets/prepared_movies_manifest.json",
    "analysis/video/prepared_movies_manifest.json",
]


def sha256_file(path: Path) -> tuple[str, int]:
    h = hashlib.sha256()
    n = 0
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
            n += len(chunk)
    return h.hexdigest(), n


def parse_psf(data: bytes) -> dict:
    magic, ver, keyoff, dataoff, count = struct.unpack("<4sIIII", data[:20])
    out = {"magic": magic.decode("latin1"), "version": hex(ver), "count": count, "fields": {}}
    idx = 20  # entries index follows the 20-byte header (offsets in entries are relative to keyoff/dataoff)
    for _ in range(count):
        ko, fmt, ln, _mx, do = struct.unpack("<HHIII", data[idx:idx + 16])
        idx += 16
        k = data[keyoff + ko:keyoff + ko + 0x40].split(b"\x00", 1)[0].decode("latin1")
        raw = data[dataoff + do:dataoff + do + ln]
        if fmt == 0x0204:
            val = raw.split(b"\x00", 1)[0].decode("latin1")
        else:
            val = raw.hex()
        out["fields"][k] = val
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--extract-root", required=True)
    ap.add_argument("--pkg")
    ap.add_argument("--pkgtool")
    ap.add_argument("--sfo-entry-id", type=int, default=9)
    ap.add_argument("--pkg-report")
    ap.add_argument("--json-out")
    args = ap.parse_args()

    root = Path(args.extract_root)
    res: dict = {
        "schema": "dgps4.par13.pkg-extract-audit/1",
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "extract_root": str(root.resolve()),
        "checks": [],
        "mismatches": [],
    }
    failed = False

    def check(name: str, ok: bool, detail=""):
        nonlocal failed
        res["checks"].append({"name": name, "ok": bool(ok), "detail": detail})
        if not ok:
            failed = True
            res["mismatches"].append({"name": name, "detail": detail})

    counts: dict[str, int] = {}
    bytes_by_top: dict[str, int] = {}
    total_files = 0
    total_bytes = 0
    for dp, _dn, fn in os.walk(root):
        rel = os.path.relpath(dp, root)
        top = rel.split(os.sep)[0] if rel != "." else "."
        for f in fn:
            p = Path(dp) / f
            sz = p.stat().st_size
            counts[top] = counts.get(top, 0) + 1
            bytes_by_top[top] = bytes_by_top.get(top, 0) + sz
            total_files += 1
            total_bytes += sz
    res["file_count"] = total_files
    res["total_bytes"] = total_bytes
    res["counts_by_top"] = counts
    res["bytes_by_top"] = bytes_by_top
    shader_files = counts.get("assets", 0)
    assets_sub = {}
    if (root / "assets").is_dir():
        for dp, _dn, fn in os.walk(root / "assets"):
            rel = os.path.relpath(dp, root / "assets")
            top = rel.split(os.sep)[0] if rel != "." else "."
            assets_sub[top] = assets_sub.get(top, 0) + len(fn)
    res["assets_subcounts"] = assets_sub
    extras = counts.get("analysis", 0) + counts.get("movies", 0) + counts.get("data", 0) + \
        assets_sub.get("shaders", 0) + assets_sub.get(".", 0) - 1  # minus assets/manifest.json
    asset_files = assets_sub.get("packs", 0) + assets_sub.get("video", 0) + 1
    res["computed_packaging"] = {"extras": extras, "asset_files": asset_files}

    if args.pkg_report and Path(args.pkg_report).is_file():
        pr = json.loads(Path(args.pkg_report).read_text(encoding="utf-8-sig"))
        st = pr.get("staging", {})
        res["pkg_report"] = {
            "staging_file_count": st.get("file_count"),
            "staging_total_bytes": st.get("total_bytes"),
            "asset_file_count": st.get("asset_file_count"),
            "asset_total_bytes": st.get("asset_total_bytes"),
            "extra_asset_file_count": st.get("extra_asset_file_count"),
            "extra_asset_total_bytes": st.get("extra_asset_total_bytes"),
            "package_sha256": (pr.get("package") or {}).get("sha256"),
            "package_bytes": (pr.get("package") or {}).get("bytes"),
            "elf_sha256": (pr.get("app") or {}).get("elf", {}).get("sha256"),
            "eboot_sha256": (pr.get("app") or {}).get("eboot", {}).get("sha256"),
            "sfo_sha256": ((pr.get("package") or {}).get("sfo") or {}).get("sha256"),
        }
        check("pkg_report.extras==computed", st.get("extra_asset_file_count") == extras,
              f"report={st.get('extra_asset_file_count')} computed={extras}")
        check("pkg_report.asset_files==computed", st.get("asset_file_count") == asset_files,
              f"report={st.get('asset_file_count')} computed={asset_files}")

    # eboot
    eboot = root / "eboot.bin"
    if eboot.is_file():
        eh, en = sha256_file(eboot)
        eb = eboot.read_bytes()
        tokens = {
            "app0_shaders_path": eb.count(b"/app0/assets/shaders"),
            "host_mangled_git_path": eb.count(b"C:/Program Files/Git"),
            "cdrive_dgps4_path": eb.count(b"C:/dgps4-a"),
            "lf_only": eb.count(b"\n"),
        }
        res["eboot"] = {"sha256": eh, "bytes": en, "tokens": tokens}
        check("eboot.bytes", en == 6904240, f"{en} vs 6904240 (final)")
        check("eboot.sha256", eh == "38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70", eh)
        check("eboot.clean_app0_shader_token", tokens["app0_shaders_path"] >= 1 and tokens["host_mangled_git_path"] == 0,
              json.dumps(tokens))
    else:
        check("eboot.present", False, "eboot.bin missing")

    # boot pins
    pins_res = {}
    for rel, (exp, n) in BOOT_PINS.items():
        p = root / rel
        if not p.is_file():
            pins_res[rel] = {"present": False}
            check(f"bootpin.{rel}", False, "ABSENT")
            continue
        h, sz = sha256_file(p)
        ok = (h == exp and sz == n)
        pins_res[rel] = {"present": True, "bytes": sz, "sha256": h, "ok": ok}
        check(f"bootpin.{rel}", ok, f"{sz} {h}")
    res["boot_pins"] = pins_res

    # shaders
    sh_res = {}
    for name, (exp, n) in SHADERS.items():
        p = root / "assets" / "shaders" / name
        if not p.is_file():
            sh_res[name] = {"present": False}
            check(f"shader.{name}", False, "ABSENT")
            continue
        h, sz = sha256_file(p)
        ok = (h == exp and sz == n)
        sh_res[name] = {"present": True, "bytes": sz, "sha256": h, "ok": ok}
        check(f"shader.{name}", ok, f"{sz} {h}")
    res["shaders"] = sh_res

    # movie manifests (3 copies)
    man_res = {}
    for rel in MANIFEST_RELPATHS:
        p = root / rel
        if not p.is_file():
            man_res[rel] = {"present": False}
            check(f"manifest.{rel}", False, "ABSENT")
            continue
        h, sz = sha256_file(p)
        m = json.loads(p.read_text(encoding="utf-8"))
        summ = m.get("summary", {})
        man_res[rel] = {
            "present": True, "bytes": sz, "sha256": h, "policy": m.get("policy"),
            "inputs": summ.get("inputs"), "outputs": summ.get("outputs"),
            "passed": summ.get("passed"), "failed": summ.get("failed"),
            "pack_digest_sha256": summ.get("pack_digest_sha256"),
            "input_bytes": summ.get("input_bytes"), "output_bytes": summ.get("output_bytes"),
        }
        check(f"manifest.{rel}", sz == 292017 and h == "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f",
              f"{sz} {h}")
    res["manifests"] = man_res

    # optional PARAM_SFO entry
    if args.pkg and args.pkgtool:
        env = dict(os.environ)
        env["DOTNET_ROLL_FORWARD"] = "Major"
        env["DOTNET_SYSTEM_GLOBALIZATION_INVARIANT"] = "1"
        with tempfile.TemporaryDirectory(prefix="par13_sfo_") as td:
            outp = Path(td) / "param_sfo.bin"
            r = subprocess.run([args.pkgtool, "pkg_extractentry", args.pkg, str(args.sfo_entry_id), str(outp)],
                               capture_output=True, text=True, env=env, timeout=180)
            if r.returncode == 0 and outp.is_file():
                b = outp.read_bytes()
                sfo = {"bytes": len(b), "sha256": hashlib.sha256(b).hexdigest(), "parse": parse_psf(b)}
                res["param_sfo_entry"] = sfo
                fields = sfo["parse"]["fields"]
                check("sfo.fields", fields.get("TITLE_ID") == "DGOD00001" and
                      fields.get("CONTENT_ID") == "IV0000-DGOD00001_00-DRUNKENGODDESS00" and
                      fields.get("TITLE") == "Drunken Goddess Reflux" and fields.get("APP_VER") in ("1.00", "01.00"),
                      json.dumps(fields))
                if "pkg_report" in res:
                    # informational: PkgTool rebuilds the PARAM_SFO entry at pkg_build, so the
                    # embedded entry hash differs from the staged sce_sys/param.sfo hash recorded
                    # in package-report.json; fields must still match. Recorded for the ledger.
                    sfo["matches_package_report_sfo_sha256"] = (
                        sfo["sha256"] == res["pkg_report"]["sfo_sha256"])
            else:
                check("sfo.extractentry", False, f"rc={r.returncode} {r.stderr[-200:]}")

    res["verdict"] = "PASS" if not failed else "MISMATCH"
    if args.json_out:
        Path(args.json_out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json_out).write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
    print(f"[par13-extract-audit] {res['verdict']} files={total_files} bytes={total_bytes} checks={len(res['checks'])} failed={len(res['mismatches'])}")
    for m in res["mismatches"]:
        print("  MISMATCH", m["name"], m["detail"])
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
