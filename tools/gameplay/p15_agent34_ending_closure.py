#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""p15 helper (agent-34): B-T29 Blueprint ending trigger static closure.

Deterministic analysis tool for the ``B-T29-BLUEPRINT-ENDING-TRIGGER`` blocker
of p05 / p15. It builds and checks compact derived evidence proving (or
disproving) reachability of the Blueprint ending ability assets
``GA_MainGameState_Ending`` / ``_01`` / ``_02`` in the shipped Windows UE 5.8
build, and records the shipped ending path that is actually referenced.

The committed evidence is ``analysis/gameplay/p15_agent34_ending_closure.json``.

Derivation inputs (raw probe/scan/exe outputs stay in the temp workspace and
are identified by sha256 only):
  * ``--state-probe`` : fresh StateProbe output over 31 assets (all 22
    GA_MainGameState_* assets, Ending/_01/_02, WB_Ending_Kari, WB_Ending,
    DA_LocalizeTextData_EndingCall, DA_LevelLook_L4, T_ENDING_000,
    DA_StaffRoll_Ending, DT_StaffRoll_Ending, DA_MainGameRule and
    CS_Battle_GameOver).
  * ``--import-scan`` : fresh P15Probe IoPackage.ImportMap + NameMap scan over
    all 4201 cooked .uasset/.umap packages (pattern ``GA_MainGameState_|WB_Ending``).
  * ``--exe`` : original shipping exe (never committed): PE string scan, raw
    .text E8 rel32 caller scan, qword data refs and Capstone disassembly of
    the transition resolver 0x144d38f20, TransitionToNextState 0x144e03940,
    the resolver UFunction thunk 0x144ccea50, AchieveEnding 0x144e051a0 and its
    two callers, plus ShowEnding 0x144d86610 / HideEnding 0x144d7f010 anchors.
  * Committed repo inputs: ``analysis/gameplay/event_scripts_decoded.json``,
    ``analysis/gameplay/bar_state_machine_recovered.json``,
    ``analysis/gameplay/blueprint_probe.json`` and
    ``analysis/iostore/packages.jsonl``.

Usage (from the repository root):
  # Rebuild the compact derived evidence (requires raw temp inputs + original exe):
  python -X utf8 tools/gameplay/p15_agent34_ending_closure.py --emit \\
      --state-probe <state_probe.json> --import-scan <import_scan_all.json> \\
      --exe <PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe> \\
      --out analysis/gameplay/p15_agent34_ending_closure.json

  # Offline invariant/self-digest/repo re-derivation check (stdlib only):
  python -X utf8 tools/gameplay/p15_agent34_ending_closure.py --check

  # Additionally re-scan the original exe and compare all exe facts:
  python -X utf8 tools/gameplay/p15_agent34_ending_closure.py --check \\
      --verify-exe --exe <PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe>

Exit code 0 means OK; 1 means a mismatch (details are printed).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import struct
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
SCHEMA = "dgps4.p15_agent34_ending_closure/1"
TASK = "p15"
HELPER = "agent-34"
SLICE = "B-T29-BLUEPRINT-ENDING-TRIGGER"
DEFAULT_EVIDENCE = REPO_ROOT / "analysis" / "gameplay" / "p15_agent34_ending_closure.json"
EXE_LABEL = "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"

STATE_ASSET_RE = re.compile(r"GA_MainGameState_([A-Za-z0-9_]+)\.uasset$")
STATE_CLASS_PATH_RE = re.compile(
    r"/State/(?:ED/)?GA_MainGameState_([A-Za-z0-9_]+)\.GA_MainGameState_[A-Za-z0-9_]+_C"
)
ENDING_STATES = ("Ending", "Ending_01", "Ending_02")
ENDING_COMMAND_CLASSES = (
    "BCS_ChobiCommand_AchieveEnding",
    "BCS_ChobiCommand_ShowEnding",
    "BCS_ChobiCommand_HideEnding",
)
ENDING_CONDITION_CLASSES = (
    "BCS_ChobiCondition_EndingReachedThisRun",
    "BCS_ChobiCondition_EndingAchieved",
    "BCS_ChobiCondition_OneNightEnding",
)
ENDING_TEXT_TABLE = "DA_LocalizeTextData_EndingCall"
EXPECTED_ENDING_KEYS = [
    "END_000",
    "END_000_VOICE",
    "END_010",
    "END_010_VOICE",
    "END_020",
    "END_020_VOICE",
    "END_030",
    "END_030_VOICE",
    "END_040",
    "END_040_VOICE",
    "END_050",
    "END_050_VOICE",
    "END_060",
    "END_060_VOICE",
    "END_070",
    "END_070_VOICE",
    "END_080",
    "END_080_VOICE",
    "END_090",
    "END_090_VOICE",
    "END_100",
    "END_100_VOICE",
    "END_HEADING_BAD",
    "END_HEADING_TRUE_Q",
    "END_HEADING_TRUE",
    "END_HEADING_HAPPY",
]
ENDING_HEADING_KEYS = {
    "END_HEADING_BAD",
    "END_HEADING_TRUE_Q",
    "END_HEADING_TRUE",
    "END_HEADING_HAPPY",
}

# Native anchors in the shipped Windows exe (image base 0x140000000).
ANCHORS = {
    "transition_to_next_state": 0x144E03940,
    "transition_resolver": 0x144D38F20,
    "resolver_exec_thunk": 0x144CCEA50,
    "achieve_ending_impl": 0x144E051A0,
    "achieve_ending_exec_thunk": 0x144D1AB70,
    "achieve_ending_command_wrapper": 0x144D72190,
    "show_ending": 0x144D86610,
    "hide_ending": 0x144D7F010,
}
ANCHOR_RANGES = {
    "transition_to_next_state": (0x144E03940, 0x144E03A6B),
    "transition_resolver": (0x144D38F20, 0x144D39048),
    "resolver_exec_thunk": (0x144CCEA50, 0x144CCED27),
    "achieve_ending_exec_thunk": (0x144D1AB70, 0x144D1ABF3),
    "achieve_ending_command_wrapper": (0x144D72190, 0x144D723AE),
    "show_ending": (0x144D86610, 0x144D8693D),
    "hide_ending": (0x144D7F010, 0x144D7F1EB),
}
ABSENT_STRING_PROBES = [
    "GA_MainGameState_Ending",
    "GA_MainGameState_",
    "Ending_01",
    "Ending_02",
    "WB_Ending_Kari",
    "WB_Ending",
    "EndingCall",
    "MainGame/State/ED",
    "GA_MainGameState_Start",
]
PRESENT_STRING_PROBES = [
    "AchieveEnding",
    "ShowEnding",
    "HideEnding",
    "NextStateAbilityClass",
    "TransitionToNextState",
    "GetDisplayText",
]
ENDING_COMMAND_STRING_PROBES = [
    "BCS_ChobiCommand_AchieveEnding",
    "BCS_ChobiCommand_ShowEnding",
    "BCS_ChobiCommand_HideEnding",
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> tuple[str, int]:
    data = Path(path).read_bytes()
    return sha256_bytes(data), len(data)


def read_json(path: Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def compute_self_digest(payload: dict[str, Any]) -> str:
    body = {k: v for k, v in payload.items() if k != "self_digest"}
    return "sha256:" + sha256_bytes(canonical_json(body).encode("utf-8"))


def _hex(value: int) -> str:
    return f"0x{value:x}"


def _r6(value: Any) -> Any:
    if isinstance(value, float):
        return round(value, 6)
    return value


def _props_dict(props: Any) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for item in props or []:
        if isinstance(item, dict) and "name" in item:
            out[item["name"]] = item.get("value")
    return out


def _asset_by_basename(state_probe: dict[str, Any], basename: str) -> dict[str, Any]:
    for asset in state_probe.get("assets", []):
        if str(asset.get("file", "")).endswith("/" + basename):
            return asset
    raise KeyError(f"asset not loaded in state probe: {basename}")


def _state_id_from_asset(file_path: str) -> str:
    basename = file_path.rsplit("/", 1)[-1]
    m = STATE_ASSET_RE.search(basename)
    if not m:
        raise ValueError(f"not a main game state asset: {file_path}")
    return m.group(1)


def _state_target_from_raw(raw: Any) -> str | None:
    if not isinstance(raw, str):
        return None
    m = STATE_CLASS_PATH_RE.search(raw)
    return m.group(1) if m else None


def _blueprint_parents(blueprint_probe: dict[str, Any]) -> dict[str, dict[str, Any]]:
    wanted = {
        "Bacchus/Gameplay/MainGame/State/ED/GA_MainGameState_Ending.uasset": "Ending",
        "Bacchus/Gameplay/MainGame/State/ED/GA_MainGameState_Ending_01.uasset": "Ending_01",
        "Bacchus/Gameplay/MainGame/State/ED/GA_MainGameState_Ending_02.uasset": "Ending_02",
        "Bacchus/Gameplay/MainGame/State/ED/WB_Ending_Kari.uasset": "WB_Ending_Kari",
        "Bacchus/Art/UI/Ending/WB_Ending.uasset": "WB_Ending",
    }
    out: dict[str, dict[str, Any]] = {}
    for entry in blueprint_probe.get("entries", []):
        key = wanted.get(entry.get("asset"))
        if key:
            out[key] = {
                "asset": entry.get("asset"),
                "generated_class": entry.get("generated_class"),
                "kind": entry.get("kind"),
                "parent": entry.get("parent"),
                "parent_evidence": entry.get("parent_evidence"),
                "export_count": entry.get("export_count"),
                "function_count": entry.get("function_count"),
                "script_expressions": entry.get("script_expressions"),
            }
    return out


def _state_import_targets(import_scan: dict[str, Any]) -> dict[str, dict[str, list[str]]]:
    """Map state asset file -> state class targets and ending helper imports."""
    out: dict[str, dict[str, set[str]]] = {}
    for match in import_scan.get("import_matches", []):
        file_name = match.get("file", "")
        base = file_name.rsplit("/", 1)[-1]
        if not base.startswith("GA_MainGameState_"):
            continue
        slot = out.setdefault(file_name, {"state": set(), "helpers": set()})
        m = STATE_CLASS_PATH_RE.search(str(match.get("path", "")))
        if m:
            slot["state"].add(m.group(1))
        elif "WB_Ending_Kari." in str(match.get("path", "")):
            slot["helpers"].add("WB_Ending_Kari")
        if "WB_Ending_Kari." in str(match.get("path", "")):
            slot["helpers"].add("WB_Ending_Kari")
    return {
        k: {"state": sorted(v["state"]), "helpers": sorted(v["helpers"])}
        for k, v in sorted(out.items())
    }


def derive_state_graph(state_probe: dict[str, Any], import_scan: dict[str, Any]) -> dict[str, Any]:
    state_assets = sorted(
        [
            a
            for a in state_probe.get("assets", [])
            if str(a.get("file", "")).rsplit("/", 1)[-1].startswith("GA_MainGameState_")
            and str(a.get("file", "")).endswith(".uasset")
        ],
        key=lambda a: _state_id_from_asset(a["file"]),
    )
    imports_map = _state_import_targets(import_scan)
    states: list[dict[str, Any]] = []
    next_links: dict[str, str] = {}
    object_const_links: dict[str, list[str]] = {}
    for asset in state_assets:
        sid = _state_id_from_asset(asset["file"])
        exports = asset.get("exports", [])
        class_name = None
        for exp in exports:
            if exp.get("export_type") == "BlueprintGeneratedClass":
                class_name = exp.get("name")
                break
        cdo = None
        for exp in exports:
            if str(exp.get("name", "")).startswith("Default__") and exp.get("properties") is not None:
                cdo = exp
                break
        props = _props_dict(cdo.get("properties") if cdo else [])
        next_raw = props.get("NextStateAbilityClass")
        next_target = _state_target_from_raw(next_raw)
        if next_target and next_target != sid:
            next_links[sid] = next_target
        obj_refs: set[str] = set()
        for exp in exports:
            summary = exp.get("summary") or {}
            for item in summary.get("object_consts") or []:
                m = STATE_CLASS_PATH_RE.search(str(item))
                if m:
                    obj_refs.add(m.group(1))
        obj_links = sorted(x for x in obj_refs if x != sid)
        if obj_links:
            object_const_links[sid] = obj_links
        imp = imports_map.get(asset["file"], {"state": [], "helpers": []})
        imported_state = sorted(x for x in imp["state"] if x != sid)
        functions = [e for e in exports if e.get("export_type") == "Function"]
        script_expressions = sum(int(e.get("script_expression_count") or 0) for e in exports)
        ending_id = props.get("Ending ID", props.get("EndingID"))
        ending_name = props.get("Ending Name", props.get("EndingName"))
        state_name = props.get("StateName")
        states.append(
            {
                "id": sid,
                "asset_file": asset["file"],
                "class_name": class_name,
                "export_count": len(exports),
                "function_count": len(functions),
                "script_expressions": script_expressions,
                "state_name": state_name,
                "ending_id": ending_id,
                "ending_name": ending_name,
                "next_state_ability_class_raw": next_raw,
                "next_state_target": next_target,
                "object_const_state_refs": sorted(obj_refs),
                "object_const_links": obj_links,
                "imported_state_targets": imported_state,
                "imported_ending_helpers": imp["helpers"],
                "outbound_targets": sorted(
                    set(obj_links + ([next_target] if next_target else []))
                ),
                "is_ending_state": sid in ENDING_STATES,
            }
        )
    inbound: dict[str, list[str]] = {s["id"]: [] for s in states}
    for sid, target in next_links.items():
        if target in inbound and target != sid:
            inbound[target].append(sid)
    for sid, targets in object_const_links.items():
        for target in targets:
            if target in inbound and target != sid:
                inbound[target].append(sid)
    inbound = {k: sorted(set(v)) for k, v in inbound.items()}
    states_without_outbound = [s["id"] for s in states if not s["outbound_targets"]]
    import_consistency: dict[str, bool] = {}
    for s in states:
        if s["id"] in ("Ending_01", "Ending_02"):
            # Subclassing imports the abstract Ending parent class; no transition.
            import_consistency[s["id"]] = (
                s["imported_state_targets"] == ["Ending"] and not s["outbound_targets"]
            )
        else:
            import_consistency[s["id"]] = (
                s["imported_state_targets"] == s["outbound_targets"]
            )
    return {
        "state_count": len(states),
        "next_state_link_count": len(next_links),
        "states": states,
        "next_state_links": next_links,
        "object_const_links": object_const_links,
        "states_without_outbound_links": states_without_outbound,
        "ending_state_inbound_links": {sid: inbound.get(sid, []) for sid in ENDING_STATES},
        "ending_state_outbound_links": {
            sid: {
                "next": next_links.get(sid),
                "object_const": object_const_links.get(sid, []),
            }
            for sid in ENDING_STATES
        },
        "import_scan_matches_outbound_links": import_consistency,
        "ending_base_class_importers_from_inheritance": sorted(
            {
                s["asset_file"]
                for s in states
                if s["id"] in ("Ending_01", "Ending_02")
                and "Ending" in s["imported_state_targets"]
            }
        ),
    }


def derive_package_scan(import_scan: dict[str, Any]) -> dict[str, Any]:
    matches = import_scan.get("import_matches", [])
    name_matches = import_scan.get("name_matches", [])
    importer_counts: dict[str, int] = {}
    for m in matches:
        f = m.get("file", "")
        importer_counts[f] = importer_counts.get(f, 0) + 1
    imports = [
        {
            "file": m.get("file"),
            "import_index": m.get("import_index"),
            "name": m.get("name"),
            "path": m.get("path"),
            "full": m.get("full"),
            "class": m.get("class"),
        }
        for m in sorted(
            matches,
            key=lambda x: (str(x.get("file")), int(x.get("import_index") or 0)),
        )
    ]
    names = [
        {"file": m.get("file"), "names": sorted(m.get("names") or [])}
        for m in sorted(name_matches, key=lambda x: str(x.get("file")))
    ]

    def importers_for(name: str) -> list[str]:
        return sorted({m["file"] for m in imports if m.get("name") == name})

    def external_importers_for(name: str, self_file: str) -> list[str]:
        return sorted(
            {m["file"] for m in imports if m.get("name") == name and m.get("file") != self_file}
        )

    ending_asset_files = {
        "Ending": "Bacchus/Gameplay/MainGame/State/ED/GA_MainGameState_Ending.uasset",
        "Ending_01": "Bacchus/Gameplay/MainGame/State/ED/GA_MainGameState_Ending_01.uasset",
        "Ending_02": "Bacchus/Gameplay/MainGame/State/ED/GA_MainGameState_Ending_02.uasset",
        "WB_Ending_Kari": "Bacchus/Gameplay/MainGame/State/ED/WB_Ending_Kari.uasset",
    }
    target_imports: dict[str, Any] = {}
    for label, class_name, cdo_name in [
        ("Ending", "GA_MainGameState_Ending_C", "Default__GA_MainGameState_Ending_C"),
        ("Ending_01", "GA_MainGameState_Ending_01_C", "Default__GA_MainGameState_Ending_01_C"),
        ("Ending_02", "GA_MainGameState_Ending_02_C", "Default__GA_MainGameState_Ending_02_C"),
        (
            "WB_Ending_Kari",
            "WB_Ending_Kari_C",
            "Default__WB_Ending_Kari_C",
        ),
    ]:
        self_file = ending_asset_files[label]
        all_importers = sorted(set(importers_for(class_name)) | set(importers_for(cdo_name)))
        target_imports[label] = {
            "class_name": class_name,
            "cdo_name": cdo_name,
            "class_importers": importers_for(class_name),
            "cdo_importers": importers_for(cdo_name),
            "all_importers": all_importers,
            "external_importers": sorted(x for x in all_importers if x != self_file),
        }
    # NameMap hits for Ending_01 / Ending_02 outside their own package.
    name_hits_outside_self: list[dict[str, Any]] = []
    for label, self_file in [
        ("Ending_01", ending_asset_files["Ending_01"]),
        ("Ending_02", ending_asset_files["Ending_02"]),
    ]:
        token = f"GA_MainGameState_{label}"
        hits = [
            {"file": m["file"], "names": [n for n in m["names"] if token in n]}
            for m in names
            if m["file"] != self_file and any(token in n for n in m["names"])
        ]
        name_hits_outside_self.extend(hits)
    non_state_name_files = sorted(
        m["file"]
        for m in names
        if "/State/GA_MainGameState_" not in m["file"]
        and "/State/ED/GA_MainGameState_" not in m["file"]
    )
    return {
        "schema": import_scan.get("schema"),
        "pattern": import_scan.get("pattern"),
        "packages_scanned": import_scan.get("packages_scanned"),
        "packages_failed": import_scan.get("packages_failed"),
        "errors": import_scan.get("errors", []),
        "import_match_count": len(imports),
        "importers_count": len(importer_counts),
        "name_match_count": len(names),
        "importers": dict(sorted(importer_counts.items())),
        "imports": imports,
        "name_matches": names,
        "ending_target_imports": target_imports,
        "ending_01_02_name_hits_outside_self": name_hits_outside_self,
        "non_state_name_match_files": non_state_name_files,
        "elapsed_seconds": import_scan.get("elapsed_seconds"),
    }


def _extract_text_const(kismet_lines: list[str]) -> dict[str, Any]:
    for line in kismet_lines:
        m_key = re.search(r'KeyString:EX_StringConst\(Value="([0-9A-Fa-f]+)"\)', line)
        if not m_key:
            continue
        m_src = re.search(r'SourceString:EX_(?:Unicode)?StringConst\(Value="([^"]*)"\)', line)
        return {
            "key": m_key.group(1).upper(),
            "source_string": m_src.group(1) if m_src else "",
        }
    return {"key": None, "source_string": None}


def derive_blueprint_ending_assets(
    state_probe: dict[str, Any], blueprint_probe: dict[str, Any]
) -> dict[str, Any]:
    parents = _blueprint_parents(blueprint_probe)
    out: dict[str, Any] = {}
    for sid in ENDING_STATES:
        basename = f"GA_MainGameState_{sid}.uasset"
        asset = _asset_by_basename(state_probe, basename)
        exports = asset.get("exports", [])
        functions = [
            {
                "name": e.get("name"),
                "script_expression_count": e.get("script_expression_count"),
                "kismet_count": len(e.get("kismet") or []),
            }
            for e in exports
            if e.get("export_type") == "Function"
        ]
        cdo = next(
            e for e in exports if str(e.get("name", "")).startswith("Default__")
        )
        cdo_props = _props_dict(cdo.get("properties"))
        class_exp = next(e for e in exports if e.get("export_type") == "BlueprintGeneratedClass")
        entry: dict[str, Any] = {
            "asset_file": asset["file"],
            "package": asset.get("package"),
            "class_name": class_exp.get("name"),
            "parent": parents.get(sid, {}).get("parent"),
            "parent_evidence": parents.get(sid, {}).get("parent_evidence"),
            "export_count": len(exports),
            "function_count": len(functions),
            "script_expressions": sum(
                int(e.get("script_expression_count") or 0) for e in exports
            ),
            "functions": functions,
            "cdo_name": cdo.get("name"),
            "ending_id": cdo_props.get("Ending ID"),
            "ending_name": cdo_props.get("Ending Name"),
            "cdo_property_names": sorted(cdo_props.keys()),
            "export_names": [e.get("name") for e in exports],
        }
        if sid == "Ending":
            fn = next(
                e
                for e in exports
                if e.get("export_type") == "Function" and e.get("name") == "GetDisplayText"
            )
            ks = list(fn.get("kismet") or [])
            text_const = _extract_text_const(ks)
            fmt_args: list[str] = []
            for line in ks:
                m = re.search(r'EX_StringConst\(Value="(Name|ID)"\)', line)
                if m and m.group(1) not in fmt_args:
                    fmt_args.append(m.group(1))
            entry["get_display_text"] = {
                "export_index": fn.get("export_index"),
                "script_expression_count": fn.get("script_expression_count"),
                "kismet_count": len(ks),
                "format_key": text_const["key"],
                "format_source": text_const["source_string"],
                "format_arguments_ordered": fmt_args,
                "summary_calls": (fn.get("summary") or {}).get("calls", []),
            }
        elif sid == "Ending_01":
            ug = next(
                e
                for e in exports
                if e.get("name") == "ExecuteUbergraph_GA_MainGameState_Ending_01"
            )
            ks = list(ug.get("kismet") or [])
            create_lines = [
                (i, k)
                for i, k in enumerate(ks)
                if "WidgetBlueprintLibrary:Create" in k and "WB_Ending_Kari" in k
            ]
            set_int_lines = [
                (i, k)
                for i, k in enumerate(ks)
                if "SetIntPropertyByName" in k and 'EX_NameConst(Value=Ending ID)' in k
            ]
            set_text_lines = [
                (i, k)
                for i, k in enumerate(ks)
                if "SetTextPropertyByName" in k and 'EX_NameConst(Value=Message)' in k
            ]
            add_lines = [
                (i, k)
                for i, k in enumerate(ks)
                if "UserWidget:AddToPlayerScreen" in k
            ]
            k2_parent_calls = [
                (i, k)
                for i, k in enumerate(ks)
                if "GameplayAbility:K2_ActivateAbility" in k
            ]
            text_const = _extract_text_const(ks)
            self_id_var = any(
                "EX_InstanceVariable" in k and "Path:[Ending ID]" in k
                for _, k in set_int_lines
            )
            k2_override = next(
                e
                for e in exports
                if e.get("export_type") == "Function" and e.get("name") == "K2_ActivateAbility"
            )
            entry["k2_activate_ability"] = {
                "export_index": k2_override.get("export_index"),
                "script_expression_count": k2_override.get("script_expression_count"),
                "calls": (k2_override.get("summary") or {}).get("calls", []),
            }
            entry["ubergraph"] = {
                "export_index": ug.get("export_index"),
                "script_expression_count": ug.get("script_expression_count"),
                "kismet_count": len(ks),
                "create_wb_ending_kari": {
                    "count": len(create_lines),
                    "kismet_indices": [i for i, _ in create_lines],
                    "target_object_const": "WidgetBlueprintGeneratedClass'/Game/Bacchus/Gameplay/MainGame/State/ED/WB_Ending_Kari.WB_Ending_Kari_C'",
                },
                "set_ending_id": {
                    "count": len(set_int_lines),
                    "kismet_indices": [i for i, _ in set_int_lines],
                    "value_source": "self.Ending ID (inherited CDO Ending ID=1)"
                    if self_id_var
                    else "constant/other",
                },
                "message_text_key": text_const["key"],
                "message_source_string": text_const["source_string"],
                "set_message_count": len(set_text_lines),
                "set_message_kismet_indices": [i for i, _ in set_text_lines],
                "add_to_player_screen_count": len(add_lines),
                "add_to_player_screen_kismet_indices": [i for i, _ in add_lines],
                "calls_parent_k2_activate_ability_count": len(k2_parent_calls),
                "summary_calls": (ug.get("summary") or {}).get("calls", []),
            }
        else:
            entry["has_functions"] = bool(functions)
        out[sid] = entry
    return out


def derive_wb_ending_kari(
    state_probe: dict[str, Any], blueprint_probe: dict[str, Any]
) -> dict[str, Any]:
    parents = _blueprint_parents(blueprint_probe)
    asset = _asset_by_basename(state_probe, "WB_Ending_Kari.uasset")
    exports = asset.get("exports", [])
    ug = next(e for e in exports if e.get("name") == "ExecuteUbergraph_WB_Ending_Kari")
    ks = list(ug.get("kismet") or [])
    joined = "\n".join(ks)
    text_const = _extract_text_const(ks)
    create_wb_gameover = any(
        "WidgetBlueprintLibrary:Create" in k and "WB_GameOver.WB_GameOver_C" in k for k in ks
    )
    run_script_match = re.search(r"CBS_ScriptAsset'([^']+)'", joined)
    run_script_asset = run_script_match.group(1) if run_script_match else None
    set_text_targets: list[str] = []
    for k in ks:
        if "VirtualFunctionName=SetText" in k:
            m = re.search(r"Path:\[(TextBlock_[A-Za-z0-9_]+)\]", k)
            if m and m.group(1) not in set_text_targets:
                set_text_targets.append(m.group(1))
    delay_seconds = None
    for k in ks:
        if "KismetSystemLibrary:Delay" in k:
            m = re.search(r"EX_FloatConst\(Value=([0-9.]+)\)", k)
            if m:
                delay_seconds = _r6(float(m.group(1)))
    instance_vars: list[str] = []
    for k in ks:
        for m in re.finditer(
            r"EX_InstanceVariable\(Variable=\{New:\{Path:\[([A-Za-z0-9_ ]+)\] ResolvedOwner:WidgetBlueprintGeneratedClass",
            k,
        ):
            if m.group(1) not in instance_vars:
                instance_vars.append(m.group(1))
    widgets = sorted(
        e.get("name")
        for e in exports
        if str(e.get("name", "")).startswith("TextBlock_")
    )
    functions = [
        {
            "name": e.get("name"),
            "script_expression_count": e.get("script_expression_count"),
            "kismet_count": len(e.get("kismet") or []),
            "calls": (e.get("summary") or {}).get("calls", []),
        }
        for e in exports
        if e.get("export_type") == "Function"
    ]
    return {
        "asset_file": asset["file"],
        "package": asset.get("package"),
        "class_name": "WB_Ending_Kari_C",
        "parent": parents.get("WB_Ending_Kari", {}).get("parent"),
        "export_count": len(exports),
        "function_count": len(functions),
        "functions": functions,
        "textblock_widgets": widgets,
        "has_end_id_textblock": "TextBlock_EndingID" in widgets,
        "has_end_message_textblock": "TextBlock_EndingMessage" in widgets,
        "flow": {
            "creates_wb_game_over": create_wb_gameover,
            "run_script_asset": run_script_asset,
            "run_script_relative": "Battle/CS_Battle_GameOver",
            "format_text_key": text_const["key"],
            "format_text_source": text_const["source_string"],
            "format_arg_name": "ID",
            "format_arg_from": "Ending ID (Conv_IntToInt64)",
            "set_text_targets_ordered": set_text_targets,
            "message_arg_from": "Message (instance variable)",
            "delay_seconds": delay_seconds,
            "achieve_ending_call": any(
                "BCS_PlayerProgressSubsystem:AchieveEnding" in k for k in ks
            ),
            "achieve_ending_arg": "Ending ID (instance variable)",
            "subsystem_class": "BCS_PlayerProgressSubsystem",
            "virtual_functions": (ug.get("summary") or {}).get("virtual_calls", []),
            "instance_vars_referenced": instance_vars,
            "summary_calls": (ug.get("summary") or {}).get("calls", []),
            "summary_object_consts": (ug.get("summary") or {}).get("object_consts", []),
        },
    }


def derive_bust_bartender_direct_ending(state_probe: dict[str, Any]) -> dict[str, Any]:
    asset = _asset_by_basename(state_probe, "GA_MainGameState_BustBartender.uasset")
    exports = asset.get("exports", [])
    ug = next(
        e
        for e in exports
        if e.get("name") == "ExecuteUbergraph_GA_MainGameState_BustBartender"
    )
    ks = list(ug.get("kismet") or [])
    creations: list[dict[str, Any]] = []
    create_indices = [
        i
        for i, k in enumerate(ks)
        if "WidgetBlueprintLibrary:Create" in k and "WB_Ending_Kari.WB_Ending_Kari_C" in k
    ]
    for ci in create_indices:
        local_m = re.search(r"Path:\[(CallFunc_Create_ReturnValue[^\]]*)\]", ks[ci])
        local = local_m.group(1) if local_m else None
        set_i = None
        ending_id = None
        for j in range(ci + 1, min(ci + 4, len(ks))):
            if (
                "SetIntPropertyByName" in ks[j]
                and 'EX_NameConst(Value=Ending ID)' in ks[j]
                and local
                and f"Path:[{local}]" in ks[j]
            ):
                set_i = j
                m = re.search(r"EX_IntConst\(Value=(-?\d+)\)", ks[j])
                if m:
                    ending_id = int(m.group(1))
                break
        add_i = None
        for j in range((set_i or ci) + 1, min((set_i or ci) + 4, len(ks))):
            if (
                "UserWidget:AddToPlayerScreen" in ks[j]
                and local
                and f"Path:[{local}]" in ks[j]
            ):
                add_i = j
                break
        creations.append(
            {
                "create_kismet_index": ci,
                "create_local": local,
                "set_ending_id_kismet_index": set_i,
                "ending_id": ending_id,
                "add_to_player_screen_kismet_index": add_i,
            }
        )
    followup_index = None
    followup_target = None
    last_create = create_indices[-1] if create_indices else -1
    for j in range(last_create + 1, min(last_create + 12, len(ks))):
        if "WidgetBlueprintLibrary:Create" in ks[j]:
            followup_index = j
            m = re.search(r"WidgetBlueprintGeneratedClass'([^']+)'", ks[j])
            if m:
                followup_target = m.group(1)
            break
    return {
        "asset_file": asset["file"],
        "function": "ExecuteUbergraph_GA_MainGameState_BustBartender",
        "script_expression_count": ug.get("script_expression_count"),
        "kismet_count": len(ks),
        "wb_ending_kari_creations": creations,
        "ending_ids_created": [c["ending_id"] for c in creations],
        "followup_widget_create": {
            "kismet_index": followup_index,
            "target": followup_target,
        },
        "direct_presentation_bypasses_ending_01_02": len(creations) == 2,
    }


def derive_aux_probe_assets(
    state_probe: dict[str, Any], blueprint_probe: dict[str, Any]
) -> dict[str, Any]:
    parents = _blueprint_parents(blueprint_probe)
    names = [
        "WB_Ending.uasset",
        "DA_LevelLook_L4.uasset",
        "T_ENDING_000.uasset",
        "DA_StaffRoll_Ending.uasset",
        "DT_StaffRoll_Ending.uasset",
        "DA_MainGameRule.uasset",
        "CS_Battle_GameOver.uasset",
    ]
    out: dict[str, Any] = {}
    for name in names:
        asset = _asset_by_basename(state_probe, name)
        exports = asset.get("exports", [])
        first = exports[0] if exports else {}
        info: dict[str, Any] = {
            "asset_file": asset["file"],
            "export_count": len(exports),
            "function_count": sum(1 for e in exports if e.get("export_type") == "Function"),
            "first_export_name": first.get("name"),
            "first_export_type": first.get("export_type") or first.get("class"),
        }
        if name == "WB_Ending.uasset" and "WB_Ending" in parents:
            info["parent"] = parents["WB_Ending"].get("parent")
            info["parent_evidence"] = parents["WB_Ending"].get("parent_evidence")
        if name == "DA_MainGameRule.uasset":
            cdo_props = _props_dict(first.get("properties"))
            info["cdo_property_names"] = sorted(cdo_props.keys())
            info["ending_named_properties"] = sorted(
                k for k in cdo_props.keys() if "ending" in k.lower()
            )
        out[name.replace(".uasset", "")] = info
    return out


def derive_iostore_inventory(packages_path: Path) -> dict[str, Any]:
    sha, size = sha256_file(packages_path)
    rows: list[dict[str, Any]] = []
    for line in packages_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        rows.append(json.loads(line))
    type_counts: dict[str, int] = {}
    for row in rows:
        t = row.get("package_type", "")
        type_counts[t] = type_counts.get(t, 0) + 1
    thumbnails = sorted(
        row["package_path"].rsplit("/", 1)[-1]
        for row in rows
        if "/Ending/Thumbnail/T_ENDING_" in row.get("package_path", "")
    )
    ending_related = sorted(
        row["package_path"]
        for row in rows
        if "/Ending/" in row.get("package_path", "")
        or "/State/ED/" in row.get("package_path", "")
    )
    return {
        "packages_jsonl_sha256": sha,
        "packages_jsonl_size": size,
        "total_packages": len(rows),
        "type_counts": dict(sorted(type_counts.items())),
        "ending_related_packages": ending_related,
        "ending_related_count": len(ending_related),
        "thumbnail_names": thumbnails,
        "thumbnail_count": len(thumbnails),
    }


def _walk_strings(obj: Any) -> list[str]:
    out: list[str] = []

    def visit(node: Any) -> None:
        if isinstance(node, str):
            out.append(node)
        elif isinstance(node, dict):
            for v in node.values():
                visit(v)
        elif isinstance(node, list):
            for v in node:
                visit(v)

    visit(obj)
    return out


def _norm_ftext(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        return {"table_id": None, "key": None, "source_string": None}
    return {
        "table_id": value.get("table_id"),
        "key": value.get("key"),
        "source_string": value.get("source_string"),
    }


def _norm_decoded_props(props: Any) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for item in props or []:
        if not isinstance(item, dict) or "name" not in item:
            continue
        name = item["name"]
        value = item.get("value")
        if name == "Image" and isinstance(value, dict):
            inst = (value.get("instanced_struct") or {}).get("properties") or {}
            out["thumbnail"] = inst.get("Path")
        elif item.get("type") == "TextProperty":
            out[name] = _norm_ftext(value)
        elif isinstance(value, float):
            out[name] = _r6(value)
        else:
            out[name] = value
    return out


def _nested_exec_context(
    exports_by_index: dict[int, dict[str, Any]],
    exp: dict[str, Any],
    exec_indices: list[int],
) -> dict[str, Any]:
    """Locate a command in the top-level execution list or nested branch arrays.

    Most ending commands are top-level script commands listed in
    ``execution_order_export_indices``. In EVENT_END02 the three ending
    commands are nested inside the ElseCommands array of CBS_Command_If_1,
    which is itself top-level at order 32. Walk outer_export_index/property
    arrays so the static order is still explicit and checkable.
    """
    idx = exp.get("export_index")
    if idx in exec_indices:
        return {
            "kind": "top_level",
            "exec_position": exec_indices.index(idx),
            "branch_path": [],
        }
    exports_by_index = exports_by_index or {}
    chain: list[dict[str, Any]] = []
    cur = exp
    while True:
        oi = cur.get("outer_export_index")
        if oi is None or oi not in exports_by_index:
            return {
                "kind": "unresolved",
                "exec_position": None,
                "branch_path": chain,
            }
        parent = exports_by_index[oi]
        found: dict[str, Any] | None = None
        for prop in parent.get("properties") or []:
            value = prop.get("value")
            if isinstance(value, list):
                for pos, item in enumerate(value):
                    if isinstance(item, dict) and item.get("name") == cur.get("name"):
                        found = {
                            "parent_export_index": parent.get("export_index"),
                            "parent_class": parent.get("class_name"),
                            "parent_name": parent.get("name"),
                            "branch_property": prop.get("name"),
                            "branch_index": pos,
                        }
                        break
            if found:
                break
        if found is None:
            return {
                "kind": "unresolved",
                "exec_position": None,
                "branch_path": chain + [{"parent_export_index": oi}],
            }
        chain.append(found)
        cur = parent
        parent_idx = parent.get("export_index")
        if parent_idx in exec_indices:
            return {
                "kind": "nested",
                "exec_position": None,
                "top_level_parent_exec_position": exec_indices.index(parent_idx),
                "top_level_parent": {
                    "export_index": parent_idx,
                    "class_name": parent.get("class_name"),
                    "name": parent.get("name"),
                },
                "branch_path": chain,
            }


def derive_event_script_ending(decoded: dict[str, Any]) -> dict[str, Any]:
    assets = decoded.get("assets", [])
    scripts: list[dict[str, Any]] = []
    conditions: list[dict[str, Any]] = []
    command_counts = {cn: 0 for cn in ENDING_COMMAND_CLASSES}
    condition_counts = {cn: 0 for cn in ENDING_CONDITION_CLASSES}
    for asset in assets:
        rel = asset.get("event_script_relative_path")
        exec_indices = list(asset.get("execution_order_export_indices") or [])
        exports_by_index = {
            e.get("export_index"): e
            for e in asset.get("exports", [])
            if e.get("export_index") is not None
        }
        cmds: list[dict[str, Any]] = []
        for exp in asset.get("exports", []):
            cn = exp.get("class_name")
            if cn in ENDING_CONDITION_CLASSES:
                condition_counts[cn] += 1
                conditions.append(
                    {
                        "class_name": cn,
                        "script": rel,
                        "export_index": exp.get("export_index"),
                        "properties": _norm_decoded_props(exp.get("properties")),
                    }
                )
            elif cn in ENDING_COMMAND_CLASSES:
                command_counts[cn] += 1
                ctx = _nested_exec_context(exports_by_index, exp, exec_indices)
                cmds.append(
                    {
                        "class_name": cn,
                        "export_index": exp.get("export_index"),
                        "name": exp.get("name"),
                        "top_level_order": exp.get("top_level_order"),
                        "exec_position": ctx.get("exec_position"),
                        "exec_context": ctx,
                        "props": _norm_decoded_props(exp.get("properties")),
                    }
                )
        if not cmds:
            continue
        by_class = {cn: [c for c in cmds if c["class_name"] == cn] for cn in ENDING_COMMAND_CLASSES}
        for cn, rows in by_class.items():
            if len(rows) != 1:
                raise ValueError(f"{rel}: expected exactly one {cn}, got {len(rows)}")
        ach, show, hide = (
            by_class["BCS_ChobiCommand_AchieveEnding"][0],
            by_class["BCS_ChobiCommand_ShowEnding"][0],
            by_class["BCS_ChobiCommand_HideEnding"][0],
        )
        sp = show["props"]
        hp = hide["props"]
        ap = ach["props"]
        ending_id = int(ap["EndingID"])
        thumb_path = sp.get("thumbnail")
        thumb_name = thumb_path.rsplit("/", 1)[-1].split(".", 1)[0] if thumb_path else None
        scripts.append(
            {
                "script": rel,
                "asset_path": asset.get("asset_path"),
                "category": asset.get("event_script_category"),
                "ending_id": ending_id,
                "exec_positions": {
                    "AchieveEnding": ach["exec_position"],
                    "ShowEnding": show["exec_position"],
                    "HideEnding": hide["exec_position"],
                },
                "exec_contexts": {
                    "AchieveEnding": ach["exec_context"],
                    "ShowEnding": show["exec_context"],
                    "HideEnding": hide["exec_context"],
                },
                "achieve": {
                    "export_index": ach["export_index"],
                    "top_level_order": ach["top_level_order"],
                    "ending_id": ending_id,
                },
                "show": {
                    "export_index": show["export_index"],
                    "top_level_order": show["top_level_order"],
                    "thumbnail": thumb_path,
                    "thumbnail_name": thumb_name,
                    "heading": sp.get("Heading"),
                    "voice": sp.get("Voice"),
                    "name": sp.get("Name"),
                    "fade_seconds": sp.get("FadeSeconds"),
                    "layout": sp.get("Layout"),
                    "zoom": sp.get("Zoom"),
                    "focus_x": sp.get("FocusX"),
                    "focus_y": sp.get("FocusY"),
                },
                "hide": {
                    "export_index": hide["export_index"],
                    "top_level_order": hide["top_level_order"],
                    "fade_seconds": hp.get("FadeSeconds"),
                    "keep_back_seconds": hp.get("KeepBackSeconds"),
                },
            }
        )
    scripts.sort(key=lambda s: s["ending_id"])
    ending_ids = [s["ending_id"] for s in scripts]
    conditions.sort(key=lambda c: (c["class_name"], str(c["script"]), int(c["export_index"] or 0)))
    strings = _walk_strings(decoded)
    term_counts: dict[str, int] = {}
    for term in (
        "GA_MainGameState_Ending",
        "GA_MainGameState_Ending_01",
        "GA_MainGameState_Ending_02",
        "WB_Ending_Kari",
        "WB_Ending",
        "GA_MainGameState_",
    ):
        term_counts[term] = sum(s.count(term) for s in strings)
    non_ending_refs = sorted({s for s in strings if "GA_MainGameState_" in s})
    return {
        "source_assets_count": len(assets),
        "source_exports_total": sum(len(a.get("exports", [])) for a in assets),
        "source_counts_block": decoded.get("counts"),
        "command_counts": command_counts,
        "scripts_with_ending_commands": len(scripts),
        "ending_ids": ending_ids,
        "scripts": scripts,
        "ending_id_to_thumbnail": {
            str(s["ending_id"]): s["show"]["thumbnail_name"] for s in scripts
        },
        "ending_id_to_keys": {
            str(s["ending_id"]): {
                "name": s["show"]["name"]["key"] if s["show"]["name"] else None,
                "voice": s["show"]["voice"]["key"] if s["show"]["voice"] else None,
                "heading": s["show"]["heading"]["key"] if s["show"]["heading"] else None,
            }
            for s in scripts
        },
        "conditions": conditions,
        "condition_counts": condition_counts,
        "term_occurrences_in_decoded_json": term_counts,
        "non_ending_state_ref_strings": non_ending_refs,
        "ending_blueprint_ref_strings": sorted(
            {
                s
                for s in strings
                if "GA_MainGameState_Ending" in s or "WB_Ending_Kari" in s or "WB_Ending" in s
            }
        ),
    }


def derive_localization(state_probe: dict[str, Any]) -> dict[str, Any]:
    asset = _asset_by_basename(state_probe, "DA_LocalizeTextData_EndingCall.uasset")
    exp = asset["exports"][0]
    props = _props_dict(exp.get("properties"))
    langs = props.get("Languages") or {}
    lang_items = langs.get("items") if isinstance(langs, dict) else langs
    loc = props.get("LocalizeTexts") or {}
    loc_items = loc.get("items") if isinstance(loc, dict) else loc
    keys: list[str] = []
    text_counts: dict[str, int] = {}
    heading_samples: dict[str, list[str]] = {}
    for item in loc_items or []:
        key = item.get("Key")
        keys.append(key)
        texts = item.get("Texts") or {}
        count = texts.get("count")
        text_counts[key] = count
        if key in ENDING_HEADING_KEYS:
            vals = texts.get("items") or []
            heading_samples[key] = vals[:2]
    return {
        "asset_file": asset["file"],
        "languages": lang_items,
        "language_count": len(lang_items or []),
        "key_count": len(keys),
        "keys": keys,
        "text_counts": text_counts,
        "all_keys_have_language_count": all(
            c == len(lang_items or []) for c in text_counts.values()
        ),
        "heading_samples_first_two_languages": heading_samples,
    }


def derive_cs_battle_probe_crosscheck(
    state_probe: dict[str, Any], event_section: dict[str, Any]
) -> dict[str, Any]:
    asset = _asset_by_basename(state_probe, "CS_Battle_GameOver.uasset")
    fresh = []
    for exp in asset.get("exports", []):
        cn = exp.get("class") or exp.get("class_name")
        if cn not in ENDING_COMMAND_CLASSES:
            continue
        raw_props = exp.get("properties") or []
        prop_names = sorted(p.get("name") for p in raw_props if isinstance(p, dict))
        numeric: dict[str, Any] = {}
        for p in raw_props:
            if not isinstance(p, dict):
                continue
            if p.get("name") in ("EndingID", "FadeSeconds", "KeepBackSeconds") and isinstance(
                p.get("value"), (int, float)
            ):
                numeric[p["name"]] = _r6(p["value"])
        fresh.append(
            {
                "class_name": cn,
                "export_index": exp.get("export_index"),
                "property_names": prop_names,
                "numeric_values": numeric,
            }
        )
    fresh.sort(key=lambda x: int(x["export_index"] or 0))
    decoded_script = next(
        (s for s in event_section["scripts"] if s["script"] == "Battle/CS_Battle_GameOver"),
        None,
    )
    decoded_cmds = []
    if decoded_script:
        decoded_cmds = [
            {
                "class_name": "BCS_ChobiCommand_AchieveEnding",
                "export_index": decoded_script["achieve"]["export_index"],
                "property_names": ["EndingID"],
                "numeric_values": {"EndingID": decoded_script["achieve"]["ending_id"]},
            },
            {
                "class_name": "BCS_ChobiCommand_HideEnding",
                "export_index": decoded_script["hide"]["export_index"],
                "property_names": ["FadeSeconds", "KeepBackSeconds"],
                "numeric_values": {
                    "FadeSeconds": decoded_script["hide"]["fade_seconds"],
                    "KeepBackSeconds": decoded_script["hide"]["keep_back_seconds"],
                },
            },
            {
                "class_name": "BCS_ChobiCommand_ShowEnding",
                "export_index": decoded_script["show"]["export_index"],
                "property_names": ["FadeSeconds", "Heading", "Image", "Name", "Voice"],
                "numeric_values": {"FadeSeconds": decoded_script["show"]["fade_seconds"]},
            },
        ]
        decoded_cmds.sort(key=lambda x: int(x["export_index"] or 0))
    return {
        "asset": "CS_Battle_GameOver",
        "fresh_state_probe_commands": fresh,
        "decoded_commands": decoded_cmds,
        "matched": fresh == decoded_cmds,
        "note": "StateProbe flattens StringTableEntry FText and instanced Image struct to text placeholders; "
        "class/export/property names and numeric values are compared, keys/thumbnails come from decoded JSON.",
    }


EXTRA_DISASM_RANGES = {
    "achieve_ending_impl_head": (0x144E051A0, 0x144E051C2),
}
E8_TARGET_NAMES = {
    "transition_to_next_state_0x144e03940": 0x144E03940,
    "transition_resolver_0x144d38f20": 0x144D38F20,
    "resolver_exec_thunk_0x144ccea50": 0x144CCEA50,
    "achieve_ending_impl_0x144e051a0": 0x144E051A0,
    "achieve_ending_exec_thunk_0x144d1ab70": 0x144D1AB70,
    "achieve_ending_command_wrapper_0x144d72190": 0x144D72190,
    "show_ending_0x144d86610": 0x144D86610,
    "hide_ending_0x144d7f010": 0x144D7F010,
}
QWORD_TARGET_NAMES = dict(E8_TARGET_NAMES)


def _scan_string(data: bytes, pe: Any, image_base: int, needle: bytes) -> list[int]:
    out: list[int] = []
    pos = 0
    while True:
        idx = data.find(needle, pos)
        if idx < 0:
            break
        try:
            rva = pe.get_rva_from_offset(idx)
        except Exception:
            rva = None
        if rva is not None:
            out.append(image_base + rva)
        pos = idx + 1
    return sorted(set(out))


def _scan_e8_callers(text_bytes: bytes, text_va: int, targets: dict[str, int]) -> dict[str, list[str]]:
    by_target = {v: k for k, v in targets.items()}
    found: dict[str, list[int]] = {k: [] for k in targets}
    i = 0
    n = len(text_bytes)
    while True:
        i = text_bytes.find(b"\xe8", i)
        if i < 0 or i + 5 > n:
            break
        rel = struct.unpack_from("<i", text_bytes, i + 1)[0]
        dest = text_va + i + 5 + rel
        name = by_target.get(dest)
        if name:
            found[name].append(text_va + i)
        i += 1
    return {k: [_hex(x) for x in sorted(v)] for k, v in found.items()}


def _scan_qword_refs(data: bytes, pe: Any, image_base: int, targets: dict[str, int]) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for name, target in targets.items():
        pat = struct.pack("<Q", target)
        refs: list[int] = []
        pos = 0
        while True:
            idx = data.find(pat, pos)
            if idx < 0:
                break
            try:
                rva = pe.get_rva_from_offset(idx)
            except Exception:
                rva = None
            if rva is not None:
                refs.append(image_base + rva)
            pos = idx + 1
        out[name] = [_hex(x) for x in sorted(set(refs))]
    return out


def _disasm_range(md: Any, data: bytes, pe: Any, image_base: int, start: int, end: int) -> list[dict[str, Any]]:
    off = pe.get_offset_from_rva(start - image_base)
    code = data[off : off + (end - start)]
    out = []
    for ins in md.disasm(code, start):
        out.append(
            {
                "addr": ins.address,
                "bytes": ins.bytes.hex(),
                "mnemonic": ins.mnemonic,
                "op_str": ins.op_str,
                "asm": f"{ins.mnemonic} {ins.op_str}".strip(),
                "_ins": ins,
            }
        )
    return out


def _rip_target(ins: Any, capstone_mod: Any) -> int | None:
    for op in getattr(ins, "operands", []):
        if op.type == capstone_mod.x86.X86_OP_MEM and op.mem.base == capstone_mod.x86.X86_REG_RIP:
            return ins.address + ins.size + op.mem.disp
    return None


def _expect_ins(amap: dict[int, dict[str, Any]], addr: int, mnemonic: str, op_contains: str = "") -> dict[str, Any]:
    if addr not in amap:
        raise ValueError(f"instruction not decoded at {_hex(addr)}")
    ins = amap[addr]
    if ins["mnemonic"] != mnemonic or (op_contains and op_contains not in ins["op_str"]):
        raise ValueError(
            f"unexpected instruction at {_hex(addr)}: got {ins['asm']!r}, "
            f"expected {mnemonic!r} containing {op_contains!r}"
        )
    return ins


def _direct_call_target(ins: dict[str, Any]) -> int | None:
    s = ins["op_str"].strip()
    if s.startswith("0x"):
        try:
            return int(s, 16)
        except ValueError:
            return None
    return None


def _ki(ins: dict[str, Any]) -> dict[str, str]:
    return {
        "addr": _hex(ins["addr"]),
        "bytes": ins["bytes"],
        "asm": ins["asm"],
    }


def derive_exe_analysis(exe_path: Path) -> dict[str, Any]:
    try:
        import pefile  # type: ignore
        import capstone  # type: ignore
        from capstone import x86 as capstone_x86  # type: ignore
    except Exception as exc:  # pragma: no cover - environment dependent
        raise RuntimeError(f"pefile and capstone are required for --emit/--verify-exe: {exc}")
    data = Path(exe_path).read_bytes()
    sha = sha256_bytes(data)
    pe = pefile.PE(str(exe_path), fast_load=True)
    image_base = pe.OPTIONAL_HEADER.ImageBase
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = True
    capstone_mod = capstone

    absent: list[dict[str, Any]] = []
    for probe in ABSENT_STRING_PROBES:
        a = _scan_string(data, pe, image_base, probe.encode("ascii"))
        u = _scan_string(data, pe, image_base, probe.encode("utf-16le"))
        absent.append(
            {
                "probe": probe,
                "ascii_count": len(a),
                "utf16_count": len(u),
                "ascii_addrs": [_hex(x) for x in a],
                "utf16_addrs": [_hex(x) for x in u],
            }
        )
    present: dict[str, Any] = {}
    present_vas: dict[str, set[int]] = {}
    for probe in PRESENT_STRING_PROBES:
        a = _scan_string(data, pe, image_base, probe.encode("ascii"))
        u = _scan_string(data, pe, image_base, probe.encode("utf-16le"))
        present[probe] = {
            "ascii": [_hex(x) for x in a],
            "utf16": [_hex(x) for x in u],
        }
        present_vas[probe] = set(a) | set(u)
    command_strings: dict[str, Any] = {}
    for probe in ENDING_COMMAND_STRING_PROBES:
        a = _scan_string(data, pe, image_base, probe.encode("ascii"))
        u = _scan_string(data, pe, image_base, probe.encode("utf-16le"))
        command_strings[probe] = {
            "ascii": [_hex(x) for x in a],
            "utf16": [_hex(x) for x in u],
        }

    text_sec = next(s for s in pe.sections if s.Name.rstrip(b"\x00") == b".text")
    e8_callers = _scan_e8_callers(
        text_sec.get_data(), image_base + text_sec.VirtualAddress, E8_TARGET_NAMES
    )
    qword_refs = _scan_qword_refs(data, pe, image_base, QWORD_TARGET_NAMES)

    ranges = {**ANCHOR_RANGES, **EXTRA_DISASM_RANGES}
    dis: dict[str, list[dict[str, Any]]] = {}
    maps: dict[str, dict[int, dict[str, Any]]] = {}
    for name, (start, end) in ranges.items():
        insns = _disasm_range(md, data, pe, image_base, start, end)
        dis[name] = insns
        maps[name] = {i["addr"]: i for i in insns}

    # --- resolver 0x144d38f20 ---
    rm = maps["transition_resolver"]
    r_test = _expect_ins(rm, 0x144D38F5A, "test", "rdx, rdx")
    r_null = _expect_ins(rm, 0x144D38F5F, "mov", "0xffffffff")
    r_vcall_load = _expect_ins(rm, 0x144D38F84, "mov", "[rax + 0x790]")
    r_vcall = _expect_ins(rm, 0x144D38FAC, "call", "rbp")
    r_idx = _expect_ins(rm, 0x144D38FC3, "cmp", "[rip")
    r_idx_global = _rip_target(r_idx["_ins"], capstone_mod)
    r_flags_load = _expect_ins(rm, 0x144D38FD8, "mov", "[rip")
    r_flags_global = _rip_target(r_flags_load["_ins"], capstone_mod)
    r_flags = _expect_ins(rm, 0x144D38FF2, "test", "eax, 0x10200000")
    r_flags_branch = _expect_ins(rm, 0x144D38FF7, "jne", "0x144d3900e")
    r_valid_call = _expect_ins(rm, 0x144D39007, "call", "0x1448dee70")
    r_invalid = _expect_ins(rm, 0x144D3900E, "mov", "0xffffffff")
    r_clean1 = _expect_ins(rm, 0x144D39019, "call", "0x144863ab0")
    r_clean2 = _expect_ins(rm, 0x144D39021, "call", "0x144863fd0")
    if _rip_target(r_idx["_ins"], capstone_mod) != 0x14891BB08:
        raise ValueError("resolver index global mismatch")
    if _rip_target(r_flags_load["_ins"], capstone_mod) != 0x14891BB00:
        raise ValueError("resolver flags table global mismatch")
    if _direct_call_target(r_valid_call) != 0x1448DEE70:
        raise ValueError("resolver valid call target mismatch")
    resolver_facts = {
        "function_range": [_hex(ANCHOR_RANGES["transition_resolver"][0]), _hex(ANCHOR_RANGES["transition_resolver"][1])],
        "null_obj_check": {
            "test_at": _hex(r_test["addr"]),
            "sets_out_minus_one_at": _hex(r_null["addr"]),
            "minus_one_value": -1,
        },
        "virtual_lookup": {
            "vtable_slot_offset": "0x790",
            "load_at": _hex(r_vcall_load["addr"]),
            "indirect_call_at": _hex(r_vcall["addr"]),
        },
        "result_index_check": {
            "cmp_at": _hex(r_idx["addr"]),
            "index_global": _hex(r_idx_global or 0),
        },
        "result_flags_check": {
            "flags_table_global": _hex(r_flags_global or 0),
            "load_at": _hex(r_flags_load["addr"]),
            "test_at": _hex(r_flags["addr"]),
            "mask": "0x10200000",
            "fail_branch_at": _hex(r_flags_branch["addr"]),
            "fail_branch_target": "0x144d3900e",
        },
        "valid_result_call": {
            "call_at": _hex(r_valid_call["addr"]),
            "target": "0x1448dee70",
        },
        "invalid_result_sets_out_minus_one_at": _hex(r_invalid["addr"]),
        "cleanup_calls": [
            {"call_at": _hex(r_clean1["addr"]), "target": "0x144863ab0"},
            {"call_at": _hex(r_clean2["addr"]), "target": "0x144863fd0"},
        ],
    }

    # --- TransitionToNextState 0x144e03940 ---
    tm = maps["transition_to_next_state"]
    t_this = _expect_ins(tm, 0x144E03957, "mov", "rbx, rcx")
    t_guard = _expect_ins(tm, 0x144E0399C, "test", "byte ptr [rax + 0x18d], 8")
    t_guard_jne = _expect_ins(tm, 0x144E039A3, "jne", "0x144e03a4a")
    t_field = _expect_ins(tm, 0x144E039A9, "mov", "qword ptr [rbx + 0x490]")
    t_class_lea = _expect_ins(tm, 0x144E039B0, "lea", "[rip")
    t_class_va = _rip_target(t_class_lea["_ins"], capstone_mod)
    t_zero = _expect_ins(tm, 0x144E039B7, "xor", "edi, edi")
    t_store_ctx = _expect_ins(tm, 0x144E03A12, "mov", "qword ptr [rbp + 0x6f], rcx")
    t_call_world = _expect_ins(tm, 0x144E03A25, "call", "0x14487b540")
    t_r9 = _expect_ins(tm, 0x144E03A2A, "lea", "r9, [rbp - 0x59]")
    t_arg6 = _expect_ins(tm, 0x144E03A2E, "mov", "dword ptr [rsp + 0x28], 0xffffffff")
    t_r8 = _expect_ins(tm, 0x144E03A36, "lea", "r8, [rbp + 0x6f]")
    t_arg5 = _expect_ins(tm, 0x144E03A3A, "mov", "dword ptr [rsp + 0x20], edi")
    t_rdx = _expect_ins(tm, 0x144E03A3E, "mov", "rdx, rax")
    t_rcx = _expect_ins(tm, 0x144E03A41, "lea", "rcx, [rbp + 0x67]")
    t_call_res = _expect_ins(tm, 0x144E03A45, "call", "0x144d38f20")
    t_tail = _expect_ins(tm, 0x144E03A64, "jmp", "[rax + 0x430]")
    if t_class_va != 0x1476A4FB0:
        raise ValueError(f"TransitionToNextState class ptr mismatch: {t_class_va}")
    if _direct_call_target(t_call_res) != 0x144D38F20:
        raise ValueError("TransitionToNextState resolver call mismatch")
    if _direct_call_target(t_call_world) != 0x14487B540:
        raise ValueError("TransitionToNextState world call mismatch")
    transition_facts = {
        "function_range": [_hex(ANCHOR_RANGES["transition_to_next_state"][0]), _hex(ANCHOR_RANGES["transition_to_next_state"][1])],
        "this_param_stored_at": _hex(t_this["addr"]),
        "manager_flag_guard": {
            "test_at": _hex(t_guard["addr"]),
            "byte_offset": "0x18d",
            "mask": 8,
            "skip_branch_at": _hex(t_guard_jne["addr"]),
            "skip_target": "0x144e03a4a",
        },
        "source_state_field": {
            "mov_at": _hex(t_field["addr"]),
            "offset": "0x490",
        },
        "resolver_context_class_global": _hex(t_class_va),
        "resolver_context_class_lea_at": _hex(t_class_lea["addr"]),
        "context_field_store_at": _hex(t_store_ctx["addr"]),
        "zero_edi_at": _hex(t_zero["addr"]),
        "world_or_owner_call_at": _hex(t_call_world["addr"]),
        "world_or_owner_call_target": "0x14487b540",
        "resolver_args": {
            "rcx_out_int_leaat": _hex(t_rcx["addr"]),
            "rdx_from_call_at": _hex(t_rdx["addr"]),
            "r8_lea_at": _hex(t_r8["addr"]),
            "r9_lea_at": _hex(t_r9["addr"]),
            "stack_arg5_at": _hex(t_arg5["addr"]),
            "stack_arg5_value": 0,
            "stack_arg5_zero_edi_at": _hex(t_zero["addr"]),
            "stack_arg6_at": _hex(t_arg6["addr"]),
            "stack_arg6_value": -1,
        },
        "resolver_call_at": _hex(t_call_res["addr"]),
        "resolver_call_target": "0x144d38f20",
        "tail_jump_at": _hex(t_tail["addr"]),
        "tail_jump_vtable_offset": "0x430",
    }

    # --- Resolver UFunction thunk 0x144ccea50 ---
    xm = maps["resolver_exec_thunk"]
    x_class_lea = _expect_ins(xm, 0x144CCEB12, "lea", "[rip")
    x_class_va = _rip_target(x_class_lea["_ins"], capstone_mod)
    x_class_store = _expect_ins(xm, 0x144CCEB19, "mov", "qword ptr [rbp + 0x50], rdi")
    x_helper = _expect_ins(xm, 0x144CCEC46, "call", "0x144862630")
    x_call = _expect_ins(xm, 0x144CCEC85, "call", "0x144d38f20")
    x_res_load = _expect_ins(xm, 0x144CCEC90, "mov", "ecx, dword ptr [rax]")
    x_res_store = _expect_ins(xm, 0x144CCEC99, "mov", "dword ptr [r14], ecx")
    if x_class_va != 0x1476A4FB0:
        raise ValueError("resolver thunk class ptr mismatch")
    if _direct_call_target(x_call) != 0x144D38F20:
        raise ValueError("resolver thunk call target mismatch")
    thunk_facts = {
        "function_range": [_hex(ANCHOR_RANGES["resolver_exec_thunk"][0]), _hex(ANCHOR_RANGES["resolver_exec_thunk"][1])],
        "context_class_global": _hex(x_class_va),
        "context_class_lea_at": _hex(x_class_lea["addr"]),
        "context_class_store_at": _hex(x_class_store["addr"]),
        "context_class_store_slot": "[rbp+0x50]",
        "helper_call_at": _hex(x_helper["addr"]),
        "helper_call_target": "0x144862630",
        "resolver_call_at": _hex(x_call["addr"]),
        "resolver_call_target": "0x144d38f20",
        "result_load_at": _hex(x_res_load["addr"]),
        "result_store_at": _hex(x_res_store["addr"]),
        "result_store_dest": "[r14]",
    }

    # --- AchieveEnding thunk / impl head / command wrapper ---
    am = maps["achieve_ending_exec_thunk"]
    a_param = _expect_ins(am, 0x144D1ABCC, "mov", "edx, dword ptr [rsp + 0x38]")
    a_call = _expect_ins(am, 0x144D1ABDE, "call", "0x144e051a0")
    if _direct_call_target(a_call) != 0x144E051A0:
        raise ValueError("AchieveEnding thunk call mismatch")
    im = maps["achieve_ending_impl_head"]
    i_test = _expect_ins(im, 0x144E051A0, "test", "edx, edx")
    i_je = _expect_ins(im, 0x144E051A2, "je", "0x144e05387")
    i_call = _expect_ins(im, 0x144E051BD, "call", "0x144e09c70")
    wm = maps["achieve_ending_command_wrapper"]
    w_id = _expect_ins(wm, 0x144D722B1, "mov", "edi, dword ptr [rsi + 0x98]")
    w_nonpos = _expect_ins(wm, 0x144D722B9, "jle", "0x144d7235d")
    w_count = _expect_ins(wm, 0x144D722BF, "mov", "esi, dword ptr [rax + 0x70]")
    w_data = _expect_ins(wm, 0x144D722C5, "mov", "rbp, qword ptr [rax + 0x68]")
    w_imul = _expect_ins(wm, 0x144D72328, "imul", "0x38")
    w_byte = _expect_ins(wm, 0x144D72334, "cmp", "byte ptr [rcx + 0x18], bl")
    w_dword = _expect_ins(wm, 0x144D72339, "cmp", "dword ptr [rcx + 0x20], edi")
    w_pre = _expect_ins(wm, 0x144D72373, "call", "0x144cc7f10")
    w_gate = _expect_ins(wm, 0x144D7238A, "je", "0x144d72396")
    w_call = _expect_ins(wm, 0x144D72391, "call", "0x144e051a0")
    if _direct_call_target(w_call) != 0x144E051A0:
        raise ValueError("AchieveEnding wrapper call mismatch")
    achieve_facts = {
        "exec_thunk": {
            "function_range": [_hex(ANCHOR_RANGES["achieve_ending_exec_thunk"][0]), _hex(ANCHOR_RANGES["achieve_ending_exec_thunk"][1])],
            "param_int_load_at": _hex(a_param["addr"]),
            "call_at": _hex(a_call["addr"]),
            "call_target": "0x144e051a0",
        },
        "impl_head": {
            "function_range": [_hex(EXTRA_DISASM_RANGES["achieve_ending_impl_head"][0]), _hex(EXTRA_DISASM_RANGES["achieve_ending_impl_head"][1])],
            "zero_guard_test_at": _hex(i_test["addr"]),
            "zero_guard_je_at": _hex(i_je["addr"]),
            "zero_guard_target": "0x144e05387",
            "next_call_at": _hex(i_call["addr"]),
            "next_call_target": "0x144e09c70",
        },
        "command_wrapper": {
            "function_range": [_hex(ANCHOR_RANGES["achieve_ending_command_wrapper"][0]), _hex(ANCHOR_RANGES["achieve_ending_command_wrapper"][1])],
            "ending_id_offset": "0x98",
            "ending_id_read_at": _hex(w_id["addr"]),
            "nonpositive_branch_at": _hex(w_nonpos["addr"]),
            "nonpositive_branch_target": "0x144d7235d",
            "array_count_offset": "0x70",
            "array_count_read_at": _hex(w_count["addr"]),
            "array_data_offset": "0x68",
            "array_data_read_at": _hex(w_data["addr"]),
            "entry_size": "0x38",
            "entry_size_imul_at": _hex(w_imul["addr"]),
            "entry_byte_offset": "0x18",
            "entry_byte_compare_at": _hex(w_byte["addr"]),
            "entry_id_offset": "0x20",
            "entry_id_compare_at": _hex(w_dword["addr"]),
            "pre_call_at": _hex(w_pre["addr"]),
            "pre_call_target": "0x144cc7f10",
            "gate_je_at": _hex(w_gate["addr"]),
            "gate_je_target": "0x144d72396",
            "achieve_call_at": _hex(w_call["addr"]),
            "achieve_call_target": "0x144e051a0",
            "calls_achieve_only_when_entry_found": True,
        },
    }

    # --- RIP-relative string references in ShowEnding / HideEnding ---
    string_refs: dict[str, Any] = {}
    for fn_name, probe in (("show_ending", "ShowEnding"), ("hide_ending", "HideEnding")):
        vas = present_vas[probe]
        refs = []
        for ins in dis[fn_name]:
            target = _rip_target(ins["_ins"], capstone_mod)
            if target is not None and target in vas:
                refs.append(
                    {
                        "addr": _hex(ins["addr"]),
                        "asm": ins["asm"],
                        "target_string_va": _hex(target),
                    }
                )
        targets_hit = sorted({r["target_string_va"] for r in refs})
        string_refs[fn_name] = {
            "function_range": [_hex(ANCHOR_RANGES[fn_name][0]), _hex(ANCHOR_RANGES[fn_name][1])],
            "string_probe": probe,
            "rip_string_ref_count": len(refs),
            "target_string_vas": targets_hit,
            "refs": refs,
        }

    key_addrs = [
        ("transition_resolver", [0x144D38F5A, 0x144D38F5F, 0x144D38F84, 0x144D38FAC, 0x144D38FC3, 0x144D38FD8, 0x144D38FF2, 0x144D38FF7, 0x144D38FF9, 0x144D39007, 0x144D3900E, 0x144D39019, 0x144D39021]),
        ("transition_to_next_state", [0x144E03957, 0x144E0399C, 0x144E039A3, 0x144E039A9, 0x144E039B0, 0x144E039B7, 0x144E03A12, 0x144E03A25, 0x144E03A2A, 0x144E03A2E, 0x144E03A36, 0x144E03A3A, 0x144E03A41, 0x144E03A45, 0x144E03A64]),
        ("resolver_exec_thunk", [0x144CCEB12, 0x144CCEB19, 0x144CCEC46, 0x144CCEC85, 0x144CCEC90, 0x144CCEC99]),
        ("achieve_ending_exec_thunk", [0x144D1ABCC, 0x144D1ABDE]),
        ("achieve_ending_impl_head", [0x144E051A0, 0x144E051A2, 0x144E051BD]),
        ("achieve_ending_command_wrapper", [0x144D722B1, 0x144D722B9, 0x144D722BF, 0x144D722C5, 0x144D72328, 0x144D72334, 0x144D72339, 0x144D72373, 0x144D7238A, 0x144D72391]),
    ]
    key_instructions: list[dict[str, Any]] = []
    for range_name, addrs in key_addrs:
        for addr in addrs:
            ins = maps[range_name].get(addr)
            if ins is None:
                raise ValueError(f"key instruction missing at {_hex(addr)} in {range_name}")
            key_instructions.append({"region": range_name, **_ki(ins)})

    def _counts(probe: str) -> dict[str, int]:
        return {
            "ascii": len(present[probe]["ascii"]),
            "utf16": len(present[probe]["utf16"]),
        }

    return {
        "sha256": sha,
        "size": len(data),
        "image_base": _hex(image_base),
        "absent_strings": absent,
        "present_strings": present,
        "ending_command_class_strings": command_strings,
        "anchors": {k: _hex(v) for k, v in ANCHORS.items()},
        "e8_callers": e8_callers,
        "qword_refs": qword_refs,
        "string_rip_refs": string_refs,
        "disassembly_facts": {
            "transition_resolver": resolver_facts,
            "transition_to_next_state": transition_facts,
            "resolver_exec_thunk": thunk_facts,
            "achieve_ending": achieve_facts,
        },
        "key_instructions": key_instructions,
    }


def build_evidence(
    state_probe_path: Path,
    import_scan_path: Path,
    exe_path: Path,
    repo_root: Path = REPO_ROOT,
) -> dict[str, Any]:
    repo_root = Path(repo_root)
    state_probe_path = Path(state_probe_path)
    import_scan_path = Path(import_scan_path)
    exe_path = Path(exe_path)

    state_raw = state_probe_path.read_bytes()
    state_probe = json.loads(state_raw.decode("utf-8"))
    import_raw = import_scan_path.read_bytes()
    import_scan = json.loads(import_raw.decode("utf-8"))
    if state_probe.get("schema") != "dgps4.state_probe/1":
        raise ValueError(f"unexpected state probe schema: {state_probe.get('schema')}")
    if import_scan.get("schema") != "dgps4.agent34_import_scan/1":
        raise ValueError(f"unexpected import scan schema: {import_scan.get('schema')}")

    repo_paths = {
        "analysis/gameplay/event_scripts_decoded.json": repo_root / "analysis/gameplay/event_scripts_decoded.json",
        "analysis/gameplay/bar_state_machine_recovered.json": repo_root / "analysis/gameplay/bar_state_machine_recovered.json",
        "analysis/gameplay/blueprint_probe.json": repo_root / "analysis/gameplay/blueprint_probe.json",
        "analysis/iostore/packages.jsonl": repo_root / "analysis/iostore/packages.jsonl",
    }
    repo_meta: dict[str, Any] = {}
    for rel, path in repo_paths.items():
        h, size = sha256_file(path)
        repo_meta[rel] = {"sha256": h, "size": size}
    decoded = read_json(repo_paths["analysis/gameplay/event_scripts_decoded.json"])
    bar_state = read_json(repo_paths["analysis/gameplay/bar_state_machine_recovered.json"])
    blueprint_probe = read_json(repo_paths["analysis/gameplay/blueprint_probe.json"])

    state_graph = derive_state_graph(state_probe, import_scan)
    package_scan = derive_package_scan(import_scan)
    blueprint_assets = derive_blueprint_ending_assets(state_probe, blueprint_probe)
    wb_kari = derive_wb_ending_kari(state_probe, blueprint_probe)
    bust = derive_bust_bartender_direct_ending(state_probe)
    aux = derive_aux_probe_assets(state_probe, blueprint_probe)
    event_core = derive_event_script_ending(decoded)
    localization = derive_localization(state_probe)
    event_keys = {
        key
        for s in event_core["scripts"]
        for key in (
            s["show"]["name"]["key"],
            s["show"]["voice"]["key"],
            s["show"]["heading"]["key"],
        )
    }
    event_core["localization"] = localization
    event_core["script_keys_missing_from_localization"] = sorted(
        event_keys - set(localization["keys"])
    )
    event_core["cs_battle_gameover_probe_crosscheck"] = derive_cs_battle_probe_crosscheck(
        state_probe, event_core
    )
    iostore = derive_iostore_inventory(repo_paths["analysis/iostore/packages.jsonl"])
    exe = derive_exe_analysis(exe_path)

    b_t29 = next(
        (b for b in bar_state.get("blockers", []) if b.get("id") == SLICE),
        None,
    )
    payload: dict[str, Any] = {
        "schema": SCHEMA,
        "task": TASK,
        "helper": HELPER,
        "slice": SLICE,
        "scope_note": "B-T29-BLUEPRINT-ENDING-TRIGGER static closure: Blueprint ending abilities "
        "GA_MainGameState_Ending/_01/_02, the 22-state NextStateAbilityClass/object-const graph, "
        "full-package hard-import/name scan, native ending anchors and EventScript ending commands.",
        "inputs": {
            "state_probe": {
                "sha256": sha256_bytes(state_raw),
                "size": len(state_raw),
                "schema": state_probe.get("schema"),
                "tool": state_probe.get("tool"),
                "cue4parse_version": state_probe.get("cue4parse_version"),
                "engine": state_probe.get("engine"),
                "requested_count": state_probe.get("requested_count"),
                "loaded_count": state_probe.get("loaded_count"),
                "failed_count": state_probe.get("failed_count"),
                "asset_files": sorted(a.get("file") for a in state_probe.get("assets", [])),
            },
            "import_scan": {
                "sha256": sha256_bytes(import_raw),
                "size": len(import_raw),
                "schema": import_scan.get("schema"),
                "pattern": import_scan.get("pattern"),
                "packages_scanned": import_scan.get("packages_scanned"),
                "packages_failed": import_scan.get("packages_failed"),
                "import_match_count": import_scan.get("import_match_count"),
                "name_match_count": import_scan.get("name_match_count"),
            },
            "shipping_exe": {
                "label": EXE_LABEL,
                "sha256": exe["sha256"],
                "size": exe["size"],
                "image_base": exe["image_base"],
            },
            "repo_inputs": repo_meta,
        },
        "blueprint_ending_assets": blueprint_assets,
        "wb_ending_kari": wb_kari,
        "bust_bartender_direct_ending": bust,
        "state_graph": state_graph,
        "package_scan": package_scan,
        "probe_aux_assets": aux,
        "event_script_ending": event_core,
        "iostore_inventory": iostore,
        "exe_analysis": exe,
        "classification": {
            "blocker": SLICE,
            "verdict": "blueprint_ending_abilities_unreachable_dead_assets_in_shipped_build",
            "static_closure": True,
            "confidence": "high_static_runtime_breakpoint_confirmation_pending",
            "t29_resolution": "Static closure for T29 'Ending trigger (unobserved) -> Ending_01 / "
            "Ending_02': no static trigger path exists in the shipped content. "
            "GA_MainGameState_Ending_01/_02 have zero external hard imports or NameMap references in "
            "all 4201 cooked packages, zero game/exe package strings in the shipping exe, zero "
            "state-graph inbound links and zero EventScript or decoded script references. Shipped "
            "endings are EventScript commands (AchieveEnding/ShowEnding/HideEnding, Ending IDs 1..11) "
            "backed by native commands 0x144e051a0 / 0x144d86610 / 0x144d7f010, plus direct Blueprint "
            "creation of WB_Ending_Kari_C in GA_MainGameState_BustBartender (Ending ID 5 and 6) and in "
            "the statically unreachable Ending_01 (Ending ID 1 via inherited CDO). Runtime breakpoint "
            "confirmation is the remaining final gate before dropping T29 from the state machine.",
            "blueprint_ending_assets_status": {
                "GA_MainGameState_Ending": "abstract-style base ability: 3 exports, only GetDisplayText "
                "(FText key 976ECF63436FBECE0BE87BA4FB1E4DC1 source ED:{ID}-{Name}), CDO Ending ID=-1, "
                "no NextStateAbilityClass, zero outbound links",
                "GA_MainGameState_Ending_01": "dead static blueprint: CDO Ending ID=1 Ending Name=敗北, "
                "K2_ActivateAbility->ubergraph creates WB_Ending_Kari_C, sets Ending ID from self CDO, "
                "sets Message text key D7C4F3C04187C6B2839848BE2A35306E, AddToPlayerScreen, calls parent "
                "K2_ActivateAbility; zero external importers/NameMap refs",
                "GA_MainGameState_Ending_02": "dead static blueprint: 2 exports (class+CDO only), CDO "
                "Ending ID=2 Ending Name=通常勝利, no functions; zero external importers/NameMap refs",
            },
            "shipped_ending_paths": [
                "EventScript ending commands in 11 decoded scripts: BCS_ChobiCommand_AchieveEnding "
                "(EndingID 1..11) + BCS_ChobiCommand_ShowEnding + BCS_ChobiCommand_HideEnding",
                "Native ending commands: AchieveEnding impl 0x144e051a0 (exec thunk 0x144d1ab70, "
                "command wrapper 0x144d72190) and ShowEnding 0x144d86610 / HideEnding 0x144d7f010 "
                "(vtable/data qword slots 0x147881af8 and 0x147866260)",
                "Direct Blueprint presentation: GA_MainGameState_BustBartender ExecuteUbergraph creates "
                "WB_Ending_Kari_C twice (K290/K294), SetIntPropertyByName Ending ID=5 (K291) and 6 "
                "(K295), AddToPlayerScreen (K292/K296), then creates WB_Choise_C (K298)",
                "WB_Ending_Kari presentation: runs CS_Battle_GameOver, formats Ending ID {ID} text key "
                "A277EB524F4944BE08AEC28EB59328A1, sets TextBlock_EndingID/TextBlock_EndingMessage, "
                "Delay 5s, calls BCS_PlayerProgressSubsystem:AchieveEnding(Ending ID), creates "
                "WB_GameOver_C and virtual To GameOver",
            ],
            "evidence_summary": {
                "packages_scanned": package_scan["packages_scanned"],
                "ending_01_external_class_importers": package_scan["ending_target_imports"]["Ending_01"]["external_importers"],
                "ending_02_external_class_importers": package_scan["ending_target_imports"]["Ending_02"]["external_importers"],
                "ending_01_02_name_hits_outside_self": len(package_scan["ending_01_02_name_hits_outside_self"]),
                "state_count": state_graph["state_count"],
                "next_state_link_count": state_graph["next_state_link_count"],
                "ending_inbound_links": state_graph["ending_state_inbound_links"],
                "event_script_ending_command_scripts": event_core["scripts_with_ending_commands"],
                "event_script_ending_ids": event_core["ending_ids"],
                "exe_blueprint_ending_string_hits": sum(
                    a["ascii_count"] + a["utf16_count"] for a in exe["absent_strings"]
                ),
                "resolver_callers_e8": exe["e8_callers"]["transition_resolver_0x144d38f20"],
                "achieve_ending_impl_callers_e8": exe["e8_callers"]["achieve_ending_impl_0x144e051a0"],
            },
            "runtime_pending_probe": {
                "status": "runtime confirmation not performed in this static slice; required final check",
                "breakpoints": [
                    "0x144e051a0 (AchieveEnding impl) and caller 0x144d72391 / wrapper 0x144d72190",
                    "0x144d86610 (ShowEnding) and 0x144d7f010 (HideEnding)",
                    "0x144d38f20 (transition resolver) / 0x144e03940 (TransitionToNextState)",
                    "BP_Ending_01/_02 classes or UObject load events for GA_MainGameState_Ending_01_C / _02_C",
                ],
                "procedure": "Attach debugger on the shipped Windows build (or instrument load/exec), play "
                "GameOver (BustPlayer->GameOver), normal clear and challenge clear paths, record hits. "
                "Expect AchieveEnding/ShowEnding/HideEnding and WB_Ending_Kari hits for endings; expect "
                "zero hits/loads for GA_MainGameState_Ending_01/_02. If zero, finalize dead-asset "
                "classification; if either loads, capture the caller and update T29.",
                "blocker_reference": {
                    "p05_blocker_id": b_t29.get("id") if b_t29 else None,
                    "p05_next_probe": b_t29.get("next_probe") if b_t29 else None,
                },
            },
            "limitations": [
                "Static evidence only; no live game process, debugger breakpoint or runtime trace was captured.",
                "The full package scan reads IoPackage import/name maps and does not execute Blueprint "
                "bytecode or reflection; runtime path-based construction could only occur if a string "
                "path existed in exe/packages, and none was found for Ending_01/_02.",
                "StateProbe flattens FText StringTableEntry keys and instanced Image paths in its "
                "property summary; ending text keys/thumbnails are taken from the committed decoded "
                "EventScript JSON and cross-checked by class/export/property/numeric equality.",
                "Native pseudocode semantics are limited to observed instruction-level anchors; UE "
                "property-name resolution inside the resolver's virtual call [vtable+0x790] is not "
                "symbolically renamed beyond the recovered vtable/global offsets.",
            ],
        },
    }
    payload["self_digest"] = compute_self_digest(payload)
    return payload


def check_evidence(
    evidence: dict[str, Any],
    repo_root: Path = REPO_ROOT,
    exe_path: Path | None = None,
) -> list[str]:
    errors: list[str] = []
    repo_root = Path(repo_root)

    def err(msg: str) -> None:
        errors.append(msg)

    if not isinstance(evidence, dict):
        return ["evidence root is not an object"]
    if evidence.get("schema") != SCHEMA:
        err(f"schema mismatch: {evidence.get('schema')!r}")
    expected_digest = compute_self_digest(evidence)
    if evidence.get("self_digest") != expected_digest:
        err(
            f"self_digest mismatch: recorded {evidence.get('self_digest')!r} "
            f"expected {expected_digest!r}"
        )
    for key in (
        "inputs",
        "blueprint_ending_assets",
        "wb_ending_kari",
        "bust_bartender_direct_ending",
        "state_graph",
        "package_scan",
        "probe_aux_assets",
        "event_script_ending",
        "iostore_inventory",
        "exe_analysis",
        "classification",
    ):
        if key not in evidence:
            err(f"missing top-level section: {key}")
    if errors:
        return errors

    inputs = evidence["inputs"]
    repo_rel = {
        "analysis/gameplay/event_scripts_decoded.json": repo_root / "analysis/gameplay/event_scripts_decoded.json",
        "analysis/gameplay/bar_state_machine_recovered.json": repo_root / "analysis/gameplay/bar_state_machine_recovered.json",
        "analysis/gameplay/blueprint_probe.json": repo_root / "analysis/gameplay/blueprint_probe.json",
        "analysis/iostore/packages.jsonl": repo_root / "analysis/iostore/packages.jsonl",
    }
    loaded: dict[str, Any] = {}
    for rel, path in repo_rel.items():
        if not path.exists():
            err(f"missing repo input: {rel}")
            continue
        h, size = sha256_file(path)
        recorded = (inputs.get("repo_inputs") or {}).get(rel) or {}
        if recorded.get("sha256") != h or recorded.get("size") != size:
            err(f"repo input hash/size mismatch for {rel}")
        if rel.endswith(".jsonl"):
            loaded[rel] = None
        else:
            loaded[rel] = read_json(path)
    if errors:
        return errors

    # --- inputs self-consistency ---
    sp = inputs.get("state_probe") or {}
    im = inputs.get("import_scan") or {}
    if sp.get("schema") != "dgps4.state_probe/1":
        err("state_probe schema mismatch")
    if sp.get("loaded_count") != 31 or sp.get("failed_count") != 0 or sp.get("requested_count") != 31:
        err("state_probe counts expected requested=31 loaded=31 failed=0")
    if len(sp.get("asset_files") or []) != 31:
        err("state_probe asset_files expected 31")
    if im.get("schema") != "dgps4.agent34_import_scan/1":
        err("import_scan schema mismatch")
    if im.get("pattern") != "GA_MainGameState_|WB_Ending":
        err("import_scan pattern mismatch")
    if im.get("packages_scanned") != 4201 or im.get("packages_failed") != 0:
        err("import_scan expected packages_scanned=4201 packages_failed=0")
    if im.get("import_match_count") != 54 or im.get("name_match_count") != 28:
        err("import_scan expected import_match_count=54 name_match_count=28")

    # --- iostore inventory ---
    iostore = evidence["iostore_inventory"]
    if iostore.get("total_packages") != 4201:
        err("iostore total_packages expected 4201")
    if iostore.get("type_counts") != {"uasset": 4179, "umap": 22}:
        err("iostore type_counts mismatch")
    expected_thumbs = [f"T_ENDING_{n:03d}" for n in range(0, 110, 10)]
    if iostore.get("thumbnail_count") != 11 or iostore.get("thumbnail_names") != expected_thumbs:
        err("iostore thumbnails expected T_ENDING_000..T_ENDING_100 (11)")
    if iostore.get("ending_related_count") != 16:
        err("iostore ending_related_count expected 16 (11 thumbnails + WB_Ending + Ending + Ending_01 + Ending_02 + WB_Ending_Kari)")
    if im.get("packages_scanned") != iostore.get("total_packages"):
        err("import_scan packages_scanned != iostore total_packages")

    # --- package scan invariants ---
    ps = evidence["package_scan"]
    if ps.get("packages_scanned") != 4201 or ps.get("packages_failed") != 0:
        err("package_scan counts mismatch")
    if ps.get("import_match_count") != 54 or len(ps.get("imports") or []) != 54:
        err("package_scan expected 54 imports")
    if ps.get("importers_count") != 19 or len(ps.get("importers") or {}) != 19:
        err("package_scan expected 19 importers")
    if sum((ps.get("importers") or {}).values()) != 54:
        err("package_scan importer counts do not sum to 54")
    if ps.get("name_match_count") != 28 or len(ps.get("name_matches") or []) != 28:
        err("package_scan expected 28 name matches")
    e01_file = "Bacchus/Gameplay/MainGame/State/ED/GA_MainGameState_Ending_01.uasset"
    e02_file = "Bacchus/Gameplay/MainGame/State/ED/GA_MainGameState_Ending_02.uasset"
    ebase_file = "Bacchus/Gameplay/MainGame/State/ED/GA_MainGameState_Ending.uasset"
    bust_file = "Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustBartender.uasset"
    wbk_file = "Bacchus/Gameplay/MainGame/State/ED/WB_Ending_Kari.uasset"
    ti = ps.get("ending_target_imports") or {}
    if (ti.get("Ending") or {}).get("class_importers") != [e01_file, e02_file]:
        err("base Ending class importers expected only Ending_01 and Ending_02")
    if (ti.get("Ending_01") or {}).get("class_importers") != []:
        err("Ending_01 class external importers expected none")
    if (ti.get("Ending_01") or {}).get("cdo_importers") != []:
        err("Ending_01 CDO external importers expected none")
    if (ti.get("Ending_01") or {}).get("external_importers") != []:
        err("Ending_01 external any importers expected none")
    if (ti.get("Ending_02") or {}).get("class_importers") != [] or (ti.get("Ending_02") or {}).get("cdo_importers") != []:
        err("Ending_02 external importers expected none")
    if (ti.get("WB_Ending_Kari") or {}).get("class_importers") != [e01_file, bust_file]:
        err("WB_Ending_Kari class importers expected [Ending_01, BustBartender]")
    if ps.get("ending_01_02_name_hits_outside_self") != []:
        err("Ending_01/02 NameMap hits outside self expected none")
    expected_non_state = sorted(
        [
            "Bacchus/Art/PostProcess/LevelLook/DA_LevelLook_L4.uasset",
            "Bacchus/Art/UI/Ending/WB_Ending.uasset",
            "Bacchus/EventScript/Search/CS_Search_DoorToBar.uasset",
            "Bacchus/EventScript/Search/CS_Serach_ConfirmFinishSearch.uasset",
            "Bacchus/Gameplay/Character/Player/BP_Drinker_Player.uasset",
            "Bacchus/Gameplay/MainGame/State/ED/WB_Ending_Kari.uasset",
        ]
    )
    if ps.get("non_state_name_match_files") != expected_non_state:
        err("non_state_name_match_files mismatch")

    # --- state graph invariants ---
    sg = evidence["state_graph"]
    states = sg.get("states") or []
    ids = [s.get("id") for s in states]
    expected_ids = [
        "1stCheers",
        "BustBartender",
        "BustBoth",
        "BustPlayer",
        "Cheer",
        "ChoiseSkillItem",
        "CoinFlip",
        "CustomDeck",
        "DrawCard",
        "Ending",
        "Ending_01",
        "Ending_02",
        "GameOver",
        "PlayDrinkToBoard",
        "ReduceAlcohol",
        "SelectGlassBartender",
        "SelectGlassPlayer",
        "SelectTrickCard",
        "SelectedGlassBoth",
        "ShuffleDrinksOnBoard",
        "Start",
        "SuggestChangeRules",
    ]
    if sorted(ids) != expected_ids or sg.get("state_count") != 22 or len(ids) != 22:
        err("state_graph expected 22 known states")
    expected_next = {
        "Start": "PlayDrinkToBoard",
        "PlayDrinkToBoard": "ShuffleDrinksOnBoard",
        "ShuffleDrinksOnBoard": "SelectTrickCard",
        "SelectTrickCard": "SelectGlassPlayer",
        "SelectedGlassBoth": "DrawCard",
        "DrawCard": "SuggestChangeRules",
        "SuggestChangeRules": "PlayDrinkToBoard",
        "ChoiseSkillItem": "SuggestChangeRules",
        "ReduceAlcohol": "PlayDrinkToBoard",
        "CustomDeck": "1stCheers",
    }
    links = sg.get("next_state_links") or {}
    if links != expected_next or sg.get("next_state_link_count") != 10:
        err(f"next_state_links expected exact 10 CDO links, got {sg.get('next_state_link_count')}: {links}")
    for src, dst in links.items():
        if src not in ids or dst not in ids:
            err(f"state link refers to unknown state: {src}->{dst}")
        if src in ENDING_STATES:
            err(f"ending state has NextStateAbilityClass link: {src}->{dst}")
    for s in states:
        if s.get("id") in ENDING_STATES:
            if s.get("next_state_target") is not None:
                err(f"ending state next_state_target not None: {s.get('id')}")
            if s.get("outbound_targets"):
                err(f"ending state has outbound links: {s.get('id')} {s.get('outbound_targets')}")
        if s.get("id") == "Ending_02" and s.get("function_count") != 0:
            err("Ending_02 must have 0 functions")
        if s.get("id") == "Ending_01" and s.get("function_count") != 2:
            err("Ending_01 must have 2 functions")
        if s.get("id") == "Ending" and s.get("function_count") != 1:
            err("Ending must have 1 function")
    if sg.get("ending_state_inbound_links") != {sid: [] for sid in ENDING_STATES}:
        err("ending_state_inbound_links expected empty for all 3 Ending states")
    if sg.get("ending_state_outbound_links") != {
        sid: {"next": None, "object_const": []} for sid in ENDING_STATES
    }:
        err("ending_state_outbound_links expected empty for all 3 Ending states")
    if not all((sg.get("import_scan_matches_outbound_links") or {}).values()):
        err("import_scan_matches_outbound_links has false entries")
    if len(sg.get("import_scan_matches_outbound_links") or {}) != 22:
        err("import_scan_matches_outbound_links expected 22 states")
    expected_no_out = sorted(["BustBoth", "Ending", "Ending_01", "Ending_02", "GameOver"])
    if sorted(sg.get("states_without_outbound_links") or []) != expected_no_out:
        err("states_without_outbound_links mismatch")
    if sg.get("ending_base_class_importers_from_inheritance") != [e01_file, e02_file]:
        err("ending_base_class_importers_from_inheritance mismatch")

    # --- blueprint ending assets / WB_Ending_Kari / BustBartender ---
    bea = evidence["blueprint_ending_assets"]
    ending = bea.get("Ending") or {}
    ending01 = bea.get("Ending_01") or {}
    ending02 = bea.get("Ending_02") or {}
    if (ending.get("export_count"), ending.get("function_count"), ending.get("script_expressions")) != (3, 1, 21):
        err("Ending export/function/expression counts mismatch")
    if ending.get("ending_id") != -1 or ending.get("ending_name") is not None:
        err("Ending CDO expected Ending ID=-1 and no Ending Name")
    if ending.get("parent") != "BCS_MainGameStateAbility":
        err("Ending parent expected BCS_MainGameStateAbility")
    gdt = ending.get("get_display_text") or {}
    if gdt.get("format_key") != "976ECF63436FBECE0BE87BA4FB1E4DC1" or gdt.get("format_source") != "ED:{ID}-{Name}":
        err("Ending.GetDisplayText format key/source mismatch")
    if gdt.get("format_arguments_ordered") != ["Name", "ID"]:
        err(f"Ending.GetDisplayText arg order expected ['Name','ID'], got {gdt.get('format_arguments_ordered')}")
    if gdt.get("kismet_count") != 21:
        err("Ending.GetDisplayText kismet_count expected 21")
    if (ending01.get("export_count"), ending01.get("function_count"), ending01.get("script_expressions")) != (4, 2, 14):
        err("Ending_01 export/function/expression counts mismatch")
    if ending01.get("ending_id") != 1 or ending01.get("ending_name") != "敗北":
        err("Ending_01 CDO expected Ending ID=1 Ending Name=敗北")
    if ending01.get("parent") != "GA_MainGameState_Ending_C":
        err("Ending_01 parent expected GA_MainGameState_Ending_C")
    ug01 = ending01.get("ubergraph") or {}
    if (ug01.get("create_wb_ending_kari") or {}).get("count") != 1:
        err("Ending_01 must create WB_Ending_Kari_C exactly once")
    if (ug01.get("set_ending_id") or {}).get("value_source") != "self.Ending ID (inherited CDO Ending ID=1)":
        err("Ending_01 must set Ending ID from self CDO")
    if ug01.get("message_text_key") != "D7C4F3C04187C6B2839848BE2A35306E":
        err("Ending_01 message text key mismatch")
    if not str(ug01.get("message_source_string") or "").startswith("アハハハハ"):
        err("Ending_01 message source string mismatch")
    if ug01.get("set_message_count") != 1 or ug01.get("add_to_player_screen_count") != 1:
        err("Ending_01 message/AddToPlayerScreen counts mismatch")
    if ug01.get("calls_parent_k2_activate_ability_count") != 1:
        err("Ending_01 parent K2_ActivateAbility call expected 1")
    if (ending02.get("export_count"), ending02.get("function_count"), ending02.get("script_expressions")) != (2, 0, 0):
        err("Ending_02 export/function/expression counts mismatch")
    if ending02.get("ending_id") != 2 or ending02.get("ending_name") != "通常勝利":
        err("Ending_02 CDO expected Ending ID=2 Ending Name=通常勝利")
    if ending02.get("parent") != "GA_MainGameState_Ending_C":
        err("Ending_02 parent expected GA_MainGameState_Ending_C")

    wb = evidence["wb_ending_kari"]
    if wb.get("class_name") != "WB_Ending_Kari_C" or wb.get("parent") != "UserWidget":
        err("WB_Ending_Kari class/parent mismatch")
    if wb.get("export_count") != 17 or wb.get("function_count") != 3:
        err("WB_Ending_Kari export/function count mismatch")
    if not wb.get("has_end_id_textblock") or not wb.get("has_end_message_textblock"):
        err("WB_Ending_Kari TextBlock widgets missing")
    flow = wb.get("flow") or {}
    if not flow.get("creates_wb_game_over"):
        err("WB_Ending_Kari must create WB_GameOver_C")
    if flow.get("run_script_relative") != "Battle/CS_Battle_GameOver":
        err("WB_Ending_Kari must run CS_Battle_GameOver")
    if flow.get("format_text_key") != "A277EB524F4944BE08AEC28EB59328A1" or flow.get("format_text_source") != "Ending ID {ID}":
        err("WB_Ending_Kari format key/source mismatch")
    if flow.get("set_text_targets_ordered") != ["TextBlock_EndingID", "TextBlock_EndingMessage"]:
        err("WB_Ending_Kari SetText targets mismatch")
    if flow.get("delay_seconds") != 5.0:
        err("WB_Ending_Kari Delay expected 5.0s")
    if not flow.get("achieve_ending_call"):
        err("WB_Ending_Kari must call AchieveEnding")
    if flow.get("virtual_functions") != ["RemoveFromParent", "To GameOver", "SetText"]:
        err(f"WB_Ending_Kari virtual functions mismatch: {flow.get('virtual_functions')}")
    bust = evidence["bust_bartender_direct_ending"]
    creations = bust.get("wb_ending_kari_creations") or []
    if [(c.get("create_kismet_index"), c.get("set_ending_id_kismet_index"), c.get("add_to_player_screen_kismet_index"), c.get("ending_id")) for c in creations] != [(290, 291, 292, 5), (294, 295, 296, 6)]:
        err("BustBartender direct WB_Ending_Kari creations expected K290/291/292 ID5 and K294/295/296 ID6")
    if bust.get("ending_ids_created") != [5, 6]:
        err("BustBartender ending_ids_created expected [5, 6]")
    if (bust.get("followup_widget_create") or {}).get("kismet_index") != 298 or not str((bust.get("followup_widget_create") or {}).get("target") or "").endswith("WB_Choise.WB_Choise_C"):
        err("BustBartender followup WB_Choise_C create expected at K298")
    aux = evidence["probe_aux_assets"]
    if (((aux.get("WB_Ending") or {}).get("parent")) != "BCS_EndingWidget"):
        err("WB_Ending parent expected BCS_EndingWidget")
    if ((aux.get("WB_Ending") or {}).get("export_count"), (aux.get("WB_Ending") or {}).get("function_count")) != (26, 0):
        err("WB_Ending export/function count mismatch")
    if (aux.get("DA_MainGameRule") or {}).get("ending_named_properties") != []:
        err("fresh DA_MainGameRule CDO should have no ending-named properties")

    # --- event scripts (re-derive from committed decoded JSON) ---
    decoded = loaded["analysis/gameplay/event_scripts_decoded.json"]
    ev = evidence["event_script_ending"]
    fresh_ev = derive_event_script_ending(decoded)
    for key, expected_val in fresh_ev.items():
        if ev.get(key) != expected_val:
            err(f"event_script_ending.{key} differs from re-derived committed decoded JSON")
    if ev.get("scripts_with_ending_commands") != 11 or ev.get("ending_ids") != list(range(1, 12)):
        err("event scripts expected 11 scripts with ending IDs 1..11")
    if ev.get("command_counts") != {cn: 11 for cn in ENDING_COMMAND_CLASSES}:
        err("ending command counts expected 11 each")
    if ev.get("condition_counts") != {
        "BCS_ChobiCondition_EndingReachedThisRun": 8,
        "BCS_ChobiCondition_EndingAchieved": 6,
        "BCS_ChobiCondition_OneNightEnding": 1,
    }:
        err("ending condition counts mismatch")
    if (ev.get("term_occurrences_in_decoded_json") or {}).get("GA_MainGameState_") != 4:
        err("event script GA_MainGameState_ occurrence count expected 4")
    for term in ("GA_MainGameState_Ending", "GA_MainGameState_Ending_01", "GA_MainGameState_Ending_02", "WB_Ending_Kari", "WB_Ending"):
        if (ev.get("term_occurrences_in_decoded_json") or {}).get(term) != 0:
            err(f"event script term {term} expected 0 occurrences")
    if ev.get("ending_blueprint_ref_strings") != []:
        err("event script ending blueprint ref strings expected empty")
    if len(ev.get("non_ending_state_ref_strings") or []) != 1 or "GA_MainGameState_Start" not in (ev.get("non_ending_state_ref_strings") or [""])[0]:
        err("event script non-ending state refs expected only GA_MainGameState_Start")
    thumbs = set(iostore.get("thumbnail_names") or [])
    for s in ev.get("scripts") or []:
        eid = s.get("ending_id")
        n = int(eid) - 1
        expected_thumb = f"T_ENDING_{n * 10:03d}"
        expected_key = f"END_{n * 10:03d}"
        show = s.get("show") or {}
        if show.get("thumbnail_name") != expected_thumb or not str(show.get("thumbnail") or "").endswith(f"/{expected_thumb}.{expected_thumb}"):
            err(f"ending {eid} thumbnail mismatch")
        if expected_thumb not in thumbs:
            err(f"ending {eid} thumbnail {expected_thumb} missing from iostore")
        for field, expected_key_val in (("name", expected_key), ("voice", expected_key + "_VOICE")):
            f = show.get(field) or {}
            if f.get("key") != expected_key_val or f.get("table_id") != ENDING_TEXT_TABLE:
                err(f"ending {eid} {field} key/table mismatch")
        heading = show.get("heading") or {}
        if heading.get("key") not in ENDING_HEADING_KEYS or heading.get("table_id") != ENDING_TEXT_TABLE:
            err(f"ending {eid} heading key/table mismatch")
        pos = s.get("exec_positions") or {}
        ctxs = s.get("exec_contexts") or {}
        a_pos, s_pos, h_pos = pos.get("AchieveEnding"), pos.get("ShowEnding"), pos.get("HideEnding")
        if isinstance(a_pos, int) and isinstance(s_pos, int) and isinstance(h_pos, int):
            if not (a_pos < s_pos < h_pos):
                err(f"ending {eid} expected Achieve < Show < Hide exec positions, got {pos}")
        else:
            # Nested branch (e.g. EVENT_END02 inside CBS_Command_If_1 ElseCommands):
            # all three commands must share one top-level parent and one branch array
            # with strictly increasing branch indexes.
            branch_indexes = []
            parents = set()
            branches = set()
            for cls in ("AchieveEnding", "ShowEnding", "HideEnding"):
                ctx = ctxs.get(cls) or {}
                if ctx.get("kind") != "nested":
                    err(f"ending {eid} {cls} missing exec position and not nested: {ctx}")
                    branch_indexes = []
                    break
                bp = ctx.get("branch_path") or []
                if len(bp) != 1:
                    err(f"ending {eid} {cls} expected single-level nested branch, got {bp}")
                    branch_indexes = []
                    break
                parents.add(ctx.get("top_level_parent_exec_position"))
                branches.add((bp[0].get("parent_export_index"), bp[0].get("branch_property")))
                branch_indexes.append(bp[0].get("branch_index"))
            if branch_indexes:
                if len(parents) != 1 or len(branches) != 1:
                    err(f"ending {eid} nested commands do not share one parent/branch: {ctxs}")
                elif not all(isinstance(x, int) for x in branch_indexes) or not (
                    branch_indexes[0] < branch_indexes[1] < branch_indexes[2]
                ):
                    err(f"ending {eid} expected nested Achieve < Show < Hide branch indexes, got {branch_indexes}")
    loc = ev.get("localization") or {}
    if loc.get("key_count") != 26 or loc.get("keys") != EXPECTED_ENDING_KEYS:
        err("EndingCall localization keys expected exact 26-key list")
    if loc.get("language_count") != 15 or not loc.get("all_keys_have_language_count"):
        err("EndingCall localization expected 15 languages for all 26 keys")
    if ev.get("script_keys_missing_from_localization") != []:
        err("script_keys_missing_from_localization expected []")
    cc = ev.get("cs_battle_gameover_probe_crosscheck") or {}
    if cc.get("matched") is not True:
        err("CS_Battle_GameOver fresh probe crosscheck not matched")

    # --- bar_state p05 cross-check ---
    bar_state = loaded["analysis/gameplay/bar_state_machine_recovered.json"]
    if not any(b.get("id") == SLICE for b in bar_state.get("blockers", [])):
        err("p05 bar_state_machine_recovered.json missing B-T29 blocker")
    p05_ids = {s.get("id") for s in bar_state.get("states", [])}
    if p05_ids != set(ids):
        err("state_graph ids differ from p05 recovered state ids")
    if not any(t.get("id") == "T29" and "Ending_01" in str(t.get("to")) for t in bar_state.get("transitions", [])):
        err("p05 T29 transition not found")

    # --- blueprint probe parent/export cross-check ---
    bp = loaded["analysis/gameplay/blueprint_probe.json"]
    parents = _blueprint_parents(bp)
    expected_parents = {
        "Ending": "BCS_MainGameStateAbility",
        "Ending_01": "GA_MainGameState_Ending_C",
        "Ending_02": "GA_MainGameState_Ending_C",
        "WB_Ending_Kari": "UserWidget",
        "WB_Ending": "BCS_EndingWidget",
    }
    for key, parent in expected_parents.items():
        if (parents.get(key) or {}).get("parent") != parent:
            err(f"blueprint_probe parent mismatch for {key}")
    for key, counts in {
        "Ending": (3, 1, 21),
        "Ending_01": (4, 2, 14),
        "Ending_02": (2, 0, 0),
        "WB_Ending_Kari": (17, 3, 39),
    }.items():
        p = parents.get(key) or {}
        got = (p.get("export_count"), p.get("function_count"), p.get("script_expressions"))
        if got != counts:
            err(f"blueprint_probe counts mismatch for {key}: {got} != {counts}")

    # --- exe analysis invariants ---
    exe = evidence["exe_analysis"]
    sx = inputs.get("shipping_exe") or {}
    if exe.get("sha256") != sx.get("sha256") or exe.get("size") != sx.get("size"):
        err("exe_analysis sha/size differs from inputs.shipping_exe")
    if exe.get("sha256") != "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082":
        err("shipping exe sha256 expected 9c657b78...")
    if exe.get("size") != 151393064:
        err("shipping exe size expected 151393064")
    if exe.get("image_base") != "0x140000000":
        err("exe image base expected 0x140000000")
    for row in exe.get("absent_strings") or []:
        if row.get("ascii_count") != 0 or row.get("utf16_count") != 0:
            err(f"absent string probe unexpectedly present: {row.get('probe')}")
    if len(exe.get("absent_strings") or []) != len(ABSENT_STRING_PROBES):
        err("absent_strings count mismatch")
    present = exe.get("present_strings") or {}
    expected_present = {
        "AchieveEnding": {"ascii": ["0x1478d1270"], "utf16": ["0x147840b34", "0x14785e5d2"]},
        "ShowEnding": {"ascii": [], "utf16": ["0x147867694", "0x147881b62", "0x1479393e8"]},
        "HideEnding": {"ascii": [], "utf16": ["0x14784a2c4", "0x1478662ca", "0x147938fa0"]},
        "NextStateAbilityClass": {"ascii": ["0x1478d3960"], "utf16": []},
        "TransitionToNextState": {"ascii": ["0x1478d2d38"], "utf16": []},
        "GetDisplayText": {"ascii": ["0x147579b70", "0x147579bf8"], "utf16": ["0x147579b10", "0x147579b80"]},
    }
    if present != expected_present:
        err("present_strings mismatch against expected addresses")
    cmd_s = exe.get("ending_command_class_strings") or {}
    for probe in ENDING_COMMAND_STRING_PROBES:
        entry = cmd_s.get(probe) or {}
        if len(entry.get("utf16") or []) != 2:
            err(f"ending command class string expected 2 UTF-16 hits: {probe}")
    anchors = exe.get("anchors") or {}
    expected_anchors = {k: _hex(v) for k, v in ANCHORS.items()}
    if anchors != expected_anchors:
        err("anchors mismatch")
    e8 = exe.get("e8_callers") or {}
    expected_e8 = {k: [] for k in E8_TARGET_NAMES}
    expected_e8["transition_resolver_0x144d38f20"] = ["0x144ccec85", "0x144e03a45"]
    expected_e8["achieve_ending_impl_0x144e051a0"] = ["0x144d1abde", "0x144d72391"]
    if e8 != expected_e8:
        err(f"e8_callers mismatch: {e8}")
    qw = exe.get("qword_refs") or {}
    expected_qw = {k: [] for k in QWORD_TARGET_NAMES}
    expected_qw["show_ending_0x144d86610"] = ["0x147881af8"]
    expected_qw["hide_ending_0x144d7f010"] = ["0x147866260"]
    expected_qw["achieve_ending_exec_thunk_0x144d1ab70"] = ["0x147919318"]
    expected_qw["achieve_ending_command_wrapper_0x144d72190"] = ["0x14785e568"]
    expected_qw["resolver_exec_thunk_0x144ccea50"] = ["0x147852228"]
    if qw != expected_qw:
        err(f"qword_refs mismatch: {qw}")
    srr = exe.get("string_rip_refs") or {}
    show_r = srr.get("show_ending") or {}
    hide_r = srr.get("hide_ending") or {}
    if show_r.get("rip_string_ref_count") != 4 or show_r.get("target_string_vas") != ["0x1479393e8"]:
        err("ShowEnding RIP string refs expected 4 to 0x1479393e8")
    if hide_r.get("rip_string_ref_count") != 2 or hide_r.get("target_string_vas") != ["0x147938fa0"]:
        err("HideEnding RIP string refs expected 2 to 0x147938fa0")
    facts = exe.get("disassembly_facts") or {}
    rf = facts.get("transition_resolver") or {}
    if (rf.get("null_obj_check") or {}).get("minus_one_value") != -1:
        err("resolver null obj expected -1")
    if (rf.get("virtual_lookup") or {}).get("vtable_slot_offset") != "0x790":
        err("resolver vtable slot expected 0x790")
    if (rf.get("result_flags_check") or {}).get("mask") != "0x10200000":
        err("resolver flags mask expected 0x10200000")
    if (rf.get("valid_result_call") or {}).get("target") != "0x1448dee70":
        err("resolver valid-result call target expected 0x1448dee70")
    tf = facts.get("transition_to_next_state") or {}
    if (tf.get("source_state_field") or {}).get("offset") != "0x490":
        err("TransitionToNextState source field expected +0x490")
    if tf.get("resolver_context_class_global") != "0x1476a4fb0":
        err("TransitionToNextState context class global expected 0x1476a4fb0")
    if tf.get("resolver_call_at") != "0x144e03a45" or tf.get("resolver_call_target") != "0x144d38f20":
        err("TransitionToNextState resolver call anchor mismatch")
    ra = tf.get("resolver_args") or {}
    if ra.get("stack_arg5_value") != 0 or ra.get("stack_arg6_value") != -1:
        err("TransitionToNextState stack args expected arg5=0 arg6=-1")
    if tf.get("tail_jump_vtable_offset") != "0x430":
        err("TransitionToNextState tail jump offset expected 0x430")
    xf = facts.get("resolver_exec_thunk") or {}
    if xf.get("context_class_global") != "0x1476a4fb0" or xf.get("resolver_call_at") != "0x144ccec85":
        err("resolver exec thunk facts mismatch")
    af = facts.get("achieve_ending") or {}
    if (af.get("exec_thunk") or {}).get("call_at") != "0x144d1abde" or (af.get("exec_thunk") or {}).get("call_target") != "0x144e051a0":
        err("AchieveEnding exec thunk call anchor mismatch")
    wf = af.get("command_wrapper") or {}
    if wf.get("ending_id_offset") != "0x98" or wf.get("entry_size") != "0x38":
        err("AchieveEnding wrapper ending id offset/entry size mismatch")
    if wf.get("entry_byte_offset") != "0x18" or wf.get("entry_id_offset") != "0x20":
        err("AchieveEnding wrapper entry scan offsets mismatch")
    if wf.get("achieve_call_at") != "0x144d72391" or wf.get("achieve_call_target") != "0x144e051a0":
        err("AchieveEnding wrapper call anchor mismatch")
    if (af.get("impl_head") or {}).get("zero_guard_target") != "0x144e05387":
        err("AchieveEnding impl zero guard mismatch")

    # --- classification section consistency ---
    cl = evidence["classification"]
    if cl.get("blocker") != SLICE:
        err("classification blocker mismatch")
    if cl.get("verdict") != "blueprint_ending_abilities_unreachable_dead_assets_in_shipped_build":
        err("classification verdict mismatch")
    if cl.get("static_closure") is not True or "runtime" not in str(cl.get("confidence")):
        err("classification static_closure/confidence mismatch")
    if len(cl.get("shipped_ending_paths") or []) != 4:
        err("classification shipped_ending_paths expected 4 paths")
    rp = cl.get("runtime_pending_probe") or {}
    if "0x144e051a0" not in str(rp) or "0x144d86610" not in str(rp) or "0x144d7f010" not in str(rp):
        err("runtime_pending_probe missing key native anchors")
    if not cl.get("limitations"):
        err("classification limitations missing")

    # --- optional deep exe re-scan ---
    if exe_path is not None:
        exe_path = Path(exe_path)
        if not exe_path.exists():
            err(f"exe path does not exist for --verify-exe: {exe_path}")
        else:
            try:
                fresh_exe = derive_exe_analysis(exe_path)
            except Exception as exc:
                err(f"--verify-exe analysis failed: {exc}")
            else:
                if fresh_exe != exe:
                    diff_keys = sorted(
                        k for k in set(fresh_exe) | set(exe) if fresh_exe.get(k) != exe.get(k)
                    )
                    err(f"--verify-exe differs in keys: {diff_keys}")
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--emit", action="store_true", help="rebuild derived evidence from raw inputs")
    mode.add_argument("--check", action="store_true", help="verify committed evidence offline")
    parser.add_argument("--state-probe", type=Path, help="raw StateProbe JSON (emit only)")
    parser.add_argument("--import-scan", type=Path, help="raw P15Probe import scan JSON (emit only)")
    parser.add_argument("--exe", type=Path, help="original shipping exe (emit; optional for --check --verify-exe)")
    parser.add_argument("--out", type=Path, default=DEFAULT_EVIDENCE, help="output evidence path for --emit")
    parser.add_argument("--evidence", type=Path, default=DEFAULT_EVIDENCE, help="evidence path for --check")
    parser.add_argument("--repo-root", type=Path, default=REPO_ROOT)
    parser.add_argument("--verify-exe", action="store_true", help="also re-scan exe during --check")
    args = parser.parse_args(argv)

    if args.emit:
        if not args.state_probe or not args.import_scan or not args.exe:
            parser.error("--emit requires --state-probe, --import-scan and --exe")
        evidence = build_evidence(args.state_probe, args.import_scan, args.exe, args.repo_root)
        out_text = json.dumps(evidence, ensure_ascii=False, indent=1, sort_keys=True) + "\n"
        args.out.write_text(out_text, encoding="utf-8", newline="\n")
        errs = check_evidence(evidence, repo_root=args.repo_root)
        print(
            f"[p15-a34] emitted {args.out} bytes={len(out_text.encode('utf-8'))} "
            f"self_digest={evidence['self_digest']} check={'OK' if not errs else 'FAIL'}"
        )
        for e in errs:
            print(f"[p15-a34] ERROR: {e}")
        return 0 if not errs else 1

    evidence = read_json(args.evidence)
    verify_exe = args.exe if args.verify_exe else None
    if args.verify_exe and not verify_exe:
        parser.error("--verify-exe requires --exe")
    errs = check_evidence(evidence, repo_root=args.repo_root, exe_path=verify_exe)
    if errs:
        print(f"[p15-a34] check FAIL ({len(errs)} errors)")
        for e in errs:
            print(f"[p15-a34] ERROR: {e}")
        return 1
    sg = evidence["state_graph"]
    print(
        f"[p15-a34] check OK self_digest={evidence['self_digest']} "
        f"states={sg['state_count']} next_links={sg['next_state_link_count']} "
        f"imports={evidence['package_scan']['import_match_count']} "
        f"ending_scripts={evidence['event_script_ending']['scripts_with_ending_commands']}"
        + (" exe=verified" if verify_exe else "")
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

