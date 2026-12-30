#!/usr/bin/env python3
"""Tests for tools/text/loc_compile.py and tools/text/loc_coverage.py.

Run from the repository root:
    python -m unittest discover -s tests/text -p "test_*.py" -v
"""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
TOOLS_TEXT = REPO_ROOT / "tools" / "text"
FIXTURES = HERE / "fixtures"
DATA_TEXT = REPO_ROOT / "data" / "text"

if str(TOOLS_TEXT) not in sys.path:
    sys.path.insert(0, str(TOOLS_TEXT))

import loc_compile  # noqa: E402
import loc_coverage  # noqa: E402


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_text(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="")
    return path


def write_json(path: Path, obj) -> Path:
    return write_text(path, json.dumps(obj, ensure_ascii=False, indent=2))


def run_cli(main_fn, argv):
    out = io.StringIO()
    err = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main_fn(argv)
    return code, out.getvalue(), err.getvalue()


class TempDirTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="dg_loc_compile_")
        self.tmp = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()


class StrictJsonAndSchemaTests(TempDirTest):
    def test_strict_json_rejects_duplicates_constants_and_bad_utf8(self):
        with self.assertRaisesRegex(loc_compile.CompileProblem, "duplicate JSON object key"):
            loc_compile.parse_json_strict(b'{"a": 1, "a": 2}', "dup")
        with self.assertRaisesRegex(loc_compile.CompileProblem, "invalid JSON constant"):
            loc_compile.parse_json_strict(b'{"a": NaN}', "nan")
        with self.assertRaisesRegex(loc_compile.CompileProblem, "invalid JSON constant"):
            loc_compile.parse_json_strict(b'{"a": Infinity}', "inf")
        with self.assertRaisesRegex(loc_compile.CompileProblem, "not valid UTF-8"):
            loc_compile.parse_json_strict(b"\xff\xfe", "badutf8")
        with self.assertRaisesRegex(loc_compile.CompileProblem, "invalid JSON"):
            loc_compile.parse_json_strict(b"{", "truncated")

    def test_canonical_validation_errors(self):
        base = {
            "format": "dg-loc",
            "version": 1,
            "default_language": "en",
            "languages": ["en", "fr"],
            "entries": {"UI.A": {"en": "Hello", "fr": "Bonjour"}},
        }
        table = loc_compile.parse_canonical_object(base)
        self.assertEqual(table.languages(), ["en", "fr"])

        def expect(obj, needle):
            with self.assertRaisesRegex(loc_compile.CompileProblem, needle):
                loc_compile.parse_canonical_object(obj, "test")

        bad = dict(base, extra=1)
        expect(bad, "unknown top-level field")
        bad = dict(base)
        del bad["entries"]
        expect(bad, "missing required field")
        expect(dict(base, format="dg-loc-compact"), "field 'format'")
        expect(dict(base, version=2), "field 'version'")
        expect(dict(base, version=True), "field 'version'")
        expect(dict(base, default_language="ja"), "not listed in 'languages'")
        expect(dict(base, languages=["en", "EN"]), "duplicate language")
        expect(
            dict(base, entries={"bad key ": {"en": "x"}}), "leading/trailing whitespace"
        )
        expect(dict(base, entries={"UI.A": {"en": 5}}), "expected a string")
        expect(dict(base, entries={"UI.A": {"de": "x"}}), "not listed in 'languages'")
        expect(
            dict(base, entries={"UI.A": {"en": "\ud800"}}), "not valid UTF-8/Unicode"
        )
        # Fallback validation errors.
        expect(dict(base, fallback={"fr": ["fr"]}), "references itself")
        expect(dict(base, fallback={"fr": ["en", "en"]}), "lists 'en' twice")
        expect(dict(base, fallback={"de": ["en"]}), "is not in languages")
        expect(dict(base, fallback={"fr": ["de"]}), "is not in languages")
        expect(dict(base, fallback={"fr": ["en"], "en": ["fr"]}), "creates a cycle")
        expect(dict(base, fallback={"fr": "en"}), "must be an array")
        # Valid fallback parses and preserves order.
        ok = loc_compile.parse_canonical_object(dict(base, fallback={"fr": ["en"]}))
        self.assertEqual(ok.fallbacks, {"fr": ["en"]})
        self.assertEqual(ok.languages(), ["en", "fr"])

    def test_compact_validation_and_roundtrip(self):
        obj = {
            "format": "dg-loc-compact",
            "version": 1,
            "default_language": "en",
            "languages": ["en", "fr", "ja"],
            "fallback": {"fr": ["en"]},
            "strings": ["", "Start", "開始", "Hello"],
            "entries": {
                "UI.ALLMISSING": [-1, -1, -1],
                "UI.EMPTY": [0, -1, -1],
                "UI.START": [1, -1, 2],
                "UI.HELLO": [3, -1, -1],
            },
        }
        table = loc_compile.parse_compact_object(obj)
        self.assertEqual(table.entries["UI.ALLMISSING"], {})
        self.assertEqual(table.entries["UI.EMPTY"], {"en": ""})
        self.assertEqual(table.entries["UI.START"], {"en": "Start", "ja": "開始"})
        self.assertEqual(table.languages(), ["en", "fr", "ja"])

        compact = loc_compile.render_compact(table)
        canonical = loc_compile.render_canonical(table)
        reparsed_c = loc_compile.parse_compact_object(loc_compile.parse_json_strict(compact.encode("utf-8"), "c"))
        reparsed_j = loc_compile.parse_canonical_object(loc_compile.parse_json_strict(canonical.encode("utf-8"), "j"))
        self.assertEqual(reparsed_c.entries, table.entries)
        self.assertEqual(reparsed_j.entries, table.entries)
        self.assertEqual(reparsed_j.fallbacks, table.fallbacks)
        self.assertEqual(loc_compile.render_compact(reparsed_c), compact)
        self.assertEqual(loc_compile.render_canonical(reparsed_j), canonical)
        self.assertIn('"UI.EMPTY": [0, -1, -1]', compact)
        self.assertIn('"UI.ALLMISSING": [-1, -1, -1]', compact)
        self.assertIn('"UI.HELLO": [1, -1, -1]', compact)
        self.assertIn('"UI.START": [2, -1, 3]', compact)
        self.assertIn(
            '"strings": [\n    "",\n    "Hello",\n    "Start",\n    "開始"\n  ]',
            compact,
        )

        base = {
            "format": "dg-loc-compact",
            "version": 1,
            "default_language": "en",
            "languages": ["en"],
            "strings": ["x"],
            "entries": {"K": [0]},
        }

        def expect(mutated, needle):
            with self.assertRaisesRegex(loc_compile.CompileProblem, needle):
                loc_compile.parse_compact_object(mutated, "bad")

        expect(dict(base, format="dg-loc"), "field 'format'")
        expect(dict(base, version=2), "field 'version'")
        missing = dict(base)
        del missing["strings"]
        expect(missing, "missing required field")
        expect(dict(base, default_language="ja"), "not listed in 'languages'")
        expect(dict(base, languages=["en", "EN"]), "duplicate language")
        expect(dict(base, strings="x"), "must be an array")
        expect(dict(base, strings=[1]), "must contain only strings")
        expect(dict(base, entries={"K": [0, 0]}), "indices but 'languages' has 1")
        expect(dict(base, entries={"K": [True]}), "integer string-pool indices")
        expect(dict(base, entries={"K": ["0"]}), "integer string-pool indices")
        expect(dict(base, entries={"K": [0.5]}), "integer string-pool indices")
        expect(dict(base, entries={"K": [1]}), "out of range")
        expect(dict(base, entries={"K": [-2]}), "out of range")
        expect(dict(base, entries={"K": [0]}, extra=1), "unknown top-level field")
        expect(dict(base, entries={"K": [0]}, fallback={"en": ["en"]}), "references itself")
        expect(
            dict(base, entries={"K": [0]}, fallback={"fr": ["en"]}),
            "is not in languages",
        )

    def test_placeholder_scanner_matches_runtime_grammar(self):
        scan = loc_compile.scan_placeholders(
            "Hello {name}, {0}/{1} and {{literal}} { name }"
        )
        self.assertEqual(scan["errors"], [])
        self.assertEqual(scan["occurrences"], 4)
        self.assertEqual(scan["placeholders"], ["{0}", "{1}", "{name}"])

        escaped = loc_compile.scan_placeholders("Literal {{braces}} and }} only")
        self.assertEqual(escaped["errors"], [])
        self.assertEqual(escaped["occurrences"], 0)
        self.assertEqual(escaped["placeholders"], [])

        def first_error(text, needle):
            result = loc_compile.scan_placeholders(text)
            self.assertTrue(result["errors"], text)
            self.assertIn(needle, result["errors"][0])
            return result

        first_error("open {name", "unclosed or nested placeholder starting at byte offset 5")
        first_error("empty {}", "empty placeholder at byte offset 6")
        first_error("{01}", "invalid positional placeholder {01}")
        first_error("{1bad}", "invalid placeholder name {1bad}")
        first_error("tail }", "unmatched '}' at byte offset 5")
        # Multibyte prefix: byte offset is 3 for a 3-byte UTF-8 character.
        first_error("あ{bad!}", "byte offset 3")
        first_error("あ{名前}", "invalid placeholder name")
        first_error("a {b {c}}", "unclosed or nested")

    def test_placeholder_audit_matches_cpp_and_cli_gate(self):
        canonical = {
            "format": "dg-loc",
            "version": 1,
            "default_language": "en",
            "languages": ["en", "fr", "ja"],
            "entries": {
                "UI.A": {
                    "en": "Hi {name} {1}",
                    "fr": "Salut {name}",
                    "ja": "こんにちは {name} {0}",
                },
                "UI.B": {"en": "No placeholders", "fr": "Aucun"},
                "UI.C": {"en": "Broken {", "fr": "Casse {", "ja": "壊れ {"},
            },
        }
        table = loc_compile.parse_canonical_object(canonical)
        audit = loc_compile.audit_placeholders(table)
        self.assertFalse(audit["ok"])
        self.assertEqual(audit["keys_checked"], 3)
        self.assertEqual(audit["values_checked"], 8)
        self.assertEqual(audit["keys_with_placeholders"], 1)
        self.assertEqual(audit["placeholder_occurrences"], 5)
        self.assertEqual(audit["syntax_error_count"], 3)
        self.assertEqual(audit["mismatch_count"], 2)
        self.assertEqual(len(audit["issues"]), 5)
        first = audit["issues"][0]
        self.assertEqual((first["key"], first["language"], first["kind"]), ("UI.A", "fr", "mismatch"))
        self.assertIn('differs from reference language "en"', first["message"])
        self.assertIn("{1}, {name}", first["message"])
        second = audit["issues"][1]
        self.assertEqual((second["key"], second["language"]), ("UI.A", "ja"))
        self.assertIn("{0}, {name}", second["message"])
        self.assertEqual(
            [(i["key"], i["language"], i["kind"]) for i in audit["issues"][2:]],
            [("UI.C", "en", "syntax"), ("UI.C", "fr", "syntax"), ("UI.C", "ja", "syntax")],
        )
        self.assertIn("byte offset 7", audit["issues"][2]["message"])
        self.assertIn("byte offset 6", audit["issues"][3]["message"])
        self.assertIn("byte offset 7", audit["issues"][4]["message"])

        source = write_json(self.tmp / "issues.json", canonical)
        compact_out = self.tmp / "issues.compact.json"
        manifest_out = self.tmp / "issues.manifest.json"
        code, out, err = run_cli(
            loc_compile.main,
            [str(source), "--compact-out", str(compact_out), "--manifest-out", str(manifest_out)],
        )
        self.assertEqual(code, 1)
        self.assertIn("placeholder mismatch", err)
        self.assertFalse(compact_out.exists())
        self.assertFalse(manifest_out.exists())

        code, out, err = run_cli(
            loc_compile.main,
            [
                str(source),
                "--allow-placeholder-issues",
                "--compact-out",
                str(compact_out),
                "--manifest-out",
                str(manifest_out),
            ],
        )
        self.assertEqual(code, 0, err)
        self.assertTrue(compact_out.exists())
        manifest = json.loads(manifest_out.read_text(encoding="utf-8"))
        self.assertEqual(manifest["placeholder_audit"]["mismatch_count"], 2)
        self.assertEqual(manifest["placeholder_audit"]["syntax_error_count"], 3)
        self.assertEqual(len(manifest["placeholder_audit"]["issues"]), 5)


class CompileTests(TempDirTest):
    def test_fixture_compile_byte_parity_and_verify(self):
        source = FIXTURES / "extracted_sample.json"
        loaded = loc_compile.load_source(source)
        self.assertEqual(loaded.source_format, "long-json")
        self.assertEqual(len(loaded.table.entries), 5)
        self.assertEqual(
            loc_compile.render_canonical(loaded.table),
            (FIXTURES / "sample.loc.json").read_text(encoding="utf-8"),
        )
        self.assertEqual(
            loc_compile.render_compact(loaded.table),
            (FIXTURES / "sample.loc.compact.json").read_text(encoding="utf-8"),
        )

        out1 = self.tmp / "run1"
        out2 = self.tmp / "run2"
        for out in (out1, out2):
            code, stdout, stderr = run_cli(
                loc_compile.main,
                [
                    str(source),
                    "--compact-out",
                    str(out / "sample.compact.json"),
                    "--canonical-out",
                    str(out / "sample.loc.json"),
                    "--manifest-out",
                    str(out / "sample.manifest.json"),
                ],
            )
            self.assertEqual(code, 0, stderr)
            self.assertIn("subset_keys=5 languages=5 values=13 strings=13", stdout)
        for name in ("sample.compact.json", "sample.loc.json", "sample.manifest.json"):
            self.assertEqual((out1 / name).read_bytes(), (out2 / name).read_bytes(), name)
        self.assertEqual(
            (out1 / "sample.compact.json").read_bytes(),
            (FIXTURES / "sample.loc.compact.json").read_bytes(),
        )
        self.assertEqual(
            (out1 / "sample.loc.json").read_bytes(),
            (FIXTURES / "sample.loc.json").read_bytes(),
        )
        manifest = json.loads((out1 / "sample.manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["schema"], "dg.loc-manifest/1")
        self.assertEqual(manifest["source"]["stats"]["keys"], 5)
        self.assertEqual(manifest["source"]["stats"]["values"], 13)
        self.assertEqual(manifest["source"]["languages"], ["en", "fr", "ja", "ko", "zh-Hans"])
        self.assertEqual(manifest["subset"]["stats"]["keys"], 5)
        self.assertEqual(manifest["subset"]["stats"]["values"], 13)
        self.assertEqual(manifest["output"]["bytes"], 821)
        self.assertEqual(manifest["output"]["strings"], 13)
        self.assertEqual(
            manifest["output"]["sha256"], sha256_file(out1 / "sample.compact.json")
        )
        self.assertEqual(
            manifest["output"]["canonical"]["sha256"],
            sha256_file(out1 / "sample.loc.json"),
        )
        self.assertEqual(manifest["placeholder_audit"]["syntax_error_count"], 0)
        self.assertEqual(manifest["placeholder_audit"]["mismatch_count"], 0)
        self.assertEqual(manifest["placeholder_audit"]["keys_with_placeholders"], 2)
        self.assertEqual(manifest["placeholder_audit"]["placeholder_occurrences"], 9)

        code, stdout, stderr = run_cli(
            loc_compile.main,
            [
                "--verify",
                "--compact-out",
                str(out1 / "sample.compact.json"),
                "--manifest-out",
                str(out1 / "sample.manifest.json"),
            ],
        )
        self.assertEqual(code, 0, stderr)
        self.assertIn("verified:", stdout)
        # Tampered output must fail verification.
        tampered = self.tmp / "tampered.compact.json"
        tampered.write_bytes((out1 / "sample.compact.json").read_bytes() + b"\n")
        code, stdout, stderr = run_cli(
            loc_compile.main,
            [
                "--verify",
                "--compact-out",
                str(tampered),
                "--manifest-out",
                str(out1 / "sample.manifest.json"),
            ],
        )
        self.assertEqual(code, 1)
        self.assertIn("compact byte size", stderr)

    def test_csv_and_canonical_inputs_and_keys_file(self):
        csv_path = write_text(
            self.tmp / "long.csv",
            "namespace,key,lang,text\n"
            "UI,START,en,\"Hello, world\"\n"
            "UI,START,ja,こんにちは\n"
            "UI,NOTE,fr,\"ligne 1\nligne 2\"\n",
        )
        loaded = loc_compile.load_source(csv_path)
        self.assertEqual(loaded.source_format, "long-csv")
        self.assertEqual(loaded.table.entries["UI.START"], {"en": "Hello, world", "ja": "こんにちは"})
        self.assertEqual(loaded.table.entries["UI.NOTE"], {"fr": "ligne 1\nligne 2"})
        self.assertEqual(loaded.table.languages(), ["en", "fr", "ja"])

        canonical_out = self.tmp / "from_csv.canonical.json"
        manifest_out = self.tmp / "from_csv.manifest.json"
        code, stdout, stderr = run_cli(
            loc_compile.main,
            [str(csv_path), "--canonical-out", str(canonical_out), "--manifest-out", str(manifest_out)],
        )
        self.assertEqual(code, 0, stderr)
        canonical_bytes = canonical_out.read_bytes()
        canonical_obj = loc_compile.parse_json_strict(canonical_bytes, "canonical")
        # Canonical JSON from CSV can be ingested again.
        again = loc_compile.load_source(canonical_out)
        self.assertEqual(again.source_format, "dg-loc")
        self.assertEqual(again.table.entries, loaded.table.entries)

        keys_path = self.tmp / "keys.txt"
        write_text(keys_path, "# only one key\n\nUI.START\n")
        compact_out = self.tmp / "subset.compact.json"
        code, stdout, stderr = run_cli(
            loc_compile.main,
            [
                str(canonical_out),
                "--keys-file",
                str(keys_path),
                "--compact-out",
                str(compact_out),
            ],
        )
        self.assertEqual(code, 0, stderr)
        subset = loc_compile.parse_compact_object(
            loc_compile.parse_json_strict(compact_out.read_bytes(), "subset")
        )
        self.assertEqual(list(subset.entries), ["UI.START"])
        self.assertEqual(subset.languages(), ["en", "fr", "ja"])

        json_keys = self.tmp / "keys.json"
        write_json(json_keys, ["UI.NOTE"])
        code, stdout, stderr = run_cli(
            loc_compile.main,
            [str(canonical_out), "--keys-file", str(json_keys), "--compact-out", str(self.tmp / "j.json")],
        )
        self.assertEqual(code, 0, stderr)
        # Unknown / duplicate keys and profile+keys-file combinations fail.
        bad_keys = self.tmp / "bad_keys.txt"
        write_text(bad_keys, "UI.MISSING\n")
        code, stdout, stderr = run_cli(
            loc_compile.main,
            [str(canonical_out), "--keys-file", str(bad_keys), "--compact-out", str(self.tmp / "x.json")],
        )
        self.assertEqual(code, 1)
        self.assertIn("not present in table", stderr)
        write_text(bad_keys, "UI.START\nUI.START\n")
        code, stdout, stderr = run_cli(
            loc_compile.main,
            [str(canonical_out), "--keys-file", str(bad_keys), "--compact-out", str(self.tmp / "x.json")],
        )
        self.assertEqual(code, 1)
        self.assertIn("duplicate keys", stderr)
        code, stdout, stderr = run_cli(
            loc_compile.main,
            [
                str(canonical_out),
                "--profile",
                "r05-v1",
                "--keys-file",
                str(keys_path),
                "--compact-out",
                str(self.tmp / "x.json"),
            ],
        )
        self.assertEqual(code, 1)
        self.assertIn("cannot be combined", stderr)
        self.assertIsInstance(canonical_obj, dict)

    def test_r05_v1_profile_selection_rules_deterministic(self):
        entries = {
            "DEMO_LAST.DEMO_LAST_EXPLANATION": {"en": "End of demo."},
            "SYS_05BTN_LNG.SYS_05BTN_LNG_000": {"en": "English"},
            "SYS_05BTN_LNG.SYS_05BTN_LNG_010": {"en": "日本語"},
            "SYS_STARTUP.SYS_STARTUP_000": {"en": "Pact sealed."},
            "SYS_VERSION.SYS_VERSION_000": {"en": "Ver.1.0.2"},
            "SYS_VERSION.SYS_VERSION_DEMO_000": {"en": "DEMO "},
            "X.NL": {"en": "line1\nline2"},
            "X.PCT": {"en": "30% chance"},
            "X.PLACE": {"en": "Value: {0}"},
            "X.QUOTE": {"en": 'say "hi"'},
            "X.TRAIL": {"en": "trailing "},
            "Y.SHORT": {"en": "b"},
            "Y.LONGER": {"en": "a much longer translation"},
        }
        table = loc_compile.parse_canonical_object(
            {
                "format": "dg-loc",
                "version": 1,
                "default_language": "en",
                "languages": ["en"],
                "entries": entries,
            }
        )
        table_map = {
            "DEMO_LAST_EXPLANATION": "DEMO",
            "SYS_STARTUP_000": "System",
            "SYS_VERSION_000": "System",
            "SYS_VERSION_DEMO_000": "System",
            "SYS_05BTN_LNG_000": "UI",
            "SYS_05BTN_LNG_010": "UI",
            "PLACE": "Extra",
            "NL": "Extra",
            "PCT": "Extra",
            "QUOTE": "Extra",
            "TRAIL": "Extra",
            "SHORT": "TableY",
            "LONGER": "TableY",
        }
        subset, info = loc_compile.select_subset(table, "r05-v1", table_map=table_map)
        selected = info["selected_keys"]
        self.assertEqual(info["profile"], "r05-v1")
        self.assertEqual(info["grouping"], "b13 localization_map key_index.table")
        self.assertEqual(info["groups"], 5)
        for required in (
            "DEMO_LAST.DEMO_LAST_EXPLANATION",
            "SYS_STARTUP.SYS_STARTUP_000",
            "SYS_VERSION.SYS_VERSION_000",
            "SYS_VERSION.SYS_VERSION_DEMO_000",
            "SYS_05BTN_LNG.SYS_05BTN_LNG_000",
            "SYS_05BTN_LNG.SYS_05BTN_LNG_010",
            "X.PLACE",
            "X.TRAIL",
            "X.QUOTE",
            "X.NL",
            "X.PCT",
        ):
            self.assertIn(required, selected)
        # TableY is the only unrepresented source table; shortest key wins.
        self.assertEqual(info["representative_keys"], {"TableY": "Y.SHORT"})
        self.assertEqual(selected, sorted(selected))
        self.assertEqual(len(selected), 12)
        self.assertEqual(sorted(subset.entries), selected)
        self.assertEqual(subset.languages(), ["en"])
        # Deterministic across calls and fallback grouping without table map.
        subset2, info2 = loc_compile.select_subset(table, "r05-v1", table_map=table_map)
        self.assertEqual(subset2.entries, subset.entries)
        self.assertEqual(info2, info)
        _, info_ns = loc_compile.select_subset(table, "r05-v1")
        self.assertEqual(info_ns["grouping"], "key namespace prefix")
        # DEMO_LAST, SYS_05BTN_LNG, SYS_STARTUP, SYS_VERSION, X, Y.
        self.assertEqual(info_ns["groups"], 6)
        # Anchor keys are checked only when present; absent anchors are reported.
        small = loc_compile.parse_canonical_object(
            {
                "format": "dg-loc",
                "version": 1,
                "default_language": "en",
                "languages": ["en"],
                "entries": {"ONLY.KEY": {"en": "x"}},
            }
        )
        _, small_info = loc_compile.select_subset(small, "r05-v1")
        self.assertEqual(small_info["anchors_present"], [])
        self.assertEqual(len(small_info["anchors_missing"]), 4)
        self.assertEqual(small_info["selected_keys"], ["ONLY.KEY"])


class CoverageTests(TempDirTest):
    def test_interval_helpers_and_errors(self):
        intervals = loc_coverage.merge_intervals([0x41, 0x42, 0x44, 0x10, 0x43])
        self.assertEqual(intervals, [(0x10, 0x10), (0x41, 0x44)])
        encoded = loc_coverage.encode_intervals(intervals)
        self.assertEqual(encoded, "10,41..44")
        self.assertEqual(loc_coverage.decode_ranges(encoded), {0x10, 0x41, 0x42, 0x43, 0x44})
        self.assertEqual(loc_coverage.decode_ranges(""), set())
        for bad in ("41,", ",41", "41..", "..41", "41..44..45", "zz", "44,41", "41..44,44"):
            with self.subTest(bad=bad):
                with self.assertRaises(loc_coverage.CoverageProblem):
                    loc_coverage.decode_ranges(bad)
        with self.assertRaises(loc_coverage.CoverageProblem):
            loc_coverage.decode_ranges("110000")
        self.assertEqual(
            loc_coverage.parse_fonts_audit_ranges(
                ["U+0041", "U+0042..U+0043", "U+0044..0045"], "x"
            ),
            {0x41, 0x42, 0x43, 0x44, 0x45},
        )
        for bad in (["0041"], ["U+0044..U+0041"], ["U+110000"], [5]):
            with self.assertRaises(loc_coverage.CoverageProblem):
                loc_coverage.parse_fonts_audit_ranges(bad, "x")

    def test_synthetic_cmap_generation_and_coverage_gaps(self):
        font_manifest = {
            "faces": {
                "f1": {"stem": "F1", "sha256": "aa", "cmap_codepoints": 27},
                "f2": {"stem": "F2", "sha256": "bb", "cmap_codepoints": 1},
            },
            "stacks": {
                "main": {
                    "default": [{"face": "f1"}, {"face": "f2"}],
                    "ja": [{"face": "f2"}, {"face": "f1"}],
                },
                "heading": {
                    "default": [{"face": "f2"}],
                    "ja": [{"face": "f2"}],
                },
            },
            "languages": [
                {"id": "en", "table_code": "en", "stack_key": "default"},
                {"id": "ja", "table_code": "ja", "stack_key": "ja"},
            ],
        }
        fonts_audit = {
            "fonts": [
                {
                    "file_name": "F1.ttf",
                    "sha256": {"font_data": "aa"},
                    "cmap": {"ranges": ["U+000A", "U+0041..U+005A"], "codepoint_count": 27},
                },
                {
                    "file_name": "F2.ttf",
                    "sha256": {"font_data": "bb"},
                    "cmap": {"ranges": ["U+6F22"], "codepoint_count": 1},
                },
            ]
        }
        manifest = loc_coverage.build_cmap_manifest(
            font_manifest, fonts_audit, b'{"fonts": []}', "audit.json", b"{}", "fm.json"
        )
        self.assertEqual(manifest["schema"], "dg.font-cmaps/1")
        self.assertEqual(manifest["faces"]["f1"]["codepoint_count"], 27)
        self.assertEqual(manifest["faces"]["f1"]["ranges"], "A,41..5A")
        self.assertEqual(manifest["source"]["fonts_audited"], 2)
        self.assertEqual(manifest["source"]["faces_selected"], 2)
        # Declared count mismatches are rejected.
        bad_audit = json.loads(json.dumps(fonts_audit))
        bad_audit["fonts"][0]["cmap"]["codepoint_count"] = 99
        with self.assertRaisesRegex(loc_coverage.CoverageProblem, "codepoint_count"):
            loc_coverage.build_cmap_manifest(font_manifest, bad_audit, b"{}", "a", b"{}", "f")
        bad_manifest = json.loads(json.dumps(font_manifest))
        bad_manifest["faces"]["f1"]["sha256"] = "zz"
        with self.assertRaisesRegex(loc_coverage.CoverageProblem, "expected exactly one font"):
            loc_coverage.build_cmap_manifest(bad_manifest, fonts_audit, b"{}", "a", b"{}", "f")

        cmap_faces = {
            fid: loc_coverage.decode_ranges(info["ranges"])
            for fid, info in manifest["faces"].items()
        }
        table = loc_compile.parse_canonical_object(
            {
                "format": "dg-loc",
                "version": 1,
                "default_language": "en",
                "languages": ["en", "ja", "fr"],
                "entries": {
                    "UI.A": {"en": "AB\n", "ja": "漢"},
                    "UI.B": {"en": "Ω漢"},
                },
            }
        )
        report = loc_coverage.analyze_coverage(table, font_manifest, cmap_faces)
        self.assertEqual(report["schema"], "dg.loc-coverage/1")
        self.assertEqual(report["table"]["controls_skipped"], ["U+000A"])
        self.assertFalse(report["totals"]["ok"])
        self.assertEqual(report["totals"]["unmapped_languages"], ["fr"])
        en = report["results"]["en"]
        self.assertTrue(en["mapped"])
        # en requires A, B, 漢 and U+03A9; f1 covers A/B, f2 covers 漢, Omega
        # is missing. Newline is skipped as a control character.
        self.assertEqual(en["required_codepoints"], 4)
        main = en["roles"]["main"]
        self.assertEqual(main["missing"], ["U+03A9"])
        self.assertEqual(
            main["faces_used"],
            [{"face": "f1", "codepoints": 2}, {"face": "f2", "codepoints": 1}],
        )
        heading = en["roles"]["heading"]
        self.assertEqual(heading["missing"], ["U+0041", "U+0042", "U+03A9"])
        self.assertEqual(heading["faces_used"], [{"face": "f2", "codepoints": 1}])
        ja = report["results"]["ja"]
        self.assertEqual(ja["required_codepoints"], 1)
        self.assertEqual(ja["roles"]["main"]["missing"], [])
        self.assertTrue(ja["roles"]["main"]["ok"])
        # Stack order for ja starts with f2 then f1; only f2 is needed.
        self.assertEqual(
            ja["roles"]["main"]["faces_used"], [{"face": "f2", "codepoints": 1}]
        )
        self.assertEqual(ja["roles"]["main"]["stack_faces"], ["f2", "f1"])
        # Filtering to languages/roles that are covered succeeds.
        ok_report = loc_coverage.analyze_coverage(
            table, font_manifest, cmap_faces, roles=["main"], languages=["ja"]
        )
        self.assertTrue(ok_report["totals"]["ok"])
        self.assertEqual(ok_report["totals"]["checks"], 1)

    def test_coverage_cli_and_cmap_generation_cli(self):
        font_manifest = {
            "faces": {"f1": {"stem": "F1", "sha256": "aa", "cmap_codepoints": 26}},
            "stacks": {"main": {"default": [{"face": "f1"}]}},
            "languages": [{"id": "en", "table_code": "en", "stack_key": "default"}],
        }
        fonts_audit = {
            "fonts": [
                {
                    "file_name": "F1.ttf",
                    "sha256": {"font_data": "aa"},
                    "cmap": {"ranges": ["U+0041..U+005A"], "codepoint_count": 26},
                }
            ]
        }
        fm_path = write_json(self.tmp / "font_manifest.json", font_manifest)
        audit_path = write_json(self.tmp / "fonts_audit.json", fonts_audit)
        cmap_path = self.tmp / "cmap.json"
        code, out, err = run_cli(
            loc_coverage.main,
            [
                "--font-manifest",
                str(fm_path),
                "--fonts-audit",
                str(audit_path),
                "--generate-cmap",
                str(cmap_path),
            ],
        )
        self.assertEqual(code, 0, err)
        self.assertIn("1 faces", out)
        cmap = json.loads(cmap_path.read_text(encoding="utf-8"))
        self.assertEqual(cmap["faces"]["f1"]["ranges"], "41..5A")

        table_path = write_json(
            self.tmp / "table.json",
            {
                "format": "dg-loc",
                "version": 1,
                "default_language": "en",
                "languages": ["en"],
                "entries": {"UI.A": {"en": "ABC"}},
            },
        )
        report_path = self.tmp / "coverage.json"
        code, out, err = run_cli(
            loc_coverage.main,
            [
                "--font-manifest",
                str(fm_path),
                "--cmap-manifest",
                str(cmap_path),
                "--table",
                str(table_path),
                "--report-out",
                str(report_path),
            ],
        )
        self.assertEqual(code, 0, err)
        self.assertIn("en: main 3/3 missing=0", out)
        report = json.loads(report_path.read_text(encoding="utf-8"))
        self.assertTrue(report["totals"]["ok"])
        self.assertEqual(report["table"]["format"], "dg-loc")
        self.assertEqual(report["table"]["source"]["name"], "table.json")
        self.assertEqual(report["cmap_source"]["kind"], "cmap-manifest")

        missing_path = write_json(
            self.tmp / "missing.json",
            {
                "format": "dg-loc",
                "version": 1,
                "default_language": "en",
                "languages": ["en"],
                "entries": {"UI.A": {"en": "AΩ"}},
            },
        )
        code, out, err = run_cli(
            loc_coverage.main,
            [
                "--font-manifest",
                str(fm_path),
                "--cmap-manifest",
                str(cmap_path),
                "--table",
                str(missing_path),
            ],
        )
        self.assertEqual(code, 1)
        self.assertIn("missing=1", out)
        self.assertIn("ok=False", out)
        code, out, err = run_cli(
            loc_coverage.main,
            [
                "--font-manifest",
                str(fm_path),
                "--cmap-manifest",
                str(cmap_path),
                "--table",
                str(missing_path),
                "--allow-missing",
            ],
        )
        self.assertEqual(code, 0)


class CommittedDataTests(TempDirTest):
    def test_real_subset_table_manifest_and_coverage(self):
        compact_path = DATA_TEXT / "localization_extract_subset.compact.json"
        manifest_path = DATA_TEXT / "localization_extract_subset.manifest.json"
        coverage_path = DATA_TEXT / "localization_extract_subset.coverage.json"
        cmap_path = REPO_ROOT / "data" / "ui" / "font_cmap_ranges.json"
        font_manifest_path = REPO_ROOT / "data" / "ui" / "font_manifest.json"
        table_map_path = REPO_ROOT / "analysis" / "text" / "localization_map.json"

        compact_bytes = compact_path.read_bytes()
        self.assertEqual(len(compact_bytes), 19334)
        self.assertEqual(
            hashlib.sha256(compact_bytes).hexdigest(),
            "1addcccc4a48d3c2ca56780a6d245e97d5826d5359e373ca46fba43e35159d7d",
        )
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.assertEqual(loc_compile.verify_manifest(compact_bytes, manifest), [])
        self.assertEqual(manifest["schema"], "dg.loc-manifest/1")
        self.assertEqual(manifest["generator"]["path"], "tools/text/loc_compile.py")

        source = manifest["source"]
        self.assertEqual(source["kind"], "dg-loc")
        self.assertEqual(source["name"], "localization_dgloc.json")
        self.assertEqual(source["bytes"], 1678460)
        self.assertEqual(
            source["sha256"],
            "6f021642a4112498f7b469788dfa0106f42f7c690ac3ae0def1fa56ef7b92b4d",
        )
        self.assertEqual(source["default_language"], "en")
        self.assertEqual(
            source["languages"],
            ["de", "en", "es", "es-419", "fr", "it", "ja", "ko", "pl",
             "pt-BR", "ru", "th", "tr", "zh-Hans", "zh-Hant"],
        )
        self.assertEqual(
            source["stats"],
            {
                "keys": 1447,
                "languages": 15,
                "values": 21705,
                "empty_values": 0,
                "characters": 863185,
                "utf8_bytes": 1229436,
                "unique_strings": 18664,
                "unique_codepoints": 3024,
                "unique_glyph_codepoints": 3023,
                "newline_occurrences": 7078,
                "newline_values": 6219,
                "values_with_percent": 225,
                "values_with_double_quote": 417,
                "values_with_trailing_whitespace": 4,
                "namespaces": 101,
            },
        )
        audit = manifest["placeholder_audit"]
        self.assertEqual(audit["keys_checked"], 1447)
        self.assertEqual(audit["values_checked"], 21705)
        self.assertEqual(audit["keys_with_placeholders"], 3)
        self.assertEqual(audit["placeholder_occurrences"], 45)
        self.assertEqual(audit["placeholder_tokens"], ["{0}"])
        self.assertEqual(audit["syntax_error_count"], 0)
        self.assertEqual(audit["mismatch_count"], 0)
        self.assertEqual(audit["issues"], [])

        selection = manifest["selection"]
        self.assertEqual(selection["profile"], "r05-v1")
        self.assertEqual(selection["grouping"], "b13 localization_map key_index.table")
        self.assertEqual(selection["groups"], 17)
        self.assertEqual(selection["selected_key_count"], 39)
        self.assertEqual(len(selection["anchors_present"]), 4)
        self.assertEqual(selection["anchors_missing"], [])
        self.assertEqual(len(selection["language_button_keys"]), 15)
        self.assertEqual(
            selection["placeholder_keys"],
            [
                "SYS_05BTN_MNU.SYS_05BTN_MNU_051",
                "SYS_05BTN_TURN.SYS_05BTN_TURN_000",
                "SYS_05BTN_TURN.SYS_05BTN_TURN_010",
            ],
        )
        self.assertEqual(
            selection["trailing_whitespace_keys"],
            [
                "DEMO_LAST.DEMO_LAST_EXPLANATION",
                "SYS_SELECT.SYS_SELECT_DIFFICULTY_01_TEXT",
                "SYS_SELECT.SYS_SELECT_DIFFICULTY_02_TEXT",
                "SYS_VERSION.SYS_VERSION_DEMO_000",
            ],
        )
        self.assertEqual(
            selection["feature_keys"],
            {
                "double_quote": "BAR_F_START.BAR_F_START010_PHASE000_050",
                "newline": "BAR_F_NEXTBATTLE.BAR_F_NEXTBATTLE_PHASE000_070",
                "percent": "SYS_00TRK.SYS_00TRK_01_02",
            },
        )
        self.assertEqual(len(selection["representative_keys"]), 12)
        map_provenance = selection["table_map"]
        self.assertEqual(map_provenance["name"], "localization_map.json")
        self.assertEqual(map_provenance["bytes"], table_map_path.stat().st_size)
        self.assertEqual(map_provenance["sha256"], sha256_file(table_map_path))
        key_index = json.loads(table_map_path.read_text(encoding="utf-8"))["key_index"]
        selected_tables = {
            key_index[key.split(".", 1)[1]]["table"]
            for key in selection["selected_keys"]
        }
        self.assertEqual(len(selected_tables), 17)

        subset_meta = manifest["subset"]
        self.assertEqual(subset_meta["default_language"], "en")
        self.assertEqual(subset_meta["stats"]["keys"], 39)
        self.assertEqual(subset_meta["stats"]["languages"], 15)
        self.assertEqual(subset_meta["stats"]["values"], 585)
        self.assertEqual(subset_meta["stats"]["empty_values"], 0)
        self.assertEqual(subset_meta["stats"]["characters"], 11212)
        self.assertEqual(subset_meta["stats"]["utf8_bytes"], 15587)
        self.assertEqual(subset_meta["stats"]["unique_strings"], 271)
        self.assertEqual(subset_meta["stats"]["unique_codepoints"], 612)
        self.assertEqual(subset_meta["stats"]["unique_glyph_codepoints"], 611)
        self.assertEqual(subset_meta["stats"]["newline_occurrences"], 93)
        self.assertEqual(subset_meta["stats"]["newline_values"], 90)
        self.assertEqual(subset_meta["stats"]["values_with_percent"], 15)
        self.assertEqual(subset_meta["stats"]["values_with_double_quote"], 3)
        self.assertEqual(subset_meta["stats"]["values_with_trailing_whitespace"], 4)
        self.assertEqual(subset_meta["stats"]["namespaces"], 21)
        self.assertEqual(subset_meta["stats"]["values"], 39 * 15)
        self.assertEqual(manifest["output"]["bytes"], 19334)
        self.assertEqual(manifest["output"]["strings"], 271)
        self.assertEqual(manifest["output"]["sha256"], sha256_file(compact_path))

        table, kind = loc_compile.load_table_file(compact_path)
        self.assertEqual(kind, "dg-loc-compact")
        self.assertEqual(sorted(table.entries), selection["selected_keys"])
        self.assertEqual(table.languages(), source["languages"])
        self.assertEqual(table.fallbacks, {})
        subset_audit = loc_compile.audit_placeholders(table)
        self.assertTrue(subset_audit["ok"])
        self.assertEqual(subset_audit["keys_checked"], 39)
        self.assertEqual(subset_audit["values_checked"], 585)
        self.assertEqual(subset_audit["keys_with_placeholders"], 3)
        self.assertEqual(subset_audit["placeholder_occurrences"], 45)
        self.assertEqual(subset_audit["issues"], [])

        # Real extracted sample values (small legal subset).
        startup = table.entries["SYS_STARTUP.SYS_STARTUP_000"]
        self.assertEqual(
            startup,
            {
                "de": "Vertrag geschlossen.",
                "en": "Pact sealed.",
                "es": "Contrato cerrado.",
                "es-419": "Pacto sellado.",
                "fr": "Pacte conclu.",
                "it": "Contratto stipulato.",
                "ja": "契約成立。",
                "ko": "계약 성립.",
                "pl": "Umowa zawarta.",
                "pt-BR": "Contrato firmado.",
                "ru": "Контракт заключён.",
                "th": "สัญญาเสร็จสมบูรณ์",
                "tr": "Anlaşma tamam.",
                "zh-Hans": "契约已成。",
                "zh-Hant": "契約成立。",
            },
        )
        self.assertEqual(table.entries["SYS_05BTN_LNG.SYS_05BTN_LNG_000"]["en"], "English")
        self.assertEqual(table.entries["SYS_05BTN_LNG.SYS_05BTN_LNG_010"]["en"], "日本語")
        self.assertEqual(table.entries["SYS_05BTN_LNG.SYS_05BTN_LNG_020"]["en"], "简体中文")
        self.assertEqual(table.entries["SYS_05BTN_LNG.SYS_05BTN_LNG_030"]["en"], "繁體中文")
        self.assertEqual(table.entries["SYS_05BTN_LNG.SYS_05BTN_LNG_040"]["en"], "한국어")
        self.assertEqual(table.entries["SYS_05BTN_LNG.SYS_05BTN_LNG_050"]["en"], "Русский")
        self.assertEqual(table.entries["SYS_05BTN_LNG.SYS_05BTN_LNG_060"]["en"], "Français")
        self.assertEqual(table.entries["SYS_05BTN_LNG.SYS_05BTN_LNG_070"]["en"], "Deutsch")
        self.assertEqual(table.entries["SYS_05BTN_LNG.SYS_05BTN_LNG_080"]["en"], "Español (España)")
        self.assertEqual(
            table.entries["SYS_05BTN_LNG.SYS_05BTN_LNG_090"]["en"],
            "Español (Latinoamérica)",
        )
        self.assertEqual(table.entries["SYS_05BTN_LNG.SYS_05BTN_LNG_100"]["en"], "Italiano")
        self.assertEqual(
            table.entries["SYS_05BTN_LNG.SYS_05BTN_LNG_110"]["en"],
            "Português (Brasil)",
        )
        self.assertEqual(table.entries["SYS_05BTN_LNG.SYS_05BTN_LNG_120"]["en"], "Polski")
        self.assertEqual(table.entries["SYS_05BTN_LNG.SYS_05BTN_LNG_130"]["en"], "Türkçe")
        self.assertEqual(table.entries["SYS_05BTN_LNG.SYS_05BTN_LNG_140"]["en"], "ไทย")
        self.assertEqual(
            table.entries["SYS_05BTN_MNU.SYS_05BTN_MNU_051"]["en"],
            "Required Intoxication: {0}",
        )
        self.assertEqual(
            table.entries["SYS_05BTN_MNU.SYS_05BTN_MNU_051"]["ja"],
            "必要酔い度：{0}",
        )
        self.assertEqual(table.entries["SYS_05BTN_TURN.SYS_05BTN_TURN_000"]["fr"], "Niveau {0}")
        self.assertEqual(table.entries["SYS_05BTN_TURN.SYS_05BTN_TURN_010"]["de"], "Runde {0}")
        self.assertEqual(table.entries["SYS_VERSION.SYS_VERSION_000"]["en"], "Ver.1.0.2")
        self.assertEqual(table.entries["SYS_VERSION.SYS_VERSION_DEMO_000"]["en"], "DEMO")
        self.assertEqual(table.entries["SYS_VERSION.SYS_VERSION_DEMO_000"]["ja"], "DEMO ")
        demo = table.entries["DEMO_LAST.DEMO_LAST_EXPLANATION"]
        self.assertTrue(demo["en"].startswith("Thank you for playing the demo.\n"))
        self.assertTrue(demo["ja"].endswith("\n"))
        self.assertEqual(
            table.entries["SYS_00TRK.SYS_00TRK_01_02"]["en"],
            "Light a fire to check the contents of a glass.\n"
            "30% chance to check another random glass.",
        )
        self.assertTrue(
            table.entries["SYS_SELECT.SYS_SELECT_DIFFICULTY_01_TEXT"]["ja"].endswith("\n")
        )
        self.assertIn(
            '"жить"',
            table.entries["BAR_F_START.BAR_F_START010_PHASE000_050"]["ru"],
        )

        # e02 font_inventory agrees with x03 manifest and e07-derived cmaps.
        inventory = json.loads(
            (REPO_ROOT / "analysis" / "fonts" / "font_inventory.json").read_text(
                encoding="utf-8"
            )
        )
        by_font_sha = {}
        for font in inventory["fonts"]:
            sha = (font.get("sha256") or {}).get("font_data")
            by_font_sha.setdefault(sha, []).append(font)
        fm_raw = json.loads(font_manifest_path.read_text(encoding="utf-8"))
        for face_id, info in fm_raw["faces"].items():
            matches = by_font_sha.get(info["sha256"], [])
            self.assertEqual(len(matches), 1, face_id)
            total = matches[0]["glyph_coverage"]["total_cmap_codepoints"]
            self.assertEqual(total, info["cmap_codepoints"], face_id)

        # Cmap manifest facts.
        cmap = json.loads(cmap_path.read_text(encoding="utf-8"))
        self.assertEqual(cmap["schema"], "dg.font-cmaps/1")
        self.assertEqual(cmap["source"]["fonts_audited"], 48)
        self.assertEqual(cmap["source"]["faces_selected"], 17)
        self.assertEqual(len(cmap["faces"]), 17)
        self.assertEqual(cmap["source"]["bytes"], 1031877)
        self.assertEqual(
            cmap["source"]["sha256"],
            "360a9cef4108d21260d7dacc48045914e405657fc2c3454264823b04ef4e4325",
        )
        font_manifest = loc_coverage.load_font_manifest(font_manifest_path)
        cmap_faces = loc_coverage.load_cmap_manifest(cmap_path)
        loc_coverage.validate_cmap_against_font_manifest(cmap_faces, font_manifest)
        for face_id, info in cmap["faces"].items():
            self.assertEqual(info["stem"], font_manifest["faces"][face_id]["stem"])
            self.assertEqual(info["sha256"], font_manifest["faces"][face_id]["sha256"])
            self.assertEqual(len(cmap_faces[face_id]), info["codepoint_count"])

        # Committed coverage report is reproducible byte-for-byte via the CLI.
        regenerated = loc_coverage.analyze_coverage(table, font_manifest, cmap_faces)
        committed_report = json.loads(coverage_path.read_text(encoding="utf-8"))
        committed_table = committed_report.pop("table")
        committed_cmap_source = committed_report.pop("cmap_source")
        regenerated_table = regenerated.pop("table")
        self.assertEqual(committed_report, regenerated)
        for key, value in regenerated_table.items():
            self.assertEqual(committed_table[key], value, key)
        self.assertEqual(committed_report["schema"], "dg.loc-coverage/1")
        self.assertEqual(committed_table["format"], "dg-loc-compact")
        self.assertEqual(committed_table["source"]["name"], compact_path.name)
        self.assertEqual(committed_table["source"]["sha256"], sha256_file(compact_path))
        self.assertEqual(committed_cmap_source["kind"], "cmap-manifest")
        self.assertEqual(committed_cmap_source["name"], cmap_path.name)
        self.assertEqual(committed_cmap_source["sha256"], sha256_file(cmap_path))
        self.assertTrue(committed_report["totals"]["ok"])
        self.assertEqual(committed_report["totals"]["languages"], 15)
        self.assertEqual(committed_report["totals"]["roles"], 2)
        self.assertEqual(committed_report["totals"]["checks"], 30)
        self.assertEqual(committed_report["totals"]["missing_codepoints"], 0)
        self.assertEqual(committed_report["totals"]["codepoints_checked"], 3590)
        self.assertEqual(committed_report["totals"]["unmapped_languages"], [])
        expected_required = {
            "de": 87, "en": 87, "es": 91, "es-419": 89, "fr": 91, "it": 89,
            "ja": 187, "ko": 189, "pl": 93, "pt-BR": 90, "ru": 109, "th": 116,
            "tr": 91, "zh-Hans": 195, "zh-Hant": 191,
        }
        for lang, count in expected_required.items():
            res = committed_report["results"][lang]
            self.assertTrue(res["mapped"], lang)
            self.assertEqual(res["required_codepoints"], count, lang)
            for role in ("main", "heading"):
                rr = res["roles"][role]
                self.assertTrue(rr["ok"], f"{lang}/{role}")
                self.assertEqual(rr["required_codepoints"], count)
                self.assertEqual(rr["covered_codepoints"], count)
                self.assertEqual(rr["missing_codepoints"], 0)
                self.assertEqual(rr["missing"], [])
        # Recomputed per-language codepoint counts match the report.
        for lang in table.languages():
            expected = {
                ord(ch)
                for translations in table.entries.values()
                for ch in translations.get(lang, "")
                if ord(ch) >= 0x20 and not (0x7F <= ord(ch) <= 0x9F)
            }
            self.assertEqual(len(expected), expected_required[lang], lang)

        # Regenerate the coverage report through the CLI and byte-compare.
        out_path = self.tmp / "coverage.json"
        code, out, err = run_cli(
            loc_coverage.main,
            [
                "--font-manifest",
                str(font_manifest_path),
                "--cmap-manifest",
                str(cmap_path),
                "--table",
                str(compact_path),
                "--report-out",
                str(out_path),
            ],
        )
        self.assertEqual(code, 0, err)
        self.assertEqual(out_path.read_bytes(), coverage_path.read_bytes())
        self.assertIn("coverage: languages=15 checks=30 missing=0 unmapped=0 ok=True", out)


if __name__ == "__main__":
    unittest.main()
