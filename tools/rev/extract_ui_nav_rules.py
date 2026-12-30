#!/usr/bin/env python3
"""Extract serialized UMG WidgetNavigation rules for the UI dossier (task p44).

The cooked UI probe (``tools/ue5/ui_probe``) exposes every export of every UI
package, including ``WidgetNavigation`` exports with their cooked
``FWidgetNavigationData`` properties.  x07's runtime bundle recorded the 14
``WidgetNavigation`` widgets but deliberately left ``rules_extracted=false``.
This tool resolves the full owner chain (WidgetNavigation -> owning widget ->
WidgetTree -> WidgetBlueprintGeneratedClass) and emits the concrete rules in
``analysis/rev/ui_nav_rules.json``.

It also merges runtime ``SetNavigationRuleExplicit`` overrides found in cooked
Blueprint bytecode (``analysis/rev/ui_blueprint_behavior.json``, produced by
``tools/rev/summarize_ui_blueprints.py``) so serialized and runtime navigation
evidence live in one deterministic manifest.

Usage (from the repo root)::

    python tools/rev/extract_ui_nav_rules.py \
        --ui-probe C:/dgps4-cache/work/ui_probe_raw.json \
        --blueprint analysis/rev/ui_blueprint_behavior.json \
        --out analysis/rev/ui_nav_rules.json

Only derived metadata is written; no original game bytes are copied.
Deterministic: sorted keys, indent=2, ensure_ascii=false, LF, trailing newline,
no timestamps or absolute host paths.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

SCHEMA = "dgps4.rev.ui_nav_rules/1"
TOOL = "tools/rev/extract_ui_nav_rules.py"
TOOL_VERSION = "1.0.0"
REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_UI_PROBE = r"C:\dgps4-cache\work\ui_probe_raw.json"
DEFAULT_BLUEPRINT = str(REPO_ROOT / "analysis/rev/ui_blueprint_behavior.json")
DEFAULT_OUT = str(REPO_ROOT / "analysis/rev/ui_nav_rules.json")

DIRECTIONS = ("Left", "Right", "Up", "Down")
EU_NAVIGATION_ENUM = {"Left": 0, "Right": 1, "Up": 2, "Down": 3}
REVERSE_DIRECTION = {v: k for k, v in EU_NAVIGATION_ENUM.items()}
RULE_PREFIX = "EUINavigationRule::"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def canonical_json(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def parse_rule_properties(properties) -> tuple[dict, list[dict]]:
    """Return (directions_configured, raw_properties) for a WidgetNavigation."""
    configured: dict[str, dict] = {}
    raw_out: list[dict] = []
    for prop in properties or []:
        name = prop.get("name")
        value = prop.get("value")
        raw_out.append({"name": name, "type": prop.get("type"), "value": value})
        if not isinstance(value, dict):
            continue
        rule = value.get("Rule")
        if not isinstance(rule, str):
            continue
        rule_name = rule[len(RULE_PREFIX):] if rule.startswith(RULE_PREFIX) else rule
        entry = {"rule": rule_name}
        target = value.get("WidgetToFocus")
        if target is not None:
            entry["target_widget"] = target
        else:
            entry["target_widget"] = None
        if name in DIRECTIONS:
            configured[name] = entry
    raw_out.sort(key=lambda r: (str(r["name"]), json.dumps(r["value"], ensure_ascii=False, sort_keys=True)))
    return {d: configured[d] for d in DIRECTIONS if d in configured}, raw_out


def owner_chain(exports: dict, outer_index):
    """Walk outer_index links; return list of {index,name,type,class}."""
    chain = []
    seen = set()
    idx = outer_index
    while idx is not None and idx not in seen and len(chain) < 16:
        seen.add(idx)
        e = exports.get(idx)
        if e is None:
            break
        chain.append(
            {
                "export_index": idx,
                "name": e.get("name"),
                "export_type": e.get("export_type"),
                "class": e.get("class"),
            }
        )
        idx = e.get("outer_index")
    return chain


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--ui-probe", default=DEFAULT_UI_PROBE)
    ap.add_argument("--blueprint", default=DEFAULT_BLUEPRINT)
    ap.add_argument("--out", default=DEFAULT_OUT)
    args = ap.parse_args()

    probe_path = Path(args.ui_probe)
    probe_raw = probe_path.read_bytes()
    probe = json.loads(probe_raw.decode("utf-8"))
    bp_path = Path(args.blueprint)
    bp = None
    bp_raw = b""
    if bp_path.exists():
        bp_raw = bp_path.read_bytes()
        bp = json.loads(bp_raw.decode("utf-8"))

    rules: list[dict] = []
    runtime_overrides: list[dict] = []
    packages_scanned = 0
    navigation_export_count = 0
    packages_with_navigation: set[str] = set()
    diagnostics: list[dict] = []

    for pkg in sorted(probe.get("ui_packages", []), key=lambda p: p.get("file", "")):
        packages_scanned += 1
        exports_list = pkg.get("exports") or []
        exports = {e.get("export_index"): e for e in exports_list}
        base = pkg.get("file", "").split("/")[-1].removesuffix(".uasset")
        for e in sorted(exports_list, key=lambda x: x.get("export_index", -1)):
            if e.get("export_type") != "WidgetNavigation":
                continue
            navigation_export_count += 1
            packages_with_navigation.add(base)
            chain = owner_chain(exports, e.get("outer_index"))
            owner = chain[0] if chain else None
            widget_tree = next((c for c in chain if c["export_type"] == "WidgetTree"), None)
            blueprint_class = next(
                (c for c in chain if c["export_type"] == "WidgetBlueprintGeneratedClass"),
                None,
            )
            outer_path = ""
            if chain:
                outer_path = ".".join(c["name"] or "?" for c in reversed(chain))
            configured, raw_props = parse_rule_properties(e.get("properties"))
            if owner is None or blueprint_class is None:
                diagnostics.append(
                    {
                        "package": base,
                        "navigation_export_index": e.get("export_index"),
                        "issue": "incomplete_outer_chain",
                        "chain": chain,
                    }
                )
            rules.append(
                {
                    "package": base,
                    "asset_path": pkg.get("asset_path"),
                    "blueprint_class": blueprint_class["name"] if blueprint_class else None,
                    "blueprint_export_index": blueprint_class["export_index"] if blueprint_class else None,
                    "widget_tree_export_index": widget_tree["export_index"] if widget_tree else None,
                    "owner_export_index": owner["export_index"] if owner else None,
                    "owner_widget": owner["name"] if owner else None,
                    "owner_class": owner["class"] if owner else None,
                    "navigation_export_index": e.get("export_index"),
                    "navigation_export_name": e.get("name"),
                    "outer_path": outer_path,
                    "outer_chain": chain,
                    "directions_configured": configured,
                    "directions_unset": [d for d in DIRECTIONS if d not in configured],
                    "raw_properties": raw_props,
                    "rules_extracted": True,
                }
            )

    rules.sort(key=lambda r: (r["package"], r["owner_widget"] or "", r["navigation_export_index"]))

    # Runtime SetNavigationRuleExplicit calls from Blueprint bytecode.
    if bp:
        for r in bp.get("runtime_navigation_overrides", []):
            enum_val = r.get("direction_enum_value")
            direction = REVERSE_DIRECTION.get(enum_val)
            target_expr = r.get("target_expr") or ""
            target_widget = r.get("target_widget")
            if not target_widget and target_expr.startswith("var:"):
                target_widget = target_expr[4:]
            runtime_overrides.append(
                {
                    "package": r.get("package"),
                    "function": r.get("function"),
                    "bytecode_offset": r.get("line_offset"),
                    "owner_expr": r.get("owner_expr"),
                    "direction": direction,
                    "direction_enum_value": enum_val,
                    "target_expr": target_expr,
                    "target_widget": target_widget,
                    "is_local_array_item": target_expr.startswith("local:"),
                    "raw_line": r.get("raw_line"),
                    "evidence": "cooked Blueprint bytecode (CUE4Parse Kismet dump)",
                }
            )
    runtime_overrides.sort(
        key=lambda r: (r["package"] or "", r["function"] or "", r["bytecode_offset"] if r["bytecode_offset"] is not None else -1)
    )

    rule_counts: Counter = Counter()
    explicit_pairs: list[dict] = []
    unset_total = 0
    for r in rules:
        for d, info in r["directions_configured"].items():
            rule_counts[info["rule"]] += 1
            if info["rule"] == "Explicit" and info.get("target_widget"):
                explicit_pairs.append(
                    {
                        "package": r["package"],
                        "owner_widget": r["owner_widget"],
                        "direction": d,
                        "target_widget": info["target_widget"],
                        "source": "serialized WidgetNavigation",
                    }
                )
        unset_total += len(r["directions_unset"])

    for r in runtime_overrides:
        if r["direction"] is None:
            continue
        explicit_pairs.append(
            {
                "package": r["package"],
                "owner_widget": r["owner_expr"],
                "direction": r["direction"],
                "target_widget": r["target_widget"],
                "target_expr": r["target_expr"],
                "source": "runtime SetNavigationRuleExplicit",
                "function": r["function"],
                "bytecode_offset": r["bytecode_offset"],
            }
        )
    explicit_pairs.sort(
        key=lambda x: (x["package"], x["owner_widget"] or "", EU_NAVIGATION_ENUM.get(x["direction"], 99))
    )

    package_summary = []
    for base in sorted(packages_with_navigation):
        rs = [r for r in rules if r["package"] == base]
        package_summary.append(
            {
                "package": base,
                "navigation_widget_count": len(rs),
                "owners": [r["owner_widget"] for r in rs],
                "directions_configured": sum(len(r["directions_configured"]) for r in rs),
            }
        )

    out = {
        "schema": SCHEMA,
        "tool": TOOL,
        "tool_version": TOOL_VERSION,
        "inputs": {
            "ui_probe": {
                "path": "$DGPS4_CACHE/work/ui_probe_raw.json",
                "size": len(probe_raw),
                "sha256": hashlib.sha256(probe_raw).hexdigest(),
                "schema": probe.get("schema"),
                "cue4parse_version": probe.get("cue4parse_version"),
            },
            "blueprint_behavior": {
                "path": "analysis/rev/ui_blueprint_behavior.json",
                "present": bp is not None,
                "size": len(bp_raw) if bp_raw else None,
                "sha256": hashlib.sha256(bp_raw).hexdigest() if bp_raw else None,
                "schema": bp.get("schema") if bp else None,
            },
        },
        "summary": {
            "ui_packages_scanned": packages_scanned,
            "packages_with_navigation": len(packages_with_navigation),
            "navigation_export_count": navigation_export_count,
            "navigation_owner_count": len(rules),
            "owners_with_rules": sum(1 for r in rules if r["directions_configured"]),
            "owners_without_properties": sum(1 for r in rules if not r["directions_configured"]),
            "directions_configured": sum(rule_counts.values()),
            "directions_unset": unset_total,
            "rules_by_kind": dict(sorted(rule_counts.items())),
            "explicit_edges_total": len(explicit_pairs),
            "explicit_edges_serialized": sum(1 for p in explicit_pairs if p["source"] == "serialized WidgetNavigation"),
            "explicit_edges_runtime": sum(1 for p in explicit_pairs if p["source"] == "runtime SetNavigationRuleExplicit"),
            "runtime_override_calls": len(runtime_overrides),
            "diagnostics": len(diagnostics),
        },
        "conventions": {
            "json_encoding": "UTF-8, ensure_ascii=false, indent=2, sorted keys, LF newlines, single trailing newline; no timestamps or absolute host paths",
            "directions": list(DIRECTIONS),
            "eu_navigation_enum_values": EU_NAVIGATION_ENUM,
            "directions_configured": "Only directions carrying an explicit cooked FWidgetNavigationData property are listed (Rule + WidgetToFocus target for Explicit/Custom; Wrap/Stop/Escape have null target).",
            "directions_unset": "Directions without a serialized property. Runtime UINav defaults decide these; not invented here.",
            "runtime_overrides": "SetNavigationRuleExplicit calls executed by Blueprint bytecode at runtime; local: targets are array elements resolved at runtime and therefore have target_widget=null plus the raw target_expr.",
            "confidence": "Serialized rules are read directly from cooked WidgetNavigation export properties via CUE4Parse; runtime overrides are read from cooked UFunction bytecode via CUE4Parse.",
        },
        "package_summary": package_summary,
        "rules": rules,
        "runtime_overrides": runtime_overrides,
        "explicit_edges": explicit_pairs,
        "diagnostics": diagnostics,
        "reproduction": [
            "python tools/rev/summarize_ui_blueprints.py --kismet C:/dgps4-cache/work/ui_kismet_allpackages.json",
            "python tools/rev/extract_ui_nav_rules.py --ui-probe C:/dgps4-cache/work/ui_probe_raw.json --blueprint analysis/rev/ui_blueprint_behavior.json --out analysis/rev/ui_nav_rules.json",
        ],
    }

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(canonical_json(out).encode("utf-8"))
    print(
        f"[ui-nav-rules] packages_with_nav={len(packages_with_navigation)} owners={len(rules)} "
        f"configured={sum(rule_counts.values())} rules={dict(sorted(rule_counts.items()))} "
        f"runtime_overrides={len(runtime_overrides)} -> {out_path} "
        f"({out_path.stat().st_size} bytes, sha256={sha256_file(out_path)})"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
