#!/usr/bin/env python3
"""Builds analysis/ui/widget_assets_map.json and tests/ui/goldens/screen_trees.json."""
from __future__ import annotations

from collections import Counter, defaultdict

from ui_recovery_common import (
    GENERATOR,
    SCHEMA_GOLDEN,
    SCHEMA_MAP,
    UiData,
    canon_package,
)
from ui_recovery_flow import compute_asset_breakdown


def _split_site(site: str, widget_paths_desc):
    if site.startswith("widget:"):
        rest = site[len("widget:"):]
        for wp in widget_paths_desc:
            if rest == wp or rest.startswith(wp + "."):
                prop = rest[len(wp) + 1:] if len(rest) > len(wp) else ""
                return "widget", wp, prop
        return "widget", None, rest
    if site.startswith("default:"):
        return "default", None, site[len("default:"):]
    if site.startswith("anim:"):
        return "anim", None, site[len("anim:"):]
    if site.startswith("channel."):
        return "channel", None, site
    return "other", None, site


def _site_binding(pkg_name, site, ref, ref_id, res):
    scope, widget_path, prop = _split_site(site, _SITE_WIDGET_CACHE[pkg_name])
    rts = [b.get("runtime_path") for b in res["runtime_bindings"] if b.get("runtime_path")]
    return {
        "site": site,
        "scope": scope,
        "package": pkg_name,
        "widget_path": widget_path,
        "property_path": prop,
        "ref_id": ref_id,
        "ref_name": ref["name"],
        "ref_class": ref.get("class"),
        "ref_kind": ref["kind"],
        "object_path": ref["path"],
        "canonical_path": res["canonical_path"],
        "binding_status": res["status"],
        "p53_asset_name": res["p53_asset_name"],
        "p53_roles": res["p53_roles"],
        "runtime_path": rts[0] if rts else None,
        "runtime_paths": rts,
        "runtime_asset_keys": [b["key"] for b in res["runtime_bindings"]],
        "dataset_path": res["dataset_path"],
    }


_SITE_WIDGET_CACHE = {}


def build_widget_map(data: UiData, breakdown=None) -> dict:
    if breakdown is None:
        breakdown = compute_asset_breakdown(data)
    provenance = data.prov.finalize()
    packages_out = []
    all_site_bindings = []
    scope_counts = Counter()
    status_counts = Counter()
    binding_status_counts = Counter()
    widget_text_sites = 0
    default_text_sites = 0
    resolved_text_sites = 0
    distinct_text_keys = {"string_table": set(), "literal": set(), "culture_invariant": set()}
    nodes_total = 0
    focusable_nodes = 0
    nav_nodes = 0
    ref_records_total = 0
    duplicate_ref_ids = []

    for pkg_name in sorted(data.bundle["packages"]):
        bundle_pkg = data.bundle["packages"][pkg_name]
        layout = data.layouts[pkg_name]
        rel = data.layout_rel[pkg_name]
        layout_paths = [w["path"] for w in layout["widgets"]]
        bundle_paths = [w["path"] for w in bundle_pkg["widgets"]]
        if sorted(layout_paths) != sorted(bundle_paths):
            raise ValueError(f"layout/bundle widget path mismatch in {pkg_name}")
        _SITE_WIDGET_CACHE[pkg_name] = sorted(layout_paths, key=len, reverse=True)

        layout_widget_map = {w["path"]: w for w in layout["widgets"]}
        texts = data.package_texts(pkg_name)
        texts_by_path = defaultdict(list)
        default_sites = []
        for t in texts:
            if t["scope"] == "widget":
                texts_by_path[t["widget_path"]].append(t)
            else:
                default_sites.append(t)
            widget_text_sites += 1 if t["scope"] == "widget" else 0
            default_text_sites += 1 if t["scope"] != "widget" else 0
            resolved_text_sites += 1 if t["resolved"] else 0
            distinct_text_keys.setdefault(t["kind"], set()).add(
                t["key"] if t["kind"] != "culture_invariant" else t["sort_key"] if "sort_key" in t else t["source_string"]
            )

        # normalized asset refs + site bindings for this package
        refs_out = []
        pkg_sites = []
        seen_ref_ids = Counter()
        for ref in layout["asset_refs"]:
            res = data.resolve_layout_ref(ref)
            base_id = f"{pkg_name}:{res['canonical_path']}:{ref['kind']}:{ref['name']}"
            seen_ref_ids[base_id] += 1
            ref_id = base_id if seen_ref_ids[base_id] == 1 else f"{base_id}#{seen_ref_ids[base_id]}"
            sites = []
            for site in ref["referenced_by"]:
                sb = _site_binding(pkg_name, site, ref, ref_id, res)
                sites.append(sb)
                pkg_sites.append(sb)
                scope_counts[sb["scope"]] += 1
                binding_status_counts[sb["binding_status"]] += 1
            refs_out.append({
                "ref_id": ref_id,
                "name": ref["name"],
                "class": ref.get("class"),
                "kind": ref["kind"],
                "object_path": ref["path"],
                "canonical_path": res["canonical_path"],
                "resolution_status": res["status"],
                "p53_asset_name": res["p53_asset_name"],
                "p53_roles": res["p53_roles"],
                "runtime_bindings": res["runtime_bindings"],
                "dataset_path": res["dataset_path"],
                "note": res["note"],
                "site_count": len(sites),
                "sites": [s["site"] for s in sites],
            })
            ref_records_total += 1
        pkg_sites.sort(key=lambda s: (s["site"], s["ref_id"]))
        refs_out.sort(key=lambda r: r["ref_id"])
        all_site_bindings.extend(pkg_sites)

        bindings_by_widget = defaultdict(list)
        for sb in pkg_sites:
            if sb["scope"] == "widget" and sb["widget_path"] is not None:
                bindings_by_widget[sb["widget_path"]].append(sb)
        for k in bindings_by_widget:
            bindings_by_widget[k].sort(key=lambda s: (s["site"], s["ref_id"]))

        nodes = []
        for bw in bundle_pkg["widgets"]:
            path = bw["path"]
            node_texts = sorted(texts_by_path.get(path, []), key=lambda t: (t["location"], t["property"] or ""))
            node_bindings = bindings_by_widget.get(path, [])
            nodes.append({
                "node_id": f"{pkg_name}::{path}",
                "package": pkg_name,
                "path": path,
                "name": bw["name"],
                "class": bw["class"],
                "class_hierarchy": bw.get("class_hierarchy", []),
                "parent": bw["parent"],
                "depth": bw["depth"],
                "export_index": bw["export_index"],
                "visibility": bw["visibility"],
                "render_opacity": bw.get("render_opacity"),
                "b_is_variable": layout_widget_map.get(path, {}).get("b_is_variable"),
                "focus": bw["focus"],
                "navigation": bw.get("navigation"),
                "slot_class": (layout_widget_map.get(path, {}).get("slot") or {}).get("class"),
                "children": bw.get("children", []),
                "child_count": len(bw.get("children", [])),
                "texts": node_texts,
                "asset_bindings": node_bindings,
            })
            nodes_total += 1
            if bw["focus"]["focusable"]:
                focusable_nodes += 1
            if bw.get("navigation"):
                nav_nodes += 1
        nodes.sort(key=lambda n: (n["depth"], n["path"]))

        memberships = []
        for s in data.bundle["screens"]:
            if pkg_name in s["primary_packages"]:
                memberships.append({"id": s["id"], "role": "primary"})
            if pkg_name in s["secondary_packages"]:
                memberships.append({"id": s["id"], "role": "secondary"})

        default_asset_sites = [s for s in pkg_sites if s["scope"] == "default"]
        packages_out.append({
            "package": pkg_name,
            "ue_package": canon_package(bundle_pkg["package"]),
            "file": bundle_pkg["file"],
            "layout_file": rel,
            "layout_sha256": data.layout_prov[rel]["sha256"],
            "class": bundle_pkg["class"],
            "parent_class": bundle_pkg["parent_class"],
            "class_hierarchy": bundle_pkg["class_hierarchy"],
            "root_widget": bundle_pkg["root_widget"],
            "root_widget_class": bundle_pkg["root_widget_class"],
            "runtime_path": bundle_pkg.get("runtime_path"),
            "native_rooted": bundle_pkg.get("native_rooted"),
            "screens": bundle_pkg["screens"],
            "screen_memberships": memberships,
            "counts": bundle_pkg["counts"],
            "animation_names": bundle_pkg.get("animation_names", []),
            "nodes": nodes,
            "default_sites": default_sites,
            "asset_refs": refs_out,
            "default_asset_sites": default_asset_sites,
            "site_bindings": pkg_sites,
        })

    all_site_bindings.sort(key=lambda s: (s["package"], s["site"], s["ref_id"]))
    for s in all_site_bindings:
        status_counts[s["binding_status"]] += 1

    assets_out = []
    for a in sorted(data.p53["assets"], key=lambda x: canon_package(x["package"])):
        res = data.artifact_for_p53(a)
        layout_sites = sorted({
            site for rec in a["references"]["layout"] for site in rec.get("referenced_by", [])
        })
        assets_out.append({
            "package": canon_package(a["package"]),
            "asset_name": a["asset_name"],
            "roles": a["roles"],
            "classes": a["classes"],
            "observed_classes": a.get("observed_classes", []),
            "hash": a.get("hash"),
            "reference_counts": {
                "layout_records": len(a["references"]["layout"]),
                "layout_sites": sum(len(rec.get("referenced_by", [])) for rec in a["references"]["layout"]),
                "layout_unique_sites": len(layout_sites),
                "kismet_usages": len(a["references"]["kismet"]),
            },
            "layout_ref_packages": sorted({rec["widget_package"] for rec in a["references"]["layout"]}),
            "layout_sites": layout_sites,
            "kismet_bindings": a["references"]["kismet"],
            "widget_packages": a.get("widget_packages", []),
            "widget": a.get("widget"),
            "resolution": {
                "status": res["status"],
                "artifact_kind": res["artifact_kind"],
                "gap": res["gap"],
            },
            "artifact": res["artifact"],
            "runtime_bindings": res["runtime_bindings"],
            "notes": a.get("notes", []),
        })

    summary = {
        "packages": len(packages_out),
        "nodes": nodes_total,
        "focusable_nodes": focusable_nodes,
        "navigation_nodes": nav_nodes,
        "text_sites_total": widget_text_sites + default_text_sites,
        "text_sites_widget": widget_text_sites,
        "text_sites_default": default_text_sites,
        "text_sites_resolved": resolved_text_sites,
        "distinct_text_keys": {k: len(v) for k, v in sorted(distinct_text_keys.items())},
        "asset_ref_records": ref_records_total,
        "site_bindings": len(all_site_bindings),
        "site_bindings_by_scope": dict(sorted(scope_counts.items())),
        "site_bindings_by_status": dict(sorted(status_counts.items())),
        "assets": len(assets_out),
        "assets_by_status": breakdown["by_status"],
        "runtime_text_keys": len(data.runtime_text_keys),
        "runtime_text_keys_resolved": sum(1 for k in data.runtime_text_keys if k["resolved"]),
    }

    return {
        "schema": SCHEMA_MAP,
        "generator": GENERATOR,
        "provenance": provenance,
        "summary": summary,
        "packages": packages_out,
        "site_bindings": all_site_bindings,
        "assets": assets_out,
        "gaps": breakdown["gaps"],
        "p53_gaps": data.p53.get("gaps", []),
        "p53_warnings": data.p53.get("warnings", []),
    }


def _text_token(t: dict) -> str:
    if t["kind"] == "string_table":
        return "string_table:" + t["key"]
    if t["kind"] == "literal":
        return "literal:" + t["source_string"]
    return "culture_invariant:" + t["source_string"]


def _golden_node(node, nodes_by_path):
    texts = sorted(node.get("texts", []))
    refs = sorted(node.get("asset_refs", []))
    return {
        "path": node["path"],
        "class": node["class"],
        "visibility": node["visibility"],
        "b_is_variable": node["b_is_variable"],
        "focusable": node["focus"]["focusable"],
        "ui_nav": node["focus"]["ui_nav"],
        "texts": texts,
        "asset_refs": refs,
        "children": [_golden_node(nodes_by_path[c], nodes_by_path) for c in node.get("children", [])],
    }


def build_golden(data: UiData) -> dict:
    provenance = data.prov.finalize()
    package_entries = {}
    for pkg_name in sorted(data.bundle["packages"]):
        bundle_pkg = data.bundle["packages"][pkg_name]
        rel = data.layout_rel[pkg_name]
        nodes = []
        default_texts = []
        default_refs = []
        texts = data.package_texts(pkg_name)
        for t in texts:
            if t["scope"] != "widget":
                default_texts.append(_text_token(t))
        # site bindings for defaults
        pkg_sites = []
        for ref in data.layouts[pkg_name]["asset_refs"]:
            res = data.resolve_layout_ref(ref)
            for site in ref["referenced_by"]:
                pkg_sites.append((site, ref, res))
        for site, ref, res in pkg_sites:
            if site.startswith("default:"):
                default_refs.append(f"{site[len('default:'):]}->{ref['name']}@{res['status']}")
        nodes_by_path = {}
        layout_widget_map = {w["path"]: w for w in data.layouts[pkg_name]["widgets"]}
        for bw in bundle_pkg["widgets"]:
            node_texts = sorted(_text_token(t) for t in texts if t["scope"] == "widget" and t["widget_path"] == bw["path"])
            node_refs = sorted(
                f"{prop}->{ref['name']}@{res['status']}"
                for site, ref, res in pkg_sites
                if site.startswith("widget:" + bw["path"] + ".")
                for prop in [site[len("widget:" + bw["path"] + "."):]]
            )
            nodes_by_path[bw["path"]] = {
                "path": bw["path"],
                "class": bw["class"],
                "visibility": bw["visibility"],
                "b_is_variable": layout_widget_map.get(bw["path"], {}).get("b_is_variable"),
                "focus": bw["focus"],
                "children": bw.get("children", []),
                "texts": node_texts,
                "asset_refs": node_refs,
            }
        tree = None
        root_path = bundle_pkg.get("root_widget")
        if root_path and root_path in nodes_by_path:
            tree = {
                "path": nodes_by_path[root_path]["path"],
                "class": nodes_by_path[root_path]["class"],
                "visibility": nodes_by_path[root_path]["visibility"],
                "b_is_variable": nodes_by_path[root_path]["b_is_variable"],
                "focusable": nodes_by_path[root_path]["focus"]["focusable"],
                "ui_nav": nodes_by_path[root_path]["focus"]["ui_nav"],
                "texts": nodes_by_path[root_path]["texts"],
                "asset_refs": nodes_by_path[root_path]["asset_refs"],
                "children": [_golden_node(nodes_by_path[c], nodes_by_path) for c in nodes_by_path[root_path]["children"]],
            }
        package_entries[pkg_name] = {
            "package": pkg_name,
            "class": bundle_pkg["class"],
            "parent_class": bundle_pkg["parent_class"],
            "root_widget": root_path,
            "root_widget_class": bundle_pkg["root_widget_class"],
            "layout_file": rel,
            "layout_sha256": data.layout_prov[rel]["sha256"],
            "native_rooted": bundle_pkg.get("native_rooted"),
            "counts": bundle_pkg["counts"],
            "default_texts": sorted(default_texts),
            "default_asset_refs": sorted(default_refs),
            "tree": tree,
        }

    bundle_screens = []
    for s in sorted(data.bundle["screens"], key=lambda x: x["order"]):
        pkgs = list(dict.fromkeys(list(s["primary_packages"]) + list(s["secondary_packages"])))
        bundle_screens.append({
            "id": s["id"],
            "order": s["order"],
            "empty": s["empty"],
            "primary_packages": sorted(s["primary_packages"]),
            "secondary_packages": sorted(s["secondary_packages"]),
            "packages": [package_entries[p] for p in sorted(pkgs)],
        })

    r13_screens = []
    for sc in data.r13["functional_screens"]:
        primary = sorted(sc["primary_packages"])
        aux = sorted(sc.get("auxiliary_packages", []))
        b = []
        b_aux = []
        for p in primary:
            bp = data.bundle["packages"].get(p)
            if bp and bp["screens"].get("primary") and bp["screens"]["primary"] not in b:
                b.append(bp["screens"]["primary"])
        for p in aux:
            bp = data.bundle["packages"].get(p)
            prim = bp["screens"].get("primary") if bp else None
            if prim and prim not in b and prim not in b_aux:
                b_aux.append(prim)
        r13_screens.append({
            "id": sc["id"],
            "kind": sc["kind"],
            "r13_primary_packages": primary,
            "r13_auxiliary_packages": aux,
            "bundle_screens": b,
            "auxiliary_bundle_screens": b_aux,
        })

    return {
        "schema": SCHEMA_GOLDEN,
        "generator": GENERATOR,
        "provenance": {
            "input_count": provenance["input_count"],
            "input_digest_sha256": provenance["input_digest_sha256"],
            "input_digest_algorithm": provenance["input_digest_algorithm"],
        },
        "summary": {
            "bundle_screens": len(bundle_screens),
            "non_empty_bundle_screens": sum(1 for s in bundle_screens if not s["empty"]),
            "r13_screens": len(r13_screens),
            "packages": len(package_entries),
            "nodes": sum(len(data.bundle["packages"][p]["widgets"]) for p in data.bundle["packages"]),
        },
        "r13_screens": r13_screens,
        "bundle_screens": bundle_screens,
    }
