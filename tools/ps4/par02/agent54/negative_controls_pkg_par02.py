#!/usr/bin/env python3
"""PKG-level negative controls for the agent-54 par02 P02-D audit.

Builds *real* fake PKGs (same PkgTool ``pkg_build`` flow as the canonical
package: ``scripts/ps4/build_pkg.py`` -> ``create-gp4`` + ``PkgTool.Core.exe
pkg_build`` + ``pkg_validate``) from a staging tree reconstructed from the
freshly extracted canonical ``uroot`` (421 required files) plus the canonical
504-byte ``sce_sys/param.sfo`` and 512x512 ``sce_sys/icon0.png``, with one
targeted staleness mutation per control:

  * ``pkg_stale_elf_f5f288ed_self``:
      staging ``eboot.bin`` replaced by the stale SELF built from the
      superseded ``f5f288ed`` ELF (6,786,192 B, ``5f8b231a...``; it has a clean
      ``/app0/assets/shaders`` token but is NOT the declared final ELF).
  * ``pkg_stale_shader_legacy5``:
      the two ``dg_scene3d.{vert,frag}.sb`` shader blobs are deleted from
      staging, reproducing the pre-p23 5-shader set documented in
      ``docs/ps4/shaders.md`` (manifest regenerates to 604c4ca8..., not
      8cfd506e...).
  * ``pkg_tampered_shader_clear_frag_byte``:
      last byte of ``assets/shaders/clear.frag.sb`` flipped (pin be391a2b ->
      39dc4708...; regenerated manifest hash changes).

Each mutated PKG still passes PkgTool ``pkg_validate`` 28/0 and lists 14
entries, and its own (mutated) sha256/bytes are supplied to the auditor's
``--expect-pkg-sha256/--expect-pkg-bytes`` so that the 14 ``pkg.*`` container
checks PASS and the rejection can only come from the embedded ELF / shader /
identity gates.  The canonical build-info.txt / package-report.json (pinned to
PKG c1d9a22a / ELF a1b86d9f / eboot 38ff5b9e) and the canonical declared ELF
are passed unchanged; their expected identity-metadata mismatches are recorded.

PKG bytes are not byte-reproducible across builds (create-gp4/PkgTool embed
timestamps; see ``release_assets/reproduce.sh`` header), so each control
records its own package sha256/bytes.  Large artifacts (2.78 GB PKG + 2.76 GB
extraction) are deleted after every control; only the auditor JSON is kept.

Run:
  python tools/ps4/par02/agent54/negative_controls_pkg_par02.py \
      --json reports/evidence/par02/agent54/p02d_negative_controls_pkg.json
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import importlib.util
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
AUDIT_SCRIPT = HERE / "audit_embedded_elf_shaders_agent54.py"
SCHEMA = "dgps4.par02.agent54.negative-controls-pkg/v1"
TASK = "par02"
AGENT = 54

CANON_ELF_SHA = "a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7"
CANON_EBOOT_SHA = "38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70"
STALE_SELF_F5F2_SHA = "5f8b231a956cf839bc745dfd49f6dc66ca99fa8718e5bf9fb9f47ef34c06ec71"
CANON_SFO_SHA = "f8b6ad254decbdbdddb9cf96baa23f2a96b72efa62ca31181c2f80a991a5925a"
CANON_ICON_SHA = "594aa72c10f0a0106599011788f4f1a1225f3d3b290fde442e93e2d860a1510e"
STAGING_FILE_COUNT = 423

CONTENT_ID = "IV0000-DGOD00001_00-DRUNKENGODDESS00"
META = {
    "title_id": "DGOD00001",
    "content_id": CONTENT_ID,
    "title": "Drunken Goddess Reflux",
    "version": "1.00",
    "category": "gd",
    "app_type": 1,
    "attribute": 0,
    "system_ver": 0,
    "download_data_size": 0,
}


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def free_bytes(path: pathlib.Path) -> int:
    return shutil.disk_usage(path).free


def link_staging(uroot: pathlib.Path, staging: pathlib.Path) -> int:
    """Hard-link all canonical extracted files except keystone into staging."""
    count = 0
    for root, dirs, files in os.walk(uroot):
        dirs.sort()
        rel_root = pathlib.Path(root).relative_to(uroot)
        (staging / rel_root).mkdir(parents=True, exist_ok=True)
        for name in sorted(files):
            rel = (rel_root / name).as_posix()
            if rel == "sce_sys/keystone":
                continue
            src = pathlib.Path(root) / name
            dst = staging / rel
            os.link(src, dst)
            count += 1
    return count


def load_build_pkg(repo: pathlib.Path):
    mod_path = repo / "scripts" / "ps4" / "build_pkg.py"
    spec = importlib.util.spec_from_file_location("dg_build_pkg", mod_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {mod_path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def parse_validate_output(text: str) -> dict:
    return {
        "ok_checks": len(re.findall(r"^\[OK\]", text, re.M)),
        "fail_checks": len(re.findall(r"^\[FAIL\]", text, re.M)),
        "tail": "\n".join(text.strip().splitlines()[-4:]),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", default=r"C:\dgps4-a54\repo")
    ap.add_argument("--uroot", default=r"C:\dgps4-a54\work\par02_agent54\extract_c1d9a22a\uroot")
    ap.add_argument("--staged-sfo", default=r"C:\dgps4-a54\work\p93_agent54\a50_stage_small\sce_sys\param.sfo")
    ap.add_argument("--staged-icon", default=r"C:\dgps4-a54\work\p93_agent54\a50_stage_small\sce_sys\icon0.png")
    ap.add_argument("--toolchain-bin", default=r"C:\dgps4-a54\work\p93_agent54\toolchain\windows")
    ap.add_argument("--toolchain-root", default=r"C:\dgps4-a54\work\p93_agent54\toolchain")
    ap.add_argument("--elf-dir", default=r"C:\dgps4-a54\work\p93_agent54")
    ap.add_argument("--stale-self", default=r"C:\dgps4-a54\work\p93_agent54\fself_test\repro_fixed.eboot.bin")
    ap.add_argument("--create-fself", default=r"C:\dgps4-a54\work\p93_agent54\toolchain\windows\create-fself.exe")
    ap.add_argument("--build-info", default=r"C:\dgps4-a54\work\p95_agent54\release_assets\build-info.txt")
    ap.add_argument("--package-report", default=r"C:\dgps4-a54\work\p95_agent54\release_assets\package-report.json")
    ap.add_argument("--scratch", default=r"C:\dgps4-a54\work\par02_agent54\neg_pkg")
    ap.add_argument("--evidence-dir", default=r"C:\dgps4-a54\repo\reports\evidence\par02\agent54")
    ap.add_argument("--only", action="append", default=[],
                    help="run only the named control(s) (repeatable)")
    ap.add_argument("--json", help="write combined JSON evidence here")
    args = ap.parse_args(argv)

    repo = pathlib.Path(args.repo)
    uroot = pathlib.Path(args.uroot)
    staged_sfo = pathlib.Path(args.staged_sfo)
    staged_icon = pathlib.Path(args.staged_icon)
    toolchain_bin = pathlib.Path(args.toolchain_bin)
    toolchain_root = pathlib.Path(args.toolchain_root)
    pkgtool = toolchain_bin / "PkgTool.Core.exe"
    create_gp4 = toolchain_bin / "create-gp4.exe"
    elf_dir = pathlib.Path(args.elf_dir)
    canon_elf = elf_dir / "a44_canonical_small" / "drunken_goddess.elf"
    stale_self = pathlib.Path(args.stale_self)
    create_fself = pathlib.Path(args.create_fself)
    build_info = pathlib.Path(args.build_info)
    package_report = pathlib.Path(args.package_report)
    scratch = pathlib.Path(args.scratch)
    evidence_dir = pathlib.Path(args.evidence_dir)

    for p in (uroot, staged_sfo, staged_icon, pkgtool, create_gp4, canon_elf,
              stale_self, create_fself, build_info, package_report, AUDIT_SCRIPT):
        if not p.exists():
            raise SystemExit(f"missing required input: {p}")
    scratch.mkdir(parents=True, exist_ok=True)
    evidence_dir.mkdir(parents=True, exist_ok=True)

    input_hashes = {
        "uroot_files": sum(1 for _ in uroot.rglob("*") if _.is_file()),
        "canonical_elf_sha256": sha256_file(canon_elf),
        "stale_self_sha256": sha256_file(stale_self),
        "staged_sfo_sha256": sha256_file(staged_sfo),
        "staged_icon_sha256": sha256_file(staged_icon),
        "build_info_sha256": sha256_file(build_info),
        "package_report_sha256": sha256_file(package_report),
        "pkgtool_sha256": sha256_file(pkgtool),
        "create_gp4_sha256": sha256_file(create_gp4),
        "create_fself_sha256": sha256_file(create_fself),
        "stale_movie_manifest_sha256": "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f",
    }
    if input_hashes["canonical_elf_sha256"] != CANON_ELF_SHA:
        raise SystemExit("canonical ELF sha mismatch")
    if input_hashes["stale_self_sha256"] != STALE_SELF_F5F2_SHA:
        raise SystemExit(f"stale self sha mismatch: {input_hashes['stale_self_sha256']}")
    if input_hashes["staged_sfo_sha256"] != CANON_SFO_SHA:
        raise SystemExit(f"staged param.sfo sha mismatch: {input_hashes['staged_sfo_sha256']}")
    if input_hashes["staged_icon_sha256"] != CANON_ICON_SHA:
        raise SystemExit(f"staged icon0.png sha mismatch: {input_hashes['staged_icon_sha256']}")

    bp = load_build_pkg(repo)
    tools = bp.Tools(toolchain_root, toolchain_bin, ".exe")
    env = bp.make_env(tools)
    env.setdefault("DOTNET_SYSTEM_GLOBALIZATION_INVARIANT", "1")

    controls_spec = [
        {
            "id": "pkg_stale_elf_f5f288ed_self",
            "description": "valid rebuilt PKG whose eboot.bin is the stale f5f288ed create-fself SELF (clean token, wrong ELF identity)",
            "mutation": {"replace_eboot_from": str(stale_self),
                         "stale_self_sha256": STALE_SELF_F5F2_SHA},
            "extra_audit_args": [],  # no --create-fself: stale embedded -in path must not be mirrored
            "expect_fail": [
                "eboot.embedded_elf.main_blobs_exact",
                "eboot.embedded_elf.all_pt_load_covered",
                "eboot.embedded_elf.entry_matches",
                "metadata.build_info.eboot_sha_matches_embedded",
                "metadata.build_info.pkg_sha_matches",
                "metadata.build_info.pkg_bytes_matches",
                "metadata.report.eboot_sha_matches_embedded",
            ],
            "must_pass_groups": ["pkg", "elf", "shaders", "movies", "boot", "labels", "tree"],
            "must_pass_names": [
                "eboot.fself_parse", "eboot.fself_file_size_matches",
                "eboot.fself_entries_sane", "eboot.shader_token.clean_exactly_one",
                "eboot.shader_token.no_host_mangled", "eboot.shader_token.raw_occurrences_one",
            ],
        },
        {
            "id": "pkg_stale_shader_legacy5",
            "description": "valid rebuilt PKG with pre-p23 legacy 5-shader set (dg_scene3d.vert.sb + dg_scene3d.frag.sb deleted)",
            "mutation": {"delete": ["assets/shaders/dg_scene3d.vert.sb",
                                    "assets/shaders/dg_scene3d.frag.sb"]},
            "extra_audit_args": ["--create-fself", str(create_fself), "--repro-mirror"],
            "expect_fail": [
                "tree.file_count_uroot",
                "tree.required_count_421",
                "tree.extras_count_321",
                "tree.extras_buckets",
                "tree.assets_total_104_base_96",
                "tree.shaders_7_in_extras",
                "shaders.exact_set",
                "shaders.validate_sb_7_of_7",
                "shaders.manifest_sha_8cfd506e",
                "metadata.build_info.pkg_sha_matches",
                "metadata.build_info.pkg_bytes_matches",
            ],
            "must_pass_groups": ["pkg", "elf", "eboot", "movies", "boot", "labels"],
            "must_pass_names": [
                "shaders.pin.clear.frag.sb", "shaders.pin.dg_2d.frag.sb",
                "shaders.pin.dg_2d.vert.sb", "shaders.pin.tri_static.frag.sb",
                "shaders.pin.tri_static.vert.sb",
            ],
        },
        {
            "id": "pkg_tampered_shader_clear_frag_byte",
            "description": "valid rebuilt PKG with one byte flipped at the end of assets/shaders/clear.frag.sb",
            "mutation": {"tamper_shader": ["assets/shaders/clear.frag.sb", -1, 0x01]},
            "extra_audit_args": ["--create-fself", str(create_fself), "--repro-mirror"],
            "expect_fail": [
                "shaders.pin.clear.frag.sb",
                "shaders.manifest_sha_8cfd506e",
                "metadata.build_info.pkg_sha_matches",
            ],
            "must_pass_groups": ["pkg", "elf", "eboot", "tree", "movies", "boot", "labels"],
            "must_pass_names": [
                "shaders.validate_sb_7_of_7", "shaders.exact_set",
                "shaders.pin.dg_2d.frag.sb", "shaders.pin.dg_2d.vert.sb",
                "shaders.pin.dg_scene3d.frag.sb", "shaders.pin.dg_scene3d.vert.sb",
                "shaders.pin.tri_static.frag.sb", "shaders.pin.tri_static.vert.sb",
                # A one-byte XOR tamper is size-preserving, so the rebuilt PKG has
                # the same 2,784,952,320 bytes as the canonical PKG: build-info
                # pkg_bytes still matches by coincidence (asserted to pass), while
                # pkg_sha256 rejects and the shader pin/manifest gates reject.
                "metadata.build_info.pkg_bytes_matches",
            ],
        },
    ]
    if args.only:
        controls_spec = [c for c in controls_spec if c["id"] in set(args.only)]
        if not controls_spec:
            raise SystemExit(f"--only matched no control: {args.only}")

    results = []
    all_ok = True
    for spec in controls_spec:
        cid = spec["id"]
        print(f"\n[control] {cid}", flush=True)
        staging = scratch / ("staging_" + cid)
        outdir = scratch / ("out_" + cid)
        # PkgTool resolves GP4 file entries relative to the GP4's own directory,
        # and build_pkg's default is <staging>/pkg.gp4 (excluded from collect_files).
        gp4_path = staging / "pkg.gp4"
        extract_dir = scratch / ("extract_" + cid)
        out_json = evidence_dir / f"p02d_pkg_neg_{cid}.json"
        for p in (staging, outdir, extract_dir):
            if p.exists():
                shutil.rmtree(p)
        if gp4_path.exists():
            gp4_path.unlink()
        t0 = time.time()
        rec: dict = {"id": cid, "description": spec["description"],
                     "mutation": spec["mutation"],
                     "extra_audit_args": spec["extra_audit_args"],
                     "expect_fail": spec["expect_fail"],
                     "must_pass_groups": spec["must_pass_groups"],
                     "must_pass_names": spec["must_pass_names"]}
        try:
            n = link_staging(uroot, staging)
            shutil.copyfile(staged_sfo, staging / "sce_sys" / "param.sfo")
            shutil.copyfile(staged_icon, staging / "sce_sys" / "icon0.png")
            staged_count = sum(1 for _ in staging.rglob("*") if _.is_file())
            print(f"    staging files={staged_count} (hard-linked {n})", flush=True)
            rec["staging_files"] = staged_count
            if staged_count != STAGING_FILE_COUNT:
                raise RuntimeError(f"staging file count {staged_count} != {STAGING_FILE_COUNT}")

            mut = spec["mutation"]
            if "replace_eboot_from" in mut:
                eb = staging / "eboot.bin"
                eb.unlink()
                shutil.copyfile(pathlib.Path(mut["replace_eboot_from"]), eb)
                rec["mutation_applied"] = {
                    "eboot.bin": {"sha256": sha256_file(eb), "bytes": eb.stat().st_size}}
                print(f"    replaced eboot.bin -> {rec['mutation_applied']['eboot.bin']['sha256'][:12]}", flush=True)
            for rel in mut.get("delete", []):
                p = staging / rel
                old_sha = sha256_file(p)
                p.unlink()
                rec.setdefault("mutation_applied", {})[rel] = {
                    "deleted": True, "old_sha256": old_sha}
                print(f"    deleted {rel} (old {old_sha[:12]})", flush=True)
            if "tamper_shader" in mut:
                rel, idx, xor = mut["tamper_shader"]
                p = staging / rel
                old_sha = sha256_file(p)
                data = bytearray(p.read_bytes())
                data[idx] = data[idx] ^ xor
                p.unlink()
                p.write_bytes(bytes(data))
                new_sha = sha256_file(p)
                rec.setdefault("mutation_applied", {})[rel] = {
                    "old_sha256": old_sha, "new_sha256": new_sha, "bytes": len(data)}
                print(f"    tampered {rel}: {old_sha[:12]} -> {new_sha[:12]}", flush=True)

            print(f"    building fake PKG via build_pkg.build_package (create-gp4 + PkgTool pkg_build) ...", flush=True)
            tb = time.time()
            bp.build_package(staging, outdir, gp4_path, META, tools, env,
                             regenerate_sfo=False, skip_icon_check=False, validate=True)
            rec["build_seconds"] = round(time.time() - tb, 1)
            pkg_path = outdir / f"{CONTENT_ID}.pkg"
            if not pkg_path.is_file():
                raise RuntimeError(f"pkg_build did not create {pkg_path}")
            pkg_bytes = pkg_path.stat().st_size
            pkg_sha = sha256_file(pkg_path)
            rec["pkg"] = {"name": pkg_path.name, "bytes": pkg_bytes, "sha256": pkg_sha,
                          "build_seconds": rec["build_seconds"]}
            print(f"    built {pkg_path.name}: {pkg_bytes} B sha256={pkg_sha}", flush=True)

            cmd = [
                sys.executable, str(AUDIT_SCRIPT),
                "--pkg", str(pkg_path), "--pkgtool", str(pkgtool),
                "--elf", str(canon_elf),
                "--build-info", str(build_info),
                "--package-report", str(package_report),
                "--expect-pkg-sha256", pkg_sha,
                "--expect-pkg-bytes", str(pkg_bytes),
                "--expect-elf-sha256", CANON_ELF_SHA,
                "--extract-dir", str(extract_dir),
                "--json", str(out_json),
            ] + spec["extra_audit_args"]
            rec["audit_command"] = subprocess.list2cmdline(cmd)
            print("    running auditor --pkg ...", flush=True)
            cp = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                                errors="replace", timeout=1800)
            rec["audit_exit_code"] = cp.returncode
            rec["audit_stdout_tail"] = "\n".join((cp.stdout or "").strip().splitlines()[-12:])
            if cp.stderr:
                rec["audit_stderr_tail"] = cp.stderr[-800:]
            if not out_json.is_file():
                raise RuntimeError(f"auditor wrote no JSON (exit={cp.returncode}): {cp.stdout[-500:]}\n{cp.stderr[-500:]}")
            audit = json.loads(out_json.read_text(encoding="utf-8"))
            rec["audit_summary"] = audit.get("summary")
            rec["audit_pkg_validate"] = (audit.get("pkg") or {}).get("pkg_validate")
            rec["audit_pkg_listentries"] = {
                "entries": ((audit.get("pkg") or {}).get("pkg_listentries") or {}).get("entries"),
                "names": ((audit.get("pkg") or {}).get("pkg_listentries") or {}).get("names"),
            }
            checks = audit.get("checks", [])
            failed_names = [c["name"] for c in checks
                            if not c["ok"] and c.get("severity") != "warn"]
            rec["failed_count"] = len(failed_names)
            rec["failed_names"] = failed_names
            rec["failed_checks"] = [
                {"name": c["name"], "detail": c["detail"]}
                for c in checks if not c["ok"] and c.get("severity") != "warn"]
            rec["expected_hits"] = [n for n in spec["expect_fail"] if n in failed_names]
            rec["expected_missing"] = [n for n in spec["expect_fail"] if n not in failed_names]
            rec["unexpected_failures"] = [n for n in failed_names if n not in spec["expect_fail"]]
            must_pass_failed = []
            for c in checks:
                if c.get("severity") == "warn":
                    continue
                if c["group"] in spec["must_pass_groups"] and not c["ok"]:
                    must_pass_failed.append(c["name"])
                if c["name"] in spec["must_pass_names"] and not c["ok"]:
                    must_pass_failed.append(c["name"])
            rec["must_pass_failed"] = sorted(set(must_pass_failed))
            pkg_fails = [c["name"] for c in checks if c["group"] == "pkg" and not c["ok"]]
            valid_pkg = (
                rec["audit_exit_code"] == 1
                and (rec.get("audit_pkg_validate") or {}).get("exit_code") == 0
                and (rec.get("audit_pkg_validate") or {}).get("ok") == 28
                and (rec.get("audit_pkg_validate") or {}).get("fail") == 0
                and not pkg_fails
            )
            rec["pkg_container_valid_28_0"] = valid_pkg
            rec["control_ok"] = bool(
                valid_pkg
                and audit.get("summary", {}).get("verdict") == "FAIL"
                and not rec["expected_missing"]
                and not rec["must_pass_failed"]
            )
            print(f"    audit: {audit.get('summary')} pkg_validate="
                  f"{(rec.get('audit_pkg_validate') or {}).get('ok')}/"
                  f"{(rec.get('audit_pkg_validate') or {}).get('fail')}; "
                  f"failed={rec['failed_count']} expected_missing={rec['expected_missing']} "
                  f"must_pass_failed={rec['must_pass_failed']} control_ok={rec['control_ok']}",
                  flush=True)
            for fc in rec["failed_checks"]:
                print(f"       FAIL {fc['name']}: {fc['detail'][:160]}", flush=True)
            if not rec["control_ok"]:
                all_ok = False
        except Exception as exc:  # noqa: BLE001
            rec["error"] = f"{type(exc).__name__}: {exc}"
            rec["control_ok"] = False
            all_ok = False
            print(f"    ERROR: {rec['error']}", flush=True)
        finally:
            rec["elapsed_seconds"] = round(time.time() - t0, 1)
            for p in (staging, outdir, extract_dir):
                if p.exists():
                    shutil.rmtree(p, ignore_errors=True)
            rec["scratch_cleaned"] = not any(p.exists() for p in (staging, outdir, extract_dir, gp4_path))
            rec["disk_free_bytes_after"] = free_bytes(scratch)
            print(f"    cleaned scratch; free={rec['disk_free_bytes_after'] / 1e9:.2f} GB "
                  f"elapsed={rec['elapsed_seconds']}s", flush=True)
        results.append(rec)

    verdict = "PASS" if all_ok and results else "FAIL"
    evidence = {
        "schema": SCHEMA,
        "task": TASK,
        "agent": AGENT,
        "generated_utc": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "command": " ".join(sys.argv),
        "inputs": {
            "uroot": str(uroot), "staged_sfo": str(staged_sfo),
            "staged_icon": str(staged_icon), "canonical_elf": str(canon_elf),
            "stale_self": str(stale_self), "toolchain_bin": str(toolchain_bin),
            "build_info": str(build_info), "package_report": str(package_report),
            "audit_script": str(AUDIT_SCRIPT),
        },
        "input_hashes": input_hashes,
        "expectations": {
            "canonical_elf_sha256": CANON_ELF_SHA,
            "canonical_eboot_sha256": CANON_EBOOT_SHA,
            "stale_self_f5f288ed_sha256": STALE_SELF_F5F2_SHA,
            "staging_file_count": STAGING_FILE_COUNT,
            "pkg_non_determinism_note": "create-gp4/PkgTool embed timestamps so rebuilt PKG bytes/hashes differ across runs; each mutated PKG passes PkgTool pkg_validate 28/0 and is rejected on embedded ELF/shader/identity gates, not on its own container checks (each control supplies its own mutated pkg sha256/bytes to --expect-pkg-sha256/--expect-pkg-bytes).",
        },
        "controls": results,
        "summary": {
            "verdict": verdict,
            "controls": len(results),
            "controls_ok": sum(1 for r in results if r.get("control_ok")),
            "controls_valid_pkg_28_0": sum(1 for r in results if r.get("pkg_container_valid_28_0")),
            "all_rejected_with_expected_gates": all(
                r.get("control_ok") for r in results) if results else False,
        },
    }
    if args.json:
        out = pathlib.Path(args.json)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {out}", flush=True)
    print(f"agent-54 par02 P02-D PKG negative controls: {verdict} "
          f"({evidence['summary']['controls_ok']}/{len(results)} controls as expected)", flush=True)
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
