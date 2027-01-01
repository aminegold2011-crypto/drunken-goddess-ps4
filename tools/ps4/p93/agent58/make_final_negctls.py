#!/usr/bin/env python3
"""Build final-shaped negative-control metadata dirs for agent-58 P93-22.

Committed copy of the script run on agent-58 for the final canonical artifact
(evidence: analysis/release_gate/p93_agent58_final_negctl_*.json). Override
DGPS4_ROOT when replaying on another checkout/RDP.

Inputs: canonical work_p93/final_release_stage/* metadata (from a30 release_stage_single)
        + fresh official-link PKG (2,784,952,320 B c1d9a22a...).
Outputs (under work_p93/):
  negctl_split/   split-schema release-manifest + dummy .part-aa/.part-ab files
  negctl_missing_boot/  package-report with title.json removed from staging.extras
                        (self-consistent hashes/sums; PKG bytes untouched)
  negctl_stale_elf/     metadata copy for stale-ELF-pin run (reuses canonical)
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
from pathlib import Path

ROOT = Path(os.environ.get("DGPS4_ROOT", r"C:\dgps4-a58"))
STAGE = ROOT / "work_p93" / "final_release_stage"
PKG_NAME = "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg"


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for block in iter(lambda: f.read(8 * 1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def copy_meta(dst: Path) -> None:
    if dst.exists():
        shutil.rmtree(dst)
    dst.mkdir(parents=True)
    for name in ("package-report.json", "build-info.txt", "reproduce.sh",
                 "release-manifest.json", "SHA256SUMS.txt"):
        shutil.copy2(STAGE / name, dst / name)


def rewrite_sums(dst: Path) -> None:
    """Regenerate SHA256SUMS.txt from the metadata files in dst (full pkg untouched)."""
    manifest = json.loads((dst / "release-manifest.json").read_text(encoding="utf-8"))
    pkg = manifest["package"]
    lines = [
        f"# full_package={pkg['name']} bytes={pkg['bytes']} sha256={pkg['sha256']}",
        "# single-file release: ONE full .pkg, no split parts",
        f"{pkg['sha256']}  {pkg['name']}",
    ]
    for name in ("package-report.json", "build-info.txt", "reproduce.sh"):
        lines.append(f"{sha256_file(dst / name)}  {name}")
    lines.append(f"{sha256_file(dst / 'release-manifest.json')}  release-manifest.json")
    (dst / "SHA256SUMS.txt").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def main() -> int:
    pkg_meta = json.loads((STAGE / "release-manifest.json").read_text(encoding="utf-8"))
    pkg = pkg_meta["package"]

    # --- 1) split negative control: split manifest + part files ------------
    split_dir = ROOT / "work_p93" / "negctl_split"
    copy_meta(split_dir)
    report = json.loads((split_dir / "package-report.json").read_text(encoding="utf-8"))
    # Split manifest (dg.ps4-release-split/1): two parts summing to package bytes.
    part_aa_bytes = 1992294400
    part_ab_bytes = pkg["bytes"] - part_aa_bytes
    files_meta = []
    for name in ("package-report.json", "build-info.txt", "reproduce.sh"):
        p = split_dir / name
        files_meta.append({"name": name, "bytes": p.stat().st_size, "sha256": sha256_file(p)})
    split_manifest = {
        "schema": "dg.ps4-release-split/1",
        "generated_utc": "2027-01-01T00:55:25Z",
        "package": pkg,
        "split": {"chunk_bytes": part_aa_bytes, "part_size_limit_bytes": 2147483648,
                  "part_count": 2},
        "parts": [
            {"name": PKG_NAME + ".part-aa", "bytes": part_aa_bytes, "sha256": "aa" * 32},
            {"name": PKG_NAME + ".part-ab", "bytes": part_ab_bytes, "sha256": "bb" * 32},
        ],
        "files": files_meta,
    }
    (split_dir / "release-manifest.json").write_text(
        json.dumps(split_manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    # Dummy split part files (not real payload chunks; this is a delivery-shape negative control).
    (split_dir / (PKG_NAME + ".part-aa")).write_bytes(b"\x7fCNT" + bytes(256))
    (split_dir / (PKG_NAME + ".part-ab")).write_bytes(b"\x7fCNT" + bytes(256))
    rewrite_sums(split_dir)

    # --- 2) missing boot negative control ----------------------------------
    boot_dir = ROOT / "work_p93" / "negctl_missing_boot"
    copy_meta(boot_dir)
    rep = json.loads((boot_dir / "package-report.json").read_text(encoding="utf-8"))
    target = "analysis/gameplay/extracted/event_scripts/title.json"
    extras = rep["staging"]["extras"]
    before = len(extras)
    rep["staging"]["extras"] = [e for e in extras if not (isinstance(e, dict) and e.get("path") == target)]
    removed = before - len(rep["staging"]["extras"])
    assert removed == 1, f"expected one boot extra removed, got {removed}"
    rep["extra_asset_file_count"] = len(rep["staging"]["extras"])
    (boot_dir / "package-report.json").write_text(
        json.dumps(rep, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")
    # Re-hash package-report.json into manifest.files + rewrite sums
    man = json.loads((boot_dir / "release-manifest.json").read_text(encoding="utf-8"))
    pr = boot_dir / "package-report.json"
    for item in man["files"]:
        if item["name"] == "package-report.json":
            item["bytes"] = pr.stat().st_size
            item["sha256"] = sha256_file(pr)
    (boot_dir / "release-manifest.json").write_text(
        json.dumps(man, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    rewrite_sums(boot_dir)

    # --- 3) stale-ELF negative control (metadata copy) ---------------------
    stale_dir = ROOT / "work_p93" / "negctl_stale_elf"
    copy_meta(stale_dir)

    print(json.dumps({
        "split_dir": str(split_dir),
        "split_entries": sorted(p.name for p in split_dir.iterdir()),
        "missing_boot_dir": str(boot_dir),
        "missing_boot_removed": target,
        "missing_boot_extras_after": len(rep["staging"]["extras"]),
        "missing_boot_report_sha256": sha256_file(pr),
        "stale_elf_dir": str(stale_dir),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
