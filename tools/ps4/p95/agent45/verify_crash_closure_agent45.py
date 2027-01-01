#!/usr/bin/env python3
"""agent-45 p95 helper: independent crash-fix closure checks on the extracted
canonical v2.1 PS4 package payload (and optional full PKG).

Checks, against observed bytes only (no network, no invented values):
  * 3 expected /app0 boot pins present with expected sha256 prefixes
  * manifest sha256 / size / policy / video count
  * eboot sha256 / size and host-mangled shader token scan
  * count of JSON files inside the payload still referencing the stale
    action-policy manifest digest 1df0c144...
  * optional full PKG sha256 / size
Exit code 0 only if every hard check passes.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

EXPECT = {
    "boot_pins": {
        "analysis/gameplay/blueprint_probe.json": "f65d1295",
        "analysis/gameplay/extracted/event_scripts/title.json": "f393fbe3",
        "analysis/video/video_inventory.json": "a706f8b9",
    },
    "manifest": "370f53cf",
    "eboot": "38ff5b9e",
    "pkg": "c1d9a22a",
    "pkg_bytes": 2784952320,
    "manifest_bytes": 292017,
    "stale_manifest_prefix": "1df0c144",
    "host_mangled_token": "C:/Program Files/Git/app0/assets/shaders",
    "clean_shader_token": "/app0/assets/shaders",
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--uroot", required=True, help="extracted package payload root")
    ap.add_argument("--pkg", default="", help="optional full .pkg file to hash")
    ap.add_argument("--json-out", default="", help="write JSON report here")
    args = ap.parse_args(argv)

    uroot = Path(args.uroot)
    checks = []

    def add(cid, ok, detail):
        checks.append({"id": cid, "ok": bool(ok), "detail": detail})

    add("uroot_exists", uroot.is_dir(), str(uroot))
    if not uroot.is_dir():
        print("uroot missing", file=sys.stderr)
        return 2

    boot = {}
    for rel, prefix in EXPECT["boot_pins"].items():
        p = uroot / rel
        if p.is_file():
            h = sha256_file(p)
            boot[rel] = {"present": True, "bytes": p.stat().st_size, "sha256": h}
            add(f"boot_pin:{rel}", h.startswith(prefix),
                f"sha256={h[:16]} expected_prefix={prefix}")
        else:
            boot[rel] = {"present": False}
            add(f"boot_pin:{rel}", False, "missing")

    man_path = uroot / "assets" / "prepared_movies_manifest.json"
    manifest = {"present": man_path.is_file()}
    if man_path.is_file():
        mh = sha256_file(man_path)
        mdata = json.loads(man_path.read_text(encoding="utf-8-sig"))
        vids = mdata.get("videos") or mdata.get("movies") or []
        manifest.update({
            "bytes": man_path.stat().st_size,
            "sha256": mh,
            "policy": mdata.get("policy"),
            "videos": len(vids),
        })
        add("manifest_sha256", mh.startswith(EXPECT["manifest"]),
            f"sha256={mh[:16]} expected_prefix={EXPECT['manifest']}")
        add("manifest_bytes", man_path.stat().st_size == EXPECT["manifest_bytes"],
            f"bytes={man_path.stat().st_size} expected={EXPECT['manifest_bytes']}")
        add("manifest_policy", mdata.get("policy") == "uniform720",
            f"policy={mdata.get('policy')}")
        add("manifest_video_count", len(vids) == 85, f"videos={len(vids)}")
    else:
        add("manifest_sha256", False, "missing")

    eb = uroot / "eboot.bin"
    eboot = {"present": eb.is_file()}
    if eb.is_file():
        raw = eb.read_bytes()
        eh = hashlib.sha256(raw).hexdigest()
        host_tok = raw.count(EXPECT["host_mangled_token"].encode("ascii"))
        clean_tok = raw.count(EXPECT["clean_shader_token"].encode("ascii"))
        eboot.update({
            "bytes": len(raw), "sha256": eh,
            "host_mangled_token_count": host_tok,
            "clean_shader_token_count": clean_tok,
        })
        add("eboot_sha256", eh.startswith(EXPECT["eboot"]),
            f"sha256={eh[:16]} expected_prefix={EXPECT['eboot']}")
        add("eboot_no_host_mangled_shader_path", host_tok == 0,
            f"count={host_tok}")
        add("eboot_clean_shader_token_present", clean_tok == 1,
            f"count={clean_tok}")
    else:
        add("eboot_sha256", False, "missing")

    stale_refs = 0
    json_files = 0
    for p in uroot.rglob("*.json"):
        try:
            if p.stat().st_size > 1_000_000:
                continue
            json_files += 1
            if EXPECT["stale_manifest_prefix"] in p.read_bytes().decode("utf-8", "ignore"):
                stale_refs += 1
        except OSError:
            continue
    add("no_stale_manifest_digest_refs", stale_refs == 0,
        f"json_files_scanned={json_files} stale_refs={stale_refs}")

    pkg_info = None
    if args.pkg:
        pp = Path(args.pkg)
        if pp.is_file():
            ph = sha256_file(pp)
            pkg_info = {"present": True, "bytes": pp.stat().st_size, "sha256": ph}
            add("pkg_sha256", ph.startswith(EXPECT["pkg"]),
                f"sha256={ph[:16]} expected_prefix={EXPECT['pkg']}")
            add("pkg_bytes", pp.stat().st_size == EXPECT["pkg_bytes"],
                f"bytes={pp.stat().st_size} expected={EXPECT['pkg_bytes']}")
        else:
            pkg_info = {"present": False}
            add("pkg_sha256", False, "missing")

    failed = [c for c in checks if not c["ok"]]
    report = {
        "schema": "dgps4.p95.agent45.crash-closure-verify/1",
        "expect": EXPECT,
        "manifest": manifest,
        "boot_pins": boot,
        "eboot": eboot,
        "pkg": pkg_info,
        "checks": checks,
        "summary": {
            "checks_total": len(checks),
            "checks_passed": len(checks) - len(failed),
            "checks_failed": len(failed),
            "failed": [c["id"] for c in failed],
            "verdict": "PASS" if not failed else "FAIL",
        },
    }
    text = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.json_out:
        Path(args.json_out).write_text(text, encoding="utf-8", newline="\n")
    print(text)
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
