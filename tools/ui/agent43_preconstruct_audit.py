#!/usr/bin/env python3
"""Recovered UMG PreConstruct template semantics audit (p18 helper slice, agent-43).

Reads only committed derived metadata:

  * analysis/ui/umg_bytecode_lift.json           (lifted UMG Kismet pseudocode)
  * analysis/ui/layouts/index.json               (101 extracted widget layout docs)
  * analysis/ui/layouts/widgets/**/*.json        (per-package widget documents)

and emits deterministic evidence for the two PreConstruct behaviours recovered
for task p18:

  1. Template size defaults: PreConstruct -> ExecuteUbergraph calls
     SizeBox_0->SizeBox.SetWidthOverride(In Width Override) and
     SetHeightOverride(In Height Override). The CDO defaults are the runtime
     values; the designer tree keeps placeholder SizeBox_0 extents. Embedded
     instances may override either dimension individually; missing dimensions
     fall back to the class default.
  2. Promoted FText property SetText bindings reached from PreConstruct
     (simple parameter -> inner TextBlock target), in particular
     WB_Common_OperateGuideItem: TextBlock_54.SetText(In Text), whose CDO
     default is 選択. Instances omitting the property receive the CDO default
     (an absent CDO FText default is empty).

Usage:
  python tools/ui/agent43_preconstruct_audit.py [--out PATH] [--check]

Exit status is non-zero with --check when a recovered invariant fails.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
LIFT_PATH = REPO / "analysis" / "ui" / "umg_bytecode_lift.json"
INDEX_PATH = REPO / "analysis" / "ui" / "layouts" / "index.json"
LAYOUTS_DIR = REPO / "analysis" / "ui" / "layouts"
DEFAULT_OUT = (
    REPO
    / "analysis"
    / "ui"
    / "runtime"
    / "p18_agent43_preconstruct_evidence.json"
)
SCHEMA = "dgps4.p18_agent43_preconstruct_evidence/1"

SIZE_TEMPLATES = (
    "WB_UINavButton_Text",
    "WB_UINavButton_NoImage",
    "WB_UINavButton_UseImage",
    "WB_TutorialDialogButton",
    "WB_ChoiseSimpleButton",
)

# PreConstruct SetText bindings recovered from the lifted bytecode. The C++
# runtime consumes these as explicit promoted-property -> target node mappings.
PROMOTED_TEXT_EXPECTED = {
    "WB_ChoiseHandItem_Right": {
        "property": "Text_Right",
        "target": "TextBox_Right",
        "in_preconstruct": True,
    },
    "WB_CommonButton": {
        "property": "In Text",
        "target": "TextBlock",
        "in_preconstruct": True,
    },
    "WB_Common_OperateGuideItem": {
        "property": "In Text",
        "target": "TextBlock_54",
        "in_preconstruct": True,
    },
    "WB_MainGame_Board_Score": {
        "property": "Name",
        "target": "TextBlock_Name",
        "in_preconstruct": True,
    },
    "WB_Setting_TabButton": {
        "property": "LabelText",
        "target": "Label",
        "in_preconstruct": True,
    },
    "WB_Setting_VolumeRow": {
        "property": "LabelText",
        "target": "Label",
        "in_preconstruct": True,
    },
    "WB_MessageBlackBelt": {
        "property": "In Text",
        "target": "TextBlock_38",
        "in_preconstruct": False,
    },
}

# Key recovered through-flow entry points / CDO literal values for evidence.
LABEL_RE = re.compile(r"^L(\d+):$")
GOTO_RE = re.compile(r"(?:goto|push)\s+L(\d+)\s*$")
ENTRY_RE = re.compile(r"ExecuteUbergraph_\w+\((\d+)\)")
SET_W_RE = re.compile(r"^(?P<target>[\w?]+)(?:->[\w?]+)?\.SetWidthOverride\((?P<arg>[^)]+)\)$")
SET_H_RE = re.compile(r"^(?P<target>[\w?]+)(?:->[\w?]+)?\.SetHeightOverride\((?P<arg>[^)]+)\)$")
SET_TEXT_RE = re.compile(r"^(?P<target>[\w?]+)\.SetText\((?P<arg>.+)\)$")
IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
# Promoted FText property names can contain spaces (e.g. "In Text").
PROPERTY_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_ ]*$")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def trace_entry(package: dict[str, Any], entry: int) -> list[str]:
    """Walk the lifted ExecuteUbergraph pseudocode from an entry label.

    Follows explicit goto/push labels and stops at a return line. Conditional
    branches are not evaluated here; the lifted linear pseudocode places both
    arms between labels, which is sufficient to locate the PreConstruct call
    sites (the exact call arguments are recovered from the same lift).
    """
    funcs = package.get("functions") or []
    ubergraphs = [f for f in funcs if str(f.get("name", "")).startswith("ExecuteUbergraph")]
    if len(ubergraphs) != 1:
        return []
    lines = ubergraphs[0].get("pseudocode") or []
    labels = {}
    for index, raw in enumerate(lines):
        match = LABEL_RE.match(str(raw).strip())
        if match:
            labels[int(match.group(1))] = index
    pos = labels.get(entry)
    out: list[str] = []
    seen: set[int] = set()
    while pos is not None and 0 <= pos < len(lines) and pos not in seen and len(out) < 5000:
        seen.add(pos)
        line = str(lines[pos]).strip()
        pos += 1
        if LABEL_RE.match(line):
            continue
        out.append(line)
        if line.startswith("return"):
            break
        goto = GOTO_RE.search(line)
        if goto:
            pos = labels.get(int(goto.group(1)))
    return out


def preconstruct_entries(package: dict[str, Any]) -> list[int]:
    entries: list[int] = []
    for func in package.get("functions") or []:
        if func.get("name") != "PreConstruct":
            continue
        for raw in func.get("pseudocode") or []:
            for match in ENTRY_RE.finditer(str(raw)):
                value = int(match.group(1))
                if value not in entries:
                    entries.append(value)
    return entries


def construct_entries(package: dict[str, Any]) -> list[int]:
    entries: list[int] = []
    for func in package.get("functions") or []:
        if func.get("name") != "Construct":
            continue
        for raw in func.get("pseudocode") or []:
            for match in ENTRY_RE.finditer(str(raw)):
                value = int(match.group(1))
                if value not in entries:
                    entries.append(value)
    return entries


def parse_call(line: str) -> dict[str, str] | None:
    match = SET_TEXT_RE.match(line)
    if not match:
        return None
    return {"target": match.group("target"), "argument": match.group("arg")}


def collect_calls(
    lift: dict[str, Any], packages: list[str]
) -> tuple[dict[str, list[dict[str, Any]]], dict[str, list[dict[str, Any]]]]:
    """Return (preconstruct, construct) call sites for the selected packages."""
    preconstruct: dict[str, list[dict[str, Any]]] = {}
    construct: dict[str, list[dict[str, Any]]] = {}
    for name in packages:
        package = lift["packages"][name]
        pre_hits: list[dict[str, Any]] = []
        for entry in preconstruct_entries(package):
            for line in trace_entry(package, entry):
                if ".SetWidthOverride(" in line or ".SetHeightOverride(" in line or ".SetText(" in line:
                    pre_hits.append({"entry": entry, "call": line})
        if pre_hits:
            preconstruct[name] = pre_hits
        con_hits: list[dict[str, Any]] = []
        for entry in construct_entries(package):
            for line in trace_entry(package, entry):
                if ".SetText(" in line:
                    con_hits.append({"entry": entry, "call": line})
        if con_hits:
            construct[name] = con_hits
    return preconstruct, construct


def load_text_object(value: Any) -> dict[str, Any] | None:
    if not isinstance(value, dict) or "text" not in value:
        return None
    out: dict[str, Any] = {
        "history_type": value.get("history_type"),
        "text": value.get("text"),
        "key": value.get("key"),
        "namespace": value.get("namespace"),
    }
    for extra in ("table", "culture_invariant_string", "source_string", "localized_string"):
        if extra in value:
            out[extra] = value.get(extra)
    return out


def load_layouts(index: dict[str, Any]) -> tuple[dict[str, dict[str, Any]], dict[str, str], str]:
    """Load every widget document listed in the layout index."""
    docs: dict[str, dict[str, Any]] = {}
    rel_paths: dict[str, str] = {}
    digest = hashlib.sha256()
    for package in index.get("packages") or []:
        asset = package["asset_name"]
        rel = "analysis/ui/layouts/" + str(package["widget_output"]).replace("\\", "/")
        path = LAYOUTS_DIR / str(package["widget_output"]).replace("\\", "/")
        raw = path.read_bytes()
        docs[asset] = json.loads(raw.decode("utf-8"))
        rel_paths[asset] = rel
        digest.update(package["widget_output"].replace("\\", "/").encode("utf-8"))
        digest.update(b"\0")
        digest.update(raw)
    return docs, rel_paths, digest.hexdigest()


def node_design_text(node: dict[str, Any]) -> dict[str, Any] | None:
    return load_text_object(node.get("text"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)

    lift_raw = LIFT_PATH.read_bytes()
    lift = json.loads(lift_raw.decode("utf-8"))
    index_raw = INDEX_PATH.read_bytes()
    index = json.loads(index_raw.decode("utf-8"))
    docs, rel_paths, layouts_digest = load_layouts(index)
    packages = sorted(lift["packages"].keys())

    preconstruct_calls, construct_calls = collect_calls(lift, packages)

    checks: dict[str, bool] = {}

    # ---- 1. SizeBox class-default templates --------------------------------
    width_templates: set[str] = set()
    height_templates: set[str] = set()
    size_templates: list[dict[str, Any]] = []
    for name in packages:
        hits = preconstruct_calls.get(name) or []
        width_sites = []
        height_sites = []
        other_sites = []
        for hit in hits:
            call = hit["call"]
            w_match = SET_W_RE.match(call)
            h_match = SET_H_RE.match(call)
            if w_match:
                width_sites.append(
                    {
                        "entry": hit["entry"],
                        "label": None,
                        "target": w_match.group("target"),
                        "argument": w_match.group("arg"),
                        "call": call,
                    }
                )
            elif h_match:
                height_sites.append(
                    {
                        "entry": hit["entry"],
                        "label": None,
                        "target": h_match.group("target"),
                        "argument": h_match.group("arg"),
                        "call": call,
                    }
                )
            elif ".SetText(" not in call:
                other_sites.append({"entry": hit["entry"], "call": call})
        if width_sites:
            width_templates.add(name)
        if height_sites:
            height_templates.add(name)
        if not (width_sites or height_sites):
            continue
        doc = docs[name]
        defaults = doc.get("widget_blueprint", {}).get("defaults") or {}
        root = doc["widgets"][0]
        root_props = root.get("properties") or {}
        sizebox_nodes = [
            w for w in doc["widgets"] if w.get("class") == "SizeBox" and w.get("path", "").endswith("SizeBox_0")
        ]
        design_sizebox = None
        if sizebox_nodes:
            props = sizebox_nodes[0].get("properties") or {}
            design_sizebox = {
                "path": sizebox_nodes[0]["path"],
                "width": props.get("WidthOverride"),
                "height": props.get("HeightOverride"),
                "bOverride_WidthOverride": props.get("bOverride_WidthOverride"),
                "bOverride_HeightOverride": props.get("bOverride_HeightOverride"),
            }
        size_templates.append(
            {
                "asset": name,
                "layout_file": rel_paths[name],
                "preconstruct_entries": preconstruct_entries(lift["packages"][name]),
                "width_call_sites": width_sites,
                "height_call_sites": height_sites,
                "other_call_sites": other_sites,
                "root": {
                    "path": root["path"],
                    "class": root["class"],
                    "design_width": root_props.get("WidthOverride"),
                    "design_height": root_props.get("HeightOverride"),
                },
                "design_sizebox": design_sizebox,
                "class_default_width": defaults.get("In Width Override"),
                "class_default_height": defaults.get("In Height Override"),
                "default_overrides_design_sizebox": (
                    design_sizebox is not None
                    and defaults.get("In Width Override") is not None
                    and defaults.get("In Height Override") is not None
                    and (
                        design_sizebox["width"] != defaults.get("In Width Override")
                        or design_sizebox["height"] != defaults.get("In Height Override")
                    )
                ),
            }
        )

    size_template_names = [t["asset"] for t in size_templates]
    checks["five_preconstruct_size_templates"] = set(size_template_names) == set(SIZE_TEMPLATES)
    checks["width_and_height_pairs_complete"] = width_templates == height_templates
    checks["size_templates_have_cdo_defaults"] = all(
        t["class_default_width"] is not None and t["class_default_height"] is not None
        for t in size_templates
    )

    class_defaults = {
        t["asset"]: {
            "class_default_width": t["class_default_width"],
            "class_default_height": t["class_default_height"],
        }
        for t in size_templates
    }

    # ---- 2. Embedded and standalone instances ------------------------------
    instance_rows: list[dict[str, Any]] = []
    standalone_roots: list[dict[str, Any]] = []
    by_template: dict[str, list[str]] = {t["asset"]: [] for t in size_templates}
    for asset in sorted(docs.keys()):
        doc = docs[asset]
        for widget in doc.get("widgets") or []:
            cls = str(widget.get("class", ""))
            if not cls.endswith("_C"):
                continue
            template = cls[:-2]
            if template not in class_defaults:
                continue
            props = widget.get("properties") or {}
            inst_w = props.get("In Width Override")
            inst_h = props.get("In Height Override")
            defaults = class_defaults[template]
            eff_w = inst_w if inst_w is not None else defaults["class_default_width"]
            eff_h = inst_h if inst_h is not None else defaults["class_default_height"]
            relied_width = inst_w is None and defaults["class_default_width"] is not None
            relied_height = inst_h is None and defaults["class_default_height"] is not None
            row = {
                "asset": asset,
                "widget": widget["path"],
                "class": cls,
                "template": template,
                "visibility": widget.get("visibility"),
                "outer_width_override": inst_w,
                "outer_height_override": inst_h,
                "effective_width": eff_w,
                "effective_height": eff_h,
                "reliant_on_class_default_width": relied_width,
                "reliant_on_class_default_height": relied_height,
            }
            instance_rows.append(row)
            by_template[template].append(asset)

    leak_rows = [
        row
        for row in instance_rows
        if row["reliant_on_class_default_width"] or row["reliant_on_class_default_height"]
    ]
    leak_by_asset: dict[str, int] = {}
    for row in leak_rows:
        leak_by_asset[row["asset"]] = leak_by_asset.get(row["asset"], 0) + 1

    # Top-level template assets themselves: PreConstruct applies the class
    # default to the standalone root SizeBox.
    for name in SIZE_TEMPLATES:
        doc = docs[name]
        root = doc["widgets"][0]
        defaults = class_defaults[name]
        standalone_roots.append(
            {
                "asset": name,
                "layout_file": rel_paths[name],
                "root_path": root["path"],
                "design_sizebox_width": (root.get("properties") or {}).get("WidthOverride"),
                "design_sizebox_height": (root.get("properties") or {}).get("HeightOverride"),
                "effective_width": defaults["class_default_width"],
                "effective_height": defaults["class_default_height"],
            }
        )

    checks["leak_instances_25"] = len(leak_rows) == 25
    checks["leak_assets_11"] = len(leak_by_asset) == 11
    # WB_ChoiseSimpleButton is authored as a standalone template with no
    # embedded _C instances in the 101 extracted layout documents.
    checks["standalone_only_choise_simple_button"] = len(by_template["WB_ChoiseSimpleButton"]) == 0
    checks["other_size_templates_have_host_instances"] = all(
        len(by_template[name]) > 0 for name in SIZE_TEMPLATES if name != "WB_ChoiseSimpleButton"
    )

    # ---- 3. Promoted FText bindings ----------------------------------------
    # Collect all simple parameter SetText calls reachable from PreConstruct,
    # plus Construct-only bindings that the runtime models explicitly.
    preconstruct_set_text_calls: list[dict[str, Any]] = []
    for name in packages:
        for hit in preconstruct_calls.get(name) or []:
            if ".SetText(" in hit["call"]:
                call = parse_call(hit["call"])
                preconstruct_set_text_calls.append(
                    {
                        "package": name,
                        "entry": hit["entry"],
                        "target": call["target"] if call else None,
                        "argument": call["argument"] if call else None,
                        "call": hit["call"],
                        "simple_parameter": bool(
                            call
                            and IDENT_RE.match(call["target"])
                            and PROPERTY_RE.match(call["argument"])
                        ),
                    }
                )

    simple_pre_bindings: dict[str, dict[str, str]] = {}
    for item in preconstruct_set_text_calls:
        if item["simple_parameter"]:
            simple_pre_bindings.setdefault(item["package"], item)
    construct_bindings: dict[str, dict[str, str]] = {}
    for name in packages:
        for hit in construct_calls.get(name) or []:
            call = parse_call(hit["call"])
            if call and IDENT_RE.match(call["target"]) and PROPERTY_RE.match(call["argument"]):
                construct_bindings.setdefault(
                    name, {"target": call["target"], "argument": call["argument"], "call": hit["call"]}
                )

    promoted: list[dict[str, Any]] = []
    promoted_ok = True
    for widget_name in sorted(PROMOTED_TEXT_EXPECTED.keys()):
        expected = PROMOTED_TEXT_EXPECTED[widget_name]
        binding = (
            simple_pre_bindings.get(widget_name)
            if expected["in_preconstruct"]
            else construct_bindings.get(widget_name)
        )
        binding_ok = bool(
            binding
            and binding["target"] == expected["target"]
            and binding["argument"] == expected["property"]
        )
        promoted_ok = promoted_ok and binding_ok
        doc = docs[widget_name]
        defaults = doc.get("widget_blueprint", {}).get("defaults") or {}
        default_value = defaults.get(expected["property"])
        cdo_default = load_text_object(default_value)
        target_nodes = [
            w for w in doc["widgets"] if w.get("name") == expected["target"]
        ]
        target_node = target_nodes[0] if target_nodes else None
        host_instances: list[dict[str, Any]] = []
        cls_suffix = widget_name + "_C"
        for asset in sorted(docs.keys()):
            host = docs[asset]
            for widget in host.get("widgets") or []:
                if widget.get("class") != cls_suffix:
                    continue
                props = widget.get("properties") or {}
                provided = props.get(expected["property"])
                provided_text = load_text_object(provided)
                host_instances.append(
                    {
                        "asset": asset,
                        "widget": widget["path"],
                        "visibility": widget.get("visibility"),
                        "property_supplied": expected["property"] in props,
                        "instance_value": provided_text,
                        "effective_text": provided_text if provided_text is not None else cdo_default,
                        "effective_source": "instance" if provided_text is not None else "class_default",
                    }
                )
        promoted.append(
            {
                "widget": widget_name,
                "layout_file": rel_paths[widget_name],
                "property": expected["property"],
                "target_node": expected["target"],
                "target_path": target_node["path"] if target_node else None,
                "target_class": target_node["class"] if target_node else None,
                "in_preconstruct": expected["in_preconstruct"],
                "preconstruct_entries": preconstruct_entries(lift["packages"][widget_name]),
                "binding_call": binding["call"] if binding else None,
                "binding_entry": (
                    next(
                        (
                            hit["entry"]
                            for hit in (preconstruct_calls.get(widget_name) or [])
                            if hit["call"] == binding["call"]
                        ),
                        None,
                    )
                    if binding and expected["in_preconstruct"]
                    else (
                        next(
                            (
                                hit["entry"]
                                for hit in (construct_calls.get(widget_name) or [])
                                if hit["call"] == binding["call"]
                            ),
                            None,
                        )
                        if binding
                        else None
                    )
                ),
                "binding_verified": binding_ok,
                "design_text": node_design_text(target_node) if target_node else None,
                "class_default_present": cdo_default is not None,
                "class_default_text": cdo_default,
                "host_instance_count": len(host_instances),
                "host_instances": host_instances,
            }
        )
    checks["promoted_text_bindings_match_runtime"] = promoted_ok

    # The runtime does not model WB_CommonDialogue_ForSearch's struct member
    # reads (InteractPointData.*) or WB_GameOver_StatusUp/WB_Title computed
    # values as promoted text; record them as observed non-simple PreConstruct
    # SetText calls for transparency.
    non_simple_preconstruct_set_text = [
        item for item in preconstruct_set_text_calls if not item["simple_parameter"]
    ]

    # ---- 4. OperateGuide focused evidence ----------------------------------
    guide_doc = docs["WB_Common_OperateGuide"]
    guide_item = next(p for p in promoted if p["widget"] == "WB_Common_OperateGuideItem")
    guide_item_doc = docs["WB_Common_OperateGuideItem"]
    glyph_node = next(
        (w for w in guide_item_doc["widgets"] if w.get("name") == "GlyphText"), None
    )
    guide_host_items = [
        w
        for w in guide_doc["widgets"]
        if w.get("class") == "WB_Common_OperateGuideItem_C"
    ]
    operate_guide = {
        "host_asset": "WB_Common_OperateGuide",
        "host_layout_file": rel_paths["WB_Common_OperateGuide"],
        "template": "WB_Common_OperateGuideItem",
        "template_layout_file": rel_paths["WB_Common_OperateGuideItem"],
        "preconstruct_entry": 10,
        "call": "TextBlock_54.SetText(In Text)",
        "target_node": guide_item["target_path"],
        "target_class": guide_item["target_class"],
        "design_text": guide_item["design_text"],
        "class_default_text": guide_item["class_default_text"],
        "controller_glyph_placeholder": {
            "path": glyph_node["path"] if glyph_node else None,
            "class": glyph_node["class"] if glyph_node else None,
            "text": node_design_text(glyph_node) if glyph_node else None,
            "font_name": ((glyph_node or {}).get("font") or {}).get("FontObject", {}).get("name"),
        },
        "instances": [
            {
                "widget": w["path"],
                "outer_in_text": load_text_object((w.get("properties") or {}).get("In Text")),
                "effective_text": (
                    load_text_object((w.get("properties") or {}).get("In Text"))
                    or guide_item["class_default_text"]
                ),
                "source": (
                    "instance"
                    if load_text_object((w.get("properties") or {}).get("In Text")) is not None
                    else "class_default"
                ),
            }
            for w in guide_host_items
        ],
    }
    checks["operate_guide_three_items"] = len(guide_host_items) == 3
    checks["operate_guide_target_is_textblock_54"] = (
        guide_item["target_path"] == "HorizontalBox_22/TextBlock_54"
        and guide_item["target_class"] == "TextBlock"
    )
    checks["operate_guide_cdo_select"] = bool(
        guide_item["class_default_text"]
        and guide_item["class_default_text"].get("text") == "選択"
        and guide_item["class_default_text"].get("key")
        == "1750907248CB0D6C326F3F989A7AA8C7"
    )
    checks["operate_guide_glyph_stays_umg_default"] = bool(
        node_design_text(glyph_node)
        and node_design_text(glyph_node).get("key") == "TextBlockDefaultValue"
    )

    # ---- Emit evidence ------------------------------------------------------
    evidence: dict[str, Any] = {
        "schema": SCHEMA,
        "generator": {
            "tool": "tools/ui/agent43_preconstruct_audit.py",
            "version": "1.0.0",
        },
        "inputs": {
            "umg_bytecode_lift": {
                "path": "analysis/ui/umg_bytecode_lift.json",
                "sha256": sha256_bytes(lift_raw),
            },
            "layouts_index": {
                "path": "analysis/ui/layouts/index.json",
                "sha256": sha256_bytes(index_raw),
            },
            "layouts_digest": layouts_digest,
            "layout_files": len(docs),
        },
        "bytecode": {
            "packages_scanned": len(packages),
            "preconstruct_entry_count": sum(
                len(preconstruct_entries(lift["packages"][name])) for name in packages
            ),
            "preconstruct_set_text_calls": preconstruct_set_text_calls,
            "preconstruct_simple_parameter_bindings": [
                {
                    "package": item["package"],
                    "entry": item["entry"],
                    "target": item["target"],
                    "argument": item["argument"],
                    "call": item["call"],
                }
                for item in preconstruct_set_text_calls
                if item["simple_parameter"]
            ],
            "preconstruct_non_simple_set_text_calls": non_simple_preconstruct_set_text,
            "construct_simple_parameter_bindings": [
                {
                    "package": name,
                    "call": binding["call"],
                    "target": binding["target"],
                    "argument": binding["argument"],
                }
                for name, binding in sorted(construct_bindings.items())
            ],
        },
        "size_override_templates": size_templates,
        "standalone_template_roots": standalone_roots,
        "embedded_instances": {
            "total": len(instance_rows),
            "class_default_reliant_instances": len(leak_rows),
            "class_default_reliant_assets": sorted(leak_by_asset.keys()),
            "class_default_reliant_by_asset": dict(sorted(leak_by_asset.items())),
            "instances_relying_on_class_default": leak_rows,
            "by_template": {
                name: {"count": len(by_template[name]), "assets": sorted(set(by_template[name]))}
                for name in SIZE_TEMPLATES
            },
            "all_instances": instance_rows,
        },
        "promoted_text_bindings": promoted,
        "operate_guide_item": operate_guide,
        "checks": dict(sorted(checks.items())),
        "checks_passed": all(checks.values()),
    }

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(evidence, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
        newline="\n",
    )

    print(f"wrote {args.out}")
    print(
        f"packages={len(packages)} size_templates={len(size_templates)} "
        f"embedded_instances={len(instance_rows)} "
        f"class_default_reliant={len(leak_rows)} assets={len(leak_by_asset)}"
    )
    failed = [name for name, ok in sorted(checks.items()) if not ok]
    if failed:
        print("FAILED CHECKS: " + ", ".join(failed), file=sys.stderr)
        return 1 if args.check else 0
    print(f"checks: {len(checks)} passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
