#!/usr/bin/env python3
"""Fail-closed release payload-shape guard for full-mode PS4 package builds.

A green PkgTool ``pkg_validate`` only proves container/digest integrity; it
does *not* prove that the staged payload contains the release boot assets,
movies manifest or shader set.  The repo-default full build on the merged
p95+p93 candidate (4bf6eace + d8d0a25f) produced a 103-file staging tree with
0 extras, 0/3 boot pins, no ``assets/prepared_movies_manifest.json`` and no
shaders while ``pkg_validate`` reported 28 OK / 0 FAIL -- the same crash-class
shape as the gofile interim TEST package 6c411665.

This guard inspects the ``package-report.json`` emitted by
``scripts/ps4/package_full.py`` and fails closed unless the release contract
is met:

* the three canonical boot pins are staged with their exact SHA-256:
  - ``analysis/gameplay/blueprint_probe.json``
  - ``analysis/gameplay/extracted/event_scripts/title.json``
  - ``analysis/video/video_inventory.json``
* the uniform720 prepared-movies manifest ``370f53cf...`` (292,017 B) is
  staged at ``assets/prepared_movies_manifest.json`` plus the two archive
  copies (``analysis/video/`` and ``movies/``)
* all seven canonical GNM shaders are staged with their exact SHA-256
* ``staging.extra_asset_file_count >= 321`` (the canonical runtime inputs:
  313 extra-file-list entries + 7 shaders + the assets manifest copy)

Exit codes: 0 PASS, 1 FAIL.  ``build-ps4-full-package.sh`` invokes this guard
for every real full-mode build; ``PS4_ALLOW_INCOMPLETE_PAYLOAD=1`` is the
explicit escape hatch for non-release development builds.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPORT_SCHEMA = "dg.ps4-package-report/1"

REQUIRED_BOOT_PINS: dict[str, str] = {
    "analysis/gameplay/blueprint_probe.json": (
        "f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9"
    ),
    "analysis/gameplay/extracted/event_scripts/title.json": (
        "f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d"
    ),
    "analysis/video/video_inventory.json": (
        "a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817"
    ),
}

REQUIRED_MANIFEST_SHA256 = (
    "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f"
)
REQUIRED_MANIFEST_PATHS: tuple[str, ...] = (
    "assets/prepared_movies_manifest.json",
    "analysis/video/prepared_movies_manifest.json",
    "movies/prepared_movies_manifest.json",
)

REQUIRED_SHADERS: dict[str, str] = {
    "assets/shaders/clear.frag.sb": (
        "be391a2b3606e4bc9d4142727384b420062429ca7346000ea4d17cfdaf1c2630"
    ),
    "assets/shaders/dg_2d.frag.sb": (
        "411de9fafa40b7ab4b07e1575cb021db0677ad91e871522bd7fef83167030192"
    ),
    "assets/shaders/dg_2d.vert.sb": (
        "7a93aa8f021362e376cd1f69c23a68f162e2526c58df1ce1d2b25f7dd459540d"
    ),
    "assets/shaders/dg_scene3d.frag.sb": (
        "3bde95459652b1471b6728f2da925dfcb42bb1a06cc32a3281b7a50b0a3e12fb"
    ),
    "assets/shaders/dg_scene3d.vert.sb": (
        "7842340086b0fd04ed37654515e40b6696b5ed60f60e5280306f9ccf47abc9e3"
    ),
    "assets/shaders/tri_static.frag.sb": (
        "a85b5ac8f4fd4089d3a8943e11f22c597705de02da05ea24567d046bdb93200f"
    ),
    "assets/shaders/tri_static.vert.sb": (
        "dbc2c7f4d19c29a23c5361049cd7dac299ed6c40f36dfc0e153ced7a9e13183c"
    ),
}

DEFAULT_MIN_EXTRAS = 321


def audit_report(report: dict, *, min_extras: int = DEFAULT_MIN_EXTRAS) -> dict:
    """Return a JSON-serialisable audit result for a package-report dict."""
    errors: list[str] = []
    checks: list[dict] = []

    def check(cid: str, ok: bool, detail: str) -> None:
        checks.append({"id": cid, "ok": bool(ok), "detail": detail})
        if not ok:
            errors.append(f"{cid}: {detail}")

    check("schema", report.get("schema") == REPORT_SCHEMA,
          f"got {report.get('schema')!r}")
    check("mode_full", report.get("mode") == "full",
          f"got {report.get('mode')!r}")
    check("dry_run_false", report.get("dry_run") is False,
          f"got {report.get('dry_run')!r}")

    staging = report.get("staging")
    if not isinstance(staging, dict):
        check("staging_present", False, "report has no staging object")
        return {"ok": False, "errors": errors, "checks": checks}

    extras_raw = staging.get("extras")
    if not isinstance(extras_raw, list):
        check("extras_list", False, "staging.extras is not a list")
        return {"ok": False, "errors": errors, "checks": checks}

    count_field = staging.get("extra_asset_file_count")
    check(
        "extras_count_field_matches_list",
        count_field == len(extras_raw),
        f"extra_asset_file_count={count_field!r} len(extras)={len(extras_raw)}",
    )
    check(
        "extras_min_count",
        isinstance(count_field, int) and count_field >= min_extras,
        f"extra_asset_file_count={count_field!r} required>={min_extras}",
    )

    by_path: dict[str, dict] = {}
    duplicates: list[str] = []
    for entry in extras_raw:
        if not isinstance(entry, dict) or not isinstance(entry.get("path"), str):
            errors.append(f"malformed extra entry: {entry!r}")
            continue
        path = entry["path"]
        if path in by_path:
            duplicates.append(path)
        by_path[path] = entry
    check("extras_unique_paths", not duplicates,
          f"duplicate staged paths: {sorted(set(duplicates))[:8]}")

    def verify_pinned(label: str, expected: dict[str, str]) -> None:
        for path, sha in sorted(expected.items()):
            entry = by_path.get(path)
            if entry is None:
                check(f"{label}:{path}", False, "missing from staging.extras")
                continue
            got = entry.get("sha256")
            check(f"{label}:{path}", got == sha,
                  f"sha256={got!r} expected={sha}")

    verify_pinned("boot_pin", REQUIRED_BOOT_PINS)
    verify_pinned(
        "manifest",
        {path: REQUIRED_MANIFEST_SHA256 for path in REQUIRED_MANIFEST_PATHS},
    )
    verify_pinned("shader", REQUIRED_SHADERS)

    return {
        "ok": not errors,
        "errors": errors,
        "checks": checks,
        "summary": {
            "mode": report.get("mode"),
            "dry_run": report.get("dry_run"),
            "extra_asset_file_count": count_field,
            "extra_entries": len(extras_raw),
            "min_extras": min_extras,
            "required_boot_pins": len(REQUIRED_BOOT_PINS),
            "required_manifest_paths": len(REQUIRED_MANIFEST_PATHS),
            "required_shaders": len(REQUIRED_SHADERS),
            "failed_checks": sum(1 for c in checks if not c["ok"]),
            "total_checks": len(checks),
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Fail-closed release payload-shape guard for full-mode PS4 "
            "package-report.json files."
        )
    )
    parser.add_argument("--report", required=True, help="package-report.json path")
    parser.add_argument(
        "--min-extras", type=int, default=DEFAULT_MIN_EXTRAS,
        help=f"minimum staged extra files (default {DEFAULT_MIN_EXTRAS})",
    )
    parser.add_argument("--json", action="store_true", help="emit JSON result")
    args = parser.parse_args(argv)

    report_path = Path(args.report)
    if not report_path.is_file():
        result = {
            "ok": False,
            "errors": [f"report not found: {report_path}"],
            "checks": [],
            "summary": None,
        }
    else:
        try:
            report = json.loads(report_path.read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001 - report parse failure is fatal
            result = {
                "ok": False,
                "errors": [f"report unreadable: {exc}"],
                "checks": [],
                "summary": None,
            }
        else:
            result = audit_report(report, min_extras=args.min_extras)

    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        summary = result.get("summary") or {}
        for item in result["checks"]:
            status = "OK  " if item["ok"] else "FAIL"
            print(f"[{status}] {item['id']}: {item['detail']}")
        for err in result["errors"][:20]:
            print(f"[guard-error] {err}", file=sys.stderr)
        if result["ok"]:
            print(
                "[release-payload-guard] PASS: "
                f"extras={summary.get('extra_asset_file_count')} "
                f"boot_pins={summary.get('required_boot_pins')}/"
                f"{summary.get('required_boot_pins')} "
                f"manifest_copies={summary.get('required_manifest_paths')} "
                f"shaders={summary.get('required_shaders')} "
                f"checks={summary.get('total_checks')}"
            )
        else:
            print(
                "[release-payload-guard] FAIL: "
                f"{summary.get('failed_checks', len(result['errors']))} failed "
                f"check(s); extras={summary.get('extra_asset_file_count')} "
                "(pass PS4_ALLOW_INCOMPLETE_PAYLOAD=1 only for non-release builds)",
                file=sys.stderr,
            )
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
