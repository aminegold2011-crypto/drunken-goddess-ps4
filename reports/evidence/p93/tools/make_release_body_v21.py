#!/usr/bin/env python3
"""Generate the GitHub release body for ps4-fake-pkg-v2.1 from measured artifacts."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(8 << 20), b""):
            h.update(b)
    return h.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--release-dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--tree-branch", required=True)
    ap.add_argument("--tree-sha", required=True)
    ap.add_argument("--p91-branch", default="agent-23/p91")
    ap.add_argument("--p91-sha", default="")
    ap.add_argument("--p92-report", default="reports/tasks/p92.md")
    ap.add_argument("--elf-source-path", default="")
    ap.add_argument("--v20-tag", default="ps4-fake-pkg-v2.0")
    ap.add_argument("--v20-pkg-sha256", default="9fa31ab52e22639e3ba320b28d2e3f486b3faf64b1975ae69367c6b661994866")
    args = ap.parse_args()
    rel = Path(args.release_dir)
    rep = json.loads((rel / "package-report.json").read_text(encoding="utf-8"))
    man = json.loads((rel / "release-manifest.json").read_text(encoding="utf-8"))
    pkg = rep["package"]
    elf = rep["app"]["elf"]
    eboot = rep["app"]["eboot"]
    bundle = rep["bundle"]
    val = rep.get("validation", {})
    extras = rep["staging"]["extras"]
    shaders = sorted([e for e in extras if e.get("kind") == "shader"], key=lambda e: e["path"])
    other_extras = sorted([e for e in extras if e.get("kind") != "shader"], key=lambda e: e["path"])
    lines = []
    lines.append("# PS4 fake PKG v2.1 — final p29+p28+p91 GNM-ON runtime ELF")
    lines.append("")
    lines.append("Unsigned **fake PKG** repack for the Drunken Goddess Reflux PS4 port. Supersedes "
                 f"`{args.v20_tag}` (PKG `{args.v20_pkg_sha256}`), which embedded the earlier p21 GNM-ON ELF "
                 "`796913c1cd43c978765925d1bd8e4a6f176817a3401493d58fce56aed5aca92c`.")
    lines.append("")
    lines.append("## Embedded runtime")
    lines.append("")
    lines.append(f"- ELF: **{elf['bytes']:,} B**, SHA-256 `{elf['sha256']}`")
    if args.elf_source_path:
        lines.append(f"- ELF build output path: `{args.elf_source_path}`")
    lines.append(f"- fSELF eboot.bin (`created-from-elf`): **{eboot['bytes']:,} B**, SHA-256 `{eboot['sha256']}`")
    lines.append(f"- Runtime provenance: integrated p29+p28+p91 tree `{args.tree_branch}` @ `{args.tree_sha}`"
                 + (f" (p91 tree `{args.p91_branch}` @ `{args.p91_sha}`)" if args.p91_sha else ""))
    lines.append(f"- Runtime report: `{args.p92_report}` (p92 final GNM-ON ELF build)")
    lines.append("- `render_ps4_gnm=ON`, `gnm_backend=opengnm`, 7 GNM `.sb` shaders staged at `/app0/assets/shaders`")
    lines.append("")
    lines.append("## PKG")
    lines.append("")
    lines.append(f"- Name: `{pkg['name']}`")
    lines.append(f"- Bytes: **{pkg['bytes']:,}**")
    lines.append(f"- SHA-256: `{pkg['sha256']}`")
    lines.append(f"- Magic: `{pkg['magic']}`")
    pv = pkg.get("pkg_validate", {})
    pe = val.get("pkg_extract", pkg.get("pkg_extract", {}))
    lines.append(f"- `pkg_validate`: **{pv.get('ok_checks')} [OK] / {pv.get('fail_checks')} [FAIL]**")
    if pe:
        lines.append(f"- `pkg_extract`: **{pe.get('matched_files')}/{pe.get('checked_files')}** staged inner-PFS files verified")
    lines.append(f"- `pkg_listentries`: {pkg.get('pkg_listentries', {}).get('entries')} entries")
    lines.append(f"- Full-mode packaging: `mode={rep.get('mode')}`, `status={rep.get('status', 'ok')}`")
    lines.append("")
    lines.append("## Asset bundle (unchanged `bundle-uniform720-v2`)")
    lines.append("")
    ref = bundle.get("reference", {})
    tot = bundle["totals"]
    cnt = bundle["counts"]
    lines.append(f"- Reference: `{ref.get('reference_label')}` (`{ref.get('reference_kind')}`, verified={ref.get('reference_verified')})")
    lines.append(f"- Manifest SHA-256: `{bundle['manifest']['sha256']}`")
    lines.append(f"- {cnt['packs']} packs, {cnt['entries']} entries ({cnt['loose_entries']} loose); pack bytes {tot['pack_bytes']:,}, "
                 f"loose bytes {tot['loose_bytes']:,}, total **{tot['total_bytes']:,} B**")
    lines.append(f"- Budget {tot['budget_bytes']:,} B, headroom {tot['budget_headroom']:,} B, compliant={tot['budget_compliant']}")
    lines.append("")
    lines.append("## Staged GNM shaders and extras")
    lines.append("")
    for e in shaders:
        lines.append(f"- `{e['path']}` — {e['bytes']:,} B `{e['sha256']}`")
    for e in other_extras:
        lines.append(f"- `{e['path']}` — {e['bytes']:,} B `{e['sha256']}`")
    lines.append("")
    lines.append("## Release assets")
    lines.append("")
    lines.append("| Asset | Bytes | SHA-256 |")
    lines.append("|---|---:|---|")
    for f in man["files"]:
        pass
    for f in sorted(man["files"], key=lambda x: x["name"]):
        lines.append(f"| `{f['name']}` | {f['bytes']:,} | `{f['sha256']}` |")
    for p in man["parts"]:
        lines.append(f"| `{p['name']}` | {p['bytes']:,} | `{p['sha256']}` |")
    lines.append("")
    lines.append("The two PKG parts concatenate in order (`part-aa` then `part-ab`) to the full PKG; verify with "
                 "`python scripts/ps4/release_split.py verify --release-dir <dir>` or join with `release_split.py join`. "
                 "Every release file is listed in `SHA256SUMS.txt`.")
    lines.append("")
    lines.append("## Verification")
    lines.append("")
    lines.append("- `tools/ps4/release_gate/verify_p30_release.py` artifact mode: PASS (see committed `reports/tasks/p93.md` for exact command/output).")
    lines.append("- Independent live re-download verifier: all 7 release assets re-downloaded, sizes + SHA-256 matched; joined PKG SHA-256 matched; "
                 "PkgTool v0.5.4 validate/extract matched; embedded ELF == final p92 ELF (not v2.0 `796913c1...`).")
    lines.append("- Independent p93 helper verifiers (fail-closed v2.1 verifier, entry audit, independent repack) recorded in `reports/tasks/p93.md` / helper reports.")
    lines.append("")
    lines.append("## Caveats / remaining blockers")
    lines.append("")
    lines.append("- Unsigned fake PKG produced with OpenOrbis v0.5.4 PkgTool: **console PENDING-HARDWARE**; never installed or booted on PS4 hardware, no console PASS claimed.")
    lines.append("- p29 device-marker runtime gates and p28 real RuntimeEngine console bring-up remain hardware follow-ups; host tests/ELF provenance only.")
    lines.append("- `bundle-uniform720-v2` is reused unchanged; final p95/p91 runtime config payloads measured byte-identical to the bundle v2 manifest entries.")
    lines.append("")
    Path(args.out).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {args.out} ({Path(args.out).stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
