"""Unit tests for agent-33 p95 helper p88 UI parity audit + bundle augmentation."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / "tools" / "ps4" / "p95" / "agent33"


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


audit_mod = load_module("p95_p88_audit_a33", TOOLS / "p95_p88_ui_parity_audit.py")
aug_mod = load_module("p95_p88_aug_a33", TOOLS / "add_p88_evidence_to_bundle.py")


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class P88AuditWiringTests(unittest.TestCase):
    def _make_bundle(self, root: Path):
        b = root / "bundle"
        b.mkdir()
        comps = {
            "schema": aug_mod.COMPONENTS_SCHEMA,
            "generated_utc": "2027-01-01T00:00:00Z",
            "components": [
                {"id": "parity_original", "status": "BLOCKED", "summary": "x",
                 "blockers": ["b"], "evidence": ["parity_audit_agent4.json"],
                 "details": {}},
                {"id": "host_build_tests", "status": "PASS", "summary": "x",
                 "blockers": [], "evidence": ["host.json"], "details": {}},
            ],
            "evidence_files": [],
        }
        files = []
        for name, text in (("parity_audit_agent4.json", '{"a":1}'),
                           ("host.json", '{"h":1}')):
            p = b / name
            p.write_text(text, encoding="utf-8")
            files.append({"path": name, "bytes": p.stat().st_size,
                          "sha256": sha(p.read_bytes())})
        comps["evidence_files"] = [dict(f) for f in files]
        (b / "components.json").write_text(json.dumps(comps, indent=2) + "\n",
                                           encoding="utf-8")
        (b / "evidence_manifest.json").write_text(json.dumps({
            "schema": aug_mod.MANIFEST_SCHEMA,
            "file_count": len(files), "files": files}, indent=2) + "\n",
            encoding="utf-8")
        return b

    def test_augment_adds_anchors_and_component_evidence(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            b = self._make_bundle(root)
            audit = root / "p88_ui_parity_audit.json"
            audit.write_text('{"schema":"dgps4.p95.p88-ui-parity-audit.v1"}',
                             encoding="utf-8")
            md = root / "p88_ui_parity_audit.md"
            md.write_text("# audit\n", encoding="utf-8")
            res = aug_mod.augment(b, [audit, md], "parity_original")
            self.assertEqual(res["manifest_file_count"], 4)
            comps = json.loads((b / "components.json").read_text(encoding="utf-8"))
            man = json.loads((b / "evidence_manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(man["file_count"], 4)
            paths = [f["path"] for f in man["files"]]
            self.assertIn("p88_ui_parity_audit.json", paths)
            self.assertIn("p88_ui_parity_audit.md", paths)
            self.assertEqual(sorted(paths), paths)
            parity = [c for c in comps["components"] if c["id"] == "parity_original"][0]
            ev = [e["path"] if isinstance(e, dict) else e for e in parity["evidence"]]
            self.assertIn("p88_ui_parity_audit.json", ev)
            self.assertNotIn("p88_ui_parity_audit.md", ev)
            entry = [e for e in parity["evidence"] if isinstance(e, dict)][0]
            self.assertEqual(entry["sha256"], sha((b / "p88_ui_parity_audit.json").read_bytes()))
            # status/blockers unchanged
            self.assertEqual(parity["status"], "BLOCKED")
            self.assertEqual(parity["blockers"], ["b"])

    def test_augment_idempotent(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            b = self._make_bundle(root)
            audit = root / "p88_ui_parity_audit.json"
            audit.write_text('{"x":1}', encoding="utf-8")
            aug_mod.augment(b, [audit], "parity_original")
            aug_mod.augment(b, [audit], "parity_original")
            comps = json.loads((b / "components.json").read_text(encoding="utf-8"))
            man = json.loads((b / "evidence_manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(man["file_count"], 3)
            parity = [c for c in comps["components"] if c["id"] == "parity_original"][0]
            self.assertEqual(len(parity["evidence"]), 2)

    def test_augment_rejects_missing_bundle(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            audit = root / "a.json"
            audit.write_text("{}", encoding="utf-8")
            with self.assertRaises(ValueError):
                aug_mod.augment(root, [audit], "parity_original")

    def test_wiring_detects_p88_audit(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            b = root / "analysis/release_gate/final"
            b.mkdir(parents=True)
            comps = {"components": [{"id": "parity_original", "status": "BLOCKED",
                                     "evidence": [{"path": "p88_ui_parity_audit.json",
                                                   "sha256": "00"}]}]}
            (b / "components.json").write_text(json.dumps(comps), encoding="utf-8")
            (b / "p88_ui_parity_audit.json").write_text(
                '{"title":"U+00D7 WB_Setting Ver.1.0.2"}', encoding="utf-8")
            w = audit_mod.audit_wiring(root, "analysis/release_gate/final")
            self.assertTrue(w["p88_parity_referenced_in_bundle"])
            self.assertTrue(w["p88_ui_parity_audit_in_bundle"])
            self.assertTrue(w["files_mentioning_p88_blockers"])
            self.assertEqual(w["notes"], [])

    def test_wiring_reports_gap_without_p88(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            b = root / "analysis/release_gate/final"
            b.mkdir(parents=True)
            (b / "components.json").write_text(json.dumps(
                {"components": [{"id": "parity_original", "evidence": ["a.json"]}]}),
                encoding="utf-8")
            w = audit_mod.audit_wiring(root, "analysis/release_gate/final")
            self.assertFalse(w["p88_parity_referenced_in_bundle"])
            self.assertEqual(len(w["notes"]), 2)

    def test_evidence_pins_extracted(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            d = root / "analysis/ui/runtime"
            d.mkdir(parents=True)
            parity = {
                "schema": "dgps4.p88_parity/1",
                "summary": {
                    "entries_total": 66, "entries_compared": 57,
                    "entries_no_port_scenario": 9,
                    "full_frame_pass_entries": [], "full_frame_fail_entries": ["x"] * 57,
                    "ui_near_match_entries": ["x"] * 4, "ui_residual_entries": ["x"] * 53,
                    "manifest_sha_checks": {"mismatched_entries": [],
                                            "missing_manifest_sha_entries": []},
                    "matte_mode_counts": {"three_clear_matte": 57},
                },
                "port_run": {"exe": {"sha256": audit_mod.PORT_EXE_SHA}},
            }
            (d / "p88_parity.json").write_text(json.dumps(parity), encoding="utf-8")
            ev = audit_mod.audit_evidence(root)
            p = ev["parity"]
            self.assertEqual(p["entries_total"], 66)
            self.assertEqual(p["entries_compared"], 57)
            self.assertEqual(p["full_frame_pass"], 0)
            self.assertEqual(p["full_frame_fail"], 57)
            self.assertEqual(p["ui_near_match"], 4)
            self.assertEqual(p["ui_residual"], 53)
            self.assertFalse(p["matches_pinned_sha256"])
            self.assertEqual(p["port_run"]["exe"]["sha256"], audit_mod.PORT_EXE_SHA)

    def test_explicit_blockers_cover_required_topics(self):
        text = json.dumps(audit_mod.P88_EXPLICIT_BLOCKERS)
        for token in ("U+00D7", "WB_Setting", "Disabled Continue", "Ver.1.0.2",
                      "full-frame"):
            self.assertIn(token, text)

    def test_augment_refreshes_components_json_manifest_entry(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            b = self._make_bundle(root)
            comp_path = b / "components.json"
            man_path = b / "evidence_manifest.json"
            man = json.loads(man_path.read_text(encoding="utf-8"))
            man["files"].append({"path": "components.json",
                                 "bytes": comp_path.stat().st_size,
                                 "sha256": sha(comp_path.read_bytes())})
            man["file_count"] = len(man["files"])
            man_path.write_text(json.dumps(man, indent=2) + "\n", encoding="utf-8")
            audit = root / "p88_ui_parity_audit.json"
            audit.write_text('{"z":1}', encoding="utf-8")
            aug_mod.augment(b, [audit], "parity_original")
            man2 = json.loads(man_path.read_text(encoding="utf-8"))
            ent = [e for e in man2["files"] if e["path"] == "components.json"][0]
            self.assertEqual(ent["sha256"], sha(comp_path.read_bytes()))
            self.assertEqual(ent["bytes"], comp_path.stat().st_size)
            for e in man2["files"]:
                fp = b / e["path"]
                self.assertEqual(e["sha256"], sha(fp.read_bytes()), e["path"])
                self.assertEqual(e["bytes"], fp.stat().st_size, e["path"])
            self.assertEqual(man2["file_count"], len(man2["files"]))
            # second run is idempotent and keeps the anchored hash consistent
            aug_mod.augment(b, [audit], "parity_original")
            man3 = json.loads(man_path.read_text(encoding="utf-8"))
            ent3 = [e for e in man3["files"] if e["path"] == "components.json"][0]
            self.assertEqual(ent3["sha256"], sha(comp_path.read_bytes()))
            self.assertEqual(len(man3["files"]), len(man2["files"]))

    def test_candidate_port_exe_mismatch_flagged(self):
        with tempfile.TemporaryDirectory() as td:
            exe = Path(td) / "dg_ui_real_flow_demo.exe"
            exe.write_bytes(b"candidate build exe")
            info = audit_mod.audit_candidate_port_exe(str(exe))
            self.assertTrue(info["present"])
            self.assertFalse(info["matches_pinned"])
            self.assertNotEqual(info["sha256"], audit_mod.PORT_EXE_SHA)
            self.assertIsNone(audit_mod.audit_candidate_port_exe(""))
            missing = audit_mod.audit_candidate_port_exe(str(Path(td) / "x.exe"))
            self.assertFalse(missing["present"])


if __name__ == "__main__":
    unittest.main()
