#!/usr/bin/env python3
"""Deterministic extractor for the Drunken Goddess search-mode research (task b10).

Reads the cooked UE5 package JSON export (``<asset>.uasset.json`` /
``<map>.umap.json``; no original binaries required) and writes a single
inventory + flow/rules JSON document.

Usage:
    python tools/gameplay/extract_search_mode.py \
        --export-root C:\\dgps4-cache\\extracted\\cooked_json \
        --out analysis/gameplay/search_mode.json

Only the Python standard library is used. Output ordering is deterministic:
no timestamps, no machine paths, all inventories sorted.
"""

from __future__ import annotations

import argparse
import collections
import json
import os
import re
import sys
from pathlib import Path

SCHEMA = "dgps4.search_mode.v1"
GENERATOR = "tools/gameplay/extract_search_mode.py"
DEFAULT_EXPORT_ROOT = r"C:\dgps4-cache\extracted\cooked_json"

SKIP_PROPS = {"ThumbnailInfo", "AssetImportData", "UberGraphFrame"}

UI_SEARCH_MODE_PACKAGES = [
    "/Game/Bacchus/Art/UI/SeachMode/WB_InteractInputButton",
    "/Game/Bacchus/Art/UI/SeachMode/WB_ItemGet",
    "/Game/Bacchus/Art/UI/SeachMode/WB_RewardAcceptDialogue",
    "/Game/Bacchus/Art/UI/SeachMode/WB_SearchLevelRoundBanner",
    "/Game/Bacchus/Art/UI/SeachMode/WB_SearchMode",
    "/Game/Bacchus/Art/UI/SeachMode/WB_SoulResult",
    "/Game/Bacchus/Art/UI/SeachMode/WB_SoulResult_SoulIcon",
    "/Game/Bacchus/Art/UI/SeachMode/WB_SoulTrickHelpDialog",
    "/Game/Bacchus/Art/UI/SeachMode/WB_SoulTrickResult",
]

UI_RELATED_PACKAGES = [
    "/Game/Bacchus/Art/UI/Common/WB_CommonDialogue_ForSearch",
    "/Game/Bacchus/Art/UI/GameMenu/WB_GameMenu_SoulButton",
    "/Game/Bacchus/Art/UI/Tips/WB_TipsList",
    "/Game/Bacchus/Art/UI/Tips/WB_TipsList_Entry",
    "/Game/Bacchus/Art/UI/Common/WB_TutorialDialog",
    "/Game/Bacchus/Art/UI/Common/WB_MessageBlackBelt",
    "/Game/Bacchus/Art/UI/Common/WB_AutoSaveToast",
    "/Game/Bacchus/Art/UI/Choice/WB_ChoiseSimple",
    "/Game/Bacchus/Art/UI/Common/WB_Common_TrickCancelButton",
    "/Game/Bacchus/Art/UI/Common/WB_Guide_Button",
]

INVENTORY_DIRS = [
    ("ui_search_mode", "/Game/Bacchus/Art/UI/SeachMode"),
    ("event_scripts_search", "/Game/Bacchus/EventScript/Search"),
    ("gameplay_search", "/Game/Bacchus/Gameplay/Search"),
    ("interact_points", "/Game/Bacchus/Gameplay/MainGame/InteractPoint"),
    ("souls", "/Game/Bacchus/Gameplay/MainGame/Soul"),
    ("key_items", "/Game/Bacchus/Gameplay/MainGame/KeyItem"),
    ("game_levels", "/Game/Bacchus/Gameplay/MainGame/Level"),
    ("tips", "/Game/Bacchus/Gameplay/MainGame/Tips"),
    ("maps_main_game", "/Game/Bacchus/Maps/Sandbox/MainGame"),
    ("text_tables", "/Game/Bacchus/Text"),
]

MATERIAL_BASENAMES = [
    "DA_PPDark_SearchLose",
    "MI_PP_LevelLook_L2_Search",
    "MI_PP_LevelLook_L3_Search",
    "MI_PP_LevelLook_L4_Search",
    "MI_PP_SRSOutline_Search",
    "bottlelight_InstSearch",
    "BaseM_OverlayOutline_SoulGlow",
    "MI_OverlayOutline_Hint_SoulGlow_M2",
    "MI_OverlayOutline_Hint_SoulGlow_M2_Gray",
    "MI_OverlayOutline_Hint_SoulGlow_M2_Mirror",
]

EXTRA_AUDIO_BASENAMES = [
    "SA_Seach_Soul",
    "SearchFocus",
    "SoulAura_Loop",
    "Soul_Confess",
    "Soul_Gain",
    "Soul_Interact",
    "TextType_SOUL",
    "SC_MainGame_Serach_FootStep",
    "bgm070",
    "bgm080",
    "bgm090",
    "bgm100",
    "bgm110",
    "bgm120",
    "bgm140",
    "bgm150_2",
    "bgm160",
    "bgm180",
]

AUDIO_KEEP_PROPS = [
    "Duration",
    "bLooping",
    "SoundClassObject",
    "SoundClass",
    "MaxDistance",
    "AttenuationSettings",
    "VolumeMultiplier",
    "Priority",
    "bIsUISound",
    "bAutoActivate",
    "FilePath",
    "PrecacheFile",
    "Sound",
]

INTERACT_ACTOR_CLASSES = (
    "BP_InteractObjectReward_C",
    "BP_InteractObject_Rabbit_C",
    "BP_ApproachMessage_C",
)

INTERACT_LOCAL_PROPS = {
    "SoulAura_Loop",
    "PF_GHOST_A",
    "SoulRoot",
    "Arrow",
    "Box",
    "DefaultSceneRoot",
    "RootComponent",
    "InteractBox",
    "RabbitSprite",
    "MemoSprite",
    "SmokeFlipbook",
    "BlueprintCreatedComponents",
}

COMPONENT_KEEP_PROPS = [
    "BoxExtent",
    "SphereRadius",
    "CapsuleHalfHeight",
    "CapsuleRadius",
    "OuterConeAngle",
    "InnerConeAngle",
    "AttenuationRadius",
    "Intensity",
    "CastShadows",
    "bVisible",
    "bAutoActivate",
    "RelativeLocation",
    "RelativeRotation",
    "RelativeScale3D",
    "FieldOfView",
    "MaxWalkSpeed",
    "MaxWalkSpeedCrouched",
    "MaxAcceleration",
    "BrakingDecelerationWalking",
    "GroundFriction",
    "bOrientRotationToMovement",
    "bUseControllerRotationYaw",
    "bUseInverseSquaredFalloff",
    "SoftSourceRadius",
    "SourceRadius",
    "SourceHeight",
    "Sound",
    "SourceFlipbook",
    "SourceSprite",
    "AttachParent",
]

EXTRA_REFS = dict()  # reserved

PATH_RE = re.compile(r"/Game/[A-Za-z0-9_./\-]+")
LOCAL_REF_RE = re.compile(r"'/Game/([^']+)'")

CMD_PREFIXES = ("BCS_ChobiCommand_", "CBS_Command_", "BP_ChobiCommand_")
COND_PREFIX = "BCS_ChobiCondition_"


def norm_ref(value):
    """Return a normalized /Game/<package> path from any reference string."""
    if not isinstance(value, str):
        return None
    m = PATH_RE.search(value)
    if not m:
        return None
    p = m.group(0).rstrip(".")
    head, _, last = p.rpartition("/")
    pkg = head + "/" + last.split(".")[0]
    return pkg


def natural_key(text):
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", text)]


def strip_ref_token(token):
    if isinstance(token, str) and token.startswith("@ref:"):
        return token[len("@ref:"):]
    return token


def ref_from_value(value):
    """Extract a package path from a normalized prop value (@ref string or {Path:...})."""
    if isinstance(value, str):
        return value[len("@ref:"):] if value.startswith("@ref:") else None
    if isinstance(value, dict):
        path = value.get("Path")
        if isinstance(path, str) and path.startswith("@ref:"):
            return path[len("@ref:"):]
        for x in value.values():
            r = ref_from_value(x)
            if r:
                return r
    if isinstance(value, list):
        for x in value:
            r = ref_from_value(x)
            if r:
                return r
    return None


class Extractor:
    def __init__(self, export_root: Path):
        self.root = Path(export_root)
        self.cache = {}
        self.pkg_files = {}
        self.basename_index = {}
        self.ref_sources = {}
        self.text_uses = {}
        self.lang_order = []
        self.tables = {}
        self._build_index()
        self._load_text_tables()

    # ------------------------------------------------------------------ io
    def _build_index(self):
        for dirpath, _dirnames, filenames in os.walk(self.root):
            for fname in filenames:
                rel = os.path.relpath(os.path.join(dirpath, fname), self.root).replace("\\", "/")
                if fname.endswith(".uasset.json"):
                    pkg = "/Game/" + rel[: -len(".uasset.json")]
                elif fname.endswith(".umap.json"):
                    pkg = "/Game/" + rel[: -len(".umap.json")]
                else:
                    continue
                self.pkg_files[pkg] = rel
                base = pkg.rsplit("/", 1)[-1]
                self.basename_index.setdefault(base, []).append(pkg)
        for base in self.basename_index:
            self.basename_index[base].sort()

    def load_pkg(self, pkg):
        if pkg in self.cache:
            return self.cache[pkg]
        rel = self.pkg_files.get(pkg)
        if rel is None:
            return None
        with open(os.path.join(self.root, rel), "r", encoding="utf-8") as fh:
            d = json.load(fh)
        self.cache[pkg] = d
        return d

    def get_primary(self, d):
        idx = d.get("primary_export_index")
        for e in d.get("exports", []):
            if e.get("export_index") == idx:
                return e
        exports = d.get("exports", [])
        return exports[0] if exports else {}

    def raw_props(self, export):
        return {p["name"]: p["value"] for p in (export.get("properties") or [])}

    def find_basename(self, base):
        cands = self.basename_index.get(base, [])
        return cands[0] if cands else None

    def _load_text_tables(self):
        for pkg in sorted(p for p in self.pkg_files if p.startswith("/Game/Bacchus/Text/DA_LocalizeTextData_")):
            d = self.load_pkg(pkg)
            e = self.get_primary(d)
            pr = self.raw_props(e)
            name = pkg.rsplit("/", 1)[-1]
            langs = (pr.get("Languages") or {}).get("items", [])
            if not self.lang_order:
                self.lang_order = list(langs)
            rows = {}
            for item in (pr.get("LocalizeTexts") or {}).get("items", []):
                texts = (item.get("Texts") or {}).get("items", [])
                rows[item.get("Key")] = {
                    lang: (texts[i] if i < len(texts) else None) for i, lang in enumerate(langs)
                }
            self.tables[name] = {"package": pkg, "langs": langs, "rows": rows}

    # ---------------------------------------------------------------- refs
    def register_ref(self, pkg, source):
        if not pkg:
            return
        self.ref_sources.setdefault(pkg, set()).add(source)

    def ref_present(self, pkg):
        return pkg in self.pkg_files

    # ---------------------------------------------------------------- norm
    def ftext_token(self, v, source):
        table = v.get("table_id") or v.get("table")
        key = v.get("key")
        hist = v.get("history_type")
        if table and table != "None" and key is not None:
            tok = f"{table}:{key}"
            self.text_uses.setdefault(tok, {"table": table, "key": key, "history_type": hist})
        else:
            tok = f"Base:{key}"
            self.text_uses.setdefault(tok, {"table": None, "key": key, "history_type": hist})
        return "@text:" + tok

    def norm(self, v, source):
        if v is None or isinstance(v, (bool, int, float)):
            return v
        if isinstance(v, str):
            if "/Game/" in v:
                local = LOCAL_REF_RE.search(v)
                if local and ":" in local.group(1):
                    return "@local:" + local.group(1).split(":", 1)[1]
                pkg = norm_ref(v)
                if pkg:
                    self.register_ref(pkg, source)
                    return "@ref:" + pkg
            return v
        if isinstance(v, dict):
            if v.get("$type") == "FText" or (
                "key" in v and ("table_id" in v or "table" in v) and "history_type" in v
            ):
                return self.ftext_token(v, source)
            if set(v.keys()) == {"count", "items"}:
                return [self.norm(x, source) for x in v["items"]]
            return {k: self.norm(x, source) for k, x in v.items()}
        if isinstance(v, (list, tuple)):
            return [self.norm(x, source) for x in v]
        return v

    def props_norm(self, export, source):
        out = {}
        for p in export.get("properties") or []:
            if p.get("name") in SKIP_PROPS:
                continue
            out[p["name"]] = self.norm(p.get("value"), source)
        return out

    # ------------------------------------------------------------- generic
    def extract_asset(self, pkg, source_label=None):
        d = self.load_pkg(pkg)
        if d is None:
            return {"package": pkg, "present": False}
        src = source_label or ("asset:" + pkg.rsplit("/", 1)[-1])
        e = self.get_primary(d)
        return {
            "package": pkg,
            "present": True,
            "class": d.get("cooked_class"),
            "primary_export": e.get("name"),
            "export_count": d.get("export_count"),
            "properties": self.props_norm(e, src),
        }

    def extract_generic_exports(self, pkg, source_label=None):
        d = self.load_pkg(pkg)
        if d is None:
            return {"package": pkg, "present": False}
        src = source_label or ("asset:" + pkg.rsplit("/", 1)[-1])
        exports = []
        for e in d.get("exports", []):
            props = self.props_norm(e, src)
            rec = {"name": e.get("name"), "class": e.get("class")}
            if e.get("outer_index") is not None:
                rec["outer_index"] = e.get("outer_index")
            if props:
                rec["properties"] = props
            exports.append(rec)
        return {
            "package": pkg,
            "present": True,
            "class": d.get("cooked_class"),
            "export_count": d.get("export_count"),
            "exports": exports,
        }

    def extract_blueprint(self, pkg, source_label=None):
        d = self.load_pkg(pkg)
        if d is None:
            return {"package": pkg, "present": False}
        src = source_label or ("blueprint:" + pkg.rsplit("/", 1)[-1])
        class_counts = collections.Counter(e.get("class") for e in d.get("exports", []))
        functions = sorted(
            e["name"] for e in d.get("exports", []) if e.get("class") == "Function"
        )
        cdo = next(
            (e for e in d.get("exports", []) if str(e.get("name", "")).startswith("Default__")),
            None,
        )
        components = []
        for e in d.get("exports", []):
            if e.get("class", "").endswith("Component") and not str(e.get("name", "")).startswith("Default__"):
                props = {}
                for p in e.get("properties") or []:
                    if p.get("name") in COMPONENT_KEEP_PROPS:
                        props[p["name"]] = self.norm(p.get("value"), src)
                comp = {"name": e.get("name"), "class": e.get("class")}
                if props:
                    comp["properties"] = props
                components.append(comp)
        return {
            "package": pkg,
            "present": True,
            "class": d.get("cooked_class"),
            "export_count": d.get("export_count"),
            "export_classes": dict(sorted(class_counts.items())),
            "functions": functions,
            "class_default_properties": self.props_norm(cdo, src) if cdo else {},
            "components": sorted(components, key=lambda c: (natural_key(c["name"]), c["class"])),
        }

    # -------------------------------------------------------------- scripts
    def build_paths(self, d):
        ex = {e["export_index"]: e for e in d.get("exports", [])}
        paths = {}

        def path(i):
            if i in paths:
                return paths[i]
            e = ex[i]
            o = e.get("outer_index")
            if o is not None and o in ex:
                paths[i] = path(o) + "." + e["name"]
            else:
                paths[i] = e["name"]
            return paths[i]

        for i in ex:
            path(i)
        return ex, paths

    @staticmethod
    def split_ref(ref):
        if not isinstance(ref, str) or "'" not in ref or ":" not in ref:
            return None
        return ref.rsplit(":", 1)[-1].rstrip("'")

    def extract_script(self, pkg, include_tree=True):
        d = self.load_pkg(pkg)
        if d is None:
            return {"package": pkg, "present": False}
        src = "script:" + pkg.rsplit("/", 1)[-1]
        ex, paths = self.build_paths(d)
        by_path = {p: i for i, p in paths.items()}
        by_name = {}
        for i, e in ex.items():
            by_name.setdefault(e["name"], []).append(i)
        root_export = ex.get(d.get("primary_export_index"), {})
        root_name = root_export.get("name")

        stats = {"comments": 0, "nodes": 0}

        def resolve(ref):
            suffix = self.split_ref(ref)
            if suffix is None:
                return None
            if suffix in by_path:
                return by_path[suffix]
            full = f"{root_name}.{suffix}" if root_name else suffix
            if full in by_path:
                return by_path[full]
            cands = [i for p, i in by_path.items() if p.endswith("." + suffix) or p == suffix]
            if len(cands) == 1:
                return cands[0]
            nm = suffix.split(".")[-1]
            c = by_name.get(nm, [])
            if len(c) == 1:
                return c[0]
            return None

        def cond_obj(ref):
            ci = resolve(ref)
            if ci is None:
                return {"class": "Unresolved", "ref": str(ref)}
            ce = ex[ci]
            cls = ce.get("class", "")
            if cls.startswith(COND_PREFIX):
                cls = cls[len(COND_PREFIX):]
            props = self.props_norm(ce, src)
            rec = {"class": cls}
            if props:
                rec["properties"] = props
            return rec

        def cond_list(value):
            if not isinstance(value, dict):
                return []
            return [cond_obj(r) for r in value.get("items", [])]

        def seq(value):
            if not isinstance(value, dict):
                return []
            out = []
            for r in value.get("items", []):
                node = emit(r)
                if node is not None:
                    out.append(node)
            return out

        def emit(ref):
            idx = resolve(ref)
            if idx is None:
                return {"cmd": "Unresolved", "ref": str(ref)}
            e = ex[idx]
            cls = e.get("class", "")
            raw = self.raw_props(e)
            if cls == "CBS_Command_Comment":
                stats["comments"] += 1
                return None
            if cls == "CBS_Command_If":
                node = {
                    "cmd": "If",
                    "conditions": cond_list(raw.get("Conditions")),
                    "then": seq(raw.get("ThenCommands")),
                }
                els = seq(raw.get("ElseCommands"))
                if els:
                    node["else"] = els
                stats["nodes"] += 1
                return node
            if cls == "CBS_Command_Switch":
                cases = []
                for r in (raw.get("Cases") or {}).get("items", []):
                    c = emit(r)
                    if c is not None:
                        cases.append(c)
                stats["nodes"] += 1
                return {"cmd": "Switch", "cases": cases}
            if cls == "CBS_Command_Case":
                stats["nodes"] += 1
                return {
                    "cmd": "Case",
                    "conditions": cond_list(raw.get("Conditions")),
                    "then": seq(raw.get("Commands")),
                }
            if cls == "CBS_Command_Weight":
                stats["nodes"] += 1
                return {"cmd": "Weight", "commands": seq(raw.get("Commands"))}
            if cls == "CBS_Command_Random":
                stats["nodes"] += 1
                return {
                    "cmd": "Random",
                    "candidates": seq(raw.get("Candidates")),
                }
            short = cls
            for pfx in CMD_PREFIXES:
                if short.startswith(pfx):
                    short = short[len(pfx):]
                    break
            if short.endswith("_C"):
                short = short[:-2]
            node = {"cmd": short}
            props = self.props_norm(e, src)
            if props:
                node["props"] = props
            stats["nodes"] += 1
            return node

        top_props = self.raw_props(root_export) if root_export else {}
        tree = seq(top_props.get("Commands"))

        run_scripts = set()
        call_functions = set()
        sound_refs = set()
        movie_refs = set()
        asset_refs = set()
        text_tokens = set()
        cmd_counts = collections.Counter()

        def scan(value):
            if isinstance(value, str):
                if value.startswith("@ref:"):
                    asset_refs.add(value[len("@ref:"):])
                elif value.startswith("@text:"):
                    text_tokens.add(value[len("@text:"):])
                return
            if isinstance(value, list):
                for x in value:
                    scan(x)
                return
            if isinstance(value, dict):
                cmd = value.get("cmd")
                if isinstance(cmd, str):
                    cmd_counts[cmd] += 1
                    props = value.get("props") or {}
                    if cmd == "CallFunction" and isinstance(props.get("FunctionName"), str):
                        call_functions.add(props["FunctionName"])
                    if cmd == "RunScript" and "Script" in props:
                        r = ref_from_value(props["Script"])
                        if r:
                            run_scripts.add(r)
                    if cmd in ("PlaySE", "PlayBGM", "AcceptDialogue"):
                        for key in ("Sound", "Voice"):
                            if key in props:
                                r = ref_from_value(props[key])
                                if r:
                                    sound_refs.add(r)
                    if cmd in ("PlaySkillMovie", "PlayFullscreenMovie", "PlayMovie") and "Movie" in props:
                        r = ref_from_value(props["Movie"])
                        if r:
                            movie_refs.add(r)
                for v in value.values():
                    scan(v)
                return

        scan(tree)
        for r in list(asset_refs):
            self.register_ref(r, src)

        rec = {
            "package": pkg,
            "name": pkg.rsplit("/", 1)[-1],
            "present": True,
            "class": d.get("cooked_class"),
            "export_count": d.get("export_count"),
            "command_nodes": stats["nodes"],
            "comment_count": stats["comments"],
            "command_counts": dict(sorted(cmd_counts.items())),
            "run_scripts": sorted(run_scripts),
            "call_functions": sorted(call_functions),
            "sound_refs": sorted(sound_refs),
            "movie_refs": sorted(movie_refs),
            "asset_refs": sorted(asset_refs),
            "text_tokens": sorted(text_tokens),
        }
        fp = top_props.get("Fingerprint")
        if fp is not None:
            rec["fingerprint"] = self.norm(fp, src)
        ns = top_props.get("TextNamespaceGuid")
        if ns is not None:
            rec["text_namespace_guid"] = self.norm(ns, src)
        if include_tree:
            rec["tree"] = tree
        return rec

    # ---------------------------------------------------------------- ui
    def extract_widget(self, pkg):
        d = self.load_pkg(pkg)
        if d is None:
            return {"package": pkg, "present": False}
        src = "ui:" + pkg.rsplit("/", 1)[-1]
        ex, paths = self.build_paths(d)
        wt_idx = next(
            (e["export_index"] for e in d.get("exports", []) if e.get("class") == "WidgetTree"),
            None,
        )
        widget_nodes = []
        for e in d.get("exports", []):
            if wt_idx is not None and e.get("outer_index") == wt_idx:
                widget_nodes.append({"name": e.get("name"), "class": e.get("class")})
        widget_nodes.sort(key=lambda n: (natural_key(n["name"]), n["class"]))
        slots = []
        for e in d.get("exports", []):
            if e.get("class", "").endswith("Slot"):
                for p in e.get("properties") or []:
                    if p.get("name") == "Content" and isinstance(p.get("value"), str):
                        m = re.match(r"^(\w+)'/Game/.*:(.+)$", p["value"])
                        if m:
                            slots.append(
                                {
                                    "slot": e["name"],
                                    "content_class": m.group(1),
                                    "content": m.group(2).rstrip("'"),
                                }
                            )
        slots.sort(key=lambda s: (natural_key(s["slot"]), s["content"]))
        animations = sorted(
            e["name"] for e in d.get("exports", []) if e.get("class") == "WidgetAnimation"
        )
        texts = []
        for e in d.get("exports", []):
            for p in e.get("properties") or []:
                if p.get("type") == "TextProperty":
                    value = self.norm(p.get("value"), src)
                    texts.append(
                        {
                            "export": paths.get(e["export_index"], e["name"]),
                            "property": p["name"],
                            "value": value,
                        }
                    )
        texts.sort(key=lambda t: (t["export"], t["property"], str(t["value"])))
        imports = []
        seen_imp = set()
        for i in d.get("imports", []):
            p = i.get("path")
            if not isinstance(p, str) or p.startswith("/Script/"):
                continue
            np = norm_ref(p)
            if np:
                self.register_ref(np, src)
                key = (i.get("type"), i.get("name"), np)
            else:
                key = (i.get("type"), i.get("name"), p)
            if key in seen_imp:
                continue
            seen_imp.add(key)
            imports.append({"type": key[0], "name": key[1], "path": key[2]})
        imports.sort(key=lambda r: (str(r["name"]), str(r["type"]), str(r["path"])))
        class_counts = collections.Counter(e.get("class") for e in d.get("exports", []))
        return {
            "package": pkg,
            "name": pkg.rsplit("/", 1)[-1],
            "present": True,
            "class": d.get("cooked_class"),
            "export_count": d.get("export_count"),
            "export_classes": dict(sorted(class_counts.items())),
            "widgets": widget_nodes,
            "slots": slots,
            "animations": animations,
            "texts": texts,
            "external_imports": imports,
        }

    # --------------------------------------------------------------- maps
    def _actor_root_transform(self, d, actor):
        root_val = None
        for p in actor.get("properties") or []:
            if p.get("name") == "RootComponent" and isinstance(p.get("value"), str):
                root_val = p["value"]
        if not root_val:
            return None
        for e in d.get("exports", []):
            if e.get("outer_index") != actor.get("export_index"):
                continue
            if not str(e.get("class", "")).endswith("Component"):
                continue
            if e.get("name") and e["name"] in root_val:
                pr = {q["name"]: q["value"] for q in e.get("properties") or []}
                out = {}
                for k in ("RelativeLocation", "RelativeRotation", "RelativeScale3D"):
                    if k in pr:
                        out[k] = self.norm(pr[k], "map")
                if out:
                    return out
        return None

    def _actor_camera(self, d, actor, src):
        cams = []
        for e in d.get("exports", []):
            if e.get("outer_index") == actor.get("export_index") and e.get("class") == "CameraComponent":
                props = {}
                for p in e.get("properties") or []:
                    if p.get("name") in (
                        "FieldOfView",
                        "RelativeLocation",
                        "RelativeRotation",
                        "AspectRatio",
                        "bConstrainAspectRatio",
                    ):
                        props[p["name"]] = self.norm(p.get("value"), src)
                cams.append({"name": e.get("name"), "properties": props})
        return cams

    def extract_main_map(self):
        pkg = "/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame"
        d = self.load_pkg(pkg)
        if d is None:
            return {"package": pkg, "present": False}
        src = "map:LV_Sandbox_MainGame"
        streaming = []
        for e in d.get("exports", []):
            if e.get("class") in ("LevelStreamingDynamic", "LevelStreamingAlwaysLoaded"):
                pr = self.raw_props(e)
                wa = pr.get("WorldAsset")
                wa_pkg = norm_ref(wa) if isinstance(wa, str) else None
                if wa_pkg:
                    self.register_ref(wa_pkg, src)
                extra = {}
                for k, v in pr.items():
                    if k in ("WorldAsset", "LevelColor"):
                        continue
                    extra[k] = self.norm(v, src)
                rec = {
                    "name": e.get("name"),
                    "class": e.get("class"),
                    "world_asset": wa_pkg,
                    "present": self.ref_present(wa_pkg) if wa_pkg else False,
                }
                if extra:
                    rec["properties"] = extra
                streaming.append(rec)
        streaming.sort(key=lambda r: (r["world_asset"] or "", r["name"] or ""))
        warp_points = []
        for e in d.get("exports", []):
            if e.get("class") in ("BP_WarpPoint_C", "BP_WarpPoint"):
                pr = self.props_norm(e, src)
                warp_points.append(
                    {
                        "name": e.get("name"),
                        "class": e.get("class"),
                        "properties": pr,
                        "root_transform": self._actor_root_transform(d, e),
                        "cameras": self._actor_camera(d, e, src),
                    }
                )
        world_settings = {}
        for e in d.get("exports", []):
            if e.get("class") in ("BCS_WorldSettings", "WorldSettings"):
                world_settings = self.props_norm(e, src)
                break
        class_counts = collections.Counter(e.get("class") for e in d.get("exports", []))
        return {
            "package": pkg,
            "present": True,
            "export_count": d.get("export_count"),
            "export_classes": dict(sorted(class_counts.items())),
            "streaming_levels": streaming,
            "warp_points": warp_points,
            "world_settings": world_settings,
        }

    def extract_gameplay_map(self):
        pkg = "/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame_GamePlay"
        d = self.load_pkg(pkg)
        if d is None:
            return {"package": pkg, "present": False}
        src = "map:LV_Sandbox_MainGame_GamePlay"
        warp_points = []
        for e in d.get("exports", []):
            if e.get("class") == "BP_WarpPoint_C":
                pr = self.props_norm(e, src)
                warp_points.append(
                    {
                        "name": e.get("name"),
                        "class": e.get("class"),
                        "tags": pr.get("Tags", []),
                        "properties": {k: v for k, v in pr.items() if k != "Tags"},
                        "root_transform": self._actor_root_transform(d, e),
                        "cameras": self._actor_camera(d, e, src),
                    }
                )
        warp_points.sort(key=lambda r: (r["name"] or ""))
        actors = []
        for e in d.get("exports", []):
            if e.get("class") == "BP_Player_Search_C":
                actors.append(
                    {
                        "name": e.get("name"),
                        "class": e.get("class"),
                        "properties": self.props_norm(e, src),
                        "root_transform": self._actor_root_transform(d, e),
                    }
                )
        class_counts = collections.Counter(e.get("class") for e in d.get("exports", []))
        return {
            "package": pkg,
            "present": True,
            "export_count": d.get("export_count"),
            "export_classes": dict(sorted(class_counts.items())),
            "warp_points": warp_points,
            "player_actors": actors,
        }

    def extract_interact_map(self, interact_points):
        pkg = "/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame_InteractObject"
        d = self.load_pkg(pkg)
        if d is None:
            return {"package": pkg, "present": False}
        src = "map:LV_Sandbox_MainGame_InteractObject"
        spot_to_point = {}
        for ip in interact_points:
            spot = ip.get("spot_short")
            if spot:
                spot_to_point[spot] = ip["package"]
        actors = []
        for e in d.get("exports", []):
            if e.get("class") not in INTERACT_ACTOR_CLASSES:
                continue
            raw = self.raw_props(e)
            props = {}
            for p in e.get("properties") or []:
                if p.get("name") in INTERACT_LOCAL_PROPS:
                    continue
                props[p["name"]] = self.norm(p.get("value"), src)
            spot = props.get("InteractPointID")
            spot_short = spot.split("::")[-1] if isinstance(spot, str) else None
            actors.append(
                {
                    "name": e.get("name"),
                    "class": e.get("class"),
                    "spot_id": spot,
                    "spot_short": spot_short,
                    "interact_point_asset": spot_to_point.get(spot_short),
                    "properties": props,
                    "root_transform": self._actor_root_transform(d, e),
                }
            )
        actors.sort(key=lambda r: (r["class"], natural_key(r["name"])))
        class_counts = collections.Counter(e.get("class") for e in d.get("exports", []))
        return {
            "package": pkg,
            "present": True,
            "export_count": d.get("export_count"),
            "export_classes": dict(sorted(class_counts.items())),
            "actors": actors,
        }

    def extract_fam_map(self):
        pkg = "/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_SearchMode_Fam"
        d = self.load_pkg(pkg)
        if d is None:
            return {"package": pkg, "present": False}
        src = "map:LV_Sandbox_SearchMode_Fam"
        actors = []
        for e in d.get("exports", []):
            cls = str(e.get("class", ""))
            if cls.startswith("BP_") or cls.endswith("_C"):
                actors.append(
                    {
                        "name": e.get("name"),
                        "class": cls,
                        "properties": self.props_norm(e, src),
                        "root_transform": self._actor_root_transform(d, e),
                    }
                )
        actors.sort(key=lambda r: (r["class"], natural_key(r["name"] or "")))
        class_counts = collections.Counter(e.get("class") for e in d.get("exports", []))
        return {
            "package": pkg,
            "present": True,
            "export_count": d.get("export_count"),
            "export_classes": dict(sorted(class_counts.items())),
            "actors": actors,
        }

    # ------------------------------------------------------------- sections
    def inventory_dir(self, prefix):
        out = []
        for pkg in sorted(p for p in self.pkg_files if p.startswith(prefix + "/")):
            d = self.load_pkg(pkg)
            out.append(
                {
                    "package": pkg,
                    "class": d.get("cooked_class") if d else None,
                    "export_count": d.get("export_count") if d else None,
                }
            )
        return out

    def build_inventory(self):
        inv = {}
        for key, prefix in INVENTORY_DIRS:
            inv[key] = self.inventory_dir(prefix)
        inv["ui_related"] = []
        for pkg in UI_RELATED_PACKAGES:
            d = self.load_pkg(pkg)
            inv["ui_related"].append(
                {
                    "package": pkg,
                    "class": d.get("cooked_class") if d else None,
                    "export_count": d.get("export_count") if d else None,
                }
            )
        fam_prefix = "/Game/Bacchus/Gameplay/Character/Fam"
        fam_pkgs = sorted(p for p in self.pkg_files if p.startswith(fam_prefix + "/"))
        inv["fam_character_packages"] = {
            "prefix": fam_prefix,
            "package_count": len(fam_pkgs),
            "referenced_only_note": "only search-referenced Fam packages are listed in asset_reference_check",
        }
        return inv

    def extract_interact_points(self):
        pkgs = sorted(p for p in self.pkg_files if p.startswith("/Game/Bacchus/Gameplay/MainGame/InteractPoint/"))
        out = []
        for pkg in pkgs:
            rec = self.extract_asset(pkg)
            props = rec.get("properties") or {}
            spot = props.get("SpotID")
            rec["spot_short"] = spot.split("::")[-1] if isinstance(spot, str) else None
            rec["script"] = strip_ref_token(props.get("Script")) if isinstance(props.get("Script"), str) else None
            out.append(rec)
        return out

    def extract_key_items(self):
        pkgs = sorted(p for p in self.pkg_files if p.startswith("/Game/Bacchus/Gameplay/MainGame/KeyItem/"))
        return [self.extract_asset(pkg) for pkg in pkgs]

    def extract_game_levels(self):
        pkgs = sorted(p for p in self.pkg_files if p.startswith("/Game/Bacchus/Gameplay/MainGame/Level/DA_GameLevel_"))
        out = []
        for pkg in pkgs:
            rec = self.extract_asset(pkg)
            props = rec.get("properties") or {}
            name = pkg.rsplit("/", 1)[-1]
            m = re.match(r"DA_GameLevel_0*(\d+)$", name)
            idx = props.get("LevelIndex")
            if idx is None and m:
                idx = int(m.group(1))
            rec["level_index"] = idx
            rounds = props.get("Rounds") or []
            rec["round_count"] = len(rounds)
            rec["round_alcohol_min"] = min((r.get("FamAlcoholMax", 0) for r in rounds), default=None)
            rec["round_alcohol_max"] = max((r.get("FamAlcoholMax", 0) for r in rounds), default=None)
            out.append(rec)
        out.sort(key=lambda r: (r.get("level_index") or 0, r["package"]))
        return out

    def extract_tips(self):
        pkg = "/Game/Bacchus/Gameplay/MainGame/Tips/DA_Tips"
        rec = self.extract_asset(pkg)
        entries = []
        if rec.get("present"):
            d = self.load_pkg(pkg)
            pr = self.raw_props(self.get_primary(d))
            for it in (pr.get("Entries") or {}).get("items", []):
                entries.append(self.norm(it, "data:DA_Tips"))
        return {"package": pkg, "present": rec.get("present", False), "entry_count": len(entries), "entries": entries}

    def extract_souls(self):
        pkgs = sorted(p for p in self.pkg_files if p.startswith("/Game/Bacchus/Gameplay/MainGame/Soul/"))
        out = []
        for pkg in pkgs:
            rec = self.extract_asset(pkg)
            props = rec.get("properties") or {}
            name = pkg.rsplit("/", 1)[-1]
            cat = props.get("Category")
            if isinstance(cat, str):
                cat = cat.split("::")[-1]
            else:
                m = re.match(r"DA_Soul_(Common|Special|Unique)_", name)
                cat = m.group(1) if m else None
            rec["category"] = cat
            rec["soul_id"] = props.get("SoulID")
            out.append(rec)
        return out

    def extract_input(self):
        pkg = "/Game/Bacchus/Gameplay/Input/IMC_Search"
        d = self.load_pkg(pkg)
        if d is None:
            return {"package": pkg, "present": False}
        src = "input:IMC_Search"
        pr = self.raw_props(self.get_primary(d))
        raw_maps = ((pr.get("DefaultKeyMappings") or {}).get("Mappings") or {}).get("items", [])
        mappings = []
        for m in raw_maps:
            action = m.get("Action")
            action_pkg = norm_ref(action) if isinstance(action, str) else None
            if action_pkg:
                self.register_ref(action_pkg, src)
            mods = []
            for mod in (m.get("Modifiers") or {}).get("items", []):
                if isinstance(mod, str):
                    cls = mod.split("'", 1)[0]
                    mods.append(cls)
            trigs = []
            for trig in (m.get("Triggers") or {}).get("items", []):
                if isinstance(trig, str):
                    trigs.append(trig.split("'", 1)[0])
            key = m.get("Key")
            key_name = key.get("KeyName") if isinstance(key, dict) else key
            rec = {
                "action": action_pkg.rsplit("/", 1)[-1] if action_pkg else action,
                "key": key_name,
                "modifiers": mods,
                "triggers": trigs,
            }
            if isinstance(key, dict) and len(key) > 1:
                rec["key_extra"] = {k: v for k, v in key.items() if k != "KeyName"}
            extra = {k: self.norm(v, src) for k, v in m.items() if k not in ("Action", "Key", "Modifiers", "Triggers")}
            if extra:
                rec["extra"] = extra
            mappings.append(rec)
        return {
            "package": pkg,
            "present": True,
            "class": d.get("cooked_class"),
            "mapping_count": len(mappings),
            "mappings": mappings,
        }

    def audio_summary(self):
        audio_pkgs = sorted(
            p for p in self.ref_sources if p.startswith("/Game/Bacchus/Audio/")
        )
        for base in EXTRA_AUDIO_BASENAMES:
            pkg = self.find_basename(base)
            if pkg and pkg not in audio_pkgs:
                audio_pkgs.append(pkg)
        out = []
        for pkg in sorted(set(audio_pkgs)):
            d = self.load_pkg(pkg)
            if d is None:
                out.append(
                    {
                        "package": pkg,
                        "present": False,
                        "referenced_by": sorted(self.ref_sources.get(pkg, set())),
                    }
                )
                continue
            e = self.get_primary(d)
            pr = self.raw_props(e)
            props = {}
            for k in AUDIO_KEEP_PROPS:
                if k in pr:
                    props[k] = self.norm(pr[k], "audio:" + pkg.rsplit("/", 1)[-1])
            out.append(
                {
                    "package": pkg,
                    "present": True,
                    "class": d.get("cooked_class"),
                    "properties": props,
                    "referenced_by": sorted(self.ref_sources.get(pkg, set())),
                }
            )
        return out

    def movies_summary(self):
        movie_pkgs = sorted(p for p in self.ref_sources if p.startswith("/Game/Bacchus/Movie/"))
        out = []
        for pkg in movie_pkgs:
            d = self.load_pkg(pkg)
            if d is None:
                out.append(
                    {
                        "package": pkg,
                        "present": False,
                        "referenced_by": sorted(self.ref_sources.get(pkg, set())),
                    }
                )
                continue
            e = self.get_primary(d)
            pr = self.raw_props(e)
            rec = {
                "package": pkg,
                "present": True,
                "class": d.get("cooked_class"),
                "referenced_by": sorted(self.ref_sources.get(pkg, set())),
            }
            for k in ("FilePath", "PrecacheFile", "Duration", "bLooping"):
                if k in pr:
                    rec[k] = self.norm(pr[k], "movie:" + pkg.rsplit("/", 1)[-1])
            out.append(rec)
        return out

    # ------------------------------------------------------------ finalize
    def finalize_texts(self):
        texts = {}
        unresolved = []
        for tok, info in sorted(self.text_uses.items()):
            table = info.get("table")
            key = info.get("key")
            row = None
            if table and table in self.tables and key in self.tables[table]["rows"]:
                row = self.tables[table]["rows"][key]
            rec = {
                "table": table,
                "key": key,
                "resolved": row is not None,
                "en": row.get("en") if row else None,
                "ja": row.get("ja") if row else None,
            }
            texts[tok] = rec
            if row is None:
                unresolved.append(tok)
        tables_summary = []
        for name in sorted(self.tables):
            t = self.tables[name]
            ref_count = sum(1 for tok in texts if tok.startswith(name + ":"))
            unresolved_count = sum(
                1 for tok, rec in texts.items() if tok.startswith(name + ":") and not rec["resolved"]
            )
            tables_summary.append(
                {
                    "table": name,
                    "package": t["package"],
                    "key_count": len(t["rows"]),
                    "referenced_key_count": ref_count,
                    "unresolved_referenced_key_count": unresolved_count,
                }
            )
        return {
            "languages": self.lang_order,
            "tables": tables_summary,
            "texts": texts,
            "unresolved_tokens": sorted(unresolved),
        }

    def reference_check(self):
        present = []
        missing = []
        for pkg in sorted(self.ref_sources):
            if self.ref_present(pkg):
                present.append(pkg)
            else:
                missing.append(
                    {"package": pkg, "referenced_by": sorted(self.ref_sources[pkg])}
                )
        return {
            "referenced_package_count": len(self.ref_sources),
            "present_package_count": len(present),
            "missing_package_count": len(missing),
            "present_packages": present,
            "missing_packages": missing,
        }

    # --------------------------------------------------------------- build
    def build(self):
        doc = {
            "schema": SCHEMA,
            "generator": GENERATOR,
            "source": {
                "description": "UE5 cooked package JSON export (cooked_json)",
                "package_count_indexed": len(self.pkg_files),
            },
        }

        # 1. MainGameRule
        rule = self.extract_asset("/Game/Bacchus/Gameplay/MainGame/DA_MainGameRule")
        doc["search_mode_settings"] = rule

        # 2. UI
        doc["ui_search_mode_widgets"] = [self.extract_widget(p) for p in UI_SEARCH_MODE_PACKAGES]
        doc["ui_related_widgets"] = [self.extract_widget(p) for p in UI_RELATED_PACKAGES]

        # 3. Interact points / key items / levels / tips / souls
        interact_points = self.extract_interact_points()
        doc["interact_points"] = interact_points
        doc["key_items"] = self.extract_key_items()
        doc["game_levels"] = self.extract_game_levels()
        doc["tips"] = self.extract_tips()
        souls = self.extract_souls()
        soul_cats = collections.Counter(s.get("category") for s in souls)
        coin_hist = collections.Counter(
            str((s.get("properties") or {}).get("RequiredCoin")) for s in souls
        )
        appear_on = collections.Counter()
        series = collections.Counter()
        guaranteed = 0
        scripts = []
        for s in souls:
            props = s.get("properties") or {}
            if isinstance(props.get("AppearOn"), str):
                appear_on[props["AppearOn"].split("::")[-1]] += 1
            if isinstance(props.get("DrawSeriesID"), str):
                series[props["DrawSeriesID"]] += 1
            if props.get("bGuaranteedWhenAvailable") is True:
                guaranteed += 1
            if isinstance(props.get("AcquireScript"), str):
                scripts.append(strip_ref_token(props["AcquireScript"]))
        doc["souls"] = {
            "count": len(souls),
            "summary": {
                "categories": dict(sorted((str(k), v) for k, v in soul_cats.items())),
                "required_coin_histogram": dict(sorted(coin_hist.items())),
                "appear_on_counts": dict(sorted(appear_on.items())),
                "draw_series_counts": dict(sorted(series.items())),
                "guaranteed_when_available_count": guaranteed,
                "acquire_scripts": sorted(set(s for s in scripts if isinstance(s, str))),
            },
            "assets": souls,
        }

        # 4. EventScripts
        search_script_pkgs = sorted(
            p for p in self.pkg_files if p.startswith("/Game/Bacchus/EventScript/Search/")
        )
        scripts_out = [self.extract_script(p) for p in search_script_pkgs]
        doc["event_scripts"] = scripts_out

        comic_script_pkgs = sorted(
            p for p in self.pkg_files if p.startswith("/Game/Bacchus/EventScript/Comic/")
            and p.rsplit("/", 1)[-1] in ("CS_Comic_EnterToMovie", "CS_Comic_ImageIn", "CS_Comic_Exit")
        )
        comic_scripts = [self.extract_script(p) for p in comic_script_pkgs]

        # Referenced Event scripts: direct RunScript targets from the search/comic scripts,
        # then transitive RunScript targets between Event scripts (script assets only).
        referenced_event_scripts = []
        direct_event_pkgs = sorted(
            p
            for p, srcs in self.ref_sources.items()
            if p.startswith("/Game/Bacchus/EventScript/Event/")
            and any(str(s).startswith("script:") for s in srcs)
        )
        queue = list(direct_event_pkgs)
        done_events = set()
        while queue:
            pkg = queue.pop(0)
            if pkg in done_events:
                continue
            done_events.add(pkg)
            if not self.ref_present(pkg):
                referenced_event_scripts.append(
                    {
                        "package": pkg,
                        "name": pkg.rsplit("/", 1)[-1],
                        "present": False,
                        "referenced_by": sorted(self.ref_sources.get(pkg, set())),
                    }
                )
                continue
            d_ev = self.load_pkg(pkg)
            if d_ev.get("cooked_class") != "CBS_ScriptAsset":
                continue
            rec = self.extract_script(pkg, include_tree=False)
            referenced_event_scripts.append(rec)
            for r in rec.get("run_scripts", []):
                if r.startswith("/Game/Bacchus/EventScript/Event/") and r not in done_events:
                    queue.append(r)
        referenced_event_scripts.sort(key=lambda r: r["package"])
        doc["referenced_event_scripts"] = referenced_event_scripts

        # 5. Player / targeting / input / camera
        doc["player"] = {
            "bp_player_search": self.extract_blueprint(
                "/Game/Bacchus/Gameplay/Search/Player/BP_Player_Search"
            ),
            "data_player_search": self.extract_generic_exports(
                "/Game/Bacchus/Gameplay/Search/Player/Data_PlayerSearch"
            ),
            "abilities": [
                self.extract_blueprint(p)
                for p in sorted(
                    p
                    for p in self.pkg_files
                    if p.startswith("/Game/Bacchus/Gameplay/Search/Player/Ability/GA_SearchMode_Player")
                )
            ],
            "camera_rigs": [
                self.extract_generic_exports(p)
                for p in (
                    "/Game/Bacchus/Gameplay/Camera/CR_FirstPerson_Search",
                    "/Game/Bacchus/Gameplay/Camera/CR_FirstPerson_Search_Toilet",
                    "/Game/Bacchus/Gameplay/Camera/Variable/CSV_PlayerCamera_Search",
                )
            ],
        }
        doc["targeting_preset"] = self.extract_generic_exports(
            "/Game/Bacchus/Gameplay/Search/Player/Ability/DT_TargetPreset_Interact"
        )
        doc["input_imc_search"] = self.extract_input()

        doc["search_blueprints"] = [
            self.extract_blueprint(p)
            for p in (
                "/Game/Bacchus/Gameplay/Search/InteractObject/BP_InteractObjectReward",
                "/Game/Bacchus/Gameplay/Search/InteractObject/BP_ApproachMessage",
                "/Game/Bacchus/Gameplay/Search/Rabbit/BP_InteractObject_Rabbit",
                "/Game/Bacchus/Gameplay/Search/Other/BP_WarpPoint",
            )
        ]

        # 6. Maps
        doc["maps"] = {
            "main_map": self.extract_main_map(),
            "gameplay_map": self.extract_gameplay_map(),
            "interact_object_map": self.extract_interact_map(interact_points),
            "fam_map": self.extract_fam_map(),
        }

        # 7. Materials / post-process
        mats = []
        for base in MATERIAL_BASENAMES:
            pkg = self.find_basename(base)
            if pkg is None:
                mats.append({"basename": base, "present": False})
                continue
            rec = self.extract_asset(pkg)
            rec["basename"] = base
            mats.append(rec)
        doc["materials_and_postprocess"] = mats

        # 8. Comic and movies
        comic_movies = []
        for base in (
            "DA_ComicMovie_SpecialArt000",
            "DA_ComicMovie_SpecialArt010",
            "DA_ComicMovie_SpecialArt020",
            "DA_ComicMovie_SpecialArt030",
        ):
            pkg = self.find_basename(base)
            if pkg is None:
                comic_movies.append({"basename": base, "present": False})
                continue
            rec = self.extract_asset(pkg)
            rec["basename"] = base
            comic_movies.append(rec)
        comic_media = []
        for base in ("MT_Comic_Movie", "MP_Comic_Movie"):
            pkg = self.find_basename(base)
            if pkg is None:
                comic_media.append({"basename": base, "present": False})
                continue
            rec = self.extract_asset(pkg)
            rec["basename"] = base
            comic_media.append(rec)
        doc["comic_and_movies"] = {
            "comic_movie_data_assets": comic_movies,
            "comic_media_assets": comic_media,
            "comic_scripts": comic_scripts,
        }

        # 9. Audio + movies (after every ref has been registered)
        doc["audio"] = self.audio_summary()
        doc["movies"] = self.movies_summary()

        # 10. Inventory / localization / reference check / counts / limitations
        inv = self.build_inventory()
        doc["inventory"] = inv
        loc = self.finalize_texts()
        doc["localization"] = loc
        refcheck = self.reference_check()
        doc["asset_reference_check"] = refcheck

        interact_actors = doc["maps"]["interact_object_map"].get("actors", []) if doc["maps"]["interact_object_map"].get("present") else []
        ready_scripts = sum(1 for s in scripts_out if s.get("present"))
        doc["counts"] = {
            "export_packages_indexed": len(self.pkg_files),
            "ui_search_mode_widgets": len(doc["ui_search_mode_widgets"]),
            "ui_related_widgets": len(doc["ui_related_widgets"]),
            "interact_points": len(interact_points),
            "interact_actors": len(interact_actors),
            "interact_actor_classes": dict(
                sorted(collections.Counter(a["class"] for a in interact_actors).items())
            ),
            "key_item_packages": len(doc["key_items"]),
            "game_levels": len(doc["game_levels"]),
            "tips_entries": doc["tips"]["entry_count"],
            "souls": len(souls),
            "event_scripts_search": len(scripts_out),
            "event_scripts_search_present": ready_scripts,
            "referenced_event_scripts": len(referenced_event_scripts),
            "referenced_event_scripts_missing": sum(
                1 for s in referenced_event_scripts if not s.get("present")
            ),
            "referenced_event_scripts_present": sum(
                1 for s in referenced_event_scripts if s.get("present")
            ),
            "search_blueprints": len(doc["search_blueprints"]),
            "text_tables": len(loc["tables"]),
            "text_tokens_referenced": len(loc["texts"]),
            "text_tokens_unresolved": len(loc["unresolved_tokens"]),
            "referenced_packages": refcheck["referenced_package_count"],
            "referenced_packages_present": refcheck["present_package_count"],
            "referenced_packages_missing": refcheck["missing_package_count"],
            "audio_packages": len(doc["audio"]),
            "movie_packages": len(doc["movies"]),
            "inventory_event_scripts_search": len(inv["event_scripts_search"]),
            "inventory_gameplay_search": len(inv["gameplay_search"]),
            "inventory_fam_character_packages": inv["fam_character_packages"]["package_count"],
            "inventory_maps_main_game": len(inv["maps_main_game"]),
        }

        doc["limitations"] = [
            "BlueprintGeneratedClass Kismet bytecode was not disassembled; only class defaults, component defaults, function names, imports and the referenced Chobi script assets are extracted.",
            "CBS_Command_Comment nodes carry no readable text in the cooked export; they are counted per script but omitted from the command tree.",
            "Data_PlayerSearch is a property bag: its property descriptions are extracted, but serialized float values (MoveSpeed, CameraRotationSpeedRate) are not decoded in the JSON export.",
            "FText values without a StringTable key (history_type Base/None) are placeholders and stay unresolved as @text:Base:* tokens.",
            "Referenced EVENT_060/CS_EVENT_060_00 is absent from the cooked export (only CS_EVENT_060_01 exists); runtime behavior for that branch is unverified.",
            "Map actor placements are only extracted as component RelativeLocation/RelativeRotation values; world-space transforms and gameplay volumes were not simulated.",
            "Dialogue lines are stored as localization keys; English and Japanese strings are resolved in localization.texts, the other 13 languages remain only in the source text tables.",
            "9 Reward map actors (Gramophone, GramophoneBox, WallMirror, PaintingLeft, PaintingRight, Armor, CounterShelf, FamWallet, ToiletMirror) and all 8 rabbit actors have no dedicated DA_InteractPoint_* DataAsset; rabbits use the shared BP_InteractObject_Rabbit script, while the 9 Reward actors have no dedicated script reference (native/Blueprint handling or decorative). Only WallMirror and ToiletMirror have explicit soul-data fixed-spot links.",
        ]
        return doc


def dump_json(obj, out_path: Path):
    out_path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(obj, ensure_ascii=False, indent=2) + "\n"
    out_path.write_text(text, encoding="utf-8", newline="\n")
    return len(text.encode("utf-8"))


def main(argv=None):
    ap = argparse.ArgumentParser(description="Extract search-mode inventory and flow/rules JSON (task b10).")
    ap.add_argument(
        "--export-root",
        default=os.environ.get("DG_COOKED_JSON", DEFAULT_EXPORT_ROOT),
        help="Path to cooked_json export directory (containing Bacchus/... .uasset.json / .umap.json)",
    )
    ap.add_argument(
        "--out",
        default=None,
        help="Output JSON path (default: <repo>/analysis/gameplay/search_mode.json)",
    )
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    export_root = Path(args.export_root)
    if not export_root.is_dir():
        ap.error(f"export root does not exist: {export_root}")
    if args.out:
        out_path = Path(args.out)
    else:
        out_path = Path(__file__).resolve().parents[2] / "analysis" / "gameplay" / "search_mode.json"

    ex = Extractor(export_root)
    doc = ex.build()
    size = dump_json(doc, out_path)
    if not args.quiet:
        print(f"wrote {out_path} ({size} bytes)")
        print(json.dumps(doc["counts"], indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
