#!/usr/bin/env python3
"""P12-B: compare independently rebuilt GNM .sb shaders against the manifest and PKG staging report.

The rebuilt .sb files are produced by running the candidate's
``src/render/ps4/scripts/compile_shaders.py`` with pinned glslang + freshly
built ``opengnm-psbc``. This script does not rebuild anything; it records exact
sizes/hashes and verifies they match:

* every entry in the candidate ``reports/evidence/p92/shader-manifest.json``;
* optionally the ``kind == "shader"`` staged extras in a ``package-report.json``;
* optionally an expected manifest file sha256 (canonical pin ``8cfd506e...``).

Exit code 0 only when every check matches.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: pathlib.Path) -> str:
    return sha256_bytes(path.read_bytes())


def newline_style(data: bytes) -> str:
    crlf = data.count(b"\r\n")
    lone_lf = data.replace(b"\r\n", b"").count(b"\n")
    lone_cr = data.replace(b"\r\n", b"").count(b"\r")
    if crlf and not lone_lf and not lone_cr:
        return "crlf"
    if lone_lf and not crlf and not lone_cr:
        return "lf"
    return "mixed"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--rebuilt-dir", required=True, help="Directory of rebuilt .sb files")
    ap.add_argument("--manifest", required=True, help="Candidate shader-manifest.json")
    ap.add_argument(
        "--pinned-manifest",
        default=None,
        help="Optional canonical manifest bytes regenerated from the rebuilt .sb set "
        "(e.g. CRLF bytes with pin sha256 8cfd506e...)",
    )
    ap.add_argument("--package-report", default=None, help="Optional PKG package-report.json")
    ap.add_argument(
        "--expected-manifest-sha256",
        default=None,
        help="Optional expected sha256 of the pinned manifest file bytes "
        "(or --manifest when --pinned-manifest is omitted)",
    )
    ap.add_argument("--out", required=True, help="Output JSON evidence path")
    args = ap.parse_args()

    rebuilt = pathlib.Path(args.rebuilt_dir)
    manifest_path = pathlib.Path(args.manifest)
    manifest_raw = manifest_path.read_bytes()
    manifest_sha = sha256_bytes(manifest_raw)
    man = json.loads(manifest_raw.decode("utf-8"))

    pkg_shaders = {}
    pkg_report_note = None
    if args.package_report:
        pkg_path = pathlib.Path(args.package_report)
        pkg = json.loads(pkg_path.read_text(encoding="utf-8"))
        pkg_shaders = {
            f["path"].split("/")[-1]: f
            for f in pkg.get("staging", {}).get("files", [])
            if f.get("kind") == "shader"
        }
        pkg_report_note = str(pkg_path)

    rebuilt_names = {p.name for p in rebuilt.glob("*.sb")}
    manifest_names = {e["file"] for e in man.get("shaders", [])}
    rows = []
    all_ok = rebuilt_names == manifest_names
    for entry in man.get("shaders", []):
        name = entry["file"]
        path = rebuilt / name
        exists = path.is_file()
        data = path.read_bytes() if exists else b""
        sha = sha256_bytes(data) if exists else None
        match = (
            exists
            and len(data) == entry.get("size")
            and sha == entry.get("sha256")
        )
        row = {
            "file": name,
            "exists": exists,
            "bytes": len(data) if exists else None,
            "manifest_bytes": entry.get("size"),
            "manifest_sha256": entry.get("sha256"),
            "sha256": sha,
            "match": match,
        }
        if args.package_report:
            pkg = pkg_shaders.get(name)
            pkg_bytes = pkg.get("bytes", pkg.get("size")) if pkg else None
            row["pkg_staged_size"] = pkg_bytes
            row["pkg_staged_sha256"] = pkg.get("sha256") if pkg else None
            row["pkg_staged_match"] = bool(
                pkg and pkg_bytes == len(data) and pkg.get("sha256") == sha
            )
            all_ok = all_ok and row["pkg_staged_match"]
        rows.append(row)
        all_ok = all_ok and match

    pinned = None
    pinned_ok = None
    if args.pinned_manifest:
        pp = pathlib.Path(args.pinned_manifest)
        praw = pp.read_bytes()
        psha = sha256_bytes(praw)
        try:
            pman = json.loads(praw.decode("utf-8"))
        except Exception:
            pman = None
        pinned = {
            "path": str(pp),
            "bytes": len(praw),
            "sha256": psha,
            "newline_style": newline_style(praw),
            "json_equal_to_manifest": pman == man,
            "entries": len(pman.get("shaders", [])) if isinstance(pman, dict) else None,
        }
        pinned_ok = pinned["json_equal_to_manifest"]
        all_ok = all_ok and pinned_ok

    expected_manifest_ok = None
    if args.expected_manifest_sha256:
        checked_sha = pinned["sha256"] if pinned else manifest_sha
        expected_manifest_ok = checked_sha == args.expected_manifest_sha256
        all_ok = all_ok and expected_manifest_ok

    out = {
        "schema": "par12-agent56-shader-compare/3",
        "rebuilt_dir": str(rebuilt),
        "rebuilt_files": sorted(rebuilt_names),
        "manifest": str(manifest_path),
        "manifest_bytes": len(manifest_raw),
        "manifest_sha256": manifest_sha,
        "manifest_newline_style": newline_style(manifest_raw),
        "pinned_manifest": pinned,
        "expected_manifest_sha256": args.expected_manifest_sha256,
        "expected_manifest_match": expected_manifest_ok,
        "manifest_target": man.get("target"),
        "manifest_entries": len(man.get("shaders", [])),
        "package_report": pkg_report_note,
        "pkg_shader_entries": len(pkg_shaders) if args.package_report else None,
        "rows": rows,
        "all_ok": all_ok,
    }
    out_path = pathlib.Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps(out, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    for row in rows:
        print(
            f"{'OK ' if row['match'] else 'BAD'} {row['file']}: "
            f"{row['bytes']}/{row['manifest_bytes']} bytes sha256={row['sha256']}"
        )
    print(
        f"manifest: {len(manifest_raw)} bytes sha256={manifest_sha} "
        f"newlines={out['manifest_newline_style']} entries={len(rows)}"
    )
    if pinned:
        print(
            f"pinned manifest: {pinned['bytes']} bytes sha256={pinned['sha256']} "
            f"newlines={pinned['newline_style']} json_equal={pinned['json_equal_to_manifest']} "
            f"expected_match={expected_manifest_ok}"
        )
    print(f"all_ok={all_ok}")
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
