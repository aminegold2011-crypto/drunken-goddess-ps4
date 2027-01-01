#!/usr/bin/env python3
"""Dependency-free validator for the p10 recovered UI deliverables.

Validates the three generated artifacts against their committed JSON Schemas
(draft 2020-12 subset: $ref, type, const, enum, oneOf, anyOf, allOf, required,
properties, additionalProperties, items, minItems, maxItems, uniqueItems,
minProperties, maxProperties, minimum, maximum, minLength, pattern) and checks
cross-artifact invariants against the recovered inputs.

Usage:
  python tools/ui/validate_recovered_ui_flow.py
  python tools/ui/validate_recovered_ui_flow.py --quiet
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from ui_recovery_common import (  # noqa: E402
    OUT_FLOW,
    OUT_GOLDEN,
    OUT_MAP,
    REPO,
    UiData,
    canon_package,
    load_json,
)

SCHEMA_FLOW = "schemas/ui/recovered_ui_flow.schema.json"
SCHEMA_MAP = "schemas/ui/widget_assets_map.schema.json"
SCHEMA_GOLDEN = "schemas/ui/screen_tree_golden.schema.json"


# --------------------------------------------------------------------------
# Minimal JSON Schema (2020-12 subset) validator
# --------------------------------------------------------------------------
def _is_type(value, t: str) -> bool:
    if t == "null":
        return value is None
    if t == "boolean":
        return isinstance(value, bool)
    if t == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if t == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if t == "string":
        return isinstance(value, str)
    if t == "array":
        return isinstance(value, list)
    if t == "object":
        return isinstance(value, dict)
    raise ValueError(f"unsupported schema type: {t}")


def _resolve_ref(ref: str, root: dict):
    if not ref.startswith("#/"):
        raise ValueError(f"unsupported $ref: {ref}")
    node = root
    for part in ref[2:].split("/"):
        node = node[part]
    return node


def _schema_equal(a, b) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return type(a) is type(b) and a == b
    return a == b


def validate_schema(value, schema: dict, root: dict, path: str, errors: list, limit: int = 100):
    if len(errors) >= limit:
        return
    if "$ref" in schema:
        validate_schema(value, _resolve_ref(schema["$ref"], root), root, path, errors, limit)
        return
    if "type" in schema:
        types = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        if not any(_is_type(value, t) for t in types):
            errors.append(f"{path}: expected type {types}, got {type(value).__name__}")
            return
    if "const" in schema:
        if not _schema_equal(value, schema["const"]):
            errors.append(f"{path}: expected const {schema['const']!r}, got {value!r}")
            return
    if "enum" in schema:
        if not any(_schema_equal(value, e) for e in schema["enum"]):
            errors.append(f"{path}: value {value!r} not in enum {schema['enum']!r}")
            return
    if "oneOf" in schema:
        matches = []
        for i, sub in enumerate(schema["oneOf"]):
            sub_errors = []
            validate_schema(value, sub, root, path, sub_errors, limit)
            if not sub_errors:
                matches.append(i)
        if len(matches) != 1:
            errors.append(f"{path}: oneOf matched {len(matches)} branches (expected 1)")
        return
    if "anyOf" in schema:
        for sub in schema["anyOf"]:
            sub_errors = []
            validate_schema(value, sub, root, path, sub_errors, limit)
            if not sub_errors:
                return
        errors.append(f"{path}: value did not match any anyOf branch")
        return
    if "allOf" in schema:
        for sub in schema["allOf"]:
            validate_schema(value, sub, root, path, errors, limit)
        return
    if isinstance(value, dict):
        props = schema.get("properties", {})
        required = schema.get("required", [])
        for key in required:
            if key not in value:
                errors.append(f"{path}: missing required property {key!r}")
        if len(value) < schema.get("minProperties", 0):
            errors.append(f"{path}: too few properties")
        if "maxProperties" in schema and len(value) > schema["maxProperties"]:
            errors.append(f"{path}: too many properties")
        for key, sub in props.items():
            if key in value:
                validate_schema(value[key], sub, root, f"{path}.{key}", errors, limit)
        extra = schema.get("additionalProperties", True)
        for key in value:
            if key in props:
                continue
            if extra is False:
                errors.append(f"{path}: unexpected property {key!r}")
            elif isinstance(extra, dict):
                validate_schema(value[key], extra, root, f"{path}.{key}", errors, limit)
    if isinstance(value, list):
        items = schema.get("items")
        if isinstance(items, dict):
            for i, item in enumerate(value):
                validate_schema(item, items, root, f"{path}[{i}]", errors, limit)
        if "minItems" in schema and len(value) < schema["minItems"]:
            errors.append(f"{path}: expected at least {schema['minItems']} items, got {len(value)}")
        if "maxItems" in schema and len(value) > schema["maxItems"]:
            errors.append(f"{path}: expected at most {schema['maxItems']} items, got {len(value)}")
        if schema.get("uniqueItems"):
            seen = []
            for item in value:
                if item in seen:
                    errors.append(f"{path}: duplicate item in unique array")
                    break
                seen.append(item)
    if isinstance(value, str):
        if "minLength" in schema and len(value) < schema["minLength"]:
            errors.append(f"{path}: string shorter than {schema['minLength']}")
        if "pattern" in schema and re.search(schema["pattern"], value) is None:
            errors.append(f"{path}: string does not match pattern {schema['pattern']!r}")
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if "minimum" in schema and value < schema["minimum"]:
            errors.append(f"{path}: {value} < minimum {schema['minimum']}")
        if "maximum" in schema and value > schema["maximum"]:
            errors.append(f"{path}: {value} > maximum {schema['maximum']}")


# --------------------------------------------------------------------------
# Semantic checks
# --------------------------------------------------------------------------
def _semantic_errors(data: UiData, flow: dict, wmap: dict, golden: dict):
    errors = []

    def check(cond: bool, message: str):
        if not cond:
            errors.append(message)

    bundle = data.bundle
    prov_digest = data.prov.finalize()["input_digest_sha256"]
    for label, doc in (("flow", flow), ("map", wmap), ("golden", golden)):
        check(
            doc["provenance"]["input_digest_sha256"] == prov_digest,
            f"{label}: provenance digest does not match fresh input digest {prov_digest}",
        )
    check(flow["summary"]["packages"] == 101 == len(flow["package_index"]), "flow: expected 101 packages")
    check(len(flow["screens"]) == 18, "flow: expected 18 r13 screens")
    check(len(flow["flows"]) == 37, "flow: expected 37 flows")
    check(len(flow["bundle_screen_groups"]) == 17, "flow: expected 17 bundle screen groups")
    check(sum(1 for g in flow["bundle_screen_groups"] if not g["empty"]) == 16, "flow: expected 16 non-empty bundle groups")
    check(len(flow["urls"]) == 4, "flow: expected 4 URLs")

    flow_pkgs = {p["package"] for p in flow["package_index"]}
    map_pkgs = {p["package"] for p in wmap["packages"]}
    check(flow_pkgs == set(bundle["packages"]) == set(data.layouts), "package sets differ between flow/map/bundle/layouts")
    check(map_pkgs == flow_pkgs, "map packages differ from flow packages")
    check(len(wmap["packages"]) == 101, "map: expected 101 packages")

    # --- widget nodes / tree integrity ---
    nodes_total = 0
    node_paths_by_pkg = {}
    node_texts_total = 0
    default_texts_total = 0
    widget_site_bindings = 0
    node_binding_status_counter = Counter()
    binding_status_counter = Counter()
    text_kind_counter = Counter()
    text_scope_counter = Counter()
    by_site_scope = Counter()
    for p in wmap["packages"]:
        pkg_name = p["package"]
        b = bundle["packages"][pkg_name]
        check(len(p["nodes"]) == b["counts"]["widgets"] == p["counts"]["widgets"],
              f"{pkg_name}: node count mismatch with bundle counts")
        paths = [n["path"] for n in p["nodes"]]
        check(len(paths) == len(set(paths)), f"{pkg_name}: duplicate node paths")
        pathset = set(paths)
        node_paths_by_pkg[pkg_name] = pathset
        nodes_total += len(p["nodes"])
        pkg_texts = 0
        for n in p["nodes"]:
            check(n["parent"] is None or n["parent"] in pathset, f"{pkg_name}:{n['path']}: missing parent")
            check(n["child_count"] == len(n["children"]), f"{pkg_name}:{n['path']}: child_count mismatch")
            for c in n["children"]:
                check(c in pathset, f"{pkg_name}:{n['path']}: child {c} missing")
            node_texts_total += len(n["texts"])
            pkg_texts += len(n["texts"])
            for t in n["texts"]:
                check(t["scope"] == "widget" and t["widget_path"] == n["path"],
                      f"{pkg_name}:{n['path']}: text scope/widget_path mismatch")
                check(t["resolved"] is True, f"{pkg_name}:{n['path']}: unresolved widget text {t['location']}")
                text_kind_counter[t["kind"]] += 1
                text_scope_counter[t["scope"]] += 1
            widget_site_bindings += len(n["asset_bindings"])
            for sb in n["asset_bindings"]:
                check(sb["scope"] == "widget" and sb["package"] == pkg_name and sb["widget_path"] == n["path"],
                      f"{pkg_name}:{n['path']}: node asset binding scope mismatch")
                node_binding_status_counter[sb["binding_status"]] += 1
        for t in p["default_sites"]:
            check(t["scope"] == "default" and t.get("widget_path") is None,
                  f"{pkg_name}: default site scope mismatch {t['location']}")
            check(t["resolved"] is True, f"{pkg_name}: unresolved default text {t['location']}")
            text_kind_counter[t["kind"]] += 1
            text_scope_counter[t["scope"]] += 1
        default_texts_total += len(p["default_sites"])
        pkg_texts += len(p["default_sites"])
        check(pkg_texts == p["counts"]["texts"], f"{pkg_name}: resolved text count {pkg_texts} != counts.texts {p['counts']['texts']}")
        # layout asset refs + site bindings
        layout = data.layouts[pkg_name]
        layout_site_count = sum(len(r["referenced_by"]) for r in layout["asset_refs"])
        check(len(p["asset_refs"]) == len(layout["asset_refs"]), f"{pkg_name}: asset_ref record count mismatch")
        check(len(p["site_bindings"]) == layout_site_count, f"{pkg_name}: site_binding count mismatch")
        check(sum(r["site_count"] for r in p["asset_refs"]) == layout_site_count, f"{pkg_name}: asset_ref site_count sum mismatch")
        check(len(p["default_asset_sites"]) == sum(1 for s in p["site_bindings"] if s["scope"] == "default"),
              f"{pkg_name}: default_asset_sites mismatch")
        for sb in p["site_bindings"]:
            by_site_scope[sb["scope"]] += 1
            binding_status_counter[sb["binding_status"]] += 1
            if sb["scope"] == "widget":
                check(sb["widget_path"] in pathset, f"{pkg_name}: site binding widget_path missing {sb['widget_path']}")
            if sb["binding_status"] == "resolved_runtime_asset":
                check(bool(sb["runtime_paths"]) and bool(sb["runtime_path"]), f"{pkg_name}: runtime asset without runtime_path: {sb['site']}")
            if sb["binding_status"] == "resolved_dataset":
                check(bool(sb["dataset_path"]), f"{pkg_name}: dataset site without dataset_path: {sb['site']}")
            if sb["binding_status"] == "engine_internal_enum":
                check(sb["canonical_path"].startswith("/Script/"), f"{pkg_name}: enum site path not engine internal: {sb['site']}")

    check(nodes_total == 1028 == wmap["summary"]["nodes"] == flow["summary"]["widgets"], "expected 1028 total widget nodes")
    check(node_texts_total == 224, f"expected 224 widget text sites, got {node_texts_total}")
    check(default_texts_total == 55, f"expected 55 default text sites, got {default_texts_total}")
    check(node_texts_total + default_texts_total == 279, "expected 279 total text sites")
    check(widget_site_bindings == 435, f"expected 435 widget-scope asset bindings, got {widget_site_bindings}")
    check(len(wmap["site_bindings"]) == 583 == sum(len(p["site_bindings"]) for p in wmap["packages"]),
          "expected 583 site bindings")
    check(sum(len(p["asset_refs"]) for p in wmap["packages"]) == 381, "expected 381 asset_ref records")
    check(dict(text_kind_counter) == {"culture_invariant": 11, "literal": 126, "string_table": 142},
          f"unexpected text kind counts: {dict(text_kind_counter)}")
    check(dict(text_scope_counter) == {"default": 55, "widget": 224}, f"unexpected text scope counts: {dict(text_scope_counter)}")
    check(dict(by_site_scope) == {"anim": 3, "channel": 2, "default": 143, "widget": 435},
          f"unexpected site scope counts: {dict(by_site_scope)}")
    check(sum(node_binding_status_counter.values()) == 435,
          f"expected 435 node-level asset bindings, got {sum(node_binding_status_counter.values())}")
    site_status_counter = Counter(s["binding_status"] for s in wmap["site_bindings"])
    check(dict(site_status_counter) == wmap["summary"]["site_bindings_by_status"],
          "top-level site binding status counts mismatch")
    for p in wmap["packages"]:
        pkg_status = Counter(s["binding_status"] for s in p["site_bindings"])
        node_status = Counter(s["binding_status"] for n in p["nodes"] for s in n["asset_bindings"])
        check(all(node_status[k] <= pkg_status[k] for k in node_status),
              f"{p['package']}: node binding statuses not a subset of package bindings")

    # --- layout refs and p53 asset resolution ---
    layout_ref_sites = sum(len(r["referenced_by"]) for pkg in data.layouts.values() for r in pkg["asset_refs"])
    check(layout_ref_sites == 583, f"layout refs total {layout_ref_sites} != 583")
    p53_canon = sorted(canon_package(a["package"]) for a in data.p53["assets"])
    map_assets_canon = sorted(a["package"] for a in wmap["assets"])
    check(len(wmap["assets"]) == 279 == flow["summary"]["p53_assets"], "expected 279 assets")
    check(p53_canon == map_assets_canon, "map asset package set differs from p53 canonical packages")
    status_counter = Counter()
    gap_counter = Counter()
    for a in wmap["assets"]:
        check(a["package"] == canon_package(a["package"]), f"{a['asset_name']}: package not canonical")
        status_counter[a["resolution"]["status"]] += 1
        gap = a["resolution"]["gap"]
        if gap:
            gap_counter[gap] += 1
        for rb in a["runtime_bindings"]:
            coll = bundle["assets"].get(rb["collection"])
            check(coll is not None and rb["key"] in coll, f"{a['asset_name']}: runtime binding key missing {rb['collection']}:{rb['key']}")
            if coll is not None and rb["key"] in coll:
                check(canon_package(coll[rb["key"]].get("ue_path", "")) == a["package"],
                      f"{a['asset_name']}: runtime binding ue_path mismatch for {rb['key']}")
    check(dict(status_counter) == wmap["summary"]["assets_by_status"], "map summary asset status counts mismatch")
    check(dict(status_counter) == flow["asset_resolution"]["by_status"], "flow asset status counts mismatch")
    check(sum(g["count"] for g in wmap["gaps"]) == sum(gap_counter.values()),
          "gap asset counts do not match per-asset gaps")
    for g in wmap["gaps"]:
        check(g["count"] == len(g["assets"]) == len(set(g["assets"])), f"gap {g['id']}: count/assets mismatch")
        check(g["count"] == gap_counter.get(g["id"], 0), f"gap {g['id']}: count {g['count']} != {gap_counter.get(g['id'], 0)}")
    expected_gap_ids = {g["id"] for g in wmap["gaps"]}
    check(expected_gap_ids == set(gap_counter), "gap id set mismatch")

    # --- text resolution / runtime keys ---
    tr = flow["text_resolution"]
    check(tr["static"]["sites"] == 279 and tr["static"]["resolved_sites"] == 279 and not tr["static"]["unresolved_sites"],
          "text_resolution.static not fully resolved")
    check(tr["runtime"] == {"keys": 35, "string_table_keys": 21, "literal_keys": 14, "resolved_keys": 35},
          f"unexpected runtime text counts: {tr['runtime']}")
    all_rtk = tr["runtime_text_keys"]
    check(len(all_rtk) == 35, "expected 35 runtime text keys")
    check(len({k["key"] for k in all_rtk}) == 35, "duplicate runtime text keys")
    for k in all_rtk:
        check(k["resolved"] is True, f"runtime text key unresolved: {k['key']}")
        if k["kind"] == "string_table":
            check(k["key"].startswith("SYS_"), f"SYS key does not start with SYS_: {k['key']}")
            check(isinstance(k["localized"], dict) and len(k["localized"]) == 15,
                  f"string_table key missing 15 localized values: {k['key']}")
            check(all(v is not None for v in k["localized"].values()), f"incomplete localization for {k['key']}")
        else:
            check(bool(k["source_string"]), f"literal runtime key without source string: {k['key']}")
            check(k["localized"] is None, f"literal runtime key has localized map: {k['key']}")

    # --- navigation ---
    nav = flow["navigation"]
    check(len(nav["rules"]) == 14 and nav["summary"]["navigation_owner_count"] == 14, "expected 14 navigation owners")
    check(len(nav["explicit_edges"]) == 18, "expected 18 explicit navigation edges")
    check(len(nav["runtime_overrides"]) == 5, "expected 5 runtime navigation overrides")
    check(nav["summary"]["explicit_edges_total"] == 18 and nav["summary"]["explicit_edges_serialized"] == 13
          and nav["summary"]["explicit_edges_runtime"] == 5, "navigation summary edge counts mismatch")
    rule_pkgs = {r["package"] for r in nav["rules"]}
    check(rule_pkgs <= set(bundle["packages"]), f"navigation rule packages not in bundle: {sorted(rule_pkgs - set(bundle['packages']))}")
    for r in nav["rules"]:
        pkg_name = r["package"]
        for field in ("owner_widget_path", "navigation_export_widget_path"):
            wp = r.get(field)
            if wp is not None:
                check(wp in node_paths_by_pkg[pkg_name], f"navigation rule {pkg_name}: {field} not in widget tree: {wp}")
    focus_nodes = sum(1 for p in wmap["packages"] for n in p["nodes"] if n["focus"]["focusable"])
    nav_nodes = sum(1 for p in wmap["packages"] for n in p["nodes"] if n["navigation"])
    check(focus_nodes == 153 == wmap["summary"]["focusable_nodes"] == nav["focus_policy"]["focusable_widgets"],
          f"focusable node count mismatch: {focus_nodes}")
    check(nav_nodes == 14 == wmap["summary"]["navigation_nodes"] == nav["focus_policy"]["navigation_export_widgets"],
          f"navigation node count mismatch: {nav_nodes}")

    # --- screens and golden ---
    golden_ids = [s["id"] for s in golden["r13_screens"]]
    check(golden_ids == [s["id"] for s in flow["screens"]], "golden r13 screen ids differ from flow screens")
    bundle_screen_ids = {g["id"] for g in flow["bundle_screen_groups"]}
    for s in flow["screens"]:
        check(set(s["bundle_screens"]) <= bundle_screen_ids, f"screen {s['id']}: unknown bundle screen")
        check(set(s["auxiliary_bundle_screens"]) <= bundle_screen_ids, f"screen {s['id']}: unknown auxiliary bundle screen")
        check(not (set(s["bundle_screens"]) & set(s["auxiliary_bundle_screens"])),
              f"screen {s['id']}: auxiliary bundle screen duplicated in primary mapping")
    check(flow["screens"][-1]["id"] == "comic", "unexpected r13 screen ordering")
    golden_pkgs = set()
    golden_occurrences = 0

    def count_tree(node):
        if node is None:
            return 0
        return 1 + sum(count_tree(c) for c in node["children"])

    def walk_tree(node, pkg_nodes):
        if node is None:
            return
        src = pkg_nodes.get(node["path"])
        check(src is not None, f"golden tree node missing in widget map: {node['path']}")
        if src is not None:
            check(node["class"] == src["class"] and node["visibility"] == src["visibility"]
                  and node["b_is_variable"] == src["b_is_variable"]
                  and node["focusable"] == src["focus"]["focusable"]
                  and node["ui_nav"] == src["focus"]["ui_nav"],
                  f"golden tree node fields differ from map: {node['path']}")
            exp_texts = sorted(
                ("string_table:" + t["key"]) if t["kind"] == "string_table"
                else ("literal:" + t["source_string"]) if t["kind"] == "literal"
                else ("culture_invariant:" + t["source_string"])
                for t in src["texts"]
            )
            check(node["texts"] == exp_texts, f"golden text tokens mismatch for {node['path']}")
            exp_refs = sorted(
                f"{b['property_path']}->{b['ref_name']}@{b['binding_status']}" for b in src["asset_bindings"]
            )
            check(node["asset_refs"] == exp_refs, f"golden asset_ref tokens mismatch for {node['path']}")
        for c in node["children"]:
            walk_tree(c, pkg_nodes)

    map_node_by_pkg = {p["package"]: {n["path"]: n for n in p["nodes"]} for p in wmap["packages"]}
    for bs in golden["bundle_screens"]:
        for gp in bs["packages"]:
            pkg_name = gp["package"]
            golden_pkgs.add(pkg_name)
            golden_occurrences += 1
            cnt = count_tree(gp["tree"])
            check(cnt == gp["counts"]["widgets"], f"golden tree node count {cnt} != counts.widgets for {pkg_name}")
            if gp["counts"]["widgets"] == 0:
                check(gp["tree"] is None, f"golden tree should be null for zero-widget package {pkg_name}")
            else:
                check(gp["tree"] is not None, f"golden tree missing for {pkg_name}")
            walk_tree(gp["tree"], map_node_by_pkg.get(pkg_name, {}))
            check(gp["layout_sha256"] == data.layout_prov[gp["layout_file"]]["sha256"],
                  f"golden layout_sha256 mismatch for {pkg_name}")
    check(golden_pkgs == set(bundle["packages"]), "golden packages do not cover all 101 bundle packages")
    check(golden_occurrences == 133, f"expected 133 bundle screen package memberships, got {golden_occurrences}")
    check(golden["summary"]["nodes"] == 1028, f"golden summary nodes {golden['summary']['nodes']} != 1028")

    # --- resolutions / remaining unknowns ---
    res = flow["resolutions"]
    check(len(res["r13_unknown_items"]) == 19 == res["counts"]["r13_total"], "expected 19 r13 resolution items")
    check(len(res["r17_resolutions"]) == 4 == res["counts"]["r17_total"], "expected 4 r17 resolution items")
    check(len({x["id"] for x in res["r13_unknown_items"]}) == 19, "duplicate r13 resolution ids")
    check(len({x["id"] for x in res["r17_resolutions"]}) == 4, "duplicate r17 resolution ids")
    r13_status = Counter(x["status_after"] for x in res["r13_unknown_items"])
    check(dict(r13_status) == res["counts"]["r13_by_status_after"] == flow["summary"]["resolutions_r13_by_status_after"],
          "r13 resolution status counts mismatch")
    check(sum(1 for x in res["r13_unknown_items"] if x["status_after"] == "partial") == 7,
          "expected 7 partial r13 resolution items")
    unknowns = flow["remaining_unknowns"]
    check(len(unknowns) == flow["summary"]["remaining_unknowns"], "remaining_unknowns count mismatch")
    check(len({u["id"] for u in unknowns}) == len(unknowns), "duplicate remaining_unknowns ids")
    check(any(u["id"] == "nav.focus_order_policy" for u in unknowns), "expected nav.focus_order_policy in remaining unknowns")
    check(any(u["id"] == "flow.comic_skip_semantics" for u in unknowns), "expected flow.comic_skip_semantics in remaining unknowns")

    # --- datasets ---
    check(len(flow["datasets"]) == 9, "expected 9 external datasets")
    for ds in flow["datasets"]:
        check(ds["dataset_hash_matches"] is True,
              f"dataset canonical JSON hash mismatch: {ds['dataset_path']}")
        check(ds["dataset_canonical_sha256"] == ds["dataset_sha256"],
              f"dataset canonical sha256 mismatch: {ds['dataset_path']}")
        check((REPO / ds["dataset_path"]).exists(), f"dataset file missing: {ds['dataset_path']}")
        check(ds["dataset_file_sha256"] == data.prov.entries[ds["dataset_path"]]["sha256"],
              f"dataset raw file sha256 mismatch: {ds['dataset_path']}")
        check(ds["extracted_index"] is not None, f"dataset index entry missing: {ds['dataset_path']}")
        check(ds["extracted_index"]["sha256"] == ds["dataset_file_sha256"],
              f"dataset extracted index sha256 != raw file sha256: {ds['dataset_path']}")

    # --- native evidence / lift ---
    check(flow["native_functions"]["classes_included"] == 123, "expected 123 native UI function classes")
    check(len(flow["native_functions"]["classes"]) == 123, "native classes list length mismatch")
    check(flow["umg_bytecode"]["totals"] == {"expressions": 4616, "functions": 451, "packages": 101, "statements": 4165},
          f"unexpected umg lift totals: {flow['umg_bytecode']['totals']}")
    check(len(flow["umg_bytecode"]["packages"]) == 101, "umg bytecode package count mismatch")
    check(len(flow["native_evidence"]) == 14, "expected 14 native evidence sections")

    # --- output hygiene ---
    for rel in (OUT_FLOW, OUT_MAP, OUT_GOLDEN):
        raw = (REPO / rel).read_text(encoding="utf-8")
        check("\r" not in raw, f"{rel}: contains CR characters")
        check(raw.endswith("\n") and not raw.endswith("\n\n"), f"{rel}: must end with exactly one newline")
        for bad in ("C:\\", "C:/", "dgps4-a", "dgps4-cache", "\\Users\\"):
            check(bad not in raw, f"{rel}: contains host path marker {bad!r}")
        parsed = json.loads(raw)
        normalized = json.dumps(parsed, ensure_ascii=False, indent=1, sort_keys=True) + "\n"
        check(normalized == raw, f"{rel}: not in canonical deterministic JSON form")

    return errors


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--quiet", action="store_true", help="only print failures and final status")
    args = ap.parse_args(argv)

    flow = load_json(OUT_FLOW)
    wmap = load_json(OUT_MAP)
    golden = load_json(OUT_GOLDEN)
    errors = []
    for label, doc, schema_rel in (
        ("recovered_ui_flow.json", flow, SCHEMA_FLOW),
        ("widget_assets_map.json", wmap, SCHEMA_MAP),
        ("screen_trees.json", golden, SCHEMA_GOLDEN),
    ):
        schema = load_json(schema_rel)
        schema_errors = []
        validate_schema(doc, schema, schema, "$", schema_errors, limit=100)
        if not args.quiet:
            print(f"{'OK' if not schema_errors else 'FAIL'} schema {schema_rel} -> {label}: {len(schema_errors)} error(s)")
        errors.extend(f"schema {label}: {e}" for e in schema_errors[:20])

    data = UiData()
    semantic = _semantic_errors(data, flow, wmap, golden)
    if not args.quiet:
        print(f"{'OK' if not semantic else 'FAIL'} semantic checks: {len(semantic)} error(s)")
    errors.extend(semantic[:40])

    if errors:
        for e in errors[:60]:
            print("ERROR", e)
        print(f"FAILED {len(errors)} error(s)")
        return 1
    print(
        "OK p10 validated: 101 packages, 1028 nodes, 279 text sites, 35 runtime keys, "
        "583 site bindings, 279 assets, 18 screens, 37 flows, 19 r13 + 4 r17 resolutions"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
