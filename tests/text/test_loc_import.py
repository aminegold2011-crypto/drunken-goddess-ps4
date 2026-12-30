#!/usr/bin/env python3
"""Tests for tools/text/loc_import.py (synthetic data only).

Run from the repository root:
    python -m unittest discover -s tests/text -p "test_*.py" -v
or run this file directly:
    python tests/text/test_loc_import.py
"""
from __future__ import annotations

import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
TOOLS_TEXT = REPO_ROOT / "tools" / "text"
FIXTURES = HERE / "fixtures"

if str(TOOLS_TEXT) not in sys.path:
    sys.path.insert(0, str(TOOLS_TEXT))

import loc_import  # noqa: E402


def write_text(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="")
    return path


def write_json(path: Path, obj) -> Path:
    return write_text(path, json.dumps(obj, ensure_ascii=False, indent=2))


class TempDirTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="dg_text_import_")
        self.tmp = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def import_file(self, name: str, content, **kwargs):
        path = self.tmp / name
        if isinstance(content, (dict, list)):
            write_json(path, content)
        else:
            write_text(path, content)
        return loc_import.import_records(path, **kwargs)


class LanguageTagTests(unittest.TestCase):
    def test_canonicalization_matches_cpp_rules(self):
        cases = {
            "en": "en",
            "EN": "en",
            "en-us": "en-US",
            "en_US": "en-US",
            "ja_jp": "ja-JP",
            "zh-hans": "zh-Hans",
            "zh-hans-cn": "zh-Hans-CN",
            "ZH_HANT_TW": "zh-Hant-TW",
            "sr-latn-rs": "sr-Latn-RS",
            "en-Latn1": "en-latn1",
            "de-1996": "de-1996",
            "en-US-x-private": "en-US-x-private",
            "en-u-ca-gregory": "en-u-ca-gregory",
            "es-419": "es-419",
            "pt-br": "pt-BR",
            "jp_JP": "jp-JP",  # no alias remapping
        }
        for raw, expected in cases.items():
            with self.subTest(raw=raw):
                self.assertEqual(loc_import.normalize_language_tag(raw), expected)

    def test_invalid_tags(self):
        bad = [
            "",
            "e",
            "123",
            "en-",
            "-en",
            "en--US",
            "en US",
            "en-US!",
            "toolongprimary",
            "en-abcdefghi",
            "en-US-",
            "a" * 65,
            "en-US-x-" + "a" * 9,
        ]
        for raw in bad:
            with self.subTest(raw=raw):
                with self.assertRaises(loc_import.ImportProblem):
                    loc_import.normalize_language_tag(raw)

    def test_non_string_tag(self):
        for raw in (None, 5, ["en"]):
            with self.assertRaises(loc_import.ImportProblem):
                loc_import.normalize_language_tag(raw)


class KeyTests(unittest.TestCase):
    def test_valid_keys_and_namespace_join(self):
        self.assertEqual(loc_import.validate_key("UI.MENU.START"), "UI.MENU.START")
        self.assertEqual(loc_import.validate_key("合成.キー"), "合成.キー")
        self.assertEqual(loc_import.join_key(None, "K"), "K")
        self.assertEqual(loc_import.join_key("", "K"), "K")
        self.assertEqual(loc_import.join_key("UI", "MENU.START"), "UI.MENU.START")

    def test_invalid_keys(self):
        for key in ["", " K", "K ", " K ", "K\tX", "K\nX", "K\x00X", "K\x7fX"]:
            with self.subTest(key=key):
                with self.assertRaises(loc_import.ImportProblem):
                    loc_import.validate_key(key)

    def test_invalid_namespace(self):
        for ns in [" UI", "UI ", "U\x01I", 7]:
            with self.subTest(ns=ns):
                with self.assertRaises(loc_import.ImportProblem):
                    loc_import.join_key(ns, "K")


class FixtureParityTests(TempDirTest):
    def test_generated_fixtures_match_checked_in_files_byte_for_byte(self):
        table = loc_import.import_records(FIXTURES / "extracted_sample.json")
        self.assertEqual(
            table.render_json(),
            (FIXTURES / "sample.loc.json").read_bytes().decode("utf-8"),
        )
        self.assertEqual(
            table.render_csv(),
            (FIXTURES / "sample.loc.csv").read_bytes().decode("utf-8"),
        )
        self.assertEqual(table.stats["records"], 14)
        self.assertEqual(table.stats["null_texts_skipped"], 1)
        self.assertEqual(table.stats["conflicts_resolved"], 0)
        self.assertEqual(len(table.entries), 5)
        self.assertEqual(
            table.languages(), ["en", "fr", "ja", "ko", "zh-Hans"]
        )
        self.assertEqual(table.fallback, {"ko": ["en", "ja"], "zh-Hans": ["en"]})
        self.assertIsNone(table.entries["UI.NOTE.NULL"].get("en"))
        self.assertEqual(table.entries["UI.NOTE.EMPTY"]["en"], "")

    def test_cli_in_process_writes_outputs(self):
        json_out = self.tmp / "out" / "table.json"
        csv_out = self.tmp / "out" / "table.csv"
        stdout = io.StringIO()
        stderr = io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            rc = loc_import.main(
                [
                    str(FIXTURES / "extracted_sample.json"),
                    "--json-out",
                    str(json_out),
                    "--csv-out",
                    str(csv_out),
                ]
            )
        self.assertEqual(rc, 0)
        self.assertEqual(stderr.getvalue(), "")
        self.assertEqual(
            stdout.getvalue().strip(),
            "imported 14 record(s): 5 entries, 5 language(s), 1 null skipped, 0 conflict(s) resolved",
        )
        self.assertEqual(json_out.read_bytes(), (FIXTURES / "sample.loc.json").read_bytes())
        self.assertEqual(csv_out.read_bytes(), (FIXTURES / "sample.loc.csv").read_bytes())

    def test_cli_error_reports_and_returns_1(self):
        bad = write_text(self.tmp / "bad.json", "{not json")
        stderr = io.StringIO()
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            rc = loc_import.main([str(bad), "--json-out", str(self.tmp / "x.json")])
        self.assertEqual(rc, 1)
        self.assertEqual(stdout.getvalue(), "")
        self.assertTrue(stderr.getvalue().startswith("error: "))

    def test_cli_requires_output_option(self):
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            with self.assertRaises(SystemExit) as ctx:
                loc_import.main([str(FIXTURES / "extracted_sample.json")])
        self.assertEqual(ctx.exception.code, 2)

    def test_cli_subprocess_entry_point(self):
        json_out = self.tmp / "sub.json"
        proc = subprocess.run(
            [
                sys.executable,
                str(TOOLS_TEXT / "loc_import.py"),
                str(FIXTURES / "extracted_sample.json"),
                "--json-out",
                str(json_out),
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("imported 14 record(s)", proc.stdout)
        self.assertEqual(json_out.read_bytes(), (FIXTURES / "sample.loc.json").read_bytes())


class LongFormatInputTests(TempDirTest):
    def test_bare_json_array_and_field_aliases(self):
        table = self.import_file(
            "records.json",
            [
                {"key": "A", "language": "EN", "value": "Hello"},
                {"namespace": "NS", "key": "B", "lang": "ja_jp", "text": "値, \"quoted\"\nline2"},
                {"namespace": "", "key": "C", "lang": "ja", "text": None},
            ],
        )
        self.assertEqual(table.default_language, "en")
        self.assertEqual(table.stats["records"], 3)
        self.assertEqual(table.stats["null_texts_skipped"], 1)
        self.assertEqual(table.entries["A"], {"en": "Hello"})
        self.assertEqual(table.entries["NS.B"], {"ja-JP": "値, \"quoted\"\nline2"})
        self.assertNotIn("C", table.entries)
        rendered = json.loads(table.render_json())
        self.assertEqual(rendered["format"], "dg-loc")
        self.assertEqual(rendered["version"], 1)
        self.assertNotIn("fallback", rendered)
        self.assertEqual(rendered["languages"], ["en", "ja-JP"])

    def test_csv_long_format_matches_json(self):
        csv_text = (
            "namespace,language,key,value\n"
            "UI,EN,MENU.START,Start Synthetic Game\n"
            "UI,ja,MENU.START,\"say \"\"hi\"\"\"\n"
            "UI,ko,MENU.START,\n"
            ",JA,BARE.LABEL,値\n"
            "\n"
        )
        table = self.import_file("long.csv", csv_text)
        self.assertEqual(table.entries["UI.MENU.START"]["en"], "Start Synthetic Game")
        self.assertEqual(table.entries["UI.MENU.START"]["ja"], 'say "hi"')
        self.assertEqual(table.entries["UI.MENU.START"]["ko"], "")
        self.assertEqual(table.entries["BARE.LABEL"], {"ja": "値"})
        self.assertEqual(table.languages(), ["en", "ja", "ko"])

    def test_csv_bom_and_crlf(self):
        table = self.import_file(
            "bom.csv",
            "\ufeffkey,lang,text\r\nK,en,Hello\r\n",
        )
        self.assertEqual(table.entries, {"K": {"en": "Hello"}})

    def test_csv_unknown_header_and_column_mismatch(self):
        for content, needle in [
            ("key,lang,text,extra\nK,en,Hello,x\n", "unknown CSV header"),
            ("key,lang\nK,en\n", "must contain \"text\""),
            ("lang,text\nen,Hello\n", "must contain \"key\""),
            ("key,lang,text\nK,en\n", "expected 3 columns"),
            ("key,lang,language,text\nK,en,en,Hello\n", "only one of"),
            ("key,lang,text,value\nK,en,Hello,Hello\n", "only one of"),
            ("key,key,lang,text\nK,K,en,Hello\n", "duplicate CSV header"),
            ("", "CSV input is empty"),
            ("key,lang,text\n" + "K,en,Hello,K,en,Hi\n", "expected 3 columns"),
        ]:
            with self.subTest(needle=needle, content=content):
                with self.assertRaisesRegex(loc_import.ImportProblem, needle):
                    self.import_file("bad.csv", content)

    def test_csv_row_numbers_in_errors(self):
        with self.assertRaisesRegex(loc_import.ImportProblem, r"CSV row 3: key must not be empty"):
            self.import_file("rows.csv", "key,lang,text\nK,en,Hello\n,ja,x\n")

    def test_json_input_validation_errors(self):
        cases = [
            ({"records": [{"key": "K", "lang": "en", "text": "x", "bogus": 1}]}, "unknown field"),
            ({"records": [{"lang": "en", "text": "x"}]}, "missing \"key\""),
            ({"records": [{"key": "K", "text": "x"}]}, "missing \"lang\""),
            ({"records": [{"key": "K", "lang": "en"}]}, "missing \"text\""),
            ({"records": [{"key": "K", "lang": "en", "language": "en", "text": "x"}]}, "only one of"),
            ({"records": [{"key": "K", "lang": "en", "text": "x", "value": "y"}]}, "only one of"),
            ({"records": [{"key": "K", "lang": "en", "text": 5}]}, "must be a string or null"),
            ({"records": [{"key": "K", "lang": "", "text": "x"}]}, "empty language tag"),
            ({"records": ["not an object"]}, "record must be an object"),
            ({"languages": "en", "records": []}, "\"languages\" must be an array"),
            ({"default_language": "en"}, "must contain a \"records\" array"),
            ({"languages": ["en", "EN"], "records": []}, "duplicate language"),
            ({"languages": ["en", "bad!"], "records": []}, r"languages\[1\]"),
        ]
        for obj, needle in cases:
            with self.subTest(needle=needle, obj=obj):
                with self.assertRaisesRegex(loc_import.ImportProblem, needle):
                    self.import_file("bad.json", obj)

    def test_unsupported_extension_and_bad_json(self):
        with self.assertRaisesRegex(loc_import.ImportProblem, "unsupported input extension"):
            self.import_file("input.txt", "key,lang,text\n")
        with self.assertRaisesRegex(loc_import.ImportProblem, "cannot read JSON input"):
            self.import_file("broken.json", "{not json")
        with self.assertRaisesRegex(
            loc_import.ImportProblem, "must be an object or array of records"
        ):
            self.import_file("scalar.json", "42")

    def test_invalid_unicode_surrogates_rejected(self):
        # Write the lone surrogate as a JSON escape so the file itself is
        # valid UTF-8; json.loads then yields a surrogate in the Python string.
        path = write_text(
            self.tmp / "surrogate.json",
            '{"records":[{"key":"K","lang":"en","text":"\\ud800"}]}',
        )
        with self.assertRaisesRegex(loc_import.ImportProblem, "not valid Unicode"):
            loc_import.import_records(path)
        path = write_text(
            self.tmp / "surrogate_key.json",
            '{"records":[{"key":"\\ud800","lang":"en","text":"x"}]}',
        )
        with self.assertRaisesRegex(loc_import.ImportProblem, "not valid Unicode"):
            loc_import.import_records(path)


class ConflictAndFallbackTests(TempDirTest):
    def records(self):
        return {
            "default_language": "en",
            "records": [
                {"key": "K", "lang": "en", "text": "first"},
                {"key": "K", "lang": "EN", "text": "second"},
                {"key": "K", "lang": "ja", "text": "一"},
            ],
        }

    def test_conflict_policy_error(self):
        with self.assertRaisesRegex(
            loc_import.ImportProblem, "duplicate translation for key 'K' language 'en'"
        ):
            self.import_file("dup.json", self.records())
        with self.assertRaisesRegex(loc_import.ImportProblem, "invalid on_conflict policy"):
            self.import_file("dup.json", self.records(), on_conflict="bogus")

    def test_conflict_policy_last_wins(self):
        table = self.import_file("dup.json", self.records(), on_conflict="last-wins")
        self.assertEqual(table.entries["K"]["en"], "second")
        self.assertEqual(table.stats["conflicts_resolved"], 1)

    def test_conflict_policy_first_wins(self):
        table = self.import_file("dup.json", self.records(), on_conflict="first-wins")
        self.assertEqual(table.entries["K"]["en"], "first")
        self.assertEqual(table.stats["conflicts_resolved"], 1)

    def test_default_language_override(self):
        table = self.import_file(
            "rec.json",
            [{"key": "K", "lang": "ja_jp", "text": "値"}],
            default_language="ja_jp",
        )
        self.assertEqual(table.default_language, "ja-JP")
        self.assertEqual(table.languages(), ["ja-JP"])
        self.assertTrue(table.render_csv().startswith("key,ja-JP\n"))

    def test_declared_languages_validation(self):
        with self.assertRaisesRegex(loc_import.ImportProblem, "default_language .* not listed"):
            self.import_file(
                "d1.json",
                {"default_language": "fr", "languages": ["en"], "records": []},
            )
        with self.assertRaisesRegex(loc_import.ImportProblem, "not listed in languages"):
            self.import_file(
                "d2.json",
                {"languages": ["en"], "records": [{"key": "K", "lang": "ja", "text": "x"}]},
            )
        with self.assertRaisesRegex(loc_import.ImportProblem, "base language .* not listed"):
            self.import_file(
                "d3.json",
                {"languages": ["en"], "fallback": {"ja": ["en"]}, "records": []},
            )
        with self.assertRaisesRegex(loc_import.ImportProblem, "target language .* not listed"):
            self.import_file(
                "d4.json",
                {"languages": ["en", "ja"], "fallback": {"ja": ["fr"]}, "records": []},
            )

    def test_fallback_validation(self):
        cases = [
            ({"fallback": {"en": ["en"]}, "records": []}, "references itself"),
            ({"fallback": {"en": "ja"}, "records": []}, "must be an array"),
            ({"fallback": {"en": ["ja", "ja"]}, "records": []}, "more than once"),
            ({"fallback": {"en": ["ja"], "ja": ["en"]}, "records": []}, "creates a cycle"),
            (
                {"fallback": {"en": ["ja"], "ja": ["fr"], "fr": ["en"]}, "records": []},
                "creates a cycle",
            ),
            ({"fallback": ["en"], "records": []}, "must be an object"),
        ]
        for obj, needle in cases:
            with self.subTest(needle=needle, obj=obj):
                with self.assertRaisesRegex(loc_import.ImportProblem, needle):
                    self.import_file("fb.json", obj)

    def test_cli_fallback_override_and_validation(self):
        src = write_json(
            self.tmp / "src.json",
            {
                "languages": ["en", "ja", "ko"],
                "fallback": {"ko": ["ja"], "ja": ["en"]},
                "records": [{"key": "K", "lang": "en", "text": "x"}],
            },
        )
        table = loc_import.import_records(
            src, extra_fallback={"KO": ["en"]}, on_conflict="error"
        )
        self.assertEqual(table.fallback, {"ja": ["en"], "ko": ["en"]})
        self.assertEqual(
            json.loads(table.render_json())["fallback"],
            {"ja": ["en"], "ko": ["en"]},
        )
        with self.assertRaisesRegex(loc_import.ImportProblem, "creates a cycle"):
            loc_import.import_records(src, extra_fallback={"en": ["ko"]})
        with self.assertRaisesRegex(loc_import.ImportProblem, "not listed in languages"):
            loc_import.import_records(src, extra_fallback={"ja": ["fr"]})

    def test_cli_fallback_spec_parsing(self):
        src = write_json(
            self.tmp / "src.json",
            {"records": [{"key": "K", "lang": "en", "text": "x"}]},
        )
        out = self.tmp / "out.json"
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            rc = loc_import.main(
                [str(src), "--json-out", str(out), "--fallback", "ja=en,ko", "--fallback", "ko=en"]
            )
        self.assertEqual(rc, 0)
        self.assertEqual(
            json.loads(out.read_text(encoding="utf-8"))["fallback"],
            {"ja": ["en", "ko"], "ko": ["en"]},
        )
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            rc = loc_import.main(
                [str(src), "--json-out", str(out), "--fallback", "missing-equals"]
            )
        self.assertEqual(rc, 1)
        self.assertIn("--fallback expects", stderr.getvalue())


class CanonicalRenderingTests(TempDirTest):
    def test_empty_table_rendering(self):
        table = self.import_file("empty.json", {"records": []})
        self.assertEqual(
            table.render_json(),
            '{\n'
            '  "format": "dg-loc",\n'
            '  "version": 1,\n'
            '  "default_language": "en",\n'
            '  "languages": [\n'
            '    "en"\n'
            '  ],\n'
            '  "entries": {}\n'
            '}\n',
        )
        self.assertEqual(table.render_csv(), "key,en\n")

    def test_csv_quoting_and_column_order(self):
        table = self.import_file(
            "quote.json",
            {
                "default_language": "ja",
                "records": [
                    {"key": "Z", "lang": "en", "text": "a,b"},
                    {"key": "A", "lang": "en", "text": 'say "hi"'},
                    {"key": "A", "lang": "ja", "text": "line1\nline2"},
                ],
            },
        )
        self.assertEqual(
            table.render_csv(),
            'key,ja,en\n'
            'A,"line1\nline2","say ""hi"""\n'
            'Z,,"a,b"\n',
        )

    def test_json_escaping_matches_cpp_json_quote(self):
        table = self.import_file(
            "escape.json",
            [
                {
                    "key": "K",
                    "lang": "en",
                    "text": 'quote " slash \\ tab \t nl \n cr \r bs \b ff \f ctrl \x01 end',
                }
            ],
        )
        rendered = table.render_json()
        self.assertIn(
            '"en": "quote \\" slash \\\\ tab \\t nl \\n cr \\r bs \\b ff \\f ctrl \\u0001 end"',
            rendered,
        )
        self.assertEqual(
            json.loads(rendered)["entries"]["K"]["en"],
            'quote " slash \\ tab \t nl \n cr \r bs \b ff \f ctrl \x01 end',
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
