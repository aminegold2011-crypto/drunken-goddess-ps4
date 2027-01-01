#!/usr/bin/env python3
"""Tests for the p16 agent-52 generated-data literal-limit fix.

Context: MSVC cl 19.29/19.44 rejects a single narrow string-literal token
longer than 16,384 bytes with C2026.  gen_scoring_recovered_data.py used to
emit kLevelsJson (22,229 bytes payload) as one raw string literal, so the
MSVC Release build of dg_scoring failed at scoring_recovered_data.inc(12).
The generator now emits adjacent raw-string chunks and the audit tool
tools/gameplay/p16_agent52_literal_audit.py checks generated includes.

Run with stdlib unittest or pytest:
    python -m unittest tests/gameplay/test_p16_agent52_generated_data_literals.py -v
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
GEN_PATH = REPO_ROOT / "tools" / "gameplay" / "gen_scoring_recovered_data.py"
AUDIT_PATH = REPO_ROOT / "tools" / "gameplay" / "p16_agent52_literal_audit.py"
INC_PATH = REPO_ROOT / "src" / "gameplay" / "scoring_recovered_data.inc"
RAW_TOKEN_RE = re.compile(r'R"([A-Za-z_][A-Za-z0-9_]*)\((.*?)\)\1"', re.S)


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {name} from {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def extract_named_raw_chunks(text: str, name: str) -> list[str]:
    pattern = re.compile(
        rf"inline constexpr const char\* {re.escape(name)} =\s*(.*?);\n", re.S)
    match = pattern.search(text)
    if match is None:
        raise AssertionError(f"{name} literal not found")
    body = match.group(1)
    tokens = RAW_TOKEN_RE.findall(body)
    # Only raw literals (no other concatenated operands) are expected.
    remainder = RAW_TOKEN_RE.sub("", body).strip()
    if remainder:
        raise AssertionError(f"unexpected non-literal tokens in {name}: {remainder!r}")
    return [payload for _delim, payload in tokens]


class TestGeneratorChunking(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gen = load_module("p16_agent52_gen", GEN_PATH)

    def test_chunk_size_fits_msvc_limit(self):
        token_len = (len(self.gen.RAW_LITERAL_OPEN) + self.gen.MAX_RAW_CHUNK +
                     len(self.gen.RAW_LITERAL_CLOSE))
        self.assertEqual(self.gen.RAW_LITERAL_OPEN, 'R"DGJSON(')
        self.assertEqual(self.gen.RAW_LITERAL_CLOSE, ')DGJSON"')
        self.assertEqual(token_len, 12017)
        self.assertLessEqual(token_len, self.gen.MSVC_SINGLE_LITERAL_LIMIT)
        self.assertEqual(self.gen.MSVC_SINGLE_LITERAL_LIMIT, 16384)

    def test_raw_chunks_boundaries(self):
        chunk = self.gen.MAX_RAW_CHUNK
        self.assertEqual(self.gen.raw_chunks("abc"), ["abc"])
        self.assertEqual(self.gen.raw_chunks(""), [""])
        self.assertEqual(len(self.gen.raw_chunks("a" * chunk)), 1)
        self.assertEqual(len(self.gen.raw_chunks("a" * (chunk + 1))), 2)
        self.assertEqual(len(self.gen.raw_chunks("a" * (2 * chunk))), 2)
        self.assertEqual(len(self.gen.raw_chunks("a" * (2 * chunk + 1))), 3)
        payload = "".join(chr(33 + (i % 90)) for i in range(22229))
        chunks = self.gen.raw_chunks(payload)
        self.assertEqual(chunks, [payload[i:i + chunk]
                                  for i in range(0, len(payload), chunk)])
        self.assertEqual("".join(chunks), payload)
        self.assertLessEqual(max(len(c) for c in chunks), chunk)

    def test_raw_rejects_terminator_injection(self):
        with self.assertRaises(ValueError):
            self.gen.raw_chunks('prefix)DGJSON"suffix')

    def test_raw_rejects_payload_over_concatenated_limit(self):
        with self.assertRaises(ValueError):
            self.gen.raw_chunks("a" * (self.gen.MSVC_MAX_CONCATENATED_LITERAL + 1))

    def test_raw_single_literal_unchanged_format(self):
        emitted = self.gen.raw("kSmall", '{"a":1}')
        self.assertEqual(
            emitted,
            'inline constexpr const char* kSmall = R"DGJSON({"a":1})DGJSON";')

    def test_raw_multichunk_emits_adjacent_raw_literals(self):
        payload = json.dumps([{"i": i, "s": "x" * 40} for i in range(400)],
                             separators=(",", ":"))
        self.assertGreater(len(payload), self.gen.MAX_RAW_CHUNK)
        emitted = self.gen.raw("kBig", payload)
        lines = emitted.splitlines()
        self.assertEqual(lines[0], "inline constexpr const char* kBig =")
        self.assertTrue(lines[-1].endswith(')DGJSON";'))
        self.assertTrue(all('R"DGJSON(' in line and ')DGJSON"' in line
                            for line in lines[1:]))
        chunks = [m.group(2) for m in RAW_TOKEN_RE.finditer(emitted)]
        self.assertGreaterEqual(len(chunks), 2)
        self.assertEqual("".join(chunks), payload)
        for match in RAW_TOKEN_RE.finditer(emitted):
            self.assertLessEqual(len(match.group(0)), 16384)

    def test_validate_generated_boundary(self):
        self.gen.validate_generated("a" * 16384 + "\n")
        with self.assertRaises(ValueError):
            self.gen.validate_generated("a" * 16385 + "\n")

    def test_build_output_passes_validation(self):
        text = self.gen.build()
        self.gen.validate_generated(text)
        tokens = RAW_TOKEN_RE.findall(text)
        self.assertGreaterEqual(len(tokens), 14)
        for match in RAW_TOKEN_RE.finditer(text):
            self.assertLessEqual(len(match.group(0).encode("ascii")), 16384)
        self.assertTrue(all(len(line.encode("ascii")) <= 16384
                            for line in text.splitlines()))


class TestGeneratedScoringInclude(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gen = load_module("p16_agent52_gen_inc", GEN_PATH)
        cls.text = INC_PATH.read_text(encoding="utf-8")

    def test_generator_check_passes(self):
        proc = subprocess.run(
            [sys.executable, str(GEN_PATH), "--check"],
            cwd=str(REPO_ROOT), capture_output=True, text=True, check=False)
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
        self.assertIn("ok src\\gameplay\\scoring_recovered_data.inc", proc.stdout)

    def test_committed_include_matches_generator(self):
        self.assertEqual(self.text, self.gen.build())

    def test_klevels_json_is_split_and_payload_exact(self):
        chunks = extract_named_raw_chunks(self.text, "kLevelsJson")
        self.assertGreaterEqual(len(chunks), 2, "kLevelsJson must be chunked for MSVC")
        joined = "".join(chunks)
        expected = self.gen.dump(self.gen.m.normalize_game_levels(
            self.gen.m.load_game_levels(), self.gen.m.load_key_items()))
        self.assertEqual(joined, expected)
        self.assertEqual(len(joined), 22168)
        for chunk in chunks:
            self.assertLessEqual(len(chunk), self.gen.MAX_RAW_CHUNK)
        parsed = json.loads(joined)
        self.assertIsInstance(parsed, list)
        self.assertGreater(len(parsed), 0)

    def test_every_literal_and_line_under_msvc_limit(self):
        matches = list(RAW_TOKEN_RE.finditer(self.text))
        self.assertEqual(len(matches), 14)
        self.assertLessEqual(max(len(m.group(0).encode("ascii"))
                                 for m in matches), 16384)
        self.assertLessEqual(max(len(line.encode("ascii"))
                                 for line in self.text.splitlines()), 16384)

    def test_other_named_payloads_parse_as_json(self):
        names = [
            "kRowsJson", "kSkillsJson", "kLevelsJson", "kRuleAssetJson",
            "kRuleCdoDefaultsJson", "kDefaultModifiersJson",
            "kModifierFloatOffsetsJson", "kModifierRuleOffsetsJson",
            "kDefaultModifiersOffsetsJson", "kLevelParamDescriptorsJson",
            "kOverkillWidgetDefaultsJson", "kResultFlowJson",
            "kDataSourceSha256Json",
        ]
        for name in names:
            chunks = extract_named_raw_chunks(self.text, name)
            payload = "".join(chunks)
            json.loads(payload)  # must remain valid JSON after chunking
            for match in RAW_TOKEN_RE.finditer(
                    re.search(rf'const char\* {name} =\s*(.*?);\n',
                              self.text, re.S).group(1)):
                self.assertLessEqual(len(match.group(0)), 16384, name)


class TestLiteralAudit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.audit = load_module("p16_agent52_audit", AUDIT_PATH)

    def test_repo_generated_gameplay_includes_pass(self):
        report = self.audit.audit_paths(self.audit.default_targets(REPO_ROOT),
                                        REPO_ROOT)
        self.assertTrue(report["summary"]["all_ok"], report)
        # 7 gameplay *_data.inc files at the merged p95 candidate: the 6 at the
        # p16 owner head (the 5 audited by agent-52 plus
        # p16_agent12_fam_levels_data.inc merged after the original slice) plus
        # search_collection_data.inc merged by p95 (p16 search collection).
        self.assertEqual(report["summary"]["files"], 7)
        self.assertEqual(report["summary"]["violations"], 0)
        self.assertEqual(report["summary"]["max_raw_literal"], 12017)
        self.assertLessEqual(report["summary"]["max_line"], 16384)
        paths = {entry["path"] for entry in report["files"]}
        self.assertIn("src/gameplay/scoring_recovered_data.inc", paths)
        self.assertIn("src/gameplay/search_collection_data.inc", paths)

    def test_all_src_inc_files_within_limits(self):
        include_files = sorted((REPO_ROOT / "src").rglob("*.inc"))
        self.assertGreaterEqual(len(include_files), 7)
        report = self.audit.audit_paths(include_files, REPO_ROOT)
        self.assertTrue(report["summary"]["all_ok"], report)

    def test_synthetic_oversized_literal_is_flagged(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bad = root / "bad.inc"
            bad.write_text(
                'inline constexpr const char* kBad = R"DGJSON(' +
                "a" * 16400 + ')DGJSON";\n', encoding="ascii", newline="\n")
            report = self.audit.audit_paths([bad], root)
            self.assertFalse(report["summary"]["all_ok"])
            entry = report["files"][0]
            kinds = {v["kind"] for v in entry["violations"]}
            self.assertEqual(kinds, {"raw_literal", "line"})
            self.assertEqual(entry["max_raw_literal"], 16417)
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = self.audit.main(["--root", str(root), "--path", str(bad),
                                      "--check"])
            self.assertEqual(rc, 1)
            self.assertTrue(buf.getvalue().startswith("FAIL"))

    def test_synthetic_chunked_literal_passes(self):
        gen = load_module("p16_agent52_gen_tmp", GEN_PATH)
        emitted = gen.raw("kBig", "x" * 22229)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            good = root / "good.inc"
            good.write_text(emitted + "\n", encoding="ascii", newline="\n")
            report = self.audit.audit_paths([good], root)
            self.assertTrue(report["summary"]["all_ok"])
            entry = report["files"][0]
            self.assertEqual(entry["raw_literals"], 2)
            self.assertEqual(entry["max_raw_literal"], 12017)

    def test_missing_file_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            report = self.audit.audit_paths([root / "nope.inc"], root)
            self.assertFalse(report["summary"]["all_ok"])
            self.assertEqual(report["missing"], ["nope.inc"])

    def test_cli_json_is_canonical_and_deterministic(self):
        outputs = []
        for _ in range(2):
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = self.audit.main(["--root", str(REPO_ROOT), "--json"])
            self.assertEqual(rc, 0)
            outputs.append(buf.getvalue())
        self.assertEqual(outputs[0], outputs[1])
        data = json.loads(outputs[0])
        self.assertEqual(data["schema"], "p16_agent52_literal_audit/v1")
        self.assertEqual(data["limits"]["msvc_single_literal"], 16384)
        self.assertTrue(data["summary"]["all_ok"])
        self.assertEqual(data["summary"]["files"], 7)

    def test_cli_subprocess_check_passes(self):
        proc = subprocess.run(
            [sys.executable, str(AUDIT_PATH), "--check"],
            cwd=str(REPO_ROOT), capture_output=True, text=True, check=False)
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
        self.assertIn("PASS files=7", proc.stdout)
        self.assertIn("violations=0", proc.stdout)


if __name__ == "__main__":
    unittest.main()
