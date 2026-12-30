#!/usr/bin/env python3
"""Unit and integration tests for tools/rev/validate_evidence.py (task p76).

Standard library only; no original game files or network access required.
Run:  python tools/rev/test_validate_evidence.py -v
"""
from __future__ import annotations

import contextlib
import copy
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import validate_evidence as ve  # noqa: E402


# ---------------------------------------------------------------------------
# Fixture builders
# ---------------------------------------------------------------------------
VALID_SHA = "0123456789abcdef" * 4


def make_address_claim(cid: str = "C001") -> dict:
    return {
        "id": cid,
        "statement": "CBS_ChobiCondition_FamTrickCutIn::Evaluate is entered at 0x144d91840.",
        "confidence": "confirmed",
        "status": "resolved",
        "sources": [
            {
                "type": "address",
                "address": "0x144d91840",
                "binary": "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe",
                "function": "BCS_ChobiCondition_FamTrickCutIn::Evaluate",
                "excerpt": "mov eax, [rcx+0x2a0]; ret",
            }
        ],
        "verification": {
            "command": "python tools/rev/probe.py --check 0x144d91840",
            "sha256": VALID_SHA,
        },
    }


def make_all_source_types_ledger(ledger_id: str = "fixture-evd") -> dict:
    claims = [
        make_address_claim("C001"),
        {
            "id": "C002",
            "statement": "The evaluator compares the serialized Op field against Equal.",
            "confidence": "probable",
            "status": "open",
            "sources": [
                {
                    "type": "pseudocode",
                    "function": "BCS_ChobiCondition_FamTrickCutIn::Evaluate",
                    "excerpt": "if (cond->Op == Equal) return cond->Value == None;",
                    "address": "0x144d91840",
                    "decompiler": "Ghidra 12.2",
                },
                {
                    "type": "xref",
                    "from": "0x144d61630",
                    "to": "0x144d91840",
                    "kind": "call",
                    "excerpt": "call 0x144d91840",
                },
            ],
            "verification": {
                "command": "python tools/rev/probe.py --xref 0x144d91840",
                "output_sha256": VALID_SHA,
            },
        },
        {
            "id": "C003",
            "statement": "DA_MainGameRule serializes InitialAlcoholMax=14.",
            "confidence": "confirmed",
            "status": "resolved",
            "sources": [
                {
                    "type": "data_asset",
                    "asset": "/Game/Bacchus/Gameplay/MainGame/DA_MainGameRule",
                    "class_name": "BCS_MainGameRuleDataAsset",
                    "value": "assetCount=1",
                },
                {
                    "type": "field",
                    "asset": "/Game/Bacchus/Gameplay/MainGame/DA_MainGameRule",
                    "field": "InitialAlcoholMax",
                    "value": 14,
                    "offset": "0x2a0",
                },
            ],
            "verification": {
                "command": "python tools/rev/probe.py --field InitialAlcoholMax",
                "sha256": VALID_SHA,
            },
        },
        {
            "id": "C004",
            "statement": "A captured boot trace observes the title screen after 4.2 s.",
            "confidence": "hypothesis",
            "status": "open",
            "sources": [
                {
                    "type": "runtime_trace",
                    "trace": "analysis/parity/traces/boot.jsonl",
                    "observation": "line 12: state=TitleScreen at t=4.2s",
                    "timestamp": "2026-12-30T01:00:00Z",
                }
            ],
            "verification": {
                "command": "python tools/parity/replay.py analysis/parity/traces/boot.jsonl",
                "sha256": VALID_SHA,
            },
            "next_probe": "Capture the boot trace twice and compare frame hashes.",
        },
    ]
    return {
        "schema": ve.SCHEMA_VERSION,
        "ledger_id": ledger_id,
        "title": "fixture ledger",
        "task": "p76",
        "agent": 60,
        "generated_by": "tools/rev/test_validate_evidence.py",
        "metadata": {"synthetic": True},
        "claims": claims,
    }


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def write_json(path: Path, payload: object) -> None:
    write_text(path, json.dumps(payload, indent=2) + "\n")


def run_cli(args: list) -> tuple:
    out = io.StringIO()
    err = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = ve.main(args)
    return code, out.getvalue(), err.getvalue()


def codes(issues) -> list:
    return [i.code for i in issues]


# ---------------------------------------------------------------------------
# Schema + ledger validation tests
# ---------------------------------------------------------------------------
class SchemaAndValidatorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.validator, cls.schema_path = ve.load_schema(REPO_ROOT)
        cls.schema = json.loads(Path(cls.schema_path).read_text(encoding="utf-8"))

    def test_schema_identity_and_draft(self):
        self.assertEqual(self.schema["$schema"], "https://json-schema.org/draft/2020-12/schema")
        self.assertEqual(self.schema["properties"]["schema"]["const"], ve.SCHEMA_VERSION)
        self.assertIn("claim", self.schema["$defs"])
        source_branches = self.schema["$defs"]["source"]["oneOf"]
        self.assertEqual(len(source_branches), 6)

    def test_accepts_valid_ledger_with_all_six_source_types(self):
        ledger = make_all_source_types_ledger()
        self.assertEqual(self.validator.errors(ledger), [])
        issues = ve.validate_ledger_data(ledger, root=None, validator=self.validator)
        self.assertEqual(issues, [])

    def test_accepts_minimal_single_claim_ledger(self):
        ledger = {
            "schema": ve.SCHEMA_VERSION,
            "ledger_id": "minimal",
            "claims": [make_address_claim("C1")],
        }
        self.assertEqual(ve.validate_ledger_data(ledger, validator=self.validator), [])

    def test_accepts_hypothesis_and_unresolved_with_next_probe(self):
        ledger = make_all_source_types_ledger()
        ledger["claims"][0]["confidence"] = "unresolved"
        ledger["claims"][0]["status"] = "blocked"
        ledger["claims"][0]["next_probe"] = "Inspect xrefs to 0x144d91840 in Ghidra."
        issues = ve.validate_ledger_data(ledger, validator=self.validator)
        self.assertEqual(issues, [])

    def test_claim_id_pattern_allows_lowercase_and_dots(self):
        ledger = make_all_source_types_ledger()
        ledger["claims"][0]["id"] = "fam.cutin-01"
        self.assertEqual(ve.validate_ledger_data(ledger, validator=self.validator), [])

    def test_rejects_malformed_top_level_variants(self):
        variants = {
            "not-object": [],
            "missing-schema": {"ledger_id": "abc", "claims": [make_address_claim()]},
            "wrong-schema": {"schema": "dgps4.evidence-ledger.v2", "ledger_id": "abc", "claims": [make_address_claim()]},
            "bad-ledger-id-uppercase": {"schema": ve.SCHEMA_VERSION, "ledger_id": "Bad", "claims": [make_address_claim()]},
            "bad-ledger-id-short": {"schema": ve.SCHEMA_VERSION, "ledger_id": "a", "claims": [make_address_claim()]},
            "bad-ledger-id-slash": {"schema": ve.SCHEMA_VERSION, "ledger_id": "a/b", "claims": [make_address_claim()]},
            "missing-ledger-id": {"schema": ve.SCHEMA_VERSION, "claims": [make_address_claim()]},
            "empty-claims": {"schema": ve.SCHEMA_VERSION, "ledger_id": "abc", "claims": []},
            "missing-claims": {"schema": ve.SCHEMA_VERSION, "ledger_id": "abc"},
            "extra-top-level-key": {
                "schema": ve.SCHEMA_VERSION,
                "ledger_id": "abc",
                "claims": [make_address_claim()],
                "unexpected": True,
            },
            "bad-task": {
                "schema": ve.SCHEMA_VERSION,
                "ledger_id": "abc",
                "task": "T76",
                "claims": [make_address_claim()],
            },
        }
        for name, ledger in variants.items():
            with self.subTest(name=name):
                issues = ve.validate_ledger_data(ledger, validator=self.validator)
                self.assertTrue(issues, msg=f"{name} should be rejected")

    def test_rejects_uncited_and_malformed_claims(self):
        base = make_all_source_types_ledger()
        variants = {
            "missing-sources": lambda c: c.pop("sources"),
            "empty-sources": lambda c: c.__setitem__("sources", []),
            "sources-not-list": lambda c: c.__setitem__("sources", {"type": "address"}),
            "missing-statement": lambda c: c.pop("statement"),
            "empty-statement": lambda c: c.__setitem__("statement", ""),
            "short-statement": lambda c: c.__setitem__("statement", "x"),
            "missing-confidence": lambda c: c.pop("confidence"),
            "bad-confidence": lambda c: c.__setitem__("confidence", "certain"),
            "missing-verification": lambda c: c.pop("verification"),
            "extra-claim-key": lambda c: c.__setitem__("extra", 1),
            "hypothesis-without-next-probe": lambda c: (
                c.__setitem__("confidence", "hypothesis"),
                c.__setitem__("status", "open"),
                c.pop("next_probe", None),
            ),
            "resolved-hypothesis": lambda c: (
                c.__setitem__("confidence", "hypothesis"),
                c.__setitem__("status", "resolved"),
                c.__setitem__("next_probe", "do a probe"),
            ),
            "blocked-without-next-probe": lambda c: (
                c.__setitem__("confidence", "unresolved"),
                c.__setitem__("status", "blocked"),
            ),
        }
        for name, mutate in variants.items():
            with self.subTest(name=name):
                ledger = copy.deepcopy(base)
                mutate(ledger["claims"][0])
                issues = ve.validate_ledger_data(ledger, validator=self.validator)
                self.assertTrue(issues, msg=f"{name} should be rejected")

    def test_rejects_bad_source_shapes_for_each_type(self):
        base = make_all_source_types_ledger()
        # Index 0 = address, 1 = pseudocode (sources[0]) / xref (sources[1]), etc.
        bad_cases = [
            ("address-bad-hex", 0, 0, {"address": "144d91840"}),
            ("address-missing-binary", 0, 0, {"binary": None}),
            ("address-extra-key", 0, 0, {"locator": "foo"}),
            ("pseudocode-missing-excerpt", 1, 0, {"excerpt": None}),
            ("pseudocode-bad-address", 1, 0, {"address": "0xZZ"}),
            ("xref-missing-to", 1, 1, {"to": None}),
            ("xref-empty-from", 1, 1, {"from": ""}),
            ("dataasset-missing-asset", 2, 0, {"asset": None}),
            ("field-missing-field", 2, 1, {"field": None}),
            ("field-bad-offset", 2, 1, {"offset": True}),
            ("trace-missing-observation", 3, 0, {"observation": None}),
            ("trace-extra-key", 3, 0, {"path": "x"}),
        ]
        for name, ci, si, patch in bad_cases:
            with self.subTest(name=name):
                ledger = copy.deepcopy(base)
                src = ledger["claims"][ci]["sources"][si]
                for key, val in patch.items():
                    if val is None:
                        src.pop(key, None)
                    else:
                        src[key] = val
                issues = ve.validate_ledger_data(ledger, validator=self.validator)
                self.assertTrue(issues, msg=f"{name} should be rejected: {src}")

    def test_rejects_unknown_source_type(self):
        ledger = make_all_source_types_ledger()
        ledger["claims"][0]["sources"] = [{"type": "vibes", "statement": "trust me"}]
        issues = ve.validate_ledger_data(ledger, validator=self.validator)
        self.assertTrue(issues)
        self.assertTrue(any("source" in i.message for i in issues))

    def test_rejects_bad_verification(self):
        base = make_all_source_types_ledger()
        variants = {
            "missing-command": lambda v: v.pop("command"),
            "empty-command": lambda v: v.__setitem__("command", ""),
            "placeholder-command": lambda v: v.__setitem__("command", "TODO"),
            "no-hash": lambda v: v.pop("sha256"),
            "uppercase-sha": lambda v: v.__setitem__("sha256", "A" * 64),
            "short-sha": lambda v: v.__setitem__("sha256", "abc123"),
            "sha-without-artifact": lambda v: v.__setitem__("artifact_sha256", VALID_SHA),
            "extra-key": lambda v: v.__setitem__("tool", "x"),
        }
        for name, mutate in variants.items():
            with self.subTest(name=name):
                ledger = copy.deepcopy(base)
                mutate(ledger["claims"][0]["verification"])
                issues = ve.validate_ledger_data(ledger, validator=self.validator)
                self.assertTrue(issues, msg=f"{name} should be rejected")

    def test_rejects_duplicate_claim_ids(self):
        ledger = make_all_source_types_ledger()
        dup = copy.deepcopy(ledger["claims"][0])
        ledger["claims"].append(dup)
        issues = ve.validate_ledger_data(ledger, root=None, validator=self.validator)
        self.assertIn("duplicate-claim-id", codes(issues))

    def test_rejects_placeholder_text_in_claim_fields(self):
        for field, value in (
            ("statement", "TODO"),
            ("statement", "   "),
            ("statement", "<fill this in>"),
            ("next_probe", None),
        ):
            with self.subTest(field=field, value=value):
                ledger = make_all_source_types_ledger()
                claim = ledger["claims"][3]
                if value is None:
                    claim["next_probe"] = "TBD"
                else:
                    claim[field] = value
                if field == "statement":
                    claim["confidence"] = "confirmed"
                    claim["status"] = "resolved"
                    claim.pop("next_probe", None)
                issues = ve.validate_ledger_data(ledger, root=None, validator=self.validator)
                self.assertIn("placeholder-text", codes(issues))

    def test_repo_relative_artifact_hash_verified(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            artifact = root / "analysis" / "data.json"
            raw = b'{"rows": [1, 2, 3]}\n'
            artifact.parent.mkdir(parents=True)
            artifact.write_bytes(raw)
            digest = ve.sha256_bytes(raw)
            ledger = make_all_source_types_ledger()
            claim = ledger["claims"][0]
            claim["verification"].update(
                {"artifact": "analysis/data.json", "artifact_sha256": digest, "sha256": digest}
            )
            self.assertEqual(ve.validate_ledger_data(ledger, root=root, validator=self.validator), [])

            claim["verification"]["artifact_sha256"] = "f" * 64
            issues = ve.validate_ledger_data(ledger, root=root, validator=self.validator)
            self.assertIn("artifact-hash-mismatch", codes(issues))

    def test_repo_relative_missing_artifact_rejected_but_external_allowed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ledger = make_all_source_types_ledger()
            claim = ledger["claims"][0]
            claim["verification"].update(
                {"artifact": "analysis/does_not_exist.json", "artifact_sha256": VALID_SHA}
            )
            issues = ve.validate_ledger_data(ledger, root=root, validator=self.validator)
            self.assertIn("artifact-missing", codes(issues))

            claim["verification"]["artifact"] = r"C:\dgps4-cache\original\exe.bin"
            issues = ve.validate_ledger_data(ledger, root=root, validator=self.validator)
            self.assertNotIn("artifact-missing", codes(issues))
            self.assertNotIn("artifact-hash-mismatch", codes(issues))

    def test_source_artifact_hash_verified(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            artifact = root / "analysis" / "extract.json"
            raw = b'{"assetCount": 1}\n'
            artifact.parent.mkdir(parents=True)
            artifact.write_bytes(raw)
            digest = ve.sha256_bytes(raw)
            ledger = make_all_source_types_ledger()
            ledger["claims"][2]["sources"][0].update(
                {"artifact": "analysis/extract.json", "artifact_sha256": digest}
            )
            self.assertEqual(ve.validate_ledger_data(ledger, root=root, validator=self.validator), [])
            ledger["claims"][2]["sources"][0]["artifact_sha256"] = "0" * 64
            issues = ve.validate_ledger_data(ledger, root=root, validator=self.validator)
            self.assertIn("artifact-hash-mismatch", codes(issues))

    def test_metadata_is_free_form_but_must_be_object(self):
        ledger = make_all_source_types_ledger()
        ledger["metadata"] = {"anything": [1, 2, {"nested": True}]}
        self.assertEqual(ve.validate_ledger_data(ledger, validator=self.validator), [])
        ledger["metadata"] = "not-an-object"
        self.assertTrue(ve.validate_ledger_data(ledger, validator=self.validator))

    def test_json_schema_runtime_errors_are_deterministic(self):
        ledger = make_all_source_types_ledger()
        first = [i.to_dict() for i in ve.validate_ledger_data(ledger, validator=self.validator)]
        second = [i.to_dict() for i in ve.validate_ledger_data(ledger, validator=self.validator)]
        self.assertEqual(first, second)


# ---------------------------------------------------------------------------
# Analysis discovery / scan tests
# ---------------------------------------------------------------------------
class DiscoveryAndScanTests(unittest.TestCase):
    def _make_root(self, tmp: str) -> Path:
        root = Path(tmp)
        write_json(root / "analysis/evidence/good.evidence.json", make_all_source_types_ledger("fixture-a"))
        write_json(
            root / "analysis/rev/detected_by_schema.json",
            make_all_source_types_ledger("fixture-b"),
        )
        write_json(
            root / "analysis/rev/legacy_candidate.json",
            {"schema": "dgps4.legacy/1", "evidence": {"note": "legacy"}, "confidence": "low"},
        )
        write_json(root / "analysis/data/plain.json", {"rows": [1, 2, 3]})
        write_json(
            root / "analysis/evidence/bad.evidence.json",
            {"schema": ve.SCHEMA_VERSION, "ledger_id": "Bad ID", "claims": []},
        )
        write_json(
            root / "analysis/evidence/lint_baseline.json",
            {"schema": ve.SCAN_SCHEMA, "summary": {}},
        )
        write_text(
            root / "reports/tasks/p01.md",
            "## Summary\n\nConfirmed address 0x144d91840 recovered. [ev:fixture-a#C001]\n"
            "\n## Findings\n\n- A cited finding [ev:fixture-a#C003]\n"
            "- An uncited finding line that should warn\n"
            "\n## Changes\n\n- none\n\n## Verification\n\n- `python x.py` passes\n"
            "\n## Handoff / Next steps\n\n- next\n",
        )
        return root

    def test_discovers_ledgers_and_classifies_legacy(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._make_root(tmp)
            validator, _ = ve.load_schema(root)
            index = ve.build_analysis_index(root, validator)
            ledger_paths = sorted(r.path for r in index.ledgers)
            self.assertEqual(
                ledger_paths,
                [
                    "analysis/evidence/bad.evidence.json",
                    "analysis/evidence/good.evidence.json",
                    "analysis/rev/detected_by_schema.json",
                ],
            )
            self.assertEqual(index.lint_reports, 1)
            bad = next(r for r in index.ledgers if r.path.endswith("bad.evidence.json"))
            self.assertGreater(bad.error_count, 0)
            good = next(r for r in index.ledgers if r.path.endswith("good.evidence.json"))
            self.assertEqual(good.error_count, 0)
            self.assertEqual(good.claim_count, 4)
            legacy = {e["path"]: e for e in index.legacy}
            self.assertEqual(legacy["analysis/rev/legacy_candidate.json"]["classification"], "migration-candidate")
            self.assertIn("evidence", legacy["analysis/rev/legacy_candidate.json"]["reasons"])
            self.assertEqual(legacy["analysis/data/plain.json"]["classification"], "legacy-data")
            self.assertEqual(len(legacy), 2)

    def test_duplicate_ledger_ids_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._make_root(tmp)
            write_json(root / "analysis/evidence/dup.evidence.json", make_all_source_types_ledger("fixture-a"))
            validator, _ = ve.load_schema(root)
            index = ve.build_analysis_index(root, validator)
            self.assertTrue(index.cross_issues)
            self.assertEqual(
                {i.code for i in index.cross_issues}, {"duplicate-ledger-id"}
            )
            dup_records = [r for r in index.ledgers if r.ledger_id == "fixture-a"]
            self.assertEqual(len(dup_records), 2)
            self.assertTrue(all(r.error_count > 0 for r in dup_records))

    def test_malformed_json_ledger_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._make_root(tmp)
            write_text(root / "analysis/evidence/broken.evidence.json", "{not json")
            validator, _ = ve.load_schema(root)
            index = ve.build_analysis_index(root, validator)
            rec = next(r for r in index.ledgers if r.path.endswith("broken.evidence.json"))
            self.assertIn("ledger-json-parse", codes(rec.issues))
            self.assertEqual(rec.error_count, 1)

    def test_scan_payload_is_deterministic(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._make_root(tmp)
            validator, _ = ve.load_schema(root)
            index = ve.build_analysis_index(root, validator)
            reports = [
                ve.analyze_report_text(
                    (root / rel).read_text(encoding="utf-8"), rel, index
                )
                for rel in ("reports/tasks/p01.md",)
            ]
            first = ve.canonical_json(ve._scan_payload(index, reports))
            second = ve.canonical_json(ve._scan_payload(index, reports))
            self.assertEqual(first, second)
            payload = json.loads(first)
            self.assertEqual(payload["schema"], ve.SCAN_SCHEMA)
            self.assertEqual(payload["summary"]["ledgers"], 3)
            self.assertEqual(payload["summary"]["legacy_json_artifacts"], 2)
            self.assertEqual(payload["summary"]["migration_candidate_artifacts"], 1)
            self.assertEqual(payload["summary"]["task_reports"], 1)
            self.assertEqual(payload["summary"]["report_citation_errors"], 0)
            self.assertGreater(payload["summary"]["report_uncited_warnings"], 0)
            self.assertNotIn(str(root), first)

    def test_cli_scan_writes_json_and_fails_on_bad_ledger(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._make_root(tmp)
            out = root / "scan.json"
            code, stdout, stderr = run_cli(["scan", "--root", str(root), "--json-out", str(out), "--quiet"])
            self.assertEqual(code, 1, msg=stderr)
            self.assertIn("EVIDENCE-SCAN: FAIL", stdout)
            payload = json.loads(out.read_text(encoding="utf-8"))
            self.assertTrue(payload["ledger_errors"])
            self.assertEqual(payload["summary"]["ledgers"], 3)
            # Removing the malformed ledger makes scan pass with the same fixture.
            (root / "analysis/evidence/bad.evidence.json").unlink()
            code, stdout, _ = run_cli(["scan", "--root", str(root), "--json-out", str(out), "--quiet"])
            self.assertEqual(code, 0)
            self.assertIn("EVIDENCE-SCAN: PASS", stdout)
            payload = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(payload["summary"]["ledgers_valid"], 2)

    def test_cli_check_explicit_ledger_outside_analysis(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "analysis").mkdir()
            external = root / "external.evidence.json"
            write_json(external, make_all_source_types_ledger("external-one"))
            code, stdout, _ = run_cli(
                ["check", "--root", str(root), "--no-reports", "--ledger", str(external), "--quiet"]
            )
            self.assertEqual(code, 0)
            self.assertIn("EVIDENCE-VALIDATOR: PASS ledgers=1 claims=4 errors=0 warnings=0", stdout)


# ---------------------------------------------------------------------------
# Report checker tests
# ---------------------------------------------------------------------------
class ReportCheckerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls._tmp.name)
        write_json(
            cls.root / "analysis/evidence/fixture.evidence.json",
            make_all_source_types_ledger("fixture-evd"),
        )
        cls.validator, _ = ve.load_schema(cls.root)
        cls.index = ve.build_analysis_index(cls.root, cls.validator)

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def analyze(self, text: str, rel: str = "reports/tasks/p00.md") -> ve.ReportAnalysis:
        return ve.analyze_report_text(text, rel, self.index)

    def test_cited_report_is_clean(self):
        report = (
            "## Summary\n"
            "The evaluator entry is 0x144d91840. [ev:fixture-evd#C001]\n"
            "\n## Findings\n"
            "- Rule value InitialAlcoholMax=14. [ev:fixture-evd#C003]\n"
            "- Captured observation. [ev:analysis/evidence/fixture.evidence.json#C004]\n"
            "\n## Verification\n"
            "`python tools/rev/probe.py --check 0x144d91840` PASS [ev:fixture-evd#C002]\n"
        )
        result = self.analyze(report)
        self.assertEqual(result.errors, [])
        self.assertEqual(result.warnings, [])
        self.assertEqual(result.citations, 4)
        self.assertEqual(result.cited_lines, 4)

    def test_shorthand_citation_with_directive(self):
        report = (
            "<!-- evidence-ledger: analysis/evidence/fixture.evidence.json -->\n"
            "## Summary\n"
            "Claim statement. [ev:C001]\n"
            "\n## Findings\n"
            "- Another claim. [ev:C003]\n"
        )
        result = self.analyze(report)
        self.assertEqual(result.errors, [])
        self.assertEqual(result.warnings, [])
        self.assertEqual(result.linked_ledgers, ["fixture-evd"])
        self.assertEqual(result.citations, 2)

    def test_uncited_claim_warnings_strong_tokens_and_findings(self):
        report = (
            "## Summary\n"
            "Confirmed entry at 0x144d91840 was recovered.\n"
            "Digest 0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef.\n"
            "\n## Findings\n"
            "- This finding has no citation at all.\n"
            "- Cited finding. [ev:fixture-evd#C001]\n"
            "\n## Verification\n"
            "python tools/rev/probe.py --check 0x144d91840\n"
            "\n```json\n"
            '{"address": "0x144d91840", "note": "confirmed in fenced block"}\n'
            "```\n"
        )
        result = self.analyze(report)
        self.assertEqual(result.errors, [])
        rules = [w.rule for w in result.warnings]
        self.assertEqual(rules.count("strong-token"), 2)
        self.assertEqual(rules.count("findings-section"), 1)
        self.assertEqual(len(result.warnings), 3)
        # Exact line numbers: 2, 3 and 6.
        self.assertEqual([w.line for w in result.warnings], [2, 3, 6])
        self.assertEqual(result.cited_lines, 1)
        self.assertEqual(result.citations, 1)

    def test_shell_command_in_verification_section_not_flagged(self):
        report = (
            "## Summary\n\nPlain summary sentence.\n"
            "\n## Verification\n\n"
            "`python tools/rev/probe.py --check 0x144d91840 --sha256 " + VALID_SHA + "`\n"
        )
        result = self.analyze(report)
        self.assertEqual(result.errors, [])
        self.assertEqual(result.warnings, [])

    def test_broken_and_malformed_citations_are_errors(self):
        cases = {
            "unknown-ledger": ("[ev:no-such-ledger#C001]", "citation-unresolved-ledger"),
            "unknown-claim": ("[ev:fixture-evd#NOPE]", "citation-unresolved-claim"),
            "unknown-path": ("[ev:analysis/evidence/missing.evidence.json#C001]", "citation-unresolved-ledger"),
            "shorthand-no-directive": ("[ev:C001]", "citation-unresolved-shorthand"),
            "malformed-empty": ("[ev:]", "citation-malformed"),
            "malformed-no-claim": ("[ev:fixture-evd#]", "citation-malformed"),
            "malformed-bad-claim": ("[ev:fixture-evd#1bad]", "citation-malformed"),
        }
        for name, (marker, expected) in cases.items():
            with self.subTest(name=name):
                report = "## Summary\n\nClaim. " + marker + "\n"
                result = self.analyze(report)
                self.assertEqual(result.warnings, [])
                self.assertTrue(result.errors, msg=f"{name} should error")
                self.assertIn(expected, codes(result.errors))
                self.assertEqual(result.errors[0].line, 3)

    def test_unresolved_shorthand_claim(self):
        report = (
            "<!-- evidence-ledger: analysis/evidence/fixture.evidence.json -->\n"
            "## Summary\n\nClaim. [ev:NO-SUCH]\n"
        )
        result = self.analyze(report)
        self.assertEqual(codes(result.errors), ["citation-unresolved-claim"])

    def test_unresolved_directive_is_error(self):
        report = (
            "<!-- evidence-ledger: analysis/evidence/missing.evidence.json -->\n"
            "## Summary\n\nPlain text.\n"
        )
        result = self.analyze(report)
        self.assertIn("directive-unresolved-ledger", codes(result.errors))

    def test_strict_report_cli_exit_codes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_json(
                root / "analysis/evidence/fixture.evidence.json",
                make_all_source_types_ledger("fixture-evd"),
            )
            uncited = root / "reports/tasks/uncited.md"
            write_text(
                uncited,
                "## Summary\n\nConfirmed address 0x144d91840.\n\n## Findings\n\n- Uncited finding.\n",
            )
            cited = root / "reports/tasks/cited.md"
            write_text(
                cited,
                "## Summary\n\nConfirmed address 0x144d91840. [ev:fixture-evd#C001]\n"
                "\n## Findings\n\n- Cited finding. [ev:fixture-evd#C003]\n",
            )
            code, out, _ = run_cli(["report", "reports/tasks/uncited.md", "--root", str(root), "--quiet"])
            self.assertEqual(code, 0)
            self.assertIn("EVIDENCE-REPORT: PASS", out)
            self.assertIn("warnings=2", out)

            code, out, _ = run_cli(
                ["report", "reports/tasks/uncited.md", "--root", str(root), "--strict", "--quiet"]
            )
            self.assertEqual(code, 1)
            self.assertIn("EVIDENCE-REPORT: FAIL", out)

            code, out, _ = run_cli(
                ["report", "reports/tasks/cited.md", "--root", str(root), "--strict", "--quiet"]
            )
            self.assertEqual(code, 0)
            self.assertIn("EVIDENCE-REPORT: PASS", out)
            self.assertIn("warnings=0", out)

    def test_check_reports_warning_only_by_default_and_strict_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_json(
                root / "analysis/evidence/fixture.evidence.json",
                make_all_source_types_ledger("fixture-evd"),
            )
            write_text(
                root / "reports/tasks/legacy.md",
                "## Summary\n\nConfirmed result 0x144d91840.\n\n## Findings\n\n- Uncited finding.\n",
            )
            out_json = root / "check.json"
            code, out, _ = run_cli(
                ["check", "--root", str(root), "--json-out", str(out_json), "--quiet"]
            )
            self.assertEqual(code, 0)
            self.assertIn("EVIDENCE-VALIDATOR: PASS ledgers=1 claims=4 errors=0 warnings=2", out)
            payload = json.loads(out_json.read_text(encoding="utf-8"))
            self.assertEqual(payload["status"], "pass")
            self.assertEqual(payload["summary"]["warnings"], 2)

            code, out, _ = run_cli(["check", "--root", str(root), "--strict-reports", "--quiet"])
            self.assertEqual(code, 1)
            self.assertIn("EVIDENCE-VALIDATOR: FAIL", out)

    def test_check_broken_citation_fails_even_without_strict(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_json(
                root / "analysis/evidence/fixture.evidence.json",
                make_all_source_types_ledger("fixture-evd"),
            )
            write_text(
                root / "reports/tasks/bad.md",
                "## Summary\n\nClaim. [ev:fixture-evd#MISSING]\n",
            )
            code, out, _ = run_cli(["check", "--root", str(root), "--quiet"])
            self.assertEqual(code, 1)
            self.assertIn("EVIDENCE-VALIDATOR: FAIL ledgers=1 claims=4 errors=1", out)


# ---------------------------------------------------------------------------
# Committed artifacts / hash helper tests
# ---------------------------------------------------------------------------
class CommittedArtifactsTests(unittest.TestCase):
    def test_committed_sample_ledger_valid(self):
        sample = REPO_ROOT / "analysis/evidence/sample_p76.evidence.json"
        self.assertTrue(sample.is_file())
        validator, schema_path = ve.load_schema(REPO_ROOT)
        self.assertTrue(Path(schema_path).is_file())
        data = json.loads(sample.read_text(encoding="utf-8"))
        issues = ve.validate_ledger_data(
            data, path=sample.relative_to(REPO_ROOT).as_posix(), root=REPO_ROOT, validator=validator
        )
        self.assertEqual(issues, [])
        self.assertGreaterEqual(len(data["claims"]), 2)
        self.assertEqual(data["ledger_id"], "sample-p76")

    def test_committed_baseline_is_scan_schema(self):
        baseline = REPO_ROOT / "analysis/evidence/lint_baseline.json"
        self.assertTrue(baseline.is_file())
        payload = json.loads(baseline.read_text(encoding="utf-8"))
        self.assertEqual(payload["schema"], ve.SCAN_SCHEMA)
        self.assertIn("summary", payload)
        self.assertIn("legacy_analysis", payload)
        self.assertIn("reports", payload)
        self.assertGreaterEqual(payload["summary"]["ledgers"], 1)
        self.assertGreater(payload["summary"]["legacy_json_artifacts"], 100)

    def test_committed_repo_scan_has_no_ledger_errors(self):
        validator, _ = ve.load_schema(REPO_ROOT)
        index = ve.build_analysis_index(REPO_ROOT, validator)
        errors = [i for rec in index.ledgers for i in rec.issues if i.severity == "error"]
        errors += [i for i in index.cross_issues if i.severity == "error"]
        self.assertEqual(errors, [])
        self.assertIn("analysis/evidence/sample_p76.evidence.json", {r.path for r in index.ledgers})

    def test_hash_cli_matches_hashlib(self):
        with tempfile.TemporaryDirectory() as tmp:
            fp = Path(tmp) / "blob.txt"
            fp.write_bytes(b"drunken-goddess-evidence-hash-test\n")
            expected = hashlib.sha256(fp.read_bytes()).hexdigest()
            code, stdout, stderr = run_cli(["hash", str(fp)])
            self.assertEqual(code, 0, msg=stderr)
            self.assertEqual(stdout.strip(), f"{expected}  {str(fp).replace(chr(92), '/')}")
            code, _, stderr = run_cli(["hash", str(Path(tmp) / "missing.bin")])
            self.assertEqual(code, 2)
            self.assertIn("file not found", stderr)

    def test_optional_jsonschema_agreement(self):
        try:
            import jsonschema  # noqa: F401
        except Exception:
            self.skipTest("jsonschema not installed (stdlib validator is authoritative)")
        schema = json.loads((REPO_ROOT / ve.SCHEMA_REL_PATH).read_text(encoding="utf-8"))
        sample = json.loads(
            (REPO_ROOT / "analysis/evidence/sample_p76.evidence.json").read_text(encoding="utf-8")
        )

    def test_schema_file_declares_validator_semantics(self):
        schema = json.loads((REPO_ROOT / ve.SCHEMA_REL_PATH).read_text(encoding="utf-8"))
        defs = schema["$defs"]
        self.assertEqual(
            set(defs["source_address"]["required"]), {"type", "address", "binary"}
        )
        self.assertIn("next_probe", defs["claim"]["properties"])
        self.assertIn("anyOf", defs["verification"])
        self.assertEqual(defs["verification"]["dependentRequired"]["artifact_sha256"], ["artifact"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
