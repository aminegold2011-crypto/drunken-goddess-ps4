"""Unit test for tools/ui/agent43_preconstruct_audit.py (p18 helper, agent-43).

Run with:
  python -m unittest tests.ui.test_agent43_preconstruct_audit
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TOOL = REPO / "tools" / "ui" / "agent43_preconstruct_audit.py"
COMMITTED = REPO / "analysis" / "ui" / "runtime" / "p18_agent43_preconstruct_evidence.json"


class Agent43PreconstructAuditTests(unittest.TestCase):
    def test_audit_checks_pass_and_match_committed_evidence(self) -> None:
        with tempfile.TemporaryDirectory(prefix="p18-agent43-audit-") as tmp:
            out = Path(tmp) / "evidence.json"
            proc = subprocess.run(
                [sys.executable, str(TOOL), "--check", "--out", str(out)],
                cwd=REPO,
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
            generated = json.loads(out.read_text(encoding="utf-8"))
        committed = json.loads(COMMITTED.read_text(encoding="utf-8"))
        self.assertEqual(generated, committed)
        self.assertTrue(generated["checks_passed"])
        self.assertEqual(len(generated["size_override_templates"]), 5)
        self.assertEqual(
            generated["embedded_instances"]["class_default_reliant_instances"], 25
        )
        self.assertEqual(
            len(generated["embedded_instances"]["class_default_reliant_assets"]), 11
        )
        operate = generated["operate_guide_item"]
        self.assertEqual(operate["target_node"], "HorizontalBox_22/TextBlock_54")
        self.assertEqual(operate["class_default_text"]["text"], "選択")
        self.assertEqual(len(operate["instances"]), 3)


if __name__ == "__main__":
    unittest.main()
