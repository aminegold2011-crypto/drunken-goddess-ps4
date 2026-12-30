#!/usr/bin/env python3
"""Collect independent evidence for the agent-30 interim TEST-ONLY FPKG."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

BASE = Path(r"C:\dgps4-a30\work\p93")
OUT = BASE / "interim_out"
UROOT = BASE / "interim_build" / "package-work" / "extract" / "uroot"
RI = BASE / "runtime_inputs"
BUNDLE = BASE / "bundle_v2"
P92 = BASE / "p92_final"
EXPECTED_ELF_SHA = "d6942f9ad43896a168a41db8db8bab3c1f82e20825b71f91506e9ffea7538f35"
EXPECTED_ELF_BYTES = 7950664


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(8 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    checks: list[dict] = []

    def chk(cid: str, cond: bool, detail: str) -> None:
        checks.append({"id": cid, "ok": bool(cond), "detail": detail})

    report = json.loads((OUT / "package-report.json").read_text(encoding="utf-8"))
    bi = {}
    for line in (OUT / "build-info.txt").read_text(encoding="utf-8").splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            bi.setdefault(k, v)

    pkg = OUT / "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg"
    pkg_bytes = pkg.stat().st_size
    pkg_sha = sha256_file(pkg)
    chk("report.status", report.get("status") == "ok", f"status={report.get('status')} mode={report.get('mode')}")
    chk("build_info.elf", bi.get("elf_sha256") == EXPECTED_ELF_SHA and int(bi.get("elf_bytes", "0")) == EXPECTED_ELF_BYTES,
        f"elf={bi.get('elf_sha256')} bytes={bi.get('elf_bytes')}")
    chk("build_info.gnm", bi.get("render_ps4_gnm") == "ON", f"render_ps4_gnm={bi.get('render_ps4_gnm')}")
    chk("build_info.pkg", bi.get("pkg_sha256") == pkg_sha and int(bi.get("pkg_bytes", "0")) == pkg_bytes,
        f"pkg={pkg_bytes} sha={pkg_sha}")
    pkg_info = report.get("package") or {}
    pv = pkg_info.get("pkg_validate") or {}
    pl = pkg_info.get("pkg_listentries") or {}
    ex = (report.get("validation") or {}).get("pkg_extract") or {}
    chk("pkg.validate", pv.get("ok_checks") == 28 and pv.get("fail_checks") == 0 and pv.get("exit_code") == 0,
        f"ok={pv.get('ok_checks')} fail={pv.get('fail_checks')}")
    chk("pkg.listentries", pl.get("entries") == 14, f"entries={pl.get('entries')}")
    staged = report.get("staging") or {}
    extras = staged.get("extras") or []
    chk("staging.extras", staged.get("extra_asset_file_count") == len(extras) == 318
        and staged.get("extra_asset_total_bytes") == 190390187,
        f"count={staged.get('extra_asset_file_count')} list={len(extras)} bytes={staged.get('extra_asset_total_bytes')}")
    by_kind = {}
    for e in extras:
        k = e.get("kind")
        by_kind.setdefault(k, [0, 0])
        by_kind[k][0] += 1
        by_kind[k][1] += int(e.get("bytes", 0))
    chk("staging.extras.kinds", by_kind.get("shader", [0, 0])[0] == 7 and by_kind.get("extra", [0, 0])[0] == 311
        and by_kind.get("shader", [0, 0])[1] == 2052,
        json.dumps(by_kind, sort_keys=True))
    # extract verification (package_full's own)
    chk("extract.report", ex.get("checked_files") == ex.get("matched_files") == (staged.get("file_count", 0) - 2)
        and not ex.get("mismatches"), f"checked={ex.get('checked_files')} matched={ex.get('matched_files')} mismatches={len(ex.get('mismatches') or [])}")

    # ---- independent tree audit of the kept extract ----
    elf_in_extract = UROOT / "eboot.bin"
    chk("extract.eboot", elf_in_extract.is_file() and sha256_file(elf_in_extract) == bi.get("eboot_sha256"),
        f"eboot_sha={sha256_file(elf_in_extract) if elf_in_extract.is_file() else None}")
    chk("extract.eboot_magic", elf_in_extract.is_file() and elf_in_extract.read_bytes()[:4] == b"\x4f\x15\x3d\x1d",
        f"magic={elf_in_extract.read_bytes()[:4].hex() if elf_in_extract.is_file() else None}")

    # shaders
    shader_mismatch = []
    for p in sorted((P92 / "shaders").glob("*.sb")):
        q = UROOT / "assets" / "shaders" / p.name
        if not q.is_file() or sha256_file(q) != sha256_file(p):
            shader_mismatch.append(p.name)
    chk("extract.shaders", len(list((P92 / "shaders").glob("*.sb"))) == 7 and not shader_mismatch,
        f"mismatch={shader_mismatch}")

    # runtime inputs: expected to be at uroot/<rel> with same sha
    ri_files = sorted(p for p in RI.rglob("*") if p.is_file())
    ri_bad = []
    for p in ri_files:
        rel = p.relative_to(RI).as_posix()
        q = UROOT / rel
        if not q.is_file() or q.stat().st_size != p.stat().st_size or sha256_file(q) != sha256_file(p):
            ri_bad.append(rel)
    chk("extract.runtime_inputs", not ri_bad, f"files={len(ri_files)} bad={ri_bad[:5]}")

    # prepared manifest also at movies/
    pm_rel = "movies/prepared_movies_manifest.json"
    pm_src = RI / "analysis/video/prepared_movies_manifest.json"
    chk("extract.movies_manifest", (UROOT / pm_rel).is_file() and sha256_file(UROOT / pm_rel) == sha256_file(pm_src),
        f"sha={sha256_file(UROOT / pm_rel) if (UROOT / pm_rel).is_file() else None}")

    # biz: required runtime files list
    required = [
        "assets/manifest.json",
        "assets/prepared_movies_manifest.json",
        "analysis/fonts/font_atlas_manifest.json",
        "analysis/fonts/atlas/font_atlas_000.r8",
        "data/ui/font_manifest.json",
        "data/audio/audio_cue_manifest.json",
        "data/localization/localization.json",
        "analysis/ui/layouts/index.json",
        "analysis/ui/layouts/screens.json",
        "analysis/ui/widget_inventory.json",
        "analysis/ui/runtime/ui_texture_index.json",
        "analysis/ui/runtime/p18_flow_bindings.json",
        "analysis/ui/inputs/p44/ui_nav_rules.json",
        "analysis/gameplay/story_bundle.json",
        "analysis/gameplay/extracted/text/DA_LocalizeTextData_UI.json",
        "analysis/video/prepared_movies_manifest.json",
        "movies/prepared_movies_manifest.json",
        "movies/movie_00.mp4",
        "movies/movie_84.mp4",
        "assets/video/movie_00.mp4",
        "assets/video/movie_84.mp4",
        "assets/packs/ui.dgpack",
        "assets/packs/data.dgpack",
    ]
    missing = [r for r in required if not (UROOT / r).is_file()]
    chk("extract.required_paths", not missing, f"missing={missing}")

    # movies: 85 in movies/ and 85 in assets/video/ (hardlink duplicates in PKG)
    bundle_manifest = json.loads((BUNDLE / "manifest.json").read_text(encoding="utf-8"))
    loose = {e["path"]: e for e in bundle_manifest["entries"] if e.get("storage") == "loose"}
    movie_bad = []
    for path, e in loose.items():
        name = Path(path).name
        q1 = UROOT / "movies" / name
        q2 = UROOT / "assets" / path
        if not q1.is_file() or q1.stat().st_size != e["size"] or sha256_file(q1) != e["sha256"]:
            movie_bad.append("movies/" + name)
        if not q2.is_file() or q2.stat().st_size != e["size"] or sha256_file(q2) != e["sha256"]:
            movie_bad.append("assets/" + path)
    chk("extract.movies", len(loose) == 85 and not movie_bad, f"loose={len(loose)} bad={movie_bad[:5]}")

    # atlas pages in extract: 47, each sha matches manifest page sha
    atlas = json.loads((RI / "analysis/fonts/font_atlas_manifest.json").read_text(encoding="utf-8"))
    page_bad = []
    for pg in atlas["pages"]:
        q = UROOT / "analysis/fonts/atlas" / pg["file"]
        if not q.is_file() or q.stat().st_size != pg["bytes"] or sha256_file(q) != pg["sha256"]:
            page_bad.append(pg["file"])
    chk("extract.atlas_pages", len(atlas["pages"]) == 47 and not page_bad,
        f"pages={len(atlas['pages'])} bad={page_bad[:5]}")

    # release split: 2 parts + manifest/sums
    rel = OUT / "release"
    allrel = sorted(p for p in rel.iterdir()) if rel.is_dir() else []
    part_meta = [{"name": p.name, "bytes": p.stat().st_size, "sha256": sha256_file(p)} for p in allrel if p.is_file()]
    parts = sorted((p for p in allrel if ".part-" in p.name), key=lambda x: x.name)
    joined = OUT / "joined_release_check.pkg"
    with joined.open("wb") as out:
        for p in parts:
            with p.open("rb") as f:
                for chunk in iter(lambda: f.read(8 * 1024 * 1024), b""):
                    out.write(chunk)
    joined_sha = sha256_file(joined)
    joined_bytes = joined.stat().st_size
    joined.unlink()
    man = json.loads((rel / "release-manifest.json").read_text(encoding="utf-8"))
    man_parts = [(x["name"], x["bytes"], x["sha256"]) for x in man.get("parts", [])]
    actual_parts = [(x["name"], x["bytes"], x["sha256"]) for x in part_meta if ".part-" in x["name"]]
    chk("release.split", len(parts) == 2 and joined_sha == pkg_sha and joined_bytes == pkg_bytes
        and man_parts == actual_parts and man.get("package", {}).get("sha256") == pkg_sha
        and man.get("package", {}).get("bytes") == pkg_bytes,
        f"parts={len(parts)} joined={joined_bytes}/{joined_sha[:16]} manifest_parts_match={man_parts == actual_parts}")

    out = {
        "schema": "dgps4.p93.agent30-interim/1",
        "label": "TEST-INCOMPLETE-NOT-RELEASE",
        "timestamp_utc": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "inputs": {
            "elf_sha256": bi.get("elf_sha256"),
            "elf_bytes": int(bi.get("elf_bytes", "0")),
            "elf_source": "agent-48/p92 @078516f5 out-final (independently reproduced by a16/a36/a59/a30)",
            "shaders": {p.name: sha256_file(p) for p in sorted((P92 / "shaders").glob("*.sb"))},
            "shader_manifest_sha256": sha256_file(P92 / "shader-manifest.json") if (P92 / "shader-manifest.json").is_file() else None,
            "runtime_tree": "origin/agent-23/p91 @6d4211a677f80b335d576c0be6a12a5e36df1bd3",
            "bundle": {
                "build_id": bundle_manifest.get("build_id"),
                "manifest_sha256": sha256_file(BUNDLE / "manifest.json"),
                "entries": len(bundle_manifest["entries"]),
                "loose": len(loose),
            },
        },
        "build": {
            "package_bytes": pkg_bytes,
            "package_sha256": pkg_sha,
            "eboot_bytes": int(bi.get("eboot_bytes", "0")),
            "eboot_sha256": bi.get("eboot_sha256"),
            "oelf_sha256": bi.get("oelf_sha256"),
            "staging_file_count": staged.get("file_count"),
            "staging_asset_file_count": staged.get("asset_file_count"),
            "extra_count": staged.get("extra_asset_file_count"),
            "extra_total_bytes": staged.get("extra_asset_total_bytes"),
            "extras_by_kind": by_kind,
            "extract_checked": ex.get("checked_files"),
            "extract_matched": ex.get("matched_files"),
            "pkg_validate": {"ok": pv.get("ok_checks"), "fail": pv.get("fail_checks")},
            "pkg_listentries": pl.get("entries"),
            "split_parts": [p for p in part_meta if ".part-" in p["name"]],
            "parts_total_bytes": sum(p["bytes"] for p in part_meta if ".part-" in p["name"]),
            "joined_sha256": joined_sha,
            "joined_bytes": joined_bytes,
        },
        "checks": checks,
        "summary": {"total": len(checks), "passed": sum(1 for c in checks if c["ok"]), "failed": sum(1 for c in checks if not c["ok"])},
    }
    Path(sys.argv[1] if len(sys.argv) > 1 else str(BASE / "interim_evidence.json")).write_text(
        json.dumps(out, indent=1), encoding="utf-8")
    for c in checks:
        if not c["ok"]:
            print("FAIL", c["id"], "::", c["detail"])
    print("SUMMARY", out["summary"])
    return 0 if out["summary"]["failed"] == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
