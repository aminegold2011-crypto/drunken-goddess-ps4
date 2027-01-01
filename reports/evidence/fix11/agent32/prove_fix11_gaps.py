#!/usr/bin/env python3
"""Independent fix11 helper proofs for agent-32 (no edits to owner files).

Proves three concrete gaps on agent-5/fix11 @ 34698075 with executable checks:

1. package_full.py --packaging-lock accepts *additive* --extra-file inputs.  The
   declared lock covers N staged files, but a non-colliding additive extra is
   silently appended (lock summary still reports N).  The build wrapper also
   passes PS4_EXTRA_FILES / PS4_EXTRA_FILE_LIST / PS4_SHADER_DIR /
   PS4_PREPARED_MOVIES_MANIFEST through in full+lock mode, and write_reproduce
   drops those additive inputs whenever a lock is present.

2. verify_p30_release.py never validates or cross-checks report
   staging.packaging_lock against build-info packaging_lock* fields.  A real
   P30 fixture release with a declared lock PASSes even when:
   - build-info lock sha != report lock sha,
   - report lock verified=false and lock counts/totals disagree with report
     extras and build-info counts,
   - build-info omits packaging_inputs_verified while report says false.

3. The portability fix itself is confirmed: write_reproduce.py emits no
   build-host paths in comments or active lines for a lock build, and the
   fixture passes the verifier's pkg_report_sha256 check.

Run from anywhere:
  python -X utf8 prove_fix11_gaps.py --owner-root <checkout of agent-5/fix11>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tempfile
from pathlib import Path


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--owner-root", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--bundle-dir", default=None)
    ap.add_argument("--inputs-root", default=None)
    ns = ap.parse_args()
    owner = Path(ns.owner_root).resolve()
    sys.path.insert(0, str(owner))
    sys.path.insert(0, str(owner / "scripts" / "ps4"))
    sys.path.insert(0, str(owner / "scripts" / "ps4" / "ci"))
    sys.path.insert(0, str(owner / "tools" / "ps4" / "release_gate"))

    import package_full as pf
    import packaging_lock as plock
    import verify_p30_release as vp
    import write_reproduce as wr
    from tests.ps4.test_bundle_reference import PackagingLockTests
    from tests.ps4.test_p30_release_verifier import P30Fixture

    out: dict = {"owner_root": str(owner), "findings": {}}

    # ------------------------------------------------------------------
    # 1. Additive extras accepted alongside --packaging-lock
    # ------------------------------------------------------------------
    tc = PackagingLockTests("test_plan_extra_files_uses_lock_and_additive_extras_collide")
    tc.setUp()
    try:
        extra_host = tc.tmp / "undeclared.bin"
        extra_host.write_bytes(b"undeclared-additive-payload")
        args = __import__("argparse").Namespace(
            mode="full",
            bundle_dir=str(tc.bundle),
            packaging_lock=str(tc.lock_path),
            inputs_root=str(tc.inputs),
            lock_repo_root=str(tc.repo),
            shader_dir=None,
            extra_file=[[str(extra_host), "assets/undeclared.bin"]],
            extra_file_list=None,
        )
        records = pf.plan_extra_files(args)
        summary = getattr(args, "_packaging_lock_summary")
        stage_dir = tc.tmp / "lock_plus_additive_stage"
        staged_records, methods = pf.stage_extra_files(
            stage_dir, records, hardlink=False, dry_run=False)
        additive_staged = stage_dir / "assets" / "undeclared.bin"
        out["findings"]["additive_extra_with_lock"] = {
            "lock_total_staged": summary["counts"]["total_staged"],
            "plan_records": len(records),
            "additive_paths": [r["path"] for r in records if r["path"] == "assets/undeclared.bin"],
            "additive_has_origin": [r.get("origin") for r in records if r["path"] == "assets/undeclared.bin"],
            "accepted": len(records) == summary["counts"]["total_staged"] + 1,
            "lock_summary_still_reports": summary["counts"]["total_staged"],
            "lock_summary_verified": summary["verified"],
            "staged_records": len(staged_records),
            "staged_additive_exists": additive_staged.is_file(),
            "staged_additive_sha256": sha256_bytes(additive_staged.read_bytes()) if additive_staged.is_file() else None,
            "staged_additive_record": [r for r in staged_records if r["path"] == "assets/undeclared.bin"],
            "staging_methods": methods,
            "report_counts_derive_from_len_records": (
                '"extra_asset_file_count": len(extra_records)' in (owner / "scripts/ps4/package_full.py").read_text(encoding="utf-8")),
            "note": "lock verified true; additive extra staged outside lock and inflates report extra counts",
        }
        # Collision is still rejected (control).
        collided = False
        args.extra_file = [[str(tc.repo / "data" / "table.bin"), "data/table.bin"]]
        try:
            pf.plan_extra_files(args)
        except pf.PackageError as exc:
            collided = "duplicate staged path" in str(exc)
        out["findings"]["additive_extra_with_lock"]["collision_control_rejected"] = collided

        # Static check of the wrapper: additive env args are passed even in lock mode.
        wrapper = (owner / "scripts" / "ps4" / "ci" / "build-ps4-full-package.sh").read_text(
            encoding="utf-8")
        checks = {
            "lock_arg_added": 'PKG_ARGS+=(--packaging-lock "$(native "$PACKAGING_LOCK")")' in wrapper,
            "extra_env_passed": 'PKG_ARGS+=(--extra-file-list "$(native "$EXTRA_FILE_LIST")")' in wrapper
            and 'PKG_ARGS+=(--extra-file "$(native "${EXTRA_HOSTS[$i]}")" "${EXTRA_STAGES[$i]}")' in wrapper,
            "shader_dir_passed": 'PKG_ARGS+=(--shader-dir "$(native "$SHADER_DIR")")' in wrapper,
            "prepared_passed": '"assets/prepared_movies_manifest.json"' in wrapper,
            "no_lock_mode_guard": "declared-lock mode rejects" not in wrapper.lower(),
        }
        out["findings"]["additive_extra_with_lock"]["wrapper_static"] = checks
    finally:
        tc.tearDown()

    # ------------------------------------------------------------------
    # 2. Verifier does not cross-check lock provenance against report
    # ------------------------------------------------------------------
    tmp = tempfile.TemporaryDirectory(prefix="fix11-a32-verify-")
    try:
        fx = P30Fixture(Path(tmp.name))
        single = fx.make_single_release()

        lock_rel = "analysis/packaging/release_inputs.lock.json"
        report_lock = {
            "schema": plock.LOCK_SCHEMA,
            "label": "dg-release-inputs-v2",
            "lock_path": lock_rel,
            "lock_bytes": 2287,
            "lock_sha256": "a" * 64,
            "verified": True,
            "counts": {
                "extras": 314, "shaders": 7, "origin_repo": 182,
                "origin_bundle": 85, "origin_inputs": 47, "total_staged": 321,
            },
            "totals": {
                "extras_bytes": 191386894, "shaders_bytes": 2052, "total_bytes": 191388946,
            },
            "prepared_movies_manifest": {
                "repo_path": "analysis/video/prepared_movies_manifest.json",
                "bytes": 292017,
                "sha256": "c" * 64,
                "stage_paths": [
                    "analysis/video/prepared_movies_manifest.json",
                    "assets/prepared_movies_manifest.json",
                    "movies/prepared_movies_manifest.json",
                ],
            },
            "shader_manifest": {
                "repo_path": "analysis/packaging/shaders/gnm/shader-manifest.json",
                "bytes": 1234,
                "sha256": "d" * 64,
            },
        }
        base_bi = {
            "packaging_lock": lock_rel,
            "packaging_lock_sha256": "a" * 64,
            "packaging_lock_bytes": "2287",
            "packaging_inputs_verified": "true",
            "packaging_inputs_total_staged": "321",
            "packaging_input_origin_repo": "182",
            "packaging_input_origin_bundle": "85",
            "packaging_input_origin_inputs": "47",
            "packaging_inputs_total_bytes": "191388946",
            "prepared_movies_manifest_sha256": "c" * 64,
            "shader_manifest_sha256": "d" * 64,
        }

        def set_kv(path: Path, updates: dict[str, str], remove: tuple[str, ...] = ()) -> None:
            lines = path.read_text(encoding="utf-8").splitlines()
            seen = set()
            new = []
            for line in lines:
                if "=" in line and not line.startswith("#"):
                    k = line.split("=", 1)[0]
                    if k in remove:
                        continue
                    if k in updates:
                        new.append(f"{k}={updates[k]}")
                        seen.add(k)
                        continue
                new.append(line)
            for k, v in updates.items():
                if k not in seen:
                    new.append(f"{k}={v}")
            path.write_text("\n".join(new) + "\n", encoding="utf-8")

        def prepare(lock_block: dict | None, bi_fields: dict[str, str] | None,
                    bi_remove: tuple[str, ...] = (), rep_extra_lines: list[str] | None = None
                    ) -> tuple[Path, dict]:
            # reset from pristine single each time
            s = fx.make_single_release()
            rep = fx.load_report()
            # preserve fixture report values but we need the single copy
            rep = json.loads((s / "package-report.json").read_text(encoding="utf-8"))
            if lock_block is not None:
                rep["staging"]["packaging_lock"] = lock_block
            (s / "package-report.json").write_text(
                json.dumps(rep, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            new_sha = sha256_bytes((s / "package-report.json").read_bytes())
            if bi_fields is not None:
                upd = dict(bi_fields)
                upd["pkg_report_sha256"] = new_sha
                set_kv(s / "build-info.txt", upd, remove=bi_remove)
            else:
                set_kv(s / "build-info.txt", {"pkg_report_sha256": new_sha})
            if rep_extra_lines:
                rp = s / "reproduce.sh"
                rp.write_text(rp.read_text(encoding="utf-8") + "\n" + "\n".join(rep_extra_lines) + "\n",
                              encoding="utf-8")
            fx.resign_single_release(s)
            return s, fx.verify_single(s, expected_sha256=fx.pkg_sha, expected_bytes=len(fx.pkg_bytes))

        repro_lines = [
            f"export PS4_PACKAGING_LOCK='{lock_rel}'",
            ': "${PS4_INPUTS_ROOT:?Set PS4_INPUTS_ROOT}"',
        ]
        s0, r0 = prepare(report_lock, base_bi, rep_extra_lines=repro_lines)
        out["findings"]["verifier_lock_provenance"] = {
            "consistent_fixture_ok": bool(r0.get("ok")),
            "consistent_fixture_verdict": r0.get("verdict"),
        }

        # 2a. build-info lock sha differs from package-report lock sha.
        bi_mismatch = dict(base_bi)
        bi_mismatch["packaging_lock_sha256"] = "b" * 64
        s1, r1 = prepare(report_lock, bi_mismatch, rep_extra_lines=repro_lines)
        out["findings"]["verifier_lock_provenance"]["build_info_sha_ne_report_sha"] = {
            "ok": bool(r1.get("ok")),
            "verdict": r1.get("verdict"),
            "errors": [e.get("check") for e in r1.get("errors", [])][:10],
            "report_lock_sha": report_lock["lock_sha256"],
            "build_info_lock_sha": bi_mismatch["packaging_lock_sha256"],
        }

        # 2b. report lock verified=false, impossible counts/totals vs report
        #     extras and vs build-info; build-info still claims true/321.
        bad_lock = json.loads(json.dumps(report_lock))
        bad_lock["verified"] = False
        bad_lock["lock_path"] = "analysis/packaging/other.lock.json"
        bad_lock["counts"]["total_staged"] = 999
        bad_lock["counts"]["extras"] = 999
        bad_lock["totals"]["total_bytes"] = 12345
        bad_lock["prepared_movies_manifest"]["sha256"] = "e" * 64
        bad_lock["shader_manifest"]["sha256"] = "f" * 64
        s2, r2 = prepare(bad_lock, base_bi, rep_extra_lines=repro_lines)
        out["findings"]["verifier_lock_provenance"]["report_lock_tampered_vs_build_info"] = {
            "ok": bool(r2.get("ok")),
            "verdict": r2.get("verdict"),
            "errors": [e.get("check") for e in r2.get("errors", [])][:10],
            "report_lock": {k: bad_lock[k] for k in ("lock_path", "lock_sha256", "verified", "counts")},
            "report_staging_extras": len(
                json.loads((s2 / "package-report.json").read_text(encoding="utf-8"))["staging"]["extras"]),
        }

        # 2c. build-info omits packaging_inputs_verified while report says false.
        bi_no_verified = {k: v for k, v in base_bi.items() if k != "packaging_inputs_verified"}
        s3, r3 = prepare(bad_lock, bi_no_verified, rep_extra_lines=repro_lines)
        out["findings"]["verifier_lock_provenance"]["build_info_omits_verified_report_false"] = {
            "ok": bool(r3.get("ok")),
            "verdict": r3.get("verdict"),
            "errors": [e.get("check") for e in r3.get("errors", [])][:10],
        }

        # 2d. control: build-info explicitly verified=false must fail.
        bi_false = dict(base_bi)
        bi_false["packaging_inputs_verified"] = "false"
        s4, r4 = prepare(report_lock, bi_false, rep_extra_lines=repro_lines)
        out["findings"]["verifier_lock_provenance"]["control_bi_verified_false"] = {
            "ok": bool(r4.get("ok")),
            "errors": [e.get("check") for e in r4.get("errors", [])][:10],
        }
    finally:
        tmp.cleanup()

    # ------------------------------------------------------------------
    # 3. reproduce.sh host-path portability scan (confirmation)
    # ------------------------------------------------------------------
    with tempfile.TemporaryDirectory(prefix="fix11-a32-repro-") as td:
        td_path = Path(td)
        report = {
            "generated_utc": "2027-01-01T00:00:00Z",
            "status": "ok",
            "dry_run": False,
            "bundle": {"build_id": "x", "manifest": {"sha256": "a" * 64},
                       "counts": {"packs": 1, "entries": 1, "loose_entries": 0},
                       "totals": {"total_bytes": 1}},
            "package": {"bytes": 1, "sha256": "b" * 64},
            "staging": {"packaging_lock": {"lock_sha256": "a" * 64},
                        "extra_asset_file_count": 321, "extra_asset_total_bytes": 1},
        }
        report_path = td_path / "report.json"
        report_path.write_text(json.dumps(report), encoding="utf-8")
        args = __import__("argparse").Namespace(
            mode="full", dry_run=False, split_release=1, split_chunk_bytes=1992294400,
            content_id="UP0001-CUSA00001_00-0000000000000000",
            title_id="CUSA00001", title="Drunken Goddess Reflux", version="01.00",
            toolchain="C:/host/OpenOrbis", toolchain_version="v0.5.4",
            toolchain_sha256="c" * 64, python="C:/host/Python/python.exe",
            repo_root="C:/dgps4-a30/docs/repo", repo_commit="1" * 40,
            bundle_dir="C:/dgps4-a30/work/bundle_v2",
            reference_dir="C:/dgps4-a30/docs/repo/analysis/bundle_v2",
            shader_dir="C:/dgps4-a30/work/shaders",
            prepared_movies_manifest="C:/dgps4-a30/work/prepared_movies_manifest.json",
            extra_file=[["C:/dgps4-a30/work/extra.bin", "assets/extra.bin"]],
            extra_file_list=None, packaging_lock="analysis/packaging/release_inputs.lock.json",
            packaging_lock_sha256="a" * 64, requires_inputs=1,
            render_ps4_gnm="ON", video_enable_openh264="ON",
            pin=["openh264_library_sha256=" + "d" * 64],
        )
        script = wr.render_script(args, wr.load_observed(report_path), "2027-01-01T00:00:00Z")
        host_tokens = ["C:/", "C:\\", "dgps4-a30"]
        import re
        active_host = [
            ln for ln in script.splitlines()
            if ln.strip() and not ln.lstrip().startswith("#")
            and re.search(r"(?<![A-Za-z0-9_])[A-Za-z]:[\\/]", ln)
        ]
        any_host = {tok: (tok in script) for tok in host_tokens}
        out["findings"]["reproduce_portability"] = {
            "active_host_lines": active_host,
            "host_tokens_in_whole_script": any_host,
            "repo_commit_comment_matches_verifier_regex": bool(
                re.search(r"^#\s*repo_commit_at_build='([0-9a-f]{40})'$", script, re.M)),
            "exports_packaging_lock": "export PS4_PACKAGING_LOCK='analysis/packaging/release_inputs.lock.json'" in script,
            "requires_inputs_root": "PS4_INPUTS_ROOT:?" in script,
            "no_extra_files_when_lock": "PS4_EXTRA_FILES" not in script,
            "additive_shader_dir_dropped": "PS4_SHADER_DIR" not in script,
            "additive_prepared_manifest_dropped": "PS4_PREPARED_MOVIES_MANIFEST" not in script,
            "additive_extra_file_dropped": "PS4_EXTRA_FILES" not in script,
            "observed_counts_recorded_as_comments": {
                "extra_asset_file_count": "# observed.extra_asset_file_count=321" in script,
            },
            "note": ("render_script silently drops shader_dir/prepared_movies_manifest/extra_file "
                     "when packaging_lock is set (inputs passed to render_script in this probe)"),
        }

    # ------------------------------------------------------------------
    # 4. Real committed lock: repo-origin entries against owner checkout
    # ------------------------------------------------------------------
    lock_path = owner / "analysis" / "packaging" / "release_inputs.lock.json"
    lock = json.loads(lock_path.read_text(encoding="utf-8"))
    repo_ok = repo_bad = 0
    bad = []
    for rec in lock["extras"]:
        if rec["origin"] != "repo":
            continue
        p = owner / Path(rec["path"])
        ok = p.is_file() and p.stat().st_size == rec["bytes"] and sha256_file(p) == rec["sha256"]
        repo_ok += int(ok)
        if not ok:
            repo_bad += 1
            bad.append(rec["path"])
    sh_ok = sh_bad = 0
    for rec in lock["shaders"]["entries"]:
        p = owner / rec["repo_path"]
        ok = p.is_file() and p.stat().st_size == rec["bytes"] and sha256_file(p) == rec["sha256"]
        sh_ok += int(ok)
        if not ok:
            sh_bad += 1
    prep = lock["prepared_movies_manifest"]
    prep_p = owner / prep["repo_path"]
    prep_ok = prep_p.is_file() and sha256_file(prep_p) == prep["sha256"] and prep_p.stat().st_size == prep["bytes"]
    sh_manifest_p = owner / lock["shaders"]["manifest"]
    sh_manifest_ok = (sh_manifest_p.is_file()
                      and sha256_file(sh_manifest_p) == lock["shaders"]["manifest_sha256"])
    frag = json.loads((owner / "analysis/fonts/font_atlas_fragment.json").read_text(encoding="utf-8"))
    frag_map = {str(e.get("source", "")).split("/")[-1]: e.get("sha256")
                for e in frag.get("entries", []) if e.get("type") == "texture"}
    atlas_checked = atlas_ok = 0
    for rec in lock["extras"]:
        if rec["origin"] != "inputs":
            continue
        name = Path(rec["stage_path"]).name
        if name.startswith("font_atlas_") and name.endswith(".r8"):
            atlas_checked += 1
            atlas_ok += int(frag_map.get(name) == rec["sha256"])
    out["findings"]["committed_lock_repo_entries"] = {
        "lock_sha256": sha256_file(lock_path),
        "lock_bytes": lock_path.stat().st_size,
        "counts": lock["counts"],
        "repo_origin_ok": repo_ok,
        "repo_origin_bad": repo_bad,
        "shader_files_ok": sh_ok,
        "shader_files_bad": sh_bad,
        "prepared_manifest_ok": prep_ok,
        "shader_manifest_ok": sh_manifest_ok,
        "atlas_fragment_checked": atlas_checked,
        "atlas_fragment_ok": atlas_ok,
        "bad": bad[:5],
    }

    if ns.bundle_dir and ns.inputs_root:
        try:
            summary = plock.verify_lock(
                lock_path, repo_root=owner,
                bundle_dir=Path(ns.bundle_dir).resolve(),
                inputs_root=Path(ns.inputs_root).resolve(),
            )
            out["findings"]["committed_lock_all_inputs"] = {
                "verified": summary["verified"],
                "counts": summary["counts"],
                "totals": summary["totals"],
                "lock_sha256": sha256_file(lock_path),
            }
        except Exception as exc:  # noqa: BLE001
            out["findings"]["committed_lock_all_inputs"] = {"error": str(exc)}

    out_path = Path(ns.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=2, sort_keys=True))
    return 0


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


if __name__ == "__main__":
    raise SystemExit(main())
