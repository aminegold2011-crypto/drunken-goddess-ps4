#!/usr/bin/env python3
"""Builds analysis/ui/recovered_ui_flow.json (dgps4.recovered_ui_flow/1)."""
from __future__ import annotations

from collections import Counter, defaultdict

from ui_recovery_common import (
    GENERATOR,
    LAYOUT_DIR,
    SCHEMA_FLOW,
    REPO,
    UiData,
    canon_package,
    canonical_json_sha256,
    sha256_bytes,
)


def flow_screen_hints(screens):
    """Deterministic trigger -> screen mapping derived from r13 screen ids."""
    ids = {s["id"] for s in screens}
    by_index = [
        ["boot", "title"], ["language_select"], ["title", "difficulty_select"],
        ["title", "settings_confirm", "difficulty_select"], ["title", "choice_simple", "main_hud"],
        ["title", "main_hud"], ["title", "settings"], ["title"], ["title"],
        ["title"], ["title", "credits"], ["difficulty_select", "main_hud"],
        ["settings"], ["settings"], ["settings"], ["settings", "settings_confirm"],
        ["main_hud", "game_menu"], ["game_menu", "trick_list", "settings"],
        ["game_menu"], ["game_menu", "game_menu_quit"], ["game_menu"], ["game_over"],
        ["game_over", "choice"], ["game_over"], ["game_over", "main_hud"],
        ["game_over", "title"], ["choice"], ["choice"], ["choice_simple"],
        ["choice_simple", "main_hud"], ["choice_simple", "title"],
        ["ending", "ending_kari"], ["ending_kari", "game_over"], ["ending", "title"],
        ["tips"], ["comic"], ["comic"],
    ]
    out = {}
    for i, names in enumerate(by_index):
        out[i] = [n for n in names if n in ids]
    return out


def build_package_index(data: UiData):
    out = []
    for pkg_name in sorted(data.bundle["packages"]):
        pkg = data.bundle["packages"][pkg_name]
        layout = data.layouts[pkg_name]
        rel = data.layout_rel[pkg_name]
        lift_pkg = data.lift["packages"].get(pkg_name, {})
        beh_pkg = data.behavior["packages"].get(pkg_name, {})
        memberships = []
        for s in data.bundle["screens"]:
            role = None
            if pkg_name in s["primary_packages"]:
                role = "primary"
            elif pkg_name in s["secondary_packages"]:
                role = "secondary"
            if role:
                memberships.append({"id": s["id"], "role": role})
        focus = sum(1 for w in pkg["widgets"] if w["focus"]["focusable"])
        nav = sum(1 for w in pkg["widgets"] if w.get("navigation"))
        texts = data.package_texts(pkg_name)
        out.append({
            "package": pkg_name,
            "ue_package": canon_package(pkg["package"]),
            "file": pkg["file"],
            "layout_file": rel,
            "layout_sha256": data.layout_prov[rel]["sha256"],
            "asset_name": pkg["asset_name"],
            "class": pkg["class"],
            "parent_class": pkg["parent_class"],
            "class_hierarchy": pkg["class_hierarchy"],
            "root_widget": pkg["root_widget"],
            "root_widget_class": pkg["root_widget_class"],
            "runtime_path": pkg.get("runtime_path"),
            "native_rooted": pkg.get("native_rooted"),
            "screens": pkg["screens"],
            "bundle_screen_memberships": memberships,
            "counts": pkg["counts"],
            "animation_names": pkg.get("animation_names", []),
            "focusable_widgets": focus,
            "navigation_widgets": nav,
            "text_sites": len(texts),
            "resolved_text_sites": sum(1 for t in texts if t["resolved"]),
            "lift_functions": len(lift_pkg.get("functions", [])),
            "lift_expressions": (lift_pkg.get("totals") or {}).get("expressions", 0),
            "lift_statements": (lift_pkg.get("totals") or {}).get("statements", 0),
            "kismet_handler_functions": [
                h["function"] for h in beh_pkg.get("significant_handlers", [])
            ],
            "kismet_call_tags": beh_pkg.get("call_tags", []),
            "kismet_urls": beh_pkg.get("urls", []),
        })
    return out


def build_bundle_groups(data: UiData):
    groups = []
    for s in data.bundle["screens"]:
        groups.append({
            "id": s["id"],
            "order": s["order"],
            "empty": s["empty"],
            "primary_packages": sorted(s["primary_packages"]),
            "secondary_packages": sorted(s["secondary_packages"]),
            "packages": sorted(set(s["packages"])),
            "totals": s["totals"],
        })
    return groups


def build_screens(data: UiData, package_index):
    idx_by_name = {p["package"]: p for p in package_index}
    groups = {g["id"]: g for g in build_bundle_groups(data)}
    order = {g["id"]: g["order"] for g in groups.values()}
    out = []
    for sc in data.r13["functional_screens"]:
        primary = sorted(sc["primary_packages"])
        aux = sorted(sc.get("auxiliary_packages", []))
        bundle_ids = []
        aux_bundle_ids = []
        for p in primary:
            bp = data.bundle["packages"].get(p)
            if not bp:
                continue
            prim = bp["screens"].get("primary")
            if prim and prim not in bundle_ids:
                bundle_ids.append(prim)
        for p in aux:
            bp = data.bundle["packages"].get(p)
            if not bp:
                continue
            prim = bp["screens"].get("primary")
            if prim and prim not in aux_bundle_ids:
                aux_bundle_ids.append(prim)
        bundle_ids = sorted(bundle_ids, key=lambda sid: (order.get(sid, 999), sid))
        aux_bundle_ids = sorted(
            (sid for sid in aux_bundle_ids if sid not in bundle_ids),
            key=lambda sid: (order.get(sid, 999), sid),
        )
        group_pkgs = set()
        for sid in bundle_ids:
            group_pkgs.update(groups[sid]["packages"])
        packages = sorted(set(primary) | set(aux) | group_pkgs)
        totals = {
            "packages": len(packages),
            "widgets": sum(idx_by_name[p]["counts"]["widgets"] for p in packages if p in idx_by_name),
            "texts": sum(idx_by_name[p]["counts"]["texts"] for p in packages if p in idx_by_name),
            "asset_refs": sum(idx_by_name[p]["counts"]["asset_refs"] for p in packages if p in idx_by_name),
            "animations": sum(idx_by_name[p]["counts"]["animations"] for p in packages if p in idx_by_name),
        }
        out.append({
            "id": sc["id"],
            "kind": sc["kind"],
            "description": sc["description"],
            "controls": sc.get("controls", []),
            "r13_primary_packages": primary,
            "r13_auxiliary_packages": aux,
            "bundle_screens": bundle_ids,
            "auxiliary_bundle_screens": aux_bundle_ids,
            "bundled_primary_packages": sorted({p for sid in bundle_ids for p in groups[sid]["primary_packages"]}),
            "bundled_secondary_packages": sorted({p for sid in bundle_ids for p in groups[sid]["secondary_packages"]}),
            "packages": packages,
            "totals": totals,
        })
    return out


def build_text_resolution(data: UiData):
    all_texts = []
    for pkg_name in sorted(data.bundle["packages"]):
        all_texts.extend(data.package_texts(pkg_name))
    kind_counts = Counter(t["kind"] for t in all_texts)
    scope_counts = Counter(t["scope"] for t in all_texts)
    keys_by_kind = defaultdict(set)
    for t in all_texts:
        if t["kind"] == "culture_invariant":
            keys_by_kind[t["kind"]].add(t["source_string"])
        else:
            keys_by_kind[t["kind"]].add(t["key"])
    unresolved = [
        {"package": None, "location": t["location"], "key": t["key"], "kind": t["kind"]}
        for t in all_texts if not t["resolved"]
    ]
    runtime = data.runtime_text_keys
    return {
        "languages": data.languages,
        "default_language": data.loc.get("default_language"),
        "localization_source": "data/localization/localization.json + analysis/text/localization_map.json",
        "static": {
            "sites": len(all_texts),
            "by_scope": dict(sorted(scope_counts.items())),
            "by_kind": dict(sorted(kind_counts.items())),
            "distinct_keys_by_kind": {
                k: sorted(v) for k, v in sorted(keys_by_kind.items())
            },
            "distinct_key_counts": {k: len(v) for k, v in sorted(keys_by_kind.items())},
            "string_table_keys_resolved": sum(
                1 for k in keys_by_kind["string_table"] if data.localized_key(k) and data.localized_key(k)["complete"]
            ),
            "resolved_sites": sum(1 for t in all_texts if t["resolved"]),
            "unresolved_sites": unresolved,
        },
        "runtime": {
            "keys": len(runtime),
            "string_table_keys": sum(1 for k in runtime if k["kind"] == "string_table"),
            "literal_keys": sum(1 for k in runtime if k["kind"] == "literal"),
            "resolved_keys": sum(1 for k in runtime if k["resolved"]),
        },
        "runtime_text_keys": runtime,
    }


def _nav_rule_record(data: UiData, rule):
    pkg = data.bundle["packages"].get(rule["package"], {})
    widgets = pkg.get("widgets", [])
    owner_path = None
    for w in widgets:
        if w.get("export_index") == rule.get("owner_export_index") and w.get("name") == rule.get("owner_widget"):
            owner_path = w["path"]
            break
    if owner_path is None:
        for w in widgets:
            if w.get("name") == rule.get("owner_widget"):
                owner_path = w["path"]
                break
    nav_path = None
    for w in widgets:
        nav = w.get("navigation")
        if nav and nav.get("export_index") == rule.get("navigation_export_index"):
            nav_path = w["path"]
            break
    out = dict(rule)
    out["owner_widget_path"] = owner_path
    out["navigation_export_widget_path"] = nav_path
    return out


def build_navigation(data: UiData):
    nav = data.nav
    rules = [_nav_rule_record(data, r) for r in nav["rules"]]
    rules.sort(key=lambda r: (r["package"], r.get("navigation_export_index", 0), r.get("owner_widget") or ""))
    edges = sorted(
        nav["explicit_edges"],
        key=lambda e: (e["package"], e.get("source") or "", e.get("bytecode_offset") or -1, e["direction"], e.get("owner_widget") or ""),
    )
    overrides = sorted(
        nav["runtime_overrides"],
        key=lambda e: (e["package"], e.get("bytecode_offset") or 0, e["direction"]),
    )
    by_direction = defaultdict(lambda: {"configured": 0, "unset": 0})
    for r in rules:
        for d in r["directions_configured"]:
            by_direction[d]["configured"] += 1
        for d in r["directions_unset"]:
            by_direction[d]["unset"] += 1
    focus_sources = Counter()
    focusable = 0
    total_widgets = 0
    explicit_false = 0
    nav_widgets = 0
    for pkg in data.bundle["packages"].values():
        for w in pkg["widgets"]:
            total_widgets += 1
            f = w["focus"]
            focus_sources[f["source"]] += 1
            if f["focusable"]:
                focusable += 1
            if w.get("navigation"):
                nav_widgets += 1
        explicit_false += pkg["counts"].get("explicit_focusable_false", 0)
    return {
        "summary": nav["summary"],
        "conventions": nav["conventions"],
        "directions_by_name": dict(sorted(by_direction.items())),
        "rules": rules,
        "explicit_edges": edges,
        "runtime_overrides": overrides,
        "diagnostics": nav["diagnostics"],
        "focus_policy": {
            "widgets_total": total_widgets,
            "focusable_widgets": focusable,
            "focus_source_counts": dict(sorted(focus_sources.items())),
            "explicit_focusable_false": explicit_false,
            "navigation_export_widgets": nav_widgets,
            "navigation_owner_count": nav["summary"]["navigation_owner_count"],
            "owners_with_rules": nav["summary"]["owners_with_rules"],
            "owners_without_properties": nav["summary"]["owners_without_properties"],
            "directions_configured": nav["summary"]["directions_configured"],
            "directions_unset": nav["summary"]["directions_unset"],
            "explicit_edges_total": nav["summary"]["explicit_edges_total"],
            "rules_by_kind": nav["summary"]["rules_by_kind"],
            "confidence": "serialized WidgetNavigation properties + runtime SetNavigationRuleExplicit calls recovered from cooked bytecode; remaining unset directions follow native UINavWidget defaults (not invented here).",
        },
    }


def build_native_functions(data: UiData):
    fn_doc = data.functions
    classes = []
    for name in sorted(fn_doc["classes"]):
        c = fn_doc["classes"][name]
        functions = []
        for fn in c.get("functions", []):
            s = fn.get("summary") or {}
            functions.append({
                "name": fn["name"],
                "exec_thunk_va": fn.get("exec_thunk_va"),
                "impl_va": fn.get("impl_va"),
                "analyzed_va": fn.get("analyzed_va"),
                "analyzed_via": fn.get("analyzed_via"),
                "analyzed_size": fn.get("analyzed_size"),
                "impl_resolved": fn.get("impl_resolved"),
                "named_calls": s.get("named_calls", []),
                "direct_call_targets": s.get("direct_call_targets", []),
                "field_offsets": s.get("field_offsets", []),
                "vtable_calls": s.get("vtable_calls", []),
                "strings": s.get("strings", []),
            })
        classes.append({
            "name": name,
            "category": c.get("category"),
            "module": c.get("module"),
            "parent": c.get("parent"),
            "parent_origin": c.get("parent_origin"),
            "inheritance_chain": c.get("inheritance_chain", []),
            "related_blueprints": c.get("related_blueprints", []),
            "related_data_assets": c.get("related_data_assets", []),
            "native_class": c.get("native_class"),
            "function_count": c.get("function_count"),
            "functions": functions,
        })
    return {
        "schema": fn_doc.get("schema"),
        "tool": fn_doc.get("tool"),
        "tool_version": fn_doc.get("tool_version"),
        "counts": fn_doc.get("counts"),
        "evidence_method": fn_doc.get("evidence_method"),
        "conventions": fn_doc.get("conventions"),
        "classes_included": len(classes),
        "classes": classes,
    }


def build_umg_bytecode(data: UiData):
    lift = data.lift
    packages = []
    for name in sorted(lift["packages"]):
        p = lift["packages"][name]
        s = p.get("summary", {})
        packages.append({
            "package": name,
            "file": p.get("file"),
            "functions": len(p.get("functions", [])),
            "expressions": (p.get("totals") or {}).get("expressions", 0),
            "statements": (p.get("totals") or {}).get("statements", 0),
            "function_names": [f["name"] for f in p.get("functions", [])],
            "summary": s,
        })
    beh = data.behavior
    beh_packages = []
    for name in sorted(beh["packages"]):
        p = beh["packages"][name]
        beh_packages.append({
            "package": name,
            "file": p.get("file"),
            "generated_class": p.get("generated_class"),
            "function_count": p.get("function_count"),
            "significant_handler_count": p.get("significant_handler_count"),
            "significant_handlers": [
                {"function": h["function"], "line_count": h.get("line_count", len(h.get("lines", [])))}
                for h in p.get("significant_handlers", [])
            ],
            "text_keys": p.get("text_keys", []),
            "urls": p.get("urls", []),
            "call_tags": p.get("call_tags", []),
            "object_refs": p.get("object_refs", []),
            "empty_bytecode_functions": p.get("empty_bytecode_functions", []),
        })
    return {
        "schema": lift.get("schema"),
        "generator": lift.get("generator"),
        "generator_version": lift.get("generator_version"),
        "provenance": lift.get("provenance"),
        "totals": lift.get("totals"),
        "packages": packages,
        "blueprint_behavior": {
            "schema": beh.get("schema"),
            "tool": beh.get("tool"),
            "tool_version": beh.get("tool_version"),
            "summary": beh.get("summary"),
            "urls": beh.get("urls", []),
            "runtime_navigation_overrides": beh.get("runtime_navigation_overrides", []),
            "packages": beh_packages,
        },
    }


def compute_asset_breakdown(data: UiData):
    by_status = Counter()
    by_kind = Counter()
    by_role_status = defaultdict(Counter)
    gaps = defaultdict(lambda: {"assets": [], "packages": [], "roles": Counter()})
    status_assets = defaultdict(list)
    for a in sorted(data.p53["assets"], key=lambda x: canon_package(x["package"])):
        res = data.artifact_for_p53(a)
        st = res["status"]
        by_status[st] += 1
        by_kind[res["artifact_kind"]] += 1
        for role in a["roles"]:
            by_role_status[role][st] += 1
        status_assets[st].append(a["asset_name"])
        gap = res["gap"]
        if gap:
            g = gaps[gap]
            g["assets"].append(a["asset_name"])
            g["packages"].append(canon_package(a["package"]))
            for role in a["roles"]:
                g["roles"][role] += 1
    gap_docs = []
    for gid in sorted(gaps):
        g = gaps[gid]
        gap_docs.append({
            "id": gid,
            "count": len(g["assets"]),
            "assets": sorted(g["assets"]),
            "packages": sorted(set(g["packages"])),
            "roles": dict(sorted(g["roles"].items())),
        })
    return {
        "by_status": dict(sorted(by_status.items())),
        "by_artifact_kind": dict(sorted(by_kind.items())),
        "by_role_status": {r: dict(sorted(c.items())) for r, c in sorted(by_role_status.items())},
        "status_assets": {s: sorted(v) for s, v in sorted(status_assets.items())},
        "gaps": gap_docs,
    }


def build_asset_resolution(data: UiData, breakdown):
    p53 = data.p53
    bundle = data.bundle
    summary = p53["summary"]
    return {
        "p53_source": "analysis/ui/inputs/p53/widget_assets_map_p53.json",
        "p53_tool": p53.get("tool"),
        "p53_version": p53.get("version"),
        "p53_summary": summary,
        "hash_method": p53.get("hash_method"),
        "bundle_runtime_assets": bundle["summary"].get("runtime_assets"),
        "bundle_reference_summary": bundle["reference_integrity"].get("summary"),
        "assets_total": len(p53["assets"]),
        "by_status": breakdown["by_status"],
        "by_artifact_kind": breakdown["by_artifact_kind"],
        "by_role_status": breakdown["by_role_status"],
        "gaps": breakdown["gaps"],
        "p53_gaps": p53.get("gaps", []),
        "p53_warnings_count": len(p53.get("warnings", [])),
        "p53_warnings_sample": p53.get("warnings", [])[:5],
        "unresolved_p53": p53.get("unresolved", []),
    }


def build_datasets(data: UiData):
    out = []
    for key in sorted(data.bundle["assets"]["external_datasets"]):
        rec = data.bundle["assets"]["external_datasets"][key]
        rel = rec["dataset_path"]
        idx_key = rel[len("analysis/gameplay/extracted/"):] if rel.startswith("analysis/gameplay/extracted/") else rel
        idx = data._extracted_index.get(idx_key)
        raw_bytes = (REPO / rel).read_bytes()
        file_sha = sha256_bytes(raw_bytes)
        canon_sha = canonical_json_sha256(raw_bytes)
        out.append({
            "dataset_asset": rec.get("dataset_asset"),
            "name": rec.get("name"),
            "class": rec.get("class"),
            "ue_path": canon_package(rec.get("ue_path", "")),
            "dataset_kind": rec.get("dataset_kind"),
            "dataset_path": rel,
            "dataset_sha256": rec.get("dataset_sha256"),
            "dataset_canonical_sha256": canon_sha,
            "dataset_file_sha256": file_sha,
            "dataset_hash_matches": canon_sha == rec.get("dataset_sha256"),
            "dataset_raw_file_matches_canonical": file_sha == canon_sha,
            "extracted_index": {
                "category": idx.get("category"),
                "record_count": idx.get("recordCount"),
                "bytes": idx.get("bytes"),
                "sha256": idx.get("sha256"),
            } if idx else None,
        })
    return out


def build_remaining_unknowns(data: UiData, breakdown, screens):
    out = []
    # 1) partial resolution-register items (behavior / layout semantics)
    for item in data.reg["r13_unknown_items"]:
        if item.get("status_after") == "partial":
            out.append({
                "id": item["id"],
                "category": "behavior",
                "status": "partial",
                "resolution_ref": item["id"],
                "summary": item.get("resolution") or item.get("status_before"),
                "remaining_gap": item.get("remaining_gap", ""),
                "next_probe": item.get("next_probe", ""),
            })
    # 2) asset gaps from breakdown
    for gap in breakdown["gaps"]:
        if gap["id"] == "media_player_runtime_source_binding":
            next_probe = "Capture runtime playback of the 4 MediaPlayer assets (MP_Boot_Fam, MP_Logo, MP_MainGame_Runskill, MP_EventScript) and the 2 kismet-only FileMediaSource movies (T_PRERENDER_*, etc.) to bind source media; MediaPlayer uassets store no FileMediaSource import."
        elif gap["id"] == "asset_payloads_without_committed_decoder":
            next_probe = "Decode Material/MaterialInstance shader parameter graphs, NiagaraSystem, PaperSprite and Class/SoftObject reference payloads with dedicated asset decoders; package paths and payload SHA-256 are committed in widget_assets_map.json."
        elif gap["id"] == "sound_cue_imports_only":
            next_probe = "Decode SoundCue import graphs (SoundNodeWavePlayer/Switch) to bind SoundCue assets to concrete SoundWave catalog entries."
        elif gap["id"] == "script_assets_kismet_only":
            next_probe = "Decode CBS_ScriptAsset payloads for the 6 kismet-only EventScript assets (CS_Battle_GameOver, CS_Battle_Pose, CS_Title_Continue, CS_Title_Exit, CS_Title_NewGame, CS_Title_Settings); CS_Menu_Exit is already committed as an external dataset."
        elif gap["id"] == "extracted_asset_without_ui_bundle_binding":
            next_probe = "Bind extracted texture assets without a UI runtime bundle entry (kismet-only textures / T2DArray_Choise_No / T2DArray_Choise_Yes) when the material/flipbook consumer decoder lands."
        elif gap["id"] == "video_not_in_ui_bundle":
            next_probe = "Bind kismet-only FileMediaSource movies into the UI runtime bundle when their consumer widgets are exercised at runtime."
        else:
            next_probe = "Inspect gap details in analysis/ui/widget_assets_map.json assets[].resolution."
        out.append({
            "id": "assets." + gap["id"] if not gap["id"].startswith("assets.") else gap["id"],
            "category": "asset",
            "status": "open_asset_gap",
            "summary": f"{gap['count']} asset(s) in gap '{gap['id']}'.",
            "gap_id": gap["id"],
            "count": gap["count"],
            "roles": gap["roles"],
            "assets": gap["assets"],
            "packages": gap["packages"],
            "next_probe": next_probe,
        })
    # 3) tips dataset text-key gap (gameplay data file)
    tips_counts = data.tips_data.get("counts", {})
    tip_entries = data.tips_data.get("data", {}).get("entries", [])
    out.append({
        "id": "text.tips_dataset_text_keys",
        "category": "data",
        "status": "partial",
        "summary": "data/gameplay/tips.json leaves all 17 DA_Tips TextKeys unresolved (TextTable=None) while the UI localization table resolves SYS_MEMO_*_TITLE/_TEXT entries; UI pager inputs are complete (17 entries, EntriesPerPage=18, ColumnCount=3 => 1 page vs r13 baseline constant 2).",
        "counts": tips_counts,
        "text_keys": [e.get("textKey") for e in tip_entries],
        "next_probe": "Re-extract DA_Tips TextKey resolution in the gameplay data task (x05) using SYS_MEMO_<id>_TITLE/_TEXT key mapping; UI pager should read 1 page for the 17 recovered entries.",
    })
    # 4) p53 warnings summary (decoder/package-hash notes)
    out.append({
        "id": "assets.p53_package_warnings",
        "category": "asset",
        "status": "documented_gap",
        "summary": f"p53 records {len(data.p53.get('warnings', []))} package-level warnings (materials/material instances, paper sprite, media players, script/data assets); payload hashes and reference sites are recorded, payload graphs are owned by other subsystems.",
        "count": len(data.p53.get("warnings", [])),
        "next_probe": "Track payload decoders in material/niagara/flipbook/event-script tasks; widget_assets_map.json keeps package hashes and reference sites for consumption.",
    })
    # 5) bundle screens without an r13 functional screen
    mapped = {sid for sc in screens for sid in sc["bundle_screens"]}
    unmapped = [g for g in build_bundle_groups(data) if g["id"] not in mapped]
    out.append({
        "id": "screens.bundle_groups_without_r13_screen",
        "category": "navigation",
        "status": "inferred_grouping",
        "summary": "UI runtime bundle groups without a dedicated r13 functional screen are preserved as bundle_screen_groups; they are composed surfaces of the shared gameplay/common shell rather than missing screens.",
        "groups": [g["id"] for g in unmapped],
        "packages": sorted({p for g in unmapped for p in g["packages"]}),
        "next_probe": "Confirm at runtime which r13 screen state composes bar_drink/result/search_mode/common_ui/fx_misc/engine_common overlays; no UMG control code was invented here.",
    })
    return out


def build_flow_doc(data: UiData) -> dict:
    provenance = data.prov.finalize()
    package_index = build_package_index(data)
    screens = build_screens(data, package_index)
    bundle_groups = build_bundle_groups(data)
    text_res = build_text_resolution(data)
    navigation = build_navigation(data)
    native_functions = build_native_functions(data)
    umg_bytecode = build_umg_bytecode(data)
    breakdown = compute_asset_breakdown(data)
    asset_res = build_asset_resolution(data, breakdown)
    datasets = build_datasets(data)
    urls = sorted(data.behavior.get("urls", []), key=lambda u: u["url"])

    hints = flow_screen_hints(screens)
    flows = []
    for i, f in enumerate(data.r13["flows"]):
        flows.append({
            "id": f"flow_{i + 1:02d}",
            "index": i,
            "trigger": f["trigger"],
            "result": f["result"],
            "evidence": f["evidence"],
            "status": f["status"],
            "trigger_screens": hints.get(i, []),
        })

    r13_items = data.reg["r13_unknown_items"]
    r17_items = data.reg["r17_resolutions"]
    status_after_counts = Counter(x["status_after"] for x in r13_items)
    remaining = build_remaining_unknowns(data, breakdown, screens)

    # Native evidence: full copy of committed native_ui_evidence.json contents.
    native_block = {}
    for key, value in data.native.items():
        if key == "schema":
            continue
        native_block[key] = value

    summary = {
        "r13_screens": len(screens),
        "r13_flows": len(flows),
        "bundle_screens": len(bundle_groups),
        "packages": len(package_index),
        "widgets": sum(p["counts"]["widgets"] for p in package_index),
        "text_sites": text_res["static"]["sites"],
        "text_sites_resolved": text_res["static"]["resolved_sites"],
        "text_distinct_keys": {
            k: len(v) for k, v in text_res["static"]["distinct_keys_by_kind"].items()
        },
        "runtime_text_keys": text_res["runtime"]["keys"],
        "runtime_text_keys_resolved": text_res["runtime"]["resolved_keys"],
        "asset_ref_sites": data.bundle["summary"]["reference_occurrences"],
        "p53_assets": len(data.p53["assets"]),
        "navigation_rules": len(navigation["rules"]),
        "navigation_edges": len(navigation["explicit_edges"]),
        "navigation_runtime_overrides": len(navigation["runtime_overrides"]),
        "native_classes": native_functions["classes_included"],
        "lift_packages": umg_bytecode["totals"]["packages"],
        "lift_functions": umg_bytecode["totals"]["functions"],
        "resolutions_r13": len(r13_items),
        "resolutions_r13_by_status_after": dict(sorted(status_after_counts.items())),
        "resolutions_r17": len(r17_items),
        "remaining_unknowns": len(remaining),
        "datasets": len(datasets),
        "urls": len(urls),
    }

    return {
        "schema": SCHEMA_FLOW,
        "generator": GENERATOR,
        "provenance": provenance,
        "summary": summary,
        "screens": screens,
        "bundle_screen_groups": bundle_groups,
        "package_index": package_index,
        "flows": flows,
        "text_resolution": text_res,
        "navigation": navigation,
        "native_evidence": native_block,
        "native_functions": native_functions,
        "umg_bytecode": umg_bytecode,
        "asset_resolution": asset_res,
        "datasets": datasets,
        "urls": urls,
        "resolutions": {
            "source": "analysis/ui/inputs/resolution_register.json",
            "r13_unknown_items": r13_items,
            "r17_resolutions": r17_items,
            "counts": {
                "r13_total": len(r13_items),
                "r13_by_status_after": dict(sorted(status_after_counts.items())),
                "r17_total": len(r17_items),
            },
        },
        "remaining_unknowns": remaining,
    }
