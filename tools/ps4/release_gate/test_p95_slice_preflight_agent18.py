#!/usr/bin/env python3
"""Unit/negative-control tests for p95_slice_preflight_agent18.py."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOL_PATH = HERE / "p95_slice_preflight_agent18.py"
SPEC = importlib.util.spec_from_file_location("p95_preflight_a18", TOOL_PATH)
M = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(M)


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def git(repo: Path, *args, check=True):
    p = subprocess.run(["git", "-C", str(repo), *args], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       text=True, encoding="utf-8", errors="replace")
    if check and p.returncode != 0:
        raise RuntimeError(f"git {args} failed: {p.stderr or p.stdout}")
    return p


def init_repo(repo: Path):
    repo.mkdir(parents=True, exist_ok=True)
    git(repo, "init", "-q")
    git(repo, "config", "user.name", "test")
    git(repo, "config", "user.email", "test@example.invalid")
    git(repo, "config", "commit.gpgsign", "false")


def commit(repo: Path, files: dict, msg="c"):
    for rel, content in files.items():
        p = repo / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            p.write_bytes(content)
        else:
            p.write_text(content, encoding="utf-8")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", msg, "--allow-empty")
    return git(repo, "rev-parse", "HEAD").stdout.strip()


def good_report(title="p1", extra=""):
    return (f"# {title} report\n\n## Summary\n\n" + "summary text. " * 100 +
            "\n## Findings\n\nfindings\n## Changes\n\nchanges\n## Verification\n\nctest 10/10 PASS\n"
            "## Handoff / Next steps\n\nnone\n" + extra)


def tree_ref(repo: Path, refname: str, sha: str):
    git(repo, "update-ref", refname, sha)


class TestReportAndPaths(unittest.TestCase):
    def test_report_validator(self):
        r = M.validate_report(good_report(), 900)
        self.assertTrue(r["valid"])
        self.assertEqual(r["unchecked_boxes"], 0)
        bad = good_report() + "\n- [ ] unfinished item\n"
        rb = M.validate_report(bad, 900)
        self.assertFalse(rb["valid"])
        self.assertEqual(rb["unchecked_boxes"], 1)
        tiny = "# x\n## Summary\n"
        rt = M.validate_report(tiny, 900)
        self.assertFalse(rt["valid"])
        self.assertIn("Findings", rt["missing_headings"])
        self.assertIn("Handoff/Next steps", rt["missing_headings"])

    def test_claimed_paths(self):
        text = "see `tools/ci/a.py` and analysis/x.json; src/gameplay/*.cpp ignore `docs/a.md`, reports/tasks/p1.md."
        self.assertEqual(M.extract_claimed_paths(text),
                         ["analysis/x.json", "docs/a.md", "reports/tasks/p1.md", "tools/ci/a.py"])

    def test_safe_rel(self):
        self.assertIsNone(M.safe_rel("../x"))
        self.assertIsNone(M.safe_rel("/abs"))
        self.assertIsNone(M.safe_rel("C:/x"))
        self.assertEqual(M.safe_rel("a/b.json"), "a/b.json")


class TestSliceAudit(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.repo = Path(self.td.name) / "repo"
        init_repo(self.repo)
        self.base = commit(self.repo, {"README.md": "base\n", "src/shared.txt": "one\n"}, "base")
        # p16: clean, valid report, contract file, done marker
        git(self.repo, "checkout", "-q", "-b", "p16br", self.base)
        p16 = commit(self.repo, {
            "reports/tasks/p16.md": good_report("p16", "search rules tools/ci/check_wave5_no_placeholders.py\n"),
            "src/gameplay/search_runtime.cpp": "// search runtime\n",
            "tools/ci/check_wave5_no_placeholders.py": "# strict scan\n",
        }, "p16")
        gold = commit(self.repo, {"marker.txt": "done p16\n"}, "FLEET " + json.dumps(
            {"agent": 60, "task": "p16", "branch": "agent-60/p16", "status": "done", "report": "reports/tasks/p16.md"}))
        tree_ref(self.repo, "refs/remotes/origin/agent-60/p16", p16)
        tree_ref(self.repo, "refs/remotes/origin/done/p16", gold)
        # base2 (candidate base) changes src/shared.txt "one" -> "two-base"
        git(self.repo, "checkout", "-q", "-b", "base2br", self.base)
        base_conflict = commit(self.repo, {"src/shared.txt": "two-base\n"}, "base2")
        # p86 branches from old base and changes the same line differently -> conflict with base2
        git(self.repo, "checkout", "-q", "-b", "p86br", self.base)
        p86 = commit(self.repo, {
            "reports/tasks/p86.md": good_report("p86", "scoring\n"),
            "src/gameplay/scoring.cpp": "int scoring();\n",
            "tests/scoring_ui/test_scoring_ui.cpp": "// test\n",
        }, "p86")
        p86b = commit(self.repo, {"src/shared.txt": "three-p86\n"}, "p86b")
        tree_ref(self.repo, "refs/remotes/origin/agent-5/p86", p86b)
        tree_ref(self.repo, "refs/remotes/origin/done/p86", p86b)
        # p87: branch adds forbidden asset (and valid report + contract tests/fam)
        git(self.repo, "checkout", "-q", "-b", "p87br", base_conflict)
        p87 = commit(self.repo, {
            "reports/tasks/p87.md": good_report("p87", "fam\n"),
            "tests/test_fam_skill_runtime.cpp": "// fam\n",
            "data/leak.png": b"\x89PNG\r\n\x1a\n" + b"0" * 100,
        }, "p87")
        tree_ref(self.repo, "refs/remotes/origin/agent-50/p87", p87)
        # p89: original goldens manifest + parity tool
        git(self.repo, "checkout", "-q", "-b", "p89br", base_conflict)
        p89 = commit(self.repo, {
            "reports/tasks/p89.md": good_report("p89", "parity original\n"),
            "tools/parity/run_parity.py": "# parity\n",
            "tools/parity/goldens/manifest.json": json.dumps(
                {"entries": [{"id": "o1", "source": "original"}, {"id": "s1", "source": "synthetic"}]}),
        }, "p89")
        tree_ref(self.repo, "refs/remotes/origin/agent-34/p89", p89)
        tree_ref(self.repo, "refs/remotes/origin/done/p89", p89)
        tree_ref(self.repo, "refs/remotes/origin/main", base_conflict)
        self.base2 = base_conflict
        self.g = M.Git(self.repo)
        self.refs = self.g.refs()
        self.slices = {s["id"]: s for s in M.SLICES}

    def tearDown(self):
        self.td.cleanup()

    def test_p16_ready_done_clean(self):
        a = M.audit_slice(self.g, self.refs, self.slices["p16"], self.base2)
        self.assertEqual(a["status"], "READY_DONE")
        self.assertTrue(a["merge"]["clean"])
        self.assertTrue(a["report"]["valid"])
        self.assertTrue(a["contract_ok"])
        self.assertEqual(a["done_marker"]["fleet"]["branch"], "agent-60/p16")
        # claimed path exists on branch -> not missing
        self.assertNotIn("tools/ci/check_wave5_no_placeholders.py", a["claimed_paths"]["missing"])

    def test_p86_conflict_detected(self):
        a = M.audit_slice(self.g, self.refs, self.slices["p86"], self.base2)
        self.assertEqual(a["status"], "CONFLICT")
        self.assertFalse(a["merge"]["clean"])
        self.assertIn("src/shared.txt", a["merge"]["conflicts"])

    def test_p87_forbidden_asset(self):
        a = M.audit_slice(self.g, self.refs, self.slices["p87"], self.base2)
        self.assertFalse(a["forbidden"]["ok"])
        self.assertTrue(any(x["path"] == "data/leak.png" for x in a["forbidden"]["forbidden_assets"]))
        self.assertTrue(any("forbidden raw-asset" in i for i in a["issues"]))
        self.assertEqual(a["status"], "INCOMPLETE")

    def test_capture_evidence_is_media_warning_not_hard_forbidden(self):
        git(self.repo, "checkout", "-q", "-b", "p89media", self.base2)
        png = b"\x89PNG\r\n\x1a\n" + b"0" * 40
        p89m = commit(self.repo, {
            "reports/tasks/p89.md": good_report("p89", "parity original\n"),
            "tools/parity/run_parity.py": "# parity\n",
            "tools/parity/goldens/manifest.json": json.dumps({"entries": [{"source": "original"}]}),
            "analysis/rev/captures/shots/a.png": png,
            "analysis/rev/captures/p49/boot/shots/b.png.b64": "AAAA",
        }, "p89media")
        tree_ref(self.repo, "refs/remotes/origin/agent-34/p89", p89m)
        refs = self.g.refs()
        a = M.audit_slice(self.g, refs, self.slices["p89"], self.base2)
        self.assertTrue(a["forbidden"]["ok"])
        self.assertEqual(a["forbidden"]["forbidden_assets"], [])
        self.assertEqual(a["forbidden"]["media_evidence_count"], 2)
        self.assertEqual(a["forbidden"]["media_evidence_bytes"], len(png) + 4)
        self.assertTrue(any("policy review" in i for i in a["issues"]))
        self.assertEqual(a["status"], "READY_DONE")  # done/p89 marker from setUp

    def test_p89_original_goldens_contract(self):
        a = M.audit_slice(self.g, self.refs, self.slices["p89"], self.base2)
        self.assertEqual(a["status"], "READY_DONE")
        self.assertTrue(a["contract_ok"])
        self.assertTrue(any("original_entries=1" in c["detail"] for c in a["contract"] if c["type"] == "json_original_goldens"))

    def test_missing_slice(self):
        a = M.audit_slice(self.g, self.refs, self.slices["p88"], self.base2)
        self.assertEqual(a["status"], "MISSING")
        self.assertTrue(a["issues"])


def make_evidence_bundle(ev_dir: Path, verdict_json=None, evidence_extra=None):
    ev_dir.mkdir(parents=True, exist_ok=True)
    files = {
        "host_build_ctest.json": json.dumps({"details": {"ctest_total": 200, "ctest_passed": 200}}),
        "wave5_no_placeholders.json": json.dumps({"summary": {"status": "PASS", "blockers": 0, "warnings": 0, "findings": 0, "files_scanned": 10}}),
        "truth_gate.json": json.dumps({"verdict": {"status": "pending", "exit_code": 3}, "truth_errors": []}),
        "entry_audit_p92.json": json.dumps({"status": "PASS", "source_checks": "10/10"}),
    }
    if evidence_extra:
        files.update(evidence_extra)
    for n, c in files.items():
        (ev_dir / n).write_text(c, encoding="utf-8")
    comps = []
    for cid in M.REQUIRED_COMPONENTS:
        details = {}
        if cid == "release_artifacts":
            details = {"final_runtime_packaged": True, "pkg": {"sha256": "b" * 64, "elf_sha256": "c" * 64}}
        if cid == "signoff_truth":
            details = {"truth_errors": 0}
        ev = []
        if cid == "host_build_tests":
            ev = [{"path": "host_build_ctest.json", "sha256": sha((ev_dir / "host_build_ctest.json").read_bytes())}]
        elif cid == "no_placeholder":
            ev = [{"path": "wave5_no_placeholders.json", "sha256": sha((ev_dir / "wave5_no_placeholders.json").read_bytes())}]
        elif cid == "signoff_truth":
            ev = [{"path": "truth_gate.json", "sha256": sha((ev_dir / "truth_gate.json").read_bytes())}]
        elif cid == "p28_runtime":
            ev = [{"path": "entry_audit_p92.json", "sha256": sha((ev_dir / "entry_audit_p92.json").read_bytes())}]
        comps.append({"id": cid, "status": "PASS", "summary": "ok", "blockers": [], "evidence": ev, "details": details})
    evf = []
    for p in sorted(ev_dir.glob("*.json")):
        evf.append({"path": p.name, "bytes": p.stat().st_size, "sha256": sha(p.read_bytes())})
    comp_doc = {"schema": "dgps4.p85.release-gate-components.v1", "components": comps, "evidence_files": evf}
    comp_bytes = (json.dumps(comp_doc, indent=2) + "\n").encode()
    (ev_dir / "components.json").write_bytes(comp_bytes)
    evf2 = [{"path": "components.json", "bytes": len(comp_bytes), "sha256": sha(comp_bytes)}] + [
        e for e in evf if e["path"] != "components.json"]
    man = {"schema": "dgps4.p85.evidence-manifest.v1", "file_count": len(evf2), "files": evf2}
    (ev_dir / "evidence_manifest.json").write_text(json.dumps(man, indent=2) + "\n", encoding="utf-8")
    if verdict_json is None:
        vcomps = [{"id": "evidence_integrity", "status": "PASS"}] + [
            {"id": c["id"], "status": "PASS", "details": c.get("details", {}), "blockers": []} for c in comps]
        verdict_json = {
            "schema": "dgps4.p85.release-gate-verdict.v1",
            "tree": {"head": "a" * 40, "branch": "candidate", "dirty": False},
            "components": vcomps,
            "console_gates": {"status": "PASS", "gates_pass": 12, "gates_pending": 0, "gates_fail": 0,
                              "run_dir_verified": True, "record_complete": True, "record_placeholder_fields": []},
            "verdict": {"status": "RELEASE_READY", "exit_code": 0, "blockers": []},
        }
    return verdict_json


def make_candidate_tree(root: Path):
    files = {
        "tools/parity/run_parity.py": "# parity\n",
        "tools/parity/goldens/manifest.json": json.dumps({"entries": [{"source": "original"}, {"source": "synthetic"}]}),
        "src/ps4_app/runtime_engine.h": "// h\n",
        "src/ps4_app/runtime_engine.cpp": "// c\n",
        "src/ps4_app/ps4_entry.cpp": "// RuntimeEngine wired\n",
        "docs/ps4/runtime_entry_v2.md": "# runtime entry\n",
        "tests/ps4_app/test_runtime_real_flow.cpp": "// flow\n",
        "reports/tasks/p28.md": "# p28\n",
        "reports/tasks/p94.md": "# p94\n",
        "analysis/release_gate/p94_p85_blocker_audit.json": "{}",
        "docs/RELEASE_GAPS.md": "# gaps\n",
        "docs/ps4/release_signoff.md": "# signoff\n",
    }
    for rel, content in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")


class TestEvidenceAndClosure(unittest.TestCase):
    def test_evidence_bundle_verify_and_tamper(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            make_evidence_bundle(root / "analysis/release_gate/final")
            ev = M.audit_evidence_bundle(root, "analysis/release_gate/final")
            self.assertTrue(ev["integrity_ok"], ev["errors"])
            self.assertEqual(ev["manifest_verified"], ev["manifest_entries"])
            # tamper one hashed file
            (root / "analysis/release_gate/final/host_build_ctest.json").write_text("{}", encoding="utf-8")
            ev2 = M.audit_evidence_bundle(root, "analysis/release_gate/final")
            self.assertFalse(ev2["integrity_ok"])
            self.assertTrue(any("sha256 mismatch" in e or "bytes mismatch" in e for e in ev2["errors"]))
            # unlisted file warning
            (root / "analysis/release_gate/final/extra.json").write_text("{}", encoding="utf-8")
            ev3 = M.audit_evidence_bundle(root, "analysis/release_gate/final")
            self.assertIn("extra.json", ev3["unlisted_files"])

    def test_closure_needs_fresh_and_real_proofs(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "cand"
            make_candidate_tree(root)
            vj = make_evidence_bundle(root / "analysis/release_gate/final")
            ev = M.audit_evidence_bundle(root, "analysis/release_gate/final")
            # fake git repo where candidate head (=a*40? use real commit) is ancestor of main and p30
            repo = Path(td) / "git"
            init_repo(repo)
            c1 = commit(repo, {"a.txt": "1"}, "one")
            c2 = commit(repo, {"b.txt": "2"}, "two")
            tree_ref(repo, "refs/remotes/origin/main", c2)
            tree_ref(repo, "refs/remotes/origin/agent-4/p30", c1)
            # patch verdict tree head to c1
            vj["tree"]["head"] = c1
            (root / "analysis/release_gate/final_verdict.json").write_text(json.dumps(vj), encoding="utf-8")
            live = {"commands": {
                "strict_placeholders": {"rc": 0, "json": {"summary": {"status": "PASS", "blockers": 0, "findings": 0}}},
                "verify_p30_release": {"rc": 0, "json": {"ok": True}},
            }}
            g = M.Git(repo)
            fresh = {"evidence_fresh_ok": True, "candidate_head": c1}
            cl = M.compute_closure(M.P85_BLOCKERS, vj, ev, root, M.Git(root), g, fresh, live)
            self.assertEqual(cl["closed"], 15, [(r["id"], r["reasons"]) for r in cl["rows"] if r["status"] != "CLOSED"])
            # stale evidence -> 0 closed
            cl_stale = M.compute_closure(M.P85_BLOCKERS, vj, ev, root, M.Git(root), g,
                                         {"evidence_fresh_ok": False, "candidate_head": c1}, live)
            self.assertEqual(cl_stale["closed"], 0)
            # remove original goldens -> parity rows remain
            (root / "tools/parity/goldens/manifest.json").write_text(json.dumps({"entries": [{"source": "synthetic"}]}), encoding="utf-8")
            cl_no_orig = M.compute_closure(M.P85_BLOCKERS, vj, ev, root, M.Git(root), g, fresh, live)
            remaining_ids = {r["id"] for r in cl_no_orig["rows"] if r["status"] != "CLOSED"}
            self.assertTrue({"B03", "B04", "B15"}.issubset(remaining_ids))
            # old pkg sha / final_runtime_packaged false -> B01/B10 remain
            (root / "tools/parity/goldens/manifest.json").write_text(json.dumps({"entries": [{"source": "original"}]}), encoding="utf-8")
            for c in vj["components"]:
                if c["id"] == "release_artifacts":
                    c["details"]["pkg"]["sha256"] = M.OLD_PKG_SHA256
            cl_old_pkg = M.compute_closure(M.P85_BLOCKERS, vj, ev, root, M.Git(root), g, fresh, live)
            remaining_ids = {r["id"] for r in cl_old_pkg["rows"] if r["status"] != "CLOSED"}
            self.assertIn("B01", remaining_ids)
            self.assertIn("B10", remaining_ids)

    def test_console_requires_run_dir_and_record(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "cand"
            make_candidate_tree(root)
            vj = make_evidence_bundle(root / "analysis/release_gate/final")
            vj["console_gates"]["gates_pass"] = 11
            vj["console_gates"]["gates_pending"] = 1
            ev = M.audit_evidence_bundle(root, "analysis/release_gate/final")
            cl = M.compute_closure(M.P85_BLOCKERS, vj, ev, root, None, None,
                                   {"evidence_fresh_ok": True, "candidate_head": "a" * 40}, {})
            remaining = {r["id"] for r in cl["rows"] if r["status"] != "CLOSED"}
            self.assertIn("B02", remaining)
            self.assertIn("B12", remaining)

    def test_freshness_reused_p85_and_live_mismatch(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            evdir = root / "ev"
            evdir.mkdir()
            (evdir / "wave5_no_placeholders.json").write_text(json.dumps(
                {"summary": {"blockers": 44, "warnings": 41, "findings": 85}}), encoding="utf-8")
            (evdir / "host_build_ctest.json").write_text(json.dumps({"details": {"ctest_total": 144}}), encoding="utf-8")
            ev = {"evidence_dir": str(evdir), "integrity_ok": True,
                  "components_sha256": M.P85_COMPONENTS_SHA256, "manifest_sha256": M.P85_MANIFEST_SHA256,
                  "component_status": {}}
            verdict = {"tree": {"head": "df88f5dd0d5d06f03e421d0278679261cf76d727", "dirty": False},
                       "components": [], "verdict": {"exit_code": 2, "status": "BLOCKED"}}
            live = {"commands": {
                "strict_placeholders": {"rc": 1, "json": {"summary": {"blockers": 45, "warnings": 36, "findings": 81}}},
                "release_gate": {"rc": 2, "json": {"verdict": {"status": "BLOCKED", "exit_code": 2, "blockers": []}}},
            }}
            f = M.evaluate_freshness(None, root, ev, verdict, live, live_ctest_total=184)
            self.assertTrue(f["reused_p85_bundle"])
            self.assertFalse(f["evidence_fresh_ok"])
            self.assertTrue(any("strict scan evidence" in m for m in f["live_mismatches"]))
            self.assertTrue(f["ctest_stale"])
            # p85 schema variant: ctest_final.tests_total
            (evdir / "host_build_ctest.json").write_text(json.dumps(
                {"ctest_final": {"tests_total": 144, "tests_passed": 144}}), encoding="utf-8")
            f_schema = M.evaluate_freshness(None, root, ev, verdict, live, live_ctest_total=184)
            self.assertEqual(f_schema["ctest_evidence_total"], 144)
            self.assertTrue(f_schema["ctest_stale"])
            # fresh equal evidence
            ev2 = {"evidence_dir": str(evdir), "integrity_ok": True, "components_sha256": "1" * 64,
                   "manifest_sha256": "2" * 64,
                   "component_status": {"host_build_tests": "PASS", "no_placeholder": "PASS"}}
            (evdir / "wave5_no_placeholders.json").write_text(json.dumps(
                {"summary": {"blockers": 0, "warnings": 0, "findings": 0, "status": "PASS"}}), encoding="utf-8")
            (evdir / "host_build_ctest.json").write_text(json.dumps({"details": {"ctest_total": 200}}), encoding="utf-8")
            live2 = {"commands": {
                "strict_placeholders": {"rc": 0, "json": {"summary": {"blockers": 0, "warnings": 0, "findings": 0}}},
                "release_gate": {"rc": 2, "json": {"verdict": {"status": "BLOCKED", "exit_code": 2, "blockers": []}}},
            }}
            verdict2 = {"tree": {"head": "a" * 40, "dirty": False},
                        "components": [{"id": "host_build_tests", "status": "PASS"},
                                       {"id": "no_placeholder", "status": "PASS"}],
                        "verdict": {"exit_code": 2, "status": "BLOCKED"}}
            f2 = M.evaluate_freshness(None, root, ev2, verdict2, live2, live_ctest_total=200)
            # no candidate head resolvable (git_cand None) -> head_relation unknown -> not fresh; emulate equal
            self.assertFalse(f2["reused_p85_bundle"])
            self.assertEqual(f2["live_mismatches"], [])


class TestCLIAndNegativeControls(unittest.TestCase):
    def _make_stub_candidate(self, root: Path, committed_exit=2, committed_status="BLOCKED", live_exit=2,
                             live_status="BLOCKED"):
        make_evidence_bundle(root / "analysis/release_gate/final")
        make_candidate_tree(root)
        verdict = {
            "schema": "dgps4.p85.release-gate-verdict.v1",
            "tree": {"head": "a" * 40, "branch": "stub", "dirty": False},
            "components": [{"id": "evidence_integrity", "status": "PASS"}] + [
                {"id": cid, "status": "PASS", "details": {}, "blockers": []} for cid in M.REQUIRED_COMPONENTS],
            "console_gates": {"status": "PENDING", "gates_pass": 0, "gates_pending": 12, "gates_fail": 0,
                              "run_dir_verified": False, "record_complete": False, "record_placeholder_fields": ["x"]},
            "verdict": {"status": committed_status, "exit_code": committed_exit, "blockers": []},
        }
        (root / "analysis/release_gate/final_verdict.json").write_text(json.dumps(verdict), encoding="utf-8")
        (root / "tools/ci").mkdir(parents=True, exist_ok=True)
        (root / "tools/ci/check_wave5_no_placeholders.py").write_text(
            "import json,sys\n"
            "p=sys.argv[sys.argv.index('--json-out')+1]\n"
            "json.dump({'summary':{'status':'FAIL','blockers':1,'warnings':0,'findings':1}}, open(p,'w'))\n"
            "sys.exit(1)\n", encoding="utf-8")
        (root / "tools/ps4/release_gate").mkdir(parents=True, exist_ok=True)
        (root / "tools/ps4/release_gate/release_gate.py").write_text(
            "import json,sys\n"
            "p=sys.argv[sys.argv.index('--json-out')+1]\n"
            f"json.dump({{'verdict':{{'status':'{live_status}','exit_code':{live_exit},'blockers':[]}}}}, open(p,'w'))\n"
            f"sys.exit({live_exit})\n", encoding="utf-8")
        (root / "tools/ci/release_truth_gate.py").write_text(
            "import json,sys\n"
            "p=sys.argv[sys.argv.index('--out')+1]\n"
            "json.dump({'verdict':{'status':'pending','exit_code':3}}, open(p,'w'))\n"
            "sys.exit(3)\n", encoding="utf-8")
        (root / "tools/ps4/release_gate/verify_p30_release.py").write_text(
            "import json,sys\n"
            "p=sys.argv[sys.argv.index('--json-out')+1]\n"
            "json.dump({'ok':True}, open(p,'w'))\n"
            "sys.exit(0)\n", encoding="utf-8")

    def test_forged_release_ready_verdict_rejected(self):
        """Negative control: committed verdict claims RELEASE_READY/exit0 but console/artifacts unresolved."""
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            repo = tdp / "repo"
            init_repo(repo)
            base = commit(repo, {"README.md": "base\n"}, "base")
            tree_ref(repo, "refs/remotes/origin/main", base)
            cand = tdp / "cand"
            cand.mkdir()
            self._make_stub_candidate(cand, committed_exit=0, committed_status="RELEASE_READY",
                                      live_exit=0, live_status="RELEASE_READY")
            out = tdp / "out.json"
            rc = M.main(["--repo", str(repo), "--base-ref", base, "--candidate-root", str(cand),
                         "--run-gates", "--json-out", str(out), "--quiet"])
            self.assertEqual(rc, 2)
            res = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(res["signoff"]["recommendation"], "BLOCKED")
            self.assertFalse(res["signoff"]["console_12_pass"])
            self.assertLess(res["closure"]["closed"], 15)
            self.assertFalse(res["preflight_clean"])

    def test_blocked_fixture_consistent(self):
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            repo = tdp / "repo"
            init_repo(repo)
            base = commit(repo, {"README.md": "base\n"}, "base")
            tree_ref(repo, "refs/remotes/origin/main", base)
            cand = tdp / "cand"
            init_repo(cand)
            self._make_stub_candidate(cand, committed_exit=2, committed_status="BLOCKED",
                                      live_exit=2, live_status="BLOCKED")
            chead = commit(cand, {"README.md": "cand\n"}, "cand")
            # point verdict tree head to candidate head so freshness can be checked
            vj = json.loads((cand / "analysis/release_gate/final_verdict.json").read_text(encoding="utf-8"))
            vj["tree"]["head"] = chead
            (cand / "analysis/release_gate/final_verdict.json").write_text(json.dumps(vj), encoding="utf-8")
            out = tdp / "out.json"
            rc = M.main(["--repo", str(repo), "--base-ref", base, "--candidate-root", str(cand),
                         "--run-gates", "--json-out", str(out), "--quiet"])
            res = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(res["signoff"]["recommendation"], "BLOCKED")
            self.assertEqual(res["slice_summary"]["MISSING"], 13)
            self.assertEqual(rc, 2)  # slices missing -> not preflight-clean
            self.assertEqual(res["signoff"]["live_gate_rc"], 2)
            self.assertTrue(res["signoff"]["exit_consistent"])

    def test_selftest_cli(self):
        p = subprocess.run([sys.executable, str(TOOL_PATH), "--selftest"], stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("SELFTEST", p.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
