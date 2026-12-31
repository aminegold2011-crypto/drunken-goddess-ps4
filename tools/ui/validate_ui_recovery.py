#!/usr/bin/env python3
"""Validator for the p10 recovered UI/UMG deliverables.

Checks (all deterministic, stdlib-only except optional jsonschema):

  * the three JSON outputs parse and validate against schemas/ui/*.schema.json
    (Draft 2020-12 when ``jsonschema`` is installed, stdlib structural fallback
    otherwise);
  * coverage invariants: 101 packages / 1028 nodes / 279 assets / 381 asset
    reference records / 583 site bindings / 279 text sites / 35 runtime text
    keys / 14 navigation owners / 18 explicit edges / 19 r13 + 4 r17
    resolutions / 16 remaining unknowns, plus golden-vs-flow package
    membership and per-package layout SHA-256 digests;
  * evidence invariants for the r17 placeholders and native evidence blocks;
  * no absolute host paths in generated outputs;
  * byte determinism of the generator and the Markdown doc renderer
    (``--check``) and presence/shape of ``docs/ui/recovered_ui_flow.md``.

Output lines are ``PASS <id>: <detail>`` / ``FAIL <id>: <detail>`` followed by
``SELFTEST <passed>/<total> checks passed`` on success (exit 0) or a failure
summary (exit 1).

Usage:
  python tools/ui/validate_ui_recovery.py
  python tools/ui/validate_ui_recovery.py --no-subprocess
  python tools/ui/validate_ui_recovery.py --root <repo-root>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

FLOW_REL = "analysis/ui/recovered_ui_flow.json"
MAP_REL = "analysis/ui/widget_assets_map.json"
GOLDEN_REL = "tests/ui/goldens/screen_trees.json"
REGISTER_REL = "analysis/ui/inputs/resolution_register.json"
DOC_REL = "docs/ui/recovered_ui_flow.md"
SCHEMA_FLOW_REL = "schemas/ui/recovered_ui_flow.schema.json"
SCHEMA_MAP_REL = "schemas/ui/widget_assets_map.schema.json"
SCHEMA_GOLDEN_REL = "schemas/ui/screen_tree_golden.schema.json"

EXPECTED_R13_IDS = (
    "nav.rules_not_serialized",
    "nav.focus_order_policy",
    "layout.game_menu_quit_dialogue_incomplete",
    "flow.game_over_choice_runtime_created",
    "flow.game_menu_bindings_unresolved",
    "flow.confirm_dialog_reuse",
    "flow.settings_option_domains",
    "flow.settings_confirm_apply_semantics",
    "flow.challenge_options_unresolved",
    "flow.social_urls_unresolved",
    "flow.ending_trigger_unresolved",
    "flow.tips_entry_unresolved",
    "flow.comic_skip_semantics",
    "layout.native_rooted_overkill_bonus",
    "layout.runtime_text_overrides",
    "text.runtime_only_keys",
    "flow.difficulty_default_selection",
    "flow.modal_back_policy",
    "flow.level_screen_grouping_inferred",
)
EXPECTED_R17_IDS = (
    "WB_OverkillBonus",
    "WB_Choise/HandCheckButton",
    "deck_bonus_plus28",
    "r17_U10_fam_overkill_predicate",
)
RESOLVED_STATUSES = {
    "resolved_dataset",
    "resolved_font",
    "resolved_paper_sprite_texture",
    "resolved_sound_wave",
    "resolved_texture",
    "resolved_texture_array",
    "resolved_video",
    "resolved_widget_layout",
}
DOC_REQUIRED_HEADINGS = (
    "## Deliverables and reproduction",
    "## Screen graph",
    "## Widget packages, behavior and animations",
    "## Native widget classes and recovered behavior",
    "## Navigation rules",
    "## Text formatting and localization",
    "## r13 19 unknown item resolutions",
    "## r17 placeholder resolutions (4)",
    "## Widget-to-asset map",
    "## Remaining unknowns (16)",
    "## Validation and byte determinism",
)


def load_json(root: Path, rel: str):
    return json.loads((root / rel).read_text(encoding="utf-8"))


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate_schema(instance, schema: dict) -> tuple[bool, str]:
    """Validate against Draft 2020-12 when jsonschema is available."""
    try:
        from jsonschema import Draft202012Validator  # type: ignore
    except Exception:  # noqa: BLE001 - optional dependency
        required = schema.get("required")
        if isinstance(required, list) and isinstance(instance, dict):
            missing = [k for k in required if k not in instance]
            if missing:
                return False, f"stdlib fallback: missing top-level keys {missing[:5]}"
        if not isinstance(schema, dict) or not schema.get("$schema"):
            return False, "stdlib fallback: schema missing $schema"
        return True, "stdlib structural fallback (jsonschema not installed)"
    errs = sorted(
        Draft202012Validator(schema).iter_errors(instance),
        key=lambda e: [str(p) for p in e.absolute_path],
    )
    if errs:
        first = errs[0]
        path = "/".join(str(p) for p in first.absolute_path)
        return False, f"{len(errs)} schema error(s); first at {path or '<root>'}: {first.message[:160]}"
    return True, "Draft 2020-12 schema OK"


def run_structural_checks(root: Path) -> list[tuple[bool, str, str]]:
    checks: list[tuple[bool, str, str]] = []

    def add(ok: bool, cid: str, msg: str = "") -> None:
        checks.append((bool(ok), cid, msg))

    # ---- existence / parsing -------------------------------------------
    required_files = [
        FLOW_REL, MAP_REL, GOLDEN_REL, REGISTER_REL, DOC_REL,
        SCHEMA_FLOW_REL, SCHEMA_MAP_REL, SCHEMA_GOLDEN_REL,
    ]
    missing = [rel for rel in required_files if not (root / rel).is_file()]
    add(not missing, "files-exist", "all 8 deliverables present" if not missing else f"missing: {missing}")
    if missing:
        return checks
    try:
        flow = load_json(root, FLOW_REL)
        wmap = load_json(root, MAP_REL)
        golden = load_json(root, GOLDEN_REL)
        register = load_json(root, REGISTER_REL)
        raw_texts = {
            rel: (root / rel).read_text(encoding="utf-8")
            for rel in (FLOW_REL, MAP_REL, GOLDEN_REL)
        }
    except Exception as exc:  # noqa: BLE001
        add(False, "json-parse", f"{type(exc).__name__}: {exc}")
        return checks
    add(True, "json-parse", "flow/map/golden/register parse as UTF-8 JSON")

    # ---- schema validation ---------------------------------------------
    for cid, instance, schema_rel in (
        ("schema-flow", flow, SCHEMA_FLOW_REL),
        ("schema-map", wmap, SCHEMA_MAP_REL),
        ("schema-golden", golden, SCHEMA_GOLDEN_REL),
    ):
        ok, detail = validate_schema(instance, load_json(root, schema_rel))
        add(ok, cid, detail)

    add(flow.get("schema") == "dgps4.recovered_ui_flow/1",
        "schema-id-flow", str(flow.get("schema")))
    add(wmap.get("schema") == "dgps4.widget_assets_map/1",
        "schema-id-map", str(wmap.get("schema")))
    add(golden.get("schema") == "dgps4.screen_tree_golden/1",
        "schema-id-golden", str(golden.get("schema")))

    # ---- provenance ----------------------------------------------------
    digests = {
        flow.get("provenance", {}).get("input_digest_sha256"),
        wmap.get("provenance", {}).get("input_digest_sha256"),
        golden.get("provenance", {}).get("input_digest_sha256"),
    }
    entries = flow.get("provenance", {}).get("entries", [])
    prov_ok = (
        len(digests) == 1 and bool(next(iter(digests)))
        and flow.get("provenance", {}).get("input_count") == 31
        and wmap.get("provenance", {}).get("input_count") == 31
        and golden.get("provenance", {}).get("input_count") == 31
        and len(entries) == 31
        and all(re.fullmatch(r"[0-9a-f]{64}", e.get("sha256", "")) for e in entries)
    )
    add(prov_ok, "provenance-consistent",
        f"digest={next(iter(digests))} entries={len(entries)}")

    fs = flow["summary"]
    ms = wmap["summary"]
    gs = golden["summary"]

    # ---- package / node coverage ---------------------------------------
    packages = wmap["packages"]
    pkg_names = [p["package"] for p in packages]
    pkg_index = flow.get("package_index", [])
    add(
        len(packages) == 101 and len(set(pkg_names)) == 101
        and ms["packages"] == 101 and fs["packages"] == 101
        and gs["packages"] == 101 and len(pkg_index) == 101,
        "packages-101",
        f"map={len(packages)} index={len(pkg_index)}",
    )
    node_paths_by_pkg = {p["package"]: [n["path"] for n in p["nodes"]] for p in packages}
    node_total = sum(len(p["nodes"]) for p in packages)
    unique_nodes = sum(len(set(v)) for v in node_paths_by_pkg.values())
    add(
        node_total == 1028 and unique_nodes == 1028
        and ms["nodes"] == 1028 and gs["nodes"] == 1028 and fs["widgets"] == 1028,
        "nodes-1028",
        f"total={node_total} unique={unique_nodes}",
    )

    tree_errors: list[str] = []
    for p in packages:
        nodes = p["nodes"]
        paths = set(node_paths_by_pkg[p["package"]])
        if len(paths) != len(nodes):
            tree_errors.append(f"{p['package']}: duplicate node path")
        c = p["counts"]
        if c["widgets"] != len(nodes):
            tree_errors.append(f"{p['package']}: counts.widgets {c['widgets']} != {len(nodes)}")
        if c["widget_slots"] != sum(n["child_count"] for n in nodes):
            tree_errors.append(f"{p['package']}: widget_slots mismatch")
        roots = [n for n in nodes if n["parent"] is None]
        if nodes and (len(roots) != 1 or roots[0]["path"] != p["root_widget"]):
            tree_errors.append(f"{p['package']}: root mismatch")
        for n in nodes:
            if not all(n.get(k) is not None for k in ("node_id", "path", "class", "focus")):
                tree_errors.append(f"{p['package']}:{n.get('path')}: missing core field")
            if n["parent"] is not None and n["parent"] not in paths:
                tree_errors.append(f"{p['package']}:{n['path']}: parent missing")
            if len(n["children"]) != n["child_count"]:
                tree_errors.append(f"{p['package']}:{n['path']}: child_count mismatch")
            for ch in n["children"]:
                if ch not in paths:
                    tree_errors.append(f"{p['package']}:{n['path']}: child missing {ch}")
    add(not tree_errors, "node-trees-consistent",
        "101 package trees consistent" if not tree_errors else "; ".join(tree_errors[:5]))

    layout_errors: list[str] = []
    for p in packages:
        lp = root / p["layout_file"]
        if not lp.is_file():
            layout_errors.append(f"{p['package']}: missing layout file")
        elif sha256_file(lp) != p["layout_sha256"]:
            layout_errors.append(f"{p['package']}: layout sha256 mismatch")
    add(not layout_errors, "layout-sha256",
        "101 layout digests match" if not layout_errors else "; ".join(layout_errors[:5]))

    index_names = {p["package"] for p in pkg_index}
    add(index_names == set(pkg_names), "package-index-complete",
        f"index={len(index_names)} map={len(set(pkg_names))}")

    # ---- screens / bundle groups / goldens -----------------------------
    screens = flow["screens"]
    flows = flow["flows"]
    groups = flow["bundle_screen_groups"]
    screen_ids = [s["id"] for s in screens]
    group_ids = [g["id"] for g in groups]
    add(len(screens) == 18 and len(set(screen_ids)) == 18 and fs["r13_screens"] == 18,
        "screens-18", f"screens={len(screens)}")
    add(len(flows) == 37 and len({f['id'] for f in flows}) == 37 and fs["r13_flows"] == 37,
        "flows-37", f"flows={len(flows)}")
    add(len(groups) == 17 and len(set(group_ids)) == 17 and fs["bundle_screens"] == 17
        and gs["bundle_screens"] == 17,
        "bundle-groups-17", f"groups={len(groups)}")

    flow_errors: list[str] = []
    for s in screens:
        pkgs = set(s.get("packages", []))
        if s.get("kind") not in ("root", "modal", "overlay"):
            flow_errors.append(f"screen {s['id']}: bad kind {s.get('kind')}")
        if not s.get("description"):
            flow_errors.append(f"screen {s['id']}: empty description")
        if not set(s.get("bundle_screens", [])) <= set(group_ids):
            flow_errors.append(f"screen {s['id']}: unknown bundle screen")
        if not set(s.get("bundled_primary_packages", [])) <= pkgs:
            flow_errors.append(f"screen {s['id']}: primary package not in packages")
        if not set(s.get("bundled_secondary_packages", [])) <= pkgs:
            flow_errors.append(f"screen {s['id']}: secondary package not in packages")
        if not (s["bundled_primary_packages"] or s["bundled_secondary_packages"]):
            flow_errors.append(f"screen {s['id']}: no bundled packages")
    for fl in flows:
        if not fl.get("trigger") or not fl.get("result") or not fl.get("evidence"):
            flow_errors.append(f"{fl['id']}: empty trigger/result/evidence")
        if not set(fl.get("trigger_screens", [])) <= set(screen_ids):
            flow_errors.append(f"{fl['id']}: unknown trigger screen")
    for g in groups:
        if g.get("empty") and g.get("packages"):
            flow_errors.append(f"group {g['id']}: marked empty but has packages")
        if not g.get("empty") and not (g.get("primary_packages") or g.get("secondary_packages")):
            flow_errors.append(f"group {g['id']}: non-empty group without packages")
    add(not flow_errors, "screen-flow-consistency",
        "18 screens / 37 flows / 17 groups consistent" if not flow_errors else "; ".join(flow_errors[:6]))

    golden_errors: list[str] = []
    if [s["id"] for s in golden["r13_screens"]] != screen_ids:
        golden_errors.append("golden r13 screen ids differ from flow screens")
    if [g["id"] for g in golden["bundle_screens"]] != group_ids:
        golden_errors.append("golden bundle group ids differ from flow groups")
    map_by_pkg = {p["package"]: p for p in packages}
    for fg, gg in zip(groups, golden["bundle_screens"]):
        if fg["primary_packages"] != gg["primary_packages"] or fg["secondary_packages"] != gg["secondary_packages"]:
            golden_errors.append(f"{fg['id']}: primary/secondary mismatch")
        if fg["packages"] != [x["package"] for x in gg["packages"]]:
            golden_errors.append(f"{fg['id']}: package list mismatch")
        if fg["empty"] != gg["empty"]:
            golden_errors.append(f"{fg['id']}: empty flag mismatch")
        for gp in gg["packages"]:
            mp = map_by_pkg.get(gp["package"])
            if mp is None:
                golden_errors.append(f"{fg['id']}: unknown package {gp['package']}")
                continue
            if gp["counts"] != mp["counts"]:
                golden_errors.append(f"{gp['package']}: golden counts mismatch")
            if gp["layout_sha256"] != mp["layout_sha256"]:
                golden_errors.append(f"{gp['package']}: golden layout sha mismatch")
    add(not golden_errors, "golden-consistent",
        "golden matches flow groups and map counts" if not golden_errors else "; ".join(golden_errors[:6]))

    # ---- text / localization -------------------------------------------
    tr = flow["text_resolution"]
    st = tr["static"]
    rt = tr["runtime_text_keys"]
    text_errors: list[str] = []
    if not (fs["text_sites"] == 279 and fs["text_sites_resolved"] == 279 == st["resolved_sites"] == st["sites"]):
        text_errors.append("static text site totals")
    if st["unresolved_sites"] != []:
        text_errors.append("unresolved static text sites present")
    if sum(st["by_scope"].values()) != 279 or st["by_scope"].get("widget") != ms["text_sites_widget"] or st["by_scope"].get("default") != ms["text_sites_default"]:
        text_errors.append("static by_scope mismatch")
    if sum(st["by_kind"].values()) != 279:
        text_errors.append("static by_kind sum")
    if st["distinct_key_counts"] != ms["distinct_text_keys"]:
        text_errors.append("distinct key counts differ from map summary")
    if st["string_table_keys_resolved"] != st["distinct_key_counts"].get("string_table"):
        text_errors.append("string_table_keys_resolved mismatch")
    if len(rt) != 35 or fs["runtime_text_keys"] != 35 or tr["runtime"].get("keys") != 35:
        text_errors.append("runtime key count")
    if sum(1 for k in rt if k.get("resolved") is True) != 35 or tr["runtime"].get("resolved_keys") != 35:
        text_errors.append("runtime keys not all resolved")
    kinds = Counter(k.get("kind") for k in rt)
    if kinds != Counter({"literal": 14, "string_table": 21}):
        text_errors.append(f"runtime kinds {dict(kinds)}")
    for k in rt:
        if k.get("kind") == "literal" and not k.get("source_string"):
            text_errors.append(f"{k.get('key')}: literal without source_string")
        if k.get("kind") == "string_table":
            loc = k.get("localized")
            if not isinstance(loc, dict) or not loc.get("en"):
                text_errors.append(f"{k.get('key')}: string table without localized.en")
            if not k.get("table"):
                text_errors.append(f"{k.get('key')}: string table without table")
        if not (k.get("references") or []):
            text_errors.append(f"{k.get('key')}: no bytecode references")
    if len(tr["languages"]) != 15 or tr.get("default_language") != "en":
        text_errors.append("language metadata")
    add(not text_errors, "text-resolution", "279 static sites + 35 runtime keys resolved" if not text_errors else "; ".join(text_errors[:6]))

    # ---- navigation ----------------------------------------------------
    nav = flow["navigation"]
    ns = nav["summary"]
    nav_errors: list[str] = []
    if len(nav["rules"]) != 14 or ns["navigation_owner_count"] != 14:
        nav_errors.append("navigation rules != 14")
    if len(nav["explicit_edges"]) != 18 or ns["explicit_edges_total"] != 18:
        nav_errors.append("explicit edges != 18")
    if len(nav["runtime_overrides"]) != 5 or ns["runtime_override_calls"] != 5 or fs["navigation_runtime_overrides"] != 5:
        nav_errors.append("runtime overrides != 5")
    conf = sum(len(r.get("directions_configured") or {}) for r in nav["rules"])
    unset = sum(len(r.get("directions_unset") or []) for r in nav["rules"])
    if conf != 22 or unset != 34 or ns["directions_configured"] != conf or ns["directions_unset"] != unset:
        nav_errors.append(f"direction totals configured={conf} unset={unset}")
    kinds_nav = Counter()
    for r in nav["rules"]:
        if not r.get("package") or not r.get("owner_widget_path") or not r.get("owner_class"):
            nav_errors.append(f"rule {r.get('package')}: missing owner")
        for _d, v in (r.get("directions_configured") or {}).items():
            kinds_nav[v.get("rule")] += 1
            if v.get("rule") in ("Explicit", "Custom") and not v.get("target_widget"):
                nav_errors.append(f"rule {r.get('package')}: {v.get('rule')} without target")
    if dict(kinds_nav) != ns["rules_by_kind"]:
        nav_errors.append(f"rules_by_kind mismatch {dict(kinds_nav)}")
    ser = sum(1 for e in nav["explicit_edges"] if e.get("source") == "serialized WidgetNavigation")
    run = sum(1 for e in nav["explicit_edges"] if e.get("source") == "runtime SetNavigationRuleExplicit")
    if (ser, run) != (13, 5) or ns["explicit_edges_serialized"] != 13 or ns["explicit_edges_runtime"] != 5:
        nav_errors.append(f"edge sources serialized={ser} runtime={run}")
    for e in nav["explicit_edges"]:
        if not e.get("package") or not e.get("owner_widget") or e.get("direction") not in ("Left", "Right", "Up", "Down"):
            nav_errors.append("edge missing package/owner/direction")
        if not (e.get("target_widget") or e.get("target_expr")):
            nav_errors.append(f"edge {e.get('package')}: missing target")
    for o in nav["runtime_overrides"]:
        if not o.get("package") or not o.get("function") or not o.get("raw_line"):
            nav_errors.append("runtime override missing fields")
    add(not nav_errors, "navigation-rules",
        "14 owners / 22 configured / 34 unset / 18 edges / 5 runtime overrides" if not nav_errors else "; ".join(nav_errors[:6]))

    # ---- resolutions ---------------------------------------------------
    r13 = register["r13_unknown_items"]
    r17 = register["r17_resolutions"]
    res = flow["resolutions"]
    res_errors: list[str] = []
    if len(r13) != 19 or len(r17) != 4:
        res_errors.append(f"register counts r13={len(r13)} r17={len(r17)}")
    if [x["id"] for x in r13] != list(EXPECTED_R13_IDS):
        res_errors.append("r13 ids differ from expected registry order")
    if [x["id"] for x in r17] != list(EXPECTED_R17_IDS):
        res_errors.append("r17 ids differ from expected placeholders")
    if res.get("r13_unknown_items") != r13 or res.get("r17_resolutions") != r17:
        res_errors.append("flow.resolutions does not mirror register")
    statuses = Counter(x.get("status_after") for x in r13)
    if dict(statuses) != {"resolved": 11, "resolved_data_only": 1, "partial": 7}:
        res_errors.append(f"r13 statuses {dict(statuses)}")
    if fs["resolutions_r13_by_status_after"] != dict(statuses) or res["counts"].get("r13_total") != 19 or res["counts"].get("r17_total") != 4:
        res_errors.append("resolution count summary mismatch")
    for x in r13:
        for k in ("id", "category", "status_before", "status_after", "resolution"):
            if not x.get(k):
                res_errors.append(f"{x.get('id')}: empty {k}")
        if not isinstance(x.get("evidence"), list) or not x["evidence"]:
            res_errors.append(f"{x.get('id')}: empty evidence")
        if x.get("status_after") == "partial" and not (x.get("remaining_gap") and x.get("next_probe")):
            res_errors.append(f"{x.get('id')}: partial without gap/next_probe")
        if x.get("status_after") not in ("resolved", "resolved_data_only", "partial"):
            res_errors.append(f"{x.get('id')}: unexpected status {x.get('status_after')}")
    for x in r17:
        for k in ("id", "status_before", "status_after", "resolution"):
            if not x.get(k):
                res_errors.append(f"r17 {x.get('id')}: empty {k}")
        if not isinstance(x.get("evidence"), list) or not x["evidence"]:
            res_errors.append(f"r17 {x.get('id')}: empty evidence")
        if not x.get("status_after", "").startswith("resolved"):
            res_errors.append(f"r17 {x.get('id')}: not resolved: {x.get('status_after')}")
    add(not res_errors, "resolutions-register",
        "19 r13 (11 resolved, 1 data-only, 7 partial with gaps+probes) + 4 r17 resolved"
        if not res_errors else "; ".join(res_errors[:6]))

    unknowns = flow["remaining_unknowns"]
    unk_errors = [
        f"{u.get('id')}: missing field" for u in unknowns
        if not all(u.get(k) for k in ("id", "category", "status", "summary", "next_probe"))
    ]
    allowed_unknown_status = {"partial", "documented_gap", "open_asset_gap", "inferred_grouping"}
    if any(u.get("status") not in allowed_unknown_status for u in unknowns):
        unk_errors.append("unexpected unknown status")
    if len(unknowns) != 16 or fs["remaining_unknowns"] != 16 or len({u["id"] for u in unknowns}) != 16:
        unk_errors.append(f"count={len(unknowns)}")
    add(not unk_errors, "remaining-unknowns",
        "16 explicit unknowns with next probes" if not unk_errors else "; ".join(unk_errors[:6]))

    # ---- r17 native evidence -------------------------------------------
    ne = flow["native_evidence"]
    ev_errors: list[str] = []
    for key in ("comic_skip", "difficulty", "game_menu", "tips", "deck_bonus_calc", "overkill_bonus",
                "handcheck_button", "fam_overkill", "setting_viewmodel", "status_check_button",
                "level_round_banner"):
        if not ne.get(key):
            ev_errors.append(f"missing native evidence block {key}")
    if ne.get("deck_bonus_calc", {}).get("impl_va") != "0x144decde0":
        ev_errors.append("deck bonus impl_va")
    if ne.get("deck_bonus_calc", {}).get("symbol") != "BCS_MainGameSubsystem::CalcDrinkDeckBonus":
        ev_errors.append("deck bonus symbol")
    if ne.get("deck_bonus_calc", {}).get("umg_consumer", {}).get("package") != "WB_MainGame_DrinkDeckBonus":
        ev_errors.append("deck bonus UMG consumer")
    if ne.get("overkill_bonus", {}).get("text_key") != "SYS_05BTN_ING_070":
        ev_errors.append("overkill bonus text key")
    if ne.get("overkill_bonus", {}).get("text_en") != "Overkill Bonus":
        ev_errors.append("overkill bonus en text")
    if ne.get("handcheck_button", {}).get("status") != "resolved_real_package":
        ev_errors.append("handcheck status")
    if not ne.get("handcheck_button", {}).get("package", "").endswith("WB_MainGame_HandCheckButton"):
        ev_errors.append("handcheck package")
    if ne.get("fam_overkill", {}).get("impl_va") != "0x144df26b0":
        ev_errors.append("fam overkill impl_va")
    add(not ev_errors, "native-evidence",
        "r17/native evidence blocks present with recovered addresses" if not ev_errors else "; ".join(ev_errors[:6]))

    nf = flow["native_functions"]
    nf_errors: list[str] = []
    if len(nf["classes"]) != 123 or nf["counts"]["selected_classes"] != 123 or fs["native_classes"] != 123:
        nf_errors.append("native class count")
    if nf["counts"]["functions_total"] != 497 or sum(c.get("function_count", len(c.get("functions", []))) for c in nf["classes"]) != 497:
        nf_errors.append("native function total")
    if nf["counts"]["decode_problems"] != 0:
        nf_errors.append("decode problems present")
    add(not nf_errors, "native-functions",
        "123 classes / 497 functions indexed" if not nf_errors else "; ".join(nf_errors[:6]))

    # ---- UMG lift ------------------------------------------------------
    umg = flow["umg_bytecode"]
    ut = umg["totals"]
    umg_ok = (
        umg.get("schema") == "dgps4.umg_bytecode_lift/1"
        and ut == {"expressions": 4616, "functions": 451, "packages": 101, "statements": 4165}
        and len(umg.get("packages", [])) == 101
        and fs["lift_packages"] == 101 and fs["lift_functions"] == 451
    )
    add(umg_ok, "umg-bytecode-lift",
        f"packages={ut.get('packages')} functions={ut.get('functions')} expressions={ut.get('expressions')}")

    # ---- iconography: URLs / datasets ----------------------------------
    url_errors = []
    urls = flow.get("urls", [])
    if len(urls) != 4 or fs["urls"] != 4:
        url_errors.append(f"url count {len(urls)}")
    for u in urls:
        if not str(u.get("url", "")).startswith("https://") or not u.get("references"):
            url_errors.append(f"bad url entry {u.get('url')}")
    datasets = flow.get("datasets", [])
    if len(datasets) != 9 or fs["datasets"] != 9:
        url_errors.append(f"dataset count {len(datasets)}")
    for d in datasets:
        if not all(d.get(k) for k in ("name", "class", "ue_path", "dataset_path", "dataset_file_sha256")):
            url_errors.append(f"dataset {d.get('name')} missing fields")
    add(not url_errors, "urls-and-datasets",
        "4 external URLs and 9 external datasets bound" if not url_errors else "; ".join(url_errors[:6]))

    # ---- widget-asset map ----------------------------------------------
    ar = flow["asset_resolution"]
    assets = wmap["assets"]
    bindings = wmap["site_bindings"]
    asset_errors: list[str] = []
    if len(assets) != 279 or ms["assets"] != 279 or fs["p53_assets"] != 279:
        asset_errors.append(f"asset count {len(assets)}")
    if len({a["package"] for a in assets}) != 279:
        asset_errors.append("duplicate asset package")
    status_counter = Counter(a["resolution"]["status"] for a in assets)
    if dict(status_counter) != ms["assets_by_status"] or dict(status_counter) != ar["by_status"]:
        asset_errors.append("asset status counts mismatch")
    if sum(ms["assets_by_status"].values()) != 279 or sum(ar["by_artifact_kind"].values()) != 279:
        asset_errors.append("asset breakdown sums")
    if len(bindings) != 583 or ms["site_bindings"] != 583 or fs["asset_ref_sites"] != 583:
        asset_errors.append(f"site bindings {len(bindings)}")
    if sum(ms["site_bindings_by_status"].values()) != 583 or sum(ms["site_bindings_by_scope"].values()) != 583:
        asset_errors.append("site binding breakdown sums")
    if dict(Counter(b["binding_status"] for b in bindings)) != ms["site_bindings_by_status"]:
        asset_errors.append("site binding status counts mismatch")
    if dict(Counter(b["scope"] for b in bindings)) != ms["site_bindings_by_scope"]:
        asset_errors.append("site binding scope counts mismatch")
    ref_total = sum(len(p["asset_refs"]) for p in packages)
    if ref_total != 381 or ms["asset_ref_records"] != 381 or ar["bundle_reference_summary"]["asset_ref_entries"] != 381:
        asset_errors.append(f"asset ref records {ref_total}")
    if sum(len(p["site_bindings"]) for p in packages) != 583:
        asset_errors.append("package site_bindings sum")
    ref_ids = {r["ref_id"] for p in packages for r in p["asset_refs"]}
    if len(ref_ids) != 381:
        asset_errors.append(f"distinct ref_id {len(ref_ids)}")
    for b in bindings:
        if not all(b.get(k) for k in ("binding_status", "canonical_path", "package", "site", "ref_id", "ref_kind")):
            asset_errors.append(f"binding missing fields {b.get('ref_id')}")
            break
        if b["ref_id"] not in ref_ids:
            asset_errors.append(f"binding ref_id unknown {b['ref_id']}")
            break
    node_bindings = sum(len(n["asset_bindings"]) for p in packages for n in p["nodes"])
    if node_bindings != 435 or ms["site_bindings_by_scope"].get("widget") != 435:
        asset_errors.append(f"node bindings {node_bindings}")
    for p in packages:
        for n in p["nodes"]:
            for b in n["asset_bindings"]:
                if not all(b.get(k) for k in ("binding_status", "canonical_path", "site", "ref_kind")):
                    asset_errors.append(f"node binding missing fields {p['package']}:{n['path']}")
                    break
    if not any(len(p["nodes"]) >= 1 and any(n["asset_bindings"] for n in p["nodes"]) for p in packages):
        asset_errors.append("no widget node has asset bindings")
    add(not asset_errors, "widget-asset-map",
        "279 assets / 381 refs / 583 bindings / 435 node bindings consistent"
        if not asset_errors else "; ".join(asset_errors[:6]))

    gap_errors: list[str] = []
    gaps = wmap.get("gaps", [])
    asset_names = {a["asset_name"] for a in assets} | {a["package"].rsplit("/", 1)[-1] for a in assets}
    unknown_by_id = {u["id"]: u for u in unknowns}
    if len(gaps) != 6 or len(wmap.get("p53_gaps", [])) != 3:
        gap_errors.append(f"gap counts map={len(gaps)} p53={len(wmap.get('p53_gaps', []))}")
    for g in gaps:
        if g["count"] != len(g.get("assets", [])):
            gap_errors.append(f"{g['id']}: count mismatch")
        if any(x not in asset_names for x in g.get("assets", [])):
            gap_errors.append(f"{g['id']}: unknown asset")
        gap_unknown = unknown_by_id.get("assets." + g["id"])
        if gap_unknown is None:
            gap_errors.append(f"{g['id']}: missing remaining_unknowns assets.{g['id']}")
        elif not gap_unknown.get("next_probe"):
            gap_errors.append(f"{g['id']}: remaining unknown without next_probe")
        elif not g.get("assets") or not g.get("packages"):
            gap_errors.append(f"{g['id']}: empty assets/packages")
    unresolved = [a for a in assets if a["resolution"]["status"] not in RESOLVED_STATUSES]
    gap_ids = {g["id"] for g in gaps} | {g.get("id") for g in wmap.get("p53_gaps", [])}
    if not all(a["resolution"].get("gap") for a in unresolved):
        gap_errors.append("unresolved asset missing gap")
    bad_gap_refs = sorted({a["resolution"].get("gap") for a in unresolved} - gap_ids)
    if bad_gap_refs:
        gap_errors.append(f"unresolved asset unknown gap ids {bad_gap_refs}")
    if len(unresolved) != 43:
        gap_errors.append(f"non-resolved asset count {len(unresolved)}")
    add(not gap_errors, "asset-gaps",
        "6 map gaps + 3 p53 gaps + 43 non-bound assets documented with probes"
        if not gap_errors else "; ".join(gap_errors[:6]))

    # ---- no absolute host paths ----------------------------------------
    host_re = re.compile(r"(?<![A-Za-z0-9_:])[A-Za-z]:[\\/]|/Users/|/home/|\\\\Users\\\\")
    host_hits: list[str] = []
    for rel, text in raw_texts.items():
        for m in host_re.finditer(text):
            start = max(0, m.start() - 24)
            host_hits.append(f"{rel}:...{text[start:m.end() + 24]}...")
            break
    add(not host_hits, "no-absolute-host-paths",
        "no drive-letter or home paths in JSON outputs" if not host_hits else "; ".join(host_hits))

    # ---- Markdown document ---------------------------------------------
    doc_text = (root / DOC_REL).read_text(encoding="utf-8")
    doc_errors = []
    if len(doc_text.encode("utf-8")) < 100_000:
        doc_errors.append("doc shorter than 100 KB")
    for heading in DOC_REQUIRED_HEADINGS:
        if heading not in doc_text:
            doc_errors.append(f"missing heading {heading!r}")
    size_needles = tuple(
        f"{len((root / rel).read_bytes()):,}" for rel in (FLOW_REL, MAP_REL, GOLDEN_REL)
    )
    for needle in (
        "0x144decde0", "0x144df26b0", "SYS_05BTN_ING_070", "WB_MainGame_HandCheckButton",
        "279", "583", "1028",
    ) + size_needles:
        if needle not in doc_text:
            doc_errors.append(f"missing expected fact {needle!r}")
    if "TODO" in doc_text or "TBD" in doc_text:
        doc_errors.append("placeholder TODO/TBD in doc")
    add(not doc_errors, "doc-complete",
        f"docs/ui/recovered_ui_flow.md {len(doc_text.encode('utf-8')):,} bytes, 11 sections"
        if not doc_errors else "; ".join(doc_errors[:6]))

    return checks


def run_determinism_checks(root: Path) -> list[tuple[bool, str, str]]:
    checks: list[tuple[bool, str, str]] = []
    for cid, tool in (
        ("determinism-build", "tools/ui/build_recovered_ui_flow.py"),
        ("determinism-doc", "tools/ui/render_recovered_ui_flow_doc.py"),
    ):
        proc = subprocess.run(
            [sys.executable, str(root / tool), "--check"],
            cwd=str(root), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace", check=False,
        )
        out = proc.stdout.strip()
        lines = out.splitlines()
        ok = proc.returncode == 0 and "MISMATCH" not in out and "MISSING" not in out
        if tool.endswith("build_recovered_ui_flow.py"):
            ok = ok and sum(1 for ln in lines if ln.startswith("OK ")) == 3
        checks.append((ok, cid, (lines[-1] if lines else f"exit {proc.returncode}")[:180]))
    return checks


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[2]),
                    help="repository root (default: two levels above this script)")
    ap.add_argument("--no-subprocess", action="store_true",
                    help="skip the generator/doc determinism subprocess checks")
    args = ap.parse_args(argv)
    root = Path(args.root).resolve()
    checks = run_structural_checks(root)
    if not args.no_subprocess:
        checks.extend(run_determinism_checks(root))
    passed = 0
    for ok, cid, msg in checks:
        if ok:
            passed += 1
        print(f"{'PASS' if ok else 'FAIL'} {cid}: {msg}")
    total = len(checks)
    if passed == total:
        print(f"SELFTEST {passed}/{total} checks passed")
        return 0
    print(f"SELFTEST {passed}/{total} checks passed FAILED={total - passed}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
