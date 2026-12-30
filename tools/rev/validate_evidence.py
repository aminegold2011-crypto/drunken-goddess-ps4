#!/usr/bin/env python3
"""Evidence ledger validator and report claim-citation checker (task p76).

Wave 5 requires every reverse-engineering / port claim to cite primary evidence:
a shipping-exe address, pseudocode excerpt, xref, cooked data asset/field, or a
runtime trace -- with an explicit confidence level and a reproducible
verification command + SHA-256 digest.  This tool is the single stdlib-only
checker for that contract:

  * loads docs/rev/evidence_ledger.schema.json and validates JSON evidence
    ledgers (schema ``dgps4.evidence-ledger.v1``) discovered under analysis/**;
  * re-computes hashes of repo-relative artifacts declared next to
    ``artifact_sha256`` fields and rejects mismatches/missing repo artifacts;
  * scans Markdown reports for claim-like lines without ``[ev:...]`` citations
    and emits warnings (fatal only with ``--strict-reports``/``--strict``);
  * resolves ``[ev:<ledger_id>#<claim_id>]``, path citations and shorthand
    ``[ev:<claim_id>]`` citations (with an
    ``<!-- evidence-ledger: analysis/...evidence.json -->`` directive) against
    the discovered ledgers, rejecting unresolved/malformed citations;
  * scans every analysis/**/*.json file and classifies it as an evidence ledger,
    a legacy data extract (with migration candidates called out), or a
    validator-generated scan report.

Verification commands recorded in ledgers are NEVER executed by this tool: they
are data from the repository, may require originals/tools unavailable in CI,
and must not be treated as instructions.  Run trusted commands separately.

Usage (from the repository root):
  python tools/rev/validate_evidence.py check
  python tools/rev/validate_evidence.py check --reports
  python tools/rev/validate_evidence.py report reports/tasks/p76.md --strict
  python tools/rev/validate_evidence.py scan --json-out analysis/evidence/lint_baseline.json
  python tools/rev/validate_evidence.py hash analysis/gameplay/extracted/data/drinks.json

Exit codes: 0 = pass (warnings allowed unless strict), 1 = validation errors
(or warnings in strict report mode), 2 = usage / I/O error.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

SCHEMA_VERSION = "dgps4.evidence-ledger.v1"
SCHEMA_REL_PATH = "docs/rev/evidence_ledger.schema.json"
SCHEMA_FILENAME = "evidence_ledger.schema.json"
EVIDENCE_DIR_PREFIX = "analysis/evidence/"
LEDGER_SUFFIX = ".evidence.json"
SCAN_SCHEMA = "dgps4.evidence-scan.v1"
LINT_SCHEMA_PREFIXES = ("dgps4.evidence-scan.", "dgps4.evidence-lint-")

SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
ADDRESS_RE = re.compile(r"^0x[0-9a-fA-F]{4,16}$")
PLACEHOLDER_RE = re.compile(
    r"^\s*(?:todo|tbd|fixme|xxx|\?+|-+|placeholder|n/?a|none|<[^>]*>)\s*$",
    re.IGNORECASE,
)
REPO_PREFIXES = (
    "analysis/",
    "docs/",
    "reports/",
    "tools/",
    "tests/",
    "src/",
    "scripts/",
    "data/",
    "agent-kit/",
    "board/",
)
PLACEHOLDER_FIELDS = {
    "statement",
    "next_probe",
    "function",
    "excerpt",
    "asset",
    "field",
    "observation",
    "trace",
    "command",
    "expected_output",
    "binary",
    "from",
    "to",
    "decompiler",
}

# ---------------------------------------------------------------------------
# Report citation regexes and heuristics
# ---------------------------------------------------------------------------
ANY_EV_MARKER_RE = re.compile(r"\[ev:[^\]]*\]")
FULL_CITATION_RE = re.compile(
    r"^\[ev:([A-Za-z0-9][A-Za-z0-9._/-]*)#([A-Za-z][A-Za-z0-9_.-]{1,63})\]$"
)
SHORT_CITATION_RE = re.compile(r"^\[ev:([A-Za-z][A-Za-z0-9_.-]{1,63})\]$")
EVIDENCE_DIRECTIVE_RE = re.compile(
    r"<!--\s*evidence-ledger\s*:\s*(.+?)\s*-->", re.IGNORECASE | re.DOTALL
)
FENCE_RE = re.compile(r"^(`{3,}|~{3,})")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
TABLE_SEPARATOR_RE = re.compile(r"^\s*\|?[\s:|-]+\|?\s*$")
HR_RE = re.compile(r"^\s*([-*_])(?:\s*\1){2,}\s*$")
ADDRESS_TOKEN_RE = re.compile(r"\b0x[0-9a-fA-F]{6,16}\b")
HEX64_TOKEN_RE = re.compile(r"\b[0-9a-f]{64}\b")
CLAIM_WORD_RE = re.compile(
    r"\b(confirmed|verified|proven|recovered|exactly|exact|reproduced|reproduces|"
    r"parity|passes|passed|matches|implements|PASS)\b",
    re.IGNORECASE,
)
COMMAND_LINE_RE = re.compile(
    r"^(?:\$|>|python3?|pwsh|powershell|git|cmake|ctest|ninja|bash|sh|curl|ffmpeg|"
    r"\./|\.\\|tools/|scripts/|src/)\b",
    re.IGNORECASE,
)
MIGRATION_KEYS = {
    "evidence",
    "evidence_sources",
    "claims",
    "confidence",
    "sources",
    "verification",
    "provenance",
    "recovered",
    "verified",
}


# ---------------------------------------------------------------------------
# Data types
# ---------------------------------------------------------------------------
@dataclass
class Issue:
    severity: str  # "error" | "warning"
    path: str
    code: str
    message: str
    line: Optional[int] = None
    rule: Optional[str] = None
    excerpt: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        out: Dict[str, Any] = {
            "severity": self.severity,
            "path": self.path,
            "code": self.code,
            "message": self.message,
        }
        if self.line is not None:
            out["line"] = self.line
        if self.rule is not None:
            out["rule"] = self.rule
        if self.excerpt is not None:
            out["excerpt"] = self.excerpt
        return out


@dataclass
class LedgerRecord:
    path: str
    data: Optional[Dict[str, Any]]
    parse_error: Optional[str]
    issues: List[Issue]
    sha256: str
    bytes: int

    @property
    def ledger_id(self) -> Optional[str]:
        if isinstance(self.data, dict) and isinstance(self.data.get("ledger_id"), str):
            return self.data["ledger_id"]
        return None

    @property
    def claim_count(self) -> int:
        if isinstance(self.data, dict) and isinstance(self.data.get("claims"), list):
            return len(self.data["claims"])
        return 0

    @property
    def error_count(self) -> int:
        return sum(1 for i in self.issues if i.severity == "error")

    def to_scan_dict(self) -> Dict[str, Any]:
        data = self.data if isinstance(self.data, dict) else {}
        claims = data.get("claims") if isinstance(data.get("claims"), list) else []
        conf: Dict[str, int] = {}
        for claim in claims:
            if isinstance(claim, dict) and isinstance(claim.get("confidence"), str):
                key = claim["confidence"]
                conf[key] = conf.get(key, 0) + 1
        return {
            "path": self.path,
            "sha256": self.sha256,
            "bytes": self.bytes,
            "ledger_id": self.ledger_id,
            "schema": data.get("schema"),
            "title": data.get("title"),
            "task": data.get("task"),
            "claims": self.claim_count,
            "confidence_counts": dict(sorted(conf.items())),
            "status": "pass" if self.error_count == 0 else "fail",
            "errors": [i.to_dict() for i in self.issues],
        }


@dataclass
class ReportAnalysis:
    path: str
    citations: int
    cited_lines: int
    claim_lines: int
    errors: List[Issue]
    warnings: List[Issue]
    warning_rules: Dict[str, int]
    linked_ledgers: List[str]

    def stats_dict(self) -> Dict[str, Any]:
        return {
            "path": self.path,
            "citations": self.citations,
            "cited_lines": self.cited_lines,
            "claim_warnings": len(self.warnings),
            "warning_rules": dict(sorted(self.warning_rules.items())),
            "errors": len(self.errors),
            "linked_ledgers": list(self.linked_ledgers),
        }


@dataclass
class AnalysisIndex:
    ledgers: List[LedgerRecord]
    legacy: List[Dict[str, Any]]
    lint_reports: int
    by_path: Dict[str, Dict[str, Any]]
    by_id: Dict[str, List[LedgerRecord]]
    cross_issues: List[Issue]


# ---------------------------------------------------------------------------
# Hashing / JSON helpers
# ---------------------------------------------------------------------------
def sha256_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def canonical_json(payload: Any) -> str:
    return json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True) + "\n"


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(canonical_json(payload), encoding="utf-8", newline="\n")


def repo_root_default() -> Path:
    return Path(__file__).resolve().parents[2]


def _is_repo_relative(path_str: str) -> bool:
    if not path_str or path_str.startswith(("/", "\\")):
        return False
    if re.match(r"^[A-Za-z]:[\\/]", path_str):
        return False
    return ".." not in Path(path_str.replace("\\", "/")).parts


# ---------------------------------------------------------------------------
# Minimal Draft 2020-12 JSON Schema validator (stdlib only)
# ---------------------------------------------------------------------------
class SchemaDefinitionError(RuntimeError):
    pass


def _json_equal(a: Any, b: Any) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return type(a) is type(b) and a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return a == b
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_json_equal(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_json_equal(x, y) for x, y in zip(a, b))
    return a == b


def _json_type_ok(instance: Any, expected: str) -> bool:
    if expected == "object":
        return isinstance(instance, dict)
    if expected == "array":
        return isinstance(instance, list)
    if expected == "string":
        return isinstance(instance, str)
    if expected == "integer":
        return isinstance(instance, int) and not isinstance(instance, bool)
    if expected == "number":
        return isinstance(instance, (int, float)) and not isinstance(instance, bool)
    if expected == "boolean":
        return isinstance(instance, bool)
    if expected == "null":
        return instance is None
    raise SchemaDefinitionError(f"unsupported schema type {expected!r}")


class JsonSchemaValidator:
    """Small, deterministic JSON Schema 2020-12 subset used by the ledger schema.

    Supports: $ref (local JSON pointers), type, const, enum, required,
    properties, additionalProperties, dependentRequired, items, minItems,
    maxItems, uniqueItems, minLength, maxLength, pattern, minimum, maximum,
    allOf, anyOf, oneOf, if/then/else.  Annotation keywords are ignored.
    """

    def __init__(self, schema: Dict[str, Any]):
        if not isinstance(schema, dict):
            raise SchemaDefinitionError("schema root must be an object")
        self.schema = schema

    def _resolve(self, ref: str) -> Dict[str, Any]:
        if not isinstance(ref, str) or not ref.startswith("#/"):
            raise SchemaDefinitionError(f"unsupported $ref {ref!r}")
        node: Any = self.schema
        for raw in ref[2:].split("/"):
            part = raw.replace("~1", "/").replace("~0", "~")
            if not isinstance(node, dict) or part not in node:
                raise SchemaDefinitionError(f"unresolved $ref {ref!r}")
            node = node[part]
        if not isinstance(node, dict):
            raise SchemaDefinitionError(f"$ref {ref!r} does not target a schema object")
        return node

    def errors(
        self, instance: Any, schema: Optional[Dict[str, Any]] = None, path: str = "$"
    ) -> List[Tuple[str, str]]:
        if schema is None:
            schema = self.schema
        if schema is True:
            return []
        if schema is False:
            return [(path, "value is forbidden by schema")]
        if not isinstance(schema, dict):
            raise SchemaDefinitionError(f"schema node at {path} is not an object")

        if "$ref" in schema:
            target = self._resolve(schema["$ref"])
            # 2020-12 allows siblings of $ref; validate both.
            siblings = {k: v for k, v in schema.items() if k != "$ref"}
            out = self.errors(instance, target, path)
            if siblings:
                out.extend(self.errors(instance, siblings, path))
            return out

        errs: List[Tuple[str, str]] = []

        if "type" in schema:
            types = schema["type"]
            if isinstance(types, str):
                types = [types]
            if not any(_json_type_ok(instance, t) for t in types):
                return [(path, f"expected type {'|'.join(types)}, got {type(instance).__name__}")]

        if "const" in schema:
            if not _json_equal(instance, schema["const"]):
                errs.append((path, f"must equal {schema['const']!r}"))

        if "enum" in schema:
            if not any(_json_equal(instance, v) for v in schema["enum"]):
                errs.append((path, f"must be one of {schema['enum']!r}"))

        if "allOf" in schema:
            for sub in schema["allOf"]:
                errs.extend(self.errors(instance, sub, path))

        if "anyOf" in schema:
            branch_errors = [self.errors(instance, sub, path) for sub in schema["anyOf"]]
            if not any(not e for e in branch_errors):
                errs.append((path, "must match at least one allowed schema branch"))

        if "oneOf" in schema:
            branch_errors = [self.errors(instance, sub, path) for sub in schema["oneOf"]]
            valid = sum(1 for e in branch_errors if not e)
            if valid != 1:
                detail = self._oneof_detail(instance, schema["oneOf"], branch_errors)
                if valid == 0:
                    errs.append((path, f"must match exactly one source schema branch; {detail}"))
                else:
                    errs.append((path, f"matches {valid} schema branches; must match exactly one"))

        if "if" in schema:
            cond_ok = not self.errors(instance, schema["if"], path)
            if cond_ok and "then" in schema:
                errs.extend(self.errors(instance, schema["then"], path))
            elif not cond_ok and "else" in schema:
                errs.extend(self.errors(instance, schema["else"], path))

        if isinstance(instance, dict):
            props = schema.get("properties", {})
            for req in schema.get("required", []):
                if req not in instance:
                    errs.append((f"{path}.{req}", "required property is missing"))
            for key, value in instance.items():
                if key in props:
                    errs.extend(self.errors(value, props[key], f"{path}.{key}"))
                elif "additionalProperties" in schema:
                    extra = schema["additionalProperties"]
                    if extra is False:
                        errs.append((f"{path}.{key}", "additional property is not allowed"))
                    elif isinstance(extra, dict):
                        errs.extend(self.errors(value, extra, f"{path}.{key}"))
            for key, deps in schema.get("dependentRequired", {}).items():
                if key in instance:
                    for dep in deps:
                        if dep not in instance:
                            errs.append(
                                (f"{path}.{dep}", f"required when '{key}' is present")
                            )

        if isinstance(instance, list):
            if "minItems" in schema and len(instance) < schema["minItems"]:
                errs.append((path, f"array needs >= {schema['minItems']} item(s)"))
            if "maxItems" in schema and len(instance) > schema["maxItems"]:
                errs.append((path, f"array allows <= {schema['maxItems']} item(s)"))
            if schema.get("uniqueItems"):
                seen: List[Any] = []
                for item in instance:
                    if any(_json_equal(item, s) for s in seen):
                        errs.append((path, "array items must be unique"))
                        break
                    seen.append(item)
            if isinstance(schema.get("items"), dict):
                for idx, item in enumerate(instance):
                    errs.extend(self.errors(item, schema["items"], f"{path}[{idx}]"))

        if isinstance(instance, str):
            if "minLength" in schema and len(instance) < schema["minLength"]:
                errs.append((path, f"string shorter than minLength {schema['minLength']}"))
            if "maxLength" in schema and len(instance) > schema["maxLength"]:
                errs.append((path, f"string longer than maxLength {schema['maxLength']}"))
            if "pattern" in schema:
                try:
                    if re.search(schema["pattern"], instance) is None:
                        errs.append((path, f"does not match pattern {schema['pattern']!r}"))
                except re.error as exc:
                    raise SchemaDefinitionError(
                        f"invalid schema pattern {schema['pattern']!r}: {exc}"
                    ) from exc

        if isinstance(instance, (int, float)) and not isinstance(instance, bool):
            if "minimum" in schema and instance < schema["minimum"]:
                errs.append((path, f"must be >= {schema['minimum']}"))
            if "maximum" in schema and instance > schema["maximum"]:
                errs.append((path, f"must be <= {schema['maximum']}"))

        return errs

    def _oneof_detail(
        self,
        instance: Any,
        branches: Sequence[Any],
        branch_errors: Sequence[List[Tuple[str, str]]],
    ) -> str:
        # Prefer the branch selected by a literal "type" discriminator so
        # source-specific errors are reported instead of 5 wrong-branch errors.
        if isinstance(instance, dict) and isinstance(instance.get("type"), str):
            for branch, errs in zip(branches, branch_errors):
                if isinstance(branch, dict) and "$ref" in branch:
                    branch = self._resolve(branch["$ref"])
                if (
                    isinstance(branch, dict)
                    and isinstance(branch.get("properties"), dict)
                    and branch["properties"].get("type", {}).get("const") == instance["type"]
                ):
                    msgs = [f"{p}: {m}" for p, m in errs[:4]]
                    return "; ".join(msgs) if msgs else "branch invalid"
        # Otherwise report the branch with the fewest errors (usually the
        # intended source type with one missing field).
        best = min(branch_errors, key=len)
        msgs = [f"{p}: {m}" for p, m in best[:4]]
        return "; ".join(msgs) if msgs else "no branch matched"


def load_schema(root: Path) -> Tuple[JsonSchemaValidator, str]:
    candidates = [root / SCHEMA_REL_PATH, repo_root_default() / SCHEMA_REL_PATH]
    for candidate in candidates:
        if candidate.is_file():
            try:
                schema = json.loads(candidate.read_text(encoding="utf-8"))
            except Exception as exc:  # noqa: BLE001
                raise SchemaDefinitionError(
                    f"cannot parse schema {candidate}: {exc}"
                ) from exc
            return JsonSchemaValidator(schema), str(candidate)
    raise SchemaDefinitionError(
        f"evidence schema not found at {SCHEMA_REL_PATH} (or next to validator)"
    )


# ---------------------------------------------------------------------------
# Ledger validation (schema + semantic cross-field rules)
# ---------------------------------------------------------------------------
def _value_placeholder(value: Any) -> bool:
    return isinstance(value, str) and (
        not value.strip() or PLACEHOLDER_RE.match(value) is not None
    )


def _iter_placeholder_fields(obj: Any, path: str = "") -> Iterable[Tuple[str, Any]]:
    if isinstance(obj, dict):
        for key, value in obj.items():
            cur = f"{path}.{key}" if path else key
            if key in PLACEHOLDER_FIELDS:
                yield cur, value
            if key in ("sources", "verification"):
                yield from _iter_placeholder_fields(value, cur)
            elif isinstance(value, (dict, list)) and key not in ("metadata", "notes"):
                if key not in PLACEHOLDER_FIELDS:
                    yield from _iter_placeholder_fields(value, cur)
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            yield from _iter_placeholder_fields(item, f"{path}[{idx}]")


def _check_artifact_pair(
    obj: Any,
    root: Optional[Path],
    ledger_path: str,
    loc: str,
    issues: List[Issue],
    *,
    check_artifacts: bool,
) -> None:
    if not isinstance(obj, dict):
        return
    artifact = obj.get("artifact")
    declared = obj.get("artifact_sha256")
    if not (isinstance(artifact, str) and isinstance(declared, str)):
        return
    if not SHA256_RE.match(declared):
        return  # schema error already reported
    if not (check_artifacts and root is not None and _is_repo_relative(artifact)):
        return
    rel = artifact.replace("\\", "/")
    fp = root / rel
    if not fp.is_file():
        if rel.startswith(REPO_PREFIXES):
            issues.append(
                Issue(
                    "error",
                    ledger_path,
                    "artifact-missing",
                    f"{loc}: declared repo artifact does not exist: {rel}",
                )
            )
        return
    actual = sha256_file(fp)
    if actual != declared:
        issues.append(
            Issue(
                "error",
                ledger_path,
                "artifact-hash-mismatch",
                f"{loc}: artifact {rel} sha256 is {actual}, declared {declared}",
            )
        )


def validate_ledger_data(
    data: Any,
    *,
    path: str = "<ledger>",
    root: Optional[Path] = None,
    validator: Optional[JsonSchemaValidator] = None,
    check_artifacts: bool = True,
) -> List[Issue]:
    if validator is None:
        validator, _ = load_schema(root or repo_root_default())
    issues: List[Issue] = []
    for err_path, msg in validator.errors(data):
        issues.append(Issue("error", path, "schema", f"{err_path}: {msg}"))

    if not isinstance(data, dict):
        return issues

    claims = data.get("claims")
    if isinstance(claims, list):
        seen_ids: Dict[str, int] = {}
        for idx, claim in enumerate(claims):
            if not isinstance(claim, dict):
                continue
            cid = claim.get("id")
            loc = f"claims[{idx}]"
            if isinstance(cid, str):
                loc = f"claims[{idx}]({cid})"
                if cid in seen_ids:
                    issues.append(
                        Issue(
                            "error",
                            path,
                            "duplicate-claim-id",
                            f"{loc}: claim id '{cid}' already used at claims[{seen_ids[cid]}]",
                        )
                    )
                else:
                    seen_ids[cid] = idx
            for field_path, value in _iter_placeholder_fields(claim, loc):
                if _value_placeholder(value):
                    issues.append(
                        Issue(
                            "error",
                            path,
                            "placeholder-text",
                            f"{field_path}: empty or placeholder value {value!r}",
                        )
                    )
            _check_artifact_pair(
                claim.get("verification"),
                root,
                path,
                f"{loc}.verification",
                issues,
                check_artifacts=check_artifacts,
            )
            sources = claim.get("sources")
            if isinstance(sources, list):
                for sidx, src in enumerate(sources):
                    _check_artifact_pair(
                        src,
                        root,
                        path,
                        f"{loc}.sources[{sidx}]",
                        issues,
                        check_artifacts=check_artifacts,
                    )
    return issues


# ---------------------------------------------------------------------------
# Analysis tree discovery / classification
# ---------------------------------------------------------------------------
def _extract_schema_value(data: Any) -> Optional[str]:
    if not isinstance(data, dict):
        return None
    for key in ("schema", "$schema"):
        val = data.get(key)
        if isinstance(val, str) and val:
            return val
    return None


def _is_lint_report_schema(schema: Optional[str]) -> bool:
    return isinstance(schema, str) and any(
        schema.startswith(prefix) for prefix in LINT_SCHEMA_PREFIXES
    )


def _expected_ledger_path(rel: str) -> bool:
    return rel.endswith(LEDGER_SUFFIX) or rel.startswith(EVIDENCE_DIR_PREFIX)


def _is_ledger_data(rel: str, data: Any) -> bool:
    schema = _extract_schema_value(data)
    if _is_lint_report_schema(schema):
        return False
    if _expected_ledger_path(rel):
        return True
    if schema == SCHEMA_VERSION:
        return True
    if isinstance(schema, str) and SCHEMA_FILENAME in schema:
        return True
    return False


def _scan_migration_keys(obj: Any, found: set, depth: int = 0) -> None:
    if depth > 4:
        return
    if isinstance(obj, dict):
        for key, value in obj.items():
            if key in MIGRATION_KEYS:
                found.add(key)
            _scan_migration_keys(value, found, depth + 1)
    elif isinstance(obj, list):
        for item in obj[:25]:
            _scan_migration_keys(item, found, depth + 1)


def build_analysis_index(
    root: Path,
    validator: JsonSchemaValidator,
    *,
    check_artifacts: bool = True,
) -> AnalysisIndex:
    analysis_dir = root / "analysis"
    ledger_records: List[LedgerRecord] = []
    legacy: List[Dict[str, Any]] = []
    lint_reports = 0
    by_path: Dict[str, Dict[str, Any]] = {}
    by_id: Dict[str, List[LedgerRecord]] = {}

    paths: List[Path] = []
    if analysis_dir.is_dir():
        paths = sorted(analysis_dir.rglob("*.json"), key=lambda p: p.relative_to(root).as_posix())

    for fp in paths:
        rel = fp.relative_to(root).as_posix()
        raw = fp.read_bytes()
        digest = sha256_bytes(raw)
        data: Any = None
        parse_error: Optional[str] = None
        try:
            data = json.loads(raw.decode("utf-8"))
        except Exception as exc:  # noqa: BLE001
            parse_error = f"{type(exc).__name__}: {exc}"

        if parse_error is not None:
            if _expected_ledger_path(rel):
                issues = [
                    Issue("error", rel, "ledger-json-parse", f"invalid JSON: {parse_error}")
                ]
                ledger_records.append(
                    LedgerRecord(rel, None, parse_error, issues, digest, len(raw))
                )
            else:
                legacy.append(
                    {
                        "path": rel,
                        "bytes": len(raw),
                        "sha256": digest,
                        "schema": None,
                        "classification": "legacy-unparseable",
                        "reasons": [],
                    }
                )
            continue

        schema = _extract_schema_value(data)
        if _is_lint_report_schema(schema):
            lint_reports += 1
            continue

        if _is_ledger_data(rel, data):
            issues = validate_ledger_data(
                data,
                path=rel,
                root=root,
                validator=validator,
                check_artifacts=check_artifacts,
            )
            rec = LedgerRecord(rel, data if isinstance(data, dict) else None, None, issues, digest, len(raw))
            ledger_records.append(rec)
            if isinstance(data, dict):
                by_path[rel] = data
                lid = data.get("ledger_id")
                if isinstance(lid, str):
                    by_id.setdefault(lid, []).append(rec)
            else:
                # Valid JSON but non-object: still resolvable path with no claims.
                pass
        else:
            found: set = set()
            _scan_migration_keys(data, found)
            reasons = sorted(found)
            legacy.append(
                {
                    "path": rel,
                    "bytes": len(raw),
                    "sha256": digest,
                    "schema": schema,
                    "classification": "migration-candidate" if reasons else "legacy-data",
                    "reasons": reasons,
                }
            )

    cross_issues: List[Issue] = []
    for lid, records in sorted(by_id.items()):
        if len(records) > 1:
            paths_txt = ", ".join(r.path for r in records)
            msg = f"ledger_id '{lid}' is declared by multiple files: {paths_txt}"
            for rec in records:
                issue = Issue("error", rec.path, "duplicate-ledger-id", msg)
                rec.issues.append(issue)
                cross_issues.append(issue)

    return AnalysisIndex(
        ledgers=ledger_records,
        legacy=legacy,
        lint_reports=lint_reports,
        by_path=by_path,
        by_id=by_id,
        cross_issues=cross_issues,
    )


# ---------------------------------------------------------------------------
# Report analysis
# ---------------------------------------------------------------------------
def _claim_tokens(line: str) -> List[str]:
    tokens: List[str] = []
    addr = ADDRESS_TOKEN_RE.search(line)
    if addr:
        tokens.append(f"address:{addr.group(0)}")
    digest = HEX64_TOKEN_RE.search(line)
    if digest:
        tokens.append(f"sha256:{digest.group(0)[:12]}")
    words = sorted({w.lower() for w in CLAIM_WORD_RE.findall(line)})
    if words:
        tokens.append("claim-word:" + ",".join(words))
    return tokens


def _has_claim(data: Dict[str, Any], claim_id: str) -> bool:
    claims = data.get("claims")
    if not isinstance(claims, list):
        return False
    return any(isinstance(c, dict) and c.get("id") == claim_id for c in claims)


def _looks_like_command_line(line: str) -> bool:
    """True for shell/tool command lines, optionally wrapped in inline code."""
    candidate = line.strip()
    if candidate.startswith(("- ", "* ")):
        candidate = candidate[2:].strip()
    candidate = candidate.strip("`").strip()
    return COMMAND_LINE_RE.match(candidate) is not None


def analyze_report_text(
    text: str,
    rel_path: str,
    index: AnalysisIndex,
) -> ReportAnalysis:
    errors: List[Issue] = []
    warnings: List[Issue] = []
    warning_rules: Dict[str, int] = {}
    linked_paths: List[str] = []
    linked_ledgers: List[str] = []
    citations = 0
    cited_lines = 0
    claim_lines = 0

    # Directives may appear anywhere in the report.  Collect first so shorthand
    # citations resolve even when the directive is near the top or in a footer.
    for match in EVIDENCE_DIRECTIVE_RE.finditer(text):
        lineno = text.count("\n", 0, match.start()) + 1
        raw = match.group(1).strip()
        for token in re.split(r"[\s,]+", raw):
            token = token.strip("`'\"").strip()
            if not token:
                continue
            norm = token.replace("\\", "/")
            while norm.startswith("./"):
                norm = norm[2:]
            data = index.by_path.get(norm)
            if data is None:
                errors.append(
                    Issue(
                        "error",
                        rel_path,
                        "directive-unresolved-ledger",
                        f"evidence-ledger directive path is not a discovered ledger: {token}",
                        lineno,
                    )
                )
                continue
            linked_paths.append(norm)
            lid = data.get("ledger_id")
            if isinstance(lid, str) and lid not in linked_ledgers:
                linked_ledgers.append(lid)

    fence_char: Optional[str] = None
    section = ""
    in_findings = False

    for lineno, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()

        fence_match = FENCE_RE.match(stripped)
        if fence_match:
            marker_char = fence_match.group(1)[0]
            if fence_char is None:
                fence_char = marker_char
            elif fence_char == marker_char:
                fence_char = None
            continue
        if fence_char is not None:
            continue

        heading = HEADING_RE.match(stripped)
        if heading:
            level = len(heading.group(1))
            title = heading.group(2).strip()
            if level <= 2:
                section = title
                in_findings = title.lower() == "findings"
            continue

        if not stripped:
            continue
        if stripped.startswith("<!--") and stripped.endswith("-->"):
            continue
        if TABLE_SEPARATOR_RE.match(line) or HR_RE.match(line):
            continue

        # Strip inline HTML comments for token scanning; keep citation markers.
        clean = re.sub(r"<!--.*?-->", "", line).strip()
        if not clean:
            continue

        markers = ANY_EV_MARKER_RE.findall(clean)
        if markers:
            citations += len(markers)
            cited_lines += 1
            for marker in markers:
                full = FULL_CITATION_RE.match(marker)
                if full:
                    ledger_token, claim_id = full.group(1), full.group(2)
                    candidates: List[Dict[str, Any]] = []
                    if ledger_token in index.by_id:
                        candidates = [
                            rec.data
                            for rec in index.by_id[ledger_token]
                            if isinstance(rec.data, dict)
                        ]
                    else:
                        norm = ledger_token.replace("\\", "/")
                        data = index.by_path.get(norm)
                        if isinstance(data, dict):
                            candidates = [data]
                    if not candidates:
                        errors.append(
                            Issue(
                                "error",
                                rel_path,
                                "citation-unresolved-ledger",
                                f"{marker}: unknown ledger '{ledger_token}' (known ids: "
                                f"{', '.join(sorted(index.by_id)[:8]) or 'none'})",
                                lineno,
                            )
                        )
                        continue
                    if not any(_has_claim(data, claim_id) for data in candidates):
                        errors.append(
                            Issue(
                                "error",
                                rel_path,
                                "citation-unresolved-claim",
                                f"{marker}: ledger '{ledger_token}' has no claim id '{claim_id}'",
                                lineno,
                            )
                        )
                    continue

                short = SHORT_CITATION_RE.match(marker)
                if short:
                    claim_id = short.group(1)
                    if not linked_ledgers:
                        errors.append(
                            Issue(
                                "error",
                                rel_path,
                                "citation-unresolved-shorthand",
                                f"{marker}: shorthand citation needs an "
                                "'<!-- evidence-ledger: analysis/...evidence.json -->' "
                                "directive; otherwise use [ev:<ledger_id>#<claim_id>]",
                                lineno,
                            )
                        )
                        continue
                    matched = False
                    for lid in linked_ledgers:
                        for rec in index.by_id.get(lid, []):
                            if isinstance(rec.data, dict) and _has_claim(rec.data, claim_id):
                                matched = True
                                break
                        if matched:
                            break
                    if not matched:
                        errors.append(
                            Issue(
                                "error",
                                rel_path,
                                "citation-unresolved-claim",
                                f"{marker}: linked ledger(s) {linked_ledgers} have no claim id "
                                f"'{claim_id}'",
                                lineno,
                            )
                        )
                    continue

                errors.append(
                    Issue(
                        "error",
                        rel_path,
                        "citation-malformed",
                        f"{marker}: malformed citation; use [ev:<ledger_id>#<claim_id>] "
                        "or shorthand [ev:<claim_id>] with a directive",
                        lineno,
                    )
                )
            continue

        # No citation marker on this line -> look for uncited claim-like content.
        is_command_line = (
            section.lower() in ("verification", "handoff / next steps")
            and _looks_like_command_line(clean)
        )
        tokens = [] if is_command_line else _claim_tokens(clean)
        if tokens:
            claim_lines += 1
            warning_rules["strong-token"] = warning_rules.get("strong-token", 0) + 1
            warnings.append(
                Issue(
                    "warning",
                    rel_path,
                    "uncited-claim",
                    f"claim-like line lacks [ev:...] citation (tokens: {', '.join(tokens)})",
                    lineno,
                    rule="strong-token",
                    excerpt=clean[:160],
                )
            )
            continue

        if in_findings and len(clean) >= 8:
            claim_lines += 1
            warning_rules["findings-section"] = warning_rules.get("findings-section", 0) + 1
            warnings.append(
                Issue(
                    "warning",
                    rel_path,
                    "uncited-claim",
                    "Findings line lacks [ev:...] citation",
                    lineno,
                    rule="findings-section",
                    excerpt=clean[:160],
                )
            )

    return ReportAnalysis(
        path=rel_path,
        citations=citations,
        cited_lines=cited_lines,
        claim_lines=claim_lines,
        errors=errors,
        warnings=warnings,
        warning_rules=warning_rules,
        linked_ledgers=linked_ledgers,
    )


def discover_report_paths(root: Path) -> List[Path]:
    paths: List[Path] = []
    for sub in ("reports/tasks", "reports/helpers"):
        d = root / sub
        if d.is_dir():
            paths.extend(sorted(d.glob("*.md"), key=lambda p: p.name))
    return paths


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------
def _resolve_root(root_arg: Optional[str]) -> Path:
    return Path(root_arg).resolve() if root_arg else repo_root_default()


def _display_rel(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def _ledger_error_summary(records: Sequence[LedgerRecord], cross_issues: Sequence[Issue]) -> Tuple[int, int]:
    errors = sum(r.error_count for r in records)
    errors += sum(1 for i in cross_issues if i.severity == "error")
    claims = sum(r.claim_count for r in records)
    return claims, errors


def _print_issues(issues: Sequence[Issue], *, max_warnings: int, quiet: bool) -> None:
    if quiet:
        return
    shown_warnings = 0
    for issue in issues:
        where = issue.path + (f":{issue.line}" if issue.line is not None else "")
        extra = f" ({issue.rule})" if issue.rule else ""
        if issue.severity == "error":
            print(f"[ERROR] {where}: {issue.code}{extra}: {issue.message}")
        else:
            if max_warnings >= 0 and shown_warnings >= max_warnings:
                continue
            shown_warnings += 1
            excerpt = f" | {issue.excerpt}" if issue.excerpt else ""
            print(f"[WARN] {where}: {issue.code}{extra}: {issue.message}{excerpt}")


def cmd_check(args: argparse.Namespace) -> int:
    root = _resolve_root(args.root)
    try:
        validator, _schema_path = load_schema(root)
    except SchemaDefinitionError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    index = build_analysis_index(root, validator)
    records: List[LedgerRecord] = list(index.ledgers)
    seen_paths = {r.path for r in records}

    for raw in args.ledger or []:
        fp = Path(raw)
        if not fp.is_absolute():
            if (root / raw).is_file():
                fp = root / raw
            else:
                fp = Path.cwd() / raw
        if not fp.is_file():
            print(f"error: ledger not found: {raw}", file=sys.stderr)
            return 2
        rel = _display_rel(fp, root)
        if rel in seen_paths:
            continue
        raw_bytes = fp.read_bytes()
        digest = sha256_bytes(raw_bytes)
        try:
            data = json.loads(raw_bytes.decode("utf-8"))
            issues = validate_ledger_data(data, path=rel, root=root, validator=validator)
            records.append(
                LedgerRecord(rel, data if isinstance(data, dict) else None, None, issues, digest, len(raw_bytes))
            )
        except Exception as exc:  # noqa: BLE001
            issues = [Issue("error", rel, "ledger-json-parse", f"invalid JSON: {exc}")]
            records.append(LedgerRecord(rel, None, str(exc), issues, digest, len(raw_bytes)))
        seen_paths.add(rel)

    ledger_issues: List[Issue] = []
    for rec in records:
        ledger_issues.extend(rec.issues)
    ledger_issues.extend(index.cross_issues)

    report_results: List[ReportAnalysis] = []
    if not args.no_reports:
        for rp in discover_report_paths(root):
            rel = _display_rel(rp, root)
            text = rp.read_text(encoding="utf-8", errors="replace")
            report_results.append(analyze_report_text(text, rel, index))

    report_errors = [i for r in report_results for i in r.errors]
    report_warnings = [i for r in report_results for i in r.warnings]
    all_errors = [i for i in ledger_issues if i.severity == "error"] + report_errors
    claims = sum(r.claim_count for r in records)
    errors = len(all_errors)
    warnings = len(report_warnings)
    fail = errors > 0 or (args.strict_reports and warnings > 0)
    status = "FAIL" if fail else "PASS"

    combined_warnings: List[Issue] = []
    # Interleave warnings in report order for readable text output.
    for r in report_results:
        combined_warnings.extend(r.warnings)
    if not args.quiet:
        _print_issues(all_errors, max_warnings=0, quiet=False)
        _print_issues(combined_warnings, max_warnings=args.max_warnings, quiet=False)
        if args.max_warnings >= 0 and warnings > args.max_warnings:
            print(
                f"[WARN] ... {warnings - args.max_warnings} more uncited-claim warning(s) "
                "suppressed (use --max-warnings -1 to show all)"
            )

    payload = {
        "schema": "dgps4.evidence-check.v1",
        "status": status.lower(),
        "summary": {
            "ledgers": len(records),
            "claims": claims,
            "errors": errors,
            "warnings": warnings,
            "reports_scanned": len(report_results),
            "report_warnings": warnings,
            "strict_reports": bool(args.strict_reports),
        },
        "ledgers": [r.to_scan_dict() for r in records],
        "reports": [r.stats_dict() for r in report_results],
        "issues": {
            "errors": [i.to_dict() for i in all_errors],
            "warning_samples": [i.to_dict() for i in combined_warnings[:50]],
        },
    }
    if args.json_out:
        write_json(Path(args.json_out), payload)

    print(
        f"EVIDENCE-VALIDATOR: {status} ledgers={len(records)} claims={claims} "
        f"errors={errors} warnings={warnings}"
    )
    return 1 if fail else 0


def _scan_payload(
    index: AnalysisIndex, report_results: Sequence[ReportAnalysis]
) -> Dict[str, Any]:
    claims, _errors = _ledger_error_summary(index.ledgers, index.cross_issues)
    ledger_errors = [i for r in index.ledgers for i in r.issues] + list(index.cross_issues)
    ledger_error_dicts = [i.to_dict() for i in ledger_errors if i.severity == "error"]
    report_errors = [i for r in report_results for i in r.errors]
    report_warnings = [i for r in report_results for i in r.warnings]
    warning_rules: Dict[str, int] = {}
    for res in report_results:
        for rule, count in res.warning_rules.items():
            warning_rules[rule] = warning_rules.get(rule, 0) + count

    migration_candidates = sorted(
        e["path"] for e in index.legacy if e["classification"] == "migration-candidate"
    )
    task_reports = [r for r in report_results if r.path.startswith("reports/tasks/")]
    helper_reports = [r for r in report_results if r.path.startswith("reports/helpers/")]

    payload = {
        "schema": SCAN_SCHEMA,
        "generated_by": "tools/rev/validate_evidence.py scan",
        "schema_source": SCHEMA_REL_PATH,
        "summary": {
            "ledgers": len(index.ledgers),
            "ledgers_valid": sum(1 for r in index.ledgers if r.error_count == 0),
            "claims": claims,
            "errors": len(ledger_error_dicts) + len(report_errors),
            "legacy_json_artifacts": len(index.legacy),
            "migration_candidate_artifacts": len(migration_candidates),
            "lint_tool_reports_excluded": index.lint_reports,
            "task_reports": len(task_reports),
            "helper_reports": len(helper_reports),
            "report_citations": sum(r.citations for r in report_results),
            "report_cited_lines": sum(r.cited_lines for r in report_results),
            "report_citation_errors": len(report_errors),
            "report_uncited_warnings": len(report_warnings),
        },
        "ledgers": [r.to_scan_dict() for r in index.ledgers],
        "legacy_analysis": {
            "json_artifacts": len(index.legacy),
            "migration_candidate_count": len(migration_candidates),
            "migration_candidates": migration_candidates,
            "artifacts": index.legacy,
        },
        "reports": {
            "count": len(report_results),
            "stats": [r.stats_dict() for r in report_results],
            "warning_rules": dict(sorted(warning_rules.items())),
            "errors": [i.to_dict() for i in report_errors],
            "warning_samples": [i.to_dict() for i in report_warnings[:50]],
        },
        "ledger_errors": ledger_error_dicts,
    }
    return payload


def cmd_scan(args: argparse.Namespace) -> int:
    root = _resolve_root(args.root)
    try:
        validator, _schema_path = load_schema(root)
    except SchemaDefinitionError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    index = build_analysis_index(root, validator)
    report_results: List[ReportAnalysis] = []
    for rp in discover_report_paths(root):
        rel = _display_rel(rp, root)
        text = rp.read_text(encoding="utf-8", errors="replace")
        report_results.append(analyze_report_text(text, rel, index))
    payload = _scan_payload(index, report_results)
    if args.json_out:
        write_json(Path(args.json_out), payload)
    summary = payload["summary"]
    errors = summary["errors"] + (summary["report_uncited_warnings"] if args.strict_reports else 0)
    status = "FAIL" if errors > 0 else "PASS"
    if not args.quiet:
        for rec in index.ledgers:
            for issue in rec.issues:
                if issue.severity == "error":
                    print(f"[ERROR] {issue.path}: {issue.code}: {issue.message}")
        for res in report_results:
            for issue in res.errors:
                print(f"[ERROR] {issue.path}:{issue.line}: {issue.code}: {issue.message}")
        for sample in payload["reports"]["warning_samples"][: args.max_warnings]:
            print(
                f"[WARN] {sample['path']}:{sample.get('line')}: {sample['code']} "
                f"({sample.get('rule')}): {sample['message']} | {sample.get('excerpt', '')}"
            )
    print(
        f"EVIDENCE-SCAN: {status} ledgers={summary['ledgers']} "
        f"valid={summary['ledgers_valid']} claims={summary['claims']} "
        f"legacy={summary['legacy_json_artifacts']} "
        f"candidates={summary['migration_candidate_artifacts']} "
        f"reports={summary['task_reports'] + summary['helper_reports']} "
        f"report_errors={summary['report_citation_errors']} "
        f"report_warnings={summary['report_uncited_warnings']}"
    )
    return 1 if errors > 0 else 0


def cmd_report(args: argparse.Namespace) -> int:
    root = _resolve_root(args.root)
    try:
        validator, _schema_path = load_schema(root)
    except SchemaDefinitionError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    index = build_analysis_index(root, validator)
    results: List[ReportAnalysis] = []
    for raw in args.reports:
        fp = Path(raw)
        if not fp.is_absolute():
            if (root / raw).is_file():
                fp = root / raw
            else:
                fp = Path.cwd() / raw
        if not fp.is_file():
            print(f"error: report not found: {raw}", file=sys.stderr)
            return 2
        rel = _display_rel(fp, root)
        text = fp.read_text(encoding="utf-8", errors="replace")
        results.append(analyze_report_text(text, rel, index))

    errors = [i for r in results for i in r.errors]
    warnings = [i for r in results for i in r.warnings]
    for r in results:
        if not args.quiet:
            _print_issues(r.errors, max_warnings=0, quiet=False)
            _print_issues(r.warnings, max_warnings=args.max_warnings, quiet=False)
            if args.max_warnings >= 0 and len(r.warnings) > args.max_warnings:
                print(
                    f"[WARN] {r.path}: ... {len(r.warnings) - args.max_warnings} more "
                    "warning(s) suppressed (use --max-warnings -1 to show all)"
                )
    fail = bool(errors) or (args.strict and bool(warnings))
    status = "FAIL" if fail else "PASS"
    payload = {
        "schema": "dgps4.evidence-report.v1",
        "status": status.lower(),
        "summary": {
            "reports": len(results),
            "citations": sum(r.citations for r in results),
            "cited_lines": sum(r.cited_lines for r in results),
            "errors": len(errors),
            "warnings": len(warnings),
            "strict": bool(args.strict),
        },
        "reports": [r.stats_dict() for r in results],
        "issues": {
            "errors": [i.to_dict() for i in errors],
            "warnings": [i.to_dict() for i in warnings[:200]],
        },
    }
    if args.json_out:
        write_json(Path(args.json_out), payload)
    print(
        f"EVIDENCE-REPORT: {status} reports={len(results)} "
        f"citations={payload['summary']['citations']} errors={len(errors)} warnings={len(warnings)}"
    )
    return 1 if fail else 0


def cmd_hash(args: argparse.Namespace) -> int:
    rc = 0
    for raw in args.files:
        fp = Path(raw)
        if not fp.is_file():
            print(f"error: file not found: {raw}", file=sys.stderr)
            rc = 2
            continue
        print(f"{sha256_file(fp)}  {raw.replace(chr(92), '/')}")
    return rc


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="command")

    def add_common(sp: argparse.ArgumentParser) -> None:
        sp.add_argument("--root", default=None, help="repository root (default: two levels above this tool)")
        sp.add_argument("--json-out", default=None, help="write machine-readable JSON result to this file")

    sp_check = sub.add_parser("check", help="validate evidence ledgers and lint reports")
    add_common(sp_check)
    sp_check.add_argument(
        "--ledger", action="append", default=[], metavar="PATH", help="additional explicit ledger to validate"
    )
    sp_check.add_argument(
        "--reports",
        action="store_true",
        help="lint Markdown reports (enabled by default; kept as an explicit flag)",
    )
    sp_check.add_argument("--no-reports", action="store_true", help="skip Markdown report linting")
    sp_check.add_argument(
        "--strict-reports", action="store_true", help="treat uncited-claim warnings as failures"
    )
    sp_check.add_argument(
        "--max-warnings", type=int, default=20, help="max warning lines to print (-1 = all; default 20)"
    )
    sp_check.add_argument("--quiet", action="store_true", help="print only the summary line")
    sp_check.set_defaults(func=cmd_check)

    sp_scan = sub.add_parser("scan", help="classify all analysis/** JSON and emit a deterministic scan report")
    add_common(sp_scan)
    sp_scan.add_argument(
        "--strict-reports", action="store_true", help="fail when uncited-claim warnings exist"
    )
    sp_scan.add_argument("--max-warnings", type=int, default=10)
    sp_scan.add_argument("--quiet", action="store_true")
    sp_scan.set_defaults(func=cmd_scan)

    sp_report = sub.add_parser("report", help="check citation markers / uncited claims in specific reports")
    add_common(sp_report)
    sp_report.add_argument("reports", nargs="+", help="Markdown report path(s)")
    sp_report.add_argument(
        "--strict", action="store_true", help="treat uncited-claim warnings as failures"
    )
    sp_report.add_argument(
        "--max-warnings", type=int, default=50, help="max warning lines to print (-1 = all; default 50)"
    )
    sp_report.add_argument("--quiet", action="store_true")
    sp_report.set_defaults(func=cmd_report)

    sp_hash = sub.add_parser("hash", help="print SHA-256 digests for files (helper for ledger authors)")
    sp_hash.add_argument("files", nargs="+")
    sp_hash.set_defaults(func=cmd_hash)

    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    if not raw_argv:
        raw_argv = ["check"]
    elif raw_argv[0] not in {"check", "scan", "report", "hash", "-h", "--help"}:
        raw_argv = ["check"] + raw_argv
    parser = build_parser()
    args = parser.parse_args(raw_argv)
    try:
        return int(args.func(args))
    except SchemaDefinitionError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
