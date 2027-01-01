#!/usr/bin/env python3
"""Tree-level negative controls for p93 agent-58 (P93-22).

Committed copy of the script run on agent-58 (evidence:
analysis/release_gate/p93_agent58_final_negctl_missing_boot_tree.json). Override
DGPS4_ROOT when replaying on another checkout/RDP; requires the canonical final
extraction tree + metadata under DGPS4_ROOT.

Reuses the canonical extracted tree from the verified final PASS run
(work_p93/final_verify_work/extract/uroot) via hardlinks; never mutates it.
Runs the verifier's own verify_extracted_tree() over:
  * the untouched canonical tree (positive control: 0 failures)
  * a hardlink clone with the boot-required
    analysis/gameplay/extracted/event_scripts/title.json removed
    (negative control: runtime.boot.extract.* must fail)
Also records host-token scan results for the canonical ELF/eboot and known
defective ELF artifacts (a13 host-mangled be81fbd2, a24 pre-p95+p87 f5f288ed).
"""
from __future__ import annotations

import json
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(os.environ.get("DGPS4_ROOT", r"C:\dgps4-a58"))
REPO = ROOT / "repo"
sys.path.insert(0, str(REPO / "tools" / "ps4" / "release_gate"))
import verify_v21_release_agent58 as v  # noqa: E402

OUT = ROOT / "work_p93" / "negctl_out"
OUT.mkdir(parents=True, exist_ok=True)
EXTRACT_ROOT = ROOT / "work_p93" / "final_verify_work" / "extract" / "uroot"
STAGE = ROOT / "work_p93" / "final_release_stage"
CLONE = ROOT / "work_p93" / "negctl_missing_boot_tree"
TARGET = "analysis/gameplay/extracted/event_scripts/title.json"
MANIFEST_SHA = "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f"
MANIFEST_BYTES = 292017


def hardlink_tree(src: Path, dst: Path) -> int:
    if dst.exists():
        shutil.rmtree(dst)
    count = 0
    for p in sorted(src.rglob("*")):
        rel = p.relative_to(src)
        q = dst / rel
        if p.is_dir():
            q.mkdir(parents=True, exist_ok=True)
        elif p.is_file():
            q.parent.mkdir(parents=True, exist_ok=True)
            os.link(p, q)
            count += 1
    return count


def run_tree(root: Path, report: dict, shader_hashes: dict) -> dict:
    checks = v.Checks()
    extracted = v.verify_extracted_tree(
        checks, root, report, REPO / "analysis" / "bundle_v2", shader_hashes,
        ((report.get("app") or {}).get("eboot") or {}),
        runtime_staging=True,
        expected_manifest_sha256=MANIFEST_SHA,
        expected_manifest_bytes=MANIFEST_BYTES)
    return {
        "total": checks.summary()["total"],
        "passed": checks.summary()["passed"],
        "failed": checks.summary()["failed"],
        "failure_groups": sorted({f["group"] for f in checks.failures()}),
        "failures": checks.failures(),
        "files": extracted.get("files"),
        "boot": (extracted.get("runtime") or {}).get("boot"),
    }


def main() -> int:
    report = json.loads((STAGE / "package-report.json").read_text(encoding="utf-8"))
    shader_raw = json.loads((ROOT / "work_p93" / "final_a30" / "shader-manifest.json")
                            .read_text(encoding="utf-8"))
    shader_hashes = v.parse_shader_manifest(shader_raw)

    positive = run_tree(EXTRACT_ROOT, report, shader_hashes)
    assert positive["failed"] == 0, positive["failures"][:5]

    linked = hardlink_tree(EXTRACT_ROOT, CLONE)
    (CLONE / TARGET).unlink()
    assert not (CLONE / TARGET).exists()
    assert (EXTRACT_ROOT / TARGET).is_file(), "canonical tree must stay untouched"
    negative = run_tree(CLONE, report, shader_hashes)
    ids = sorted({f["id"] for f in negative["failures"]})
    assert negative["failed"] > 0
    assert f"runtime.boot.extract.{TARGET}" in ids, ids
    assert "runtime.boot.verified" in ids, ids

    scans = {}
    for label, path in (
        ("canonical_final_elf_a1b86d9f", ROOT / "work_p93" / "final_a30" / "drunken_goddess.elf"),
        ("canonical_extracted_eboot_38ff5b9e",
         ROOT / "work_p93" / "final_verify_work" / "extract" / "uroot" / "eboot.bin"),
        ("defective_a13_elf_be81fbd2",
         ROOT / "work_p93" / "final_a30" / "negative" / "a13_bad_elf.elf"),
        ("superseded_clean_a24_elf_f5f288ed",
         ROOT / "work_p93" / "final_a30" / "negative" / "a24_clean_elf.elf"),
    ):
        data = path.read_bytes()
        scan = v.scan_elf_tokens(data)
        scan["path"] = str(path)
        scan["sha256"] = v.sha256_bytes(data)
        scans[label] = scan
    assert scans["canonical_final_elf_a1b86d9f"]["shader_literal_ok"]
    assert scans["canonical_extracted_eboot_38ff5b9e"]["shader_literal_ok"]
    assert scans["defective_a13_elf_be81fbd2"]["forbidden_host_tokens"]
    assert not scans["defective_a13_elf_be81fbd2"]["shader_literal_ok"]

    result = {
        "schema": "dgps4.p93.agent58.negctl_tree/1",
        "positive_control_canonical_tree": positive,
        "negative_control_missing_boot_title_json": {
            "clone_hardlinked_files": linked,
            "removed": TARGET,
            "canonical_still_present": (EXTRACT_ROOT / TARGET).is_file(),
            **negative,
        },
        "elf_token_scans": scans,
    }
    out_path = OUT / "negctl_missing_boot_tree_and_scans.json"
    out_path.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({
        "positive": {k: positive[k] for k in ("total", "passed", "failed")},
        "negative": {k: negative[k] for k in ("total", "passed", "failed", "failure_groups")},
        "negative_failed_ids": ids,
        "negative_boot": negative["boot"],
        "scans": {k: {"sha256": s["sha256"][:12],
                      "forbidden_host_tokens": s["forbidden_host_tokens"],
                      "shader_literal_count": s["shader_literal_count"],
                      "shader_literal_nul_wrapped_count": s["shader_literal_nul_wrapped_count"],
                      "shader_literal_ok": s["shader_literal_ok"]}
                  for k, s in scans.items()},
        "out": str(out_path),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
