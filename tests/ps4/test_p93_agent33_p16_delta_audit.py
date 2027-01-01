"""Unit tests for tools/ps4/p93/agent33/audit_p16_delta_elf_exe_agent33.py.

Run: python -m unittest tests.ps4.test_p93_agent33_p16_delta_audit
(discovered from repo root; also runs standalone via unittest discover tests/ps4)
"""
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOL = ROOT / "tools" / "ps4" / "p93" / "agent33" / "audit_p16_delta_elf_exe_agent33.py"
spec = importlib.util.spec_from_file_location("agent33_audit", TOOL)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


class TestPredicateEmulation(unittest.TestCase):
    def test_all_three_match_on_critical_fixture_cases(self):
        for c in m.CRITICAL_FIXTURE_CASES:
            cost = 400 if c["rounds"] == 5 else 800
            for gate in (m.gate_exe, m.gate_elf_canon, m.gate_elf_fixed):
                self.assertIs(gate(c["win"], c["rounds"], cost, 1000, c["req"]), False,
                              (c["id"], gate.__name__))

    def test_fixed_and_canon_match_exe_on_critical_edges(self):
        cases = [
            (0, 5, 400, 1000, 10),        # true
            (4, 5, 400, 1000, 10),        # true (5+5=10)
            (5, 5, 400, 1000, 10),        # false (11 > 10)
            (0, 10, 800, 1000, 10),       # true
            (0, 5, 400, 399, 10),         # false coins<cost
            (-1, 5, 400, 1000, 10),       # false win=-1
            (-2, 5, 400, 1000, 10),       # false
            (0x80000000 - 0x100000000, 5, 400, 1000, 10),  # INT_MIN
            (0x7FFFFFFE, 5, 400, 1000, 0x7FFFFFFF),        # false sum 0x80000004 > req
            (0x7FFFFFFD, 1, 400, 1000, 0x7FFFFFFF),        # true (win+1+1 == 0x7FFFFFFF)
            (0x7FFFFFFF, 5, 400, 1000, 10),                # false (5 fixtures)
            (0, 0, 400, 1000, 10),                         # rounds 0
            (0, -1, 400, 1000, 10),                        # rounds -1
            (0, 5, 400, 1000, 0),                          # req 0
            (0, 5, 400, 1000, -1),                         # req -1
            (-0x80000000, 5, 400, 1000, 10),
            (0x7FFFFFFF, 0x7FFFFFFF, 0, 1, 100),
            (0x7FFFFFFE, 2, 0, 1, 0x7FFFFFFF),
            (0x40000000, 0x40000000, 0, 1, 0x7FFFFFFF),
        ]
        for win, rounds, cost, coins, req in cases:
            e = m.gate_exe(win, rounds, cost, coins, req)
            self.assertEqual(e, m.gate_elf_fixed(win, rounds, cost, coins, req),
                             ("fixed", win, rounds, cost, coins, req))
            self.assertEqual(e, m.gate_elf_canon(win, rounds, cost, coins, req),
                             ("canon", win, rounds, cost, coins, req))

    def test_known_truth_values(self):
        self.assertTrue(m.gate_exe(0, 5, 400, 1000, 10))
        self.assertFalse(m.gate_exe(5, 5, 400, 1000, 10))
        self.assertTrue(m.gate_exe(0x7FFFFFFD, 1, 0, 1, 0x7FFFFFFF))
        self.assertFalse(m.gate_exe(0x7FFFFFFE, 1, 0, 1, 0x7FFFFFFF))

    def test_grid_equivalence_small(self):
        wins = [-0x80000000, -1, 0, 1, 0x7FFFFFFD, 0x7FFFFFFE, 0x7FFFFFFF]
        rounds = [-1, 0, 1, 2, 5, 0x7FFFFFFF]
        reqs = [-1, 0, 1, 2, 10, 0x7FFFFFFF]
        for w in wins:
            for r in rounds:
                for q in reqs:
                    a = m.gate_exe(w, r, 0, 1, q)
                    self.assertEqual(a, m.gate_elf_fixed(w, r, 0, 1, q), (w, r, q))
                    self.assertEqual(a, m.gate_elf_canon(w, r, 0, 1, q), (w, r, q))

    def test_reverse_helpers(self):
        self.assertEqual(m.s32(0xFFFFFFFF), -1)
        self.assertEqual(m.s32(0x7FFFFFFF), 0x7FFFFFFF)
        self.assertEqual(m.s64(0xFFFFFFFFFFFFFFFF), -1)


class TestBytePatterns(unittest.TestCase):
    def test_snippets_distinct_and_wellformed(self):
        self.assertNotEqual(m.CANON_FOLDED_GATE_SNIPPET, m.FIXED_GATE_SNIPPET)
        self.assertEqual(len(m.CANON_FOLDED_GATE_SNIPPET), 34)
        self.assertEqual(len(m.FIXED_GATE_SNIPPET), 46)
        self.assertTrue(m.CANON_FOLDED_GATE_SNIPPET.endswith(bytes.fromhex("0f96c05dc3")))
        self.assertTrue(m.FIXED_GATE_SNIPPET.endswith(bytes.fromhex("0f96c05dc3")))
        # canonical folded form is the UNSIGNED setbe variant (0f 96 c0), not setle (0f 9e c0)
        self.assertIn(bytes.fromhex("0f96c0"), m.CANON_FOLDED_GATE_SNIPPET)
        self.assertNotIn(bytes.fromhex("0f9ec0"), m.CANON_FOLDED_GATE_SNIPPET)
        self.assertEqual(len(m.EXE_U10_GATE_BYTES), 0x2F)
        self.assertEqual(m.EXE_U10_GATE_BYTES[:3], bytes.fromhex("8b8774"))

    def test_pe_parser_rejects_non_pe(self):
        self.assertEqual(m.pe_rva_to_offset(b"notape", 0x1000), (None, 0))
        self.assertEqual(m.pe_rva_to_offset(b"", 0), (None, 0))

    def test_elf_parse_rejects_non_elf(self):
        with self.assertRaises(ValueError):
            m.elf_parse(b"MZ" + b"\0" * 64)


if __name__ == "__main__":
    unittest.main()
