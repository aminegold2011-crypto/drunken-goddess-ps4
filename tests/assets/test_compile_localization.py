#!/usr/bin/env python3
"""Counts, roundtrip, schema, fallback, CLI and manifest tests for x04 localization.

Run from the repository root:

  python tests/assets/test_compile_localization.py -v
  python -m unittest discover -s tests/assets -p "test_compile_localization.py" -v

Stdlib-only, clean-room: reads the committed e07 extracts under
analysis/text/extracted/, b13's analysis/text/localization_map.json, the compiled
payload/index under data/localization/, schemas/localization/ and the fragment
under analysis/localization/. No original game files are required or read.
"""
from __future__ import annotations

import copy
import csv
import hashlib
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
TOOLS_ASSETS = REPO_ROOT / "tools" / "assets"
TOOLS_TEXT = REPO_ROOT / "tools" / "text"
for _p in (str(TOOLS_ASSETS), str(TOOLS_TEXT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import compile_config_data as ccd  # noqa: E402
import compile_localization as cl  # noqa: E402
import loc_import  # noqa: E402

TOOL = TOOLS_ASSETS / "compile_localization.py"
BUILD_TOOL = TOOLS_ASSETS / "build_manifest.py"
VALIDATOR_TOOL = REPO_ROOT / "tools" / "ps4" / "validate_asset_manifest.py"
FIXED_UTC = "2026-12-29T00:00:00Z"

EXPECTED_PAYLOAD_SHA256 = "ce6fbc26cec84b8ef32354f1510d23ee1ea0721ac9ffd322e95cd1050abfd854"
EXPECTED_PAYLOAD_BYTES = 1489004
EXPECTED_LANG_CHARS = {
    "de": 77582,
    "en": 68506,
    "es": 70571,
    "es-419": 70762,
    "fr": 74892,
    "it": 71017,
    "ja": 29349,
    "ko": 31966,
    "pl": 68844,
    "pt-BR": 68373,
    "ru": 61433,
    "th": 59665,
    "tr": 63855,
    "zh-Hans": 23687,
    "zh-Hant": 22683,
}
EXPECTED_TABLES = {
    "BarTalk": 200, "Bar_Femme": 36, "Bar_Souls": 162, "Battle": 235,
    "DEMO": 5, "Drink": 12, "EndingCall": 26, "Event": 200,
    "FamRule": 38, "Help": 14, "Item": 38, "Past": 26,
    "SoulsSkill": 108, "System": 33, "Trick": 72, "Trophy": 70, "UI": 172,
}
SAMPLE_KEY = "TROPHY.TROPHY_01_NAME"
SAMPLE_VALUES = {
    "de": "Der erste Toast",
    "en": "First Toast",
    "es": "Esa primera vez que brindamos.",
    "es-419": "El primer brindis",
    "fr": "Premier toast",
    "it": "Il primo brindisi",
    "ja": "はじめての乾杯",
    "ko": "첫 번째 건배",
    "pl": "Pierwszy toast.",
    "pt-BR": "Primeiro Brinde",
    "ru": "Первый тост",
    "th": "ชนแก้วครั้งแรก",
    "tr": "İlk Kadeh",
    "zh-Hans": "初次干杯",
    "zh-Hant": "初次乾杯",
}
PLACEHOLDER_KEYS = (
    "SYS_05BTN_MNU.SYS_05BTN_MNU_051",
    "SYS_05BTN_TURN.SYS_05BTN_TURN_000",
    "SYS_05BTN_TURN.SYS_05BTN_TURN_010",
)
EXPECTED_CHAINS = {
    "de": ["de", "en"],
    "en": ["en"],
    "es": ["es", "en"],
    "es-419": ["es-419", "es", "en"],
    "fr": ["fr", "en"],
    "it": ["it", "en"],
    "ja": ["ja", "en"],
    "ko": ["ko", "en"],
    "pl": ["pl", "en"],
    "pt-BR": ["pt-BR", "en", "pt"],
    "ru": ["ru", "en"],
    "th": ["th", "en"],
    "tr": ["tr", "en"],
    "zh-Hans": ["zh-Hans", "en", "zh"],
    "zh-Hant": ["zh-Hant", "en", "zh"],
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_json(rel_path: str):
    return json.loads((REPO_ROOT / rel_path).read_text(encoding="utf-8"))


def make_mini_repo(tmp: str) -> Path:
    """Copy only the inputs/schemas/outputs required by compile_outputs into tmp."""
    root = Path(tmp)
    rels = [rel for _role, rel in cl.SOURCE_SPECS] + [
        cl.RUNTIME_SCHEMA_PATH,
        cl.INDEX_SCHEMA_PATH,
        cl.PAYLOAD_PATH,
        cl.INDEX_PATH,
        cl.FRAGMENT_PATH,
    ]
    for rel in rels:
        dst = root / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REPO_ROOT / rel, dst)
    return root


class CompileLocalizationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.outputs = cl.compile_outputs(REPO_ROOT)
        cls.payload_bytes = cls.outputs[cl.PAYLOAD_PATH]
        cls.payload = json.loads(cls.payload_bytes.decode("utf-8"))
        cls.index = read_json(cl.INDEX_PATH)
        cls.fragment = read_json(cl.FRAGMENT_PATH)
        cls.entries = cls.payload["entries"]
        cls.runtime_schema = cl._load_schema(REPO_ROOT, cl.RUNTIME_SCHEMA_PATH)
        cls.index_schema = cl._load_schema(REPO_ROOT, cl.INDEX_SCHEMA_PATH)

    def test_committed_outputs_match_compiler_and_are_deterministic(self):
        for rel, expected in self.outputs.items():
            actual = (REPO_ROOT / rel).read_bytes()
            self.assertEqual(actual, expected, rel)
            self.assertTrue(actual.endswith(b"\n"), rel)
            self.assertNotIn(b"\r", actual, rel)
        self.assertEqual(cl.compile_outputs(REPO_ROOT), self.outputs)
        self.assertEqual(len(self.payload_bytes), EXPECTED_PAYLOAD_BYTES)
        self.assertEqual(sha256_bytes(self.payload_bytes), EXPECTED_PAYLOAD_SHA256)
        self.assertEqual(
            self.payload_bytes,
            json.dumps(
                self.payload, ensure_ascii=False, separators=(",", ":"), sort_keys=False
            ).encode("utf-8")
            + b"\n",
        )
        self.assertEqual(
            list(self.payload.keys()),
            ["format", "version", "default_language", "languages", "fallback", "entries"],
        )
        self.assertEqual(self.payload["format"], "dg-loc")
        self.assertEqual(self.payload["version"], 1)
        self.assertEqual(self.payload["default_language"], "en")
        self.assertEqual(self.payload["languages"], list(cl.LANGUAGES))
        self.assertEqual(list(self.entries.keys()), sorted(self.entries.keys()))
        for key, translations in self.entries.items():
            self.assertEqual(list(translations.keys()), list(cl.LANGUAGES), key)
        self.assertEqual(list(self.payload["fallback"].keys()), sorted(cl.FALLBACK_MAP))
        self.assertNotIn("en", self.payload["fallback"])
        for base, targets in self.payload["fallback"].items():
            self.assertEqual(targets, list(cl.FALLBACK_MAP[base]))
            for target in targets:
                self.assertIn(target, cl.LANGUAGES)

    def test_counts_and_language_coverage(self):
        self.assertEqual(len(self.entries), 1447)
        self.assertEqual(len(self.payload["languages"]), 15)
        slots = sum(len(v) for v in self.entries.values())
        self.assertEqual(slots, 21705)
        self.assertTrue(all(isinstance(v, str) and len(v) > 0 for e in self.entries.values() for v in e.values()))
        unique_values = {v for e in self.entries.values() for v in e.values()}
        self.assertEqual(len(unique_values), 18664)
        self.assertEqual(slots - len(unique_values), 3041)
        self.assertEqual(sum(len(v) for e in self.entries.values() for v in e.values()), 863185)
        self.assertEqual(
            {lang: sum(len(e[lang]) for e in self.entries.values()) for lang in cl.LANGUAGES},
            EXPECTED_LANG_CHARS,
        )
        for lang in cl.LANGUAGES:
            self.assertEqual(sum(1 for e in self.entries.values() if lang in e), 1447)
            self.assertEqual(sum(1 for e in self.entries.values() if e[lang] == ""), 0)
            self.assertEqual(self.index["languages_stats"][lang]["characters"], EXPECTED_LANG_CHARS[lang])
            self.assertEqual(self.index["languages_stats"][lang]["values"], 1447)
        cov = self.index["coverage"]
        self.assertEqual(cov["keys"], 1447)
        self.assertEqual(cov["languages"], 15)
        self.assertEqual(cov["slots"], 21705)
        self.assertEqual(cov["present"], 21705)
        self.assertEqual(cov["missing"], 0)
        self.assertEqual(cov["empty"], 0)
        self.assertTrue(cov["complete"])
        self.assertEqual(cov["unique_values"], 18664)
        self.assertEqual(cov["duplicate_value_occurrences"], 3041)
        self.assertEqual(set(cov["missing_by_language"]), set(cl.LANGUAGES))
        self.assertEqual(set(cov["empty_by_language"]), set(cl.LANGUAGES))
        self.assertTrue(all(v == 0 for v in cov["missing_by_language"].values()))
        self.assertTrue(all(v == 0 for v in cov["empty_by_language"].values()))
        self.assertEqual(self.index["totals"]["tables"], 17)
        self.assertEqual(self.index["totals"]["namespaces"], 105)
        self.assertEqual(self.index["totals"]["characters"], 863185)
        table_map = {row["table"]: row for row in self.index["tables"]}
        self.assertEqual(set(table_map), set(EXPECTED_TABLES))
        self.assertEqual({t: row["keys"] for t, row in table_map.items()}, EXPECTED_TABLES)
        self.assertEqual(sum(row["keys"] for row in table_map.values()), 1447)
        self.assertEqual(sum(row["values"] for row in table_map.values()), 21705)
        self.assertEqual(sum(row["characters"] for row in table_map.values()), 863185)
        for row in table_map.values():
            self.assertEqual(row["values"], row["keys"] * 15)
            self.assertEqual(row["namespace_count"], len(row["namespaces"]))
        ns = self.index["namespaces"]
        self.assertEqual(ns["table_qualified"], 105)
        self.assertEqual(ns["unique_raw"], 101)
        self.assertEqual(
            [(r["namespace"], r["tables"]) for r in ns["raw_reused_across_tables"]],
            [
                ("SOULS_COMMON", ["Bar_Souls", "SoulsSkill"]),
                ("SOULS_SPECIAL", ["Bar_Souls", "SoulsSkill"]),
                ("SOULS_UNIQUE", ["Bar_Souls", "SoulsSkill"]),
                ("SYS_CONTINUE", ["System", "UI"]),
            ],
        )
        ui = self.index["ui_languages"]
        self.assertEqual([row["order"] for row in ui], list(range(15)))
        self.assertEqual(
            [row["id"] for row in ui],
            ["en", "ja", "zh-Hans", "zh-Hant", "ko", "ru", "fr", "de",
             "es", "es-419", "it", "pt-BR", "pl", "tr", "th"],
        )
        self.assertEqual({row["id"] for row in ui}, set(cl.LANGUAGES))
        for row in ui:
            self.assertEqual(set(self.entries[row["key"]].values()), {row["ui_label"]})
        es_row = next(row for row in ui if row["id"] == "es")
        self.assertEqual(es_row["supported_language_culture"], "es-ES")
        self.assertEqual(self.index["language_aliases"], {"es-ES": "es"})

    def test_sample_keys_cover_all_fifteen_languages(self):
        self.assertEqual(set(self.entries[SAMPLE_KEY]), set(cl.LANGUAGES))
        self.assertEqual(self.entries[SAMPLE_KEY], SAMPLE_VALUES)
        self.assertEqual(len(SAMPLE_VALUES), 15)
        for key in PLACEHOLDER_KEYS:
            self.assertEqual(set(self.entries[key]), set(cl.LANGUAGES))
            for lang in cl.LANGUAGES:
                self.assertIn("{0}", self.entries[key][lang], f"{key}/{lang}")
        ph = self.index["placeholders"]
        self.assertEqual(ph["tokens"], ["{0}"])
        self.assertEqual(ph["value_count"], 45)
        self.assertEqual(ph["keys"], list(PLACEHOLDER_KEYS))
        self.assertEqual(ph["percent_sign_values"], 225)
        self.assertEqual(ph["printf_style_format_values"], 0)
        self.assertEqual(ph["html_xml_tag_like_values"], 0)

    def test_roundtrip_against_e07_sources(self):
        long_path = REPO_ROOT / cl.LONG_PATH
        imported = loc_import.import_records(long_path)
        self.assertEqual(imported.default_language, "en")
        self.assertEqual(sorted(imported.languages()), list(cl.LANGUAGES))
        self.assertEqual(imported.fallback, {})
        self.assertEqual(imported.entries, self.entries)
        self.assertEqual(
            imported.render_json().encode("utf-8"),
            (REPO_ROOT / cl.DGLOC_PATH).read_bytes(),
        )
        self.assertEqual(
            imported.render_csv().encode("utf-8"),
            (REPO_ROOT / cl.WIDE_CSV_PATH).read_bytes(),
        )
        dgloc = read_json(cl.DGLOC_PATH)
        self.assertEqual(dgloc["format"], "dg-loc")
        self.assertEqual(dgloc["version"], 1)
        self.assertEqual(dgloc["entries"], self.entries)
        self.assertFalse(dgloc.get("fallback"))
        with (REPO_ROOT / cl.WIDE_CSV_PATH).open("r", encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            self.assertEqual(
                reader.fieldnames, ["key", "en"] + [lang for lang in cl.LANGUAGES if lang != "en"]
            )
            rows = list(reader)
        self.assertEqual(len(rows), 1447)
        for row in rows:
            key = row.pop("key")
            self.assertEqual(row, self.entries[key], key)
        # Long JSON records: independent direct scan (namespace + raw key join).
        long_obj = read_json(cl.LONG_PATH)
        self.assertEqual(len(long_obj["records"]), 21705)
        direct = {}
        for rec in long_obj["records"]:
            key = f"{rec['namespace']}.{rec['key']}"
            direct.setdefault(key, {})[rec["lang"]] = rec["text"]
        self.assertEqual(direct, self.entries)

    def test_fallback_map_and_lookup_semantics(self):
        self.assertEqual(cl.compute_lookup_chains(cl.LANGUAGES, "en", cl.FALLBACK_MAP), EXPECTED_CHAINS)
        self.assertEqual(self.index["fallback"]["default"], "en")
        self.assertEqual(self.index["fallback"]["map"], self.payload["fallback"])
        self.assertEqual(self.index["fallback"]["lookup_chains"], EXPECTED_CHAINS)
        self.assertEqual(cl._truncation_chain("zh-Hans"), ["zh-Hans", "zh"])
        self.assertEqual(cl._truncation_chain("es-419"), ["es-419", "es"])
        es_es_chain = cl.compute_lookup_chains(("es-ES",), "en", cl.FALLBACK_MAP)["es-ES"]
        self.assertEqual(es_es_chain, ["es-ES", "es", "en"])

        def resolve(table, chains, lang, key):
            for idx, candidate in enumerate(chains[lang]):
                if candidate in table.get(key, {}):
                    return candidate, table[key][candidate], idx
            return None

        # Complete table: every key resolves directly in its requested language.
        for key in self.entries:
            for lang in cl.LANGUAGES:
                got = resolve(self.entries, EXPECTED_CHAINS, lang, key)
                self.assertIsNotNone(got)
                self.assertEqual(got[0], lang)
                self.assertEqual(got[2], 0)
        # Missing entries exercise fallback ordering without mutating the payload.
        sample = {SAMPLE_KEY: dict(self.entries[SAMPLE_KEY])}
        self.assertEqual(resolve(sample, EXPECTED_CHAINS, "de", SAMPLE_KEY)[0], "de")
        del sample[SAMPLE_KEY]["de"]
        self.assertEqual(resolve(sample, EXPECTED_CHAINS, "de", SAMPLE_KEY)[0], "en")
        sample = {SAMPLE_KEY: dict(self.entries[SAMPLE_KEY])}
        del sample[SAMPLE_KEY]["es-419"]
        self.assertEqual(resolve(sample, EXPECTED_CHAINS, "es-419", SAMPLE_KEY)[0], "es")
        del sample[SAMPLE_KEY]["es"]
        self.assertEqual(resolve(sample, EXPECTED_CHAINS, "es-419", SAMPLE_KEY)[0], "en")
        sample = {SAMPLE_KEY: dict(self.entries[SAMPLE_KEY])}
        del sample[SAMPLE_KEY]["zh-Hans"]
        self.assertEqual(resolve(sample, EXPECTED_CHAINS, "zh-Hans", SAMPLE_KEY)[0], "en")
        del sample[SAMPLE_KEY]["en"]
        self.assertIsNone(resolve(sample, EXPECTED_CHAINS, "zh-Hans", SAMPLE_KEY))
        # UI culture es-ES resolves through truncation to the es column.
        sample = {SAMPLE_KEY: dict(self.entries[SAMPLE_KEY])}
        self.assertEqual(resolve(sample, {"es-ES": es_es_chain}, "es-ES", SAMPLE_KEY)[0], "es")

    def test_schema_validation_and_tamper_rejection(self):
        self.assertEqual(ccd.validate_schema(self.payload, self.runtime_schema), [])
        self.assertEqual(ccd.validate_schema(self.index, self.index_schema), [])

        def bad_payload(mutate):
            obj = copy.deepcopy(self.payload)
            mutate(obj)
            return ccd.validate_schema(obj, self.runtime_schema)

        self.assertTrue(bad_payload(lambda p: p.__setitem__("format", "loc")))
        self.assertTrue(bad_payload(lambda p: p.__setitem__("version", 2)))
        self.assertTrue(bad_payload(lambda p: p["languages"].pop()))
        self.assertTrue(bad_payload(lambda p: p["fallback"].__setitem__("en", ["de"])))
        self.assertTrue(bad_payload(lambda p: p["fallback"].__setitem__("de", ["fr"])))
        self.assertTrue(bad_payload(lambda p: p["entries"].pop(SAMPLE_KEY)))
        self.assertTrue(bad_payload(lambda p: p["entries"][SAMPLE_KEY].pop("ja")))
        self.assertTrue(bad_payload(lambda p: p["entries"][SAMPLE_KEY].__setitem__("en", "")))
        self.assertTrue(bad_payload(lambda p: p["entries"].__setitem__("NO_DOT", dict(SAMPLE_VALUES))))
        self.assertTrue(bad_payload(lambda p: p.pop("entries")))

        def bad_index(mutate):
            obj = copy.deepcopy(self.index)
            mutate(obj)
            return ccd.validate_schema(obj, self.index_schema)

        self.assertTrue(bad_index(lambda i: i.__setitem__("schema", "bad")))
        self.assertTrue(bad_index(lambda i: i["artifact"].__setitem__("sha256", "xyz")))
        self.assertTrue(bad_index(lambda i: i["totals"].__setitem__("characters", 1)))
        self.assertTrue(bad_index(lambda i: i["coverage"].__setitem__("missing", 1)))
        self.assertTrue(bad_index(lambda i: i.pop("tables")))
        self.assertTrue(bad_index(lambda i: i["ui_languages"][0].__setitem__("order", 99)))
        self.assertTrue(bad_index(lambda i: i["locres_excluded"].__setitem__("values_committed", True)))

    def test_fragment_and_index_provenance(self):
        frag = self.fragment
        self.assertEqual(frag["schema"], "dg.asset-fragment/1")
        self.assertEqual(frag["producer"], "x04-localization/1.0")
        self.assertEqual(frag["source_root"], "../..")
        self.assertEqual(frag["generated_utc"], FIXED_UTC)
        self.assertEqual(len(frag["entries"]), 1)
        entry = frag["entries"][0]
        self.assertEqual(entry["path"], "data/localization/strings")
        self.assertEqual(entry["type"], "data")
        self.assertEqual(entry["format"], "json")
        self.assertEqual(entry["source"], cl.PAYLOAD_PATH)
        self.assertEqual(entry["residency"], "preload")
        self.assertEqual(entry["priority"], 60)
        self.assertEqual(
            entry["meta"],
            {"dataset": "localization", "encoding": "utf-8", "schema": "dg-loc/1"},
        )
        self.assertEqual(entry["sha256"], EXPECTED_PAYLOAD_SHA256)
        self.assertEqual(entry["raw_size"], EXPECTED_PAYLOAD_BYTES)
        self.assertTrue(entry["note"])
        self.assertTrue(
            ((REPO_ROOT / cl.FRAGMENT_PATH).parent / frag["source_root"] / entry["source"]).resolve().is_file()
        )

        idx = self.index
        self.assertEqual(idx["schema"], "dg.localization.index/1")
        self.assertEqual(idx["producer"], "x04-localization/1.0")
        self.assertEqual(idx["artifact"]["path"], cl.PAYLOAD_PATH)
        self.assertEqual(idx["artifact"]["bytes"], EXPECTED_PAYLOAD_BYTES)
        self.assertEqual(idx["artifact"]["sha256"], EXPECTED_PAYLOAD_SHA256)
        self.assertEqual(idx["artifact"]["fallback_entries"], 14)
        expected_roles = [role for role, _rel in cl.SOURCE_SPECS]
        self.assertEqual([row["role"] for row in idx["sources"]], expected_roles)
        self.assertEqual(len(idx["sources"]), 8)
        for row in idx["sources"]:
            data = (REPO_ROOT / row["path"]).read_bytes()
            self.assertEqual(row["bytes"], len(data), row["path"])
            self.assertEqual(row["sha256"], sha256_bytes(data), row["path"])
        self.assertTrue(all(v is True for k, v in idx["validation"].items() if isinstance(v, bool)))
        self.assertEqual(idx["locres_excluded"]["locres_file_count"], 49)
        self.assertEqual(idx["locres_excluded"]["locres_entry_count"], 863621)
        self.assertFalse(idx["locres_excluded"]["values_committed"])
        self.assertEqual(idx["locres_excluded"]["overlap_key_count"], 0)
        self.assertEqual(idx["locres_excluded"]["missing_game_languages_in_locres"], ["th", "zh-Hant"])
        anomalies = idx["anomalies"]
        self.assertEqual(anomalies["leading_whitespace_values"], 0)
        self.assertEqual(anomalies["trailing_whitespace_values"], 4)
        self.assertEqual(len(anomalies["trailing_whitespace"]), 4)
        self.assertTrue(all(row["language"] == "ja" for row in anomalies["trailing_whitespace"]))
        self.assertEqual(
            {row["key"]: row["last_codepoint"] for row in anomalies["trailing_whitespace"]},
            {
                "DEMO_LAST.DEMO_LAST_EXPLANATION": "U+000A",
                "SYS_SELECT.SYS_SELECT_DIFFICULTY_01_TEXT": "U+000A",
                "SYS_SELECT.SYS_SELECT_DIFFICULTY_02_TEXT": "U+000A",
                "SYS_VERSION.SYS_VERSION_DEMO_000": "U+0020",
            },
        )
        self.assertEqual(anomalies["control_chars"], {"U+000A": 7078})
        self.assertEqual(anomalies["non_bmp_char_occurrences"], 0)
        self.assertEqual(anomalies["replacement_char_occurrences"], 0)
        self.assertEqual(anomalies["nfc_violations"], 0)
        self.assertTrue(anomalies["all_values_nfc"])

    def test_build_manifest_accepts_fragment(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            manifest_path = tmp_path / "manifest.json"
            proc = subprocess.run(
                [
                    sys.executable,
                    str(BUILD_TOOL),
                    "--fragment", str(REPO_ROOT / cl.FRAGMENT_PATH),
                    "--out", str(manifest_path),
                    "--generated-utc", FIXED_UTC,
                    "--verify", "--no-jsonschema", "--json",
                ],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
            summary = json.loads(proc.stdout)
            self.assertTrue(summary["verified"])
            self.assertEqual(summary["entries"], 1)
            self.assertEqual(summary["fragment_entries"], 1)
            self.assertEqual(summary["duplicates_removed"], 0)
            self.assertEqual(summary["loose_entries"], 0)
            self.assertEqual(summary["total_bytes"], summary["pack_bytes"])
            self.assertEqual(len(summary["packs"]), 1)
            pack = summary["packs"][0]
            self.assertEqual(pack["id"], "data")
            self.assertEqual(pack["kind"], "data")
            self.assertEqual(pack["zlib_entries"], 1)
            self.assertEqual(pack["stored_entries"], 0)
            self.assertLess(pack["bytes"], EXPECTED_PAYLOAD_BYTES)
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            self.assertEqual(manifest["schema"], "dg.asset-manifest/1")
            self.assertEqual(len(manifest["entries"]), 1)
            stored = manifest["entries"][0]
            self.assertEqual(stored["path"], "data/localization/strings")
            self.assertEqual(stored["type"], "data")
            self.assertEqual(stored["format"], "json")
            self.assertEqual(stored["sha256"], EXPECTED_PAYLOAD_SHA256)
            self.assertEqual(stored["raw_size"], EXPECTED_PAYLOAD_BYTES)
            self.assertEqual(stored["residency"], "preload")
            self.assertEqual(stored["priority"], 60)
            self.assertEqual(stored["storage"], "pack")
            self.assertEqual(
                stored["meta"],
                {"dataset": "localization", "encoding": "utf-8", "schema": "dg-loc/1"},
            )
            self.assertTrue((tmp_path / "packs" / "data.dgpack").is_file())
            validate = subprocess.run(
                [
                    sys.executable, str(VALIDATOR_TOOL), str(manifest_path),
                    "--root", str(tmp_path), "--verify-payloads", "--no-jsonschema",
                ],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
            )
            self.assertEqual(validate.returncode, 0, validate.stderr + validate.stdout)
            self.assertIn("payloads=verified", validate.stdout + validate.stderr)

    def test_cli_check_and_write_modes_with_tamper_rejection(self):
        proc = subprocess.run(
            [sys.executable, str(TOOL), "--check", "--quiet"],
            cwd=str(REPO_ROOT), capture_output=True, text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
        self.assertEqual(proc.stdout, "")
        proc = subprocess.run(
            [sys.executable, str(TOOL), "--check"],
            cwd=str(REPO_ROOT), capture_output=True, text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
        self.assertIn(EXPECTED_PAYLOAD_SHA256, proc.stdout)
        self.assertIn("ok data/localization/index.json", proc.stdout)
        self.assertIn("ok analysis/localization/localization_fragment.json", proc.stdout)

        with tempfile.TemporaryDirectory() as tmp:
            root = make_mini_repo(tmp)
            tampered = root / cl.PAYLOAD_PATH
            original = tampered.read_bytes()
            tampered.write_bytes(original + b" ")
            proc = subprocess.run(
                [sys.executable, str(TOOL), "--repo-root", str(root), "--check", "--quiet"],
                cwd=str(REPO_ROOT), capture_output=True, text=True,
            )
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            self.assertIn("mismatch: data/localization/localization.json", proc.stderr)
            tampered.write_bytes(original)
            (root / cl.INDEX_PATH).write_bytes((root / cl.INDEX_PATH).read_bytes() + b"\n")
            proc = subprocess.run(
                [sys.executable, str(TOOL), "--repo-root", str(root), "--check", "--quiet"],
                cwd=str(REPO_ROOT), capture_output=True, text=True,
            )
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            self.assertIn("mismatch: data/localization/index.json", proc.stderr)
            (root / cl.INDEX_PATH).unlink()
            proc = subprocess.run(
                [sys.executable, str(TOOL), "--repo-root", str(root), "--check", "--quiet"],
                cwd=str(REPO_ROOT), capture_output=True, text=True,
            )
            self.assertEqual(proc.returncode, 1)
            self.assertIn("missing: data/localization/index.json", proc.stderr)

            # Write mode repairs/regenerates deterministically in the temp repo.
            proc = subprocess.run(
                [sys.executable, str(TOOL), "--repo-root", str(root), "--quiet"],
                cwd=str(REPO_ROOT), capture_output=True, text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
            for rel, expected in self.outputs.items():
                self.assertEqual((root / rel).read_bytes(), expected, rel)
            proc = subprocess.run(
                [sys.executable, str(TOOL), "--repo-root", str(root), "--check", "--quiet"],
                cwd=str(REPO_ROOT), capture_output=True, text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)

    def test_compiler_rejects_tampered_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_mini_repo(tmp)
            long_path = root / cl.LONG_PATH
            obj = json.loads(long_path.read_text(encoding="utf-8"))
            obj["records"][0]["text"] += "!"
            long_path.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")
            with self.assertRaises(cl.CompileError):
                cl.compile_outputs(root)
        with tempfile.TemporaryDirectory() as tmp:
            root = make_mini_repo(tmp)
            agg_path = root / cl.AGGREGATES_PATH
            obj = json.loads(agg_path.read_text(encoding="utf-8"))
            obj["totals"]["characters"] += 1
            agg_path.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")
            with self.assertRaises(cl.CompileError):
                cl.compile_outputs(root)
        with tempfile.TemporaryDirectory() as tmp:
            root = make_mini_repo(tmp)
            map_path = root / cl.MAP_PATH
            obj = json.loads(map_path.read_text(encoding="utf-8"))
            obj["languages"][0]["supported_language_culture"] = "xx"
            map_path.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")
            with self.assertRaises(cl.CompileError):
                cl.compile_outputs(root)


if __name__ == "__main__":
    unittest.main()
