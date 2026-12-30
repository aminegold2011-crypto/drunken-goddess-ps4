#!/usr/bin/env python3
"""Determinism, schema, count and referential-integrity tests for task x05.

Run from the repository root:

  python tests/assets/test_compile_gameplay_data.py -v
  python -m unittest discover -s tests/assets -p "test_compile_gameplay_data.py" -v

The tests are stdlib-only and read the committed clean-room sources
(analysis/gameplay/extracted/, analysis/gameplay/data_assets.json) and compiled
outputs under data/gameplay/ and analysis/gameplay/. No original game files are
required or read.
"""
from __future__ import annotations

import contextlib
import copy
import hashlib
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
TOOLS_ASSETS = REPO_ROOT / "tools" / "assets"
for _p in (str(TOOLS_ASSETS),):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import compile_gameplay_data as cgd  # noqa: E402
from gameplay_compile.common import (  # noqa: E402
    EXPECTED_CENSUS_ROWS,
    EXPECTED_INDEXED_FILES,
    EXPECTED_LANGUAGES,
    EXPECTED_TEXT_KEYS,
    INDEX_SCHEMA,
    PRODUCER,
    CompileError,
    schema_name,
)

TOOL = TOOLS_ASSETS / "compile_gameplay_data.py"
BUILD_TOOL = TOOLS_ASSETS / "build_manifest.py"
VALIDATOR_TOOL = REPO_ROOT / "tools" / "ps4" / "validate_asset_manifest.py"
EXTRACTED = REPO_ROOT / "analysis" / "gameplay" / "extracted"
CENSUS = REPO_ROOT / "analysis" / "gameplay" / "data_assets.json"
FIXED_UTC = "2026-12-29T00:00:00Z"
DATASET_NAMES = sorted(spec.name for spec in cgd.DATASET_SPECS)
SPEC_BY_NAME = {spec.name: spec for spec in cgd.DATASET_SPECS}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_json(path: Path | str):
    p = Path(path)
    if not p.is_absolute():
        p = REPO_ROOT / p
    return json.loads(p.read_text(encoding="utf-8"))


def dataset_path(name: str) -> Path:
    return REPO_ROOT / "data" / "gameplay" / f"{name}.json"


def dataset_obj(name: str):
    return read_json(dataset_path(name))


def fragment_entries_by_dataset(fragment: dict) -> dict[str, dict]:
    return {e["meta"]["dataset"]: e for e in fragment["entries"]}


def walk_text_refs(value, out: list[tuple[str, str]]) -> None:
    if isinstance(value, dict):
        if (
            len(value) == 2
            and isinstance(value.get("table"), str)
            and isinstance(value.get("key"), str)
        ):
            out.append((value["table"], value["key"]))
            return
        for v in value.values():
            walk_text_refs(v, out)
    elif isinstance(value, list):
        for v in value:
            walk_text_refs(v, out)


class CompileOutputTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = cgd.compile_all()
        cls.index = read_json(REPO_ROOT / cgd.DEFAULT_INDEX)
        cls.fragment = read_json(REPO_ROOT / cgd.DEFAULT_FRAGMENT)
        cls.extracted_index_raw = (EXTRACTED / "index.json").read_bytes()
        cls.census_raw = CENSUS.read_bytes()

    def test_dataset_registry(self):
        self.assertEqual(len(cgd.DATASET_SPECS), 25)
        self.assertEqual(len(set(DATASET_NAMES)), 25)
        self.assertEqual(
            DATASET_NAMES,
            [
                "asset_census",
                "audio_metadata",
                "bar_rules",
                "chobi_assets",
                "config",
                "curves",
                "decks",
                "diagnostics",
                "drinks",
                "fam_animations",
                "fam_mouth_table",
                "fam_rules",
                "level_looks",
                "levels",
                "localization_keys",
                "nega_pulse",
                "r03_bundle",
                "scoring",
                "script_metadata",
                "search_mode",
                "skill_items",
                "souls",
                "text",
                "tips",
                "ui_metadata",
            ],
        )
        cgd._validate_specs()
        resident = [s.name for s in cgd.DATASET_SPECS if s.residency == "resident"]
        self.assertEqual(resident, ["config"])
        raw_root = [s.name for s in cgd.DATASET_SPECS if s.raw_root]
        self.assertEqual(raw_root, ["r03_bundle"])
        logical_paths = {f"gameplay/{s.name}" for s in cgd.DATASET_SPECS}
        for spec in cgd.DATASET_SPECS:
            self.assertGreaterEqual(spec.priority, 0)
            self.assertLessEqual(spec.priority, 255)
            self.assertEqual(len(spec.deps), len(set(spec.deps)), spec.name)
            for dep in spec.deps:
                self.assertIn(dep, logical_paths, spec.name)
                self.assertNotEqual(dep, f"gameplay/{spec.name}", spec.name)

    def test_committed_outputs_match_compiler(self):
        for name in DATASET_NAMES:
            path = dataset_path(name)
            self.assertTrue(path.is_file(), f"missing committed dataset {path}")
            self.assertEqual(
                path.read_bytes(),
                self.result.datasets[name].data,
                f"{name}.json differs from compiler output",
            )
        self.assertEqual(
            (REPO_ROOT / cgd.DEFAULT_INDEX).read_bytes(), self.result.index_bytes
        )
        self.assertEqual(
            (REPO_ROOT / cgd.DEFAULT_FRAGMENT).read_bytes(),
            self.result.fragment_bytes,
        )
        on_disk = sorted(p.name for p in (REPO_ROOT / "data" / "gameplay").glob("*.json"))
        expected = sorted([f"{n}.json" for n in DATASET_NAMES] + ["index.json"])
        self.assertEqual(on_disk, expected)
        self.assertEqual(len(expected), 26)
        self.assertEqual(
            sum(len(self.result.datasets[n].data) for n in DATASET_NAMES),
            3996521,
        )
        self.assertEqual(len(self.result.index_bytes), 13794)
        self.assertEqual(len(self.result.fragment_bytes), 9607)

    def test_check_cli_succeeds(self):
        proc = subprocess.run(
            [sys.executable, str(TOOL), "--check"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
        self.assertIn("check ok: 25 datasets, index, and fragment", proc.stdout)
        self.assertIn(self.result.index_sha256[:12], proc.stdout)
        self.assertIn(self.result.fragment_sha256[:12], proc.stdout)

        proc_json = subprocess.run(
            [sys.executable, str(TOOL), "--check", "--json"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc_json.returncode, 0, proc_json.stderr + proc_json.stdout)
        summary = json.loads(proc_json.stdout)
        self.assertTrue(summary["ok"])
        self.assertEqual(summary["producer"], PRODUCER)
        self.assertEqual(len(summary["datasets"]), 25)
        self.assertEqual(summary["totalDatasetBytes"], 3996521)
        self.assertEqual(summary["indexBytes"], 13794)
        self.assertEqual(summary["indexSha256"], self.result.index_sha256)
        self.assertEqual(summary["fragmentBytes"], 9607)
        self.assertEqual(summary["fragmentSha256"], self.result.fragment_sha256)
        self.assertEqual(
            summary["source"],
            {
                "extractedIndexSha256": self.result.inputs.index_sha,
                "censusSha256": self.result.inputs.census_sha,
            },
        )

    def test_check_outputs_detects_missing_modified_and_extra_files(self):
        result = self.result
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out = root / "data"
            index_path = out / "index.json"
            fragment_path = root / "gameplay_fragment.json"
            stats = cgd.write_outputs(result, out, index_path, fragment_path)
            self.assertEqual(stats["datasets"], 25)
            self.assertEqual(cgd.check_outputs(result, out, index_path, fragment_path), [])

            target = out / "drinks.json"
            original = target.read_bytes()
            target.write_bytes(original + b" ")
            problems = cgd.check_outputs(result, out, index_path, fragment_path)
            self.assertTrue(
                any("dataset drift" in p and "drinks.json" in p for p in problems),
                problems,
            )
            target.unlink()
            problems = cgd.check_outputs(result, out, index_path, fragment_path)
            self.assertTrue(
                any("missing dataset file" in p and "drinks.json" in p for p in problems),
                problems,
            )
            target.write_bytes(original)

            original_index = index_path.read_bytes()
            index_path.write_bytes(original_index + b"\n")
            problems = cgd.check_outputs(result, out, index_path, fragment_path)
            self.assertTrue(any("index drift" in p for p in problems), problems)
            index_path.unlink()
            problems = cgd.check_outputs(result, out, index_path, fragment_path)
            self.assertTrue(any("missing index file" in p for p in problems), problems)
            index_path.write_bytes(original_index)

            original_fragment = fragment_path.read_bytes()
            fragment_path.write_bytes(original_fragment + b"\n")
            problems = cgd.check_outputs(result, out, index_path, fragment_path)
            self.assertTrue(any("fragment drift" in p for p in problems), problems)
            fragment_path.unlink()
            problems = cgd.check_outputs(result, out, index_path, fragment_path)
            self.assertTrue(any("missing fragment file" in p for p in problems), problems)
            fragment_path.write_bytes(original_fragment)

            extra = out / "unexpected.json"
            extra.write_bytes(b"{}\n")
            problems = cgd.check_outputs(result, out, index_path, fragment_path)
            self.assertTrue(
                any("unexpected extra json file(s)" in p for p in problems), problems
            )
            extra.unlink()
            self.assertEqual(cgd.check_outputs(result, out, index_path, fragment_path), [])

    def test_check_cli_returns_nonzero_on_drift(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out = root / "data"
            index_path = out / "index.json"
            fragment_path = root / "gameplay_fragment.json"
            cgd.write_outputs(self.result, out, index_path, fragment_path)
            (out / "config.json").write_bytes(b"tampered\n")
            proc = subprocess.run(
                [
                    sys.executable,
                    str(TOOL),
                    "--check",
                    "--out-dir",
                    str(out),
                    "--index",
                    str(index_path),
                    "--fragment",
                    str(fragment_path),
                ],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 1)
            self.assertEqual(proc.stdout, "")
            self.assertIn("error: dataset drift:", proc.stderr)
            self.assertIn("config.json", proc.stderr)

    def test_outputs_are_canonical_utf8_json(self):
        for name in DATASET_NAMES:
            raw = dataset_path(name).read_bytes()
            self.assertTrue(raw.endswith(b"\n"), name)
            self.assertNotIn(b"\r\n", raw, name)
            parsed = json.loads(raw.decode("utf-8"))
            self.assertEqual(cgd.serialize_json(parsed), raw, name)
        for path in (REPO_ROOT / cgd.DEFAULT_INDEX, REPO_ROOT / cgd.DEFAULT_FRAGMENT):
            raw = path.read_bytes()
            self.assertTrue(raw.endswith(b"\n"), path)
            self.assertNotIn(b"\r\n", raw, path)
            self.assertEqual(cgd.serialize_json(json.loads(raw.decode("utf-8"))), raw)

    def test_envelopes_and_source_hashes(self):
        expected_source = {
            "extractedIndexSha256": sha256_bytes(self.extracted_index_raw),
            "censusSha256": sha256_bytes(self.census_raw),
        }
        self.assertEqual(
            expected_source["extractedIndexSha256"],
            "6d350becf6a20e71068dd5af0510c194a49f8438e65943dbca5d38da901e0bad",
        )
        self.assertEqual(
            expected_source["censusSha256"],
            "abc965127d999ae11dd3b26e654b642bb343886c458656b8f21dd0e5c5df63ba",
        )
        for name in DATASET_NAMES:
            obj = dataset_obj(name)
            if name == "r03_bundle":
                self.assertEqual(sorted(obj), ["schemaVersion", "tables"])
                self.assertEqual(obj["schemaVersion"], 1)
                self.assertEqual(len(obj["tables"]), 9)
                continue
            self.assertEqual(
                sorted(obj),
                ["counts", "data", "generator", "schema", "schemaVersion", "source"],
                name,
            )
            self.assertEqual(obj["schema"], schema_name(name))
            self.assertEqual(obj["schema"], f"dgps4.gameplay.{name}/1")
            self.assertEqual(obj["schemaVersion"], 1)
            self.assertEqual(obj["generator"], PRODUCER)
            self.assertEqual(obj["source"], expected_source)
            self.assertIsInstance(obj["counts"], dict)
            self.assertIsInstance(obj["data"], dict)

    def test_index_matches_payloads_and_sources(self):
        index = self.index
        self.assertEqual(index["schema"], INDEX_SCHEMA)
        self.assertEqual(index["generator"], PRODUCER)
        self.assertEqual(
            index["tool"],
            {
                "name": "tools/assets/compile_gameplay_data.py",
                "producer": PRODUCER,
                "version": "1.0.0",
            },
        )
        self.assertEqual(index["fragment"], "analysis/gameplay/gameplay_fragment.json")
        self.assertEqual(
            index["source"],
            {
                "extracted": "analysis/gameplay/extracted",
                "extractedIndexSha256": self.result.inputs.index_sha,
                "census": "analysis/gameplay/data_assets.json",
                "censusSha256": self.result.inputs.census_sha,
            },
        )
        records = index["datasets"]
        self.assertEqual([r["name"] for r in records], DATASET_NAMES)
        self.assertEqual(len(records), 25)
        for record in records:
            name = record["name"]
            spec = SPEC_BY_NAME[name]
            raw = dataset_path(name).read_bytes()
            compiled = self.result.datasets[name]
            self.assertEqual(
                sorted(record),
                [
                    "bytes",
                    "counts",
                    "deps",
                    "envelope",
                    "format",
                    "logicalPath",
                    "name",
                    "path",
                    "priority",
                    "residency",
                    "schema",
                    "schemaVersion",
                    "sha256",
                ],
            )
            self.assertEqual(record["logicalPath"], f"gameplay/{name}")
            self.assertEqual(record["path"], f"data/gameplay/{name}.json")
            self.assertEqual(record["format"], "json")
            self.assertEqual(record["schema"], schema_name(name))
            self.assertEqual(record["schemaVersion"], 1)
            self.assertEqual(record["envelope"], name != "r03_bundle")
            self.assertEqual(record["bytes"], len(raw))
            self.assertEqual(record["sha256"], sha256_bytes(raw))
            self.assertEqual(record["sha256"], compiled.sha256)
            self.assertEqual(record["residency"], spec.residency)
            self.assertEqual(record["priority"], spec.priority)
            self.assertEqual(record["deps"], sorted(spec.deps))
            self.assertEqual(record["counts"], compiled.counts)
        self.assertNotIn("index", [r["name"] for r in records])
        self.assertEqual(
            self.result.index_sha256,
            "7599992a0de8129b9009191c5d107bb824410f89f42651c2ba57e0ac7ed55686",
        )

    def test_fragment_entries_match_payloads_and_index(self):
        frag = self.fragment
        self.assertEqual(sorted(frag), ["entries", "notes", "producer", "schema", "source_root"])
        self.assertEqual(frag["schema"], "dg.asset-fragment/1")
        self.assertEqual(frag["producer"], PRODUCER)
        self.assertEqual(frag["source_root"], "../..")
        self.assertIn("data/gameplay/index.json", frag["notes"])
        entries = frag["entries"]
        self.assertEqual(len(entries), 25)
        self.assertEqual([e["path"] for e in entries], [f"gameplay/{n}" for n in DATASET_NAMES])
        index_by_name = {r["name"]: r for r in self.index["datasets"]}
        seen_paths = set()
        for entry, name in zip(entries, DATASET_NAMES):
            spec = SPEC_BY_NAME[name]
            raw = dataset_path(name).read_bytes()
            self.assertEqual(
                sorted(entry),
                [
                    "codec",
                    "deps",
                    "format",
                    "meta",
                    "path",
                    "priority",
                    "raw_size",
                    "residency",
                    "sha256",
                    "source",
                    "type",
                ],
            )
            self.assertEqual(entry["path"], f"gameplay/{name}")
            self.assertNotIn(entry["path"], seen_paths)
            seen_paths.add(entry["path"])
            self.assertRegex(
                entry["path"], r"^[a-z0-9][a-z0-9._-]*(/[a-z0-9][a-z0-9._-]*)*$"
            )
            self.assertEqual(entry["type"], "data")
            self.assertEqual(entry["format"], "json")
            self.assertEqual(entry["source"], f"data/gameplay/{name}.json")
            resolved = (
                (REPO_ROOT / cgd.DEFAULT_FRAGMENT).parent / frag["source_root"] / entry["source"]
            ).resolve()
            self.assertTrue(resolved.is_file(), entry["source"])
            self.assertEqual(entry["residency"], spec.residency)
            self.assertEqual(entry["priority"], spec.priority)
            self.assertEqual(entry["codec"], "auto")
            self.assertEqual(
                entry["meta"],
                {
                    "dataset": f"gameplay.{name}",
                    "encoding": "utf-8",
                    "schema": schema_name(name),
                },
            )
            self.assertEqual(entry["deps"], sorted(spec.deps))
            self.assertEqual(entry["sha256"], sha256_bytes(raw))
            self.assertEqual(entry["raw_size"], len(raw))
            self.assertEqual(entry["sha256"], index_by_name[name]["sha256"])
            self.assertEqual(entry["raw_size"], index_by_name[name]["bytes"])
        self.assertEqual(
            [e["residency"] for e in entries],
            ["resident" if n == "config" else "preload" for n in DATASET_NAMES],
        )
        self.assertEqual(
            self.result.fragment_sha256,
            "d1ce65b07b69cfc6784a85b2e95c20de10abccadc02fa6ae2a9a504e4720415c",
        )

    def test_input_drift_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            extracted = root / "extracted"
            census = root / "data_assets.json"
            shutil.copytree(EXTRACTED, extracted)
            shutil.copy2(CENSUS, census)
            # A pristine copy compiles to identical bytes.
            copied_result = cgd.compile_all(extracted, census)
            self.assertEqual(copied_result.index_bytes, self.result.index_bytes)
            self.assertEqual(copied_result.fragment_bytes, self.result.fragment_bytes)

            drinks = extracted / "data" / "drinks.json"
            drinks_original = drinks.read_bytes()
            mutated = drinks_original.replace(b'"DrinkID":10', b'"DrinkID":11', 1)
            self.assertNotEqual(mutated, drinks_original)
            self.assertEqual(len(mutated), len(drinks_original))
            drinks.write_bytes(mutated)
            with self.assertRaises(CompileError) as ctx:
                cgd.compile_all(extracted, census)
            self.assertIn("data/drinks.json", str(ctx.exception))
            self.assertIn("sha256", str(ctx.exception))
            drinks.write_bytes(drinks_original)

            decks = extracted / "data" / "deck_templates.json"
            decks_original = decks.read_bytes()
            decks.unlink()
            with self.assertRaises(CompileError) as ctx:
                cgd.compile_all(extracted, census)
            self.assertIn("data/deck_templates.json", str(ctx.exception))
            decks.write_bytes(decks_original)

            extra = extracted / "data" / "extra.json"
            extra.write_bytes(b"{}\n")
            with self.assertRaises(CompileError) as ctx:
                cgd.compile_all(extracted, census)
            self.assertIn("drift", str(ctx.exception))
            self.assertIn("data/extra.json", str(ctx.exception))
            extra.unlink()

            census_original = census.read_bytes()
            census_doc = json.loads(census_original.decode("utf-8"))
            tampered = copy.deepcopy(census_doc)
            tampered["inventory"].pop()
            census.write_text(json.dumps(tampered), encoding="utf-8")
            with self.assertRaises(CompileError) as ctx:
                cgd.compile_all(extracted, census)
            self.assertIn("405", str(ctx.exception))
            self.assertIn("406", str(ctx.exception))

            tampered = copy.deepcopy(census_doc)
            tampered["summary"]["data_asset_like_total"] = 405
            census.write_text(json.dumps(tampered), encoding="utf-8")
            with self.assertRaises(CompileError) as ctx:
                cgd.compile_all(extracted, census)
            self.assertIn("data_asset_like_total", str(ctx.exception))
            census.write_bytes(census_original)

            # Failed CLI compilation writes no outputs and reports the error.
            tampered = copy.deepcopy(census_doc)
            tampered["inventory"].pop()
            census.write_text(json.dumps(tampered), encoding="utf-8")
            out = root / "out"
            frag = root / "fragment.json"
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                rc = cgd.main(
                    [
                        "--extracted",
                        str(extracted),
                        "--census",
                        str(census),
                        "--out-dir",
                        str(out),
                        "--index",
                        str(out / "index.json"),
                        "--fragment",
                        str(frag),
                    ]
                )
            self.assertEqual(rc, 1)
            self.assertIn("error:", stderr.getvalue())
            self.assertFalse(out.exists())
            self.assertFalse(frag.exists())

    def test_cli_missing_inputs_fail_without_writing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out = root / "out"
            frag = root / "fragment.json"
            proc = subprocess.run(
                [
                    sys.executable,
                    str(TOOL),
                    "--extracted",
                    str(root / "missing_extracted"),
                    "--census",
                    str(root / "missing_census.json"),
                    "--out-dir",
                    str(out),
                    "--index",
                    str(out / "index.json"),
                    "--fragment",
                    str(frag),
                ],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 1)
            self.assertIn("error: e08 extracted index not found", proc.stderr)
            self.assertFalse(out.exists())
            self.assertFalse(frag.exists())

    def test_repeat_compile_is_deterministic(self):
        again = cgd.compile_all()
        for name in DATASET_NAMES:
            self.assertEqual(again.datasets[name].data, self.result.datasets[name].data, name)
            self.assertEqual(again.datasets[name].sha256, self.result.datasets[name].sha256)
        self.assertEqual(again.index_bytes, self.result.index_bytes)
        self.assertEqual(again.fragment_bytes, self.result.fragment_bytes)
        self.assertEqual(again.index_sha256, self.result.index_sha256)
        self.assertEqual(again.fragment_sha256, self.result.fragment_sha256)


class DatasetContentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.objs = {name: dataset_obj(name) for name in DATASET_NAMES}
        cls.ds = {
            name: (obj if name == "r03_bundle" else obj["data"])
            for name, obj in cls.objs.items()
        }
        cls.index = read_json(REPO_ROOT / cgd.DEFAULT_INDEX)
        cls.index_counts = {r["name"]: r["counts"] for r in cls.index["datasets"]}
        cls.counts = {
            name: (cls.index_counts[name] if name == "r03_bundle" else obj["counts"])
            for name, obj in cls.objs.items()
        }
        cls.extracted_index = read_json(EXTRACTED / "index.json")
        cls.text_index = read_json(EXTRACTED / "text" / "index.json")
        cls.census = read_json(CENSUS)

    def test_counts_match_e08_and_b02_sources(self):
        files_on_disk = [p for p in EXTRACTED.rglob("*") if p.is_file()]
        self.assertEqual(len(files_on_disk), 60)
        self.assertEqual(len(self.extracted_index["files"]), EXPECTED_INDEXED_FILES)
        self.assertEqual(self.extracted_index["stats"]["writtenFilesIncludingManifest"], 60)
        self.assertEqual(len(self.census["inventory"]), EXPECTED_CENSUS_ROWS)
        self.assertEqual(len(self.text_index["tables"]), 17)
        self.assertEqual(self.text_index["totalKeys"], EXPECTED_TEXT_KEYS)
        self.assertEqual(self.text_index["languageOrder"], EXPECTED_LANGUAGES)
        self.assertEqual(self.text_index["languageOrder"], self.ds["localization_keys"]["languageOrder"])
        self.assertEqual(self.text_index["languageOrder"], self.ds["text"]["languages"])

        census_ds = self.ds["asset_census"]
        self.assertEqual(len(census_ds["rows"]), 406)
        self.assertEqual(self.counts["asset_census"]["censusRows"], 406)
        self.assertEqual(self.counts["asset_census"]["censusRowsNotExtracted"], 24)
        self.assertEqual(self.counts["asset_census"]["matchedExtracted"], 382)
        self.assertEqual(self.counts["asset_census"]["extractedPrimaryAssets"], 1294)
        self.assertEqual(self.counts["asset_census"]["extractedPrimaryNotInCensus"], 912)
        self.assertEqual(self.counts["asset_census"]["uiInventoryRows"], 214)
        self.assertEqual(sum(self.counts["asset_census"]["tiers"].values()), 406)
        self.assertEqual(sum(self.counts["asset_census"]["categories"].values()), 406)

        loc = self.ds["localization_keys"]
        self.assertEqual(len(loc["keys"]), 1447)
        self.assertEqual(len(loc["tables"]), 17)
        self.assertEqual(sum(t["keyCount"] for t in loc["tables"]), 1447)
        self.assertEqual(
            [t["name"] for t in loc["tables"]],
            sorted(t["name"] for t in loc["tables"]),
        )

        text = self.ds["text"]
        self.assertEqual(len(text["tables"]), 17)
        self.assertEqual(sum(t["entryCount"] for t in text["tables"]), 1447)
        self.assertEqual(self.counts["text"]["localizedStrings"], 1447 * 15)
        self.assertEqual(self.counts["text"]["localizedStrings"], 21705)
        chars = 0
        for table in text["tables"]:
            self.assertEqual(table["languages"], EXPECTED_LANGUAGES)
            self.assertEqual(table["entryCount"], len(table["entries"]))
            keys = [e["key"] for e in table["entries"]]
            self.assertEqual(keys, sorted(keys))
            self.assertEqual(len(keys), len(set(keys)))
            for entry in table["entries"]:
                self.assertEqual(list(entry), ["key", "texts"])
                # Canonical JSON sorts object keys, so `texts` is stored in
                # alphabetical language order; `languages` carries the
                # canonical e08 language order.
                self.assertEqual(sorted(entry["texts"]), sorted(EXPECTED_LANGUAGES))
                chars += sum(len(v) for v in entry["texts"].values())
        self.assertEqual(chars, 863185)
        self.assertEqual(self.counts["text"]["totalCharacters"], chars)

    def test_localization_key_and_text_indexes_are_consistent(self):
        loc = self.ds["localization_keys"]
        text = self.ds["text"]
        loc_pairs = [(r["key"], r["table"]) for r in loc["keys"]]
        self.assertEqual([k for k, _ in loc_pairs], sorted(k for k, _ in loc_pairs))
        self.assertEqual(len({k for k, _ in loc_pairs}), 1447)
        text_pairs = sorted(
            (e["key"], t["name"]) for t in text["tables"] for e in t["entries"]
        )
        self.assertEqual(sorted(loc_pairs), text_pairs)
        self.assertEqual(
            [(t["name"], t["keyCount"]) for t in loc["tables"]],
            [(t["name"], t["entryCount"]) for t in text["tables"]],
        )
        self.assertEqual(
            [t["asset"] for t in loc["tables"]], [t["asset"] for t in text["tables"]]
        )

    def test_drinks_skill_items_and_fam_rules(self):
        drinks = self.ds["drinks"]["drinks"]
        self.assertEqual(len(drinks), 12)
        self.assertEqual([d["drinkId"] for d in drinks], sorted(d["drinkId"] for d in drinks))
        self.assertEqual(self.counts["drinks"]["specialDrinks"], 8)
        self.assertEqual(self.counts["drinks"]["transformOnlyDrinks"], 3)
        self.assertEqual(self.counts["drinks"]["specialSkillLinks"], 7)
        self.assertEqual(sum(len(d["additionalSkills"]) for d in drinks), 36)

        skills = self.ds["skill_items"]["skillItems"]
        self.assertEqual(len(skills), 21)
        skill_assets = {s["asset"] for s in skills}
        self.assertEqual(self.counts["skill_items"]["v2Items"], 18)
        self.assertEqual(self.counts["skill_items"]["legacyItems"], 3)
        self.assertEqual(self.counts["skill_items"]["enabledItems"], 18)
        self.assertEqual(self.counts["skill_items"]["disabledItems"], 3)
        self.assertEqual(self.counts["skill_items"]["duplicateSkillItemIds"], [6, 7, 8])
        self.assertEqual(self.counts["skill_items"]["skillEntries"], 24)
        self.assertEqual(self.counts["skill_items"]["rankEntries"], 48)
        self.assertEqual(self.counts["skill_items"]["effectRefs"], 65)
        for d in drinks:
            for extra in d["additionalSkills"]:
                self.assertIn(extra["skill"], skill_assets)
            if d["additionalSpecialSkill"] is not None:
                self.assertIn(d["additionalSpecialSkill"], skill_assets)

        # Ordering: skillItemId, enabled V2 before disabled legacy, then id.
        ordered = sorted(
            skills,
            key=lambda r: (
                r["skillItemId"],
                0 if r["variant"] == "v2" else 1,
                r["id"],
            ),
        )
        self.assertEqual([s["id"] for s in skills], [s["id"] for s in ordered])
        by_id: dict[int, list[dict]] = {}
        for s in skills:
            by_id.setdefault(s["skillItemId"], []).append(s)
        for dup in (6, 7, 8):
            entries = by_id[dup]
            self.assertEqual([e["variant"] for e in entries], ["v2", "legacy"])
            self.assertTrue(entries[0]["enabled"])
            self.assertFalse(entries[1]["enabled"])
            self.assertNotEqual(entries[0]["id"], entries[1]["id"])
        for s in skills:
            self.assertTrue(s["skills"])
            for skill in s["skills"]:
                ranks = skill["ranks"]
                self.assertEqual([r["rank"] for r in ranks], list(range(len(ranks))))
                if s["enabled"]:
                    self.assertTrue(ranks, s["id"])
                    self.assertEqual(ranks[0]["rank"], 0)
                else:
                    # Disabled legacy placeholders carry no rank payloads.
                    self.assertEqual(s["variant"], "legacy")
                    self.assertEqual(ranks, [])

        fam = self.ds["fam_rules"]
        self.assertEqual(len(fam["skills"]), 19)
        self.assertEqual(self.counts["fam_rules"]["enabledFamSkills"], 16)
        self.assertEqual(self.counts["fam_rules"]["disabledFamSkills"], 3)
        self.assertEqual([s["skillItemId"] for s in fam["skills"]], list(range(1, 20)))
        self.assertEqual(len(fam["skillOrder"]), 18)
        self.assertEqual(fam["skillOrder"], sorted(fam["skillOrder"]))
        self.assertEqual(len(fam["skillDeck"]["items"]), 20)
        self.assertEqual(len(fam["trickCutIn"]["flipbooks"]), 9)
        self.assertEqual(self.counts["fam_rules"]["skillDeckFilledItems"], 0)

    def test_config_decks_bar_rules_scoring_and_search_mode(self):
        config = self.ds["config"]
        rule = config["mainGameRule"]
        self.assertEqual(self.counts["config"]["mainGameRules"], 1)
        self.assertEqual(len(config["characters"]), 2)
        self.assertEqual({c["kind"] for c in config["characters"]}, {"fam", "player"})
        self.assertEqual(len(config["characterSetup"]), 5)
        statuses = {s["id"]: s["status"] for s in config["characterSetup"]}
        self.assertEqual(statuses["Data_PlayerSearch"], "root_decode_failed")
        self.assertEqual(sum(1 for s in statuses.values() if s == "ok"), 4)
        self.assertEqual(
            sum(1 for s in config["characterSetup"] if not s["properties"]), 3
        )
        self.assertEqual([s["asset"] for s in config["characterSetup"]], sorted(s["asset"] for s in config["characterSetup"]))
        self.assertEqual(len(rule["drinkDeckPatterns"]), 4)
        self.assertEqual(len(rule["drinkTransformRules"]), 2)
        self.assertEqual(len(rule["initialUnlockedDrinks"]), 2)
        self.assertEqual(len(rule["gameLevelDatas"]), 5)
        self.assertEqual(len(rule["famSkillItemDataAssets"]), 18)
        self.assertEqual(len(rule["escapeSpecialSouls"]), 3)

        decks = self.ds["decks"]
        self.assertEqual(len(decks["templates"]), 4)
        self.assertEqual([t["id"] for t in decks["templates"]], sorted(t["id"] for t in decks["templates"]))
        self.assertEqual(decks["patterns"], rule["drinkDeckPatterns"])
        self.assertEqual(decks["initialUnlockedDrinks"], rule["initialUnlockedDrinks"])
        self.assertEqual(self.counts["decks"]["deckTemplatesWithOmittedFields"], 2)

        bar = self.ds["bar_rules"]
        self.assertEqual(
            bar["constants"],
            {
                "initialAlcoholMax": 14,
                "maxSearchAvailableCount": 4,
                "searchAvailableCountDenominator": 5,
                "selfDestructUseCount": 3,
                "famAlcoholMaxMultiplier": 1.5,
            },
        )
        self.assertEqual(
            [d["drinkId"] for d in bar["initialUnlockedDrinks"]], [10, 20]
        )
        self.assertEqual(len(bar["transformRules"]), 2)
        self.assertEqual(len(bar["specialItems"]["escapeSpecialSouls"]), 3)
        self.assertEqual(len(bar["specialItems"]["gameLevels"]), 5)
        self.assertEqual(len(bar["specialItems"]["widgetClasses"]), 3)
        self.assertEqual(
            [g["id"] for g in bar["specialItems"]["gameLevels"]],
            [f"DA_GameLevel_{i:02d}" for i in range(1, 6)],
        )
        self.assertEqual(
            bar["specialItems"]["playerLevelDataTable"],
            "/Game/Bacchus/Gameplay/MainGame/DT_PlayerLevelStatus",
        )
        self.assertEqual(bar["hardModifiers"]["famAlcoholMaxMultiplier"], 1.5)
        self.assertEqual(
            bar["hardModifiers"]["famSkillsIgnoringFamAlcoholCondition"][0]["skillItemId"],
            6,
        )

        scoring = self.ds["scoring"]
        rows = scoring["playerLevelTable"]["rows"]
        self.assertEqual(len(rows), 20)
        self.assertEqual([r["level"] for r in rows], list(range(1, 21)))
        self.assertEqual(scoring["playerLevelTable"]["rowCount"], 20)
        self.assertEqual(scoring["difficulty"]["minLevel"], 1)
        self.assertEqual(scoring["difficulty"]["maxLevel"], 20)
        self.assertEqual(scoring["difficulty"]["levelCount"], 20)
        self.assertEqual(
            scoring["difficulty"]["totalXpToLevelNormal"],
            sum(r["xpToThisLevel"] for r in rows),
        )
        self.assertEqual(
            scoring["difficulty"]["totalXpToLevelHard"],
            sum(r["xpToThisLevelHard"] for r in rows),
        )
        self.assertEqual(scoring["difficulty"]["totalXpToLevelNormal"], 1372)
        self.assertEqual(scoring["difficulty"]["totalXpToLevelHard"], 1934)
        self.assertEqual(scoring["difficulty"]["maxXpToLevelNormal"], 125)
        self.assertEqual(scoring["difficulty"]["maxXpToLevelHard"], 191)
        self.assertEqual(scoring["ruleBindings"], {
            "initialAlcoholMax": rule["initialAlcoholMax"],
            "playerLevelDataTable": rule["playerLevelDataTable"],
        })
        self.assertEqual(set(scoring["characters"]), {"fam", "player"})

        search = self.ds["search_mode"]
        self.assertEqual(search["searchParams"], {
            "maxSearchAvailableCount": rule["maxSearchAvailableCount"],
            "searchAvailableCountDenominator": rule["searchAvailableCountDenominator"],
        })
        points = search["interactPoints"]
        self.assertEqual(len(points), 14)
        self.assertEqual(sum(1 for p in points if p["enabled"]), 11)
        self.assertEqual(sum(1 for p in points if not p["enabled"]), 3)
        self.assertEqual(
            [p["spotId"] for p in points], sorted(p["spotId"] for p in points)
        )
        self.assertEqual(len({p["spotId"] for p in points}), 14)
        script_assets = {s["asset"] for s in self.ds["script_metadata"]["scripts"]}
        for point in points:
            self.assertIn(point["script"], script_assets)
        spot_ids = {p["spotId"] for p in points}
        key_items = search["keyItems"]
        self.assertEqual(len(key_items), 3)
        self.assertEqual([k["keyItemId"] for k in key_items], sorted(k["keyItemId"] for k in key_items))
        for item in key_items:
            self.assertIn(item["displaySpotId"], spot_ids)
        self.assertEqual(len(search["searchScripts"]), 27)
        self.assertEqual(self.counts["search_mode"]["searchScriptCommands"], 625)
        self.assertEqual(self.counts["search_mode"]["searchScriptObjects"], 2394)
        self.assertEqual(self.counts["search_mode"]["searchScriptWarnings"], 4)
        self.assertEqual(
            self.counts["search_mode"]["searchScriptCommands"],
            sum(s["commandCount"] for s in search["searchScripts"]),
        )
        self.assertEqual(
            self.counts["search_mode"]["searchScriptObjects"],
            sum(s["objectCount"] for s in search["searchScripts"]),
        )
        self.assertEqual(
            self.counts["search_mode"]["searchScriptWarnings"],
            sum(s["warningCount"] for s in search["searchScripts"]),
        )
        self.assertEqual(
            [s["asset"] for s in search["searchScripts"]],
            sorted(s["asset"] for s in search["searchScripts"]),
        )

    def test_levels_souls_and_small_datasets(self):
        levels_ds = self.ds["levels"]
        levels = levels_ds["levels"]
        self.assertEqual(len(levels), 5)
        self.assertEqual([l["order"] for l in levels], [1, 2, 3, 4, 5])
        self.assertEqual(
            levels_ds["levelOrder"], [l["asset"] for l in levels]
        )
        self.assertEqual(sum(len(l["rounds"]) for l in levels), 111)
        self.assertEqual(sum(len(l["famSkillItems"]) for l in levels), 51)
        self.assertEqual(
            sum(len(l["famSkillCombos"]) for l in levels if l["famSkillCombos"]), 30
        )
        self.assertEqual(sum(len(l["battleBgmByAlcohol"]) for l in levels), 15)
        self.assertEqual(sum(1 for l in levels if l["levelLook"] is not None), 3)
        self.assertEqual(sum(1 for l in levels if l["searchFamTexture"] is not None), 1)
        self.assertEqual(sum(1 for l in levels if l["keyItemsReturnedOnWin"]), 1)
        self.assertEqual(self.counts["levels"]["rounds"], 111)
        self.assertEqual(self.counts["levels"]["famSkillItems"], 51)
        self.assertEqual(self.counts["levels"]["famSkillCombos"], 30)

        souls = self.ds["souls"]["souls"]
        self.assertEqual(len(souls), 54)
        self.assertEqual([s["id"] for s in souls], sorted(s["id"] for s in souls))
        self.assertEqual(len({s["id"] for s in souls}), 54)
        derived = {
            "guaranteedWhenAvailable": sum(1 for s in souls if s["guaranteedWhenAvailable"]),
            "withAcquireEffect": sum(1 for s in souls if s["acquireEffect"] is not None),
            "withAcquireScript": sum(1 for s in souls if s["acquireScript"] is not None),
            "withAppearCondition": sum(1 for s in souls if s["appearCondition"] is not None),
            "withAppearOn": sum(1 for s in souls if s["appearOn"] is not None),
            "withChoiceTexts": sum(
                1 for s in souls if s["choiceAcceptText"] is not None or s["choiceRejectText"] is not None
            ),
            "withFixedSpotCandidates": sum(1 for s in souls if s["fixedSpotCandidates"]),
            "withNextRoundEffect": sum(1 for s in souls if s["nextRoundEffect"] is not None),
            "withPassiveEffect": sum(1 for s in souls if s["passiveEffect"] is not None),
        }
        for key, value in derived.items():
            self.assertEqual(self.counts["souls"][key], value, key)
        self.assertEqual(
            sum(self.ds["souls"]["categoryHistogram"].values()),
            sum(1 for s in souls if s["category"] is not None),
        )
        self.assertEqual(sum(self.ds["souls"]["categoryHistogram"].values()), 43)

        self.assertEqual(self.ds["curves"]["curves"].__len__(), 6)
        curves = self.ds["curves"]["curves"]
        self.assertEqual(Counter(c["curveType"] for c in curves), {"float": 3, "vector": 3})
        self.assertEqual(sum(len(c["keys"]) for c in curves), 13)

        mouths = self.ds["fam_mouth_table"]
        self.assertEqual(len(mouths["clips"]), 11)
        self.assertEqual(sum(c["frameCount"] for c in mouths["clips"]), 481)
        self.assertEqual(mouths["tableId"], "DA_FamMouthTable")

        looks = self.ds["level_looks"]["levelLooks"]
        self.assertEqual(len(looks), 3)
        self.assertEqual(sum(len(l["mosaicOffStates"]) for l in looks), 5)
        self.assertEqual(self.ds["nega_pulse"]["negaPulse"]["id"], "DA_NegaPulse")
        self.assertEqual(self.ds["nega_pulse"]["negaPulse"]["minAlcohol"], 5)
        chobi = self.ds["chobi_assets"]
        self.assertEqual(len(chobi["entries"]), 9)
        self.assertEqual(chobi["tableId"], "DA_ChobiAssetTable")
        self.assertEqual(chobi["entries"], sorted(chobi["entries"], key=lambda e: e["key"]))

        tips = self.ds["tips"]
        self.assertEqual(len(tips["entries"]), 17)
        self.assertEqual(len(tips["unresolvedTextKeys"]), 17)
        self.assertEqual(self.counts["tips"]["paintingMemoEntries"], 3)
        self.assertEqual(self.counts["tips"]["tableNoneEntries"], 14)
        self.assertEqual(sum(1 for e in tips["entries"] if e["textResolved"]), 0)

        grass = self.ds["fam_animations"]["famAnimations"]
        self.assertEqual(len(grass), 72)
        self.assertEqual(Counter(a["mode"] for a in grass), {"flipbook": 10, "movie": 62})
        self.assertEqual(sum(a["warningCount"] for a in grass), 22)
        self.assertEqual(sum(1 for a in grass if a["warningCount"]), 12)
        self.assertEqual(sum(a["objectCount"] for a in grass), 16)
        self.assertEqual(sum(1 for a in grass if a["script"] is not None), 9)
        self.assertEqual([a["asset"] for a in grass], sorted(a["asset"] for a in grass))

    def test_audio_ui_and_script_metadata(self):
        audio = self.ds["audio_metadata"]
        self.assertEqual(len(audio["cues"]), 890)
        self.assertEqual(len(audio["soundCues"]), 5)
        self.assertEqual(len(audio["soundSystem"]), 11)
        self.assertEqual(
            audio["cueCategoryHistogram"],
            {
                "BGM": 31,
                "ME": 6,
                "SE": 144,
                "Voice": 709,
            },
        )
        self.assertEqual(audio["cueCategoryHistogram"], dict(Counter(c["audioCategory"] for c in audio["cues"])))
        self.assertEqual(sum(c["stream"]["chunks"] for c in audio["cues"]), 2113)
        self.assertEqual(sum(c["stream"]["dataBytes"] for c in audio["cues"]), 141513967)
        self.assertEqual(sum(c["stream"]["audioDataBytes"] for c in audio["cues"]), 141513967)
        self.assertEqual(self.counts["audio_metadata"]["loopingCues"], 37)
        self.assertEqual(self.counts["audio_metadata"]["loopingCues"], sum(1 for c in audio["cues"] if c["properties"]["looping"]))
        self.assertEqual(self.counts["audio_metadata"]["cuesWithAttenuationSettings"], 1)
        self.assertEqual(self.counts["audio_metadata"]["cuesWithEnvelopePoints"], 713)
        self.assertEqual(self.counts["audio_metadata"]["cuesWithTimecodeOffset"], 461)
        self.assertEqual(audio["streamFormatHistogram"], {"BINKA": 890})
        for key in ("cues", "soundCues", "soundSystem"):
            assets = [c["asset"] for c in audio[key]]
            self.assertEqual(assets, sorted(assets), key)
            self.assertEqual(len(assets), len(set(assets)), key)

        ui = self.ds["ui_metadata"]
        self.assertEqual(len(ui["staffRollTables"]), 2)
        self.assertEqual(sum(len(t["rows"]) for t in ui["staffRollTables"]), 1364)
        self.assertEqual(sum(t["rowCount"] for t in ui["staffRollTables"]), 1364)
        for table in ui["staffRollTables"]:
            self.assertEqual(table["rowCount"], len(table["rows"]))
        self.assertEqual(len(ui["staffRolls"]), 3)
        self.assertEqual(sum(len(s["entries"]) for s in ui["staffRolls"]), 57)
        self.assertEqual(sum(len(s["centerOverrides"]) for s in ui["staffRolls"]), 15)
        self.assertEqual(len(ui["comicMovies"]), 11)
        self.assertEqual(len(ui["uiAssetIndex"]), 214)
        self.assertEqual(sum(1 for r in ui["uiAssetIndex"] if r["decoded"]), 137)
        self.assertEqual(sum(1 for r in ui["uiAssetIndex"] if not r["decoded"]), 77)
        self.assertEqual(sum(r["warningCount"] for r in ui["uiAssetIndex"]), 502)
        self.assertEqual(len(ui["uiAssetIndexComicMovieOverlap"]), 11)
        self.assertEqual([r["asset"] for r in ui["comicMovies"]], sorted(r["asset"] for r in ui["comicMovies"]))
        self.assertEqual(sorted(ui["comicMovies"], key=lambda r: r["asset"]), ui["comicMovies"])
        self.assertEqual(sum(ui["uiAssetRootClassHistogram"].values()), 214)

        scripts = self.ds["script_metadata"]
        records = scripts["scripts"]
        self.assertEqual(len(records), 127)
        self.assertEqual(sum(1 for r in records if r["className"] == "CBS_ScriptAsset"), 126)
        self.assertEqual(sum(1 for r in records if r["className"] == "BCS_EventScriptDataAsset"), 1)
        self.assertEqual([r["asset"] for r in records], sorted(r["asset"] for r in records))
        self.assertEqual(len({r["asset"] for r in records}), 127)
        self.assertEqual(sum(r["commandCount"] for r in records), 3058)
        self.assertEqual(sum(r["objectCount"] for r in records), 6422)
        self.assertEqual(sum(len(r["textRefs"]) for r in records), 1108)
        self.assertEqual(sum(r["assetRefCount"] for r in records), 934)
        self.assertEqual(sum(r["warningCount"] for r in records), 18)
        self.assertEqual(sum(1 for r in records if r["warningCount"]), 11)
        self.assertEqual(sum(1 for r in records if r["fingerprint"] is not None), 126)
        summaries = scripts["summaries"]
        self.assertEqual(summaries["distinctObjectClassCount"], 215)
        self.assertEqual(sum(summaries["commandClassHistogram"].values()), 3058)
        self.assertEqual(sum(summaries["objectClassHistogram"].values()), 6422)
        self.assertEqual(sum(summaries["categoryHistogram"].values()), 127)
        for r in records:
            self.assertEqual(r["commandCount"], sum(r["commandClassHistogram"].values()))
            self.assertEqual(r["objectCount"], sum(r["objectClassHistogram"].values()))
            self.assertEqual(r["warningCount"], len(r["warnings"]))
            # assetRefCount counts occurrences; assetReferences is the
            # sorted, de-duplicated string list.
            self.assertEqual(r["assetReferences"], sorted(set(r["assetReferences"])))
            self.assertLessEqual(len(r["assetReferences"]), r["assetRefCount"])
            for ref in r["textRefs"]:
                self.assertEqual(sorted(ref), ["key", "pointer", "table"])
        self.assertEqual(self.counts["script_metadata"]["assetRefCount"], 934)
        all_unique = {a for r in records for a in r["assetReferences"]}
        self.assertEqual(self.counts["script_metadata"]["uniqueAssetReferences"], len(all_unique))

    def test_envelope_counts_match_machine_readable_index(self):
        for name in DATASET_NAMES:
            counts = self.counts[name]
            self.assertEqual(counts, self.index_counts[name], name)
            if name != "r03_bundle":
                self.assertEqual(self.objs[name]["counts"], self.index_counts[name], name)
            if name == "r03_bundle":
                self.assertEqual(counts["tables"], 9)
                self.assertEqual(counts["wrapperTables"], 7)
                self.assertEqual(counts["wrapperAssets"], 65)
                self.assertEqual(counts["playerLevelRows"], 20)
                self.assertEqual(counts["textTables"], 4)
                self.assertEqual(counts["textEntries"], 160)
                self.assertEqual(counts["languages"], 15)
                continue
            for key, value in counts.items():
                if isinstance(value, bool):
                    self.fail(f"{name}.counts.{key} must not be boolean")
                elif isinstance(value, int):
                    self.assertGreaterEqual(value, 0, f"{name}.counts.{key}")
                elif isinstance(value, dict):
                    self.assertTrue(all(isinstance(v, int) for v in value.values()), f"{name}.counts.{key}")
                elif isinstance(value, list):
                    self.assertTrue(all(isinstance(v, int) for v in value), f"{name}.counts.{key}")
                else:
                    self.fail(f"{name}.counts.{key}: unexpected type {type(value).__name__}")

    def test_r03_bundle_matches_extracted_tables(self):
        bundle = self.objs["r03_bundle"]
        self.assertEqual(sorted(bundle), ["schemaVersion", "tables"])
        tables = bundle["tables"]
        self.assertEqual(
            sorted(tables),
            [
                "deck_templates",
                "drinks",
                "fam_skills",
                "game_levels",
                "key_items",
                "main_game_rule",
                "player_levels",
                "skill_items",
                "text_tables",
            ],
        )
        wrapper_map = {
            "deck_templates": "data/deck_templates.json",
            "drinks": "data/drinks.json",
            "fam_skills": "data/fam_skills.json",
            "game_levels": "data/game_levels.json",
            "key_items": "data/key_items.json",
            "main_game_rule": "data/main_game_rule.json",
            "skill_items": "data/skill_items.json",
        }
        total_assets = 0
        for table_name, rel in wrapper_map.items():
            source = read_json(EXTRACTED / rel)
            self.assertEqual(tables[table_name], source, table_name)
            self.assertEqual(tables[table_name]["assetCount"], len(tables[table_name]["assets"]))
            total_assets += len(tables[table_name]["assets"])
        self.assertEqual(total_assets, 65)
        player = read_json(EXTRACTED / "data" / "tables" / "DT_PlayerLevelStatus.json")
        self.assertEqual(tables["player_levels"], player)
        self.assertEqual(len(tables["player_levels"]["rows"]), 20)

        text_tables = tables["text_tables"]
        self.assertEqual(len(text_tables), 4)
        self.assertEqual(
            [t["name"] for t in text_tables],
            [
                "DA_LocalizeTextData_Drink",
                "DA_LocalizeTextData_FamRule",
                "DA_LocalizeTextData_Item",
                "DA_LocalizeTextData_Trick",
            ],
        )
        total_entries = 0
        for table in text_tables:
            source = read_json(EXTRACTED / "text" / f"{table['name']}.json")
            self.assertEqual(table["asset"], source["asset"])
            self.assertEqual(table["className"], source["className"])
            self.assertEqual(table["exportIndex"], source["exportIndex"])
            self.assertEqual(table["languages"], EXPECTED_LANGUAGES)
            self.assertEqual(table["entryCount"], len(table["entries"]))
            self.assertEqual(table["entryCount"], source["entryCount"])
            self.assertEqual(sorted(table["entries"], key=lambda e: e["key"]), table["entries"])
            texts = {e["key"]: e["texts"] for e in source["entries"]}
            for entry in table["entries"]:
                self.assertEqual(entry["texts"], texts[entry["key"]])
                self.assertEqual(sorted(entry["texts"]), sorted(EXPECTED_LANGUAGES))
            total_entries += table["entryCount"]
        self.assertEqual(total_entries, 160)

        # All text references in the r03 tables resolve except the two known
        # FamRule gaps that originate from the shipped build (also reported by
        # the r03 C++ loader as warnings).
        lookup = {t["name"]: {e["key"] for e in t["entries"]} for t in text_tables}
        refs: list[tuple[str, str]] = []
        for key in (
            "deck_templates",
            "drinks",
            "fam_skills",
            "game_levels",
            "key_items",
            "main_game_rule",
            "player_levels",
            "skill_items",
        ):
            walk_text_refs(tables[key], refs)
        self.assertEqual(len(refs), 159)
        missing = sorted({ref for ref in refs if ref[1] not in lookup.get(ref[0], set())})
        self.assertEqual(
            missing,
            [
                ("DA_LocalizeTextData_FamRule", "SYS_01RUL_10_00"),
                ("DA_LocalizeTextData_FamRule", "SYS_01RUL_10_01"),
            ],
        )
        # Every local asset reference between wrapper tables resolves.
        drink_assets = {a["asset"] for a in tables["drinks"]["assets"]}
        skill_assets = {a["asset"] for a in tables["skill_items"]["assets"]}
        fam_assets = {a["asset"] for a in tables["fam_skills"]["assets"]}
        level_assets = {a["asset"] for a in tables["game_levels"]["assets"]}
        rule = tables["main_game_rule"]["assets"][0]["properties"]
        soul_assets = {a["asset"] for a in rule["EscapeSpecialSouls"]}
        for asset in rule["InitialUnlockedDrinks"]:
            self.assertIn(asset["asset"], drink_assets)
        for asset in rule["GameLevelDatas"]:
            self.assertIn(asset["asset"], level_assets)
        for asset in rule["FamSkillItemDataAssets"]:
            self.assertIn(asset["asset"], fam_assets)
        self.assertEqual(len(soul_assets), 3)
        self.assertTrue(soul_assets)
        for drink in tables["drinks"]["assets"]:
            for extra in drink["properties"]["AdditionalSkills"]:
                self.assertIn(extra["Skill"]["asset"], skill_assets)
        self.assertTrue(skill_assets)

    def test_diagnostics_preserve_known_gaps(self):
        diag = self.ds["diagnostics"]
        self.assertEqual(diag["e08Index"]["indexedFileCount"], 59)
        self.assertEqual(len(diag["e08Index"]["categories"]), 30)
        self.assertEqual(diag["census"]["rowCount"], 406)
        audit = diag["textReferenceAudit"]
        self.assertEqual(audit["totalTextRefs"], 1487)
        self.assertEqual(audit["resolvedTextRefs"], 1483)
        self.assertEqual(audit["unresolvedTextRefs"], 4)
        self.assertEqual(audit["knownGapCount"], 4)
        self.assertEqual(len(audit["failures"]), 4)
        self.assertEqual(audit["filesWithTextRefs"], 12)
        self.assertEqual(audit["scannedJsonFiles"], 38)
        self.assertEqual(audit["unusedTables"], [
            "DA_LocalizeTextData_DEMO",
            "DA_LocalizeTextData_Help",
            "DA_LocalizeTextData_Trophy",
        ])
        failure_keys = Counter((f["table"], f["key"], f["reason"]) for f in audit["failures"])
        self.assertEqual(
            failure_keys,
            Counter({
                ("DA_LocalizeTextData_FamRule", "SYS_01RUL_10_00", "missing_key"): 2,
                ("DA_LocalizeTextData_FamRule", "SYS_01RUL_10_01", "missing_key"): 1,
                ("d313a61d-417b-7093-0a76-0580886f86a5", "c4ca4238a0b923820dcc509a6f75849b", "missing_table"): 1,
            }),
        )
        self.assertEqual(
            diag["externalReferences"]["unresolved"],
            [
                "/Engine/EngineResources/Black",
                "/Game/Bacchus/Art/Comic/Test/T_Comic_Test_00",
                "/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00",
            ],
        )
        self.assertEqual(diag["externalReferences"]["summary"]["uniqueExternalReferences"], 717)
        self.assertEqual(diag["externalReferences"]["summary"]["unresolved"], 3)
        tips_audit = diag["tipsAudit"]
        self.assertEqual(tips_audit["entries"], 17)
        self.assertEqual(tips_audit["resolvedTextKeys"], 0)
        self.assertEqual(tips_audit["unresolvedTextKeys"], 17)
        self.assertEqual(len(tips_audit["unresolved"]), 17)
        self.assertEqual(tips_audit["byTextTable"], {"DA_LocalizeTextData_UI": 3, "None": 14})
        undec = diag["undecodableAssets"]
        self.assertEqual(
            undec["summary"],
            {
                "bacchusUassets": 3651,
                "inScopeEmptyRootProperties": 2,
                "inScopeEntries": 44,
                "inScopeExtractionException": 0,
                "inScopeRootDecodeFailed": 1,
                "inScopeRootOkWithChildWarnings": 41,
                "packageLoadFailures": 0,
                "packagesWithDecodeLogs": 368,
                "rootUnavailable": 0,
            },
        )
        self.assertEqual(len(undec["inScopeIssues"]), 44)
        self.assertEqual(
            undec["inScopeStatusHistogram"],
            {
                "empty_root_properties": 2,
                "root_decode_failed": 1,
                "root_ok_with_child_warnings": 41,
            },
        )
        self.assertEqual(len(undec["packageDecodeLogs"]), 368)
        self.assertEqual(undec["packageLogsRootDecodeFailed"], 296)
        self.assertEqual(len(undec["notes"]), 4)
        cross = diag["censusCrossCheck"]
        self.assertEqual(cross["censusRows"], 406)
        self.assertEqual(cross["matchedExtracted"], 382)
        self.assertEqual(cross["censusRowsNotExtracted"], 24)
        self.assertEqual(len(cross["censusOnlyAssets"]), 24)
        self.assertEqual(cross["uiInventoryRows"], 214)
        self.assertEqual(cross["uiInventoryPrimaryOverlap"], 11)
        self.assertEqual(len(diag["censusCrossCheckLists"]["censusOnlyAssets"]), 24)
        self.assertEqual(self.counts["diagnostics"]["textRefsUnresolved"], 4)
        self.assertEqual(self.counts["diagnostics"]["externalReferenceUnresolved"], 3)

        # The same known gaps surface in the source datasets.
        self.assertEqual(self.ds["asset_census"]["extractedCrossCheck"]["censusRowsNotExtracted"], 24)
        self.assertEqual(self.ds["tips"]["unresolvedTextKeys"], tips_audit["unresolved"])
        self.assertEqual(self.ds["skill_items"]["skillItems"][6]["id"], "DA_SkillItem_0006")
        self.assertEqual(self.ds["config"]["characterSetup"][4]["status"], "root_decode_failed")


class FragmentAndManifestTests(unittest.TestCase):
    def test_build_manifest_with_real_payloads(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            manifest_path = tmp_path / "manifest.json"
            proc = subprocess.run(
                [
                    sys.executable,
                    str(BUILD_TOOL),
                    "--fragment",
                    str(REPO_ROOT / cgd.DEFAULT_FRAGMENT),
                    "--out",
                    str(manifest_path),
                    "--generated-utc",
                    FIXED_UTC,
                    "--verify",
                    "--no-jsonschema",
                    "--json",
                ],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
            summary = json.loads(proc.stdout)
            self.assertTrue(summary["verified"])
            self.assertEqual(summary["entries"], 25)
            self.assertEqual(summary["fragment_entries"], 25)
            self.assertEqual(summary["duplicates_removed"], 0)
            self.assertEqual(summary["loose_entries"], 0)
            self.assertEqual(summary["loose_bytes"], 0)
            self.assertEqual(summary["total_bytes"], summary["pack_bytes"])
            self.assertEqual(summary["schema"], "dg.asset-manifest/1")
            packs = {p["id"]: p for p in summary["packs"]}
            self.assertEqual(set(packs), {"core", "data"})
            self.assertEqual(packs["core"]["entries"], 1)
            self.assertEqual(packs["core"]["stored_entries"], 1)
            self.assertEqual(packs["core"]["zlib_entries"], 0)
            self.assertEqual(packs["data"]["entries"], 24)
            self.assertEqual(packs["data"]["stored_entries"], 0)
            self.assertEqual(packs["data"]["zlib_entries"], 24)
            self.assertEqual(packs["core"]["bytes"], 8819)
            self.assertEqual(packs["core"]["sha256"], "970696114aba65d7d79d39b3543eda42976eacd34191375c940bdf0195052417")
            self.assertEqual(packs["data"]["bytes"], 733857)

            manifest = read_json(manifest_path)
            self.assertEqual(manifest["schema"], "dg.asset-manifest/1")
            self.assertEqual(len(manifest["entries"]), 25)
            by_path = {e["path"]: e for e in manifest["entries"]}
            for name in DATASET_NAMES:
                spec = SPEC_BY_NAME[name]
                raw = dataset_path(name).read_bytes()
                entry = by_path[f"gameplay/{name}"]
                self.assertEqual(entry["type"], "data")
                self.assertEqual(entry["format"], "json")
                self.assertEqual(entry["sha256"], sha256_bytes(raw))
                self.assertEqual(entry["raw_size"], len(raw))
                self.assertEqual(entry["residency"], spec.residency)
                self.assertEqual(entry["priority"], spec.priority)
                self.assertEqual(
                    entry["meta"],
                    {
                        "dataset": f"gameplay.{name}",
                        "encoding": "utf-8",
                        "schema": schema_name(name),
                    },
                )
                self.assertEqual(entry["storage"], "pack")
                self.assertEqual(entry["codec"], "none" if name == "config" else "zlib")
                self.assertEqual(entry["pack"], "core" if name == "config" else "data")
                if spec.deps:
                    self.assertEqual(entry["deps"], sorted(spec.deps))
                else:
                    self.assertNotIn("deps", entry)
            for rel in ("packs/core.dgpack", "packs/data.dgpack"):
                self.assertTrue((tmp_path / rel).is_file(), rel)

            validate = subprocess.run(
                [
                    sys.executable,
                    str(VALIDATOR_TOOL),
                    str(manifest_path),
                    "--root",
                    str(tmp_path),
                    "--verify-payloads",
                    "--no-jsonschema",
                ],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
            )
            self.assertEqual(validate.returncode, 0, validate.stderr + validate.stdout)
            self.assertIn("payloads=verified", validate.stdout + validate.stderr)


if __name__ == "__main__":
    unittest.main()
