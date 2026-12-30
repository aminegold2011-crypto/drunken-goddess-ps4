#!/usr/bin/env python3
"""Unit tests for the p95 agent-34 original-golden parity closure auditor."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = REPO_ROOT / "tools" / "ps4" / "release_gate" / "p95_parity_closure_agent34.py"


def load_module():
    spec = importlib.util.spec_from_file_location("p95_parity_closure_agent34", TOOL)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


M = load_module()


def make_trace(path: Path, records) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = "\n".join(json.dumps(r, sort_keys=True) for r in records) + "\n"
    path.write_bytes(text.encode("utf-8"))


def make_fixture_tree(root: Path, *, claim: str = "BLOCKED") -> dict:
    gdir = root / "tools/parity/goldens"
    grel = "originals/p49/p49.boot_title.jsonl"
    records = [
        {
            "type": "header",
            "schema": M.GOLDEN_SCHEMA,
            "source": "original",
            "original_exe_sha256": M.EXE_SHA256_PIN,
            "screens": ["boot", "title"],
        },
        {"type": "state", "screen": "boot", "tick": 1},
        {"type": "input", "device": "keyboard", "key": "Enter", "tick": 2},
        {"type": "state", "screen": "title", "tick": 3},
        {"type": "screenshot", "tick": 4, "path": "shot.png"},
    ]
    golden_file = gdir / grel
    make_trace(golden_file, records)
    raw = root / "raw/trace.jsonl"
    raw.parent.mkdir(parents=True, exist_ok=True)
    raw.write_bytes(golden_file.read_bytes())
    (root / "raw/manifest.json").write_text("{}\n", encoding="utf-8")
    manifest = {
        "schema": "dg-parity-golden-index",
        "version": 1,
        "entries": [
            {
                "id": "p49.boot_title",
                "scenario": "p49_boot_title",
                "path": grel,
                "source": "original",
                "provenance": "selftest",
                "screens": ["boot", "title"],
                "sha256": M.sha256_file(golden_file),
                "bytes": golden_file.stat().st_size,
                "records": len(records),
                "tolerance_profile": "exact",
                "gate": False,
                "gate_reason": "reference-only selftest",
                "capture": {
                    "exe_sha256": M.EXE_SHA256_PIN,
                    "source_trace": "raw/trace.jsonl",
                    "trace_sha256": M.sha256_file(raw),
                    "source_manifest": "raw/manifest.json",
                },
            }
        ],
    }
    man_path = gdir / "manifest.json"
    man_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    ev_dir = root / "analysis/release_gate/final"
    ev_dir.mkdir(parents=True, exist_ok=True)
    comp = {
        "schema": "dgps4.release-gate.components.v1",
        "components": [
            {
                "id": "parity_original",
                "status": claim,
                "summary": "test parity component",
                "blockers": ["original-vs-port parity not demonstrated"],
                "evidence": [],
            }
        ],
    }
    comp_path = ev_dir / "components.json"
    comp_path.write_text(json.dumps(comp, indent=2), encoding="utf-8")
    (ev_dir / "evidence_manifest.json").write_text(
        json.dumps(
            {
                "schema": "dgps4.p85.evidence-manifest.v1",
                "files": [
                    {
                        "path": "components.json",
                        "bytes": comp_path.stat().st_size,
                        "sha256": M.sha256_file(comp_path),
                    }
                ],
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    return {"manifest": manifest, "golden": golden_file, "raw": raw}


class TestPureEvaluators(unittest.TestCase):
    def test_claim_supported_matrix(self):
        self.assertTrue(M.evaluate_claim("BLOCKED", False)["supported"])
        self.assertTrue(M.evaluate_claim("FAIL", False)["supported"])
        self.assertEqual(
            M.evaluate_claim("PASS", False)["code"], "UNSUPPORTED_PARITY_PASS"
        )
        self.assertTrue(M.evaluate_claim("PASS", True)["supported"])
        self.assertEqual(
            M.evaluate_claim("BLOCKED", True)["code"], "STALE_BLOCKED_CLAIM"
        )
        self.assertFalse(M.evaluate_claim("", False)["supported"])
        self.assertEqual(
            M.evaluate_claim("UNKNOWN", False)["code"], "UNKNOWN_COMPONENT_STATUS"
        )

    def test_truth_requires_gated_originals_and_passing_frames(self):
        t = M.compute_parity_truth(
            originals_count=1,
            original_gated=1,
            original_reference_only_ids=[],
            exact_diffs=[{"pass": True}],
            runtime_diffs=[{"pass": True}],
            semantic_pairs=[{"semantic_match": True}],
            missing_port_screens=[],
            original_screenshots=1,
            port_screenshots=1,
            frame_pairs=1,
            frame_pairs_passed=1,
        )
        self.assertTrue(t["parity_demonstrated"])
        self.assertEqual(t["expected_component_status"], "PASS")

    def test_truth_reference_only_and_zero_frames_blocked(self):
        t = M.compute_parity_truth(
            originals_count=3,
            original_gated=0,
            original_reference_only_ids=["a", "b", "c"],
            exact_diffs=[{"pass": False}] * 6,
            runtime_diffs=[{"pass": False}] * 6,
            semantic_pairs=[{"semantic_match": False}] * 6,
            missing_port_screens=["search"],
            original_screenshots=66,
            port_screenshots=0,
            frame_pairs=57,
            frame_pairs_passed=0,
        )
        self.assertFalse(t["parity_demonstrated"])
        self.assertEqual(t["expected_component_status"], "BLOCKED")
        self.assertTrue(any("reference-only" in b for b in t["blockers"]))
        self.assertTrue(any("frame pairs" in b and "0/57" in b for b in t["blockers"]))

    def test_truth_missing_port_screens_blocks(self):
        t = M.compute_parity_truth(
            originals_count=1,
            original_gated=1,
            original_reference_only_ids=[],
            exact_diffs=[{"pass": True}],
            runtime_diffs=[{"pass": True}],
            semantic_pairs=[{"semantic_match": True}],
            missing_port_screens=["result"],
            original_screenshots=1,
            port_screenshots=1,
            frame_pairs=1,
            frame_pairs_passed=1,
        )
        self.assertFalse(t["trace_parity_demonstrated"])
        self.assertFalse(t["parity_demonstrated"])

    def test_closure_states(self):
        b0 = M.parity_blocker_closure(
            originals_count=0, provenance_ok=False, p14_present=False, frame_pairs=0
        )
        self.assertEqual(b0["closed_count"], 0)
        self.assertEqual(
            b0["B01_original_goldens_and_frame_pairs"]["status"], "REMAINING"
        )
        bp = M.parity_blocker_closure(
            originals_count=3, provenance_ok=True, p14_present=True, frame_pairs=0
        )
        self.assertEqual(bp["closed_count"], 1)
        self.assertEqual(
            bp["B01_original_goldens_and_frame_pairs"]["status"], "PARTIAL"
        )
        self.assertEqual(
            bp["B02_p14_tooling_in_tree_and_original_cache"]["status"], "CLOSED"
        )
        bf = M.parity_blocker_closure(
            originals_count=3,
            provenance_ok=True,
            p14_present=True,
            frame_pairs=3,
            frame_pairs_passed=3,
        )
        self.assertEqual(bf["closed_count"], 2)
        bff = M.parity_blocker_closure(
            originals_count=3,
            provenance_ok=True,
            p14_present=True,
            frame_pairs=57,
            frame_pairs_passed=0,
        )
        self.assertEqual(bff["closed_count"], 1)

    def test_parse_p88_parity(self):
        data = {
            "entries": [
                {"full_frame": {"verdict": "FAIL"}},
                {"full_frame": {"verdict": "PASS"}},
                {"full_frame": {"verdict": "FAIL"}},
                {"full_frame": {}},
            ]
        }
        info = M.parse_p88_parity_evidence(data)
        self.assertIsNotNone(info)
        self.assertEqual(info["entries_total"], 4)
        self.assertEqual(info["compared"], 3)
        self.assertEqual(info["full_frame_pass"], 1)
        self.assertEqual(info["verdict_counts"], {"FAIL": 2, "PASS": 1})
        self.assertIsNone(M.parse_p88_parity_evidence({"entries": []}))

    def test_doc_claims(self):
        scan = M.scan_doc_claims(
            {
                "good.md": "original parity NOT demonstrated (0/6); ORIGINAL_PARITY_GAP\n",
                "bad.md": "original parity PASS demonstrated in release\n",
                "negated.md": "original parity not PASS; synthetic only fixtures pass\n",
                "other.md": "p14 parity gate PASS on 6 synthetic fixtures only\n",
            }
        )
        self.assertEqual(
            [x["file"] for x in scan["strict_original_parity_pass_claims"]],
            ["bad.md"],
        )
        self.assertTrue(
            all(x["file"] != "good.md" for x in scan["possible_parity_pass_claims"])
        )

    def test_selftest_cli(self):
        res = subprocess.run(
            [sys.executable, str(TOOL), "--selftest"],
            capture_output=True,
            text=True,
            timeout=120,
        )
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertIn("SELFTEST", res.stdout)


class TestTreeAudit(unittest.TestCase):
    def test_manifest_valid_and_tamper_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fx = make_fixture_tree(root)
            vm = M.verify_manifest(root)
            self.assertTrue(vm["ok"], vm["errors"])
            self.assertEqual(len(vm["original_entries"]), 1)
            self.assertEqual(vm["original_gated"], 0)
            self.assertEqual(vm["original_reference_only"], ["p49.boot_title"])
            prov = vm["original_entries"][0]["provenance"]
            self.assertTrue(prov["ok"], prov)
            # tamper golden bytes
            with fx["golden"].open("ab") as fh:
                fh.write(b"\n")
            vm2 = M.verify_manifest(root)
            self.assertFalse(vm2["ok"])
            self.assertTrue(any("sha256 mismatch" in e for e in vm2["errors"]))
            # tamper raw capture provenance
            fx2 = make_fixture_tree(Path(tmp) / "b")
            fx2["raw"].write_text("{}\n", encoding="utf-8")
            vm3 = M.verify_manifest(Path(tmp) / "b")
            self.assertFalse(vm3["ok"])
            self.assertTrue(any("source_trace sha256" in e for e in vm3["errors"]))

    def test_manifest_exe_pin_and_gate_reason(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fx = make_fixture_tree(root)
            man_path = root / "tools/parity/goldens/manifest.json"
            man = json.loads(man_path.read_text(encoding="utf-8"))
            man["entries"][0]["capture"]["exe_sha256"] = "0" * 64
            man["entries"][0]["gate_reason"] = ""
            man_path.write_text(json.dumps(man), encoding="utf-8")
            vm = M.verify_manifest(root)
            self.assertFalse(vm["ok"])
            joined = "\n".join(vm["errors"])
            self.assertIn("pinned shipping exe", joined)
            self.assertIn("gate=false original entry missing gate_reason", joined)

    def test_audit_truthful_blocked_exits_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_fixture_tree(root, claim="BLOCKED")
            res = M.audit(root)
            self.assertEqual(res["summary"]["expected_parity_component_status"], "BLOCKED")
            self.assertEqual(res["summary"]["evidence_claim_code"], "CLAIM_SUPPORTED_TRUTHFUL_BLOCKED")
            self.assertEqual(res["summary"]["exit_code"], 0)
            self.assertFalse(res["summary"]["parity_demonstrated"])
            self.assertEqual(res["summary"]["originals_count"], 1)
            self.assertEqual(res["summary"]["original_records"], 5)

    def test_audit_fake_pass_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_fixture_tree(root, claim="PASS")
            res = M.audit(root)
            self.assertEqual(res["summary"]["evidence_claim_code"], "UNSUPPORTED_PARITY_PASS")
            self.assertFalse(res["summary"]["evidence_claim_supported"])
            self.assertEqual(res["summary"]["exit_code"], 1)

    def test_audit_detects_stale_zero_original_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_fixture_tree(root, claim="BLOCKED")
            ev_dir = root / "analysis/release_gate/final"
            stale = ev_dir / "parity_placeholder_evidence.json"
            stale.write_text(
                json.dumps(
                    {
                        "p14_golden_trace_parity": {
                            "golden_manifest": {
                                "sha256": "deadbeef",
                                "entries": 6,
                                "sources": {"original": 0, "synthetic": 6},
                            }
                        }
                    }
                ),
                encoding="utf-8",
            )
            comp_path = ev_dir / "components.json"
            comp = json.loads(comp_path.read_text(encoding="utf-8"))
            comp["components"][0]["evidence"] = [
                {"path": "parity_placeholder_evidence.json", "sha256": M.sha256_file(stale)}
            ]
            comp["components"][0]["summary"] = (
                "parity gate PASS with 0 original goldens, only synthetic fixtures"
            )
            comp_path.write_text(json.dumps(comp), encoding="utf-8")
            evm = ev_dir / "evidence_manifest.json"
            evm.write_text(
                json.dumps(
                    {
                        "files": [
                            {
                                "path": "parity_placeholder_evidence.json",
                                "bytes": stale.stat().st_size,
                                "sha256": M.sha256_file(stale),
                            },
                            {
                                "path": "components.json",
                                "bytes": comp_path.stat().st_size,
                                "sha256": M.sha256_file(comp_path),
                            },
                        ]
                    }
                ),
                encoding="utf-8",
            )
            res = M.audit(root)
            self.assertGreaterEqual(len(res["summary"]["stale_evidence"]), 1)
            self.assertEqual(res["summary"]["stale_evidence"], res["evidence_bundle"]["stale_evidence"])
            self.assertEqual(res["summary"]["exit_code"], 0)

    def test_audit_p88_frame_pairs_do_not_close_b01(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_fixture_tree(root, claim="BLOCKED")
            p88 = root / "analysis/ui/runtime/p88_parity.json"
            p88.parent.mkdir(parents=True, exist_ok=True)
            p88.write_text(
                json.dumps(
                    {
                        "entries": [
                            {"id": "a", "full_frame": {"verdict": "FAIL"}},
                            {"id": "b", "full_frame": {"verdict": "PASS"}},
                        ]
                    }
                ),
                encoding="utf-8",
            )
            res = M.audit(root)
            self.assertEqual(res["summary"]["real_frame_pairs"], 2)
            self.assertEqual(res["summary"]["real_frame_pairs_passed"], 1)
            self.assertEqual(res["summary"]["frame_pair_verdicts"], {"FAIL": 1, "PASS": 1})
            self.assertFalse(res["summary"]["parity_demonstrated"])
            self.assertEqual(
                res["blocker_closure"]["B01_original_goldens_and_frame_pairs"]["status"],
                "PARTIAL",
            )
            self.assertEqual(
                res["blocker_closure"]["B02_p14_tooling_in_tree_and_original_cache"]["status"],
                "PARTIAL",
            )
            self.assertEqual(res["blocker_closure"]["closed_count"], 0)
            self.assertTrue(
                any("full-frame PASS" in b for b in res["summary"]["parity_blockers"])
            )

    def test_discover_port_traces_and_diff(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fx = make_fixture_tree(root)
            # Copy the real p14 run_parity.py tool so diff/validate can execute.
            src = REPO_ROOT / "tools" / "parity"
            if not (src / "run_parity.py").is_file():
                self.skipTest("p14 parity tooling not available in this checkout")
            dst = root / "tools" / "parity"
            for item in src.iterdir():
                if item.is_file() and item.suffix == ".py":
                    (dst / item.name).parent.mkdir(parents=True, exist_ok=True)
                    (dst / item.name).write_bytes(item.read_bytes())
            # Port trace: same screens/keys but missing screenshot record.
            port = root / "analysis/parity/port_trace.jsonl"
            make_trace(
                port,
                [
                    {
                        "type": "header",
                        "schema": M.GOLDEN_SCHEMA,
                        "source": "port",
                        "screens": ["boot", "title"],
                    },
                    {"type": "state", "screen": "boot", "tick": 1},
                    {"type": "input", "device": "keyboard", "key": "Enter", "tick": 2},
                    {"type": "state", "screen": "title", "tick": 3},
                ],
            )
            found = M.discover_port_traces(root)
            self.assertEqual(found, ["analysis/parity/port_trace.jsonl"])
            res = M.audit(root)
            self.assertEqual(res["summary"]["port_traces_evaluated"], 1)
            self.assertEqual(res["summary"]["semantic_total"], 1)
            self.assertEqual(res["summary"]["semantic_matches"], 0)
            pair = res["comparison"]["semantic_pairs"][0]
            self.assertTrue(pair["state_screen_sequence_equal"])
            self.assertTrue(pair["input_key_sequence_equal"])
            self.assertTrue(pair["screens_covered"])
            self.assertFalse(pair["screenshot_count_equal"])
            self.assertFalse(res["summary"]["parity_demonstrated"])


if __name__ == "__main__":
    unittest.main()
