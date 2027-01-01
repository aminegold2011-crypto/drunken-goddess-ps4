#!/usr/bin/env python3
"""Agent-12 p95 helper: fail-closed acceptance/signoff truth auditor.

This tool does not re-run the heavy release gates.  It consumes their real
outputs (live release_gate.py / release_truth_gate.py / strict placeholder /
p30 reference verifier JSONs) plus the committed evidence bundle under
``analysis/release_gate/final/``, and checks two separate things:

* truthfulness -- are the consumed outputs and the committed owner report /
  sign-off docs internally consistent with the evidence actually on the tree?
  Any mismatch is a ``finding`` and makes the audit INCONSISTENT (exit 3).
* acceptance preconditions for RELEASE_READY -- exit 0 gate verdict, 12/12
  console gates PASS, p93 final integration, canonical artifact evidence,
  canonical default manifest, tag provenance, crash-closure console row.
  Unmet items are ``blockers`` and make acceptance BLOCKED / PENDING_CONSOLE
  (exit 2).

Exit codes: 0 = truthful and RELEASE_READY; 2 = truthful but not release
ready; 3 = truthfulness findings; 4 = tool/input error.

Schema: dgps4.p95.agent12.signoff-audit.v1
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

TOOL = "tools/ps4/p95/agent12/verify_p95_signoff_evidence.py"
SCHEMA = "dgps4.p95.agent12.signoff-audit.v1"
GATE_SCHEMA = "dgps4.p85.release-gate-verdict.v1"
REFRESH_SCHEMA = "dgps4.p95.evidence-refresh-run.v1"

CANON_PKG_SHA = "c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755"
CANON_ELF_SHA = "a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7"
CANON_EBOOT_SHA = "38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70"
CANON_MANIFEST_SHA = "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f"
CANON_MANIFEST_BYTES = 292017
STALE_MANIFEST_SHA = "1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab"
WITHDRAWN_SPLIT_PKG_PREFIX = "50899a05"


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def load_json(path: Path):
    raw = path.read_bytes()
    return json.loads(raw.decode("utf-8-sig"))


def git(root: Path, *args: str):
    proc = subprocess.run(
        ["git", "-C", str(root), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return proc.returncode, proc.stdout.strip(), proc.stderr.strip()


def strip_blocker_prefix(text: str) -> str:
    return re.sub(r"^\[[a-z0-9_]+\]\s*", "", str(text))


class Audit:
    def __init__(self, root: Path, label: str):
        self.root = root
        self.label = label
        self.checks: list[dict] = []
        self.findings: list[dict] = []
        self.advisories: list[dict] = []
        self.blockers: list[dict] = []

    def add(self, group: str, cid: str, title: str, ok: bool, detail: str) -> bool:
        entry = {"id": cid, "group": group, "title": title, "ok": bool(ok), "detail": detail}
        self.checks.append(entry)
        if not ok:
            bucket = {"truth": self.findings, "advisory": self.advisories, "acceptance": self.blockers}[group]
            bucket.append({"id": cid, "title": title, "detail": detail})
        return bool(ok)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo-root", required=True)
    ap.add_argument("--label", required=True)
    ap.add_argument("--gate-json", required=True)
    ap.add_argument("--truth-json", required=True)
    ap.add_argument("--placeholders-json", required=True)
    ap.add_argument("--p30ref-json", required=True)
    ap.add_argument("--crash-ledger", required=True)
    ap.add_argument("--p93-ref", default="origin/agent-51/p93")
    ap.add_argument("--p93-final", default="d8d0a25f")
    ap.add_argument("--tag-ref", default="ps4-fake-pkg-v2.1")
    ap.add_argument("--declared-source", default="5ad3c14a")
    ap.add_argument("--out-json", required=True)
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args(argv)

    try:
        root = Path(args.repo_root).resolve()
        gate = load_json(Path(args.gate_json))
        live_truth = load_json(Path(args.truth_json))
        live_ph = load_json(Path(args.placeholders_json))
        live_p30 = load_json(Path(args.p30ref_json))
        crash = load_json(Path(args.crash_ledger))
    except Exception as exc:  # noqa: BLE001
        print(f"[audit] INPUT ERROR: {exc}", file=sys.stderr)
        return 4

    audit = Audit(root, args.label)
    rc, head, _ = git(root, "rev-parse", "HEAD")
    if rc != 0:
        print("[audit] INPUT ERROR: not a git work tree", file=sys.stderr)
        return 4
    head = head.strip()
    _, branch, _ = git(root, "rev-parse", "--abbrev-ref", "HEAD")

    fin = root / "analysis" / "release_gate" / "final"
    gv = gate.get("verdict") or {}
    console = gate.get("console_gates") or {}
    gcomp = gate.get("components") or []
    g_blockers = [strip_blocker_prefix(b) for b in (gv.get("blockers") or [])]
    g_status = {c.get("id"): c.get("status") for c in gcomp}
    gates_pass = int(console.get("gates_pass") or 0)
    gates_pending = int(console.get("gates_pending") or 0)
    gates_fail = int(console.get("gates_fail") or 0)

    # ------------------------------------------------------------------ truth
    consistent = True
    cond = (
        gate.get("schema") == GATE_SCHEMA
        and gv.get("release_ready") is (gv.get("exit_code") == 0 and gv.get("status") == "RELEASE_READY")
    )
    if gates_pending or gates_fail:
        cond = cond and gv.get("release_ready") is False and gv.get("status") != "RELEASE_READY" and gv.get("exit_code") != 0
    audit.add(
        "truth", "T01", "live gate verdict is schema-valid and fail-closed",
        cond,
        f"schema={gate.get('schema')} status={gv.get('status')} exit_code={gv.get('exit_code')} "
        f"release_ready={gv.get('release_ready')} host_checks_passed={gv.get('host_checks_passed')} "
        f"console pass={gates_pass} pending={gates_pending} fail={gates_fail}",
    )
    rows = console.get("rows") or []
    t02 = (gates_pass + gates_pending + gates_fail == 12) and not (console.get("truth_errors") or [])
    if rows:
        t02 = t02 and len(rows) == 12
    audit.add(
        "truth", "T02", "console gate counts are complete (12) with zero truth errors", t02,
        f"pass={gates_pass} pending={gates_pending} fail={gates_fail} rows={len(rows)} "
        f"truth_errors={len(console.get('truth_errors') or [])}",
    )

    # Committed bundle manifest.
    manifest_ok = False
    manifest_detail = "missing evidence_manifest.json"
    manifest_files_count = None
    comp = {}
    try:
        manifest = load_json(fin / "evidence_manifest.json")
        entries = manifest.get("files") or []
        manifest_files_count = len(entries)
        bad = []
        for entry in entries:
            rel = entry.get("path", "")
            fp = fin / rel
            if not fp.is_file():
                bad.append({"path": rel, "error": "missing"})
                continue
            actual = sha256_file(fp)
            if actual != entry.get("sha256"):
                bad.append({"path": rel, "expected": entry.get("sha256"), "actual": actual})
        manifest_ok = (len(entries) == manifest.get("file_count")) and not bad
        manifest_detail = (
            f"files={len(entries)} file_count={manifest.get('file_count')} verified={len(entries) - len(bad)} "
            f"mismatch={len(bad)} generated_at={manifest.get('generated_at')}"
        )
        if bad:
            manifest_detail += f" bad_sample={bad[:3]}"
    except Exception as exc:  # noqa: BLE001
        manifest_detail = f"error: {exc}"
    audit.add("truth", "T03", "committed final/ evidence_manifest anchors every bundle file", manifest_ok, manifest_detail)

    # Committed components.json vs live gate.
    t04 = False
    t04_detail = "missing components.json"
    candidate_head = ""
    bundle_generated = ""
    try:
        comp = load_json(fin / "components.json")
        candidate_head = str((comp.get("candidate_tree") or {}).get("head") or "")
        bundle_generated = str(comp.get("generated_utc") or "")
        cblock = [strip_blocker_prefix(b) for c in comp.get("components", []) for b in (c.get("blockers") or [])]
        c_status = {c.get("id"): c.get("status") for c in comp.get("components", [])}
        head_exists = bool(re.fullmatch(r"[0-9a-f]{40}", candidate_head)) and git(root, "cat-file", "-e", candidate_head + "^{commit}")[0] == 0
        anc = head_exists and git(root, "merge-base", "--is-ancestor", candidate_head, head)[0] == 0
        gate_wo_integrity = {k: v for k, v in g_status.items() if k != "evidence_integrity"}
        t04 = head_exists and anc and sorted(cblock) == sorted(g_blockers) and c_status == gate_wo_integrity
        t04_detail = (
            f"generated_utc={bundle_generated} candidate_head={candidate_head[:12]} tree_head={head[:12]} "
            f"candidate_is_ancestor={anc} components={len(c_status)} blockers={len(cblock)} "
            f"gate_blockers={len(g_blockers)} blockers_multiset_equal={sorted(cblock) == sorted(g_blockers)} "
            f"component_status_equal={c_status == gate_wo_integrity}"
        )
    except Exception as exc:  # noqa: BLE001
        t04_detail = f"error: {exc}"
    audit.add("truth", "T04", "committed components.json matches the live gate rerun", t04, t04_detail)

    # Bundle truth gate / placeholders / p30 reference vs live reruns.
    try:
        bt = load_json(fin / "truth_gate.json")
        bv = bt.get("verdict") or {}
        lv = live_truth.get("verdict") or {}
        fields = ("status", "exit_code", "truth_error_count", "doc_counts", "pending_rows", "verified_passes")
        equal = all(bv.get(f) == lv.get(f) for f in fields)
        fail_closed = True
        if gates_pass == 0:
            fail_closed = lv.get("release_signed_off") is False and lv.get("verified_passes") == 0
        detail = f"bundle={{{', '.join(f'{f}={bv.get(f)}' for f in fields)}}} live={{status={lv.get('status')} exit_code={lv.get('exit_code')} truth_error_count={lv.get('truth_error_count')} pending_rows={lv.get('pending_rows')} verified_passes={lv.get('verified_passes')}}}"
        audit.add("truth", "T05", "bundle truth_gate.json matches live truth gate rerun and stays unsigned", equal and fail_closed, detail)
    except Exception as exc:  # noqa: BLE001
        audit.add("truth", "T05", "bundle truth_gate.json matches live truth gate rerun and stays unsigned", False, f"error: {exc}")

    try:
        bph = (load_json(fin / "wave5_no_placeholders.json").get("summary") or {})
        lph = (live_ph.get("summary") or {})
        fields = ("strict", "status", "findings", "blockers", "warnings", "rules_triggered", "files_scanned")
        equal = all(bph.get(f) == lph.get(f) for f in fields)
        audit.add(
            "truth", "T06", "bundle strict placeholder result matches live rerun", equal,
            f"bundle={{{', '.join(f'{f}={bph.get(f)}' for f in fields)}}} live={{{', '.join(f'{f}={lph.get(f)}' for f in fields)}}}",
        )
    except Exception as exc:  # noqa: BLE001
        audit.add("truth", "T06", "bundle strict placeholder result matches live rerun", False, f"error: {exc}")

    try:
        bp = load_json(fin / "p30_reference_verify.json")
        equal = bp.get("ok") == live_p30.get("ok") and bp.get("mode") == live_p30.get("mode") and bp.get("counts") == live_p30.get("counts")
        audit.add(
            "truth", "T07", "bundle p30 reference verification matches live rerun", equal,
            f"bundle ok={bp.get('ok')} mode={bp.get('mode')} counts={bp.get('counts')} | live ok={live_p30.get('ok')} mode={live_p30.get('mode')} counts={live_p30.get('counts')}",
        )
    except Exception as exc:  # noqa: BLE001
        audit.add("truth", "T07", "bundle p30 reference verification matches live rerun", False, f"error: {exc}")

    # Refresh run self-description.
    refresh = {}
    try:
        refresh = load_json(fin / "refresh_run_agent4.json")
        steps = refresh.get("steps") or []
        smap = {s.get("step"): s for s in steps}
        t08 = (
            refresh.get("schema") == REFRESH_SCHEMA
            and (refresh.get("tree") or {}).get("head") == candidate_head
            and len(steps) == 29
            and (smap.get("host_build") or {}).get("rc") == 0
        )
        hb = {}
        try:
            hb = load_json(fin / "host_build_ctest.json")
        except Exception:  # noqa: BLE001
            pass
        ctest = hb.get("ctest") or {}
        detail = (
            f"schema={refresh.get('schema')} steps={len(steps)} tree_head={str((refresh.get('tree') or {}).get('head'))[:12]} "
            f"host_build_rc={(smap.get('host_build') or {}).get('rc')} ctest={ctest.get('passed')}/{ctest.get('total')} "
            f"bundle_tree_label={refresh.get('tree', {}).get('tree_label')}"
        )
        audit.add("truth", "T08", "refresh_run_agent4.json records a clean 29-step refresh with host build rc=0", t08, detail)
    except Exception as exc:  # noqa: BLE001
        audit.add("truth", "T08", "refresh_run_agent4.json records a clean 29-step refresh with host build rc=0", False, f"error: {exc}")

    # Owner p95 report.
    p95_path = root / "reports" / "tasks" / "p95.md"
    p95_text = p95_path.read_text(encoding="utf-8-sig") if p95_path.is_file() else ""
    headings = re.findall(r"^##\s+(.+)$", p95_text, re.M)
    required = ["Summary", "Findings", "Changes", "Verification", "Handoff"]
    has_req = all(any(h.strip().startswith(r) for h in headings) for r in required)
    unchecked = bool(re.search(r"^\s*-\s*\[ \]", p95_text, re.M))
    t09 = p95_path.is_file() and len(p95_text.encode("utf-8")) >= 900 and has_req and not unchecked
    audit.add(
        "truth", "T09", "owner reports/tasks/p95.md exists with required final sections and no unchecked boxes", t09,
        f"exists={p95_path.is_file()} bytes={len(p95_text.encode('utf-8'))} headings={headings} unchecked_boxes={unchecked}",
    )

    # Top-level final_verdict.json staleness.
    top = {}
    top_stale = True
    top_detail = ""
    try:
        top_bytes = (root / "analysis" / "release_gate" / "final_verdict.json").read_bytes()
        top = json.loads(top_bytes.decode("utf-8-sig"))
        tv = top.get("verdict") or {}
        tb = [strip_blocker_prefix(b) for b in (tv.get("blockers") or [])]
        top_gen = str(top.get("generated_utc") or "")
        reasons = []
        if bundle_generated and top_gen < bundle_generated:
            reasons.append(f"generated_utc {top_gen} < bundle {bundle_generated}")
        if sorted(tb) != sorted(g_blockers):
            reasons.append(f"blockers {len(tb)} != live gate {len(g_blockers)}")
        if top.get("schema") != gate.get("schema"):
            reasons.append(f"schema {top.get('schema')} != {gate.get('schema')}")
        top_stale = bool(reasons)
        top_detail = (
            f"sha256={sha256_bytes(top_bytes)} schema={top.get('schema')} generated_utc={top_gen} "
            f"tree_head={str((top.get('tree') or {}).get('head'))[:12]} tree_branch={(top.get('tree') or {}).get('branch')} "
            f"blockers={len(tb)} stale={top_stale} reasons={reasons}"
        )
    except Exception as exc:  # noqa: BLE001
        top_detail = f"error: {exc}"

    signoff_path = root / "docs" / "ps4" / "release_signoff.md"
    signoff_text = signoff_path.read_text(encoding="utf-8-sig") if signoff_path.is_file() else ""

    # T10: report claims refreshed final_verdict.json, and signoff calls it the p95 refreshed run.
    claim_refreshed_fv = bool(
        re.search(r"final_verdict\.json[\s\S]{0,160}?refreshed from the exact release gate run", p95_text)
        or "final_verdict.json`\n  refreshed from the exact release gate run" in p95_text
    )
    signoff_uses_stale_fv = ("final_verdict.json" in signoff_text and "p95 refreshed run" in signoff_text)
    t10_ok = not ((claim_refreshed_fv or signoff_uses_stale_fv) and top_stale)
    audit.add(
        "truth", "T10", "reports/tasks/p95.md and release_signoff.md refreshed-verdict claims match the committed final_verdict.json",
        t10_ok,
        f"report_claims_refreshed_final_verdict={claim_refreshed_fv} signoff_calls_it_p95_refreshed_run={signoff_uses_stale_fv} "
        f"top_level_final_verdict_stale={top_stale} ({top_detail})",
    )

    # T11: gate-results section promise.
    promise = bool(re.search(r"gate-results section below", p95_text)) or "appended\n  in the gate-results section below" in p95_text
    gate_results_heading = bool(re.search(r"^#{2,4}\s+.*gate[- ]results", p95_text, re.I | re.M))
    t11_ok = not promise or gate_results_heading
    audit.add(
        "truth", "T11", "gate-results section promised in p95.md is actually present", t11_ok,
        f"promise_text_present={promise} heading_present={gate_results_heading} headings={headings} "
        f"report_bytes={len(p95_text.encode('utf-8'))}",
    )

    # T12: crash ELF attribution.
    interim_elf = str((crash.get("interim") or {}).get("elf_sha256") or "")
    withdrawn_elf = str((crash.get("withdrawn_a50") or {}).get("elf_sha256") or "")
    ip = interim_elf[:8]
    wp = withdrawn_elf[:8]
    wrong_near_interim = bool(wp) and bool(re.search(r"interim[\s\S]{0,160}" + re.escape(wp), p95_text))
    interim_mentioned = bool(ip) and ip in p95_text
    t12_ok = (not wrong_near_interim) and (interim_mentioned or "crash" not in p95_text.lower())
    audit.add(
        "truth", "T12", "p95.md attributes the interim crash ELF to the real interim ELF, not the withdrawn a50 ELF", t12_ok,
        f"interim_elf={ip} interim_mentioned={interim_mentioned} withdrawn_a50_elf={wp} withdrawn_elf_near_interim_crash_text={wrong_near_interim}",
    )

    # T13: stale p93 publication "not confirmed" claim.
    p93_claim = "publication not confirmed" in p95_text
    rc_p93ref, p93ref_sha, _ = git(root, "rev-parse", "--verify", args.p93_ref + "^{commit}")
    p93_report_in_ref = False
    p93_report_bytes = 0
    if rc_p93ref == 0:
        rc_cat, out_cat, _ = git(root, "cat-file", "-s", f"{p93ref_sha}:reports/tasks/p93.md")
        if rc_cat == 0:
            p93_report_in_ref = True
            p93_report_bytes = int(out_cat)
    rc_tag, tag_sha, _ = git(root, "rev-parse", "--verify", f"refs/tags/{args.tag_ref}^{{commit}}")
    t13_ok = not (p93_claim and p93_report_in_ref)
    audit.add(
        "truth", "T13", "p95.md does not carry the stale 'p93 publication not confirmed' claim",
        t13_ok,
        f"claim_present={p93_claim} p93_ref={args.p93_ref} sha={p93ref_sha[:12]} "
        f"p93_report_in_ref={p93_report_in_ref} bytes={p93_report_bytes} tag_{args.tag_ref}={tag_sha[:12] if rc_tag == 0 else 'absent'}",
    )

    # T14: signoff links p95.md for a 15-blocker closure table / exact commands.
    signoff_claims_closure = bool(
        re.search(r"15-blocker closure table and exact commands", signoff_text)
        or ("closure table" in signoff_text and "reports/tasks/p95.md" in signoff_text)
    )
    has_closure_table = bool(re.search(r"^\|\s*B0?1\s*\|", p95_text, re.M)) or bool(re.search(r"closure table", p95_text, re.I))
    has_gate_exit = bool(re.search(r"exit[_ ]?code[^0-9\n]{0,10}2\b|exit 2\b|status[^\n]{0,20}BLOCKED", p95_text, re.I)) and gate_results_heading
    t14_ok = not signoff_claims_closure or (has_closure_table and has_gate_exit)
    audit.add(
        "truth", "T14", "release_signoff.md closure-table / exact-commands pointer resolves inside p95.md", t14_ok,
        f"signoff_claims_closure_table={signoff_claims_closure} has_closure_table={has_closure_table} "
        f"has_gate_results_heading={gate_results_heading} has_gate_exit_code={has_gate_exit}",
    )

    # --------------------------------------------------------------- advisory
    p95_owner = root / "analysis" / "release_gate" / "p95_owner"
    try:
        readme = (p95_owner / "README.md").read_text(encoding="utf-8-sig")
        listed = re.findall(r"^\|\s*`([A-Za-z0-9_.-]+)`\s*\|", readme, re.M)
        missing = [name for name in listed if not (p95_owner / name).is_file()]
        present = [name for name in listed if (p95_owner / name).is_file()]
        audit.add(
            "advisory", "V01", "p95_owner/README.md file table matches committed files", not missing,
            f"listed={listed} present={present} missing={missing}",
        )
    except Exception as exc:  # noqa: BLE001
        audit.add("advisory", "V01", "p95_owner/README.md file table matches committed files", False, f"error: {exc}")

    bs_path = p95_owner / "bootslice_positive.json"
    bs_ok = False
    bs_detail = "missing"
    if bs_path.is_file():
        raw = bs_path.read_bytes()
        try:
            json.loads(raw.decode("utf-8-sig"))
            bs_ok = True
            bs_detail = f"valid JSON bytes={len(raw)}"
        except Exception as exc:  # noqa: BLE001
            bs_detail = f"not JSON despite .json extension: bytes={len(raw)} first_line={raw.splitlines()[0][:80]!r} error={str(exc)[:80]}"
    audit.add("advisory", "V02", "p95_owner/bootslice_positive.json is valid JSON", bs_ok, bs_detail)

    post_dirty = refresh.get("post_run_git_status_porcelain_count") if refresh else None
    post_step = next((s for s in (refresh.get("steps") or []) if s.get("step") == "git_status_post"), {})
    try:
        bundle_truth_dirty = (load_json(fin / "truth_gate.json").get("tree") or {}).get("dirty")
    except Exception:  # noqa: BLE001
        bundle_truth_dirty = None
    audit.add(
        "advisory", "V03", "refresh run leaves the audited worktree clean", post_dirty in (0, None),
        f"post_run_git_status_porcelain_count={post_dirty} git_status_post={str(post_step.get('stdout_tail', ''))[:160]!r} "
        f"bundle_truth_gate_tree_dirty={bundle_truth_dirty}",
    )

    # ------------------------------------------------------------- acceptance
    audit.add(
        "acceptance", "A01", "live release gate is RELEASE_READY (exit 0)", 
        gv.get("exit_code") == 0 and gv.get("status") == "RELEASE_READY" and gv.get("release_ready") is True and gv.get("host_checks_passed") is True,
        f"status={gv.get('status')} exit_code={gv.get('exit_code')} release_ready={gv.get('release_ready')} host_checks_passed={gv.get('host_checks_passed')}",
    )
    audit.add(
        "acceptance", "A02", "12/12 physical PS4 console hardware gates PASS",
        gates_pass == 12 and gates_pending == 0 and gates_fail == 0,
        f"pass={gates_pass} pending={gates_pending} fail={gates_fail} record_complete={console.get('record_complete')}",
    )
    non_pass = {cid: st for cid, st in g_status.items() if st != "PASS"}
    audit.add(
        "acceptance", "A03", "all live release-gate components PASS",
        not non_pass,
        f"PASS={len(g_status) - len(non_pass)} non_pass={non_pass}",
    )

    # A04: p93 final integration.
    rc_final, final_sha, _ = git(root, "rev-parse", "--verify", args.p93_final + "^{commit}")
    final_anc = rc_final == 0 and git(root, "merge-base", "--is-ancestor", final_sha, head)[0] == 0
    p93_report = root / "reports" / "tasks" / "p93.md"
    p93_report_bytes = p93_report.stat().st_size if p93_report.is_file() else 0
    audit.add(
        "acceptance", "A04", "p93 final delivery is integrated in the audited tree",
        rc_final == 0 and final_anc and p93_report.is_file() and p93_report_bytes >= 900,
        f"p93_final={args.p93_final} resolved={final_sha[:12] if rc_final == 0 else 'absent'} is_ancestor={final_anc} "
        f"reports/tasks/p93.md={p93_report.is_file()} bytes={p93_report_bytes}",
    )

    # A05: canonical p93 evidence in tree.
    a05_reasons = []
    try:
        sums = (root / "reports/evidence/p93/release_metadata/SHA256SUMS.txt").read_text(encoding="utf-8-sig")
        rm = load_json(root / "reports/evidence/p93/release_metadata/release-manifest.json")
        bi = (root / "reports/evidence/p93/release_metadata/build-info.txt").read_text(encoding="utf-8-sig")
        vj = load_json(root / "reports/evidence/p93/verify_p30_release_v21_artifact.json")
        if CANON_PKG_SHA not in sums:
            a05_reasons.append("SHA256SUMS.txt lacks canonical package sha256")
        if WITHDRAWN_SPLIT_PKG_PREFIX in sums:
            a05_reasons.append("SHA256SUMS.txt references withdrawn 50899a05")
        if (rm.get("package") or {}).get("sha256") != CANON_PKG_SHA:
            a05_reasons.append(f"release-manifest package sha {str((rm.get('package') or {}).get('sha256'))[:12]} != c1d9a22a")
        if WITHDRAWN_SPLIT_PKG_PREFIX in json.dumps(rm):
            a05_reasons.append("release-manifest references withdrawn 50899a05")
        if CANON_PKG_SHA not in bi or CANON_ELF_SHA not in bi:
            a05_reasons.append("build-info.txt lacks canonical pkg/elf sha256")
        if WITHDRAWN_SPLIT_PKG_PREFIX in bi:
            a05_reasons.append("build-info.txt references withdrawn 50899a05")
        if vj.get("ok") is not True or vj.get("mode") != "release" or (vj.get("counts") or {}).get("failed") not in (0, None):
            a05_reasons.append(f"artifact verify ok={vj.get('ok')} mode={vj.get('mode')} counts={vj.get('counts')}")
        a05_detail = (
            f"canonical_pkg=c1d9a22a canonical_elf=a1b86d9f artifact_verify_ok={vj.get('ok')} "
            f"mode={vj.get('mode')} counts={vj.get('counts')} problems={a05_reasons}"
        )
    except Exception as exc:  # noqa: BLE001
        a05_reasons = [f"error: {exc}"]
        a05_detail = f"canonical p93 evidence missing/unreadable: {exc}"
    audit.add("acceptance", "A05", "canonical c1d9a22a p93 artifact evidence is committed in the tree", not a05_reasons, a05_detail)

    # A06: repo default prepared movie manifest.
    man_path = root / "analysis" / "video" / "prepared_movies_manifest.json"
    if man_path.is_file():
        man_sha = sha256_file(man_path)
        man_bytes = man_path.stat().st_size
        a06_ok = man_sha == CANON_MANIFEST_SHA and man_bytes == CANON_MANIFEST_BYTES
        a06_detail = (
            f"sha256={man_sha} bytes={man_bytes} uniform720={man_sha == CANON_MANIFEST_SHA} "
            f"stale_action_policy={man_sha == STALE_MANIFEST_SHA}"
        )
    else:
        a06_ok = False
        a06_detail = "analysis/video/prepared_movies_manifest.json missing"
    audit.add("acceptance", "A06", "repo default prepared_movies_manifest.json is the canonical uniform720 manifest 370f53cf", a06_ok, a06_detail)

    # A07: release artifact gate components PASS.
    ra = g_status.get("release_artifacts")
    p30 = g_status.get("p30_release")
    audit.add(
        "acceptance", "A07", "release_artifacts and p30_release gate components PASS",
        ra == "PASS" and p30 == "PASS",
        f"release_artifacts={ra} p30_release={p30}",
    )

    # A08: top-level final_verdict.json refreshed and matching.
    audit.add(
        "acceptance", "A08", "analysis/release_gate/final_verdict.json is refreshed and matches the live gate verdict",
        not top_stale,
        top_detail,
    )

    # A09: published tag provenance.
    rc_src, src_sha, _ = git(root, "rev-parse", "--verify", args.declared_source + "^{commit}")
    if rc_tag == 0 and rc_src == 0:
        anc_src_tag = git(root, "merge-base", "--is-ancestor", src_sha, tag_sha)[0] == 0
        mb = git(root, "merge-base", src_sha, tag_sha)[1]
        tag_files = len(git(root, "ls-tree", "-r", "--name-only", tag_sha)[1].splitlines())
        src_files = len(git(root, "ls-tree", "-r", "--name-only", src_sha)[1].splitlines())
        gate_in_tag = git(root, "cat-file", "-e", f"{tag_sha}:tools/ps4/release_gate/release_gate.py")[0] == 0
        a09_ok = anc_src_tag and gate_in_tag
        a09_detail = (
            f"tag={args.tag_ref}@{tag_sha[:12]} declared_source={args.declared_source}@{src_sha[:12]} "
            f"source_is_ancestor_of_tag={anc_src_tag} merge_base={mb[:12]} tag_files={tag_files} source_files={src_files} "
            f"release_gate_py_in_tag={gate_in_tag}"
        )
    else:
        a09_ok = False
        a09_detail = f"tag={args.tag_ref} resolved={rc_tag == 0} declared_source={args.declared_source} resolved={rc_src == 0}"
    audit.add("acceptance", "A09", "published tag is a descendant of the declared build source and can rebuild the artifact", a09_ok, a09_detail)

    # A10: crash closure console verification.
    final_status = str(crash.get("final_status") or "")
    audit.add(
        "acceptance", "A10", "user-reported PS4 crash fix is verified on physical PS4 console hardware",
        final_status == "PS4_CONSOLE_VERIFIED",
        f"crash_closure final_status={final_status} interim_pkg={str((crash.get('interim') or {}).get('package_sha256'))[:12]} "
        f"canonical_pkg={str((crash.get('canonical') or {}).get('package_sha256'))[:12]}",
    )

    truth_ok = not audit.findings
    if not audit.blockers:
        acceptance = "RELEASE_READY"
    else:
        non_console = [b for b in audit.blockers if b["id"] not in ("A02", "A10")]
        acceptance = "PENDING_CONSOLE" if not non_console else "BLOCKED"
    truthfulness = "CONSISTENT" if truth_ok else "INCONSISTENT"
    if not truth_ok:
        overall = "INCONSISTENT_BLOCKED" if acceptance == "BLOCKED" else "INCONSISTENT"
    else:
        overall = acceptance

    result = {
        "schema": SCHEMA,
        "tool": TOOL,
        "generated_utc": utc_now(),
        "label": args.label,
        "tree": {"root": str(root), "head": head, "branch": branch},
        "inputs": {
            "gate_json_sha256": sha256_file(Path(args.gate_json)),
            "truth_json_sha256": sha256_file(Path(args.truth_json)),
            "placeholders_json_sha256": sha256_file(Path(args.placeholders_json)),
            "p30ref_json_sha256": sha256_file(Path(args.p30ref_json)),
            "crash_ledger_sha256": sha256_file(Path(args.crash_ledger)),
            "p93_ref": args.p93_ref,
            "p93_ref_sha": p93ref_sha if rc_p93ref == 0 else "",
            "p93_final": args.p93_final,
            "tag_ref": args.tag_ref,
            "tag_sha": tag_sha if rc_tag == 0 else "",
            "declared_source": args.declared_source,
        },
        "gate": {
            "schema": gate.get("schema"),
            "generated_utc": gate.get("generated_utc"),
            "status": gv.get("status"),
            "exit_code": gv.get("exit_code"),
            "release_ready": gv.get("release_ready"),
            "host_checks_passed": gv.get("host_checks_passed"),
            "blocker_count": len(gv.get("blockers") or []),
            "components": g_status,
            "console": {
                "status": console.get("status"),
                "gates_pass": gates_pass,
                "gates_pending": gates_pending,
                "gates_fail": gates_fail,
                "truth_errors": len(console.get("truth_errors") or []),
                "record_complete": console.get("record_complete"),
            },
        },
        "committed_bundle": {
            "generated_utc": bundle_generated,
            "candidate_tree": (comp.get("candidate_tree") or {}),
            "component_count": len(comp.get("components") or []),
            "blocker_count": sum(len(c.get("blockers") or []) for c in (comp.get("components") or [])),
            "evidence_manifest_files": manifest_files_count,
            "evidence_manifest_verified": manifest_ok,
            "refresh_steps": len(refresh.get("steps") or []) if refresh else None,
        },
        "truthfulness": truthfulness,
        "acceptance": acceptance,
        "overall": overall,
        "release_ready": truth_ok and not audit.blockers,
        "findings": audit.findings,
        "advisories": audit.advisories,
        "blockers": audit.blockers,
        "checks": audit.checks,
        "counts": {
            "checks_total": len(audit.checks),
            "checks_passed": sum(1 for c in audit.checks if c["ok"]),
            "findings": len(audit.findings),
            "advisories": len(audit.advisories),
            "blockers": len(audit.blockers),
        },
    }

    outp = Path(args.out_json)
    outp.parent.mkdir(parents=True, exist_ok=True)
    outp.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    print(f"[audit] {args.label} tree={head[:12]} overall={overall} truthfulness={truthfulness} "
          f"acceptance={acceptance} release_ready={result['release_ready']}")
    print(f"[audit] checks {result['counts']['checks_passed']}/{result['counts']['checks_total']} "
          f"findings={len(audit.findings)} advisories={len(audit.advisories)} blockers={len(audit.blockers)}")
    if args.verbose:
        for c in audit.checks:
            print(f"  {c['group'][:4].upper()} {c['id']} {'OK' if c['ok'] else 'FAIL'}: {c['title']} :: {c['detail'][:260]}")
    else:
        for f in audit.findings:
            print(f"  FINDING {f['id']}: {f['title']} :: {f['detail'][:300]}")
        for b in audit.blockers:
            print(f"  BLOCKER {b['id']}: {b['title']} :: {b['detail'][:240]}")
        for a in audit.advisories:
            print(f"  ADVISORY {a['id']}: {a['title']} :: {a['detail'][:240]}")

    if not truth_ok:
        return 3
    if audit.blockers:
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
