#!/usr/bin/env python3
"""Deterministic /app0 staging audit of a p93 package-report.json (agent-38).

Checks a full-mode PS4 package report (package-report.json from
scripts/ps4/ci/build-ps4-full-package.sh) for the runtime inputs the p95/p28
console entry needs at /app0:

  1. report mode=full, status=ok, package sha/bytes present;
  2. the 7 GNM .sb shaders staged under assets/shaders/ with the exact p28
     hashes (matching shader-manifest.json sha256 8cfd506e...);
  3. the 3 hard-required boot inputs from a13/a20 are present with exact
     size+sha256 (blueprint_probe.json, title.json, video_inventory.json);
  4. the prepared movies manifest staged under movies/, assets/ and
     analysis/video/ is consistent; if --manifest is given, its policy must be
     uniform720 and every video output bytes/sha256/dimensions must match the
     staged movies/movie_XX.mp4 payload (this catches the action-policy
     1df0c144 manifest vs uniform720 payloads mismatch);
  5. optional --build-info/--allow-elf-sha: the embedded ELF must be one of the
     input-driven p92 candidates (be81fbd2 or 277b75e1), never the auto-flow
     931aa31a or the p28-lineage d6942f9a.

Usage:
  python audit_staging_report.py --package-report report.json \
      --manifest prepared_movies_manifest.json [--build-info build-info.txt] \
      [--allow-elf-sha SHA ...] --out audit.json [--md audit.md]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

SHADERS = {
    "clear.frag.sb": ("be391a2b3606e4bc9d4142727384b420062429ca7346000ea4d17cfdaf1c2630", 240),
    "dg_2d.vert.sb": ("7a93aa8f021362e376cd1f69c23a68f162e2526c58df1ce1d2b25f7dd459540d", 228),
    "dg_2d.frag.sb": ("411de9fafa40b7ab4b07e1575cb021db0677ad91e871522bd7fef83167030192", 340),
    "tri_static.vert.sb": ("dbc2c7f4d19c29a23c5361049cd7dac299ed6c40f36dfc0e153ced7a9e13183c", 304),
    "tri_static.frag.sb": ("a85b5ac8f4fd4089d3a8943e11f22c597705de02da05ea24567d046bdb93200f", 248),
    "dg_scene3d.vert.sb": ("7842340086b0fd04ed37654515e40b6696b5ed60f60e5280306f9ccf47abc9e3", 308),
    "dg_scene3d.frag.sb": ("3bde95459652b1471b6728f2da925dfcb42bb1a06cc32a3281b7a50b0a3e12fb", 384),
}
REQUIRED_BOOT = {
    "analysis/gameplay/blueprint_probe.json": (
        "f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9", 119926),
    "analysis/gameplay/extracted/event_scripts/title.json": (
        "f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d", 8457),
    "analysis/video/video_inventory.json": (
        "a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817", 491557),
}
MANIFEST_STAGED_PATHS = [
    "movies/prepared_movies_manifest.json",
    "assets/prepared_movies_manifest.json",
    "analysis/video/prepared_movies_manifest.json",
]
DEFAULT_ALLOWED_ELFS = {
    "be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8",
    "277b75e170ae039b78419cc4c40b9b083cd8cd45b801aef1e16086085fcaf478",
}


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--package-report", required=True)
    ap.add_argument("--manifest", default=None,
                    help="prepared_movies_manifest.json to check against staged movies")
    ap.add_argument("--build-info", default=None)
    ap.add_argument("--allow-elf-sha", action="append", default=[])
    ap.add_argument("--out", required=True)
    ap.add_argument("--md", default=None)
    args = ap.parse_args()

    rp = Path(args.package_report)
    report = json.loads(rp.read_text(encoding="utf-8", errors="replace"))
    pkg = report.get("package") or {}
    staging = report.get("staging") or {}
    files = staging.get("files") or []
    extras = staging.get("extras") or []
    by_path = {str(f.get("path", "")): f for f in files}
    checks: list[dict] = []
    observations: list[str] = []

    def check(cid: str, ok: bool, detail: str) -> None:
        checks.append({"id": cid, "passed": bool(ok), "detail": detail})

    check(
        "report_full_ok",
        report.get("mode") == "full" and report.get("status") == "ok"
        and bool(pkg.get("sha256")) and bool(pkg.get("bytes")),
        f"mode={report.get('mode')} status={report.get('status')} "
        f"pkg_bytes={pkg.get('bytes')} pkg_sha256={str(pkg.get('sha256'))[:16]}... "
        f"generated_utc={report.get('generated_utc')}",
    )
    check(
        "staging_counts",
        len(files) >= 420 and len(extras) >= 318,
        f"staged_files={len(files)} assets={staging.get('asset_file_count')} "
        f"extras={len(extras)} extra_bytes={staging.get('extra_asset_total_bytes')}",
    )

    # 2. seven GNM shaders with exact hashes
    bad_shaders = []
    for name, (sha, size) in SHADERS.items():
        f = by_path.get(f"assets/shaders/{name}")
        if not f or f.get("sha256") != sha or f.get("bytes") != size:
            bad_shaders.append(name)
    shader_extra = sorted(p for p in by_path if p.startswith("assets/shaders/"))
    check(
        "gnm_shaders_7_staged",
        not bad_shaders and len([p for p in shader_extra if p.endswith(".sb")]) == 7,
        f"staged_shader_entries={shader_extra} bad={bad_shaders}",
    )

    # 3. hard-required boot inputs
    missing_boot = {}
    for path, (sha, size) in REQUIRED_BOOT.items():
        f = by_path.get(path)
        if not f:
            missing_boot[path] = "missing"
        elif f.get("sha256") != sha or f.get("bytes") != size:
            missing_boot[path] = f"bytes={f.get('bytes')} sha={str(f.get('sha256'))[:16]}"
    check(
        "hard_required_boot_inputs_present",
        not missing_boot,
        "3/3 present with exact sha256+bytes" if not missing_boot
        else f"missing_or_mismatch={missing_boot}",
    )

    # 4. prepared movies manifest consistency and optional payload match
    man_entries = {p: by_path.get(p) for p in MANIFEST_STAGED_PATHS}
    present = [p for p, e in man_entries.items() if e]
    man_shas = sorted({str(man_entries[p].get("sha256")) for p in present})
    check(
        "prepared_movies_manifest_staged_consistent",
        len(present) == len(MANIFEST_STAGED_PATHS) and len(man_shas) == 1,
        f"present={len(present)}/{len(MANIFEST_STAGED_PATHS)} shas={man_shas}",
    )
    manifest_detail = "not checked (no --manifest)"
    manifest_ok = None
    if args.manifest:
        mp = Path(args.manifest)
        manifest_sha = sha256_file(mp)
        man = json.loads(mp.read_text(encoding="utf-8", errors="replace"))
        policy = man.get("policy")
        vids = man.get("videos") or []
        mis_sha = mis_bytes = mis_dims = missing = 0
        bad_examples = []
        for v in vids:
            rel = v.get("output_relpath")
            e = by_path.get(rel)
            out = v.get("output") or {}
            if not e:
                missing += 1
                continue
            if e.get("sha256") != out.get("sha256"):
                mis_sha += 1
                if len(bad_examples) < 5:
                    bad_examples.append(
                        f"{rel}:staged={str(e.get('sha256'))[:10]}/{e.get('bytes')}"
                        f" manifest={str(out.get('sha256'))[:10]}/{out.get('bytes')}")
            if e.get("bytes") != out.get("bytes"):
                mis_bytes += 1
            if (out.get("width"), out.get("height")) != (1280, 720):
                mis_dims += 1
        manifest_ok = (policy == "uniform720" and len(vids) == 85
                       and missing == 0 and mis_sha == 0 and mis_bytes == 0
                       and mis_dims == 0)
        manifest_detail = (
            f"manifest_sha256={manifest_sha[:16]}... policy={policy} videos={len(vids)} "
            f"staged_payloads={sum(1 for p in by_path if p.startswith('movies/movie_'))} "
            f"missing={missing} sha_mismatch={mis_sha} bytes_mismatch={mis_bytes} "
            f"non_1280x720_in_manifest={mis_dims}"
            + (f" examples={bad_examples}" if bad_examples else ""))
    if manifest_ok is not None:
        check("prepared_movies_manifest_matches_payloads", bool(manifest_ok), manifest_detail)
    else:
        observations.append(manifest_detail)

    # 5. optional embedded ELF check
    if args.build_info:
        bp = Path(args.build_info)
        kv = {}
        for line in bp.read_text(encoding="utf-8", errors="replace").splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                kv[k.strip()] = v.strip()
        allowed = set(args.allow_elf_sha) if args.allow_elf_sha else DEFAULT_ALLOWED_ELFS
        elf_sha = kv.get("elf_sha256", "")
        check(
            "embedded_elf_is_input_driven_p92_candidate",
            elf_sha in allowed and kv.get("render_ps4_gnm") == "ON",
            f"elf_bytes={kv.get('elf_bytes')} elf_sha256={elf_sha} "
            f"render_ps4_gnm={kv.get('render_ps4_gnm')} "
            f"allowed={sorted(s[:8] for s in allowed)}",
        )

    passed = sum(1 for c in checks if c["passed"])
    total = len(checks)
    result = {
        "tool": "tools/ps4/p93/agent38/audit_staging_report.py",
        "package_report": str(rp),
        "package_report_sha256": sha256_file(rp),
        "package_report_generated_utc": report.get("generated_utc"),
        "manifest": str(Path(args.manifest)) if args.manifest else None,
        "manifest_sha256": sha256_file(Path(args.manifest)) if args.manifest else None,
        "staged_files": len(files),
        "extras": len(extras),
        "pkg_bytes": pkg.get("bytes"),
        "pkg_sha256": pkg.get("sha256"),
        "passed": passed == total,
        "checks_passed": passed,
        "checks_total": total,
        "checks": checks,
        "observations": observations,
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    for c in checks:
        print(f"[{'PASS' if c['passed'] else 'FAIL'}] {c['id']}: {c['detail']}")
    for o in observations:
        print(f"[NOTE] {o}")
    print(f"summary: {passed}/{total} staging checks passed; pkg="
          f"{pkg.get('bytes')} {str(pkg.get('sha256'))[:16]}...")
    if args.md:
        lines = [
            "# p93 /app0 staging audit (agent-38)",
            "",
            f"- package-report: `{rp.name}` sha256 `{sha256_file(rp)}` "
            f"(generated {report.get('generated_utc')})",
            f"- package: {pkg.get('bytes'):,} bytes sha256 `{pkg.get('sha256')}`",
            f"- result: **{passed}/{total} checks passed**",
            "",
            "| Check | Result | Detail |",
            "|---|---|---|",
        ]
        for c in checks:
            lines.append(f"| `{c['id']}` | {'PASS' if c['passed'] else 'FAIL'} | {c['detail'].replace('|', '/')} |")
        lines += ["", "## Observations", ""] + [f"- {o}" for o in observations] + [""]
        Path(args.md).parent.mkdir(parents=True, exist_ok=True)
        Path(args.md).write_text("\n".join(lines), encoding="utf-8")
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
