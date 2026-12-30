#!/usr/bin/env python3
"""Deterministic renderer for docs/ui/recovered_ui_flow.md (task p10).

The Markdown document is derived exclusively from the committed recovery
outputs (analysis/ui/recovered_ui_flow.json, analysis/ui/widget_assets_map.json,
tests/ui/goldens/screen_trees.json) plus the on-disk byte sizes / SHA-256
digests of those outputs.  No timestamps, host names or absolute paths are
emitted, so regenerating produces byte-identical content.

Usage:
  python tools/ui/render_recovered_ui_flow_doc.py           # write the doc
  python tools/ui/render_recovered_ui_flow_doc.py --check   # verify byte-identical
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

FLOW_REL = "analysis/ui/recovered_ui_flow.json"
MAP_REL = "analysis/ui/widget_assets_map.json"
GOLDEN_REL = "tests/ui/goldens/screen_trees.json"
DOC_REL = "docs/ui/recovered_ui_flow.md"

SCHEMA_RELS = (
    "schemas/ui/recovered_ui_flow.schema.json",
    "schemas/ui/widget_assets_map.schema.json",
    "schemas/ui/screen_tree_golden.schema.json",
)

TOOL_ROWS = (
    ("tools/ue5/ui_flow_extract/Program.cs", "CUE4Parse 1.2.2.202612 (GAME_UE5_8) exporter: raw package/UMG/Kismet/navigation dump outside the repo"),
    ("tools/ui/lift_kismet.py", "Lifts raw Kismet bytecode into analysis/ui/umg_bytecode_lift.json (101 packages, 451 functions, 4616 expressions)"),
    ("tools/ui/ui_recovery_common.py", "Input manifest / provenance / shared loaders / deterministic JSON writer"),
    ("tools/ui/ui_recovery_flow.py", "Builds the screen-flow, navigation, text, native and resolution sections"),
    ("tools/ui/ui_recovery_map.py", "Builds the widget->asset map and screen tree golden from the 101 cooked layouts"),
    ("tools/ui/build_recovered_ui_flow.py", "Deterministic generator for the three JSON deliverables (--check verified)"),
    ("tools/ui/render_recovered_ui_flow_doc.py", "Deterministic renderer for this document (--check verified)"),
    ("tools/ui/validate_ui_recovery.py", "Schema + coverage + determinism + evidence validator (CI check ui-recovery-validate)"),
    ("tests/ui/test_validate_ui_recovery.py", "Unit tests for the validator invariants"),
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


def load_json(rel: str):
    return json.loads((REPO / rel).read_text(encoding="utf-8"))


def sha256_file(rel: str) -> tuple[int, str]:
    raw = (REPO / rel).read_bytes()
    return len(raw), hashlib.sha256(raw).hexdigest()


def cell(value) -> str:
    """Escape a value for a GitHub-Flavored Markdown table cell."""
    if value is None:
        return ""
    if isinstance(value, bool):
        text = "true" if value else "false"
    elif isinstance(value, (list, tuple)):
        text = ", ".join(str(v) for v in value)
    elif isinstance(value, dict):
        text = json.dumps(value, ensure_ascii=False, sort_keys=True)
    else:
        text = str(value)
    return text.replace("\r\n", " ").replace("\n", " ").replace("|", "\\|").strip()


def code(value) -> str:
    text = cell(value)
    if not text:
        return ""
    if "`" in text:
        return "``" + text.replace("``", "` `") + "``"
    return "`" + text + "`"


def table(headers, rows) -> list[str]:
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join("---" for _ in headers) + " |"]
    for row in rows:
        lines.append("| " + " | ".join(cell(v) for v in row) + " |")
    return lines


def bullet_lines(text, indent: str = "") -> list[str]:
    parts = str(text).replace("\r\n", "\n").split("\n")
    out = [indent + "- " + parts[0]]
    for part in parts[1:]:
        out.append(indent + "  " + part)
    return out


def render_scalar(value) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, (list, tuple)):
        return ", ".join(render_scalar(v) for v in value) if value else "(empty)"
    if isinstance(value, dict):
        return json.dumps(value, ensure_ascii=False, sort_keys=True)
    return str(value)


def render_nested(obj, indent: int = 0) -> list[str]:
    """Render nested evidence dicts/lists as readable Markdown bullets."""
    pad = "  " * indent
    out: list[str] = []
    if isinstance(obj, dict):
        for key in sorted(obj):
            val = obj[key]
            if isinstance(val, dict) and val:
                out.append(f"{pad}- **{key}**:")
                out.extend(render_nested(val, indent + 1))
            elif isinstance(val, list) and val and any(isinstance(v, (dict, list)) for v in val):
                out.append(f"{pad}- **{key}**:")
                out.extend(render_nested(val, indent + 1))
            else:
                out.append(f"{pad}- **{key}**: {render_scalar(val)}")
    elif isinstance(obj, list):
        for item in obj:
            if isinstance(item, dict):
                text = json.dumps(item, ensure_ascii=False, sort_keys=True)
                out.append(f"{pad}- {text}")
            elif isinstance(item, list):
                out.append(f"{pad}- {render_scalar(item)}")
            else:
                out.extend(bullet_lines(item, pad))
    else:
        out.extend(bullet_lines(render_scalar(obj), pad))
    return out


def status_rows(counts: dict) -> list[tuple]:
    return [(key, counts[key]) for key in sorted(counts, key=lambda k: (-counts[k], k))]


def build_doc() -> str:
    flow = load_json(FLOW_REL)
    wmap = load_json(MAP_REL)
    golden = load_json(GOLDEN_REL)

    lines: list[str] = []
    add = lines.append
    add("# Recovered UI/UMG screen flow, widgets, text and asset references (task p10)")
    add("")
    add("Owner: task `p10` (agent-12), wave 5 real faithful port.")
    add("")
    add("This document describes the recovered original UI system for *Drunken Goddess Reflux*:")
    add("the functional screen graph and transitions, every cooked widget package and its")
    add("behavior evidence, navigation rules, text/localization resolution, the r13 19 unknown")
    add("items, the r17 placeholder resolutions, and the widget-to-real-asset map.")
    add("")
    add("It is **generated deterministically** from the committed JSON outputs by")
    add("`tools/ui/render_recovered_ui_flow_doc.py`; `--check` verifies the document is byte-identical")
    add("to the renderer output. Do not edit this file by hand: edit the inputs or the resolution")
    add("register and rerun the generator + renderer.")
    add("")
    add("Evidence policy: every claim below is backed by the shipping executable")
    add("(`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`), cooked UMG/asset data, cooked")
    add("Blueprint bytecode, or committed runtime extracts. Items that are not fully resolved")
    add("are marked `partial` with their remaining gap and next probe; nothing is invented.")
    add("")

    # ------------------------------------------------------------------
    add("## Deliverables and reproduction")
    add("")
    out_rows = []
    for rel in (FLOW_REL, MAP_REL, GOLDEN_REL):
        p = REPO / rel
        if p.exists():
            size, digest = sha256_file(rel)
            out_rows.append((code(rel), f"{size:,}", code(digest)))
        else:
            out_rows.append((code(rel), "missing", "-"))
    lines.extend(table(("Deliverable", "Bytes", "SHA-256"), out_rows))
    add("")
    add(f"This document is the fourth deliverable ({code(DOC_REL)}); its SHA-256 changes with every")
    add("content edit and is therefore verified by `render_recovered_ui_flow_doc.py --check` rather")
    add("than embedded here (embedding it would be self-referential).")
    add("")
    add("Schema files:")
    add("")
    for rel in SCHEMA_RELS:
        add(f"- {code(rel)}")
    add("")
    add("Reproduction commands (run from the repository root):")
    add("")
    add("```text")
    add("python tools/ui/build_recovered_ui_flow.py          # regenerate the three JSON outputs")
    add("python tools/ui/build_recovered_ui_flow.py --check  # byte-identical determinism gate")
    add("python tools/ui/render_recovered_ui_flow_doc.py    # regenerate this document")
    add("python tools/ui/render_recovered_ui_flow_doc.py --check")
    add("python tools/ui/validate_ui_recovery.py            # schema + coverage + evidence gate")
    add("python tools/ci/validate_repo.py --quick           # repository-wide quick gate")
    add("```")
    add("")
    add("Tool versions used for this delivery: Python 3.12.10; `jsonschema` 4.26.0 (optional")
    add("schema validation with stdlib structural fallback); the raw UMG/Kismet dump was produced")
    add("with CUE4Parse 1.2.2.202612 targeting GAME_UE5_8. The raw dump itself is not committed;")
    add("only derived, compact JSON is tracked.")
    add("")
    add("### Tool chain")
    add("")
    lines.extend(table(("Tool", "Role"), [(code(path), role) for path, role in TOOL_ROWS]))
    add("")
    prov = flow.get("provenance", {})
    entries = prov.get("entries", [])
    add("### Provenance and input manifest")
    add("")
    add(f"- Input files: **{prov.get('input_count', len(entries))}** "
        f"(flow/map/golden share the same manifest and digest).")
    add(f"- Input digest: {code(prov.get('input_digest_sha256', ''))} "
        f"({prov.get('input_digest_algorithm', '')})")
    add(f"- Generator: {code(flow['generator']['name'])} v{flow['generator']['version']} "
        f"(`{flow['generator']['command']}`)")
    add("")
    rows = []
    for e in entries:
        rows.append((code(e["path"]), e.get("role", ""), f"{e.get('bytes', 0):,}", code(e.get("sha256", ""))))
    lines.extend(table(("Input path", "Role", "Bytes", "SHA-256"), rows))
    add("")

    # ------------------------------------------------------------------
    fs = flow["summary"]
    ms = wmap["summary"]
    gs = golden["summary"]
    add("## Summary")
    add("")
    add("### Screen graph and flow")
    add("")
    lines.extend(table(("Metric", "Count"), [
        ("r13 functional screens", fs["r13_screens"]),
        ("r13 flows / transitions", fs["r13_flows"]),
        ("bundle screen groups", fs["bundle_screens"]),
        ("cooked widget packages", fs["packages"]),
        ("rendered widget nodes", fs["widgets"]),
        ("native classes indexed", fs["native_classes"]),
        ("lifted UMG packages / functions", f"{fs['lift_packages']} / {fs['lift_functions']}"),
        ("navigation owners / rules", f"{fs['navigation_rules']} owners"),
        ("navigation edges (serialized + runtime)", f"{fs['navigation_edges']} total, {fs['navigation_runtime_overrides']} runtime"),
        ("text sites (static)", f"{fs['text_sites']} total, {fs['text_sites_resolved']} resolved"),
        ("runtime text keys", f"{fs['runtime_text_keys']} total, {fs['runtime_text_keys_resolved']} resolved"),
        ("external URLs recovered", fs["urls"]),
        ("external datasets bound", fs["datasets"]),
        ("r13 resolution items / r17 resolutions", f"{fs['resolutions_r13']} / {fs['resolutions_r17']}"),
        ("remaining unknowns", fs["remaining_unknowns"]),
    ]))
    add("")
    add("### r13 resolution status after p10")
    add("")
    lines.extend(table(("Status", "Items"),
                       status_rows(fs["resolutions_r13_by_status_after"])))
    add("")
    add("### Widget-to-asset map")
    add("")
    lines.extend(table(("Metric", "Count"), [
        ("widget packages", ms["packages"]),
        ("widget nodes", ms["nodes"]),
        ("focusable nodes", ms["focusable_nodes"]),
        ("navigation nodes", ms["navigation_nodes"]),
        ("text sites (widget / default)", f"{ms['text_sites_widget']} / {ms['text_sites_default']} (total {ms['text_sites_total']})"),
        ("distinct text keys", f"string_table {ms['distinct_text_keys']['string_table']}, literal {ms['distinct_text_keys']['literal']}, culture_invariant {ms['distinct_text_keys']['culture_invariant']}"),
        ("assets mapped", ms["assets"]),
        ("asset reference records", ms["asset_ref_records"]),
        ("site bindings", ms["site_bindings"]),
        ("site bindings by scope", ", ".join(f"{k} {v}" for k, v in sorted(ms["site_bindings_by_scope"].items()))),
    ]))
    add("")
    add("### Screen tree golden")
    add("")
    add(f"- Path: {code(GOLDEN_REL)} (schema {code(golden['schema'])})")
    add(f"- r13 screens: {gs['r13_screens']}; bundle screens: {gs['bundle_screens']} "
        f"({gs['non_empty_bundle_screens']} non-empty); packages: {gs['packages']}; nodes: {gs['nodes']}")
    add("- The golden stores the expected r13 screen -> bundle membership and the complete")
    add("  per-package bundle screen tree membership so a port can compare screen trees node by node.")
    add("")

    # ------------------------------------------------------------------
    add("## Screen graph")
    add("")
    add("### Functional screens (r13 baseline, 18)")
    add("")
    rows = []
    for s in flow["screens"]:
        rows.append((
            code(s["id"]), s.get("kind", ""), ", ".join(s.get("bundle_screens", [])),
            ", ".join(s.get("bundled_primary_packages", [])),
            ", ".join(s.get("bundled_secondary_packages", [])),
            len(s.get("controls", [])),
            s.get("description", ""),
        ))
    lines.extend(table(("Screen", "Kind", "Bundle screens", "Bundled primary packages (resolved)",
                        "Bundled secondary packages (resolved)", "Controls", "Description"), rows))
    add("")
    add("Notes:")
    add("- `bundled_primary_packages` / `bundled_secondary_packages` are the p10-resolved package")
    add("  membership per screen; `r13_primary_packages` / `r13_auxiliary_packages` preserve the")
    add("  r13 baseline in the golden and flow records.")
    add("- Controls are recovered from layout widgets, cooked bytecode handlers and native hooks")
    add("  (see the flow table for the transition each control triggers).")
    add("")
    add("### Screen totals")
    add("")
    rows = []
    for s in flow["screens"]:
        t = s.get("totals") or {}
        rows.append((code(s["id"]), s.get("kind", ""), len(s.get("packages", [])),
                     t.get("widgets", ""), t.get("animations", ""), t.get("texts", ""),
                     t.get("asset_refs", ""), ", ".join(s.get("controls", []) and [c.get("id", "") for c in s["controls"]])))
    lines.extend(table(("Screen", "Kind", "Packages", "Widgets", "Animations", "Texts", "Asset refs", "Control ids"), rows))
    add("")
    add("### Flows and transitions (37)")
    add("")
    rows = []
    for fl in flow["flows"]:
        rows.append((code(fl["id"]), fl.get("trigger", ""), fl.get("result", ""),
                     ", ".join(fl.get("trigger_screens", [])), fl.get("status", ""), fl.get("evidence", "")))
    lines.extend(table(("Flow", "Trigger", "Result", "Screens", "Status", "Evidence"), rows))
    add("")
    add("Flow statuses are the r13 state-machine baseline statuses retained for traceability;")
    add("items marked `resolved_by_p10` point at a resolution entry below (`resolutions.r13_unknown_items`).")
    add("")
    add("### Bundle screen groups (17)")
    add("")
    rows = []
    for g in flow["bundle_screen_groups"]:
        t = g.get("totals") or {}
        rows.append((g["order"], code(g["id"]), "empty" if g.get("empty") else "",
                     t.get("widgets", 0), t.get("widget_slots", 0), t.get("texts", 0),
                     t.get("asset_refs", 0), t.get("animations", 0),
                     ", ".join(g.get("primary_packages", [])), ", ".join(g.get("secondary_packages", []))))
    lines.extend(table(("Order", "Group", "Empty", "Widgets", "Slots", "Texts", "Asset refs", "Anims",
                        "Primary packages", "Secondary packages"), rows))
    add("")
    add("Bundle groups are the x07-derived screen group taxonomy; groups without an r13 functional")
    add("screen (bar_drink, result, search_mode, common_ui, fx_misc, engine_common, misc) are recorded")
    add("as explicit unknowns because the UI assets do not serialize which map/level mounts them.")
    add("")

    # ------------------------------------------------------------------
    add("## Widget packages, behavior and animations")
    add("")
    add("Every cooked UI package (101) was exported from the shipping pak set and decoded to a")
    add("widget tree layout under `analysis/ui/layouts/widgets/`. The map below lists the recovered")
    add("per-package counts; each node entry in `analysis/ui/widget_assets_map.json` carries")
    add("`path`, `class`, `class_hierarchy`, `slot_class`, `visibility`, `render_opacity`,")
    add("`focus` (source: explicit / inferred_class / class_default), `navigation`, `texts` and")
    add("`asset_bindings`.")
    add("")
    add("### Package inventory (101)")
    add("")
    rows = []
    for p in sorted(wmap["packages"], key=lambda x: x["package"]):
        c = p["counts"]
        memberships = ", ".join(
            m.get("id", "") + (":secondary" if m.get("role") == "secondary" else "")
            for m in p.get("screen_memberships", [])
        )
        rows.append((
            code(p["package"]), p.get("class") or p.get("parent_class") or "native",
            c.get("widgets", 0), c.get("widget_slots", 0), c.get("focusable_widgets", 0),
            c.get("navigation_widgets", 0), c.get("texts", 0), c.get("animations", 0),
            c.get("asset_refs", 0), "yes" if p.get("native_rooted") else "",
            memberships,
        ))
    lines.extend(table(("Package", "Class", "Widgets", "Slots", "Focusable", "Nav", "Texts", "Anims",
                        "Asset refs", "Native-rooted", "Bundle screens"), rows))
    add("")
    add("### Named animations")
    add("")
    anim_total = sum(len(p.get("animation_names", [])) for p in wmap["packages"])
    add(f"Total serialized UMG animation names across the 101 packages: **{anim_total}**.")
    add("")
    for p in sorted(wmap["packages"], key=lambda x: x["package"]):
        names = p.get("animation_names") or []
        if names:
            add(f"- {code(p['package'])} ({len(names)}): " + ", ".join(code(n) for n in names))
    add("")
    add("Animation playback is driven by Blueprint bytecode (`UserWidget.PlayAnimation`,")
    add("`WidgetAnimationPlayCallbackProxy.NewPlayAnimationProxyObject`), lifted per package in")
    add("`analysis/ui/umg_bytecode_lift.json` and summarized in `behavior` below.")
    add("")
    add("### UMG bytecode lift")
    add("")
    ut = flow["umg_bytecode"]["totals"]
    ub = flow["umg_bytecode"]["blueprint_behavior"]
    us = ub["summary"]
    lines.extend(table(("Lift metric", "Value"), [
        ("packages", ut["packages"]),
        ("functions", ut["functions"]),
        ("statements", ut["statements"]),
        ("expressions", ut["expressions"]),
        ("lift generator", f"{flow['umg_bytecode']['generator']} {flow['umg_bytecode']['generator_version']}"),
        ("raw dump sha256", flow["umg_bytecode"]["provenance"].get("raw_file_set_sha256", "")),
        ("blueprint packages selected", f"{us['packages_selected']} of {us['all_packages_with_functions']} packages with functions"),
        ("functions selected", f"{us['functions_selected']} of {us['all_functions_with_bytecode']}"),
        ("signature handlers with lines", us["signature_handlers_with_lines"]),
        ("string-table keys referenced / distinct", f"{us['string_table_keys_referenced']} / {us['text_keys_distinct']}"),
        ("runtime navigation override calls", us["runtime_nav_overrides"]),
        ("packages with URLs", ", ".join(us.get("packages_with_urls", []))),
    ]))
    add("")
    add("Per-package lifted call tags, virtual calls, string/text constants and URL references are")
    add("stored in `analysis/ui/umg_bytecode_lift.json` (`packages.<name>.summary`).")
    add("")

    # ------------------------------------------------------------------
    add("## Native widget classes and recovered behavior")
    add("")
    nf = flow["native_functions"]
    add("Native evidence is extracted from the shipping executable (function tables, vtable")
    add("cross-references, curated disassembly). The full per-class function index lives in")
    add("`analysis/ui/inputs/p44/ui_functions.json` (copy of the p44 recovery) and is summarized")
    add("in `recovered_ui_flow.json:native_functions`.")
    add("")
    lines.extend(table(("Native function metric", "Count"), [
        ("selected classes", nf["counts"]["selected_classes"]),
        ("functions", nf["counts"]["functions_total"]),
        ("functions with resolved implementation", nf["counts"]["functions_with_resolved_impl"]),
        ("functions without resolved implementation", nf["counts"]["functions_without_resolved_impl"]),
        ("classes with function tables", nf["counts"]["classes_with_function_tables"]),
        ("classes without function tables", nf["counts"]["classes_without_function_tables"]),
        ("curated disassemblies", nf["counts"]["curated_disassemblies"]),
        ("distinct code VAs analyzed", nf["counts"]["distinct_code_vas_analyzed"]),
        ("decode problems", nf["counts"]["decode_problems"]),
        ("reflected records scanned", nf["counts"]["reflected_records_scanned"]),
    ]))
    add("")
    ne = flow["native_evidence"]
    add("### Native classes referenced by UI behavior (17)")
    add("")
    rows = []
    for cname in sorted(ne["classes"]):
        c = ne["classes"][cname]
        fns = ", ".join(f.get("name", "") for f in c.get("functions", []))
        rows.append((code(cname), c.get("category", ""), c.get("parent", ""),
                     c.get("function_count", len(c.get("functions", []))), fns))
    lines.extend(table(("Class", "Category", "Parent", "Functions", "Function names"), rows))
    add("")
    add("### Native behavior evidence")
    add("")
    add("The following blocks reproduce the committed native evidence used for the r13/r17")
    add("resolutions (exact addresses, offsets, strings and algorithms):")
    add("")
    for key in sorted(ne):
        if key in ("classes", "provenance", "source_exe"):
            continue
        add(f"#### {key}")
        add("")
        lines.extend(render_nested(ne[key]))
        add("")
    add("### r17 placeholder probes")
    add("")
    add("**WB_OverkillBonus** — native-rooted, zero widget layout: the cooked package has 3 exports,")
    add("0 widgets, 0 texts; the class default object supplies `BandBrush`")
    add(f"({ne['overkill_bonus']['defaults'].get('BandBrush', '')}), `BandPosition` "
    f"{json.dumps(ne['overkill_bonus']['defaults'].get('BandPosition'))}, `BandSize` "
    f"{json.dumps(ne['overkill_bonus']['defaults'].get('BandSize'))}, `TextFont` "
    f"{ne['overkill_bonus']['defaults'].get('TextFont')}, localized key "
    f"`{ne['overkill_bonus']['text_key']}` (en: \"{ne['overkill_bonus']['text_en']}\").")
    add("")
    add("**WB_Choise/HandCheckButton** — placeholder in `WB_Choise` resolves to the real cooked")
    add("package `/Game/Bacchus/Art/UI/MainGame/StatusCheck/WB_MainGame_HandCheckButton`")
    add(f"({ne['handcheck_button']['widgets']} widgets, {ne['handcheck_button']['asset_refs']} asset refs, "
    f"text key `{ne['handcheck_button']['text_key']}`); assets: "
    + ", ".join(code(a) for a in ne["handcheck_button"]["assets"]) + ".")
    add("")
    add("**Deck bonus '+28'** — native `BCS_MainGameSubsystem::CalcDrinkDeckBonus` "
    f"`{ne['deck_bonus_calc']['impl_va']}`..`{ne['deck_bonus_calc']['impl_end_va']}` "
    f"({ne['deck_bonus_calc']['impl_bytes']} bytes) computes the four out params consumed by "
    f"`{ne['deck_bonus_calc']['umg_consumer']['package']}`; algorithm and constants are listed above.")
    add("")
    add("**r17_U10 FAM overkill predicate** — `IsFamOverkill` at "
    f"`{ne['fam_overkill']['impl_va']}`: {ne['fam_overkill']['algorithm']}")
    add("")

    # ------------------------------------------------------------------
    nav = flow["navigation"]
    ns = nav["summary"]
    add("## Navigation rules")
    add("")
    add("Navigation is recovered from serialized `WidgetNavigation` exports on cooked widget")
    add("blueprints (CUE4Parse) plus runtime `SetNavigationRuleExplicit` calls found in lifted")
    add("Blueprint bytecode. Unset directions are **not** invented: they are listed per owner and")
    add("left to native `UINavWidget`/`UINavPCComponent` semantics.")
    add("")
    lines.extend(table(("Navigation metric", "Count"), [
        ("UI packages scanned", ns["ui_packages_scanned"]),
        ("packages with navigation", ns["packages_with_navigation"]),
        ("navigation exports / owners", f"{ns['navigation_export_count']} / {ns['navigation_owner_count']}"),
        ("owners with serialized rules", ns["owners_with_rules"]),
        ("owners without serialized properties", ns["owners_without_properties"]),
        ("configured directions", ns["directions_configured"]),
        ("unset directions", ns["directions_unset"]),
        ("explicit edges total", ns["explicit_edges_total"]),
        ("explicit edges serialized", ns["explicit_edges_serialized"]),
        ("explicit edges runtime", ns["explicit_edges_runtime"]),
        ("runtime override calls", ns["runtime_override_calls"]),
        ("diagnostics", ns["diagnostics"]),
    ]))
    add("")
    add("Rules by kind: " + ", ".join(f"{k} {v}" for k, v in sorted(ns["rules_by_kind"].items())) + ".")
    add("")
    add("Conventions:")
    add("")
    for key in sorted(nav["conventions"]):
        add(f"- **{key}**: {render_scalar(nav['conventions'][key])}")
    add("")
    add("### Serialized WidgetNavigation owners (14)")
    add("")
    rows = []
    for r in nav["rules"]:
        configured = r.get("directions_configured") or {}
        conf_text = "; ".join(
            f"{d}={v.get('rule')}" + (f"->{v['target_widget']}" if v.get("target_widget") else "")
            for d, v in sorted(configured.items())
        )
        rows.append((code(r["package"]), code(r["owner_widget_path"]), r.get("owner_class", ""),
                     conf_text, ", ".join(r.get("directions_unset", [])),
                     r.get("rules_extracted", ""), r.get("navigation_export_index", ""),
                     r.get("navigation_export_name", "")))
    lines.extend(table(("Package", "Owner widget path", "Owner class", "Configured directions",
                        "Unset directions", "Rules extracted", "Nav export idx", "Nav export name"), rows))
    add("")
    owners_without = [r for r in nav["rules"] if not r.get("directions_configured")]
    if owners_without:
        add("Serialized exports without configured directions:")
        add("")
        for r in owners_without:
            add(f"- {code(r['package'])} {code(r['owner_widget_path'])} "
                f"(export {r.get('navigation_export_index')}, class {r.get('owner_class')}) — "
                "owner-only navigation component with no serialized direction rules.")
        add("")
    add("### Explicit edges (18 = 13 serialized + 5 runtime)")
    add("")
    rows = []
    for e in nav["explicit_edges"]:
        target = e.get("target_widget") or e.get("target_expr") or e.get("target") or ""
        where = ""
        if e.get("function"):
            where = f"{e.get('function')} @{e.get('bytecode_offset')}"
        rows.append((e.get("source", ""), code(e.get("package", "")),
                     code(e.get("owner_widget", "")), e.get("direction", ""),
                     code(target), where or "-"))
    lines.extend(table(("Source", "Package", "Owner widget", "Direction", "Target", "Bytecode site"), rows))
    add("")
    add("### Runtime navigation overrides (5 `SetNavigationRuleExplicit` calls)")
    add("")
    rows = []
    for o in nav["runtime_overrides"]:
        rows.append((code(o.get("package", "")), o.get("function", ""), o.get("bytecode_offset", ""),
                     o.get("direction", ""), o.get("direction_enum_value", ""),
                     code(o.get("owner_expr", "")), code(o.get("target_expr", "")),
                     code(o.get("target_widget") or "(runtime array item)"),
                     code(o.get("raw_line", ""))))
    lines.extend(table(("Package", "Function", "Offset", "Direction", "Enum", "Owner expr", "Target expr",
                        "Target widget", "Raw Kismet line"), rows))
    add("")
    add("Direction enum values: " + ", ".join(f"{k}={v}" for k, v in sorted(nav["conventions"]["eu_navigation_enum_values"].items())) + ".")
    add("")

    # ------------------------------------------------------------------
    tr = flow["text_resolution"]
    st = tr["static"]
    add("## Text formatting and localization")
    add("")
    add("All static widget text properties were resolved against the extracted localization")
    add("data (`data/localization/localization.json` + `analysis/text/localization_map.json`)")
    add("and cooked Blueprint bytecode string constants. Runtime-formatted keys (FText format")
    add("strings passed to `Format`/`MakeLiteralText` in UMG bytecode) are resolved separately")
    add("from the 82-package bytecode corpus.")
    add("")
    lines.extend(table(("Text metric", "Count"), [
        ("static text sites", st["sites"]),
        ("static text sites resolved", st["resolved_sites"]),
        ("static text sites unresolved", len(st["unresolved_sites"])),
        ("  widget scope", st["by_scope"].get("widget", 0)),
        ("  default (CDO) scope", st["by_scope"].get("default", 0)),
        ("  string_table kind", st["by_kind"].get("string_table", 0)),
        ("  literal kind", st["by_kind"].get("literal", 0)),
        ("  culture_invariant kind", st["by_kind"].get("culture_invariant", 0)),
        ("distinct string_table keys", st["distinct_key_counts"].get("string_table", 0)),
        ("distinct literal keys", st["distinct_key_counts"].get("literal", 0)),
        ("distinct culture_invariant keys", st["distinct_key_counts"].get("culture_invariant", 0)),
        ("string_table keys resolved", st["string_table_keys_resolved"]),
        ("runtime text keys", len(tr["runtime_text_keys"])),
        ("  literal runtime keys", tr["runtime"].get("literal_keys", 0)),
        ("  string_table runtime keys", tr["runtime"].get("string_table_keys", 0)),
        ("  resolved runtime keys", tr["runtime"].get("resolved_keys", 0)),
        ("supported languages", len(tr["languages"])),
    ]))
    add("")
    add(f"Localization source: {code(tr['localization_source'])}; default language: "
        f"{code(tr['default_language'])}; languages: "
        + ", ".join(code(x) for x in tr["languages"]) + ".")
    add("")
    add("### Runtime text keys (35)")
    add("")
    add("These keys are not stored in any widget layout property; they are produced at runtime")
    add("by Blueprint bytecode (format strings, level names, button labels) and resolved here.")
    add("")
    rows = []
    for k in tr["runtime_text_keys"]:
        if k.get("kind") == "literal":
            text = k.get("source_string", "")
        else:
            loc = k.get("localized") or {}
            text = loc.get("en", "") if isinstance(loc, dict) else str(loc)
        rows.append((
            code(k["key"]), k.get("kind", ""), k.get("resolved_by", ""),
            k.get("table", ""), k.get("namespace", ""), text,
            ", ".join(f"{r.get('package')}:{r.get('function')}@{r.get('offset')}"
                      for r in (k.get("references") or [])[:4]),
        ))
    lines.extend(table(("Key", "Kind", "Resolved by", "Table", "Namespace", "Source / en text", "References"), rows))
    add("")
    add("Format-string tokens preserved verbatim for the port: `{vale}`, `{Rand}`, `{Basic}`, "
        "`{Count}`, `{Value}`, `{ID}`, `{Name}`, `{Level}`, `{Rate}`, `{0}`. Placeholder names are")
    add("recovered from the cooked bytecode literal FText, not invented.")
    add("")
    add("### External URLs (4, from `WB_Title` bytecode)")
    add("")
    rows = []
    for u in flow["urls"]:
        refs = ", ".join(f"{r.get('package')}:{r.get('function')}@{r.get('offset')}"
                         for r in u.get("references", []))
        rows.append((code(u["url"]), refs))
    lines.extend(table(("URL", "Bytecode references"), rows))
    add("")

    # ------------------------------------------------------------------
    res = flow["resolutions"]
    add("## r13 19 unknown item resolutions")
    add("")
    add("Source register: " + code(res["source"]) + ". Status transitions are copied verbatim;")
    add("`resolved` entries have exe/cooked-data evidence, `resolved_data_only` entries are")
    add("confirmed data-only native classes, and `partial` entries list their remaining gap and")
    add("the exact next probe.")
    add("")
    lines.extend(table(("Resolution status", "Items"), status_rows(res["counts"].get("r13_by_status_after", fs["resolutions_r13_by_status_after"]))))
    add("")
    rows = []
    for it in res["r13_unknown_items"]:
        rows.append((code(it["id"]), it.get("category", ""), it.get("status_after", ""),
                     it.get("resolution", ""), it.get("remaining_gap", "") or "-",
                     it.get("next_probe", "") or "-"))
    lines.extend(table(("r13 item", "Category", "After", "Resolution", "Remaining gap", "Next probe"), rows))
    add("")
    add("### r13 evidence detail")
    add("")
    for it in res["r13_unknown_items"]:
        add(f"#### {it['id']} — {it.get('status_after', '')}")
        add("")
        add(f"- Category: {it.get('category', '')}")
        add(f"- Resolution: {code(it.get('resolution', ''))}")
        add(f"- Before: {it.get('status_before', '')}")
        add("- Evidence:")
        ev = it.get("evidence")
        if isinstance(ev, list):
            for e in ev:
                lines.extend(bullet_lines(e, "  "))
        else:
            lines.extend(bullet_lines(ev, "  "))
        if it.get("remaining_gap"):
            add(f"- Remaining gap: {it['remaining_gap']}")
        if it.get("next_probe"):
            add(f"- Next probe: {it['next_probe']}")
        add("")
    add("## r17 placeholder resolutions (4)")
    add("")
    add("These are the four r17 placeholders/synthetic values that had to resolve to real")
    add("assets or native behavior.")
    add("")
    rows = []
    for it in res["r17_resolutions"]:
        rows.append((code(it["id"]), it.get("status_after", ""), it.get("resolution", ""),
                     it.get("remaining", "") or "-"))
    lines.extend(table(("Placeholder", "After", "Resolution", "Remaining"), rows))
    add("")
    for it in res["r17_resolutions"]:
        add(f"#### r17: {it['id']} — {it.get('status_after', '')}")
        add("")
        add(f"- Resolution: {code(it.get('resolution', ''))}")
        add(f"- Before: {it.get('status_before', '')}")
        add("- Evidence:")
        ev = it.get("evidence")
        if isinstance(ev, list):
            for e in ev:
                lines.extend(bullet_lines(e, "  "))
        else:
            lines.extend(bullet_lines(ev, "  "))
        if it.get("remaining"):
            add(f"- Remaining: {it['remaining']}")
        add("")

    # ------------------------------------------------------------------
    ar = flow["asset_resolution"]
    add("## Widget-to-asset map")
    add("")
    add("`analysis/ui/widget_assets_map.json` maps every rendered widget node to the real")
    add("extracted assets it references (textures, texture arrays, fonts, sounds, videos,")
    add("datasets, widgets) and records site-level bindings with resolution status. Payloads")
    add("that belong to other subsystems (materials, Niagara, script assets, MediaPlayer sources)")
    add("keep their package paths + SHA-256 + reference sites and are reported as explicit gaps.")
    add("")
    add("### Asset status (279 assets)")
    add("")
    lines.extend(table(("Status", "Assets"), status_rows(ar["by_status"])))
    add("")
    add("### Asset artifact kinds")
    add("")
    lines.extend(table(("Artifact kind", "Assets"), status_rows(ar["by_artifact_kind"])))
    add("")
    add("### Asset roles and resolution status")
    add("")
    role_rows = []
    for role in sorted(ar["by_role_status"]):
        counts = ar["by_role_status"][role]
        if isinstance(counts, dict):
            role_rows.append((code(role), ", ".join(f"{k}={v}" for k, v in sorted(counts.items()))))
        else:
            role_rows.append((code(role), render_scalar(counts)))
    lines.extend(table(("Role", "Status counts"), role_rows))
    add("")
    add("### Site bindings (583 bindings across 381 asset reference records)")
    add("")
    add("By status:")
    add("")
    lines.extend(table(("Binding status", "Bindings"), status_rows(ms["site_bindings_by_status"])))
    add("")
    add("By scope:")
    add("")
    lines.extend(table(("Scope", "Bindings"), status_rows(ms["site_bindings_by_scope"])))
    add("")
    add("### Runtime asset bundle counts")
    add("")
    lines.extend(table(("Bundle resource", "Count"), [
        (k, render_scalar(v)) for k, v in sorted(ar["bundle_runtime_assets"].items())
    ]))
    add("")
    add("### Bundle reference summary")
    add("")
    brs = ar["bundle_reference_summary"]
    scalar_rows = []
    for k in sorted(brs):
        v = brs[k]
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            scalar_rows.append((k, v))
        elif isinstance(v, str):
            scalar_rows.append((k, v))
    lines.extend(table(("Bundle reference metric", "Value"), scalar_rows))
    add("")
    for k in ("declared_class_counts", "effective_class_counts", "status_counts", "reason_code_counts"):
        if isinstance(brs.get(k), dict) and brs[k]:
            add(f"**{k}**: " + ", ".join(f"{kk}={vv}" for kk, vv in sorted(brs[k].items())) + ".")
            add("")

    add("### Datasets bound (9)")
    add("")
    rows = []
    for d in flow["datasets"]:
        rows.append((code(d["name"]), d.get("class", ""), code(d.get("ue_path", "")),
                     code(d.get("dataset_path", "")), d.get("dataset_hash_matches", ""),
                     code(d.get("dataset_file_sha256", "")[:16]),
                     code(d.get("dataset_canonical_sha256", "")[:16])))
    lines.extend(table(("Asset", "Class", "UE path", "Committed dataset", "Canonical hash matches",
                        "File sha256[:16]", "Canonical sha256[:16]"), rows))
    add("")
    add("`dataset_sha256` in the UI layout bundle is the SHA-256 of the committed dataset")
    add("re-serialized canonically (UTF-8, sorted keys, 2-space indent, single LF);")
    add("`dataset_canonical_sha256` recomputes that digest and `dataset_hash_matches=true`")
    add("for all 9 datasets. `dataset_file_sha256` is the raw committed file hash recorded in")
    add("the extracted gameplay index; the raw bytes differ from the canonical re-serialization")
    add("for all 9 datasets (`dataset_raw_file_matches_canonical=false`). Both digests are")
    add("recorded so the runtime can use the committed dataset as its source.")
    add("")

    add("### Asset gaps (6 map gaps)")
    add("")
    unknown_by_id = {u["id"]: u for u in flow["remaining_unknowns"]}
    for gap in wmap["gaps"]:
        add(f"#### {gap['id']} ({gap['count']} assets)")
        add("")
        add(f"- Assets: " + ", ".join(code(a) for a in gap.get("assets", [])))
        if gap.get("packages"):
            add(f"- Packages: " + ", ".join(code(p) for p in gap["packages"]))
        if gap.get("roles"):
            add(f"- Roles: " + ", ".join(f"{k}={v}" for k, v in sorted(gap["roles"].items())))
        gap_unknown = unknown_by_id.get("assets." + gap["id"])
        if gap_unknown:
            add(f"- Remaining unknown: {code(gap_unknown['id'])} ({gap_unknown['status']})")
            add(f"- Next probe: {gap_unknown['next_probe']}")
        add("")
    add("### p53 package warnings and gaps")
    add("")
    add(f"- p53 source: {code(ar['p53_source'])} (tool {code(ar['p53_tool'])} v{ar['p53_version']})")
    add(f"- p53 package-level warnings: **{ar['p53_warnings_count']}** package warnings; ")
    add(f"- p53 gaps: **{len(wmap['p53_gaps'])}**; p53 assets mapped: {ms['assets']}.")
    add("")
    for gap in wmap["p53_gaps"]:
        add(f"- {code(gap['id'])}: {gap.get('summary', '')} Next step: {gap.get('next_step', '')}")
    add("")
    add("### Non-resolved / non-runtime-bound assets")
    add("")
    add("Assets whose payload is not decoded into the UI runtime bundle are listed below with")
    add("their status, roles and gap. Package hash + reference sites are still recorded in")
    add("`widget_assets_map.json` for every entry.")
    add("")
    rows = []
    for a in wmap["assets"]:
        rr = a.get("resolution", {})
        st_name = rr.get("status", "")
        if st_name in RESOLVED_STATUSES:
            continue
        rows.append((code(st_name), code(a["package"]), ", ".join(a.get("roles", [])),
                     rr.get("gap", ""), (a.get("notes") or [""])[0]))
    lines.extend(table(("Status", "Package", "Roles", "Gap", "Note"), rows))
    add("")
    add("### Asset decoder boundary")
    add("")
    add("Resolved statuses (`resolved_texture` 81, `resolved_sound_wave` 33, "
        "`resolved_widget_layout` 101, `resolved_dataset` 9, `resolved_font` 5, "
        "`resolved_video` 4, `resolved_texture_array` 2, `resolved_paper_sprite_texture` 1) point")
    add("at real extracted files/manifests. Statuses `package_hash_only_no_decoder` (20),")
    add("`kismet_only_no_decoder` (6), `kismet_only_imports` (2), `extracted_no_runtime_binding` (7),")
    add("`runtime_owned_no_static_source` (5), `resolved_video_no_ui_binding` (2), and")
    add("`partial_texture_only_no_decoder` (1) are explicit boundaries: each has package path,")
    add("SHA-256, reference sites and a next probe in the map.")
    add("")

    # ------------------------------------------------------------------
    add("## Remaining unknowns (16)")
    add("")
    rows = []
    for u in flow["remaining_unknowns"]:
        rows.append((code(u["id"]), u.get("category", ""), u.get("status", ""),
                     u.get("summary", ""), u.get("next_probe", "")))
    lines.extend(table(("Unknown", "Category", "Status", "Summary", "Next probe"), rows))
    add("")
    add("The 7 `partial` r13 items are reflected here plus the data/asset gaps owned by other")
    add("subsystems (material/niagara/flipbook decoders, MediaPlayer source binding, kismet-only")
    add("script assets, SoundCue import graphs, tips TextKey mapping, p53 package warnings,")
    add("and bundle groups without an r13 screen).")
    add("")

    # ------------------------------------------------------------------
    add("## Validation and byte determinism")
    add("")
    add("- `python tools/ui/build_recovered_ui_flow.py --check` regenerates all three outputs")
    add("  in memory and compares bytes; any drift prints `MISMATCH` and exits non-zero.")
    add("- `python tools/ui/render_recovered_ui_flow_doc.py --check` verifies this document")
    add("  matches the renderer output byte for byte.")
    add("- `python tools/ui/validate_ui_recovery.py` validates the three outputs against")
    add("  `schemas/ui/*.schema.json` (Draft 2020-12 via `jsonschema`, stdlib structural fallback")
    add("  when `jsonschema` is not installed), checks package/node/asset/text/navigation coverage")
    add("  invariants, layout SHA-256 digests, resolution register completeness, absence of")
    add("  absolute host paths, and the determinism commands above.")
    add("- `tests/ui/test_validate_ui_recovery.py` unit-tests the validator invariants on synthetic")
    add("  fixtures and the committed outputs.")
    add("- JSON encoding: UTF-8, sorted keys, `indent=1`, LF newlines, single trailing newline,")
    add("  no timestamps and no absolute host paths.")
    add("")
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true", help="verify the on-disk document is byte-identical")
    args = ap.parse_args(argv)
    payload = build_doc().encode("utf-8")
    target = REPO / DOC_REL
    digest = hashlib.sha256(payload).hexdigest()
    if args.check:
        if not target.exists():
            print(f"MISSING {DOC_REL}")
            return 1
        current = target.read_bytes()
        if current != payload:
            print(f"MISMATCH {DOC_REL} expected_sha256={digest} on_disk_sha256={hashlib.sha256(current).hexdigest()}")
            return 1
        print(f"OK {DOC_REL} bytes={len(payload)} sha256={digest}")
        return 0
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(payload)
    print(f"WROTE {DOC_REL} bytes={len(payload)} sha256={digest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
