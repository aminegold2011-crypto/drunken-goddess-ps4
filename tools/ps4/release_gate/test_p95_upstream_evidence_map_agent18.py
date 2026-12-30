#!/usr/bin/env python3
"""Unit/negative-control tests for p95_upstream_evidence_map_agent18.py."""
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
TOOL_PATH = HERE / "p95_upstream_evidence_map_agent18.py"
SPEC = importlib.util.spec_from_file_location("p95_map_a18", TOOL_PATH)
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


def fleet_commit(repo: Path, task: str, branch: str, status="done", agent=1, report=None):
    msg = "FLEET " + json.dumps({"agent": agent, "task": task, "branch": branch, "status": status,
                                  "report": report or f"reports/tasks/{task}.md", "note": "ok"})
    return commit(repo, {"done_marker.txt": f"{task}:{status}\n"}, msg)


class TestPureHelpers(unittest.TestCase):
    def test_validate_report(self):
        r = M.validate_report(good_report(), 900)
        self.assertTrue(r["valid"])
        self.assertEqual(r["unchecked_boxes"], 0)
        bad = good_report() + "\n- [ ] unfinished\n"
        self.assertFalse(M.validate_report(bad, 900)["valid"])
        self.assertEqual(M.validate_report(bad, 900)["unchecked_boxes"], 1)
        tiny = "# x\n## Summary\n"
        rt = M.validate_report(tiny, 900)
        self.assertFalse(rt["valid"])
        self.assertIn("Findings", rt["missing_headings"])
        self.assertIn("Handoff/Next steps", rt["missing_headings"])
        self.assertFalse(rt["size_ok"])

    def test_sha256sums_and_crlf(self):
        sums = M.parse_sha256sums("a" * 64 + " *file.bin\n" + "b" * 64 + "  other.txt\n\n")
        self.assertEqual(sums, [("a" * 64, "file.bin"), ("b" * 64, "other.txt")])
        self.assertEqual(M.crlf_bytes(b"a\nb\n"), b"a\r\nb\r\n")
        self.assertEqual(M.crlf_bytes(b"a\r\nb\r\n"), b"a\r\nb\r\n")

    def test_embedded_baseline_and_release_blockers(self):
        blockers = [k for k, (st, _) in M.EMBEDDED_BASELINE.items() if st not in ("READY_DONE", "READY_CLAIMED")]
        self.assertEqual(len(blockers), 12)
        self.assertEqual(sum(1 for k, (st, _) in M.EMBEDDED_BASELINE.items() if st == "CONFLICT"), 4)
        self.assertEqual(sum(1 for k, (st, _) in M.EMBEDDED_BASELINE.items() if st == "INCOMPLETE"), 4)
        self.assertEqual(sum(1 for k, (st, _) in M.EMBEDDED_BASELINE.items() if st == "MISSING"), 4)
        self.assertEqual([r["id"] for r in M.RELEASE_BLOCKERS], [f"B{i:02d}" for i in range(1, 16)])
        self.assertTrue(all(s in M.SLICE_PROBES for s in M.EMBEDDED_BASELINE))

    def test_selftest_cli(self):
        p = subprocess.run([sys.executable, str(TOOL_PATH), "--selftest"], stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("SELFTEST", p.stdout)


class TestProbes(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.repo = Path(self.td.name) / "repo"
        init_repo(self.repo)
        self.raw_crlf = b'{"shaders": [1,2,3,4,5,6,7]}\r\n'
        # git stores LF; CRLF normalization should still match the CRLF-pinned sha
        self.raw = b'{"shaders": [1,2,3,4,5,6,7]}\n'
        manifest_json = json.dumps({"shaders": [{"file": f"s{i}.sb"} for i in range(7)]}, indent=2) + "\n"
        self.manifest_bytes = manifest_json.encode()
        self.manifest_sha = sha(self.manifest_bytes)
        self.manifest_sha_crlf = sha(M.crlf_bytes(self.manifest_bytes))
        self.head = commit(self.repo, {
            "reports/tasks/p1.md": good_report("p1"),
            "src/ps4_app/runtime_engine.h": "// engine h\n",
            "tools/parity/goldens/manifest.json": json.dumps(
                {"entries": [{"id": "o1", "source": "original", "gate": False},
                             {"id": "o2", "source": "original", "gate": True}]}),
            "ev/shader-manifest.json": self.manifest_bytes,
            "ev/audit_source.json": json.dumps({"passed": True, "checks_passed": 10, "checks_total": 10}),
            "ev/SHA256SUMS.txt": f"{sha(self.manifest_bytes)} *shader-manifest.json\n{'c'*64} *not-committed.bin\n",
            "docs/status.md": "see host_build_tests.json line 1\nclean line\n",
            "docs/clean.md": "no stale citation\n",
        }, "c")
        self.g = M.Git(self.repo)

    def tearDown(self):
        self.td.cleanup()

    def test_file_sha256_exact_and_crlf(self):
        h = "src/ps4_app/runtime_engine.h"
        raw = M.git_show_bytes(self.repo, self.head, h)
        r = M.probe_file_sha256(self.g, self.head, {"path": h, "expected": sha(raw), "crlf_fallback": False})
        self.assertTrue(r["ok"])
        r_bad = M.probe_file_sha256(self.g, self.head, {"path": h, "expected": "0" * 64})
        self.assertFalse(r_bad["ok"])
        r_missing = M.probe_file_sha256(self.g, self.head, {"path": "nope.txt", "expected": "0" * 64})
        self.assertFalse(r_missing["ok"])

    def test_sha256sums_crlf_and_mismatch(self):
        # listed hash is LF blob hash -> exact
        res = M.check_sha256sums(self.repo, self.head, "ev/SHA256SUMS.txt")
        self.assertTrue(res["ok"], res)
        self.assertEqual(res["exact"], 1)
        self.assertEqual(res["missing_not_committed"], ["not-committed.bin"])
        # listed hash is CRLF-normalized hash -> accepted as crlf_normalized
        commit(self.repo, {"ev/SHA256SUMS.txt": f"{self.manifest_sha_crlf} *shader-manifest.json\n"}, "crlf")
        head2 = git(self.repo, "rev-parse", "HEAD").stdout.strip()
        res2 = M.check_sha256sums(self.repo, head2, "ev/SHA256SUMS.txt")
        self.assertTrue(res2["ok"])
        self.assertEqual(res2["crlf_normalized"], ["shader-manifest.json"])
        # wrong hash -> mismatch, not ok
        commit(self.repo, {"ev/SHA256SUMS.txt": f"{'f'*64} *shader-manifest.json\n"}, "bad")
        head3 = git(self.repo, "rev-parse", "HEAD").stdout.strip()
        res3 = M.check_sha256sums(self.repo, head3, "ev/SHA256SUMS.txt")
        self.assertFalse(res3["ok"])
        self.assertEqual(len(res3["mismatches"]), 1)
        # probe requires listed names
        pr = M.probe_sha256sums(self.g, self.head, {"path": "ev/SHA256SUMS.txt",
                                                    "require_listed": ["shader-manifest.json", "build-info.txt"]})
        self.assertFalse(pr["ok"])
        pr2 = M.probe_sha256sums(self.g, self.head, {"path": "ev/SHA256SUMS.txt",
                                                     "require_listed": ["shader-manifest.json"]})
        self.assertTrue(pr2["ok"])

    def test_original_goldens(self):
        spec = {"path": "tools/parity/goldens/manifest.json"}
        r = M.probe_json_original_goldens(self.g, self.head, dict(spec, min_original=1))
        self.assertTrue(r["ok"])
        self.assertIn("original_entries=2 gate_true=1", r["detail"])
        r2 = M.probe_json_original_goldens(self.g, self.head, dict(spec, min_gate_true=1))
        self.assertTrue(r2["ok"])
        r3 = M.probe_json_original_goldens(self.g, self.head, dict(spec, min_gate_true=2))
        self.assertFalse(r3["ok"])
        self.assertIn("ORIGINAL_PARITY_GAP", r3["detail"])

    def test_shader_manifest_and_audit(self):
        r = M.probe_shader_manifest(self.g, self.head, {
            "path": "ev/shader-manifest.json", "expected_sha256": self.manifest_sha_crlf, "expected_count": 7})
        self.assertTrue(r["ok"], r)
        r_bad = M.probe_shader_manifest(self.g, self.head, {
            "path": "ev/shader-manifest.json", "expected_sha256": self.manifest_sha_crlf, "expected_count": 8})
        self.assertFalse(r_bad["ok"])
        a = M.probe_audit_json(self.g, self.head, {"path": "ev/audit_source.json", "expected_passed": 10})
        self.assertTrue(a["ok"])
        a_bad = M.probe_audit_json(self.g, self.head, {"path": "ev/audit_source.json", "expected_passed": 9})
        self.assertFalse(a_bad["ok"])

    def test_absent_regex(self):
        r = M.probe_absent_regex(self.g, self.head, {"path": "docs/status.md", "regex": r"host_build_tests\.json"})
        self.assertFalse(r["ok"])
        self.assertIn("hits at lines=[1]", r["detail"])
        r2 = M.probe_absent_regex(self.g, self.head, {"path": "docs/clean.md", "regex": r"host_build_tests\.json"})
        self.assertTrue(r2["ok"])
        r3 = M.probe_absent_regex(self.g, self.head, {"path": "docs/missing.md", "regex": "x"})
        self.assertTrue(r3["ok"])

    def test_done_marker_probe(self):
        d = fleet_commit(self.repo, "p1", "agent-9/p1", status="done", agent=9)
        git(self.repo, "update-ref", "refs/remotes/origin/done/p1", d)
        r = M.probe_done(self.g, {"task": "p1", "branch": "agent-9/p1"})
        self.assertTrue(r["ok"], r)
        r_wrong_branch = M.probe_done(self.g, {"task": "p1", "branch": "agent-8/p1"})
        self.assertFalse(r_wrong_branch["ok"])
        r_missing = M.probe_done(self.g, {"task": "p404", "branch": "agent-9/p404"})
        self.assertFalse(r_missing["ok"])

    def test_tag_probe_without_origin_is_unknown(self):
        r = M.probe_tag_exists(self.g, {"tag": "ps4-fake-pkg-v2.1"})
        self.assertFalse(r["ok"])
        self.assertEqual(r["state"], "unknown")


class TestEndToEnd(unittest.TestCase):
    """Synthetic repo with all 13 slice branches + bare origin + refresh fixture."""

    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        root = Path(self.td.name)
        self.bare = root / "origin.git"
        subprocess.run(["git", "init", "-q", "--bare", str(self.bare)], check=True)
        self.repo = root / "repo"
        init_repo(self.repo)
        git(self.repo, "remote", "add", "origin", str(self.bare))
        # old main commit (branches cut from here are divergent from candidate base)
        self.old = commit(self.repo, {"README.md": "old\n", "src/shared.txt": "old\n"}, "old")
        # base commit (candidate base): changes shared file + adds a base-only path
        self.base = commit(self.repo, {"README.md": "base\n", "src/shared.txt": "base\n",
                                       "docs/base_only.md": "base only\n"}, "base")
        git(self.repo, "push", "-q", "origin", f"{self.old}:refs/heads/main")
        git(self.repo, "push", "-q", "origin", f"{self.base}:refs/heads/agent-4/help-p95")

        # synthetic runtime engine content + patched pinned hashes for p28/p91
        eng_h = b"// synthetic runtime_engine.h\n"
        eng_c = b"// synthetic runtime_engine.cpp\n"
        M.P28_RUNTIME_ENGINE_H_SHA256 = sha(eng_h)
        M.P28_RUNTIME_ENGINE_CPP_SHA256 = sha(eng_c)
        self.eng_h, self.eng_c = eng_h, eng_c

        # p92 evidence content + patched pinned constants
        elf_sha = "e" * 64
        M.P92_ELF_SHA256 = elf_sha
        M.P92_ELF_BYTES = 123456
        shader_doc = json.dumps({"shaders": [{"file": f"s{i}.sb", "sha256": f"{i:064x}"} for i in range(7)]},
                                indent=2) + "\n"
        shader_bytes = shader_doc.encode()
        M.P92_SHADER_MANIFEST_SHA256 = sha(M.crlf_bytes(shader_bytes))
        M.P92_SHADER_SB_COUNT = 7
        self.elf_sha = elf_sha

        def branch(name, files, msg="slice", start=None):
            git(self.repo, "checkout", "-q", "-B", f"tmp_{name}", start or self.base)
            c = commit(self.repo, files, msg)
            return c

        # p16: cut from old main, conflicts with base on src/shared.txt; evidence present
        p16 = branch("p16", {
            "reports/tasks/p16.md": good_report("p16", "search\n"),
            "src/gameplay/search_runtime.cpp": "// search\n",
            "src/shared.txt": "p16\n",
        }, start=self.old)
        self.p16 = p16

        # p86: cut from old main, conflicts with base on src/shared.txt; evidence present
        p86 = branch("p86", {
            "reports/tasks/p86.md": good_report("p86", "scoring\n"),
            "src/gameplay/scoring.cpp": "// scoring\n",
            "src/gameplay/scoring_recovered.cpp": "// scoring recovered\n",
            "tests/scoring_ui/test_scoring_ui.cpp": "// ui\n",
            "src/shared.txt": "p86\n",
        }, start=self.old)
        self.p86 = p86

        # p87: missing report/done
        p87 = branch("p87", {"tests/test_fam.cpp": "// fam\n"})
        # p20: no changes ahead of base, missing report/done
        p20 = self.base
        # p88: READY_DONE, 66 originals / 57 compared / 0 full-frame PASS (parity gap caveat)
        p88 = branch("p88", {
            "reports/tasks/p88.md": good_report("p88", "screenshot parity original 57 compared\n"),
            "analysis/ui/runtime/p88_parity.json": json.dumps({
                "summary": {"entries_total": 66, "entries_compared": 57,
                            "full_frame_pass_entries": [],
                            "by_mapping": {"aligned": {"ui_near_match": 4, "ui_residual": 20}}},
                "entries": []}),
        })
        # p89: READY_DONE, original golden gate=false (ORIGINAL_PARITY_GAP)
        p89 = branch("p89", {
            "reports/tasks/p89.md": good_report("p89", "parity original\n"),
            "tools/parity/run_parity.py": "# parity\n",
            "tools/parity/goldens/manifest.json": json.dumps(
                {"entries": [{"id": "o1", "source": "original", "gate": False}]}),
        })
        # p90: report missing
        p90 = branch("p90", {"src/placeholder_cleanup.cpp": "// clean\n"})
        # p28: evidence complete, cut from old main (divergent), conflicts on src/shared.txt
        p28 = branch("p28", {
            "reports/tasks/p28.md": good_report("p28", "RuntimeEngine\n"),
            "src/ps4_app/runtime_engine.h": eng_h,
            "src/ps4_app/runtime_engine.cpp": eng_c,
            "tests/ps4_app/test_runtime_real_flow.cpp": "// flow\n",
            "tests/ps4_app/test_runtime_engine.cpp": "// engine test\n",
            "tools/ps4/p28/verify_p28.py": "# verify\n",
            "src/shared.txt": "p28\n",
        }, start=self.old)
        # p91: READY_DONE, clean vs base (additive only)
        p91 = branch("p91", {
            "reports/tasks/p91.md": good_report("p91", "RuntimeEngine\n"),
            "src/ps4_app/runtime_engine.h": eng_h,
            "src/ps4_app/runtime_engine.cpp": eng_c,
            "src/ps4_app/ps4_entry.cpp": "// RuntimeEngine wired\n",
            "docs/ps4/runtime_entry_v2.md": "# runtime entry\n",
            "tests/ps4_app/test_runtime_real_flow.cpp": "// flow\n",
            "tests/ps4_app/test_entry_real_flow.cpp": "// entry flow\n",
        })
        # p92: evidence complete, divergent branch from older commit? make conflict on src/shared.txt
        build_info = (f"render_ps4_gnm=ON\ngnm_backend=opengnm\nelf_bytes=123456\nelf_sha256={elf_sha}\n"
                      f"shader_manifest_sha256={M.P92_SHADER_MANIFEST_SHA256}\nshader_sb_count=7\n")
        p92_files = {
            "reports/tasks/p92.md": good_report(
                "p92", f"GNM ON audit\nELF sha256 {elf_sha}\n7,950,664 -> 123,456 bytes\n"),
            "reports/evidence/p92/build-info.txt": build_info,
            "reports/evidence/p92/shader-manifest.json": shader_bytes,
            "reports/evidence/p92/SHA256SUMS.txt": (
                f"{sha(build_info.encode())} *build-info.txt\n"
                f"{sha(shader_bytes)} *shader-manifest.json\n"
                f"{sha(b'build\n')} *cmake-build.log\n"
                f"{sha(b'ELF\n')} *drunken_goddess.readelf-header.txt\n"
                f"{'1'*64} *drunken_goddess.elf\n"),
            "reports/evidence/p92/cmake-build.log": "build\n",
            "reports/evidence/p92/drunken_goddess.readelf-header.txt": "ELF\n",
            "reports/evidence/p92/audit_source.json": json.dumps({"passed": True, "checks_passed": 10, "checks_total": 10}),
            "reports/evidence/p92/audit_elf.json": json.dumps({"passed": True, "checks_passed": 7, "checks_total": 7}),
            "reports/evidence/p92/audit_state.json": json.dumps({"passed": True, "checks_passed": 5, "checks_total": 5}),
            "reports/evidence/p92/audit_verify.json": json.dumps({"passed": True, "checks_passed": 22, "checks_total": 22}),
            "reports/evidence/p92/p91_verify.json": json.dumps({"passed": True, "checks_passed": 19, "checks_total": 19}),
            "reports/evidence/p92/host_ctest.log": "100% tests passed, 0 tests failed out of 165\n",
            "src/shared.txt": "p92\n",
        }
        p92 = branch("p92", p92_files, start=self.old)
        self.p92_files = p92_files
        # p93: no report, no done, no tag, conflict on tools/ci/validate_repo.py
        p93 = branch("p93", {
            "tools/ci/validate_repo.py": "# p93\n",
            "src/shared.txt": "p93\n",
        }, start=self.old)
        # p94: evidence complete, conflict on src/shared.txt, stale citation caveat
        p94 = branch("p94", {
            "reports/tasks/p94.md": good_report("p94"),
            "analysis/release_gate/p94_p85_blocker_audit.json": "{}",
            "docs/RELEASE_GAPS.md": "# gaps\n",
            "docs/ps4/release_signoff.md": "# signoff\n",
            "docs/project_status.md": "cites host_build_tests.json\n",
            "docs/RELEASE_NOTES.md": "clean notes\n",
            "src/shared.txt": "p94\n",
        }, start=self.old)
        self.p94 = p94

        refs = {
            "agent-60/p16": p16, "agent-5/p86": p86, "agent-50/p87": p87, "agent-44/p20": p20,
            "agent-33/p88": p88, "agent-34/p89": p89, "agent-12/p90": p90, "agent-13/p28": p28,
            "agent-23/p91": p91, "agent-48/p92": p92, "agent-51/p93": p93, "agent-35/p94": p94,
            "agent-2/p95": p91,
        }
        self.refs_map = refs
        for name, c in refs.items():
            git(self.repo, "update-ref", f"refs/remotes/origin/{name}", c)
        for task, owner in [("p16", "agent-60/p16"), ("p86", "agent-5/p86"), ("p88", "agent-33/p88"),
                            ("p89", "agent-34/p89"), ("p28", "agent-13/p28"), ("p91", "agent-23/p91"),
                            ("p92", "agent-48/p92"), ("p94", "agent-35/p94")]:
            d = fleet_commit(self.repo, task, owner)
            git(self.repo, "update-ref", f"refs/remotes/origin/done/{task}", d)
        # p30 branch is not merged to main; candidate base not in main either
        git(self.repo, "update-ref", "refs/remotes/origin/agent-4/p30", p16)
        # restore working tree to base
        git(self.repo, "checkout", "-q", self.base)
        git(self.repo, "branch", "-D", *[f"tmp_{n}" for n in ("p16", "p86", "p87", "p88", "p89", "p90", "p28", "p91", "p92", "p93", "p94")])

        self.baseline = {"generated_utc": "2026-12-30T18:15:33Z", "candidate_head": self.base, "slices": [
            {"id": s, "status": M.EMBEDDED_BASELINE[s][0], "issues": M.EMBEDDED_BASELINE[s][1]}
            for s in M.SLICE_ORDER]}
        self.refresh = self._refresh_doc()
        self.root = root

    def tearDown(self):
        self.td.cleanup()

    def _refresh_doc(self, gate_rc=2, closed=0, rows_status=None, strict_rc=1, console=False,
                     recommendation="BLOCKED"):
        statuses = {
            "p16": ("CONFLICT", ["merge conflict with base (2 paths)"]),
            "p86": ("CONFLICT", ["merge conflict with base (5 paths)"]),
            "p87": ("CONFLICT", ["merge conflict with base (2 paths)", "owner report reports/tasks/p87.md missing on branch"]),
            "p20": ("INCOMPLETE", ["owner report reports/tasks/p20.md missing on branch"]),
            "p88": ("MISSING", ["no owner branch agent-N/p88 on origin"]),
            "p88": ("READY_DONE", []),
            "p89": ("READY_DONE", []),
            "p90": ("INCOMPLETE", ["owner report reports/tasks/p90.md missing on branch"]),
            "p28": ("CONFLICT", ["merge conflict with base (17 paths)"]),
            "p91": ("READY_DONE", []),
            "p92": ("CONFLICT", ["merge conflict with base (18 paths)"]),
            "p93": ("CONFLICT", ["merge conflict with base (1 paths)"]),
            "p94": ("CONFLICT", ["merge conflict with base (11 paths)"]),
            "p95": ("MISSING", ["owner branch agent-2/p95 not pushed"]),
        }
        slices = []
        for sid in M.SLICE_ORDER:
            st, issues = statuses[sid]
            owner = M.OWNER_HINTS[sid]
            slices.append({"id": sid, "status": st, "issues": issues,
                           "merge": {"clean": st in ("READY_DONE", "READY_CLAIMED"), "conflicts": []},
                           "owner_branches": [{"ref": f"refs/remotes/origin/{owner}/{sid}"}]})
        rows = []
        for i, r in enumerate(M.RELEASE_BLOCKERS, start=1):
            st = (rows_status or {}).get(r["id"], "CLOSED" if i <= closed else "REMAINING")
            rows.append({"id": r["id"], "status": st, "reasons": "" if st == "CLOSED" else "open",
                         "baseline_blocker": r["id"]})
        return {
            "generated_utc": "2026-12-30T18:27:43Z", "candidate_head": self.base,
            "slices": slices,
            "live_summary": {
                "strict": {"rc": strict_rc, "summary": {"blockers": 0 if strict_rc == 0 else 45}},
                "release_gate": {"rc": gate_rc, "status": "BLOCKED" if gate_rc else "RELEASE_READY",
                                 "blockers": 15 if gate_rc else 0},
                "truth": {"rc": 3},
            },
            "freshness": {"evidence_fresh_ok": False},
            "signoff": {"recommendation": recommendation, "console_12_pass": console},
            "closure": {"closed": closed, "remaining": 15 - closed, "rows": rows},
        }

    def _write_docs(self, refresh=None, baseline=None):
        bp = self.root / "baseline.json"
        rp = self.root / "refresh.json"
        bp.write_text(json.dumps(baseline or self.baseline), encoding="utf-8")
        rp.write_text(json.dumps(refresh or self.refresh), encoding="utf-8")
        return bp, rp

    def _run(self, refresh=None, baseline=None, extra=()):
        bp, rp = self._write_docs(refresh, baseline)
        out = self.root / "out.json"
        md = self.root / "out.md"
        rc = M.main(["--repo", str(self.repo), "--base-ref", "origin/agent-4/help-p95",
                     "--baseline-preflight", str(bp), "--refresh-preflight", str(rp),
                     "--json-out", str(out), "--md-out", str(md), "--quiet", *extra])
        return rc, json.loads(out.read_text(encoding="utf-8")), md.read_text(encoding="utf-8")

    def test_statuses_and_mapping(self):
        rc, res, md = self._run()
        self.assertEqual(rc, 2)
        by = {s["id"]: s for s in res["slice_map"]}
        self.assertEqual(by["p16"]["status"], "UPSTREAM_EVIDENCE_READY")
        self.assertEqual(by["p86"]["status"], "UPSTREAM_EVIDENCE_READY")
        self.assertEqual(by["p28"]["status"], "UPSTREAM_EVIDENCE_READY")
        self.assertEqual(by["p92"]["status"], "UPSTREAM_EVIDENCE_READY")
        self.assertEqual(by["p94"]["status"], "UPSTREAM_EVIDENCE_READY")
        self.assertEqual(by["p91"]["status"], "READY_TO_MERGE")
        self.assertEqual(by["p89"]["status"], "READY_TO_MERGE")
        self.assertEqual(by["p88"]["status"], "READY_TO_MERGE")
        for sid in ("p87", "p20", "p90", "p93", "p95"):
            self.assertEqual(by[sid]["status"], "REMAINING", sid)
        ms = res["mapping_summary"]
        self.assertEqual(ms["baseline_total"], 12)
        self.assertEqual(sorted(ms["ready_to_merge"]), ["p88", "p91"])
        self.assertEqual(sorted(ms["upstream_evidence_ready"]), ["p16", "p28", "p86", "p92", "p94"])
        self.assertEqual(sorted(ms["remaining"]), ["p20", "p87", "p90", "p93", "p95"])
        # p88 parity caveat: 0/57 full-frame PASS (reference-only, does not close B03/B04/B15)
        self.assertFalse(by["p88"]["upstream_ready"] and False)
        self.assertTrue(by["p88"]["upstream_ready"])
        self.assertTrue(any("ORIGINAL_PARITY_GAP" in p["detail"] for p in by["p88"]["probes"] if not p["ok"]))
        self.assertEqual(by["p88"]["failed_caveat_probes"], ["p88 full-frame PASS > 0 (true screenshot parity closure)"])
        # p92 evidence probes all pass including CRLF-aware shader manifest + SHA256SUMS
        failed = [p["label"] for p in by["p92"]["probes"] if p["gate"] and not p["ok"]]
        self.assertEqual(failed, [])
        # p94 stale citation caveat detected
        self.assertEqual(len(by["p94"]["failed_caveat_probes"]), 1)
        self.assertTrue(by["p94"]["upstream_ready"])
        # p89 original gate=false is a caveat, not a gate
        self.assertIn("ORIGINAL_PARITY_GAP", " ".join(p["detail"] for p in by["p89"]["probes"] if not p["ok"]))
        self.assertTrue(by["p89"]["upstream_ready"])
        # divergence: p28 branch tree missing base paths, but branch does not delete files
        self.assertTrue(by["p28"]["divergent_from_base"])
        self.assertFalse(by["p28"]["branch_deletes_files"])
        self.assertGreater(by["p28"]["base_paths_missing_in_branch"], 0)
        self.assertIn("READY_TO_MERGE", md)

    def test_closure_and_truthful_blocked(self):
        rc, res, _ = self._run()
        ca = res["closure_audit"]
        self.assertEqual(ca["closed"], 0)
        self.assertEqual(ca["truthful_verdict"], "BLOCKED")
        self.assertFalse(ca["release_ready_claim_valid"])
        self.assertEqual(ca["truthfulness_violations"], [])
        self.assertFalse(res["pkg_v21"]["published"])
        self.assertEqual(res["pkg_v21"]["tag_state"], "absent")
        facts = res["facts"]
        self.assertTrue(facts["p92_elf_verified"])
        self.assertTrue(facts["p92_audit_pass"])
        self.assertTrue(facts["p91_entry_wired"])
        self.assertTrue(facts["p28_report_done"])
        # p94 stale host_build_tests.json citations keep B14 upstream evidence not ready
        self.assertFalse(facts["p94_docs_ready"])
        self.assertFalse(facts["p89_original_gate_true"])
        self.assertFalse(facts["p88_full_frame_pass"])
        self.assertFalse(facts["p93_pkg_published"])
        self.assertFalse(facts["p90_ready"])
        self.assertFalse(facts["strict_live_rc_zero"])
        self.assertFalse(facts["console_12_pass"])
        self.assertFalse(facts["p30_in_main"])
        self.assertFalse(facts["candidate_on_main"])
        # Upstream evidence ready ids: B06-B09 (p28/p91/p92) only
        self.assertEqual(sorted(res["release_blockers"]["upstream_evidence_ready_ids"]),
                         ["B06", "B07", "B08", "B09"])
        # Upstream readiness never closes gate rows: all 15 gate rows REMAINING
        self.assertTrue(all(r["gate_closure_status"] == "REMAINING" for r in res["release_blockers"]["rows"]))

    def test_negative_control_closed_while_gate_rc_nonzero(self):
        """Forged closure (CLOSED rows while release_gate rc=2) is flagged, verdict stays BLOCKED."""
        forged = self._refresh_doc(gate_rc=2, closed=15, rows_status={f"B{i:02d}": "CLOSED" for i in range(1, 16)})
        rc, res, _ = self._run(refresh=forged)
        self.assertEqual(rc, 2)
        ca = res["closure_audit"]
        self.assertEqual(ca["closed"], 15)
        self.assertEqual(ca["truthful_verdict"], "BLOCKED")
        self.assertFalse(ca["release_ready_claim_valid"])
        self.assertEqual(len(ca["truthfulness_violations"]), 15)
        self.assertTrue(any("B01 marked CLOSED while live release_gate rc=2" in v for v in ca["truthfulness_violations"]))

    def test_negative_control_release_ready_claim_without_exit_zero(self):
        forged = self._refresh_doc(gate_rc=3, closed=0, recommendation="RELEASE_READY", console=True)
        rc, res, _ = self._run(refresh=forged)
        ca = res["closure_audit"]
        self.assertEqual(ca["truthful_verdict"], "BLOCKED")
        self.assertTrue(any("signoff recommendation=RELEASE_READY" in v for v in ca["truthfulness_violations"]))

    def test_release_ready_only_with_exit0_15_closed_and_published_pkg(self):
        # publish tag to bare origin so tag probe succeeds
        git(self.repo, "tag", "ps4-fake-pkg-v2.1", self.base)
        git(self.repo, "push", "-q", "origin", "refs/tags/ps4-fake-pkg-v2.1")
        ready = self._refresh_doc(gate_rc=0, closed=15, strict_rc=0, console=True, recommendation="RELEASE_READY",
                                  rows_status={f"B{i:02d}": "CLOSED" for i in range(1, 16)})
        rc, res, _ = self._run(refresh=ready)
        ca = res["closure_audit"]
        self.assertTrue(res["pkg_v21"]["published"])
        self.assertEqual(ca["truthful_verdict"], "RELEASE_READY")
        self.assertTrue(ca["release_ready_claim_valid"])
        self.assertEqual(ca["truthfulness_violations"], [])
        # map still not clean because 11 baseline blockers remain -> exit 2
        self.assertEqual(rc, 2)
        self.assertFalse(res["map_clean"])

    def test_negative_control_tag_without_exit_zero_still_blocked(self):
        git(self.repo, "tag", "ps4-fake-pkg-v2.1", self.base)
        git(self.repo, "push", "-q", "origin", "refs/tags/ps4-fake-pkg-v2.1")
        doc = self._refresh_doc(gate_rc=2, closed=15, rows_status={f"B{i:02d}": "CLOSED" for i in range(1, 16)})
        rc, res, _ = self._run(refresh=doc)
        self.assertEqual(res["closure_audit"]["truthful_verdict"], "BLOCKED")
        self.assertFalse(res["closure_audit"]["release_ready_claim_valid"])

    def test_missing_refresh_and_baseline_graceful(self):
        bp = self.root / "nope1.json"
        rp = self.root / "nope2.json"
        out = self.root / "out2.json"
        rc = M.main(["--repo", str(self.repo), "--base-ref", "origin/agent-4/help-p95",
                     "--baseline-preflight", str(bp), "--refresh-preflight", str(rp),
                     "--json-out", str(out), "--quiet"])
        self.assertEqual(rc, 2)
        res = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(res["mapping_summary"]["baseline_total"], 12)
        self.assertEqual(res["closure_audit"]["source"], "unavailable")
        self.assertEqual(res["closure_audit"]["truthful_verdict"], "BLOCKED")


if __name__ == "__main__":
    unittest.main(verbosity=2)
