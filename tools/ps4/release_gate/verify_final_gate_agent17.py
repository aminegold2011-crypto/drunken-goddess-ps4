#!/usr/bin/env python3
"""Independent post-gate verification of the p85 final release-gate commit.

Agent-17 helper slice (p85): this tool does NOT implement the release gate.
It independently re-checks the *final* gated tree (``agent-2/p85`` @ f32138b4)
fail-closed:

* ``analysis/release_gate/final/evidence_manifest.json``: schema, file_count,
  every listed file exists with matching bytes + SHA-256, no path traversal /
  absolute paths, and no unlisted extra files in the bundle directory.
* ``components.json``: schema, canonical component ids, every referenced
  evidence file is anchored in the manifest with the same SHA-256, and the
  verdict component statuses agree with ``components.json``.
* ``final_verdict.json``: schema, truthful BLOCKED/exit 2 state (never
  RELEASE_READY / release_ready / host_checks_passed on this tree), 12/12
  console gates PENDING with 0 PASS / 0 FAIL, 14 components, 15 blockers.
* Optional ``--fresh-verdict``: verdict re-generated from a clean checkout of
  the same commit must equal the committed verdict except ``generated_utc``
  and ``tree`` (head/branch).
* ``docs/ps4/release_signoff.md``: 12 canonical gate rows present, all PENDING,
  zero PASS rows, sign-off record still placeholders (no fabricated 64-hex
  hashes).
* ``reports/tasks/p85.md`` cited artifact hashes match the real files.
* No-placeholder component FAIL is backed by the committed scan counts
  (44 blocker + 41 warning = 85 findings).
* Artifact blocker names the published p21 packaged ELF (796913c1...) and the
  PKG v2 join hash (9fa31ab5...) -> v2.1 repack required.

``--selftest`` clones the bundle into a temp tree and proves the verifier
fails closed on tampered bytes, extra files, missing files, a fabricated PASS
row, and a forged verdict (negative controls).  Exit codes: 0 all checks pass,
1 verification failure, 2 usage/internal error.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

SCHEMA_MANIFEST = "dgps4.p85.evidence-manifest.v1"
SCHEMA_COMPONENTS = "dgps4.p85.release-gate-components.v1"
SCHEMA_VERDICT = "dgps4.p85.release-gate-verdict.v1"
COMPONENT_IDS = [
    "host_build_tests",
    "release_artifacts",
    "parity_original",
    "no_placeholder",
    "device_evaluator_machinery",
    "signoff_truth",
    "release_pipeline",
    "p28_runtime",
    "p29_device_markers",
    "p30_release",
    "p31_hardware_attempt",
    "p34_performance",
    "docs_claims",
]
GATE_KEYS = [
    "boot",
    "gnm_firstlight",
    "ui_2d",
    "audio",
    "video",
    "pad",
    "saves",
    "telemetry_fatal",
    "console_commands",
    "cleanup",
    "evidence_manifest",
    "workflow_evaluation",
]
HEX64 = re.compile(r"^[0-9a-f]{64}$")
PKG_ELF_SHA = "796913c1cd43c978765925d1bd8e4a6f176817a3401493d58fce56aed5aca92c"
PKG_JOIN_SHA = "9fa31ab52e22639e3ba320b28d2e3f486b3faf64b1975ae69367c6b661994866"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def check(checks, cid, ok, detail):
    checks.append({"id": cid, "pass": bool(ok), "detail": str(detail)})
    return bool(ok)


def verify_bundle(root: Path, fresh_verdict_path: Path | None = None):
    """Return list of {id, pass, detail} checks against *root*."""
    checks = []
    ev_dir = root / "analysis" / "release_gate" / "final"
    manifest_path = ev_dir / "evidence_manifest.json"
    components_path = ev_dir / "components.json"
    verdict_path = root / "analysis" / "release_gate" / "final_verdict.json"
    signoff_path = root / "docs" / "ps4" / "release_signoff.md"
    report_path = root / "reports" / "tasks" / "p85.md"
    gate_path = root / "tools" / "ps4" / "release_gate" / "release_gate.py"

    # ---- 1. evidence manifest -------------------------------------------
    man = load_json(manifest_path)
    check(checks, "manifest_schema", man.get("schema") == SCHEMA_MANIFEST,
          f"schema={man.get('schema')}")
    files = man.get("files")
    ok_list = isinstance(files, list) and len(files) > 0
    check(checks, "manifest_file_list", ok_list, f"entries={len(files) if ok_list else 'n/a'}")
    check(checks, "manifest_file_count", ok_list and man.get("file_count") == len(files),
          f"file_count={man.get('file_count')} len={len(files) if ok_list else 'n/a'}")

    listed = {}
    bad_paths, bad_stat, bad_hash = [], [], []
    for entry in files or []:
        rel = str(entry.get("path", ""))
        # path hygiene: relative, no traversal, no drive/absolute
        p = Path(rel)
        if (not rel) or p.is_absolute() or ".." in p.parts or ":" in rel or "\\" in rel:
            bad_paths.append(rel)
            continue
        listed[rel] = entry
        fp = ev_dir / rel
        if not fp.is_file():
            bad_stat.append(f"{rel}:missing")
            continue
        size = fp.stat().st_size
        if entry.get("bytes") != size:
            bad_stat.append(f"{rel}:bytes {entry.get('bytes')}!={size}")
        if sha256_file(fp) != entry.get("sha256"):
            bad_hash.append(f"{rel}:sha")
    check(checks, "manifest_paths_safe", not bad_paths, f"bad_paths={bad_paths}")
    check(checks, "manifest_all_files_present_bytes", not bad_stat, f"issues={bad_stat}")
    check(checks, "manifest_all_hashes_match", not bad_hash, f"issues={bad_hash}")

    actual = sorted(p.name for p in ev_dir.iterdir() if p.is_file() and p.name != "evidence_manifest.json")
    unlisted = sorted(set(actual) - set(listed))
    missing_from_disk = sorted(set(listed) - set(actual))
    check(checks, "manifest_no_unlisted_files", not unlisted and not missing_from_disk,
          f"unlisted={unlisted} unlisted_on_disk_missing={missing_from_disk}")

    # ---- 2. components ---------------------------------------------------
    comp = load_json(components_path)
    check(checks, "components_schema", comp.get("schema") == SCHEMA_COMPONENTS,
          f"schema={comp.get('schema')}")
    comps = comp.get("components", [])
    ids = [c.get("id") for c in comps]
    check(checks, "components_ids_canonical", ids == COMPONENT_IDS, f"ids={ids}")
    comp_status = {c.get("id"): c.get("status") for c in comps}

    unanchored, sha_mismatch = [], []
    for c in comps:
        for ev in c.get("evidence", []) or []:
            rel = ev.get("path")
            if rel not in listed:
                unanchored.append(f"{c.get('id')}:{rel}")
                continue
            if ev.get("sha256") and ev.get("sha256") != listed[rel].get("sha256"):
                sha_mismatch.append(f"{c.get('id')}:{rel}")
    check(checks, "components_evidence_anchored", not unanchored, f"unanchored={unanchored}")
    check(checks, "components_evidence_sha_match_manifest", not sha_mismatch,
          f"mismatch={sha_mismatch}")
    bad_status = [c.get("id") for c in comps if c.get("status") not in ("PASS", "BLOCKED", "FAIL", "SKIP")]
    check(checks, "components_status_values", not bad_status, f"bad={bad_status}")

    # ---- 3. committed verdict -------------------------------------------
    ver = load_json(verdict_path)
    check(checks, "verdict_schema", ver.get("schema") == SCHEMA_VERDICT, f"schema={ver.get('schema')}")
    v = ver.get("verdict", {})
    truth_ok = (
        v.get("status") == "BLOCKED"
        and v.get("exit_code") == 2
        and v.get("release_ready") is False
        and v.get("host_checks_passed") is False
    )
    check(checks, "verdict_blocked_truthful", truth_ok,
          f"status={v.get('status')} exit={v.get('exit_code')} "
          f"release_ready={v.get('release_ready')} host_checks_passed={v.get('host_checks_passed')}")
    tree = ver.get("tree", {})
    check(checks, "verdict_tree_clean", tree.get("dirty") is False and bool(tree.get("head")),
          f"head={str(tree.get('head'))[:12]} dirty={tree.get('dirty')}")

    vcomps = {c.get("id"): c.get("status") for c in ver.get("components", [])}
    expected_vcomps = dict(comp_status)
    expected_vcomps["evidence_integrity"] = "PASS"
    mism = {k: (vcomps.get(k), expected_vcomps.get(k)) for k in set(expected_vcomps) | set(vcomps)
            if vcomps.get(k) != expected_vcomps.get(k)}
    check(checks, "verdict_components_match_components_json", not mism and len(vcomps) == 14,
          f"n={len(vcomps)} mismatches={mism}")
    check(checks, "verdict_evidence_integrity_pass", vcomps.get("evidence_integrity") == "PASS",
          f"evidence_integrity={vcomps.get('evidence_integrity')}")
    check(checks, "verdict_no_placeholder_fail", vcomps.get("no_placeholder") == "FAIL"
          and comp_status.get("no_placeholder") == "FAIL",
          f"verdict={vcomps.get('no_placeholder')} components={comp_status.get('no_placeholder')}")

    blockers = v.get("blockers", [])
    check(checks, "verdict_blocker_count", len(blockers) == 15, f"blockers={len(blockers)}")
    joined = "\n".join(blockers)
    verdict_text = json.dumps(ver)
    check(checks, "verdict_pkg_v21_repack_blocker",
          PKG_ELF_SHA in joined and PKG_JOIN_SHA in verdict_text,
          "blockers name packaged ELF 796913c1; verdict bundle names PKG v2 join 9fa31ab5")
    blocked_comps = sorted(k for k, s in vcomps.items() if s in ("BLOCKED", "FAIL"))
    check(checks, "verdict_blocked_components",
          blocked_comps == ["docs_claims", "no_placeholder", "p28_runtime",
                            "p30_release", "parity_original", "release_artifacts"],
          f"blocked={blocked_comps}")

    cg = ver.get("console_gates", {})
    rows = cg.get("rows", [])
    cg_ok = (
        cg.get("status") == "PENDING"
        and cg.get("gates_pass") == 0
        and cg.get("gates_pending") == 12
        and cg.get("gates_fail") == 0
        and len(rows) == 12
        and all(r.get("status") == "PENDING" for r in rows)
        and [r.get("key") for r in rows] == GATE_KEYS
        and cg.get("record_complete") is False
    )
    check(checks, "console_gates_12_pending", cg_ok,
          f"status={cg.get('status')} pass={cg.get('gates_pass')} "
          f"pending={cg.get('gates_pending')} fail={cg.get('gates_fail')} rows={len(rows)} "
          f"record_complete={cg.get('record_complete')}")
    pending = v.get("console_pending", [])
    check(checks, "console_pending_keys_12", pending == GATE_KEYS, f"n={len(pending)}")

    # ---- 4. fresh verdict reproduction ----------------------------------
    if fresh_verdict_path is not None:
        fresh = load_json(fresh_verdict_path)
        strip = lambda d: {k: val for k, val in d.items() if k not in ("generated_utc", "tree")}
        same = strip(fresh) == strip(ver)
        fv = fresh.get("verdict", {})
        ft = fresh.get("tree", {})
        ok = same and ft.get("dirty") is False and fv.get("status") == "BLOCKED" and fv.get("exit_code") == 2
        check(checks, "fresh_verdict_reproduces_committed", ok,
              f"equal_except_generated_tree={same} fresh_head={str(ft.get('head'))[:12]} "
              f"fresh_dirty={ft.get('dirty')} fresh_status={fv.get('status')}")
    else:
        check(checks, "fresh_verdict_reproduces_committed", False,
              "no --fresh-verdict supplied")

    # ---- 5. release_signoff doc ----------------------------------------
    doc = signoff_path.read_text(encoding="utf-8")
    table_rows = re.findall(r"^\|\s*(\d+)\s*\|([^|]+)\|([^|]+)\|", doc, flags=re.M)
    rows_1_12 = [(int(n), g.strip(), s.strip()) for n, g, s in table_rows if 1 <= int(n) <= 12]
    doc_ok = (
        len(rows_1_12) == 12
        and [n for n, _, _ in rows_1_12] == list(range(1, 13))
        and all(s == "PENDING" for _, _, s in rows_1_12)
    )
    check(checks, "signoff_doc_12_pending", doc_ok,
          f"rows={len(rows_1_12)} statuses={sorted(set(s for _, _, s in rows_1_12))}")
    record_block = doc.split("Hardware release sign-off record", 1)[-1].split("## Change log", 1)[0]
    record_lines = [ln for ln in record_block.splitlines() if ln.startswith("|") and "---" not in ln]
    record_placeholder_rows = sum(1 for ln in record_lines[1:] if "<" in ln and ">" in ln)
    record_hex = re.findall(r"[0-9a-fA-F]{64}", record_block)
    check(checks, "signoff_record_still_placeholders",
          len(record_lines) >= 10 and record_placeholder_rows >= 9 and not record_hex,
          f"fields={len(record_lines) - 1} placeholder_rows={record_placeholder_rows} "
          f"hex64={len(record_hex)}")

    # ---- 6. report hash claims -----------------------------------------
    report = report_path.read_text(encoding="utf-8")
    actual_ver = sha256_file(verdict_path)
    actual_comp = sha256_file(components_path)
    actual_man = sha256_file(manifest_path)
    actual_sign = sha256_file(signoff_path)
    actual_gate_file = sha256_file(gate_path)
    claims = {
        "final_verdict": actual_ver in report,
        "components": actual_comp in report,
        "evidence_manifest": actual_man in report,
        "release_signoff": actual_sign in report,
        "release_gate_file_sha": actual_gate_file in report,
    }
    bad_claims = [k for k, ok in claims.items() if not ok]
    check(checks, "report_hash_claims_match_files", not bad_claims,
          f"verdict={actual_ver[:12]} components={actual_comp[:12]} manifest={actual_man[:12]} "
          f"signoff={actual_sign[:12]} gate_file={actual_gate_file[:12]} bad={bad_claims}")

    # ---- 7. no-placeholder evidence counts -----------------------------
    nph_path = ev_dir / "wave5_no_placeholders.json"
    nph_ok = False
    nph_detail = "wave5_no_placeholders.json missing"
    if nph_path.is_file():
        nph = load_json(nph_path)
        text = json.dumps(nph)
        b = nph.get("blockers")
        w = nph.get("warnings")
        b = len(b) if isinstance(b, list) else b
        w = len(w) if isinstance(w, list) else w
        nph_ok = (b == 44 and w == 41) or ("44" in text and "41" in text and "85" in text)
        nph_detail = f"blockers={b} warnings={w} keys={sorted(nph.keys())[:12]}"
    check(checks, "no_placeholder_evidence_counts", nph_ok, nph_detail)
    check(checks, "verdict_blocker_mentions_85_findings",
          any("44 blocker + 41 warning" in b or "85 total" in b for b in blockers),
          "blocker text cites 44+41=85")

    return checks


def copy_fixture_tree(src_root: Path, dst_root: Path):
    """Copy only the files the verifier reads (fast selftest fixture)."""
    for rel in [
        "analysis/release_gate/final",
        "analysis/release_gate/final_verdict.json",
        "docs/ps4/release_signoff.md",
        "reports/tasks/p85.md",
        "tools/ps4/release_gate/release_gate.py",
    ]:
        s = src_root / rel
        d = dst_root / rel
        if s.is_dir():
            shutil.copytree(s, d)
        else:
            d.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(s, d)


def selftest(root: Path, fresh: Path):
    results = []

    def run_case(name, mutate, expect_pass):
        with tempfile.TemporaryDirectory(prefix="a17_p85_fixture_") as td:
            fx = Path(td) / "root"
            copy_fixture_tree(root, fx)
            mutate(fx)
            chks = verify_bundle(fx, fresh)
            failed = [c["id"] for c in chks if not c["pass"]]
            ok = (len(failed) == 0) if expect_pass else (len(failed) > 0)
            results.append({"case": name, "expected": "PASS" if expect_pass else "FAIL",
                            "ok": ok, "failed_checks": failed})

    run_case("pristine_copy_passes", lambda fx: None, True)

    def tamper_file(fx):
        p = fx / "analysis/release_gate/final/wave5_no_placeholders.json"
        p.write_bytes(p.read_bytes() + b"\n")
    run_case("tampered_evidence_bytes", tamper_file, False)

    def extra_file(fx):
        (fx / "analysis/release_gate/final/ghost.json").write_text("{}", encoding="utf-8")
    run_case("extra_unlisted_file", extra_file, False)

    def missing_file(fx):
        (fx / "analysis/release_gate/final/truth_gate.json").unlink()
    run_case("missing_manifest_file", missing_file, False)

    def traverse_manifest(fx):
        mp = fx / "analysis/release_gate/final/evidence_manifest.json"
        m = json.loads(mp.read_text(encoding="utf-8"))
        m["files"][0]["path"] = "../outside.json"
        mp.write_text(json.dumps(m), encoding="utf-8")
    run_case("manifest_path_traversal", traverse_manifest, False)

    def fabricate_pass_row(fx):
        p = fx / "docs/ps4/release_signoff.md"
        t = p.read_text(encoding="utf-8")
        t = t.replace("| 1 | Boot / startup milestones (`boot`) | PENDING |",
                      "| 1 | Boot / startup milestones (`boot`) | PASS |", 1)
        p.write_text(t, encoding="utf-8")
    run_case("fabricated_pass_row_in_signoff", fabricate_pass_row, False)

    def forge_ready(fx):
        p = fx / "analysis/release_gate/final_verdict.json"
        v = json.loads(p.read_text(encoding="utf-8"))
        v["verdict"]["status"] = "RELEASE_READY"
        v["verdict"]["exit_code"] = 0
        v["verdict"]["release_ready"] = True
        p.write_text(json.dumps(v), encoding="utf-8")
    run_case("forged_release_ready_verdict", forge_ready, False)

    def tamper_component_status(fx):
        p = fx / "analysis/release_gate/final/components.json"
        c = json.loads(p.read_text(encoding="utf-8"))
        for item in c["components"]:
            if item["id"] == "p28_runtime":
                item["status"] = "PASS"
        p.write_text(json.dumps(c), encoding="utf-8")
    run_case("forged_component_status", tamper_component_status, False)

    return results


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=None, help="gated tree root (contains analysis/release_gate/final)")
    ap.add_argument("--fresh-verdict", default=None, help="verdict JSON re-generated on a clean checkout")
    ap.add_argument("--out", default=None, help="write JSON evidence report")
    ap.add_argument("--selftest", action="store_true", help="run negative-control fixtures")
    args = ap.parse_args(argv)

    root = Path(args.root).resolve() if args.root else Path(__file__).resolve().parents[3]
    fresh = Path(args.fresh_verdict).resolve() if args.fresh_verdict else None

    if args.selftest:
        if fresh is None:
            print("selftest requires --fresh-verdict", file=sys.stderr)
            return 2
        res = selftest(root, fresh)
        ok = all(r["ok"] for r in res)
        for r in res:
            print(f"{'PASS' if r['ok'] else 'FAIL'} {r['case']} expected={r['expected']} failed_checks={r['failed_checks']}")
        print(f"SELFTEST {sum(1 for r in res if r['ok'])}/{len(res)} negative controls behaved as expected")
        return 0 if ok else 1

    checks = verify_bundle(root, fresh)
    passed = sum(1 for c in checks if c["pass"])
    total = len(checks)
    for c in checks:
        print(f"[{'PASS' if c['pass'] else 'FAIL'}] {c['id']}: {c['detail']}")
    print(f"SUMMARY {passed}/{total} checks passed")
    payload = {
        "schema": "dgps4.p85.final-gate-independent-verification.v1",
        "agent": "agent-17",
        "tool": "tools/ps4/release_gate/verify_final_gate_agent17.py",
        "root": str(root),
        "fresh_verdict": str(fresh) if fresh else None,
        "checks": checks,
        "passed": passed,
        "total": total,
        "all_pass": passed == total,
    }
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(payload, indent=2, sort_keys=False) + "\n", encoding="utf-8")
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
