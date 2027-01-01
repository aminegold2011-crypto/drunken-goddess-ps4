#!/usr/bin/env python3
"""Tree-level negative controls for the agent-54 par02 P02-D audit.

Runs the exact ``audit_tree(..., mode="extract")`` + ``audit_build_metadata``
gates used for the canonical PKG audit against hard-linked copies of the
freshly extracted candidate ``uroot`` (422 files, PKG c1d9a22a) with targeted
mutations:

  * pristine control (must pass every tree/metadata check)
  * stale candidate ELF be81fbd2 (host-mangled shader dir) -> must FAIL
  * stale candidate ELF f5f288ed (clean token, non-canonical identity) -> must FAIL
  * stale embedded eboot ccda518a (a50, host-mangled) -> must FAIL
  * stale embedded eboot 5f8b231a (a24-fixed, clean token, old ELF) -> must FAIL
  * legacy 5-shader set (dg_scene3d.* removed) -> must FAIL
  * missing dg_scene3d.frag.sb -> must FAIL
  * tampered clear.frag.sb (one byte flipped) -> must FAIL
  * stale action-policy movie manifest 1df0c144 -> must FAIL

Hard links keep each mutated tree ~0 extra bytes (the mutation replaces the
link, never writes through it), and every scratch tree is removed afterwards.

Run:
  python tools/ps4/par02/agent54/negative_controls_par02.py \
      --json reports/evidence/par02/agent54/p02d_negative_controls_tree.json
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import os
import pathlib
import shutil
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import audit_embedded_elf_shaders_agent54 as A  # noqa: E402

SCHEMA = "dgps4.par02.agent54.negative-controls-tree/v1"
TASK = "par02"
AGENT = 54

CANON_ELF_SHA = "a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7"
STALE_CANDIDATE_BE81 = "be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8"
STALE_CANDIDATE_F5F2 = "f5f288edf3b9f7bea12ad4fd78e1ccd5cc23053589c19e994a5f3bd908822208"
STALE_EBOOT_A50 = "ccda518aa22c0c279c39e8d8fc048f33a89804c1296c87b1debc376fd2889cb4"
STALE_EBOOT_A24 = "5f8b231a956cf839bc745dfd49f6dc66ca99fa8718e5bf9fb9f47ef34c06ec71"
STALE_MOVIE_SHA = "1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab"
SHADER_MANIFEST_SHA = "8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def link_tree(src: pathlib.Path, dst: pathlib.Path) -> int:
    """Create a hard-linked mirror of src at dst; returns file count."""
    count = 0
    for root, dirs, files in os.walk(src):
        rel_root = pathlib.Path(root).relative_to(src)
        (dst / rel_root).mkdir(parents=True, exist_ok=True)
        for name in files:
            s = pathlib.Path(root) / name
            d = dst / rel_root / name
            os.link(s, d)
            count += 1
    return count


def replace_file(tree: pathlib.Path, rel: str, data: bytes) -> None:
    target = tree / rel
    summary = {"rel": rel, "old_bytes": target.stat().st_size if target.exists() else None,
               "old_sha256": sha256_file(target) if target.exists() else None,
               "new_bytes": len(data), "new_sha256": sha256_bytes(data)}
    if target.exists():
        target.unlink()
    target.write_bytes(data)
    print(f"    mutated {rel}: {summary['old_sha256'][:12] if summary['old_sha256'] else None} "
          f"-> {summary['new_sha256'][:12]} ({len(data)} B)", flush=True)


def run_audit(tree: pathlib.Path, candidate_elf: pathlib.Path, sfo: pathlib.Path,
              icon: pathlib.Path, build_info: pathlib.Path,
              package_report: pathlib.Path) -> dict:
    checks = A.Checks()
    info = A.audit_tree(
        checks, tree, "extract", {CANON_ELF_SHA}, set(), set(),
        None, False, sfo, icon, False, candidate_elf,
    )
    A.audit_build_metadata(checks, build_info, package_report, {}, info)
    failed = checks.failed()
    groups: dict[str, dict] = {}
    for c in checks.items:
        g = groups.setdefault(c["group"], {"pass": 0, "fail": 0, "warn": 0})
        if c["ok"]:
            g["pass"] += 1
        elif c["severity"] == "warn":
            g["warn"] += 1
        else:
            g["fail"] += 1
    return {
        "total_checks": len(checks.items),
        "passed": len(checks.passed()),
        "failed": len(failed),
        "warnings": sum(1 for c in checks.items if not c["ok"] and c["severity"] == "warn"),
        "failed_checks": [{"name": c["name"], "detail": c["detail"]} for c in failed],
        "failed_names": [c["name"] for c in failed],
        "groups": groups,
        "candidate_elf_source": info.get("candidate_elf_source"),
        "eboot_sha256": info.get("eboot") and info.get("eboot", {}).get("sha256"),
        "shader_files": (info.get("shaders") or {}).get("files"),
        "shader_manifest": (info.get("shaders") or {}).get("regenerated_manifest"),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--uroot", default=r"C:\dgps4-a54\work\par02_agent54\extract_c1d9a22a\uroot")
    ap.add_argument("--sfo", default=r"C:\dgps4-a54\work\par02_agent54\extract_c1d9a22a\__entry_param.sfo")
    ap.add_argument("--icon", default=r"C:\dgps4-a54\work\par02_agent54\extract_c1d9a22a\__entry_icon0.png")
    ap.add_argument("--elf-dir", default=r"C:\dgps4-a54\work\p93_agent54")
    ap.add_argument("--build-info", default=r"C:\dgps4-a54\work\p95_agent54\release_assets\build-info.txt")
    ap.add_argument("--package-report", default=r"C:\dgps4-a54\work\p95_agent54\release_assets\package-report.json")
    ap.add_argument("--stale-movie-manifest",
                    default=r"C:\dgps4-a54\work\p95_agent54\cand4bf\analysis\video\prepared_movies_manifest.json")
    ap.add_argument("--scratch", default=r"C:\dgps4-a54\work\par02_agent54\neg_trees")
    ap.add_argument("--json", help="write JSON evidence here")
    args = ap.parse_args(argv)

    uroot = pathlib.Path(args.uroot)
    sfo = pathlib.Path(args.sfo)
    icon = pathlib.Path(args.icon)
    elf_dir = pathlib.Path(args.elf_dir)
    build_info = pathlib.Path(args.build_info)
    package_report = pathlib.Path(args.package_report)
    scratch = pathlib.Path(args.scratch)
    canon_elf = elf_dir / "a44_canonical_small" / "drunken_goddess.elf"
    be81_elf = elf_dir / "be81fbd2.elf"
    f5f2_elf = elf_dir / "f5f288ed.elf"
    a50_eboot = elf_dir / "a50_stage_eboot.bin"
    a24_eboot = elf_dir / "a24_fixed_out" / "drunken_goddess.eboot.bin"
    stale_movie = pathlib.Path(args.stale_movie_manifest)

    inputs = {
        "uroot": str(uroot), "canonical_elf": str(canon_elf),
        "be81fbd2_elf": str(be81_elf), "f5f288ed_elf": str(f5f2_elf),
        "a50_stage_eboot": str(a50_eboot), "a24_fixed_eboot": str(a24_eboot),
        "stale_movie_manifest": str(stale_movie),
        "build_info": str(build_info), "package_report": str(package_report),
    }
    input_hashes = {
        "uroot_files": len(A.rel_files(uroot)),
        "canonical_elf_sha256": sha256_file(canon_elf),
        "be81fbd2_elf_sha256": sha256_file(be81_elf),
        "f5f288ed_elf_sha256": sha256_file(f5f2_elf),
        "a50_stage_eboot_sha256": sha256_file(a50_eboot),
        "a24_fixed_eboot_sha256": sha256_file(a24_eboot),
        "stale_movie_manifest_sha256": sha256_file(stale_movie),
        "build_info_sha256": sha256_file(build_info),
        "package_report_sha256": sha256_file(package_report),
    }
    scratch.mkdir(parents=True, exist_ok=True)

    controls_spec = [
        {
            "id": "pristine_extract",
            "description": "unmodified extracted uroot (positive tree control)",
            "expect_pass": True,
            "mutation": "none",
        },
        {
            "id": "stale_candidate_elf_be81fbd2",
            "description": "candidate ELF replaced by obsolete be81fbd2 (MSYS-mangled shader dir)",
            "elf": be81_elf,
            "expect_fail": ["elf.declared_identity", "elf.shader_token.no_host_mangled",
                            "elf.shader_token.clean_exactly_one", "elf.no_windows_drive_paths"],
        },
        {
            "id": "stale_candidate_elf_f5f288ed",
            "description": "candidate ELF replaced by superseded f5f288ed (clean token, non-canonical identity)",
            "elf": f5f2_elf,
            "expect_fail": ["elf.declared_identity"],
            "expect_pass_gates": ["elf.shader_token.clean_exactly_one",
                                  "elf.shader_token.no_host_mangled",
                                  "elf.no_windows_drive_paths"],
        },
        {
            "id": "stale_embedded_eboot_a50_mangled",
            "description": "eboot.bin replaced by ccda518a (a50 SELF, host-mangled shader dir)",
            "replace": ("eboot.bin", a50_eboot),
            "expect_fail": ["eboot.shader_token.no_host_mangled",
                            "eboot.shader_token.clean_exactly_one",
                            "eboot.embedded_elf.main_blobs_exact",
                            "metadata.build_info.eboot_sha_matches_embedded",
                            "metadata.report.eboot_sha_matches_embedded"],
        },
        {
            "id": "stale_embedded_eboot_a24_clean_old_elf",
            "description": "eboot.bin replaced by 5f8b231a (a24-fixed SELF, clean token, old ELF bytes)",
            "replace": ("eboot.bin", a24_eboot),
            "expect_fail": ["metadata.build_info.eboot_sha_matches_embedded",
                            "metadata.report.eboot_sha_matches_embedded"],
            "expect_pass_gates": ["eboot.shader_token.clean_exactly_one",
                                  "eboot.shader_token.no_host_mangled"],
        },
        {
            "id": "legacy_5_shader_set",
            "description": "remove dg_scene3d.vert.sb and dg_scene3d.frag.sb (pre-p23 5-shader set)",
            "delete": ["assets/shaders/dg_scene3d.vert.sb", "assets/shaders/dg_scene3d.frag.sb"],
            "expect_fail": ["shaders.exact_set", "shaders.validate_sb_7_of_7",
                            "shaders.manifest_sha_8cfd506e", "tree.shaders_7_in_extras",
                            "tree.extras_count_321"],
        },
        {
            "id": "missing_shader_dg_scene3d_frag",
            "description": "remove assets/shaders/dg_scene3d.frag.sb",
            "delete": ["assets/shaders/dg_scene3d.frag.sb"],
            "expect_fail": ["shaders.exact_set", "shaders.validate_sb_7_of_7",
                            "shaders.manifest_sha_8cfd506e", "tree.shaders_7_in_extras"],
        },
        {
            "id": "tampered_shader_clear_frag_byte",
            "description": "flip the last byte of assets/shaders/clear.frag.sb",
            "tamper_shader": ("assets/shaders/clear.frag.sb", -1, 0x01),
            "expect_fail": ["shaders.pin.clear.frag.sb", "shaders.manifest_sha_8cfd506e"],
        },
        {
            "id": "stale_action_movie_manifest_1df0c144",
            "description": "replace all 3 prepared_movies_manifest.json copies with stale 1df0c144 (165744 B)",
            "stale_movie_manifest": True,
            "expect_fail": ["movies.manifest.not_stale_action_1df0c144",
                            "movies.manifest.sha_valid_variant",
                            "metadata.build_info.manifest_sha_matches_staged"],
        },
    ]

    results = []
    all_ok = True
    for spec in controls_spec:
        cid = spec["id"]
        print(f"[control] {cid}", flush=True)
        tree = None
        try:
            if spec.get("expect_pass"):
                tree = uroot
                cleanup = False
            else:
                tree = scratch / cid
                if tree.exists():
                    shutil.rmtree(tree)
                n = link_tree(uroot, tree)
                print(f"    hard-linked {n} files -> {tree}", flush=True)
                cleanup = True
                if spec.get("replace"):
                    rel, src = spec["replace"]
                    replace_file(tree, rel, src.read_bytes())
                for rel in spec.get("delete", []):
                    p = tree / rel
                    old_sha = sha256_file(p) if p.exists() else None
                    if p.exists():
                        p.unlink()
                    print(f"    deleted {rel} (old sha {old_sha[:12] if old_sha else None})", flush=True)
                if spec.get("tamper_shader"):
                    rel, idx, xor = spec["tamper_shader"]
                    p = tree / rel
                    data = bytearray(p.read_bytes())
                    old = data[idx]
                    data[idx] = old ^ xor
                    replace_file(tree, rel, bytes(data))
                if spec.get("stale_movie_manifest"):
                    blob = stale_movie.read_bytes()
                    for rel in ("movies/prepared_movies_manifest.json",
                                "assets/prepared_movies_manifest.json",
                                "analysis/video/prepared_movies_manifest.json"):
                        replace_file(tree, rel, blob)
            cand = pathlib.Path(spec["elf"]) if spec.get("elf") else canon_elf
            audit = run_audit(tree, cand, sfo, icon, build_info, package_report)
            failed_names = set(audit["failed_names"])
            if spec.get("expect_pass"):
                rejected = audit["failed"] == 0
                expected_hits = []
                expected_missing = [] if rejected else audit["failed_names"]
                # pristine must be 0 fail
                control_ok = rejected
            else:
                expected = spec.get("expect_fail", [])
                expected_hits = [n for n in expected if n in failed_names]
                expected_missing = [n for n in expected if n not in failed_names]
                gates_that_must_pass = spec.get("expect_pass_gates", [])
                wrongly_failed = [n for n in gates_that_must_pass if n in failed_names]
                rejected = audit["failed"] > 0 and not expected_missing and not wrongly_failed
                control_ok = rejected
            rec = {
                "id": cid,
                "description": spec["description"],
                "mutation": {k: v for k, v in spec.items()
                             if k not in ("id", "description", "elf", "replace",
                                          "delete", "tamper_shader", "stale_movie_manifest",
                                          "expect_fail", "expect_pass_gates", "expect_pass")},
                "candidate_elf": str(cand),
                "candidate_elf_sha256": sha256_file(cand),
                "expected_fail": spec.get("expect_fail", []),
                "expected_hits": expected_hits,
                "expected_missing": expected_missing,
                "expect_pass_gates": spec.get("expect_pass_gates", []),
                "control_ok": control_ok,
                "audit": audit,
            }
            results.append(rec)
            if not control_ok:
                all_ok = False
            print(f"    -> {audit['passed']} pass / {audit['failed']} fail; "
                  f"expected_missing={expected_missing}; control_ok={control_ok}", flush=True)
            if audit["failed"]:
                for fc in audit["failed_checks"]:
                    print(f"       FAIL {fc['name']}: {fc['detail'][:160]}", flush=True)
        finally:
            if tree is not None and tree != uroot and tree.exists():
                shutil.rmtree(tree, ignore_errors=True)

    verdict = "PASS" if all_ok and results else "FAIL"
    evidence = {
        "schema": SCHEMA,
        "task": TASK,
        "agent": AGENT,
        "generated_utc": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "command": " ".join(sys.argv),
        "inputs": inputs,
        "input_hashes": input_hashes,
        "expectations": {
            "canonical_elf_sha256": CANON_ELF_SHA,
            "stale_candidate_elf_be81fbd2": STALE_CANDIDATE_BE81,
            "stale_candidate_elf_f5f288ed": STALE_CANDIDATE_F5F2,
            "stale_eboot_a50": STALE_EBOOT_A50,
            "stale_eboot_a24": STALE_EBOOT_A24,
            "stale_movie_manifest": STALE_MOVIE_SHA,
            "shader_manifest_sha256": SHADER_MANIFEST_SHA,
            "tree_mode_note": "audit_tree(mode=extract) + audit_build_metadata with no "
                              "pkg_info; matches canonical PKG audit minus the 14 pkg "
                              "container checks + 2 create_fself/pkg-conditioned checks",
        },
        "controls": results,
        "summary": {
            "verdict": verdict,
            "controls": len(results),
            "controls_ok": sum(1 for r in results if r["control_ok"]),
            "rejected_controls": sum(1 for r in results
                                     if not r.get("control_ok") is False
                                     and not r["id"].startswith("pristine")
                                     and r["audit"]["failed"] > 0),
        },
    }
    if args.json:
        out = pathlib.Path(args.json)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {out}", flush=True)
    print(f"agent-54 par02 P02-D tree negative controls: {verdict} "
          f"({evidence['summary']['controls_ok']}/{len(results)} controls as expected)")
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
