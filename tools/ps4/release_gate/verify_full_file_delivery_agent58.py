#!/usr/bin/env python3
"""p93 helper agent-58: fail-closed single-full-file delivery download audit.

User directive 19:02Z requires the interim TEST-ONLY package and the final v2.1
package to be delivered as **one full .pkg** on a >3 GiB host (no split parts).
This tool verifies the bytes actually downloaded from that host against the
expected package identity and the delivery metadata, and enforces the interim
``TEST-INCOMPLETE-NOT-RELEASE`` labeling when run in interim mode.

It does not trust any advertised hash: it re-hashes the downloaded file
(sha256 + md5 + size + PKG magic).  Exit 0 only when every check passes.

Modes
-----
``--mode interim`` (default):
  * size == 2,783,248,384 and sha256 == 6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191
  * md5 == b969116a7c79717b5c768f4bb501d628 (gofile upload metadata, if pinned)
  * PKG magic 7f434e54
  * filename contains TEST-INCOMPLETE-NOT-RELEASE
  * delivery metadata JSON (if given) declares the same size/md5 and a
    downloadPage on gofile.io; optional explicit sha256 if present must match.
``--mode generic``:
  * verifies against the caller-provided --expected-sha256/--expected-bytes
    (used for the final v2.1 full-file delivery once published).
  * delivery metadata (if given): gofile downloadPage, safecode contentCode,
    .pkg name, matching size and (when present) sha256/md5; label is optional
    but must NOT carry the interim ``TEST-INCOMPLETE-NOT-RELEASE`` marker.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

SCHEMA = "dgps4.p93.agent58-full-file-delivery/1"
TOOL = "tools/ps4/release_gate/verify_full_file_delivery_agent58.py"
SUBJECT_LABEL = "TEST-INCOMPLETE-NOT-RELEASE"
INTERIM_PKG_BYTES = 2783248384
INTERIM_PKG_SHA256 = "6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191"
INTERIM_PKG_MD5 = "b969116a7c79717b5c768f4bb501d628"
INTERIM_DELIVERY_NAME = "TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg"
PKG_MAGIC = b"\x7fCNT"
MD5_RE = re.compile(r"^[0-9a-f]{32}$")
SHA_RE = re.compile(r"^[0-9a-f]{64}$")


def utc_now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def file_digests(path: Path) -> dict[str, Any]:
    sha = hashlib.sha256()
    md5 = hashlib.md5()
    total = 0
    with path.open("rb") as handle:
        magic = handle.read(4)
        handle.seek(0)
        while True:
            block = handle.read(8 * 1024 * 1024)
            if not block:
                break
            total += len(block)
            sha.update(block)
            md5.update(block)
    return {
        "bytes": total,
        "sha256": sha.hexdigest(),
        "md5": md5.hexdigest(),
        "magic": magic.hex(),
    }


class Checks:
    def __init__(self) -> None:
        self.items: list[dict[str, Any]] = []

    def add(self, group: str, name: str, ok: bool, detail: str = "") -> bool:
        self.items.append({"group": group, "name": name, "ok": bool(ok),
                           "detail": str(detail)})
        return bool(ok)

    def eq(self, group: str, name: str, got: Any, want: Any, detail: str = "") -> bool:
        return self.add(group, name, got == want, detail or f"got={got!r} want={want!r}")

    def failures(self) -> list[dict[str, Any]]:
        return [item for item in self.items if not item["ok"]]


def load_delivery(path: Path) -> dict[str, Any]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("delivery metadata must be a JSON object")
    return raw


def audit_delivery_metadata(checks: "Checks", meta: dict[str, Any],
                            observed: dict[str, Any], mode: str) -> None:
    page = meta.get("downloadPage")
    checks.add("delivery", "delivery.downloadPage",
               isinstance(page, str) and page.startswith("https://gofile.io/d/"),
               f"downloadPage={page!r}")
    code = meta.get("contentCode")
    checks.add("delivery", "delivery.contentCode",
               isinstance(code, str) and bool(re.fullmatch(r"[A-Za-z0-9]{6,16}", code)),
               f"code={code!r}")
    name = meta.get("name")
    checks.add("delivery", "delivery.name",
               name == INTERIM_DELIVERY_NAME if mode == "interim"
               else isinstance(name, str) and name.endswith(".pkg"),
               f"name={name!r}")
    checks.eq("delivery", "delivery.size", meta.get("size"), observed["bytes"])
    advertised = meta.get("sha256")
    if mode == "interim":
        checks.eq("delivery", "delivery.md5", meta.get("md5"), observed["md5"])
        checks.eq("delivery", "delivery.md5_pin", observed["md5"], INTERIM_PKG_MD5)
        if advertised is not None:
            checks.eq("delivery", "delivery.sha256", advertised, observed["sha256"])
        if isinstance(meta.get("label"), str):
            checks.add("delivery", "delivery.label_metadata",
                       SUBJECT_LABEL in meta["label"], f"label={meta['label']!r}")
    else:
        # Final/generic delivery: label is optional, but the interim marker is
        # forbidden in both label and filename; advertised hashes must match.
        if isinstance(meta.get("label"), str):
            checks.add("delivery", "delivery.label_metadata",
                       SUBJECT_LABEL not in meta["label"],
                       f"label={meta['label']!r} (final delivery must not carry interim label)")
        checks.add("delivery", "delivery.name_not_interim",
                   SUBJECT_LABEL not in str(name), f"name={name!r}")
        if advertised is not None:
            checks.eq("delivery", "delivery.sha256", advertised, observed["sha256"])
        if meta.get("md5") is not None:
            checks.eq("delivery", "delivery.md5", meta.get("md5"), observed["md5"])


def run(args: argparse.Namespace) -> int:
    checks = Checks()
    path = Path(args.file)
    observed: dict[str, Any] = {}
    if not path.is_file():
        checks.add("file", "file.exists", False, f"missing {path}")
    else:
        observed = file_digests(path)
        checks.add("file", "file.exists", True, str(path))
        checks.eq("file", "file.magic", observed["magic"], PKG_MAGIC.hex())
    if args.mode == "interim":
        exp_sha = INTERIM_PKG_SHA256
        exp_bytes = INTERIM_PKG_BYTES
        checks.add("label", "label.filename",
                   SUBJECT_LABEL in path.name, f"name={path.name}")
    else:
        exp_sha = (args.expected_sha256 or "").strip().lower()
        exp_bytes = args.expected_bytes
        if not SHA_RE.fullmatch(exp_sha) or not exp_bytes or exp_bytes <= 0:
            print("error: --mode generic needs --expected-sha256 and --expected-bytes",
                  file=sys.stderr)
            return 2
    if observed:
        checks.eq("file", "file.bytes", observed["bytes"], exp_bytes)
        checks.eq("file", "file.sha256", observed["sha256"], exp_sha)
    meta = None
    if args.delivery_json:
        try:
            meta = load_delivery(Path(args.delivery_json))
            checks.add("delivery", "delivery.parse", True, args.delivery_json)
        except (OSError, ValueError) as exc:
            checks.add("delivery", "delivery.parse", False, str(exc))
    if meta is not None and observed:
        audit_delivery_metadata(checks, meta, observed, args.mode)

    failures = checks.failures()
    exit_code = 0 if (checks.items and not failures) else 1
    result = {
        "schema": SCHEMA,
        "tool": TOOL,
        "generated_utc": utc_now(),
        "mode": args.mode,
        "subject_label": SUBJECT_LABEL if args.mode == "interim" else None,
        "expected": {"bytes": exp_bytes, "sha256": exp_sha},
        "observed": observed,
        "delivery_metadata": meta,
        "verdict": "FULL_FILE_DELIVERY_PASS" if exit_code == 0 else "FULL_FILE_DELIVERY_FAIL",
        "exit_code": exit_code,
        "summary": {"passed": len(checks.items) - len(failures),
                    "failed": len(failures), "total": len(checks.items)},
        "checks": checks.items,
        "failures": failures,
    }
    text = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8", newline="\n")
    print(f"[agent58-delivery] {result['verdict']} mode={args.mode} "
          f"bytes={observed.get('bytes')} sha256={observed.get('sha256')} "
          f"checks={result['summary']['passed']}/{result['summary']['total']} "
          f"failed={len(failures)}")
    if args.verbose or exit_code != 0:
        for item in failures[:40]:
            print(f"  FAIL {item['group']}.{item['name']}: {item['detail']}")
    return exit_code


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--file", required=True, help="downloaded .pkg file")
    parser.add_argument("--mode", choices=("interim", "generic"), default="interim")
    parser.add_argument("--delivery-json", default=None,
                        help="delivery metadata JSON (downloadPage/contentCode/name/size/md5/label)")
    parser.add_argument("--expected-sha256", default=None)
    parser.add_argument("--expected-bytes", type=int, default=None)
    parser.add_argument("--json-out", default=None)
    parser.add_argument("--verbose", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    return run(build_parser().parse_args(argv))


if __name__ == "__main__":
    sys.exit(main())
