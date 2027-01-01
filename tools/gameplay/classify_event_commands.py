#!/usr/bin/env python3
"""Classify the remaining generic EventScript command classes (task r27).

Reads the committed derived files:

  analysis/gameplay/event_scripts_decoded.json
  analysis/gameplay/event_command_schema.json

and emits:

  analysis/gameplay/event_command_handlers.json  (documented handler catalog)
  src/story/src/command_table.cpp                (C++ descriptor table)

The classification is mechanical and grounded only in the decoded evidence:

* Each concrete BCS_ChobiCommand_* class that appears in the decoded scripts
  maps to a typed event named after the command (snake_case) plus fields named
  after its schema properties (snake_case). Property normalisation is chosen
  from the schema property type:
    - InstancedStruct / GameplayTag struct -> path/tag summary string
    - TextProperty -> raw FText object + "<field>_key" string-table key
    - EnumProperty -> enum name suffix after "::"
    - everything else -> decoded JSON value copied as-is
* The four BP_ChobiCommand_*_C classes are unmapped Blueprint commands
  (schema mapped=false, zero decoded properties) and stay explicit generic
  "command" events with the documented reason.
* The 41 command classes already handled by r02 are recorded for completeness
  and are not emitted into the r27 C++ descriptor table.

Usage:
  python tools/gameplay/classify_event_commands.py
  python tools/gameplay/classify_event_commands.py --check
  python tools/gameplay/classify_event_commands.py --summary
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Tuple

GENERATOR = "tools/gameplay/classify_event_commands.py"
JSON_SCHEMA = "dgps4.event_command_handlers/1"

BASE_PROPERTIES = {"RequiredContextClass", "ActiveInstance", "TimerWorld"}
COMMAND_PREFIXES = (
    "CBS_Command_",
    "BCS_ChobiCommand_",
    "BP_ChobiCommand_",
)

# r02 command classes (baseline before r27): 37 emitting + 4 silent control.
R02_HANDLERS: Dict[str, Tuple[str, str, str]] = {
    # class_name: (status, event_kind, category)
    "CBS_Command_Comment": ("silent_control", "", "control"),
    "CBS_Command_Label": ("silent_control", "", "control"),
    "CBS_Command_Case": ("silent_control", "", "control"),
    "CBS_Command_Weight": ("silent_control", "", "control"),
    "CBS_Command_Wait": ("typed_event", "wait", "control"),
    "CBS_Command_If": ("typed_event", "if", "control"),
    "CBS_Command_Switch": ("typed_event", "switch", "control"),
    "CBS_Command_Random": ("typed_event", "random", "control"),
    "CBS_Command_RunScript": ("typed_event", "run_script", "control"),
    "CBS_Command_Jump": ("typed_event", "jump", "control"),
    "CBS_Command_Log": ("typed_event", "log", "control"),
    "CBS_Command_CallFunction": ("typed_event", "call_function", "control"),
    "BCS_ChobiCommand_Dialogue": ("typed_event", "dialogue", "dialogue"),
    "BCS_ChobiCommand_DialogueNoVoice": ("typed_event", "dialogue", "dialogue"),
    "BCS_ChobiCommand_AcceptDialogue": ("typed_event", "dialogue", "dialogue"),
    "BCS_ChobiCommand_ChoiceDialogue": ("typed_event", "dialogue", "dialogue"),
    "BCS_ChobiCommand_VoiceSyncDialogue": ("typed_event", "dialogue", "dialogue"),
    "BCS_ChobiCommand_WaitNext": ("typed_event", "wait_next", "wait"),
    "BCS_ChobiCommand_WaitConfirm": ("typed_event", "wait_confirm", "wait"),
    "BCS_ChobiCommand_WaitChoice": ("typed_event", "wait_choice", "wait"),
    "BCS_ChobiCommand_WaitChoiceWithHelp": ("typed_event", "wait_choice", "wait"),
    "BCS_ChobiCommand_WaitEvent": ("typed_event", "wait_event", "wait"),
    "BCS_ChobiCommand_WaitScriptTime": ("typed_event", "wait_script_time", "wait"),
    "BCS_ChobiCommand_WaitMovieTime": ("typed_event", "wait_movie_time", "wait"),
    "BCS_ChobiCommand_WaitPickKeyItems": (
        "typed_event",
        "wait_pick_key_items",
        "wait",
    ),
    "BCS_ChobiCommand_WaitSelectGlass": (
        "typed_event",
        "wait_select_glass",
        "wait",
    ),
    "BCS_ChobiCommand_WaitCameraFade": (
        "typed_event",
        "wait_camera_fade",
        "wait",
    ),
    "BCS_ChobiCommand_WaitFullscreenMovie": (
        "typed_event",
        "wait_fullscreen_movie",
        "wait",
    ),
    "BCS_ChobiCommand_PlaySE": ("typed_event", "play_se", "audio"),
    "BCS_ChobiCommand_StopSE": ("typed_event", "stop_se", "audio"),
    "BCS_ChobiCommand_PlayBGM": ("typed_event", "play_bgm", "audio"),
    "BCS_ChobiCommand_StopBGM": ("typed_event", "stop_bgm", "audio"),
    "BCS_ChobiCommand_SetBGMVolume": ("typed_event", "set_bgm_volume", "audio"),
    "BCS_ChobiCommand_PlayFamAnim": ("typed_event", "play_fam_anim", "animation"),
    "BCS_ChobiCommand_PlaySearchFamAnim": (
        "typed_event",
        "play_fam_anim",
        "animation",
    ),
    "BCS_ChobiCommand_PlayFamAnimNoVoice": (
        "typed_event",
        "play_fam_anim",
        "animation",
    ),
    "BCS_ChobiCommand_PlayFamAnimKeepCamera": (
        "typed_event",
        "play_fam_anim",
        "animation",
    ),
    "BCS_ChobiCommand_FadeIn": ("typed_event", "fade_in", "fade"),
    "BCS_ChobiCommand_FadeOut": ("typed_event", "fade_out", "fade"),
    "BCS_ChobiCommand_StartMainGame": ("typed_event", "start_main_game", "flow"),
    "BCS_ChobiCommand_StartSearchMode": (
        "typed_event",
        "start_search_mode",
        "flow",
    ),
}

# r27 category classification for the 128 schema-mapped BCS classes.
R27_CATEGORIES: Dict[str, str] = {
    # camera transforms, FOV, depth of field, vignette, blur, camera shake
    "BCS_ChobiCommand_CameraShake": "camera",
    "BCS_ChobiCommand_RadialBlur": "camera",
    "BCS_ChobiCommand_ReleaseWinCamera": "camera",
    "BCS_ChobiCommand_ResetCameraOffset": "camera",
    "BCS_ChobiCommand_ResetDepthOfField": "camera",
    "BCS_ChobiCommand_ResetVignette": "camera",
    "BCS_ChobiCommand_SetCameraFOV": "camera",
    "BCS_ChobiCommand_SetCameraOffset": "camera",
    "BCS_ChobiCommand_SetDepthOfField": "camera",
    "BCS_ChobiCommand_SetVignette": "camera",
    # duration-based full-screen fades/overlays
    "BCS_ChobiCommand_ComicBlackOut": "fade",
    "BCS_ChobiCommand_HideComicBlackOut": "fade",
    "BCS_ChobiCommand_HideWhiteOut": "fade",
    "BCS_ChobiCommand_ResetScreenDark": "fade",
    "BCS_ChobiCommand_SetScreenDark": "fade",
    "BCS_ChobiCommand_WhiteOut": "fade",
    # comic presentation
    "BCS_ChobiCommand_ChangeComicImage": "comic",
    "BCS_ChobiCommand_EndComic": "comic",
    "BCS_ChobiCommand_MoveComicImage": "comic",
    "BCS_ChobiCommand_SetComicDialoguePosition": "comic",
    "BCS_ChobiCommand_ShowComicChromaKey": "comic",
    "BCS_ChobiCommand_ShowComicFlipbook": "comic",
    "BCS_ChobiCommand_ShowComicImageOverlay": "comic",
    "BCS_ChobiCommand_StartComic": "comic",
    "BCS_ChobiCommand_StartComicNoSkip": "comic",
    # movie playback / preload
    "BCS_ChobiCommand_HideFullscreenMovie": "movie",
    "BCS_ChobiCommand_PauseMovie": "movie",
    "BCS_ChobiCommand_PlayFullscreenMovie": "movie",
    "BCS_ChobiCommand_PlayMovie": "movie",
    "BCS_ChobiCommand_PlaySkillMovie": "movie",
    "BCS_ChobiCommand_PreloadMovie": "movie",
    "BCS_ChobiCommand_StopMovie": "movie",
    # animation, flipbook, sequence, cut-in preload
    "BCS_ChobiCommand_HidePlayerAnim": "animation",
    "BCS_ChobiCommand_PlayFamTrickCutIn": "animation",
    "BCS_ChobiCommand_PlayFullscreenFlipbook": "animation",
    "BCS_ChobiCommand_PlayPlayerAnim": "animation",
    "BCS_ChobiCommand_PlaySequence": "animation",
    "BCS_ChobiCommand_PreloadFamAnim": "animation",
    "BCS_ChobiCommand_PreloadFamTrickCutIn": "animation",
    "BCS_ChobiCommand_StopFullscreenFlipbook": "animation",
    # UI widgets, overlays, ending/tutorial/item screens
    "BCS_ChobiCommand_HideDeathCall": "ui",
    "BCS_ChobiCommand_HideEnding": "ui",
    "BCS_ChobiCommand_HideFrame": "ui",
    "BCS_ChobiCommand_HideGlowImages": "ui",
    "BCS_ChobiCommand_HideInputGuide": "ui",
    "BCS_ChobiCommand_HideNoise": "ui",
    "BCS_ChobiCommand_HideOverkillBonus": "ui",
    "BCS_ChobiCommand_HideScreenImage": "ui",
    "BCS_ChobiCommand_PlayStaffRoll": "ui",
    "BCS_ChobiCommand_ShowBlackBelt": "ui",
    "BCS_ChobiCommand_ShowDeathCall": "ui",
    "BCS_ChobiCommand_ShowEnding": "ui",
    "BCS_ChobiCommand_ShowGlowImage": "ui",
    "BCS_ChobiCommand_ShowGrowthScreen": "ui",
    "BCS_ChobiCommand_ShowGrowthScreenLeftOnly": "ui",
    "BCS_ChobiCommand_ShowInputGuide": "ui",
    "BCS_ChobiCommand_ShowItemGet": "ui",
    "BCS_ChobiCommand_ShowLevelRoundBanner": "ui",
    "BCS_ChobiCommand_ShowLevelUp": "ui",
    "BCS_ChobiCommand_ShowMainGameHud": "ui",
    "BCS_ChobiCommand_ShowNoise": "ui",
    "BCS_ChobiCommand_ShowOverkillBonus": "ui",
    "BCS_ChobiCommand_ShowRabbitMemo": "ui",
    "BCS_ChobiCommand_ShowScreenImage": "ui",
    "BCS_ChobiCommand_ShowSoulResult": "ui",
    "BCS_ChobiCommand_ShowTipsList": "ui",
    "BCS_ChobiCommand_ShowTutorial": "ui",
    # save/progress/ending tracking and retry bookkeeping
    "BCS_ChobiCommand_AchieveEnding": "save",
    "BCS_ChobiCommand_Achievement": "save",
    "BCS_ChobiCommand_MarkPaintingSeen": "save",
    "BCS_ChobiCommand_MarkTipAcquired": "save",
    "BCS_ChobiCommand_RecordOneNight": "save",
    "BCS_ChobiCommand_RetryFromLastBattleOnRetry": "save",
    "BCS_ChobiCommand_RetryFromPreviousSearchOnRetry": "save",
    "BCS_ChobiCommand_RetryFromSearchOnRetry": "save",
    "BCS_ChobiCommand_SetFamRoomDocumentsRead": "save",
    # main-game flow transitions
    "BCS_ChobiCommand_EndMainGame": "flow",
    "BCS_ChobiCommand_RestartMainGame": "flow",
    "BCS_ChobiCommand_ResumeSearchMode": "flow",
    # voice effect profile commands
    "BCS_ChobiCommand_ClearVoiceEffect": "audio",
    "BCS_ChobiCommand_SetChallengeBGMLevel": "audio",
    "BCS_ChobiCommand_SetVoiceEffect": "audio",
    # board presentation and glass interaction
    "BCS_ChobiCommand_BoardEndFaceToCamera": "board",
    "BCS_ChobiCommand_BoardFaceToCamera": "board",
    "BCS_ChobiCommand_CountUpFamAlcoholMax": "board",
    "BCS_ChobiCommand_EndBoardDrinkPreview": "board",
    "BCS_ChobiCommand_HideBoard": "board",
    "BCS_ChobiCommand_PrepareBoardDrinkPreview": "board",
    "BCS_ChobiCommand_ShowBoard": "board",
    "BCS_ChobiCommand_ShowBoardDrinkPreview": "board",
    "BCS_ChobiCommand_ShowBoardPlayerAlcoholMaxPreview": "board",
    "BCS_ChobiCommand_TiltBoard": "board",
    "BCS_ChobiCommand_AddGlass": "glass",
    "BCS_ChobiCommand_ArrangeGlassesSymmetric": "glass",
    "BCS_ChobiCommand_BreakAllGlasses": "glass",
    "BCS_ChobiCommand_RemoveAllGlasses": "glass",
    "BCS_ChobiCommand_SetGlassLabel": "glass",
    "BCS_ChobiCommand_UseBarDrink": "glass",
    # actors, effects, levels, input, gameplay state, preloading
    "BCS_ChobiCommand_DestroyActor": "actor",
    "BCS_ChobiCommand_SetActorTexture": "actor",
    "BCS_ChobiCommand_SpawnActor": "actor",
    "BCS_ChobiCommand_VanishActor": "actor",
    "BCS_ChobiCommand_SpawnEffect": "effect",
    "BCS_ChobiCommand_StopEffect": "effect",
    "BCS_ChobiCommand_StopEffectImmediate": "effect",
    "BCS_ChobiCommand_HideSubLevel": "level",
    "BCS_ChobiCommand_ShowSubLevel": "level",
    "BCS_ChobiCommand_DisablePlayerControl": "input",
    "BCS_ChobiCommand_EnablePlayerControl": "input",
    "BCS_ChobiCommand_LockInput": "input",
    "BCS_ChobiCommand_AddCoin": "gameplay",
    "BCS_ChobiCommand_AdvanceChallengeRounds": "gameplay",
    "BCS_ChobiCommand_ApplyBattleStartBonus": "gameplay",
    "BCS_ChobiCommand_ApproveLevelAdvance": "gameplay",
    "BCS_ChobiCommand_ClearFamRoomMorningTalk": "gameplay",
    "BCS_ChobiCommand_EnableDrunkEffect": "gameplay",
    "BCS_ChobiCommand_HideSearchFam": "gameplay",
    "BCS_ChobiCommand_SetDrunkEffectLevel": "gameplay",
    "BCS_ChobiCommand_SetFamInRoom": "gameplay",
    "BCS_ChobiCommand_SetGoddessFragmentDisplayHidden": "gameplay",
    "BCS_ChobiCommand_SetKeyItemDisplayHidden": "gameplay",
    "BCS_ChobiCommand_SetPlayerInFamRoom": "gameplay",
    "BCS_ChobiCommand_SetPlayerLocation": "gameplay",
    "BCS_ChobiCommand_SetPlayerRotation": "gameplay",
    "BCS_ChobiCommand_SetPresentationLevel": "gameplay",
    "BCS_ChobiCommand_ShowSearchFam": "gameplay",
    "BCS_ChobiCommand_WarpPlayer": "gameplay",
    "BCS_ChobiCommand_PreloadClass": "system",
}

# The four unmapped BP Blueprint command helpers have no schema mapping and no
# decoded properties in any of their 17 exports, so they stay generic.
UNKNOWN_GENERIC: Dict[str, str] = {
    "BP_ChobiCommand_AddCoinBattleWin_C": (
        "schema mapped=false and all 4 decoded exports have zero properties; "
        "coin-battle-win behavior cannot be grounded from payload evidence"
    ),
    "BP_ChobiCommand_HideCoinUI_C": (
        "schema mapped=false and all 6 decoded exports have zero properties; "
        "hidden coin UI behavior cannot be grounded from payload evidence"
    ),
    "BP_ChobiCommand_HideSelectGlassGuide_C": (
        "schema mapped=false and all 4 decoded exports have zero properties; "
        "glass guide hide behavior cannot be grounded from payload evidence"
    ),
    "BP_ChobiCommand_ShowSelectGlassGuide_C": (
        "schema mapped=false and all 3 decoded exports have zero properties; "
        "glass guide show behavior cannot be grounded from payload evidence"
    ),
}

SNAKE_FIRST = re.compile(r"(.)([A-Z][a-z]+)")
SNAKE_ALL = re.compile(r"([a-z0-9])([A-Z])")


def snake_case(name: str) -> str:
    """Convert a UE property/class token to lowercase snake_case."""
    if re.match(r"^b[A-Z]", name):
        name = name[1:]
    partial = SNAKE_FIRST.sub(r"\1_\2", name)
    return SNAKE_ALL.sub(r"\1_\2", partial).lower()


def command_event_kind(class_name: str) -> str:
    for prefix in sorted(COMMAND_PREFIXES, key=len, reverse=True):
        if class_name.startswith(prefix):
            stem = class_name[len(prefix) :]
            if stem.endswith("_C"):
                stem = stem[:-2]
            return snake_case(stem)
    return snake_case(class_name)


def value_kind(value: Any) -> str:
    if isinstance(value, bool):
        return "bool"
    if isinstance(value, (int, float)):
        return "number"
    if isinstance(value, str):
        return "str"
    if isinstance(value, list):
        return "array"
    if isinstance(value, dict):
        if "instanced_struct" in value:
            keys = sorted(value["instanced_struct"].get("properties", {}).keys())
            return "instanced:" + ",".join(keys)
        if "key" in value and "table_id" in value:
            return "ftext"
        if set(value) == {"x", "y", "z"}:
            return "vec3"
        if set(value) == {"x", "y"}:
            return "vec2"
        if set(value) == {"pitch", "yaw", "roll"}:
            return "rotator"
        if set(value) == {"r", "g", "b", "a"}:
            return "color"
        if "TagName" in value:
            return "tag"
        if "package_index" in value:
            return "ref"
        return "obj:" + ",".join(sorted(value.keys()))
    if value is None:
        return "null"
    return type(value).__name__


def field_normalization(prop_type: Dict[str, Any]) -> str:
    kind = prop_type.get("kind", "")
    if kind == "TextProperty":
        return "text"
    if kind == "EnumProperty":
        return "enum_suffix"
    if kind == "StructProperty" and prop_type.get("struct") in (
        "InstancedStruct",
        "GameplayTag",
    ):
        return "struct_summary"
    return "raw"


CPP_NORMALIZATION = {
    "raw": "FieldNormalization::Raw",
    "struct_summary": "FieldNormalization::StructSummary",
    "text": "FieldNormalization::Text",
    "enum_suffix": "FieldNormalization::EnumSuffix",
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def collect_decoded(
    decoded: Dict[str, Any],
) -> Tuple[Dict[str, List[Dict[str, Any]]], Dict[str, List[str]], int]:
    by_class: Dict[str, List[Dict[str, Any]]] = collections.defaultdict(list)
    context: Dict[str, List[str]] = collections.defaultdict(list)
    total_exports = 0
    for asset in decoded["assets"]:
        asset_path = asset["asset_path"]
        basename = asset_path.rsplit("/", 1)[-1]
        for export in asset["exports"]:
            cls = export["class_name"]
            if not cls.startswith(COMMAND_PREFIXES):
                continue
            total_exports += 1
            by_class[cls].append(export)
            context[cls].append("%s export %d" % (basename, export["export_index"]))
    return by_class, context, total_exports


def build_catalog(
    decoded: Dict[str, Any],
    schema: Dict[str, Any],
    decoded_sha: str,
    schema_sha: str,
    decoded_path: str,
    schema_path: str,
) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    by_class, context, total_exports = collect_decoded(decoded)
    schema_classes = schema["classes"]
    seen = set(by_class)

    expected_known = set(R02_HANDLERS) | set(R27_CATEGORIES) | set(UNKNOWN_GENERIC)
    missing = sorted(expected_known - seen)
    extra = sorted(seen - expected_known)
    if missing or extra:
        raise SystemExit(
            "classification map mismatch: missing=%s extra=%s" % (missing, extra)
        )
    overlap = (
        (set(R02_HANDLERS) & (set(R27_CATEGORIES) | set(UNKNOWN_GENERIC)))
        | (set(R27_CATEGORIES) & set(UNKNOWN_GENERIC))
    )
    if overlap:
        raise SystemExit("duplicate class mappings: %s" % sorted(overlap))

    entries: Dict[str, Any] = {}
    r02_typed = 0
    r02_silent = 0
    r02_exports = 0
    for cls in sorted(R02_HANDLERS):
        status, event_kind, category = R02_HANDLERS[cls]
        if status == "typed_event":
            r02_typed += 1
        else:
            r02_silent += 1
        r02_exports += len(by_class[cls])
        entry: Dict[str, Any] = {
            "origin": "r02",
            "status": status,
            "event_kind": event_kind or None,
            "category": category,
            "decoded_exports": len(by_class[cls]),
        }
        if status == "silent_control":
            entry["reason"] = "silent control-flow node handled by r02 VM dispatch"
        entries[cls] = entry

    # Validate schema-mapped r27 classes and build per-class field evidence.
    typed_specs: List[Dict[str, Any]] = []
    r27_exports = 0
    r27_fields = 0
    for cls in sorted(R27_CATEGORIES):
        category = R27_CATEGORIES[cls]
        schema_entry = schema_classes.get(cls)
        if schema_entry is None or not schema_entry.get("mapped"):
            raise SystemExit("r27 typed class missing mapped schema entry: %s" % cls)
        super_type = schema_entry.get("super_type") or ""
        if not super_type.startswith("BCS_ChobiCommand"):
            raise SystemExit(
                "unexpected super_type for %s: %r" % (cls, super_type)
            )
        exports = by_class[cls]
        r27_exports += len(exports)
        observed: Dict[str, List[Any]] = collections.defaultdict(list)
        for export in exports:
            for prop in export.get("properties", []):
                if prop["name"] in BASE_PROPERTIES:
                    continue
                observed[prop["name"]].append(prop["value"])
        fields: List[Dict[str, Any]] = []
        schema_names = []
        for prop in schema_entry.get("properties", []):
            source = prop["name"]
            if source in BASE_PROPERTIES:
                continue
            schema_names.append(source)
            values = observed.get(source, [])
            types_counter = collections.Counter(value_kind(v) for v in values)
            field = {
                "source": source,
                "target": snake_case(source),
                "normalization": field_normalization(prop["type"]),
                "schema_type": prop["type"].get("kind", ""),
                "observed_count": len(values),
                "observed_types": dict(sorted(types_counter.items())),
            }
            if prop["type"].get("struct"):
                field["struct_type"] = prop["type"]["struct"]
            if prop["type"].get("enum"):
                field["enum_type"] = prop["type"]["enum"]
            if values:
                field["example"] = values[0]
            fields.append(field)
        extra_props = sorted(set(observed) - set(schema_names))
        if extra_props:
            raise SystemExit(
                "observed properties absent from schema for %s: %s"
                % (cls, extra_props)
            )
        targets = [field["target"] for field in fields]
        if len(targets) != len(set(targets)):
            raise SystemExit("duplicate normalized field target for %s" % cls)
        r27_fields += len(fields)
        event_kind = command_event_kind(cls)
        entries[cls] = {
            "origin": "r27",
            "status": "typed_event",
            "event_kind": event_kind,
            "category": category,
            "decoded_exports": len(exports),
            "schema_mapped": True,
            "fields": fields,
            "evidence": (
                "decoded class name + mapped schema properties (mapped=true) + "
                "%d decoded export(s); event kind and field names are snake_case "
                "of the command/property names, normalization follows schema type"
                % len(exports)
            ),
        }
        typed_specs.append(
            {
                "class_name": cls,
                "event_kind": event_kind,
                "category": category,
                "fields": fields,
            }
        )

    unknown_specs: List[Dict[str, Any]] = []
    unknown_exports = 0
    for cls in sorted(UNKNOWN_GENERIC):
        exports = by_class[cls]
        unknown_exports += len(exports)
        props = [
            prop["name"]
            for export in exports
            for prop in export.get("properties", [])
            if prop["name"] not in BASE_PROPERTIES
        ]
        if props:
            raise SystemExit("unknown class unexpectedly has properties: %s" % cls)
        entries[cls] = {
            "origin": "r27",
            "status": "generic_unknown",
            "event_kind": "command",
            "category": "unknown",
            "decoded_exports": len(exports),
            "schema_mapped": False,
            "fields": [],
            "reason": UNKNOWN_GENERIC[cls],
            "decoded_context": context[cls],
        }
        unknown_specs.append(
            {
                "class_name": cls,
                "event_kind": "command",
                "category": "unknown",
                "reason": UNKNOWN_GENERIC[cls],
                "fields": [],
            }
        )

    before_typed_classes = r02_typed + r02_silent
    total_typed_classes = before_typed_classes + len(typed_specs)
    total_command_classes = len(by_class)
    if total_typed_classes + len(unknown_specs) != total_command_classes:
        raise SystemExit("accounting error for command classes")
    if r02_exports + r27_exports + unknown_exports != total_exports:
        raise SystemExit("accounting error for command exports")

    catalog = {
        "schema": JSON_SCHEMA,
        "generator": GENERATOR,
        "source": {
            "decoded_json": decoded_path,
            "decoded_sha256": decoded_sha,
            "schema_json": schema_path,
            "schema_sha256": schema_sha,
            "command_classes_total": total_command_classes,
            "command_exports_total": total_exports,
        },
        "summary": {
            "before_r27": {
                "typed_event_classes": r02_typed,
                "silent_control_classes": r02_silent,
                "typed_classes_total": before_typed_classes,
                "generic_classes": len(typed_specs) + len(unknown_specs),
                "generic_exports": r27_exports + unknown_exports,
            },
            "after_r27": {
                "typed_event_classes": r02_typed + len(typed_specs),
                "silent_control_classes": r02_silent,
                "typed_classes_total": total_typed_classes,
                "r27_new_typed_classes": len(typed_specs),
                "r27_new_typed_exports": r27_exports,
                "r27_new_typed_fields": r27_fields,
                "generic_unknown_classes": len(unknown_specs),
                "generic_unknown_exports": unknown_exports,
                "generic_unknown_names": sorted(UNKNOWN_GENERIC),
            },
            "categories": dict(
                sorted(
                    collections.Counter(
                        entry["category"]
                        for entry in entries.values()
                        if entry["origin"] == "r27"
                    ).items()
                )
            ),
        },
        "classes": entries,
    }
    final_specs = typed_specs + unknown_specs
    for spec in final_specs:
        spec["typed"] = spec.get("event_kind") != "command"
    return catalog, final_specs


def cpp_string(value: str) -> str:
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def render_cpp(specs: Iterable[Dict[str, Any]]) -> str:
    specs = list(specs)
    lines: List[str] = []
    lines.append("// Generated by tools/gameplay/classify_event_commands.py; do not edit")
    lines.append("// by hand. Source evidence: analysis/gameplay/event_scripts_decoded.json")
    lines.append("// and analysis/gameplay/event_command_schema.json.")
    lines.append('#include "dg/story/command_handlers.hpp"')
    lines.append("")
    lines.append("namespace dg {")
    lines.append("namespace story {")
    lines.append("namespace {")
    lines.append("")
    lines.append("constexpr CommandFieldSpec kFields[] = {")
    fields_offset = 0
    offsets: Dict[str, Tuple[int, int]] = {}
    for spec in specs:
        fields = spec["fields"]
        offsets[spec["class_name"]] = (fields_offset, len(fields))
        if fields:
            lines.append("    // " + spec["class_name"])
            for field in fields:
                lines.append(
                    "    {%s, %s, %s},"
                    % (
                        cpp_string(field["source"]),
                        cpp_string(field["target"]),
                        CPP_NORMALIZATION[field["normalization"]],
                    )
                )
        fields_offset += len(fields)
    if not any(spec["fields"] for spec in specs):
        lines.append("    {nullptr, nullptr, FieldNormalization::Raw},")
    lines.append("};")
    lines.append("")
    lines.append("constexpr CommandHandlerSpec kHandlers[] = {")
    for spec in specs:
        offset, count = offsets[spec["class_name"]]
        reason = spec.get("reason", "")
        lines.append(
            "    {%s, %s, %s, %s, %s, %d, %d},"
            % (
                cpp_string(spec["class_name"]),
                cpp_string(spec["event_kind"]),
                cpp_string(spec["category"]),
                "true" if spec["typed"] else "false",
                cpp_string(reason),
                offset,
                count,
            )
        )
    lines.append("};")
    lines.append("constexpr std::size_t kHandlerCount =")
    lines.append("    sizeof(kHandlers) / sizeof(kHandlers[0]);")
    lines.append("")
    lines.append("}  // namespace")
    lines.append("")
    lines.append("const CommandHandlerSpec* find_command_handler(std::string_view class_name) {")
    lines.append("  for (std::size_t i = 0; i < kHandlerCount; ++i) {")
    lines.append("    if (std::string_view(kHandlers[i].class_name) == class_name) {")
    lines.append("      return &kHandlers[i];")
    lines.append("    }")
    lines.append("  }")
    lines.append("  return nullptr;")
    lines.append("}")
    lines.append("")
    lines.append("const CommandHandlerSpec* command_handlers(std::size_t& count) {")
    lines.append("  count = kHandlerCount;")
    lines.append("  return kHandlers;")
    lines.append("}")
    lines.append("")
    lines.append("const CommandFieldSpec* command_fields(const CommandHandlerSpec& handler) {")
    lines.append("  return kFields + handler.field_offset;")
    lines.append("}")
    lines.append("")
    lines.append("}  // namespace story")
    lines.append("}  // namespace dg")
    lines.append("")
    return "\n".join(lines)


def dump_json(data: Dict[str, Any]) -> str:
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def main(argv: List[str] | None = None) -> int:
    repo_root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--decoded",
        default=str(repo_root / "analysis/gameplay/event_scripts_decoded.json"),
    )
    parser.add_argument(
        "--schema",
        default=str(repo_root / "analysis/gameplay/event_command_schema.json"),
    )
    parser.add_argument(
        "--out-json",
        default=str(repo_root / "analysis/gameplay/event_command_handlers.json"),
    )
    parser.add_argument(
        "--out-cpp",
        default=str(repo_root / "src/story/src/command_table.cpp"),
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="verify committed outputs match fresh generation without writing",
    )
    parser.add_argument("--summary", action="store_true")
    args = parser.parse_args(argv)

    decoded_path = Path(args.decoded)
    schema_path = Path(args.schema)
    decoded = json.loads(decoded_path.read_text(encoding="utf-8"))
    schema = json.loads(schema_path.read_text(encoding="utf-8"))

    def rel_or_name(path: Path) -> str:
        try:
            return path.resolve().relative_to(repo_root).as_posix()
        except ValueError:
            return path.name

    catalog, specs = build_catalog(
        decoded,
        schema,
        sha256_file(decoded_path),
        sha256_file(schema_path),
        rel_or_name(decoded_path),
        rel_or_name(schema_path),
    )
    json_text = dump_json(catalog)
    cpp_text = render_cpp(specs)

    summary = catalog["summary"]
    if args.summary or args.check:
        print(json.dumps(summary, indent=2, ensure_ascii=False))

    if args.check:
        mismatches = []
        for out_arg, expected in (
            (args.out_json, json_text),
            (args.out_cpp, cpp_text),
        ):
            out_path = Path(out_arg)
            actual = out_path.read_text(encoding="utf-8") if out_path.exists() else None
            if actual != expected:
                mismatches.append(str(out_path))
        if mismatches:
            print("out of date: " + ", ".join(mismatches), file=sys.stderr)
            return 1
        print("outputs up to date")
        return 0

    out_json = Path(args.out_json)
    out_json.write_text(json_text, encoding="utf-8", newline="\n")
    out_cpp = Path(args.out_cpp)
    out_cpp.write_text(cpp_text, encoding="utf-8", newline="\n")
    print("wrote %s (%d bytes)" % (out_json, len(json_text.encode("utf-8"))))
    print("wrote %s (%d bytes)" % (out_cpp, len(cpp_text.encode("utf-8"))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
