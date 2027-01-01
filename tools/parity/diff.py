#!/usr/bin/env python3
"""Deterministic trace diff with documented tolerance rules (p14).

Two traces are compared as ordered JSONL record streams:

* Header: only ``schema``, ``scenario``, ``screens`` and ``tick_rate`` are
  compared.  Provenance metadata (``source``, ``provenance``, ``evidence``,
  ``session``, ``description``, ``capture_*``, ``original_exe_sha256``) is
  intentionally ignored so an ``original`` golden can be compared with a
  ``port`` trace.
* Body: records are aligned by ``(type, tick)`` using a deterministic sequence
  matcher.  Missing/extra records are reported instead of cascading field
  mismatches.  Header/summary are mandatory and can never be ignored.
* Fields: the key set of every compared record/object must match exactly unless
  the path is listed in ``ignore_fields`` (dotted path relative to the record,
  e.g. ``screenshot.path`` or ``data.note``; ignoring a parent ignores the
  whole subtree).  ``type`` and ``tick`` cannot be ignored.
* Values:
  - strings, booleans, null and enums compare exactly;
  - JSON integers (int vs int, never booleans) compare exactly under every
    profile.  Integer schema fields (ticks, rng draws/values, dimensions,
    sizes, durations, stack depths) therefore never tolerate drift;
  - JSON floats (or an int compared with a float, never booleans) compare
    numerically with the policy rule
    ``abs(a - b) <= float_abs + float_rel * max(abs(a), abs(b))``.
    The ``exact`` profile uses ``float_abs = float_rel = 0`` (numeric equality,
    so ``-0.0 == 0.0``); ``numeric`` uses 1e-6/1e-6; ``runtime`` uses
    1e-4/1e-4 and ignores the host-specific ``screenshot.path`` field.
* Lists compare element-by-element in order (``screens`` is ordered).

Every mismatch records a machine-readable ``kind``, record index, tick, dotted
path, golden/actual values and the rule that failed.  The report itself is a
deterministic JSON document (``dg-parity-diff-v1``).
"""
from __future__ import annotations

import difflib
import math
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

from tools.parity import schema

DIFF_SCHEMA = schema.DIFF_SCHEMA

#: Dotted paths must look like field accessors; ``type``/``tick`` are reserved.
_IGNORABLE_PATH_RE = __import__("re").compile(
    r"^[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z0-9_.-]+)*$"
)


@dataclass(frozen=True)
class TolerancePolicy:
    profile: str = "exact"
    float_abs: float = 0.0
    float_rel: float = 0.0
    ignore_fields: Tuple[str, ...] = ()
    ignore_record_types: Tuple[str, ...] = ()

    def as_dict(self) -> Dict[str, Any]:
        return {
            "profile": self.profile,
            "float_abs": self.float_abs,
            "float_rel": self.float_rel,
            "ignore_fields": list(self.ignore_fields),
            "ignore_record_types": list(self.ignore_record_types),
        }


PROFILES: Dict[str, TolerancePolicy] = {
    "exact": TolerancePolicy("exact", 0.0, 0.0, (), ()),
    "numeric": TolerancePolicy("numeric", 1e-6, 1e-6, (), ()),
    "runtime": TolerancePolicy("runtime", 1e-4, 1e-4, ("screenshot.path",), ()),
}

_IGNORABLE_RECORD_TYPES = frozenset(
    t for t in schema.RECORD_TYPES if t not in ("header", "summary")
)


class PolicyError(ValueError):
    """Raised for invalid tolerance profile/specification."""


def _validate_nonneg_float(name: str, value: Any) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise PolicyError(f"{name} must be a finite non-negative number")
    result = float(value)
    if not math.isfinite(result) or result < 0.0:
        raise PolicyError(f"{name} must be a finite non-negative number")
    return result


def make_policy(
    profile: str = "exact",
    *,
    float_abs: Optional[float] = None,
    float_rel: Optional[float] = None,
    ignore_fields: Sequence[str] = (),
    ignore_record_types: Sequence[str] = (),
) -> TolerancePolicy:
    """Build a validated policy from a named profile plus optional overrides."""
    if profile not in PROFILES:
        raise PolicyError(
            f"unknown tolerance profile {profile!r}; expected one of {sorted(PROFILES)}"
        )
    base = PROFILES[profile]
    abs_value = base.float_abs if float_abs is None else _validate_nonneg_float(
        "float_abs", float_abs
    )
    rel_value = base.float_rel if float_rel is None else _validate_nonneg_float(
        "float_rel", float_rel
    )
    fields = tuple(ignore_fields) if ignore_fields else base.ignore_fields
    for path in fields:
        if not isinstance(path, str) or not _IGNORABLE_PATH_RE.match(path):
            raise PolicyError(f"invalid ignore_fields path {path!r}")
        if path in ("type", "tick") or path.startswith(("type.", "tick.")):
            raise PolicyError(f"structural field {path!r} cannot be ignored")
    record_types = (
        tuple(ignore_record_types)
        if ignore_record_types
        else base.ignore_record_types
    )
    for rec_type in record_types:
        if rec_type not in _IGNORABLE_RECORD_TYPES:
            raise PolicyError(
                f"record type {rec_type!r} cannot be ignored; ignorable types: "
                f"{sorted(_IGNORABLE_RECORD_TYPES)}"
            )
    return TolerancePolicy(
        profile=profile,
        float_abs=abs_value,
        float_rel=rel_value,
        ignore_fields=tuple(dict.fromkeys(fields)),
        ignore_record_types=tuple(dict.fromkeys(record_types)),
    )


def policy_from_spec(spec: Any) -> TolerancePolicy:
    """Resolve a manifest/CLI tolerance spec (string profile or JSON object)."""
    if spec is None:
        return make_policy("exact")
    if isinstance(spec, str):
        return make_policy(spec)
    if not isinstance(spec, dict):
        raise PolicyError("tolerance spec must be a profile name or JSON object")
    allowed = {
        "profile",
        "float_abs",
        "float_rel",
        "ignore_fields",
        "ignore_record_types",
    }
    unknown = sorted(set(spec) - allowed)
    if unknown:
        raise PolicyError(f"unknown tolerance keys: {unknown}")
    profile = spec.get("profile", "exact")
    if not isinstance(profile, str):
        raise PolicyError("tolerance.profile must be a string")
    ignore_fields = spec.get("ignore_fields", [])
    if not isinstance(ignore_fields, list) or not all(
        isinstance(p, str) for p in ignore_fields
    ):
        raise PolicyError("tolerance.ignore_fields must be a list of strings")
    ignore_types = spec.get("ignore_record_types", [])
    if not isinstance(ignore_types, list) or not all(
        isinstance(p, str) for p in ignore_types
    ):
        raise PolicyError("tolerance.ignore_record_types must be a list of strings")
    return make_policy(
        profile,
        float_abs=spec.get("float_abs"),
        float_rel=spec.get("float_rel"),
        ignore_fields=ignore_fields,
        ignore_record_types=ignore_types,
    )


def _is_ignored(path: str, ignore_fields: Sequence[str]) -> bool:
    for ignored in ignore_fields:
        if path == ignored or path.startswith(ignored + "."):
            return True
    return False


def _mismatch(
    kind: str,
    index: Optional[int],
    tick: Optional[int],
    path: str,
    golden: Any,
    actual: Any,
    rule: str,
    **extra: Any,
) -> Dict[str, Any]:
    item: Dict[str, Any] = {
        "kind": kind,
        "record_index": index,
        "tick": tick,
        "path": path,
        "golden": golden,
        "actual": actual,
        "rule": rule,
    }
    item.update(extra)
    return item


class _Comparator:
    def __init__(self, policy: TolerancePolicy) -> None:
        self.policy = policy
        self.mismatches: List[Dict[str, Any]] = []
        self.max_float_delta: Optional[float] = None
        self.float_comparisons = 0
        self.numeric_fields = 0
        self.compared_records = 0

    def add(self, item: Dict[str, Any]) -> None:
        self.mismatches.append(item)

    def _numeric_rule_text(self) -> str:
        return (
            f"abs(golden-actual) <= float_abs({self.policy.float_abs!r}) + "
            f"float_rel({self.policy.float_rel!r}) * max(|golden|,|actual|)"
        )

    def compare_value(
        self,
        golden: Any,
        actual: Any,
        path: str,
        index: Optional[int],
        tick: Optional[int],
    ) -> None:
        if _is_ignored(path, self.policy.ignore_fields):
            return
        # Booleans are never numbers.
        if isinstance(golden, bool) or isinstance(actual, bool):
            if type(golden) is not type(actual):
                self.add(
                    _mismatch(
                        "type_mismatch",
                        index,
                        tick,
                        path,
                        golden,
                        actual,
                        "boolean must match boolean",
                    )
                )
            elif golden != actual:
                self.add(
                    _mismatch(
                        "value_mismatch", index, tick, path, golden, actual, "exact boolean equality"
                    )
                )
            return
        if isinstance(golden, (int, float)) and isinstance(actual, (int, float)):
            self._compare_number(golden, actual, path, index, tick)
            return
        if isinstance(golden, bool) or isinstance(actual, bool):
            self.add(
                _mismatch(
                    "type_mismatch",
                    index,
                    tick,
                    path,
                    golden,
                    actual,
                    "value types must match",
                )
            )
            return
        if golden is None or actual is None:
            if golden != actual:
                self.add(
                    _mismatch(
                        "value_mismatch", index, tick, path, golden, actual, "null equality"
                    )
                )
            return
        if isinstance(golden, str) and isinstance(actual, str):
            if golden != actual:
                self.add(
                    _mismatch(
                        "value_mismatch", index, tick, path, golden, actual, "exact string equality"
                    )
                )
            return
        if isinstance(golden, dict) and isinstance(actual, dict):
            self._compare_dict(golden, actual, path, index, tick)
            return
        if isinstance(golden, list) and isinstance(actual, list):
            if len(golden) != len(actual):
                self.add(
                    _mismatch(
                        "list_length_mismatch",
                        index,
                        tick,
                        path,
                        len(golden),
                        len(actual),
                        "lists must have equal length",
                    )
                )
                return
            for pos, (g_item, a_item) in enumerate(zip(golden, actual)):
                self.compare_value(g_item, a_item, f"{path}[{pos}]", index, tick)
            return
        # Different JSON kinds (e.g. string vs object/number).
        self.add(
            _mismatch(
                "type_mismatch",
                index,
                tick,
                path,
                golden,
                actual,
                "value types must match",
            )
        )

    def _compare_number(
        self,
        golden: Any,
        actual: Any,
        path: str,
        index: Optional[int],
        tick: Optional[int],
    ) -> None:
        self.numeric_fields += 1
        if isinstance(golden, int) and isinstance(actual, int):
            # Integer X == integer Y is exact under every tolerance profile.
            if golden != actual:
                self.add(
                    _mismatch(
                        "value_mismatch",
                        index,
                        tick,
                        path,
                        golden,
                        actual,
                        "integer equality (exact)",
                        abs_delta=abs(golden - actual),
                    )
                )
            return
        abs_delta = abs(float(golden) - float(actual))
        if isinstance(golden, float) or isinstance(actual, float):
            self.float_comparisons += 1
            if self.max_float_delta is None or abs_delta > self.max_float_delta:
                self.max_float_delta = abs_delta
        scale = max(abs(float(golden)), abs(float(actual)))
        allowed = self.policy.float_abs + self.policy.float_rel * scale
        if abs_delta <= allowed:
            return
        kind = (
            "numeric_mismatch"
            if (self.policy.float_abs > 0.0 or self.policy.float_rel > 0.0)
            else "value_mismatch"
        )
        self.add(
            _mismatch(
                kind,
                index,
                tick,
                path,
                golden,
                actual,
                self._numeric_rule_text(),
                abs_delta=abs_delta,
                allowed_delta=allowed,
            )
        )

    def _compare_dict(
        self,
        golden: Dict[str, Any],
        actual: Dict[str, Any],
        path: str,
        index: Optional[int],
        tick: Optional[int],
    ) -> None:
        for key in golden:
            child = f"{path}.{key}" if path else key
            if _is_ignored(child, self.policy.ignore_fields):
                continue
            if key not in actual:
                self.add(
                    _mismatch(
                        "field_missing",
                        index,
                        tick,
                        child,
                        golden[key],
                        None,
                        "golden field must exist in actual record",
                    )
                )
                continue
            self.compare_value(golden[key], actual[key], child, index, tick)
        for key in actual:
            child = f"{path}.{key}" if path else key
            if _is_ignored(child, self.policy.ignore_fields):
                continue
            if key not in golden:
                self.add(
                    _mismatch(
                        "field_extra",
                        index,
                        tick,
                        child,
                        None,
                        actual[key],
                        "actual record must not contain fields absent from golden",
                    )
                )

    def compare_record(
        self,
        golden: Dict[str, Any],
        actual: Dict[str, Any],
        index: Optional[int],
        golden_index: Optional[int] = None,
        actual_index: Optional[int] = None,
    ) -> None:
        self.compared_records += 1
        tick = golden.get("tick")
        if golden.get("tick") != actual.get("tick"):
            self.add(
                _mismatch(
                    "tick_mismatch",
                    index,
                    tick if isinstance(tick, int) else None,
                    "tick",
                    golden.get("tick"),
                    actual.get("tick"),
                    "logical tick must match exactly",
                    golden_index=golden_index,
                    actual_index=actual_index,
                )
            )
            tick = golden.get("tick") if isinstance(golden.get("tick"), int) else None
        if golden.get("type") != actual.get("type"):
            self.add(
                _mismatch(
                    "record_type_mismatch",
                    index,
                    tick,
                    "type",
                    golden.get("type"),
                    actual.get("type"),
                    "record type must match",
                    golden_index=golden_index,
                    actual_index=actual_index,
                )
            )
            return
        g_fields = {k: v for k, v in golden.items() if k not in ("type", "tick")}
        a_fields = {k: v for k, v in actual.items() if k not in ("type", "tick")}
        # Field paths are prefixed with the record type, e.g. ``screenshot.path``
        # or ``event.data.note``, which is also what ``ignore_fields`` matches.
        self._compare_dict(
            g_fields,
            a_fields,
            str(golden.get("type", "")),
            index,
            tick if isinstance(tick, int) else None,
        )


def _normalize_trace_arg(
    value: Any, default_key: str
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Accept a record list or a dict bundle used by tests/CLI."""
    if isinstance(value, dict) and "records" in value:
        records = value["records"]
        info = {k: v for k, v in value.items() if k != "records"}
        info.setdefault(default_key, None)
        return records, info
    return value, {default_key: None}


def diff_traces(
    golden: Any,
    actual: Any,
    policy: Optional[TolerancePolicy] = None,
    *,
    golden_info: Optional[Dict[str, Any]] = None,
    actual_info: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Compare two traces and return a deterministic ``dg-parity-diff-v1`` report.

    ``golden``/``actual`` may be record lists or dicts ``{"records": [...]}``
    with optional metadata keys.  Invalid traces raise ``ValueError``.
    """
    if policy is None:
        policy = PROFILES["exact"]
    if not isinstance(policy, TolerancePolicy):
        raise TypeError("policy must be a TolerancePolicy")
    g_records, g_meta = _normalize_trace_arg(golden, "golden")
    a_records, a_meta = _normalize_trace_arg(actual, "actual")
    g_errors = schema.validate_trace(g_records)
    if g_errors:
        raise ValueError(f"golden trace is invalid: {g_errors[0]}")
    a_errors = schema.validate_trace(a_records)
    if a_errors:
        raise ValueError(f"actual trace is invalid: {a_errors[0]}")

    comparator = _Comparator(policy)
    ignored_types = set(policy.ignore_record_types)
    g_header = g_records[0]
    a_header = a_records[0]

    # 1. Header comparison (only the normative fields).
    for field_name in schema.HEADER_COMPARED_FIELDS:
        g_value = g_header.get(field_name)
        a_value = a_header.get(field_name)
        if g_value != a_value:
            comparator.add(
                _mismatch(
                    "header_mismatch",
                    0,
                    0,
                    f"header.{field_name}",
                    g_value,
                    a_value,
                    "header normative fields must match exactly",
                    golden_index=0,
                    actual_index=0,
                )
            )

    # 2. Filter ignorable record types and align by (type, tick).
    g_body = [
        (idx, rec)
        for idx, rec in enumerate(g_records[1:], 1)
        if rec.get("type") not in ignored_types
    ]
    a_body = [
        (idx, rec)
        for idx, rec in enumerate(a_records[1:], 1)
        if rec.get("type") not in ignored_types
    ]
    ignored_golden = len(g_records) - 1 - len(g_body)
    ignored_actual = len(a_records) - 1 - len(a_body)
    g_sigs = [(rec.get("type"), rec.get("tick")) for _, rec in g_body]
    a_sigs = [(rec.get("type"), rec.get("tick")) for _, rec in a_body]
    matcher = difflib.SequenceMatcher(a=g_sigs, b=a_sigs, autojunk=False)
    missing_count = 0
    extra_count = 0
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            for offset in range(i2 - i1):
                g_idx, g_rec = g_body[i1 + offset]
                a_idx, a_rec = a_body[j1 + offset]
                comparator.compare_record(g_rec, a_rec, g_idx, g_idx, a_idx)
        elif tag == "delete":
            for g_idx, g_rec in g_body[i1:i2]:
                missing_count += 1
                comparator.add(
                    _mismatch(
                        "missing_record",
                        g_idx,
                        g_rec.get("tick"),
                        g_rec.get("type", ""),
                        g_rec,
                        None,
                        "golden record must exist at the same position in actual trace",
                        golden_index=g_idx,
                        actual_index=None,
                    )
                )
        elif tag == "insert":
            for a_idx, a_rec in a_body[j1:j2]:
                extra_count += 1
                comparator.add(
                    _mismatch(
                        "extra_record",
                        a_idx,
                        a_rec.get("tick"),
                        a_rec.get("type", ""),
                        None,
                        a_rec,
                        "actual trace must not contain records absent from golden",
                        golden_index=None,
                        actual_index=a_idx,
                    )
                )
        else:  # replace
            g_block = g_body[i1:i2]
            a_block = a_body[j1:j2]
            if len(g_block) == len(a_block):
                for (g_idx, g_rec), (a_idx, a_rec) in zip(g_block, a_block):
                    if g_rec.get("type") == a_rec.get("type"):
                        comparator.compare_record(g_rec, a_rec, g_idx, g_idx, a_idx)
                    else:
                        missing_count += 1
                        extra_count += 1
                        comparator.add(
                            _mismatch(
                                "missing_record",
                                g_idx,
                                g_rec.get("tick"),
                                g_rec.get("type", ""),
                                g_rec,
                                None,
                                "golden record must exist at the same position in actual trace",
                                golden_index=g_idx,
                                actual_index=None,
                            )
                        )
                        comparator.add(
                            _mismatch(
                                "extra_record",
                                a_idx,
                                a_rec.get("tick"),
                                a_rec.get("type", ""),
                                None,
                                a_rec,
                                "actual trace must not contain records absent from golden",
                                golden_index=None,
                                actual_index=a_idx,
                            )
                        )
            else:
                for g_idx, g_rec in g_block:
                    missing_count += 1
                    comparator.add(
                        _mismatch(
                            "missing_record",
                            g_idx,
                            g_rec.get("tick"),
                            g_rec.get("type", ""),
                            g_rec,
                            None,
                            "golden record must exist at the same position in actual trace",
                            golden_index=g_idx,
                            actual_index=None,
                        )
                    )
                for a_idx, a_rec in a_block:
                    extra_count += 1
                    comparator.add(
                        _mismatch(
                            "extra_record",
                            a_idx,
                            a_rec.get("tick"),
                            a_rec.get("type", ""),
                            None,
                            a_rec,
                            "actual trace must not contain records absent from golden",
                            golden_index=None,
                            actual_index=a_idx,
                        )
                    )

    # Assemble deterministic report metadata.
    def _info(
        records: List[Dict[str, Any]],
        meta: Dict[str, Any],
        override: Optional[Dict[str, Any]],
        key: str,
    ) -> Dict[str, Any]:
        merged = dict(meta)
        if override:
            merged.update(override)
        header = records[0]
        return {
            "path": merged.get("path"),
            "sha256": merged.get("sha256"),
            "source": merged.get("source", header.get("source")),
            "scenario": merged.get("scenario", header.get("scenario")),
            "provenance": merged.get("provenance", header.get("provenance")),
        }

    report = {
        "schema": DIFF_SCHEMA,
        "pass": not comparator.mismatches,
        "golden": _info(g_records, g_meta, golden_info, "golden"),
        "actual": _info(a_records, a_meta, actual_info, "actual"),
        "policy": policy.as_dict(),
        "counts": {
            "golden_records": len(g_records),
            "actual_records": len(a_records),
            "compared_record_pairs": comparator.compared_records,
            "ignored_records_golden": ignored_golden,
            "ignored_records_actual": ignored_actual,
            "missing_records": missing_count,
            "extra_records": extra_count,
            "numeric_fields_compared": comparator.numeric_fields,
            "float_fields_compared": comparator.float_comparisons,
            "mismatches": len(comparator.mismatches),
        },
        "max_float_delta": comparator.max_float_delta,
        "mismatches": comparator.mismatches,
    }
    return report


def format_report_text(report: Dict[str, Any], max_mismatches: int = 25) -> str:
    """Stable human-readable summary of a diff report."""
    status = "PASS" if report.get("pass") else "FAIL"
    golden = report.get("golden", {})
    actual = report.get("actual", {})
    policy = report.get("policy", {})
    counts = report.get("counts", {})
    lines = [
        f"PARITY DIFF {status}",
        f"  golden: {golden.get('path')} source={golden.get('source')} "
        f"scenario={golden.get('scenario')} sha256={golden.get('sha256')}",
        f"  actual: {actual.get('path')} source={actual.get('source')} "
        f"scenario={actual.get('scenario')} sha256={actual.get('sha256')}",
        f"  policy: profile={policy.get('profile')} float_abs={policy.get('float_abs')} "
        f"float_rel={policy.get('float_rel')} ignore_fields={policy.get('ignore_fields')} "
        f"ignore_record_types={policy.get('ignore_record_types')}",
        f"  counts: golden={counts.get('golden_records')} actual={counts.get('actual_records')} "
        f"paired={counts.get('compared_record_pairs')} "
        f"missing={counts.get('missing_records')} extra={counts.get('extra_records')} "
        f"mismatches={counts.get('mismatches')}",
    ]
    mismatches = report.get("mismatches", [])
    if mismatches:
        lines.append(f"  first {min(len(mismatches), max_mismatches)} mismatch(es):")
        for item in mismatches[:max_mismatches]:
            idx = item.get("record_index")
            tick = item.get("tick")
            lines.append(
                f"    - record={idx} tick={tick} path={item.get('path')} "
                f"kind={item.get('kind')} golden={item.get('golden')!r} "
                f"actual={item.get('actual')!r}"
            )
            if item.get("kind") in ("numeric_mismatch", "value_mismatch") and "abs_delta" in item:
                lines.append(
                    f"      abs_delta={item.get('abs_delta')} allowed={item.get('allowed_delta')} "
                    f"rule={item.get('rule')}"
                )
        if len(mismatches) > max_mismatches:
            lines.append(f"    ... {len(mismatches) - max_mismatches} more mismatch(es)")
    return "\n".join(lines)
