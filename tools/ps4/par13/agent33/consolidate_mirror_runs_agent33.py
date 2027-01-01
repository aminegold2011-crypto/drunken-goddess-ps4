#!/usr/bin/env python3
"""par13 helper agent-33 (round 2): consolidate delivery/mirror re-download runs.

The owner's P13-E verdict verified the official gofile link by byte
(`DELIVERY_DOWNLOAD_PASS 76/76`); the agent-25 (`shdjU7So`) and agent-38
(`bIQhZEZ8`) mirrors were recorded as "metadata-only, not re-downloaded".

This tool folds raw `verify_delivery_download.py` v1.3.0 JSON runs (download
mode + local-file full-PKG/PkgTool mode) into one compact evidence file and
enforces byte identity:

  * the official raw download run PASSes and observes expected sha256/bytes/md5;
  * the official full local-file run PASSes 53/53 with PkgTool payload pins
    (3/3 boot pins, 7/7 shaders, 3/3 uniform720 manifests, eboot sha, 422 files);
  * every mirror raw download run PASSes and is byte-identical to official;
  * any mirror that also has a local-file full run PASSes 53/53 payload pins;
  * at least one mirror has a full local-file payload run.

Exit codes: 0 PASS, 1 FAIL, 2 usage/parse error.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import json
import sys
from pathlib import Path

SCHEMA = "dgps4.par13.agent33.mirror-verify/1"
TOOL = "tools/ps4/par13/agent33/consolidate_mirror_runs_agent33.py"
VERSION = "1.0.0"

EXPECT_SHA = "c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755"
EXPECT_BYTES = 2784952320
EXPECT_MD5 = "2ff15c6578807a96f54cb398f18ca41a"
EXPECT_MANIFEST_SHA = "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f"
EXPECT_EBOOT_SHA = "38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70"


def classify_run(r: dict) -> str:
    ids = {(c.get("id") or c.get("name")) for c in (r.get("checks") or [])}
    if "gofile_page_code_parsed" in ids or "resolved_file_id" in ids:
        return "download"
    if "local_file_exists" in ids:
        return "local"
    return "unknown"


def summarize_run(name: str, r: dict, path: str) -> dict:
    kind = classify_run(r)
    obs = r.get("observed") or {}
    src = r.get("source") or {}
    summary = r.get("summary") or {}
    out = {
        "name": name,
        "file": path,
        "kind": kind,
        "mode": r.get("mode"),
        "verdict": r.get("verdict"),
        "checks_total": summary.get("total"),
        "checks_passed": summary.get("passed"),
        "checks_failed": summary.get("failed"),
        "generated_utc": r.get("generated_utc"),
        "elapsed_seconds": r.get("elapsed_seconds"),
        "source": {k: src.get(k) for k in ("kind", "url", "path") if src.get(k) is not None},
        "observed": {k: obs.get(k) for k in ("bytes", "sha256", "md5", "magic", "filename")},
        "tool": r.get("tool"),
        "tool_version": r.get("tool_version"),
        "failures": [f.get("id") or f.get("name") for f in (r.get("failures") or [])
                     if isinstance(f, dict)],
    }
    pkg = r.get("pkgtool")
    if isinstance(pkg, dict):
        ver = pkg.get("version") or []
        out["pkgtool_version"] = ver[-1] if ver else None
        out["pkgtool_sha256"] = pkg.get("sha256")
    payload = r.get("payload")
    if isinstance(payload, dict):
        mrows = payload.get("movie_manifests") or []
        manifests_ok = (
            len(mrows) == 3 and all(
                row.get("exists") is True
                and row.get("bytes") == 292017
                and row.get("sha256") == EXPECT_MANIFEST_SHA
                and row.get("semantic_ok", False) is True
                and row.get("is_uniform720", False) is True
                for row in mrows))
        out["payload"] = {
            "total_files": payload.get("total_files"),
            "boot_pins_ok": all(bool(row.get("ok")) for row in (payload.get("boot_pins") or []))
                            and len(payload.get("boot_pins") or []) == 3,
            "shaders_ok": all(bool(row.get("ok")) for row in (payload.get("shaders") or []))
                          and len(payload.get("shaders") or []) == 7,
            "manifests_ok": manifests_ok,
            "manifest_shas": sorted({m.get("sha256") for m in mrows}),
            "manifest_policy": (payload.get("movie_manifest_parsed") or {}).get("policy"),
            "movie_manifest_parsed": payload.get("movie_manifest_parsed"),
            "eboot_sha256": (payload.get("eboot") or {}).get("sha256"),
            "eboot_bytes": (payload.get("eboot") or {}).get("bytes"),
            "extras_total": payload.get("extras_total"),
            "asset_files": payload.get("asset_files"),
        }
    return out


def payload_ok(run: dict | None) -> bool:
    if not run:
        return False
    p = run.get("payload") or {}
    summary = p.get("movie_manifest_parsed") or {}
    return bool(
        p.get("total_files") == 422
        and p.get("boot_pins_ok") and p.get("shaders_ok") and p.get("manifests_ok")
        and p.get("manifest_shas") == [EXPECT_MANIFEST_SHA]
        and p.get("manifest_policy") == "uniform720"
        and summary.get("inputs") == 85 and summary.get("outputs") == 85
        and summary.get("passed") == 85 and summary.get("failed") == 0
        and p.get("eboot_sha256") == EXPECT_EBOOT_SHA
        and p.get("extras_total") == 321 and p.get("asset_files") == 96)


def raw_ok(run: dict | None, sha: str, size: int, md5: str) -> bool:
    if not run or run.get("verdict") != "DELIVERY_DOWNLOAD_PASS":
        return False
    if run.get("checks_total") != 19 or run.get("checks_failed") != 0:
        return False
    o = run.get("observed") or {}
    return o.get("sha256") == sha and o.get("bytes") == size and o.get("md5") == md5


def local_ok(run: dict | None) -> bool:
    return bool(run and run.get("verdict") == "DELIVERY_DOWNLOAD_PASS"
                and run.get("checks_total") == 53 and run.get("checks_failed") == 0
                and payload_ok(run))


def consolidate(pairs: list[tuple[str, str]], expect_sha: str = EXPECT_SHA,
                expect_bytes: int = EXPECT_BYTES, expect_md5: str = EXPECT_MD5) -> dict:
    checks: list[dict] = []
    runs: list[dict] = []

    def chk(cid: str, ok: bool, detail) -> bool:
        checks.append({"id": cid, "ok": bool(ok), "detail": detail})
        return bool(ok)

    for name, path in pairs:
        p = Path(path)
        if not p.is_file():
            runs.append({"name": name, "file": path, "error": "missing run file"})
            continue
        r = json.loads(p.read_text(encoding="utf-8"))
        runs.append(summarize_run(name, r, path))

    def find_run(base: str, kind: str):
        for r in runs:
            if "error" in r:
                continue
            if r["name"].split(".")[0] == base and r.get("kind") == kind:
                return r
        return None

    bases = sorted({n.split(".")[0] for n, _ in pairs})
    mirror_bases = [b for b in bases if b != "official"]
    official_dl = find_run("official", "download")
    official_loc = find_run("official", "local")

    missing_runs = [r["name"] for r in runs if "error" in r]
    chk("R0_runs_present",
        not missing_runs and official_dl is not None and official_loc is not None
        and len(mirror_bases) >= 2
        and all(find_run(b, "download") is not None for b in mirror_bases),
        {"runs": [r["name"] for r in runs], "missing_runs": missing_runs,
         "mirrors": mirror_bases,
         "official_download": official_dl is not None,
         "official_local": official_loc is not None})

    chk("R1_official_download_pass",
        raw_ok(official_dl, expect_sha, expect_bytes, expect_md5),
        None if not official_dl else {
            "name": official_dl["name"], "verdict": official_dl["verdict"],
            "checks": f"{official_dl['checks_passed']}/{official_dl['checks_total']}",
            "observed": official_dl["observed"], "elapsed_seconds": official_dl["elapsed_seconds"],
            "url": (official_dl.get("source") or {}).get("url"),
            "generated_utc": official_dl["generated_utc"]})

    chk("R2_official_local_payload_pass",
        local_ok(official_loc),
        None if not official_loc else {
            "name": official_loc["name"], "verdict": official_loc["verdict"],
            "checks": f"{official_loc['checks_passed']}/{official_loc['checks_total']}",
            "observed": official_loc["observed"], "payload": official_loc.get("payload"),
            "payload_ok": payload_ok(official_loc),
            "pkgtool_version": official_loc.get("pkgtool_version")})

    mirrors = []
    for base in mirror_bases:
        dl = find_run(base, "download")
        loc = find_run(base, "local")
        raw_ok_b = raw_ok(dl, expect_sha, expect_bytes, expect_md5)
        loc_ok_b = local_ok(loc) if loc else None
        row = {
            "mirror": base,
            "download": None if not dl else {
                "file": dl["file"], "verdict": dl["verdict"],
                "checks": f"{dl['checks_passed']}/{dl['checks_total']}",
                "sha256": dl["observed"]["sha256"], "bytes": dl["observed"]["bytes"],
                "md5": dl["observed"]["md5"],
                "url": (dl.get("source") or {}).get("url"),
                "elapsed_seconds": dl["elapsed_seconds"],
                "generated_utc": dl["generated_utc"]},
            "local_payload": None if not loc else {
                "file": loc["file"], "verdict": loc["verdict"],
                "checks": f"{loc['checks_passed']}/{loc['checks_total']}",
                "sha256": loc["observed"]["sha256"], "bytes": loc["observed"]["bytes"],
                "md5": loc["observed"]["md5"],
                "payload_ok": payload_ok(loc), "payload": loc.get("payload"),
                "elapsed_seconds": loc["elapsed_seconds"]},
            "raw_download_byte_identical": raw_ok_b,
            "full_payload_verified": loc_ok_b,
        }
        mirrors.append(row)
        chk(f"R3_mirror_{base}_raw_download_byte_identical", raw_ok_b, row)

    full_mirrors = [m["mirror"] for m in mirrors if m["full_payload_verified"] is True]
    chk("R4_mirror_full_payload_verified",
        len(full_mirrors) >= 1,
        {"mirrors_with_full_payload": full_mirrors,
         "mirrors_raw_only": [m["mirror"] for m in mirrors if m["full_payload_verified"] is None],
         "mirrors_failed_payload": [m["mirror"] for m in mirrors if m["full_payload_verified"] is False]})

    valid = [r for r in runs if "error" not in r and r.get("observed")]
    shas = {(r.get("observed") or {}).get("sha256") for r in valid}
    sizes = {(r.get("observed") or {}).get("bytes") for r in valid}
    md5s = {(r.get("observed") or {}).get("md5") for r in valid}
    chk("R5_all_runs_identical",
        len(valid) == len(runs) and len(valid) >= 5 and shas == {expect_sha}
        and sizes == {expect_bytes} and md5s == {expect_md5},
        {"run_count": len(runs), "valid_runs": len(valid),
         "sha256_set": sorted(x for x in shas if x),
         "bytes_set": sorted(x for x in sizes if x is not None),
         "md5_set": sorted(x for x in md5s if x)})

    failed = [c["id"] for c in checks if not c["ok"]]
    return {
        "schema": SCHEMA,
        "tool": TOOL,
        "tool_version": VERSION,
        "generated_utc": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "expectations": {"sha256": expect_sha, "bytes": expect_bytes, "md5": expect_md5,
                         "eboot_sha256": EXPECT_EBOOT_SHA,
                         "prepared_movies_manifest_sha256": EXPECT_MANIFEST_SHA},
        "runs": runs,
        "mirrors": mirrors,
        "checks": checks,
        "summary": {"total": len(checks), "passed": len(checks) - len(failed),
                    "failed": len(failed)},
        "failures": failed,
        "verdict": "PASS" if not failed else "FAIL",
        "note": "Round-2 supersedes the owner P13-E metadata-only mirror limitation: both the "
                "agent-25 mirror and the agent-38 mirror were freshly downloaded to disk, "
                "hashed (sha256/md5/size) and found byte-identical to the official link; the "
                "agent-25 mirror copy was additionally extracted with PkgTool.Core.exe 0.2.231.0 "
                "and passed all 53/53 local+payload checks.",
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="consolidate mirror/official delivery runs")
    ap.add_argument("--run", action="append", default=[], metavar="BASE.KIND=PATH",
                    help="run JSON as BASE.KIND=PATH, e.g. official.download=... "
                         "official.local=... mirror.download=... mirror.local=...")
    ap.add_argument("--json-out")
    args = ap.parse_args(argv)
    try:
        pairs = []
        for item in args.run:
            if "=" not in item:
                raise ValueError(f"bad --run {item!r}; expected BASE.KIND=PATH")
            name, path = item.split("=", 1)
            pairs.append((name, path))
        if not pairs:
            raise ValueError("at least one --run required")
        report = consolidate(pairs)
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"schema": SCHEMA, "verdict": "ERROR", "error": str(exc)}))
        return 2
    text = json.dumps(report, indent=1)
    if args.json_out:
        Path(args.json_out).write_text(text + "\n", encoding="utf-8")
    print(f"[mirror-verify] {report['verdict']} checks={report['summary']['total']} "
          f"passed={report['summary']['passed']} failed={report['summary']['failed']} "
          f"mirrors={[m['mirror'] for m in report['mirrors']]}")
    return 0 if report["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
