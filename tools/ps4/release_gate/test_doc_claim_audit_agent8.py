#!/usr/bin/env python3
"""Positive/negative tests for doc_claim_audit_agent8.py (p94 helper agent-8).

Covers the p94 slice:
  * archive detection for the historical wave-4 q08 appendix in
    docs/RELEASE_GAPS.md (legacy heading, planned superseded heading, HTML
    comment markers, historical blockquote fallback, no-archive default);
  * archive-aware STALE_RULES filtering (archived hits ignored, current
    wave-5 hits still flagged, other docs unaffected, marker end boundary);
  * 64-hex hash classification (archive/evidence hashes historical/artifact,
    repo matches still matched, random unknown hashes still unresolved,
    non-evidence file extensions ignored);
  * end-to-end CLI run on a synthetic fixture + byte-identical rerun.

Run:
  python -m unittest discover -s tools/ps4/release_gate -p "test_doc_claim_audit_agent8.py"
 or:
  python -m pytest -q tools/ps4/release_gate/test_doc_claim_audit_agent8.py
"""
from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import doc_claim_audit_agent8 as audit  # noqa: E402


def h(label: str) -> str:
    return hashlib.sha256(label.encode("utf-8")).hexdigest()


def write_file(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


class ArchiveDetectionTests(unittest.TestCase):
    def test_detects_legacy_appendix_heading_through_eof(self) -> None:
        text = "\n".join([
            "# Release readiness gap register - Wave-5 audit",
            "## 0. Wave-5 verdict",
            "current wave-5 content",
            "# Appendix - q08 historical release gap register (wave 4, 2026-12-29)",
            "historical q08 body",
        ])
        a = audit.detect_historical_archive(text)
        self.assertTrue(a["detected"])
        self.assertEqual(a["start_line"], 4)
        self.assertEqual(a["end_line"], 5)
        self.assertEqual(a["end"], "eof")
        self.assertEqual(a["heading_kind"], "appendix_heading")
        self.assertIn("appendix_heading", a["methods"])
        self.assertTrue(audit.in_historical_archive(a, 4))
        self.assertTrue(audit.in_historical_archive(a, 5))
        self.assertFalse(audit.in_historical_archive(a, 3))

    def test_detects_planned_superseded_heading(self) -> None:
        text = "\n".join([
            "current content",
            "## Appendix (historical wave-4 q08 audit, superseded)",
            "old content",
        ])
        a = audit.detect_historical_archive(text)
        self.assertTrue(a["detected"])
        self.assertEqual(a["start_line"], 2)
        self.assertEqual(a["end_line"], 3)
        self.assertEqual(a["end"], "eof")
        self.assertEqual(a["heading_kind"], "appendix_heading")

    def test_detects_html_comment_markers_with_explicit_end(self) -> None:
        text = "\n".join([
            "current content",
            "<!-- historical-wave4-q08-audit:start -->",
            "historical content",
            "<!-- historical-wave4-q08-audit:end -->",
            "current content after archive",
        ])
        a = audit.detect_historical_archive(text)
        self.assertTrue(a["detected"])
        self.assertEqual(a["start_line"], 2)
        self.assertEqual(a["end_line"], 4)
        self.assertEqual(a["end"], "html_comment")
        self.assertEqual(a["start_comment_line"], 2)
        self.assertEqual(a["end_comment_line"], 4)
        self.assertIn("html_comment_start", a["methods"])
        self.assertIn("html_comment_end", a["methods"])
        self.assertFalse(audit.in_historical_archive(a, 1))
        self.assertTrue(audit.in_historical_archive(a, 2))
        self.assertTrue(audit.in_historical_archive(a, 4))
        self.assertFalse(audit.in_historical_archive(a, 5))

    def test_comment_start_wins_over_later_heading(self) -> None:
        text = "\n".join([
            "current content",
            "<!-- historical-wave4-q08-audit:start -->",
            "# Appendix - q08 historical release gap register (wave 4, 2026-12-29)",
            "body",
            "<!-- historical-wave4-q08-audit:end -->",
        ])
        a = audit.detect_historical_archive(text)
        self.assertTrue(a["detected"])
        self.assertEqual(a["start_line"], 2)
        self.assertEqual(a["end_line"], 5)
        self.assertEqual(a["heading_line"], 3)
        self.assertIn("html_comment_start", a["methods"])
        self.assertIn("appendix_heading", a["methods"])

    def test_start_comment_without_end_runs_to_eof(self) -> None:
        text = "\n".join([
            "current content",
            "<!-- historical-wave4-q08-audit:start -->",
            "body line 1",
            "body line 2",
        ])
        a = audit.detect_historical_archive(text)
        self.assertTrue(a["detected"])
        self.assertEqual(a["start_line"], 2)
        self.assertEqual(a["end_line"], 4)
        self.assertEqual(a["end"], "eof")
        self.assertIsNone(a["end_comment_line"])

    def test_historical_blockquote_fallback(self) -> None:
        text = "\n".join([
            "current content",
            "> **HISTORICAL WAVE-4 AUDIT (task `q08`), retained for validator/evidence provenance.**",
            "old content",
        ])
        a = audit.detect_historical_archive(text)
        self.assertTrue(a["detected"])
        self.assertEqual(a["start_line"], 2)
        self.assertEqual(a["end_line"], 3)
        self.assertEqual(a["heading_kind"], "historical_blockquote")

    def test_no_archive_delimiters_is_not_detected(self) -> None:
        text = "\n".join([
            "# Release readiness gap register - Wave-5 audit",
            "## 1. No appendix marker in this document",
            "mentions appendix in prose only",
        ])
        a = audit.detect_historical_archive(text)
        self.assertFalse(a["detected"])
        self.assertIsNone(a["start_line"])
        self.assertIsNone(a["end_line"])
        self.assertEqual(a["methods"], [])
        self.assertFalse(audit.in_historical_archive(a, 1))
        self.assertFalse(audit.in_historical_archive(a, 3))


class StaleClaimsArchiveTests(unittest.TestCase):
    CLEANROOM_LINE = (
        "This is the final feature-by-feature gap audit of the clean-room PS4 port."
    )
    BASE_COMMIT_LINE = (
        "> **Base tree:** `origin/main` @ `c8edad6d8d31fed35eca24fefcb8597af090f761`"
    )

    def test_stale_rules_inside_archive_are_ignored(self) -> None:
        text = "\n".join([
            "# Release readiness gap register - Wave-5 audit",
            "## 0. Wave-5 verdict",
            "current wave-5 section has no stale wording",
            "## Appendix (historical wave-4 q08 audit, superseded)",
            self.CLEANROOM_LINE,
            self.BASE_COMMIT_LINE,
        ])
        res = audit.audit_stale_claims({"docs/RELEASE_GAPS.md": text}, "deadbeef", 0, None)
        self.assertEqual(res["total_hits"], 0)
        self.assertEqual(res["by_severity"], {"high": 0, "medium": 0, "low": 0})
        self.assertEqual(res["archived_hits_ignored_total"], 2)
        self.assertEqual(res["archived_hits_by_severity"]["high"], 2)
        self.assertEqual(
            {h["rule"] for h in res["archived_hits_ignored"]},
            {"GAPS-CLEANROOM-AUDIT", "GAPS-BASE-COMMIT"},
        )
        self.assertTrue(res["historical_archive"]["detected"])

    def test_stale_rule_in_current_wave5_section_still_flagged(self) -> None:
        text = "\n".join([
            "# Release readiness gap register - Wave-5 audit",
            "## 0. Wave-5 verdict",
            self.CLEANROOM_LINE,
            "# Appendix - q08 historical release gap register (wave 4, 2026-12-29)",
            self.CLEANROOM_LINE,
            self.BASE_COMMIT_LINE,
        ])
        res = audit.audit_stale_claims({"docs/RELEASE_GAPS.md": text}, "deadbeef", 0, None)
        self.assertEqual(res["total_hits"], 1)
        hit = res["hits"][0]
        self.assertEqual(hit["rule"], "GAPS-CLEANROOM-AUDIT")
        self.assertEqual(hit["doc"], "docs/RELEASE_GAPS.md")
        self.assertEqual(hit["line"], 3)
        self.assertEqual(hit["severity"], "high")
        self.assertEqual(res["by_severity"]["high"], 1)
        self.assertEqual(res["archived_hits_ignored_total"], 2)
        self.assertEqual(
            sorted(h["line"] for h in res["archived_hits_ignored"]), [5, 6]
        )

    def test_html_marker_boundaries_ignore_only_inside_markers(self) -> None:
        text = "\n".join([
            self.CLEANROOM_LINE,
            "<!-- historical-wave4-q08-audit:start -->",
            self.CLEANROOM_LINE,
            "<!-- historical-wave4-q08-audit:end -->",
            self.CLEANROOM_LINE,
        ])
        res = audit.audit_stale_claims({"docs/RELEASE_GAPS.md": text}, "deadbeef", 0, None)
        self.assertEqual(res["total_hits"], 2)
        self.assertEqual(sorted(h["line"] for h in res["hits"]), [1, 5])
        self.assertEqual(res["archived_hits_ignored_total"], 1)
        self.assertEqual(res["archived_hits_ignored"][0]["line"], 3)

    def test_stale_rules_in_other_docs_are_unaffected(self) -> None:
        texts = {
            "docs/RELEASE_GAPS.md": "\n".join([
                "# Release readiness gap register - Wave-5 audit",
                "## Appendix (historical wave-4 q08 audit, superseded)",
                self.CLEANROOM_LINE,
            ]),
            "docs/ps4/packaging.md": "A packaging pipeline for our clean-room port lives here.",
        }
        res = audit.audit_stale_claims(texts, "deadbeef", 0, None)
        self.assertEqual(res["total_hits"], 1)
        self.assertEqual(res["hits"][0]["doc"], "docs/ps4/packaging.md")
        self.assertEqual(res["hits"][0]["rule"], "PKG-CLEANROOM-PORT")
        self.assertEqual(res["archived_hits_ignored_total"], 1)


class HashClassificationTests(unittest.TestCase):
    def setUp(self) -> None:
        self._td = tempfile.TemporaryDirectory(prefix="p94_doc_audit_hash_")
        self.root = Path(self._td.name)
        self.h_wave5 = h("wave5-json-hash")
        self.h_final_json = h("final-json-hash")
        self.h_final_txt = h("final-txt-hash")
        self.h_final_md = h("final-md-hash")
        self.h_ignored_ext = h("final-ignored-extension")
        self.h_repo = h("tracked-repo-file")
        self.h_unknown = h("random-unknown")
        self.h_archive_only = h("archive-only")
        write_file(
            self.root / "analysis/release_gaps_wave5.json",
            json.dumps({"schema": "fixture", "sha256": self.h_wave5}) + "\n",
        )
        final = self.root / "analysis/release_gate/final"
        write_file(final / "evidence.json", json.dumps({"sha256": self.h_final_json}) + "\n")
        write_file(final / "evidence.txt", f"artifact {self.h_final_txt}\n")
        write_file(final / "notes.md", f"| artifact | `{self.h_final_md}` |\n")
        write_file(final / "ignored.bin", f"{self.h_ignored_ext}\n")

    def tearDown(self) -> None:
        self._td.cleanup()

    def test_evidence_and_archive_hashes_classified_unknown_unresolved(self) -> None:
        lines = [
            "# Release readiness gap register - Wave-5 audit",
            f"wave5 evidence hash {self.h_wave5}",
            f"final json hash {self.h_final_json}",
            f"final txt hash {self.h_final_txt}",
            f"final md hash {self.h_final_md}",
            f"final ignored bin hash {self.h_ignored_ext}",
            f"repo file hash {self.h_repo}",
            f"random unknown hash {self.h_unknown}",
            f"archive-only hash cited as current artifact {self.h_archive_only}",
            "<!-- historical-wave4-q08-audit:start -->",
            f"old archive unknown {self.h_archive_only}",
            "<!-- historical-wave4-q08-audit:end -->",
        ]
        texts = {"docs/RELEASE_GAPS.md": "\n".join(lines) + "\n"}
        index = {self.h_repo: [{"path": "some/tracked/file.bin", "bytes": 123}]}
        res = audit.audit_hashes(self.root, texts, index)

        by_key = {
            (o["doc"], o["line"], o["sha256"]): o for o in res["occurrences"]
        }

        def occ(line: int, sha: str) -> dict:
            return by_key[("docs/RELEASE_GAPS.md", line, sha)]

        self.assertEqual(
            occ(2, self.h_wave5)["status"], "historical_artifact_hash"
        )
        self.assertEqual(
            occ(2, self.h_wave5)["historical_sources"],
            ["analysis/release_gaps_wave5.json"],
        )
        for line, sha in (
            (3, self.h_final_json),
            (4, self.h_final_txt),
            (5, self.h_final_md),
        ):
            o = occ(line, sha)
            self.assertEqual(o["status"], "historical_artifact_hash")
            self.assertEqual(o["historical_sources"], ["analysis/release_gate/final"])

        self.assertEqual(
            occ(6, self.h_ignored_ext)["status"], "unresolved_not_in_tree"
        )
        self.assertEqual(occ(7, self.h_repo)["status"], "matches_repo_file")
        self.assertEqual(occ(7, self.h_repo)["matches"], ["some/tracked/file.bin"])
        self.assertEqual(occ(8, self.h_unknown)["status"], "unresolved_not_in_tree")
        self.assertEqual(
            occ(9, self.h_archive_only)["status"], "historical_artifact_hash"
        )
        self.assertEqual(
            occ(9, self.h_archive_only)["historical_sources"], ["historical_archive"]
        )
        self.assertEqual(
            occ(11, self.h_archive_only)["status"], "historical_archive_hash"
        )
        self.assertEqual(
            occ(11, self.h_archive_only)["historical_sources"], ["historical_archive"]
        )

        unresolved = res["unresolved_not_in_tree"]
        self.assertEqual(len(unresolved), 2)
        self.assertEqual(
            {(u["line"], u["sha256"]) for u in unresolved},
            {(6, self.h_ignored_ext), (8, self.h_unknown)},
        )
        self.assertEqual(res["by_status"]["historical_artifact_hash"], 5)
        self.assertEqual(res["by_status"]["historical_archive_hash"], 1)
        self.assertEqual(res["by_status"]["matches_repo_file"], 1)
        self.assertEqual(res["by_status"]["unresolved_not_in_tree"], 2)
        self.assertEqual(res["listed_doc_occurrences"], 9)

        meta = res["historical_hash_corpus"]
        self.assertTrue(meta["wave5_json"]["present"])
        self.assertEqual(meta["wave5_json"]["hashes_unique"], 1)
        self.assertEqual(meta["final_evidence"]["files_scanned"], 3)
        self.assertNotIn("ignored.bin", meta["final_evidence"]["files"])
        self.assertEqual(meta["final_evidence"]["hashes_unique"], 3)
        self.assertEqual(meta["archive"]["hashes_unique"], 1)
        self.assertEqual(meta["combined_unique_hashes"], 5)
        self.assertTrue(res["historical_archive"]["detected"])
        self.assertEqual(res["historical_archive"]["start_line"], 10)
        self.assertEqual(res["historical_archive"]["end_line"], 12)

    def test_heading_archive_classifies_inside_and_keeps_unknown_unresolved(self) -> None:
        old_hash = h("old-archive-heading-hash")
        unknown = h("unknown-outside-heading-archive")
        lines = [
            f"current line cites unknown {unknown}",
            "# Appendix - q08 historical release gap register (wave 4, 2026-12-29)",
            f"historical line cites {old_hash}",
        ]
        res = audit.audit_hashes(
            self.root, {"docs/RELEASE_GAPS.md": "\n".join(lines) + "\n"}, {}
        )
        self.assertTrue(res["historical_archive"]["detected"])
        self.assertEqual(res["historical_archive"]["start_line"], 2)
        self.assertEqual(res["historical_archive"]["end"], "eof")
        self.assertEqual(res["by_status"], {
            "historical_archive_hash": 1,
            "unresolved_not_in_tree": 1,
        })
        self.assertEqual(
            res["unresolved_not_in_tree"][0]["sha256"], unknown
        )
        self.assertEqual(
            res["unresolved_not_in_tree"][0]["line"], 1
        )
        self.assertEqual(res["occurrences"][1]["sha256"], old_hash)
        self.assertEqual(res["occurrences"][1]["status"], "historical_archive_hash")

    def test_without_archive_marker_random_hash_stays_unresolved(self) -> None:
        with tempfile.TemporaryDirectory(prefix="p94_doc_audit_empty_") as td:
            root = Path(td)
            unknown = h("no-archive-random")
            texts = {"README.md": f"random hash {unknown}\n"}
            res = audit.audit_hashes(root, texts, {})
            self.assertFalse(res["historical_archive"]["detected"])
            self.assertEqual(res["by_status"], {"unresolved_not_in_tree": 1})
            self.assertEqual(res["unresolved_not_in_tree"][0]["sha256"], unknown)
            self.assertEqual(res["historical_hash_corpus"]["combined_unique_hashes"], 0)


class CliFixtureTests(unittest.TestCase):
    def test_cli_end_to_end_and_byte_identical_rerun(self) -> None:
        with tempfile.TemporaryDirectory(prefix="p94_doc_audit_cli_") as td:
            root = Path(td)
            ev_hash = h("cli-wave5-evidence")
            unknown = h("cli-random-unknown")
            write_file(
                root / "analysis/release_gaps_wave5.json",
                json.dumps({"sha256": ev_hash}) + "\n",
            )
            gaps = "\n".join([
                "# Release readiness gap register - Wave-5 audit",
                f"current cites artifact {ev_hash} and unknown {unknown}",
                "## Appendix (historical wave-4 q08 audit, superseded)",
                "This is the final feature-by-feature gap audit of the clean-room PS4 port.",
                "> **Base tree:** `origin/main` @ `c8edad6d8d31fed35eca24fefcb8597af090f761`",
            ]) + "\n"
            write_file(root / "docs/RELEASE_GAPS.md", gaps)

            out1 = root / "out1.json"
            out2 = root / "out2.json"
            rc1 = audit.main(["--repo-root", str(root), "--out", str(out1), "--quiet"])
            rc2 = audit.main(["--repo-root", str(root), "--out", str(out2), "--quiet"])
            self.assertEqual(rc1, 0)
            self.assertEqual(rc2, 0)
            self.assertEqual(out1.read_bytes(), out2.read_bytes())

            data = json.loads(out1.read_text(encoding="utf-8"))
            s = data["summary"]
            self.assertTrue(s["release_gaps_historical_archive_detected"])
            self.assertEqual(s["release_gaps_historical_archive_range"], [3, 5])
            self.assertEqual(s["stale_claim_archived_hits_ignored"], 2)
            self.assertEqual(s["stale_claim_hits"], 0)
            self.assertEqual(s["doc_64hex_historical_archive"], 0)
            self.assertEqual(s["doc_64hex_historical_artifact"], 1)
            self.assertEqual(s["doc_64hex_unresolved"], 1)
            self.assertFalse(s["checks"]["no_unresolved_64hex_hashes"])
            statuses = {
                (o["line"], o["sha256"]): o["status"]
                for o in data["hash_occurrences"]
            }
            self.assertEqual(
                statuses[(2, ev_hash)], "historical_artifact_hash"
            )
            self.assertEqual(
                statuses[(2, unknown)], "unresolved_not_in_tree"
            )
            self.assertEqual(
                {h["rule"] for h in data["stale_claims"]["archived_hits_ignored"]},
                {"GAPS-CLEANROOM-AUDIT", "GAPS-BASE-COMMIT"},
            )

            rc_strict = audit.main([
                "--repo-root", str(root), "--out", str(root / "strict.json"),
                "--strict", "--quiet",
            ])
            self.assertEqual(rc_strict, 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
