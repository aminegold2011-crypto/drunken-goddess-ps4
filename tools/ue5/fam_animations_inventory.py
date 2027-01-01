#!/usr/bin/env python3
"""Build analysis/gameplay/fam_animations.json from typed Fam dumps (tasks b11/b17).

Inputs are produced by tools/ue5/fam_dump (CUE4Parse 1.2.2.202612 plus a
.usmap generated from the shipping executable) and by the repo's IoStore,
video-manifest, event-command-schema and extracted-curve analyses. This script
uses only the Python standard library.

Usage (from the repo root, after producing the typed dumps in %TEMP%):
    python tools/ue5/fam_animations_inventory.py
    python tools/ue5/fam_animations_inventory.py --typed-dir DIR --out FILE

Expected typed dumps in --typed-dir (default %TEMP%):
    fam_typed_main.json        537 selected Fam character/asset packages
    fam_eventscripts_typed.json all 189 EventScript packages (126 scripts)
    fam_trick_typed.json       29 Fam trick/skill packages
    fam_audio_typed.json       52 Fam SE/Voice SoundWave packages

The raw typed dumps and the .usmap are not committed (they carry decoded
original metadata / generated mappings); only this script's deterministic
derived manifest is committed.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import os
import re
import sys
import tempfile
from pathlib import Path

SCHEMA = "dgps4.fam-animations.v1"
GENERATOR = "tools/ue5/fam_animations_inventory.py"
GENERATOR_VERSION = "1.1.0"

DUMP_FILES = [
    ("main", "fam_typed_main.json"),
    ("event_scripts", "fam_eventscripts_typed.json"),
    ("trick", "fam_trick_typed.json"),
    ("audio", "fam_audio_typed.json"),
]
CHECKS: list[dict] = []


def check(check_id: str, actual, expected=None, detail: str | None = None) -> bool:
    """Record a validation check; expected=None means truthiness of actual."""
    if expected is None:
        ok = bool(actual)
    else:
        ok = actual == expected
    CHECKS.append(
        {
            "id": check_id,
            "ok": bool(ok),
            "expected": expected,
            "actual": actual,
            "detail": detail,
        }
    )
    return ok


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def load_json(path: Path):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def load_dump(path: Path) -> dict:
    if not path.is_file():
        raise FileNotFoundError(
            f"required typed dump not found: {path} (run tools/ue5/fam_dump first)"
        )
    doc = load_json(path)
    if doc.get("schema") != "dgps4.fam_typed/1":
        raise ValueError(f"unexpected dump schema in {path}: {doc.get('schema')!r}")
    return doc


# ---------------------------------------------------------------------------
# Reference parsing helpers
# ---------------------------------------------------------------------------

_REF_RE = re.compile(r"^(?P<cls>[A-Za-z0-9_]+)'(?P<inner>[^']+)'$")


def parse_ref(value):
    """Parse an Unreal object reference string into parts, or return None."""
    if not isinstance(value, str):
        return None
    m = _REF_RE.match(value.strip())
    if not m:
        return None
    cls = m.group("cls")
    inner = m.group("inner")
    head, _, tail = inner.partition(":")
    if head.startswith("/Script/"):
        object_name = head.rsplit(".", 1)[-1]
        package_path = head.rsplit(".", 1)[0]
        return {
            "class": cls,
            "package_path": package_path,
            "object_name": object_name,
            "subobject_path": tail or None,
            "subobject_name": tail.split(".")[-1] if tail else None,
            "script_class": True,
        }
    obj_full = head.rsplit("/", 1)[-1]
    object_name = obj_full.split(".", 1)[0]
    package_path = head.rsplit(".", 1)[0] if "." in obj_full else head
    return {
        "class": cls,
        "package_path": package_path,
        "object_name": object_name,
        "subobject_path": tail or None,
        "subobject_name": tail.split(".")[-1] if tail else None,
        "script_class": False,
    }


def ref_path(value):
    """Return a /Game path from a Path struct, dict, or string ref."""
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        p = value.get("Path")
        if isinstance(p, str):
            return p
    return None


def asset_name_from_path(path: str | None) -> str | None:
    if not path:
        return None
    return path.split("/")[-1].split(".")[0]


def short_ref(value):
    """Short readable name for an object reference; non-refs pass through."""
    if not isinstance(value, str):
        return value
    r = parse_ref(value)
    if not r:
        if value.startswith("/Game/") or value.startswith("/Script/"):
            tail = value.split("/")[-1]
            return tail.split(".")[0] if r"'" not in value else value
        return value
    name = r["object_name"]
    if r["subobject_name"]:
        name += ":" + r["subobject_name"]
    return name


def compact_value(value):
    """Recursively compact object refs in dumped property values."""
    if isinstance(value, str):
        if _REF_RE.match(value.strip()):
            return short_ref(value)
        return value
    if isinstance(value, dict):
        if "Path" in value and set(value.keys()) <= {"Path"}:
            return asset_name_from_path(ref_path(value))
        out = {}
        for k, v in value.items():
            if k in ("history",):
                continue
            out[k] = compact_value(v)
        return out
    if isinstance(value, list):
        return [compact_value(v) for v in value]
    return value


def props_of(export: dict) -> dict:
    return {p["name"]: p["value"] for p in export.get("properties", [])}


def compact_props(export: dict) -> dict:
    return {k: compact_value(v) for k, v in props_of(export).items()}


def strip_enum(value):
    if isinstance(value, str) and "::" in value:
        return value.split("::", 1)[1]
    return value


def file_to_package(file_rel: str) -> str:
    """'Bacchus/X.uasset' -> '/Game/Bacchus/X'."""
    if file_rel.endswith(".uasset"):
        file_rel = file_rel[: -len(".uasset")]
    return "/Game/" + file_rel


def basename_noext(path: str | None) -> str | None:
    if not path:
        return None
    return path.rsplit("/", 1)[-1].split(".", 1)[0]


# ---------------------------------------------------------------------------
# 1. Sources
# ---------------------------------------------------------------------------


def build_sources(typed_dir: Path, repo: Path, dumps: dict) -> dict:
    sources = {
        "typed_dumps": {},
        "repo_inputs": {},
        "mappings": None,
    }
    for key, fname in DUMP_FILES:
        p = typed_dir / fname
        doc = dumps[key]
        req = doc.get("requested_assets")
        req_count = len(req) if isinstance(req, list) else req
        loaded = doc.get("loaded_assets")
        failed = doc.get("failed_assets")
        sources["typed_dumps"][key] = {
            "file": fname,
            "bytes": p.stat().st_size,
            "sha256": sha256_file(p),
            "asset_count": len(doc.get("assets", [])),
            "requested_assets": req_count,
            "requested_assets_matches_assets": (
                sorted(req) == sorted(a["file"] for a in doc["assets"]) if isinstance(req, list) else None
            ),
            "loaded_assets": loaded,
            "failed_assets": failed,
            "schema": doc.get("schema"),
            "tool": doc.get("tool"),
            "cue4parse_version": doc.get("cue4parse_version"),
            "engine": doc.get("engine"),
        }
        check(f"dump.{key}.requested", req_count, len(doc["assets"]))
        check(f"dump.{key}.loaded", loaded, len(doc["assets"]))
        check(f"dump.{key}.failed", failed, 0)
        if isinstance(req, list):
            check(f"dump.{key}.requested_match_assets", sorted(req) == sorted(a["file"] for a in doc["assets"]), True)
        if key == "main":
            mappings = dict(doc.get("mappings") or {})
            mappings["committed"] = False
            sources["mappings"] = mappings
            check("mappings.required_for_unversioned", mappings.get("required_for_unversioned_packages"), True)
            check("mappings.usmap_bytes", mappings.get("usmap_bytes"), 1651197)
            check("mappings.usmap_sha256", mappings.get("usmap_sha256"),
                  "d43af4f51953947968efc9240a9eb132e35e58495910d6eb671f879fc08ad0de")

    repo_inputs = [
        ("iostore_packages", repo / "analysis" / "iostore" / "packages.jsonl"),
        ("video_manifest", repo / "analysis" / "video" / "extracted_manifest.json"),
        ("curves", repo / "analysis" / "gameplay" / "extracted" / "data" / "curves.json"),
        ("event_command_schema", repo / "analysis" / "gameplay" / "event_command_schema.json"),
    ]
    for key, p in repo_inputs:
        if not p.is_file():
            raise FileNotFoundError(f"required repo input not found: {p}")
        entry = {
            "path": p.relative_to(repo).as_posix(),
            "bytes": p.stat().st_size,
            "sha256": sha256_file(p),
        }
        if key == "iostore_packages":
            entry["record_count"] = sum(1 for line in open(p, encoding="utf-8") if line.strip())
        elif key == "curves":
            curves_doc = load_json(p)
            entry["category"] = curves_doc.get("category")
            entry["asset_count"] = curves_doc.get("assetCount")
            check("sources.curves_asset_count", curves_doc.get("assetCount"), 6)
        elif key == "event_command_schema":
            entry["purpose"] = "ECBS_CompareOp / EBCS_FamTrickCutIn enum values and BCS_ChobiCondition_* property layouts corroborating native condition semantics"
        sources["repo_inputs"][key] = entry
    return sources


# ---------------------------------------------------------------------------
# 2. Package inventory and reconciliations
# ---------------------------------------------------------------------------

MAIN_GROUPS = [
    ("Art/Character/Fam", "/Game/Bacchus/Art/Character/Fam/", None),
    ("Movie/Fam", "/Game/Bacchus/Movie/Fam/", None),
    ("Gameplay/Character/Fam", "/Game/Bacchus/Gameplay/Character/Fam/", None),
    ("EventScript/FamAnim", "/Game/Bacchus/EventScript/FamAnim/", None),
    ("EventScript/Event/EVENT_010", "/Game/Bacchus/EventScript/Event/EVENT_010/", None),
    (
        "EventScript/Battle/FamRule",
        None,
        (
            "/Game/Bacchus/EventScript/Battle/CS_Battle_FamRule_CutIn",
            "/Game/Bacchus/EventScript/Battle/CS_Battle_FamRule_Suggest",
        ),
    ),
    ("Art/Shared/BaseMaterial/Fam-related", "/Game/Bacchus/Art/Shared/BaseMaterial/", None),
]

TRICK_GROUPS = [
    ("Gameplay/MainGame/SkillItem/FamSkill", "/Game/Bacchus/Gameplay/MainGame/SkillItem/FamSkill/"),
    ("Gameplay/MainGame/SkillItem/Skill", "/Game/Bacchus/Gameplay/MainGame/SkillItem/Skill/"),
    ("Art/UI/MainGame/FamRule", "/Game/Bacchus/Art/UI/MainGame/FamRule/"),
    ("Text", "/Game/Bacchus/Text/"),
]

AUDIO_GROUPS = [
    ("Bacchus/Audio/SE", "/Game/Bacchus/Audio/SE/"),
    ("Bacchus/Audio/Voice", "/Game/Bacchus/Audio/Voice/"),
]


def primary_class(asset: dict) -> str | None:
    tops = [e for e in asset.get("exports", []) if e.get("is_top_level")]
    if not tops:
        return None
    tops.sort(key=lambda e: e.get("export_index", 0))
    return tops[0].get("class")


def classify_group(path: str, groups) -> str:
    for item in groups:
        name, prefix = item[0], item[1]
        exact_tuple = item[2] if len(item) > 2 else None
        if prefix and path.startswith(prefix):
            # Avoid matching a sibling prefix that belongs to a later rule.
            return name
        if exact_tuple and path in exact_tuple:
            return name
    return "other"


def build_package_inventory(repo: Path, dumps: dict) -> dict:
    pkg_file = repo / "analysis" / "iostore" / "packages.jsonl"
    pkg_rows = {}
    with open(pkg_file, "r", encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            row = json.loads(line)
            path = row["package_path"]
            if path in pkg_rows:
                raise ValueError(f"duplicate package_path in {pkg_file}: {path}")
            pkg_rows[path] = row
    check("packages.iostore_row_count", len(pkg_rows), 4201)

    # Note: Gameplay/Character/Fam is checked before generic? MAIN_GROUPS order
    # is fine because groups do not overlap. Art/Character/Fam/ does not match
    # Art/Shared/BaseMaterial/.
    fam_rule_exact = {
        "/Game/Bacchus/EventScript/Battle/CS_Battle_FamRule_CutIn",
        "/Game/Bacchus/EventScript/Battle/CS_Battle_FamRule_Suggest",
    }

    def main_group(path: str) -> str:
        for name, prefix, _ in MAIN_GROUPS:
            if prefix and path.startswith(prefix):
                return name
        if path in fam_rule_exact:
            return "EventScript/Battle/FamRule"
        return "other"

    selections = {}
    all_pkgs = {}
    for sel_key, dump_key, grouper in [
        ("main", "main", main_group),
        ("event_scripts", "event_scripts", None),
        ("trick", "trick", lambda p: classify_group(p, TRICK_GROUPS)),
        ("audio", "audio", lambda p: classify_group(p, AUDIO_GROUPS)),
    ]:
        assets = sorted(dumps[dump_key]["assets"], key=lambda a: a["file"])
        entries = []
        for a in assets:
            pkg = file_to_package(a["file"])
            row = pkg_rows.get(pkg)
            entry = {
                "package_path": pkg,
                "source_file": a["file"],
                "primary_class": primary_class(a),
                "in_iostore_catalog": row is not None,
            }
            if row is not None:
                entry["package_type"] = row.get("package_type")
                entry["pak_path"] = row.get("pak_path")
                entry["container_file"] = row.get("container_file")
                if grouper:
                    entry["group"] = grouper(pkg)
            entries.append(entry)
            all_pkgs[pkg] = entry
        found = sum(1 for e in entries if e["in_iostore_catalog"])
        check(f"packages.{sel_key}.all_in_iostore_catalog", found, len(entries))
        raw_req = dumps[dump_key].get("requested_assets")
        sel = {
            "asset_count": len(entries),
            "requested": len(raw_req) if isinstance(raw_req, list) else raw_req,
            "failed": dumps[dump_key].get("failed_assets"),
            "groups": dict(sorted(collections.Counter(e.get("group", "event_scripts") for e in entries).items())),
            "primary_classes": dict(sorted(collections.Counter(str(e["primary_class"]) for e in entries).items())),
            "package_types": dict(sorted(collections.Counter(str(e.get("package_type")) for e in entries).items())),
            "pak_files": dict(sorted(collections.Counter(str(e.get("pak_path", "").split("/")[0]) for e in entries).items())),
            "assets": entries,
        }
        selections[sel_key] = sel

    main_files = {a["file"] for a in dumps["main"]["assets"]}
    event_files = {a["file"] for a in dumps["event_scripts"]["assets"]}
    trick_files = {a["file"] for a in dumps["trick"]["assets"]}
    audio_files = {a["file"] for a in dumps["audio"]["assets"]}
    sets = {
        "main": main_files,
        "event_scripts": event_files,
        "trick": trick_files,
        "audio": audio_files,
    }
    overlaps = {}
    keys = list(sets)
    for i in range(len(keys)):
        for j in range(i + 1, len(keys)):
            a, b = keys[i], keys[j]
            overlaps[f"{a}&{b}"] = len(sets[a] & sets[b])
    union = len(main_files | event_files | trick_files | audio_files)
    check("packages.main.count", len(main_files), 537)
    check("packages.event_scripts.count", len(event_files), 189)
    check("packages.trick.count", len(trick_files), 29)
    check("packages.audio.count", len(audio_files), 52)
    check("packages.union", union, 786)
    check("packages.main_events_overlap", overlaps["main&event_scripts"], 21)
    check("packages.main_trick_overlap", overlaps["main&trick"], 0)
    check("packages.event_trick_overlap", overlaps["event_scripts&trick"], 0)

    # Main group reconciliations.
    mg = selections["main"]["groups"]
    expected_mg = {
        "Art/Character/Fam": 368,
        "Movie/Fam": 54,
        "Gameplay/Character/Fam": 91,
        "EventScript/FamAnim": 8,
        "EventScript/Event/EVENT_010": 11,
        "EventScript/Battle/FamRule": 2,
        "Art/Shared/BaseMaterial/Fam-related": 3,
    }
    check("packages.main.groups", mg, expected_mg)
    check("packages.main.group_sum", sum(v for k, v in mg.items() if k != "other"), 537)
    check("packages.main.no_other_group", mg.get("other", 0), 0)

    # Art/Character/Fam subtree details.
    art_fam = [e for e in selections["main"]["assets"] if e.get("group") == "Art/Character/Fam"]
    art_fam_sub = collections.Counter()
    for e in art_fam:
        rel = e["package_path"][len("/Game/Bacchus/Art/Character/Fam/"):]
        if "/" in rel:
            sub = rel.split("/", 1)[0]
        else:
            sub = "<root>"
        art_fam_sub[sub] += 1
    check("packages.art_fam.subfolders", dict(sorted(art_fam_sub.items())),
          {"Animation": 24, "Mouth": 25, "Texture": 318, "<root>": 1})
    check("packages.art_fam.total", len(art_fam), 368)
    art_classes = collections.Counter(e["primary_class"] for e in art_fam)
    check("packages.art_fam.classes", dict(sorted(art_classes.items())),
          {
              "BCS_FamMouthDataAsset": 1,
              "MaterialInstanceConstant": 1,
              "PaperFlipbook": 24,
              "PaperSprite": 158,
              "Texture2D": 184,
          })
    anim_pkgs = [e for e in art_fam if e["package_path"].startswith("/Game/Bacchus/Art/Character/Fam/Animation/")]
    check("packages.art_fam.animation_total", len(anim_pkgs), 24)
    anim_under_trick = sum(1 for e in anim_pkgs if "/T_FAM_TRICK/" in e["package_path"])
    check("packages.art_fam.animation_trick_flipbooks", anim_under_trick, 9)
    check("packages.art_fam.animation_character_flipbooks", len(anim_pkgs) - anim_under_trick, 15)

    # Gameplay/Fam subtree details (Anim 82, Ability 2, root 7 = 91).
    gameplay_fam = [e for e in selections["main"]["assets"] if e.get("group") == "Gameplay/Character/Fam"]
    gf_sub = collections.Counter()
    for e in gameplay_fam:
        rel = e["package_path"][len("/Game/Bacchus/Gameplay/Character/Fam/"):]
        gf_sub[rel.split("/", 1)[0] if "/" in rel else "<root>"] += 1
    check("packages.gameplay_fam.total", len(gameplay_fam), 91)
    check("packages.gameplay_fam.subfolders", dict(sorted(gf_sub.items())),
          {"<root>": 7, "Ability": 2, "Anim": 82})

    # Audio groups.
    check("packages.audio.groups", selections["audio"]["groups"],
          {"Bacchus/Audio/SE": 15, "Bacchus/Audio/Voice": 37})
    check("packages.audio.classes", selections["audio"]["primary_classes"], {"SoundWave": 52})

    # Trick groups.
    tg = selections["trick"]["groups"]
    check("packages.trick.groups", tg,
          {"Art/UI/MainGame/FamRule": 3, "Gameplay/MainGame/SkillItem/FamSkill": 21,
           "Gameplay/MainGame/SkillItem/Skill": 4, "Text": 1})

    # SkillItem/FamSkill check: 19 items + cutin table + deck = 21.
    famskill = [e for e in selections["trick"]["assets"]
                if e["package_path"].startswith("/Game/Bacchus/Gameplay/MainGame/SkillItem/FamSkill/")]
    famskill_names = {e["package_path"].rsplit("/", 1)[-1] for e in famskill}
    item_names = sorted(n for n in famskill_names if re.match(r"^DA_FamSkillItem_\d{4}$", n))
    check("packages.trick.famskill_item_count", len(item_names), 19)
    check("packages.trick.famskill_other", sorted(famskill_names - set(item_names)),
          ["DA_FamSkillItem_Deck", "DA_FamTrickCutIn"])

    return {
        "selection_policy": {
            "main": "537 explicit Fam character packages: Art/Character/Fam/, Movie/Fam/, Gameplay/Character/Fam/, EventScript/FamAnim/, EventScript/Event/EVENT_010/, CS_Battle_FamRule_CutIn/Suggest, and the 3 Fam materials/filters under Art/Shared/BaseMaterial/.",
            "event_scripts": "All EventScript packages in the extracted tree (189 packages, 126 CBS_ScriptAsset); superset of the 21 EventScript packages in main.",
            "trick": "29 Fam Rule/trick packages: SkillItem/FamSkill (21), SkillItem/Skill (4), Art/UI/MainGame/FamRule (3), Text/DA_LocalizeTextData_FamRule (1).",
            "audio": "52 Fam SoundWave packages: Audio/SE (15) and Audio/Voice (37).",
            "global_name_match_caution": "A whole-game substring search for 'Fam' also matches unrelated UI, effects, audio and story assets outside these selections; counts here are strictly for the explicit selections above.",
        },
        "iostore_catalog_total": len(pkg_rows),
        "overlaps": overlaps,
        "union_asset_count": union,
        "selections": selections,
    }

# ---------------------------------------------------------------------------
# 3. Textures and PaperSprites
# ---------------------------------------------------------------------------


def _size_pair(v):
    if not isinstance(v, dict):
        return None
    return {"x": v.get("X", v.get("x")), "y": v.get("Y", v.get("y"))}


def build_animation_assets(main_assets: list[dict]) -> tuple[dict, dict]:
    textures = []
    sprites = []
    for asset in main_assets:
        src_file = asset["file"]
        pkg_path = file_to_package(src_file)
        for e in asset.get("exports", []):
            if not e.get("is_top_level"):
                continue
            cls = e.get("class")
            props = props_of(e)
            name = e["name"]
            if cls == "Texture2D":
                tex = e.get("texture") or {}
                mips = tex.get("mips", [])
                if pkg_path.startswith("/Game/Bacchus/Art/Character/Fam/Mouth/"):
                    category = "mouth"
                    folder = ""
                    group = "mouth"
                elif pkg_path.startswith("/Game/Bacchus/Art/Character/Fam/Texture/"):
                    category = "character"
                    rel = pkg_path[len("/Game/Bacchus/Art/Character/Fam/Texture/"):]
                    parts = rel.split("/")
                    folder = "/".join(parts[:-1])
                    group = parts[0] if len(parts) > 1 else "<root>"
                elif pkg_path.startswith("/Game/Bacchus/Art/Shared/BaseMaterial/") and name.startswith("FILTER_FAM_"):
                    category = "filter"
                    folder = ""
                    group = "filter"
                else:
                    category = "other"
                    folder = ""
                    group = "other"
                width = tex.get("platform_size_x")
                height = tex.get("platform_size_y")
                rec = {
                    "name": name,
                    "package_path": pkg_path,
                    "source_file": src_file,
                    "category": category,
                    "group": group,
                    "folder": folder,
                    "width": width,
                    "height": height,
                    "pixel_format": tex.get("pixel_format"),
                    "texture_format": tex.get("texture_format"),
                    "imported_size": _size_pair(props.get("ImportedSize")),
                    "compression_settings": strip_enum(props.get("CompressionSettings")),
                    "lod_group": strip_enum(props.get("LODGroup")),
                    "never_stream": props.get("NeverStream"),
                    "mip_count": len(mips),
                    "mips": [
                        {
                            "width": m.get("size_x"),
                            "height": m.get("size_y"),
                            "depth": m.get("size_z"),
                            "data_bytes": m.get("data_bytes"),
                        }
                        for m in mips
                    ],
                    "data_bytes": sum(m.get("data_bytes") or 0 for m in mips),
                }
                textures.append(rec)
            elif cls == "PaperSprite":
                spr = e.get("sprite") or {}
                baked_tex_raw = props.get("BakedSourceTexture")
                baked_tex_ref = parse_ref(baked_tex_raw)
                rec = {
                    "name": name,
                    "package_path": pkg_path,
                    "source_file": src_file,
                    "category": ("character" if pkg_path.startswith("/Game/Bacchus/Art/Character/Fam/Texture/") else "other"),
                    "texture": baked_tex_ref["object_name"] if baked_tex_ref else None,
                    "texture_package_path": baked_tex_ref["package_path"] if baked_tex_ref else None,
                    "texture_class": baked_tex_ref["class"] if baked_tex_ref else None,
                    "pixels_per_unreal_unit": spr.get("pixels_per_unreal_unit_effective"),
                    "pixels_per_unreal_unit_serialized": spr.get("pixels_per_unreal_unit_serialized"),
                    "baked_source_uv": spr.get("baked_source_uv"),
                    "baked_source_dimension": spr.get("baked_source_dimension"),
                    "default_material": short_ref(props.get("DefaultMaterial")),
                    "render_vertex_count": spr.get("render_vertex_count"),
                    "body_setup": short_ref(props.get("BodySetup")),
                }
                sprites.append(rec)

    textures.sort(key=lambda r: r["package_path"])
    sprites.sort(key=lambda r: r["package_path"])
    tex_by_name = {t["name"]: t for t in textures}
    tex_by_path = {t["package_path"]: t for t in textures}

    sprite_to_texture = {}
    paired_count = 0
    for s in sprites:
        t = tex_by_path.get(s["texture_package_path"]) or tex_by_name.get(s["texture"])
        s["texture_resolves"] = t is not None
        s["texture_package_matches_path"] = bool(
            t and s["texture_package_path"] and t["package_path"] == s["texture_package_path"]
        )
        if t is not None:
            paired_count += 1
            s["paired_texture_package"] = t["package_path"]
            t.setdefault("paired_sprites", []).append(s["name"])
            sprite_to_texture[s["name"]] = t["name"]
    for t in textures:
        t["paired_sprites"] = sorted(t.get("paired_sprites", []))
        t["sprite_count"] = len(t["paired_sprites"])

    # Summaries.
    def summarize(items, include_families=False):
        out = {
            "count": len(items),
            "pixel_formats": dict(sorted(collections.Counter(str(t["pixel_format"]) for t in items).items())),
            "compression_settings": dict(sorted(collections.Counter(str(t["compression_settings"]) for t in items).items())),
            "dimensions": dict(sorted(collections.Counter(f"{t['width']}x{t['height']}" for t in items).items())),
            "imported_dimensions": dict(sorted(collections.Counter(
                f"{(t['imported_size'] or {}).get('x')}x{(t['imported_size'] or {}).get('y')}" for t in items
            ).items())),
            "mip_counts": dict(sorted(collections.Counter(t["mip_count"] for t in items).items())),
            "never_stream": dict(sorted(collections.Counter(str(t["never_stream"]) for t in items).items())),
            "total_pixels": sum((t["width"] or 0) * (t["height"] or 0) for t in items),
            "total_data_bytes": sum(t["data_bytes"] for t in items),
        }
        if include_families:
            fams = {}
            for t in items:
                if t["group"] not in fams:
                    fams[t["group"]] = {
                        "count": 0,
                        "pixel_formats": collections.Counter(),
                        "dimensions": collections.Counter(),
                        "data_bytes": 0,
                        "paired_sprites": 0,
                    }
                f = fams[t["group"]]
                f["count"] += 1
                f["pixel_formats"][str(t["pixel_format"])] += 1
                f["dimensions"][f"{t['width']}x{t['height']}"] += 1
                f["data_bytes"] += t["data_bytes"]
                f["paired_sprites"] += t["sprite_count"]
            out["by_folder_group"] = {
                k: {
                    "count": v["count"],
                    "pixel_formats": dict(sorted(v["pixel_formats"].items())),
                    "dimensions": dict(sorted(v["dimensions"].items())),
                    "data_bytes": v["data_bytes"],
                    "paired_sprites": v["paired_sprites"],
                }
                for k, v in sorted(fams.items())
            }
        return out

    by_cat = collections.defaultdict(list)
    for t in textures:
        by_cat[t["category"]].append(t)
    check("textures.total", len(textures), 186)
    check("textures.categories", {k: len(v) for k, v in sorted(by_cat.items())},
          {"character": 160, "filter": 2, "mouth": 24})
    check("textures.all_single_mip", all(t["mip_count"] == 1 for t in textures), True)
    check("sprites.total", len(sprites), 158)
    check("sprites.all_resolve_texture", paired_count, 158)
    check("sprites.all_character", all(s["category"] == "character" for s in sprites), True)
    check("sprites.all_6_vertices", all(s["render_vertex_count"] == 6 for s in sprites), True)
    char_tex = by_cat["character"]
    paired_sprites_by_tex = sum(1 for t in char_tex if t["sprite_count"] > 0)
    unpaired_char = sorted(t["name"] for t in char_tex if t["sprite_count"] == 0)
    check("textures.character_paired", paired_sprites_by_tex, 158)
    check("textures.character_unpaired", unpaired_char, ["T_FAM_STAND1_I_TYPEA", "T_FAM_STAND2_I_TYPEA"])

    build_notes = {
        "sprite_render_geometry": "PaperSprite BakedRenderData is retained in raw dumps only as 6 vertex scalars; this manifest records pixels_per_unreal_unit, BakedSourceUV/Dimension and vertex count. Original 3840x2160 source coordinates scale onto the platform texture via platform_size / baked_source_dimension.",
        "mouth_attachment": "Mouth overlay clips are driven by BCS_FamLipSyncComponent + DA_FamMouthTable; each clip maps a media source and per-frame Y offsets onto two mouth-open textures (SmallOpen/LargeOpen) with optional variant textures.",
        "filters": "FILTER_FAM_Light/Shadow are 3840x2160 DXT5 helper textures referenced by MI_Fam_Movie and the chroma-key/base material graph; they are not character frames.",
    }

    result = {
        "summary": {
            "textures": {
                "total": len(textures),
                "character": summarize(by_cat["character"], include_families=True),
                "mouth": summarize(by_cat["mouth"]),
                "filter": summarize(by_cat["filter"]),
            },
            "sprites": {
                "count": len(sprites),
                "all_resolve_texture": paired_count == len(sprites),
                "render_vertex_counts": dict(sorted(collections.Counter(str(s["render_vertex_count"]) for s in sprites).items())),
                "pixels_per_unreal_unit": dict(sorted(collections.Counter(str(s["pixels_per_unreal_unit"]) for s in sprites).items())),
                "default_materials": dict(sorted(collections.Counter(str(s["default_material"]) for s in sprites).items())),
                "baked_source_dimensions": dict(sorted(collections.Counter(
                    f"{s['baked_source_dimension']['X']}x{s['baked_source_dimension']['Y']}" for s in sprites
                ).items())),
                "texture_reference_counts": dict(sorted(collections.Counter(str(t["sprite_count"]) for t in char_tex).items())),
            },
            "notes": build_notes,
        },
        "character_textures": by_cat["character"],
        "mouth_textures": by_cat["mouth"],
        "filter_textures": by_cat["filter"],
        "sprites": sprites,
    }
    return result, sprite_to_texture


# ---------------------------------------------------------------------------
# 4. PaperFlipbooks and compiled frame sequences
# ---------------------------------------------------------------------------


def _runs_from_sprites(sprites: list[str], sprite_to_texture: dict) -> list[dict]:
    runs = []
    for sp in sprites:
        if runs and runs[-1]["sprite"] == sp:
            runs[-1]["frames"] += 1
        else:
            runs.append({"sprite": sp, "texture": sprite_to_texture.get(sp), "frames": 1})
    return runs


def build_flipbooks(main_assets: list[dict], sprite_to_texture: dict) -> dict:
    flipbooks = []
    trick_sequences = {}
    event010_flipbooks = {}
    for asset in sorted(main_assets, key=lambda a: a["file"]):
        pkg_path = file_to_package(asset["file"])
        for e in asset.get("exports", []):
            if not e.get("is_top_level") or e.get("class") != "PaperFlipbook":
                continue
            props = props_of(e)
            name = e["name"]
            if "/T_FAM_TRICK/" in pkg_path:
                area = "trick"
            elif "Event_010" in name or "/Event/EVENT_010/" in pkg_path:
                area = "event_010"
            elif "/Art/Character/Fam/Animation/" in pkg_path:
                area = "character"
            else:
                area = "other"
            frame_prop = props.get("FramesPerSecond")
            fps_serialized = frame_prop is not None
            fps = float(frame_prop) if fps_serialized and frame_prop else 15.0
            keyframes = props.get("KeyFrames") or []
            if isinstance(keyframes, dict):
                keyframes = keyframes.get("items", [])
            expanded = []
            key_frame_runs = []
            all_frame_run_one = True
            for kf in keyframes:
                ref = kf.get("Sprite")
                pr = parse_ref(ref)
                sp_name = pr["object_name"] if pr else None
                run = kf.get("FrameRun", 1) or 0
                if run != 1:
                    all_frame_run_one = False
                key_frame_runs.append(run)
                for _ in range(run):
                    expanded.append(sp_name)
            num_frames = len(expanded)
            duration = round(num_frames / fps, 6) if fps else None
            sprite_frame_counts = collections.Counter(expanded)
            unique_sprites = []
            for sp in expanded:
                if not any(u["sprite"] == sp for u in unique_sprites):
                    unique_sprites.append({
                        "sprite": sp,
                        "texture": sprite_to_texture.get(sp),
                        "frames": sprite_frame_counts[sp],
                        "texture_resolves": sp in sprite_to_texture,
                    })
            runs = _runs_from_sprites(expanded, sprite_to_texture)
            missing_sprites = [u["sprite"] for u in unique_sprites if not u["texture_resolves"]]
            default_material = props.get("DefaultMaterial")
            rec = {
                "name": name,
                "package_path": pkg_path,
                "source_file": asset["file"],
                "area": area,
                "fps": fps,
                "fps_serialized": fps_serialized,
                "fps_default_used": (not fps_serialized),
                "keyframe_count": len(keyframes),
                "num_frames": num_frames,
                "duration_seconds": duration,
                "all_keyframes_frame_run_1": all_frame_run_one,
                "keyframe_count_equals_num_frames": len(keyframes) == num_frames,
                "unique_sprite_count": len(unique_sprites),
                "unique_sprites": unique_sprites,
                "frame_sprites": expanded,
                "runs": runs,
                "default_material": short_ref(default_material) if default_material else None,
                "missing_sprites": missing_sprites,
                "dump_summary": e.get("flipbook"),
            }
            # Cross-check our decode against the dumper's own summary.
            ds = e.get("flipbook") or {}
            check(
                f"flipbook.{name}.dump_num_frames",
                ds.get("num_frames"),
                num_frames,
            )
            check(
                f"flipbook.{name}.dump_fps",
                ds.get("frames_per_second_effective"),
                fps,
            )
            check(
                f"flipbook.{name}.dump_serialized_fps",
                ds.get("frames_per_second_serialized"),
                fps_serialized,
            )
            check(
                f"flipbook.{name}.dump_duration",
                ds.get("total_duration_seconds"),
                duration,
                detail="both values are rounded to 6 decimals",
            )
            flipbooks.append(rec)
            if area == "trick":
                seq_key = name.replace("PF_FAM_TRICK_", "", 1)
                trick_sequences[seq_key] = {
                    "sequence_key": seq_key,
                    "flipbook": name,
                    "package_path": pkg_path,
                    "num_frames": num_frames,
                    "fps": fps,
                    "duration_seconds": duration,
                    "unique_sprite_count": len(unique_sprites),
                    "run_count": len(runs),
                    "runs": runs,
                }
            elif area == "event_010":
                event010_flipbooks[name] = {
                    "flipbook": name,
                    "package_path": pkg_path,
                    "fps": fps,
                    "num_frames": num_frames,
                    "duration_seconds": duration,
                    "unique_sprite_count": len(unique_sprites),
                    "runs": runs,
                    "unique_sprites": unique_sprites,
                }

    flipbooks.sort(key=lambda r: r["package_path"])
    check("flipbooks.total", len(flipbooks), 30)
    areas = dict(sorted(collections.Counter(f["area"] for f in flipbooks).items()))
    check("flipbooks.areas", areas, {"character": 15, "event_010": 6, "trick": 9})
    check("flipbooks.all_frame_run_1", all(f["all_keyframes_frame_run_1"] for f in flipbooks), True)
    check("flipbooks.all_keyframes_match_frames", all(f["keyframe_count_equals_num_frames"] for f in flipbooks), True)
    check("flipbooks.all_sprites_resolve", all(not f["missing_sprites"] for f in flipbooks), True)
    check("flipbooks.trick_sequence_count", len(trick_sequences), 9)
    check("flipbooks.trick_all_42_frames", all(t["num_frames"] == 42 for t in trick_sequences.values()), True)
    check("flipbooks.event010_count", len(event010_flipbooks), 6)

    char = [f for f in flipbooks if f["area"] == "character"]
    trick = [f for f in flipbooks if f["area"] == "trick"]
    ev = [f for f in flipbooks if f["area"] == "event_010"]

    def fsum(items):
        return {
            "count": len(items),
            "total_frames": sum(f["num_frames"] for f in items),
            "total_duration_seconds": round(sum(f["duration_seconds"] for f in items), 6),
            "fps": dict(sorted(collections.Counter(str(f["fps"]) for f in items).items())),
            "fps_serialized": dict(sorted(collections.Counter(str(f["fps_serialized"]) for f in items).items())),
            "durations_seconds": dict(sorted(collections.Counter(str(f["duration_seconds"]) for f in items).items())),
        }

    return {
        "summary": {
            "total": len(flipbooks),
            "by_area": areas,
            "character": fsum(char),
            "trick": fsum(trick),
            "event_010": fsum(ev),
            "notes": [
                "All 30 PaperFlipbooks store compiled KeyFrames with FrameRun=1 per display frame; keyframe_count == num_frames.",
                "FramesPerSecond is absent on 6 flipbooks (FP_FAM_RESULT_A_TYPEB_01 FRONT/BACK, FP_FAM_RESULT_A_TYPEC_01 FRONT/BACK, PF_FAM_STANDBY_A_TYPEC_02 FRONT/BACK); each uses the 15 fps fallback. All other 24 flipbooks serialize 24 fps.",
                "Flipbooks are front/back layered: each DA references a FRONT and BACK PaperFlipbook played on PaperFlipbook_Front/Back components.",
                "Resolved (b17): 10 flipbook-backed Fam animation DAs reference 20 unique FRONT/BACK flipbooks and all 20 resolve; the 9 PF_FAM_TRICK_TYPE-* flipbooks are referenced by DA_FamTrickCutIn (not by DA_FamAnim_* flipbook fields), and PF_FAM_CHEERS_A_TYPEA is not referenced by any dumped Fam DA. b11 correction: DA_FamAnim_Idle_C_06_Loop is media-backed (T_FAM_STANDBY_A_TYPEC_06, 19 frames, 0.791667 s, loop=Enabled); DA_FamAnim_Idle_C_02 is the flipbook DA (PF_FAM_STANDBY_A_TYPEC_02_FRONT/BACK, 6+6 frames, 0.4 s, loop=true, keep_loaded=true).",
            ],
        },
        "flipbooks": flipbooks,
        "by_name": {f["name"]: f for f in flipbooks},
        "trick_sequences": trick_sequences,
        "event010_flipbooks": event010_flipbooks,
    }


# ---------------------------------------------------------------------------
# 5. Mouth table (lip-sync overlay)
# ---------------------------------------------------------------------------


def _parse_mouth_part(part: dict) -> dict:
    extra = part.get("ExtraTextures") or {}
    extra_items = extra.get("items", []) if isinstance(extra, dict) else []
    tex = part.get("Texture")
    offs = part.get("FrameOffsetY") or {}
    variants = part.get("FrameVariants") or {}
    return {
        "texture": parse_ref(tex)["object_name"] if parse_ref(tex) else short_ref(tex),
        "extra_textures": [parse_ref(x)["object_name"] if parse_ref(x) else short_ref(x) for x in extra_items],
        "image_position": _size_pair(part.get("ImagePosition")),
        "image_size": _size_pair(part.get("ImageSize")),
        "texture_position": _size_pair(part.get("TexturePosition")),
        "texture_size": _size_pair(part.get("TextureSize")),
        "frame_offset_y": list(offs.get("items", []) if isinstance(offs, dict) else []),
        "frame_variants": list(variants.get("items", []) if isinstance(variants, dict) else []),
    }


def build_mouth(main_assets: list[dict], mouth_textures: list[dict]) -> dict:
    da_asset = None
    for asset in main_assets:
        if asset["file"].endswith("/Mouth/DA_FamMouthTable.uasset"):
            da_asset = asset
            break
    check("mouth.table_asset_present", da_asset is not None, True)
    top = next(e for e in da_asset["exports"] if e.get("is_top_level") and e.get("class") == "BCS_FamMouthDataAsset")
    props = props_of(top)
    raw_clips = props.get("Clips", {}).get("items", [])
    clips = []
    for c in raw_clips:
        small = _parse_mouth_part(c.get("SmallOpen") or {})
        large = _parse_mouth_part(c.get("LargeOpen") or {})
        clip = {
            "clip_name": c.get("ClipName"),
            "media_source_path": c.get("MediaSourcePath"),
            "media_source_name": asset_name_from_path(ref_path(c.get("MediaSourcePath")) or c.get("MediaSourcePath")),
            "source_image_size": _size_pair(c.get("SourceImageSize")),
            "frame_count": c.get("FrameCount"),
            "frame_rate": c.get("FrameRate"),
            "small_open": small,
            "large_open": large,
        }
        clips.append(clip)
    texture_names = {t["name"] for t in mouth_textures}
    used_textures = set()
    checks_local = []
    for clip in clips:
        fc = clip["frame_count"]
        for side_name in ("small_open", "large_open"):
            side = clip[side_name]
            names = [side["texture"]] + side["extra_textures"]
            used_textures.update(n for n in names if n)
            length_ok = len(side["frame_offset_y"]) == fc
            variants_ok = len(side["frame_variants"]) in (0, fc)
            resolves = all(n in texture_names for n in names)
            clip[side_name]["frame_offset_length_ok"] = length_ok
            clip[side_name]["frame_variants_length_ok"] = variants_ok
            clip[side_name]["textures_resolve"] = resolves
            clip[side_name]["frame_offset_y_summary"] = {
                "min": min(side["frame_offset_y"]) if side["frame_offset_y"] else None,
                "max": max(side["frame_offset_y"]) if side["frame_offset_y"] else None,
                "unique_values": sorted(set(side["frame_offset_y"])),
                "runs": _rle(side["frame_offset_y"]),
            }
            side["frame_offset_y_runs"] = side["frame_offset_y_summary"]["runs"]
            del side["frame_offset_y_summary"]
            if side["frame_variants"]:
                side["frame_variants_runs"] = _rle(side["frame_variants"])
            else:
                side["frame_variants_runs"] = []
            checks_local.append((f"mouth.{clip['clip_name']}.{side_name}.offsets_len", length_ok, True))
            checks_local.append((f"mouth.{clip['clip_name']}.{side_name}.variants_len", variants_ok, True))
            checks_local.append((f"mouth.{clip['clip_name']}.{side_name}.textures_resolve", resolves, True))
    for cid, actual, expected in checks_local:
        check(cid, actual, expected)
    check("mouth.clips", len(clips), 11)
    check("mouth.textures_used", len(used_textures), 24)
    check("mouth.textures_used_equal_folder", used_textures == texture_names, True)
    check("mouth.all_48f_24fps", all(cl["frame_rate"] == 24 for cl in clips), True)
    check("mouth.standby_48_frames", all(cl["frame_count"] == 48 for cl in clips if cl["clip_name"].startswith("STANDBY_")), True)
    extra_clips = [c["clip_name"] for c in clips if c["small_open"]["extra_textures"] or c["large_open"]["extra_textures"]]
    variant_clips = [c["clip_name"] for c in clips if c["small_open"]["frame_variants"] or c["large_open"]["frame_variants"]]
    check("mouth.extra_texture_clips", extra_clips, ["STANDBY_A_TYPEA_03"])
    check("mouth.variant_clips", variant_clips, ["STANDBY_A_TYPEA_03"])
    return {
        "summary": {
            "table_asset": "/Game/Bacchus/Art/Character/Fam/Mouth/DA_FamMouthTable",
            "clip_count": len(clips),
            "clip_names": [c["clip_name"] for c in clips],
            "frame_rates": dict(sorted(collections.Counter(str(c["frame_rate"]) for c in clips).items())),
            "frame_counts": dict(sorted(collections.Counter(str(c["frame_count"]) for c in clips).items())),
            "texture_count": len(used_textures),
            "clips_with_extra_textures": extra_clips,
            "clips_with_frame_variants": variant_clips,
            "notes": [
                "Each clip is a lip-sync overlay tied to a media source; SmallOpen (A1) and LargeOpen (A2) textures are positioned in source-image space and shifted per frame by FrameOffsetY.",
                "Clip STANDBY_A_TYPEA_03 is the only clip with per-frame Texture Variants (0/1/2 selecting base/V1/V2) and 2 extra textures per side.",
                "FrameOffsetY moves in 8-frame groups (e.g. 848/845/842/845/848/851 for clip 01 SmallOpen), reflecting a 6-cycle vertical bob sampled over the 48-frame 2 s loop.",
            ],
        },
        "clips": clips,
    }


def _rle(values: list) -> list[dict]:
    out = []
    for v in values:
        if out and out[-1]["value"] == v:
            out[-1]["frames"] += 1
        else:
            out.append({"value": v, "frames": 1})
    return out

# ---------------------------------------------------------------------------
# 6. Movies (FileMediaSource + extracted_manifest join)
# ---------------------------------------------------------------------------


def build_movies(main_assets: list[dict], manifest: dict) -> dict:
    sources = []
    for asset in sorted(main_assets, key=lambda a: a["file"]):
        for e in asset.get("exports", []):
            if e.get("is_top_level") and e.get("class") == "FileMediaSource":
                props = props_of(e)
                sources.append({
                    "name": e["name"],
                    "package_path": file_to_package(asset["file"]),
                    "source_file": asset["file"],
                    "file_path": props.get("FilePath"),
                    "precache_file": props.get("PrecacheFile") if "PrecacheFile" in props else None,
                })
    check("movies.media_sources", len(sources), 54)
    fam_videos = [v for v in manifest.get("videos", []) if v.get("category") == "Fam"]
    check("movies.manifest_fam_entries", len(fam_videos), 54)
    by_filename = {}
    for v in fam_videos:
        if v["filename"] in by_filename:
            raise ValueError(f"duplicate Fam manifest filename: {v['filename']}")
        by_filename[v["filename"]] = v

    movies = []
    mismatches = []
    for src in sources:
        fp = src.get("file_path") or ""
        mp4_name = fp.rsplit("/", 1)[-1]
        mp4_stem = mp4_name[:-4] if mp4_name.endswith(".mp4") else mp4_name
        entry = by_filename.get(mp4_name)
        if entry is None:
            movies.append({
                "media_source": src["name"],
                "package_path": src["package_path"],
                "file_path": fp,
                "mp4_filename": mp4_name,
                "manifest_match": False,
            })
            mismatches.append({
                "media_source": src["name"],
                "file_path": fp,
                "issue": "no extracted_manifest entry with matching mp4 filename",
            })
            continue
        probe = entry.get("probe") or {}
        pv = (probe.get("video") or [{}])[0]
        pa = probe.get("audio") or []
        mp4 = entry.get("mp4") or {}
        pak_path = entry.get("pak_path") or ""
        expected_file_path = None
        if "Content/" in pak_path:
            expected_file_path = "./" + pak_path.split("Content/", 1)[1]
        virtual_matches = expected_file_path == fp
        stem_matches = mp4_stem == src["name"]
        tracks = []
        for t in mp4.get("tracks", []):
            tr = {
                "handler": t.get("handler"),
                "track_id": t.get("track_id"),
                "codec_name": t.get("codec_name"),
                "codec_fourcc": t.get("codec_fourcc"),
                "width": t.get("width"),
                "height": t.get("height"),
                "profile": t.get("profile"),
                "level": t.get("level"),
                "avg_frame_rate": t.get("avg_frame_rate"),
                "sample_rate": t.get("sample_rate"),
                "channels": t.get("channels"),
                "timescale": t.get("timescale"),
                "duration_seconds": t.get("duration_seconds"),
                "sample_count": t.get("sample_count"),
                "sync_sample_count": t.get("sync_sample_count"),
            }
            if t.get("spatial_width"):  # non-standard extra field if present
                tr["width"] = t.get("spatial_width")
            tracks.append(tr)
        level_val = pv.get("level")
        if pv.get("profile") and isinstance(level_val, (int, float)):
            level_str = f"{level_val // 10}.{int(level_val) % 10}"
        else:
            level_str = None
        video_info = {
            "codec": pv.get("codec"),
            "profile": pv.get("profile"),
            "level_idc": level_val,
            "profile_level": f"{pv.get('profile')}@L{level_str}" if pv.get("profile") and level_str else None,
            "codec_tag": pv.get("codec_tag"),
            "width": pv.get("width"),
            "height": pv.get("height"),
            "pix_fmt": pv.get("pix_fmt"),
            "field_order": pv.get("field_order"),
            "avg_frame_rate": pv.get("avg_frame_rate"),
            "r_frame_rate": pv.get("r_frame_rate"),
            "duration_seconds": pv.get("duration"),
            "nb_frames": pv.get("nb_frames"),
            "bit_rate": pv.get("bit_rate"),
        }
        audio_list = [
            {
                "codec": a.get("codec"),
                "profile": a.get("profile"),
                "codec_tag": a.get("codec_tag"),
                "sample_rate": a.get("sample_rate"),
                "channels": a.get("channels"),
                "channel_layout": a.get("channel_layout"),
                "duration_seconds": a.get("duration"),
                "bit_rate": a.get("bit_rate"),
            }
            for a in pa
        ]
        rec = {
            "manifest_index": entry.get("index"),
            "manifest_match": True,
            "filename": entry["filename"],
            "mp4_stem": mp4_stem,
            "media_source": src["name"],
            "media_source_package": src["package_path"],
            "precache_file": src["precache_file"],
            "file_path": fp,
            "expected_file_path_from_pak": expected_file_path,
            "virtual_path_matches_pak": virtual_matches,
            "filename_stem_matches_source_name": stem_matches,
            "bytes": entry.get("bytes"),
            "sha256": entry.get("sha256"),
            "duration_seconds": probe.get("duration"),
            "movie_duration_seconds": mp4.get("movie_duration_seconds"),
            "bit_rate": probe.get("bit_rate"),
            "format_name": probe.get("format_name"),
            "video": video_info,
            "audio": audio_list,
            "mp4": {
                "faststart": mp4.get("faststart"),
                "top_level_boxes": mp4.get("top_level_boxes"),
                "brand": mp4.get("brand"),
                "tracks": tracks,
            },
            "cross_check": {
                "ok": (entry.get("cross_check") or {}).get("ok"),
                "issues": (entry.get("cross_check") or {}).get("issues", []),
            },
            "decode_check": {
                "ok": (entry.get("decode_check") or {}).get("ok"),
                "returncode": (entry.get("decode_check") or {}).get("returncode"),
                "errors": (entry.get("decode_check") or {}).get("errors", []),
            },
            "ps4": entry.get("ps4"),
            "ucas_reference": entry.get("ucas_reference"),
            "referenced_by_das": [],
            "script_references": [],
        }
        if not virtual_matches:
            mismatches.append({
                "media_source": src["name"],
                "file_path": fp,
                "expected_file_path_from_pak": expected_file_path,
                "issue": "FileMediaSource.FilePath does not equal pak-relative mp4 path",
            })
        if not stem_matches:
            mismatches.append({
                "media_source": src["name"],
                "mp4_filename": mp4_name,
                "issue": "FileMediaSource asset name differs from mp4 basename",
            })
        movies.append(rec)
    movies.sort(key=lambda m: (m.get("manifest_index") is None, m.get("manifest_index", 0), m.get("media_source", "")))
    matched = [m for m in movies if m.get("manifest_match")]
    check("movies.all_sources_matched", len(matched), 54)
    total_bytes = sum(m["bytes"] for m in matched)
    total_frames = sum(m["video"]["nb_frames"] or 0 for m in matched)
    total_duration = round(sum(m["duration_seconds"] or 0 for m in matched), 3)
    check("movies.total_bytes", total_bytes, 70432027)
    check("movies.total_frames", total_frames, 2186)
    check("movies.total_duration_3dp", total_duration, 91.083)
    profile_levels = collections.Counter(m["video"]["profile_level"] for m in matched)
    resolutions = collections.Counter(f"{m['video']['width']}x{m['video']['height']}" for m in matched)
    ps4_actions = collections.Counter(str((m["ps4"] or {}).get("action")) for m in matched)
    audio_desc = collections.Counter(
        ("none" if not m["audio"] else
         f"{m['audio'][0]['codec']} {m['audio'][0]['profile']} {m['audio'][0]['sample_rate']}Hz {m['audio'][0]['channels']}ch")
        for m in matched
    )
    check("movies.profile_levels", dict(sorted(profile_levels.items())), {"Main@L4.2": 1, "Main@L5.0": 53})
    check("movies.resolutions", dict(sorted(resolutions.items())), {"1920x1080": 1, "2560x1440": 53})
    check("movies.ps4_actions", dict(sorted(ps4_actions.items())), {"remux_faststart": 1, "transcode_1080p_h264_l42": 53})
    check("movies.all_cross_check_ok", all(m["cross_check"]["ok"] for m in matched), True)
    check("movies.all_decode_check_ok", all(m["decode_check"]["ok"] for m in matched), True)
    check("movies.mismatch_count", len(mismatches), 1, detail="documented T_FAM_STANDBY_A_TYPEB_01 -> T_FAM_STANDBY_A_TYPEB.mp4 naming mismatch")
    check("movies.faststart_false", sorted(m["media_source"] for m in matched if m["mp4"]["faststart"] is False), ["T_FAM_RULE_CUTIN"])

    return {
        "summary": {
            "count": len(matched),
            "total_bytes": total_bytes,
            "total_duration_seconds": total_duration,
            "total_frames": total_frames,
            "profile_levels": dict(sorted(profile_levels.items())),
            "resolutions": dict(sorted(resolutions.items())),
            "frame_rates": dict(sorted(collections.Counter(m["video"]["avg_frame_rate"] for m in matched).items())),
            "pixel_formats": dict(sorted(collections.Counter(m["video"]["pix_fmt"] for m in matched).items())),
            "audio_tracks": dict(sorted(audio_desc.items())),
            "ps4_actions": dict(sorted(ps4_actions.items())),
            "decode_checks_ok": sum(1 for m in matched if m["decode_check"]["ok"]),
            "cross_checks_ok": sum(1 for m in matched if m["cross_check"]["ok"]),
            "shortest": min(matched, key=lambda m: (m["duration_seconds"], m["media_source"]))["media_source"],
            "longest": max(matched, key=lambda m: (m["duration_seconds"], m["media_source"]))["media_source"],
            "mismatches": mismatches,
            "notes": [
                "53 of 54 Fam mp4 files are 2560x1440 H.264 Main@L5.0 yuv420p 24 fps with AAC LC 48 kHz stereo; T_FAM_RULE_CUTIN.mp4 is 1920x1080 H.264 Main@L4.2 with no audio and is not faststart.",
                "All 54 Fam FileMediaSource assets join 1:1 by mp4 basename to extracted_manifest.json entries; the only naming mismatch is media source T_FAM_STANDBY_A_TYPEB_01 whose FilePath/mp4 is T_FAM_STANDBY_A_TYPEB.mp4. Resolved (b17): FilePath is authoritative (virtual_path_matches_pak=true, expected_file_path_from_pak matches, UCAS media_source_ref matches, bytes/sha256 match the pak entry) so T_FAM_STANDBY_A_TYPEB_01 resolves to T_FAM_STANDBY_A_TYPEB.mp4 and is referenced by DA_FamAnim_Idle_B_00.",
                "T_FAM_RULE_CUTIN is the only media source not referenced by a Fam animation DA; it is referenced by CS_Battle_FamRule_CutIn export 2 (PlayFullscreenMovie, chroma_key=true, wait=false) as the trick cut-in movie.",
                "PS4 plan from manifest: 53 files transcode_1080p_h264_l42 (from 1440p Main@L5.0), T_FAM_RULE_CUTIN remux_faststart.",
            ],
        },
        "media_sources": sources,
        "movies": movies,
        "mismatches": mismatches,
    }


def attach_movies_and_das(movies: dict, das: dict) -> None:
    """Join DA media references and movie->DA back-references in place."""
    movie_by_source = {m["media_source"]: m for m in movies["movies"]}
    for da in das["animations"]:
        med = da.get("media")
        if not med:
            da["duration_seconds"] = da["flipbook"]["front_duration_seconds"]
            continue
        m = movie_by_source.get(med["source_name"])
        if m is None or not m.get("manifest_match"):
            da["duration_seconds"] = None
            continue
        med["mp4_filename"] = m["filename"]
        med["manifest_index"] = m["manifest_index"]
        med["duration_seconds"] = m["duration_seconds"]
        med["video"] = {
            "width": m["video"]["width"],
            "height": m["video"]["height"],
            "profile_level": m["video"]["profile_level"],
            "avg_frame_rate": m["video"]["avg_frame_rate"],
            "nb_frames": m["video"]["nb_frames"],
            "pix_fmt": m["video"]["pix_fmt"],
        }
        m["referenced_by_das"].append(da["name"])
        da["duration_seconds"] = m["duration_seconds"]
    for m in movies["movies"]:
        m["referenced_by_das"] = sorted(set(m["referenced_by_das"]))
        m["da_reference_count"] = len(m["referenced_by_das"])
    unused = sorted(m["media_source"] for m in movies["movies"] if m.get("manifest_match") and m["da_reference_count"] == 0)
    movies["summary"]["referenced_media_source_count"] = sum(1 for m in movies["movies"] if m["da_reference_count"] > 0)
    movies["summary"]["unreferenced_media_sources"] = unused
    check("movies.referenced_media_sources", movies["summary"]["referenced_media_source_count"], 53)
    check("movies.unreferenced_media_sources", unused, ["T_FAM_RULE_CUTIN"])
    check("movies.all_movies_manifest_match", all(m.get("manifest_match") for m in movies["movies"]), True)


# ---------------------------------------------------------------------------
# 7. Animation data assets (DA_FamAnim_*)
# ---------------------------------------------------------------------------

_ANIM_PHASES = {"Cheer", "Drink", "Idle", "Puke", "Result", "Suggest", "Win", "Bow", "Shuffle", "STANDBY", "Event_010"}
_VARIANTS = {"Strong", "Weak", "Final", "Key", "Yes"}
_SUFFIXES = {"Loop", "NoVoice", "1frame", "CLOSE", "MABATAKI"}


def infer_character_type(fd: dict, source_name: str | None) -> tuple[str | None, str | None]:
    candidates = []
    if isinstance(fd, dict):
        if fd.get("FlipbookFront"):
            candidates.append(ref_path(fd.get("FlipbookFront")) or "")
        if fd.get("FlipbookBack"):
            candidates.append(ref_path(fd.get("FlipbookBack")) or "")
    if source_name:
        candidates.append(source_name)
    for s in candidates:
        m = re.search(r"TYPE([ABC])", s or "")
        if m:
            return m.group(1), s
    for s in candidates:
        m = re.search(r"(?:PF_FAM_|FP_FAM_|T_FAM_)[A-Z0-9]+_([ABC])(?:_|$)", s or "")
        if m:
            return m.group(1), s
    return None, None


def parse_anim_name(name: str, fd: dict, media_source_name: str | None) -> dict:
    if not name.startswith("DA_FamAnim_"):
        raise ValueError(f"unexpected DA name: {name}")
    rest = name[len("DA_FamAnim_"):]
    suffix = None
    # Suffixes may sit at the end of the full name (Loop/NoVoice/1frame) or
    # inside a STANDBY name (CLOSE/MABATAKI).
    body = rest
    for suf in ("_Loop", "_NoVoice", "_1frame"):
        if body.endswith(suf):
            suffix = suf[1:]
            body = body[: -len(suf)]
            break
    phase = None
    variant = None
    ctype = None
    seq = None
    if body.startswith("STANDBY_"):
        phase = "STANDBY"
        tail = body[len("STANDBY_"):]
        m = re.match(r"^([ABC])_TYPE([ABC])(?:_(\d+))?(?:_(CLOSE|MABATAKI))?$", tail)
        if not m:
            raise ValueError(f"cannot parse STANDBY DA name {name!r} (tail {tail!r})")
        ctype = m.group(2)
        if m.group(3) is not None:
            seq = int(m.group(3))
        if m.group(4):
            suffix = m.group(4)
    else:
        parts = body.split("_")
        if parts[0] == "Event" and len(parts) >= 2 and parts[1] == "010":
            phase = "Event_010"
            parts = parts[2:]
        else:
            phase = parts[0]
            parts = parts[1:]
        for tok in parts:
            if tok in _VARIANTS:
                variant = tok
            elif tok in ("A", "B", "C"):
                ctype = tok
            elif tok.isdigit():
                seq = int(tok)
            elif tok in _SUFFIXES:
                suffix = tok
            else:
                raise ValueError(f"unknown token {tok!r} in DA name {name!r}")
    if phase not in _ANIM_PHASES:
        raise ValueError(f"unknown phase {phase!r} in DA name {name!r}")
    type_inferred = False
    inferred_source = None
    if ctype is None:
        ctype, inferred_source = infer_character_type(fd, media_source_name)
        type_inferred = ctype is not None
    return {
        "phase": phase,
        "phase_key": phase.lower(),
        "variant": variant,
        "character_type": ctype,
        "character_type_inferred": type_inferred,
        "character_type_inference_source": inferred_source,
        "sequence_index": seq,
        "suffix": suffix,
        "slug": rest.lower(),
    }


def build_das(main_assets: list[dict], flipbooks: dict, events_dump: dict) -> dict:
    media_sources = {}
    for asset in main_assets:
        for e in asset.get("exports", []):
            if e.get("is_top_level") and e.get("class") == "FileMediaSource":
                media_sources[e["name"]] = {
                    "name": e["name"],
                    "package_path": file_to_package(asset["file"]),
                    "file_path": props_of(e).get("FilePath"),
                }
    fb_by_name = flipbooks["by_name"]
    script_names = set()
    for asset in events_dump["assets"]:
        for e in asset.get("exports", []):
            if e.get("is_top_level") and e.get("class") == "CBS_ScriptAsset":
                script_names.add(e["name"])

    animations = []
    unresolved_media = []
    unresolved_flipbooks = []
    unresolved_objects = []
    for asset in sorted(main_assets, key=lambda a: a["file"]):
        top = None
        for e in asset.get("exports", []):
            if e.get("is_top_level") and e.get("class") == "BCS_FamAnimationDataAsset":
                top = e
                break
        if top is None:
            continue
        props = props_of(top)
        fd = props.get("FamAnimationData") or {}
        name = top["name"]
        is_media = "MediaSource" in fd
        backend = "media" if is_media else "flipbook"
        media = None
        player_options = None
        reopen = None
        fb = None
        if is_media:
            ms_ref = parse_ref(fd.get("MediaSource"))
            source_name = ms_ref["object_name"] if ms_ref else None
            source = media_sources.get(source_name)
            mpo = fd.get("MediaPlayerOptions") or {}
            loop_raw = mpo.get("Loop")
            loop_enum = strip_enum(loop_raw)
            loop_effective = {"Enabled": True, "Disabled": False}.get(loop_enum)
            media = {
                "source_name": source_name,
                "source_package_path": source["package_path"] if source else (ms_ref["package_path"] if ms_ref else None),
                "file_path": source["file_path"] if source else None,
                "source_resolves": source is not None,
            }
            if source is None:
                unresolved_media.append({"da": name, "missing": source_name})
            player_options = {
                "tracks": mpo.get("Tracks"),
                "tracks_by_language": mpo.get("TracksByLanguage"),
                "track_selection": strip_enum(mpo.get("TrackSelection")),
                "seek_time": mpo.get("SeekTime"),
                "seek_time_type": strip_enum(mpo.get("SeekTimeType")),
                "play_on_open": strip_enum(mpo.get("PlayOnOpen")),
                "loop": loop_enum,
                "loop_effective": loop_effective if loop_effective is not None else "UseMediaPlayerSetting",
            }
            reopen = fd.get("bReopenOnReplay")
        else:
            front_path = ref_path(fd.get("FlipbookFront"))
            back_path = ref_path(fd.get("FlipbookBack"))
            front_name = asset_name_from_path(front_path)
            back_name = asset_name_from_path(back_path)
            front = fb_by_name.get(front_name)
            back = fb_by_name.get(back_name)
            if front is None or back is None:
                unresolved_flipbooks.append({"da": name, "front": front_name, "back": back_name})
            fb = {
                "front": front_name,
                "front_path": front_path,
                "back": back_name,
                "back_path": back_path,
                "front_resolves": front is not None,
                "back_resolves": back is not None,
                "loop": fd.get("bLooping"),
                "keep_loaded": fd.get("bKeepLoaded"),
                "front_frames": front["num_frames"] if front else None,
                "back_frames": back["num_frames"] if back else None,
                "front_duration_seconds": front["duration_seconds"] if front else None,
                "back_duration_seconds": back["duration_seconds"] if back else None,
            }
        # AnimationObjects subobjects live in the same package.
        anim_objects = []
        raw_objs = (props.get("AnimationObjects") or {})
        for ref in raw_objs.get("items", []) if isinstance(raw_objs, dict) else []:
            pr = parse_ref(ref)
            found = None
            if pr and pr["subobject_name"]:
                for ex in asset["exports"]:
                    if ex.get("name") == pr["subobject_name"]:
                        found = ex
                        break
            if found is None:
                unresolved_objects.append({"da": name, "ref": ref})
                anim_objects.append({
                    "reference": ref,
                    "export_name": pr["subobject_name"] if pr else None,
                    "class": pr["class"] if pr else None,
                    "resolves": False,
                    "properties": {},
                })
                continue
            anim_objects.append({
                "export_name": found["name"],
                "export_index": found.get("export_index"),
                "class": found.get("class"),
                "class_hierarchy": found.get("class_hierarchy"),
                "resolves": True,
                "properties": compact_props(found),
            })
        script_ref = parse_ref(props.get("Script")) if props.get("Script") else None
        script = None
        if script_ref:
            script = {
                "name": script_ref["object_name"],
                "package_path": script_ref["package_path"],
                "resolves_in_event_scripts": script_ref["object_name"] in script_names,
            }
        parsed = parse_anim_name(name, fd, media["source_name"] if media else None)
        rec = {
            "name": name,
            "package_path": file_to_package(asset["file"]),
            "source_file": asset["file"],
            **parsed,
            "backend": backend,
            "media": media,
            "media_player_options": player_options,
            "reopen_on_replay": reopen,
            "flipbook": fb,
            "script": script,
            "animation_objects": anim_objects,
        }
        animations.append(rec)

    animations.sort(key=lambda a: a["name"])
    check("das.total", len(animations), 72)
    check("das.backends", dict(sorted(collections.Counter(a["backend"] for a in animations).items())),
          {"flipbook": 10, "media": 62})
    check("das.media_sources_resolve", len(unresolved_media), 0)
    check("das.flipbooks_resolve", len(unresolved_flipbooks), 0)
    check("das.animation_objects_resolve", len(unresolved_objects), 0)
    check("das.all_character_types", all(a["character_type"] in ("A", "B", "C") for a in animations), True)
    check("das.scripts_resolve", all(a["script"] is None or a["script"]["resolves_in_event_scripts"] for a in animations), True)
    media_das = [a for a in animations if a["backend"] == "media"]
    fb_das = [a for a in animations if a["backend"] == "flipbook"]
    source_ref_counts = collections.Counter(a["media"]["source_name"] for a in media_das)
    duplicates = {k: v for k, v in sorted(source_ref_counts.items()) if v > 1}
    check("das.unique_media_sources_referenced", len(source_ref_counts), 53)
    check("das.duplicate_media_source_groups", len(duplicates), 9)
    loop_counts = collections.Counter(a["media_player_options"]["loop"] for a in media_das)
    check("das.media_loop_counts", dict(sorted(loop_counts.items())),
          {"Disabled": 3, "Enabled": 36, "UseMediaPlayerSetting": 23})
    check("das.media_play_on_open_counts",
          dict(sorted(collections.Counter(a["media_player_options"]["play_on_open"] for a in media_das).items())),
          {"UseMediaPlayerSetting": 62})
    reopen_counts = collections.Counter(bool(a["reopen_on_replay"]) for a in media_das)
    check("das.media_reopen_counts", {"false": reopen_counts.get(False, 0), "true": reopen_counts.get(True, 0)},
          {"false": 55, "true": 7})
    check("das.flipbook_loop_true", sorted(a["name"] for a in fb_das if a["flipbook"]["loop"]), 
          ["DA_FamAnim_Idle_C_02", "DA_FamAnim_Result_A_01", "DA_FamAnim_Result_B_01", "DA_FamAnim_Result_C_01"])
    check("das.flipbook_durations_equal_front_back",
          all(a["flipbook"]["front_duration_seconds"] == a["flipbook"]["back_duration_seconds"] for a in fb_das), True)

    # Naming taxonomy and phase summary.
    phase_groups = collections.OrderedDict()
    for a in sorted(animations, key=lambda x: (x["phase_key"], x["variant"] or "", x["character_type"], x["sequence_index"] if x["sequence_index"] is not None else -1, x["suffix"] or "")):
        key = a["phase_key"]
        g = phase_groups.setdefault(key, {
            "phase": a["phase"],
            "count": 0,
            "backends": collections.Counter(),
            "variants": collections.Counter(),
            "character_types": collections.Counter(),
            "suffixes": collections.Counter(),
            "sequence_indices": [],
            "animations": [],
        })
        g["count"] += 1
        g["backends"][a["backend"]] += 1
        g["variants"][a["variant"] or "(none)"] += 1
        g["character_types"][a["character_type"]] += 1
        g["suffixes"][a["suffix"] or "(none)"] += 1
        if a["sequence_index"] is not None:
            g["sequence_indices"].append(a["sequence_index"])
        g["animations"].append(a["name"])
    for g in phase_groups.values():
        g["backends"] = dict(sorted(g["backends"].items()))
        g["variants"] = dict(sorted(g["variants"].items()))
        g["character_types"] = dict(sorted(g["character_types"].items()))
        g["suffixes"] = dict(sorted(g["suffixes"].items()))
        g["sequence_indices"] = sorted(set(g["sequence_indices"]))

    naming_patterns = [
        {
            "pattern": r"^DA_FamAnim_<Phase>[_<Variant>][_<Type>][_<NN>][_<Suffix>]$",
            "description": "Animation data asset. Phase in {Cheer, Drink, Idle, Puke, Result, Suggest, Win, Bow, Shuffle, STANDBY, Event_010}; Variant in {Strong, Weak, Final, Key, Yes}; Type in {A, B, C}; NN two-digit sequence; Suffix in {Loop, NoVoice, 1frame, CLOSE, MABATAKI}.",
            "examples": ["DA_FamAnim_Drink_Strong_A_00", "DA_FamAnim_Result_Final_C_00", "DA_FamAnim_Idle_C_06_Loop", "DA_FamAnim_Cheer_A_00_1frame", "DA_FamAnim_Drink_A_Key"],
        },
        {
            "pattern": r"^DA_FamAnim_STANDBY_A_TYPE<Type>_<NN>[_<Suffix>]$",
            "description": "Standby loop family. Contains literal 'STANDBY_A_TYPEA/B/C'; sequence 01..15 plus CLOSE/MABATAKI specials. All 17 are media-backed.",
            "examples": ["DA_FamAnim_STANDBY_A_TYPEA_01", "DA_FamAnim_STANDBY_A_TYPEA_CLOSE", "DA_FamAnim_STANDBY_A_TYPEA_MABATAKI"],
        },
        {
            "pattern": r"^(PF|FP)_FAM_[A-Z0-9]+_A(?:_TYPE<Type>)?(?:_<NN>)?(?:_?(FRONT|BACK))?",
            "description": "PaperFlipbook frames: PF_FAM_<Family>_A_TYPE<Type>[_<NN>]_{FRONT,BACK} for character loops; FP_FAM_RESULT_A_TYPE<Type>_01_{FRONT,BACK} for result; PF_FAM_TRICK_TYPE-<A>[-<B>] for trick cut-ins; EVENT_010 variants append _Event_010_<NN>.",
            "examples": ["PF_FAM_PUKE_A_01_FRONT", "FP_FAM_RESULT_A_TYPEA_01_BACK", "PF_FAM_TRICK_TYPE-BOTTLE-BOTTLE", "PF_FAM_PUKE_A_02_FRONT_Event_010_02"],
        },
        {
            "pattern": r"^T_FAM_[A-Za-z0-9-]+_\d{4}(?:_Sprite|_2K)?$",
            "description": "Per-frame imported source texture (usually 3840x2160 or 2560x1440 source, cooked to platform size) and optional PaperSprite companion.",
            "examples": ["T_FAM_CHEERS_A_TYPEA_0001", "T_FAM_CHEERS_A_TYPEA_0001_Sprite", "T_FAM_PUKE_A_02_BACK_0009_2K"],
        },
        {
            "pattern": r"^T_FAM_TRICK_TYPE-<Key>_\d{4}(?:_Sprite)?$",
            "description": "Trick cut-in frame textures/sprites, shared across single and double trick flipbooks.",
            "examples": ["T_FAM_TRICK_TYPE-BOTTLE_0001", "T_FAM_TRICK_TYPE-BOTTLE_0001_Sprite"],
        },
        {
            "pattern": r"^T_FamMouth_STANDBY_A_TYPEA_(?P<nn>\d{2}|Still)_(?P<size>A1|A2)(?:_V(?P<v>[12]))?$",
            "description": "Mouth overlay texture: A1=SmallOpen, A2=LargeOpen, optional _V1/_V2 variant textures used only by STANDBY_A_TYPEA_03.",
            "examples": ["T_FamMouth_STANDBY_A_TYPEA_01_A1", "T_FamMouth_STANDBY_A_TYPEA_03_A2_V2"],
        },
        {
            "pattern": r"^DA_FamAnim_(?P<phase>Event_010)_\d{2}$",
            "description": "EVENT_010 story flipbook animations living under EventScript/Event/EVENT_010, not the character Anim folder.",
            "examples": ["DA_FamAnim_Event_010_00", "DA_FamAnim_Event_010_01", "DA_FamAnim_Event_010_02"],
        },
    ]

    media_duplicate_groups = []
    for src, count in duplicates.items():
        refs = [a["name"] for a in media_das if a["media"]["source_name"] == src]
        media_duplicate_groups.append({"source_name": src, "da_count": count, "das": refs})

    summary = {
        "count": len(animations),
        "backends": dict(sorted(collections.Counter(a["backend"] for a in animations).items())),
        "media_unique_sources": len(source_ref_counts),
        "media_duplicate_source_groups": media_duplicate_groups,
        "media_player_defaults": {
            "loop": dict(sorted(loop_counts.items())),
            "play_on_open": dict(sorted(collections.Counter(a["media_player_options"]["play_on_open"] for a in media_das).items())),
            "track_selection": dict(sorted(collections.Counter(a["media_player_options"]["track_selection"] for a in media_das).items())),
            "reopen_on_replay": reopen_counts.get(True, 0),
        },
        "flipbook_defaults": {
            "count": len(fb_das),
            "looping": dict(sorted(collections.Counter(str(a["flipbook"]["loop"]) for a in fb_das).items())),
            "keep_loaded": dict(sorted(collections.Counter(str(a["flipbook"]["keep_loaded"]) for a in fb_das).items())),
        },
        "character_types": dict(sorted(collections.Counter(a["character_type"] for a in animations).items())),
        "inferred_character_types": [
            {"da": a["name"], "character_type": a["character_type"], "source": a["character_type_inference_source"]}
            for a in animations if a["character_type_inferred"]
        ],
        "phases": phase_groups,
        "naming_patterns": naming_patterns,
        "type_semantics": {
            "status": "hypothesis_from_structure",
            "statement": "Types A/B/C are parallel expression/outcome variants. The chooser tables pick A, B or C per phase by alcohol/level/boolean/phase; Result.Strong/Weak also select A/B/C outcome rows and Final rows are always C. The data explicitly encodes these variant choices but does not name the facial emotions; labels are not claimed as confirmed.",
        },
    }
    return {
        "summary": summary,
        "animations": animations,
        "by_name": {a["name"]: a for a in animations},
    }

# ---------------------------------------------------------------------------
# 8. Chooser tables (runtime phase/type selection)
# ---------------------------------------------------------------------------


def _decode_chooser_result(item: dict) -> dict:
    if "Asset" in item:
        pr = parse_ref(item["Asset"])
        if pr:
            return {
                "kind": "asset",
                "class": pr["class"],
                "name": pr["object_name"],
                "package_path": pr["package_path"],
                "raw": item["Asset"],
            }
        p = ref_path(item["Asset"]) or item["Asset"]
        return {"kind": "asset", "class": None, "name": asset_name_from_path(p), "package_path": p, "raw": item["Asset"]}
    if "Chooser" in item:
        pr = parse_ref(item["Chooser"])
        return {
            "kind": "chooser",
            "class": pr["class"] if pr else "ChooserTable",
            "name": pr["subobject_path"] if pr and pr["subobject_path"] else asset_name_from_path(item["Chooser"]),
            "package_path": pr["package_path"] if pr else None,
            "raw": item["Chooser"],
        }
    return {"kind": "unknown", "name": None, "raw": item}


def _decode_chooser_column(col: dict, col_index: int, row_count: int) -> dict:
    inv = col.get("InputValue") or {}
    binding = inv.get("Binding") or {}
    chain_obj = binding.get("PropertyBindingChain") or {}
    chain = list(chain_obj.get("items", [])) if isinstance(chain_obj, dict) else []
    binfo = {
        "property_chain": chain,
        "context_index": binding.get("ContextIndex"),
        "is_bound_to_root": binding.get("IsBoundToRoot"),
    }
    prop = chain[0] if chain else None
    if "TagMatchType" in col:
        raw_cells = list((col.get("RowValues") or {}).get("items", []))
        cells = [{"tags": [x.strip() for x in v.split(",")] if isinstance(v, str) else []} for v in raw_cells]
        rec = {
            "name": "tags",
            "kind": "tag",
            "binding": binfo,
            "settings": {
                "tag_match_type": strip_enum(col.get("TagMatchType")),
                "tag_match_direction": strip_enum(col.get("TagMatchDirection")),
                "match_exact": col.get("bMatchExact"),
                "invert_matching_logic": col.get("bInvertMatchingLogic"),
            },
            "cells": cells,
        }
    elif "FallbackValue" in col:
        raw_cells = list((col.get("RowValues") or {}).get("items", []))
        rec = {
            "name": prop or "CurrentPhase",
            "kind": "phase",
            "binding": binfo,
            "settings": {"fallback_value": col.get("FallbackValue")},
            "cells": [{"value": v} for v in raw_cells],
        }
    elif "bWrapInput" in col or ("MinValue" in col and "MaxValue" in col):
        raw_cells = list((col.get("RowValues") or {}).get("items", []))
        rec = {
            "name": prop or f"col_{col_index}",
            "kind": "numeric",
            "binding": binfo,
            "settings": {
                "wrap_input": col.get("bWrapInput"),
                "min_value": col.get("MinValue"),
                "max_value": col.get("MaxValue"),
            },
            "cells": [
                {"min": x.get("Min"), "max": x.get("Max"), "no_min": x.get("bNoMin"), "no_max": x.get("bNoMax")}
                for x in raw_cells
            ],
        }
    elif "RowValuesWithAny" in col:
        raw_cells = list((col.get("RowValuesWithAny") or {}).get("items", []))
        rec = {
            "name": prop or f"col_{col_index}",
            "kind": "bool",
            "binding": binfo,
            "settings": {},
            "cells": [{"match": strip_enum(v), "raw": v} for v in raw_cells],
        }
    else:
        rec = {
            "name": prop or f"col_{col_index}",
            "kind": "unknown",
            "binding": binfo,
            "settings": {},
            "raw_column_keys": sorted(col.keys()),
            "cells": [],
        }
    rec["row_count"] = len(rec["cells"])
    rec["row_count_matches_results"] = (len(rec["cells"]) == row_count)
    return rec


def _decode_chooser_export(exp: dict, is_root: bool) -> dict:
    props = props_of(exp)
    results_raw = (props.get("CookedResults") or {}).get("items", [])
    results = [_decode_chooser_result(x) for x in results_raw]
    columns = []
    used_names = set()
    for ci, col in enumerate((props.get("ColumnsStructs") or {}).get("items", [])):
        c = _decode_chooser_column(col, ci, len(results))
        name = c["name"]
        if name in used_names:
            name = f"{name}#{ci}"
            c["name"] = name
        used_names.add(name)
        columns.append(c)
    rows = []
    for i, res in enumerate(results):
        cells = {}
        for c in columns:
            if i < len(c["cells"]):
                cells[c["name"]] = c["cells"][i]
            else:
                cells[c["name"]] = None
        rows.append({
            "row_index": i,
            "result": ("chooser:" + res["name"]) if res["kind"] == "chooser" else res["name"],
            "result_kind": res["kind"],
            "result_path": res["package_path"],
            "cells": cells,
        })
    rec = {
        "name": exp["name"],
        "export_index": exp.get("export_index"),
        "is_root": is_root,
        "result_count": len(results),
        "results": results,
        "columns": columns,
        "rows": rows,
    }
    if is_root:
        fb = props.get("FallbackResult") or {}
        fb_path = ref_path(fb.get("Asset")) or ref_path(fb)
        rec["fallback_result"] = {
            "name": asset_name_from_path(fb_path),
            "package_path": fb_path.rsplit(".", 1)[0] if fb_path else None,
            "raw": fb,
        }
        rec["output_object_type"] = short_ref(props.get("OutputObjectType"))
        rec["context_data"] = []
        for cd in (props.get("ContextData") or {}).get("items", []):
            ent = {k: short_ref(v) for k, v in cd.items()}
            # Normalize Class'/Script/...' and Struct'...' to canonical short names.
            rec["context_data"].append(ent)
    else:
        rec["root_chooser"] = short_ref(props.get("RootChooser"))
    return rec


def build_choosers(main_assets: list[dict], das: dict) -> dict:
    tables = {}
    for asset in sorted(main_assets, key=lambda a: a["file"]):
        tops = [e for e in asset.get("exports", []) if e.get("is_top_level") and e.get("class") == "ChooserTable"]
        if not tops:
            continue
        root = tops[0]
        all_by_name = {e["name"]: e for e in asset["exports"] if e.get("class") == "ChooserTable"}
        root_dec = _decode_chooser_export(root, True)
        subtables = {}
        for e in sorted(asset["exports"], key=lambda x: x["export_index"]):
            if e is root or e.get("class") != "ChooserTable":
                continue
            subtables[e["name"]] = _decode_chooser_export(e, False)
        table = {
            "name": root["name"],
            "package_path": file_to_package(asset["file"]),
            "source_file": asset["file"],
            "export_count": len(asset["exports"]),
            "root": root_dec,
            "subtables": subtables,
        }
        tables[root["name"]] = table

    check("choosers.table_count", len(tables), 2)
    check("choosers.table_names", sorted(tables.keys()), ["CT_MovieSource_Fam_V3", "CT_MovieSource_Fam_V3_Demo"])

    v3 = tables["CT_MovieSource_Fam_V3"]
    demo = tables["CT_MovieSource_Fam_V3_Demo"]
    check("choosers.v3_export_count", v3["export_count"], 10)
    check("choosers.demo_export_count", demo["export_count"], 10)
    check("choosers.v3_subtables", sorted(v3["subtables"].keys()),
          ["Cheers", "Drink.Strong", "Drink.Weak", "Idle", "Puke", "Result.Strong", "Result.Weak", "Suggest", "Suggest.Yes"])
    check("choosers.demo_subtables", sorted(demo["subtables"].keys()), sorted(v3["subtables"].keys()))

    expected_rows = {
        "CT_MovieSource_Fam_V3": {
            "root": 17, "Cheers": 9, "Drink.Strong": 9, "Drink.Weak": 9, "Idle": 33, "Puke": 6,
            "Result.Strong": 11, "Result.Weak": 11, "Suggest": 11, "Suggest.Yes": 11,
        },
        "CT_MovieSource_Fam_V3_Demo": {
            "root": 14, "Cheers": 3, "Drink.Strong": 3, "Drink.Weak": 3, "Idle": 21, "Puke": 2,
            "Result.Strong": 3, "Result.Weak": 3, "Suggest": 3, "Suggest.Yes": 3,
        },
    }
    expected_v3_root_results = [
        "DA_FamAnim_Cheer_C_01", "DA_FamAnim_Drink_Final_C_00", "DA_FamAnim_Result_Final_C_00",
        "chooser:Idle", "chooser:Result.Weak", "chooser:Result.Strong", "chooser:Drink.Weak", "chooser:Drink.Strong",
        "chooser:Cheers", "chooser:Puke", "chooser:Suggest", "chooser:Suggest.Yes",
        "DA_FamAnim_Win_00", "DA_FamAnim_Win_01", "DA_FamAnim_Bow_A_01", "DA_FamAnim_Shuffle_A_00",
        "DA_FamAnim_Cheer_A_00_1frame",
    ]
    expected_demo_root_results = expected_v3_root_results[3:]
    expected_v3_idle_prefix = ["DA_FamAnim_" + x for x in [
        "Idle_A_00", "Idle_A_02", "Idle_A_00", "Idle_A_02", "Idle_B_01", "Idle_A_00", "Idle_A_02", "Idle_B_01",
        "Idle_B_00", "Idle_C_03", "Idle_C_01", "Idle_A_00", "Idle_A_02", "Idle_B_01", "Idle_B_00", "Idle_C_03", "Idle_C_01",
    ]]
    expected_idle_tail = ["DA_FamAnim_" + f"STANDBY_A_TYPEA_{n:02d}" for n in range(1, 16)] + ["DA_FamAnim_STANDBY_A_TYPEA_MABATAKI"]

    referenced_assets = set()
    referenced_choosers = set()
    all_tags = set()
    all_columns_ok = True
    for tname, table in tables.items():
        exp = expected_rows[tname]
        actual_counts = {"root": table["root"]["result_count"]}
        for sname, sub in table["subtables"].items():
            actual_counts[sname] = sub["result_count"]
        check(f"choosers.{tname}.row_counts", actual_counts, exp)
        for scope_name, node in [("root", table["root"])] + list(table["subtables"].items()):
            rc = node["result_count"]
            for col in node["columns"]:
                if not col["row_count_matches_results"]:
                    all_columns_ok = False
                    check(f"choosers.{tname}.{scope_name}.column.{col['name']}.row_count", col["row_count"], rc)
                if col["kind"] == "tag":
                    for cell in col["cells"]:
                        all_tags.update(cell["tags"])
            for res in node["results"]:
                if res["kind"] == "asset":
                    referenced_assets.add(res["name"])
                    check(f"choosers.{tname}.{scope_name}.asset_resolves.{res['name']}",
                          res["name"] in das["by_name"], True)
                elif res["kind"] == "chooser":
                    referenced_choosers.add((tname, res["name"]))
                    check(f"choosers.{tname}.{scope_name}.chooser_resolves.{res['name']}",
                          res["name"] in table["subtables"], True)
    check("choosers.all_columns_row_count_match", all_columns_ok, True)
    check("choosers.v3_root_results", [r["name"] if r["kind"] == "asset" else "chooser:" + r["name"] for r in v3["root"]["results"]],
          expected_v3_root_results)
    check("choosers.demo_root_results", [r["name"] if r["kind"] == "asset" else "chooser:" + r["name"] for r in demo["root"]["results"]],
          expected_demo_root_results)
    check("choosers.v3_root_columns", [c["name"] for c in v3["root"]["columns"]], ["tags"])
    check("choosers.v3_idle_columns", [c["name"] for c in v3["subtables"]["Idle"]["columns"]],
          ["tags", "AlcoholCurrent", "CurrentGameLevel", "bIsMultipleOfTenRound", "CurrentPhase"])
    for sname in ("Cheers", "Drink.Strong", "Drink.Weak", "Puke", "Result.Strong", "Result.Weak", "Suggest", "Suggest.Yes"):
        check(f"choosers.v3.{sname}.columns", [c["name"] for c in v3["subtables"][sname]["columns"]],
              ["AlcoholCurrent", "CurrentGameLevel", "bIsMultipleOfTenRound"])
    idle_v3_results = [r["name"] for r in v3["subtables"]["Idle"]["results"]]
    check("choosers.v3_idle_first17", idle_v3_results[:17], expected_v3_idle_prefix)
    check("choosers.v3_idle_tail16", idle_v3_results[17:], expected_idle_tail)
    idle_demo_results = [r["name"] for r in demo["subtables"]["Idle"]["results"]]
    check("choosers.demo_idle_results", idle_demo_results, expected_v3_idle_prefix[:5] + expected_idle_tail)
    check("choosers.v3_root_fallback", v3["root"]["fallback_result"]["name"], "DA_FamAnim_Idle_A_00")
    check("choosers.demo_root_fallback", demo["root"]["fallback_result"]["name"], "DA_FamAnim_Idle_A_00")
    check("choosers.v3_root_context_count", len(v3["root"]["context_data"]), 4)
    check("choosers.demo_root_context_count", len(demo["root"]["context_data"]), 4)

    all_da_names = set(das["by_name"].keys())
    check("choosers.referenced_assets_subset_of_das", referenced_assets <= all_da_names, True)
    unreferenced = sorted(all_da_names - referenced_assets)
    all_referenced_subtables = {s for t, s in referenced_choosers if t == "CT_MovieSource_Fam_V3"}
    unresolved_sub_refs = sorted({(t, s) for t, s in referenced_choosers if s not in tables[t]["subtables"]})
    check("choosers.all_referenced_subtables_resolve", len(unresolved_sub_refs), 0)

    # Per-subtable compact view for the phase/type mapping section.
    mapping = {}
    for sname, sub in sorted(v3["subtables"].items()):
        result_names = [r["name"] for r in sub["results"]]
        result_types = [das["by_name"][n]["character_type"] for n in result_names]
        mapping[sname] = {
            "row_count": sub["result_count"],
            "results": result_names,
            "result_type_sequence": result_types,
            "rows": sub["rows"],
        }
    check("choosers.phase_mapping_types_valid",
          all(all(t in ("A", "B", "C") for t in v["result_type_sequence"]) for v in mapping.values()), True)
    check("choosers.v3_phase_mapping_counts",
          {k: v["row_count"] for k, v in mapping.items()},
          {"Cheers": 9, "Drink.Strong": 9, "Drink.Weak": 9, "Idle": 33, "Puke": 6,
           "Result.Strong": 11, "Result.Weak": 11, "Suggest": 11, "Suggest.Yes": 11})
    check("choosers.type_tags_complete",
          {"Bacchus.Anim.Fam.MainGame.Cheers", "Bacchus.Anim.Fam.MainGame.Drink.Strong",
           "Bacchus.Anim.Fam.MainGame.Drink.Weak", "Bacchus.Anim.Fam.MainGame.Result.Strong",
           "Bacchus.Anim.Fam.MainGame.Result.Weak", "Bacchus.Anim.Fam.MainGame.Suggest.Yes"} <= all_tags, True)
    return {
        "summary": {
            "tables": {
                tname: {
                    "root_rows": t["root"]["result_count"],
                    "subtable_rows": {k: v["result_count"] for k, v in t["subtables"].items()},
                    "root_columns": [c["name"] for c in t["root"]["columns"]],
                    "output_object_type": t["root"]["output_object_type"],
                    "context_data": t["root"]["context_data"],
                }
                for tname, t in tables.items()
            },
            "tag_count": len(all_tags),
            "tags": sorted(all_tags),
            "root_tag_sets": {
                tname: [
                    {"row_index": r["row_index"], "result": r["result"], "tags": r["cells"]["tags"]["tags"]}
                    for r in t["root"]["rows"]
                ]
                for tname, t in tables.items()
            },
            "referenced_das": sorted(referenced_assets),
            "referenced_da_count": len(referenced_assets),
            "unreferenced_das": unreferenced,
            "notes": [
                "CT_MovieSource_Fam_V3 and CT_MovieSource_Fam_V3_Demo share the same layout; V3 has 17 root rows including three direct Final animation assets (FinalCheers/FinalDrink/FinalResult), while Demo has 14 root rows and omits those three Final rows. Subtable row counts also shrink in Demo (see summary.tables).",
                "Root column matches a GameplayTagContainer against row tags (All/InputInRowValue, exact=false). Subtables match AlcoholCurrent (numeric range), CurrentGameLevel (numeric range), bIsMultipleOfTenRound (bool Any/False/True) and, for Idle only, CurrentPhase (phase float with FallbackValue 0).",
                "Context binding: context 0 = root GameplayTagContainer, context 1 = BCS_DrinkerStatusComponent, context 2 = BCS_PlayerProgressSubsystem, context 3 = BCS_MainGameSubsystem (from ContextData + column bindings).",
                "Runtime resolution is a two-level cook: root tag chooses phase/Direct asset or a subtable; subtable row chooses A/B/C variant or a fallback Idle asset. All referenced assets resolve to the 72 DA_FamAnim_* assets; unreferenced DAs are only driven directly by scripts/tags or runtime APIs.",
                "Resolved (b17) chooser evaluation semantics are implemented and self-tested by tools/gameplay/fam_chooser_eval.py: rows are evaluated in serialized order (first full match wins); root tags use hierarchical containment (match_exact=false) while Idle tag rows require exact equality (match_exact=true); numeric ranges are inclusive; bool MatchAny/MatchFalse/MatchTrue; no row match returns fallback DA_FamAnim_Idle_A_00 (phase 0.0). The evaluator passes 143/143 self-test vectors (V3 124, Demo 19) with zero exact-only mismatches; semantics are inferred from serialized rows/settings, not executed inside Unreal.",
            ],
            "semantics": {
                "evaluator": "tools/gameplay/fam_chooser_eval.py",
                "row_order": "serialized row order, first row whose filter columns all match wins",
                "root_fallback": "DA_FamAnim_Idle_A_00 when no root row matches or a subtable has no matching row",
                "root_tag_column": "All / InputInRowValue / match_exact=false (hierarchical containment)",
                "idle_tag_column": "Any / RowValueInInput / match_exact=true",
                "numeric_columns": "inclusive [min,max] with no_min/no_max flags; bWrapInput=false in data",
                "bool_column": "MatchAny / MatchFalse / MatchTrue",
                "phase_output": "OutputFloatColumn CurrentPhase writes selected row value; fallback 0.0",
            },
        },
        "tables": tables,
        "phase_mapping": mapping,
    }

# ---------------------------------------------------------------------------
# 9. EventScript usage and the trick cut-in script
# ---------------------------------------------------------------------------

FAM_COMMAND_KINDS = {
    "BCS_ChobiCommand_PlayFamAnim": "play_fam_anim",
    "BCS_ChobiCommand_PlaySearchFamAnim": "play_search_fam_anim",
    "BCS_ChobiCommand_PlayFamAnimNoVoice": "play_fam_anim_no_voice",
    "BCS_ChobiCommand_PlayFamAnimKeepCamera": "play_fam_anim_keep_camera",
    "BCS_ChobiCommand_PreloadFamAnim": "preload_fam_anim",
    "BCS_ChobiCommand_PlayFamTrickCutIn": "play_fam_trick_cutin",
    "BCS_ChobiCommand_PreloadFamTrickCutIn": "preload_fam_trick_cutin",
}


def object_ref_field(v):
    """Normalize a command's asset-reference property (Path struct/ref/string)."""
    if v is None:
        return None
    if isinstance(v, dict):
        if "Path" in v:
            p = v["Path"]
            return {"name": asset_name_from_path(p), "package_path": p.rsplit(".", 1)[0], "path": p}
        if "TagName" in v:
            return {"tag": v["TagName"]}
        if "Tag" in v and isinstance(v["Tag"], dict) and "TagName" in v["Tag"]:
            return {"tag": v["Tag"]["TagName"]}
        return compact_value(v)
    if isinstance(v, str):
        pr = parse_ref(v)
        if pr:
            return {"name": pr["object_name"], "package_path": pr["package_path"], "class": pr["class"]}
        if v == "None":
            return None
        name = v.split("/")[-1].split(".")[0]
        return {"name": name, "raw": v}
    return compact_value(v)


def parse_anim_field(v):
    if isinstance(v, dict):
        if "Path" in v:
            p = v["Path"]
            return {
                "anim_kind": "path",
                "anim_path": p,
                "anim_da": asset_name_from_path(p),
                "anim_tag": None,
            }
        tag = v.get("TagName")
        if tag is None and isinstance(v.get("Tag"), dict):
            tag = v["Tag"].get("TagName")
        if tag is not None:
            return {"anim_kind": "tag", "anim_path": None, "anim_da": None, "anim_tag": tag}
    return {"anim_kind": "unknown", "raw": compact_value(v)}


def describe_fam_command(exp: dict) -> dict:
    cls = exp.get("class") or ""
    props = props_of(exp)
    base = {
        "export_index": exp.get("export_index"),
        "export_name": exp.get("name"),
        "class": cls,
        "outer_index": exp.get("outer_index"),
    }
    if cls in FAM_COMMAND_KINDS:
        rec = dict(base)
        rec["kind"] = FAM_COMMAND_KINDS[cls]
        rec.update(parse_anim_field(props.get("Anim")))
        if "Wait" in props:
            rec["wait"] = props.get("Wait")
        if "HoldFirstFrame" in props:
            rec["hold_first_frame"] = props.get("HoldFirstFrame")
        if "NoAnimationObjects" in props:
            rec["no_animation_objects"] = props.get("NoAnimationObjects")
        if "CameraOffsetOnPlay" in props:
            rec["camera_offset_on_play"] = props.get("CameraOffsetOnPlay")
        if "CameraOffset" in props:
            rec["camera_offset"] = compact_value(props.get("CameraOffset"))
        if "Script" in props:
            rec["script"] = object_ref_field(props.get("Script"))
        if "PlayerAnim" in props:
            rec["player_anim"] = object_ref_field(props.get("PlayerAnim"))
        if "PlayerAnimAutoRemove" in props:
            rec["player_anim_auto_remove"] = props.get("PlayerAnimAutoRemove")
        if "PlayerAnimMaxFrame" in props:
            rec["player_anim_max_frame"] = props.get("PlayerAnimMaxFrame")
        if "Table" in props:
            rec["table"] = object_ref_field(props.get("Table"))
        handled = {
            "Anim", "Wait", "HoldFirstFrame", "NoAnimationObjects", "CameraOffsetOnPlay",
            "CameraOffset", "Script", "PlayerAnim", "PlayerAnimAutoRemove", "PlayerAnimMaxFrame", "Table",
        }
        extra = {k: compact_value(v) for k, v in props.items() if k not in handled}
        if extra:
            rec["extra_properties"] = extra
        return rec
    if cls == "BCS_ChobiCommand_PlayFullscreenMovie":
        movie = object_ref_field(props.get("Movie"))
        is_fam = bool(movie and (movie.get("name", "").startswith("T_FAM_") or "/Movie/Fam/" in (movie.get("path") or "")))
        rec = dict(base)
        rec.update({
            "kind": "play_fullscreen_movie",
            "movie": movie,
            "is_fam_movie": is_fam,
            "wait": props.get("Wait"),
            "chroma_key": props.get("ChromaKey"),
            "keep_on_end": props.get("KeepOnEnd"),
            "outer_index": exp.get("outer_index"),
        })
        handled = {"Movie", "Wait", "ChromaKey", "KeepOnEnd"}
        extra = {k: compact_value(v) for k, v in props.items() if k not in handled}
        if extra:
            rec["extra_properties"] = extra
        return rec
    if cls == "BCS_ChobiCommand_PlaySE":
        rec = dict(base)
        rec.update({"kind": "play_se", "sound": object_ref_field(props.get("Sound"))})
        return rec
    if cls == "CBS_Command_RunScript":
        rec = dict(base)
        rec.update({"kind": "run_script", "script": object_ref_field(props.get("Script"))})
        return rec
    if cls == "CBS_Command_Wait":
        rec = dict(base)
        rec.update({"kind": "wait", "seconds": props.get("Seconds")})
        return rec
    if cls == "CBS_Command_Comment":
        rec = dict(base)
        rec.update({"kind": "comment"})
        return rec
    if cls == "BCS_ChobiCommand_CameraShake":
        rec = dict(base)
        rec.update({"kind": "camera_shake", "rig": object_ref_field(props.get("Rig")), "duration": props.get("Duration")})
        return rec
    if cls in ("BCS_ChobiCommand_Dialogue", "BCS_ChobiCommand_DialogueNoVoice"):
        text = props.get("Text") or {}
        rec = dict(base)
        rec.update({
            "kind": "dialogue",
            "text_table": text.get("table") if isinstance(text, dict) else None,
            "text_key": text.get("key") if isinstance(text, dict) else None,
            "auto": props.get("Auto"),
        })
        return rec
    # Generic command/control node: preserve compact properties; replace
    # child-command reference arrays with their counts.
    rec = dict(base)
    rec["kind"] = "command"
    cprops = {}
    for k, v in props.items():
        if k in ("Commands", "ThenCommands", "ElseCommands", "Conditions", "Cases") and isinstance(v, dict):
            cprops[k] = {"count": v.get("count", len(v.get("items", [])))}
        else:
            cprops[k] = compact_value(v)
    rec["properties"] = cprops
    return rec


def _script_context(asset: dict):
    exports = asset.get("exports", [])
    top = next(
        (e for e in exports if e.get("is_top_level") and e.get("class") == "CBS_ScriptAsset"),
        None,
    )
    if top is None:
        return None, None, None
    children = collections.defaultdict(list)
    for e in exports:
        oi = e.get("outer_index")
        if oi is not None:
            children[oi].append(e)
    return top, children, {e["export_index"]: e for e in exports}


def _resolve_ref(script_top: dict, children: dict, ref: str):
    pr = parse_ref(ref)
    if not pr or not pr.get("subobject_path"):
        return None, {"ref": ref, "reason": "not a subobject reference"}
    chain = pr["subobject_path"].split(".")
    parent = script_top["export_index"]
    node = None
    for seg in chain:
        matches = [e for e in children.get(parent, []) if e.get("name") == seg]
        if len(matches) != 1:
            return None, {
                "ref": ref,
                "chain": chain,
                "failed_at": seg,
                "parent_export": parent,
                "candidate_names": sorted(e.get("name") for e in matches),
            }
        node = matches[0]
        parent = node["export_index"]
    return node, None


def _resolve_ref_list(script_top, children, value, errors):
    items = value.get("items", []) if isinstance(value, dict) else []
    out = []
    for ref in items:
        node, err = _resolve_ref(script_top, children, ref)
        if err:
            errors.append(err)
            continue
        out.append(node)
    return out


def build_command_tree(asset: dict) -> dict:
    top, children, _ = _script_context(asset)
    errors = []
    resolved_refs = {"ok": 0, "errors": errors}

    def _cmd_node(exp: dict) -> dict:
        desc = describe_fam_command(exp)
        cls = exp.get("class") or ""
        props = props_of(exp)
        if cls == "CBS_Command_Comment":
            return desc
        if cls == "CBS_Command_Wait":
            return desc
        if cls == "CBS_Command_If":
            conds = [_cond_node(c) for c in _resolve_ref_list(top, children, props.get("Conditions"), errors)]
            then_nodes = [_cmd_node(e) for e in _resolve_ref_list(top, children, props.get("ThenCommands"), errors)]
            else_nodes = [_cmd_node(e) for e in _resolve_ref_list(top, children, props.get("ElseCommands"), errors)]
            return {"kind": "if", "export_index": exp["export_index"], "export_name": exp["name"], "class": cls,
                    "conditions": conds, "then": then_nodes, "else": else_nodes}
        if cls == "CBS_Command_Switch":
            cases = [_cmd_node(e) for e in _resolve_ref_list(top, children, props.get("Cases"), errors)]
            return {"kind": "switch", "export_index": exp["export_index"], "export_name": exp["name"], "class": cls, "cases": cases}
        if cls == "CBS_Command_Case":
            conds = [_cond_node(c) for c in _resolve_ref_list(top, children, props.get("Conditions"), errors)]
            cmds = [_cmd_node(e) for e in _resolve_ref_list(top, children, props.get("Commands"), errors)]
            return {"kind": "case", "export_index": exp["export_index"], "export_name": exp["name"], "class": cls,
                    "conditions": conds, "commands": cmds}
        if cls in FAM_COMMAND_KINDS or cls in (
            "BCS_ChobiCommand_PlayFullscreenMovie", "BCS_ChobiCommand_PlaySE", "CBS_Command_RunScript",
            "BCS_ChobiCommand_CameraShake", "BCS_ChobiCommand_Dialogue", "BCS_ChobiCommand_DialogueNoVoice",
        ):
            return desc
        return desc

    def _cond_node(exp: dict) -> dict:
        props = props_of(exp)
        cls = exp.get("class") or ""
        props_c = {k: compact_value(v) for k, v in props.items()}
        has_value = "Value" in props_c
        return {
            "kind": "condition",
            "export_index": exp["export_index"],
            "export_name": exp["name"],
            "class": cls,
            "short": cls.rsplit("_", 2)[0] if cls.startswith("BCS_ChobiCondition") else cls,
            "properties": props_c,
            "value_present": has_value,
            "value_enum": strip_enum(props_c.get("Value")) if has_value else None,
        }

    root_props = props_of(top)
    cmds = [_cmd_node(e) for e in _resolve_ref_list(top, children, root_props.get("Commands"), errors)]
    tree = {
        "script": top["name"],
        "export_count": len(asset.get("exports", [])),
        "commands": cmds,
    }
    return tree, resolved_refs


def _walk_cmd_nodes(cmds: list):
    for n in cmds:
        yield n
        kind = n.get("kind")
        if kind == "if":
            for c in n.get("conditions", []):
                yield c
            yield from _walk_cmd_nodes(n.get("then", []))
            yield from _walk_cmd_nodes(n.get("else", []))
        elif kind == "switch":
            for case in n.get("cases", []):
                yield case
                for c in case.get("conditions", []):
                    yield c
                yield from _walk_cmd_nodes(case.get("commands", []))


def summarize_cutin_tree(tree: dict) -> dict:
    nodes = list(_walk_cmd_nodes(tree["commands"]))
    def se_names(cmds):
        return [n["sound"]["name"] for n in _walk_cmd_nodes(cmds) if n.get("kind") == "play_se" and n.get("sound")]
    fullscreen = [n for n in nodes if n.get("kind") == "play_fullscreen_movie"]
    trick = [n for n in nodes if n.get("kind") == "play_fam_trick_cutin"]
    switches = [n for n in nodes if n.get("kind") == "switch"]
    single_sounds = {}
    combo = {}
    switch_cases = []
    if switches:
        for case in switches[0].get("cases", []):
            conds = case.get("conditions", [])
            cond_vals = [c.get("value_enum") for c in conds]
            cond_present = [c for c in conds if c.get("value_present")]
            entry = {
                "case_export": case.get("export_name"),
                "condition_values": [c.get("properties", {}).get("Value") for c in cond_present],
                "condition_value_enum": cond_vals,
                "value_present": bool(cond_present),
                "sounds": se_names(case.get("commands", [])),
            }
            # Describe nested combo If inside the default case.
            nested_ifs = [n for n in _walk_cmd_nodes(case.get("commands", [])) if n.get("kind") == "if"]
            if nested_ifs:
                nif = nested_ifs[0]
                entry["nested_if"] = {
                    "conditions": [
                        {"class": c.get("class"), "properties": c.get("properties")}
                        for c in nif.get("conditions", [])
                    ],
                    "then_sounds": se_names(nif.get("then", [])),
                    "else_sounds": se_names(nif.get("else", [])),
                    "then_other": [n.get("kind") for n in nif.get("then", []) if n.get("kind") != "play_se"],
                    "else_other": [n.get("kind") for n in nif.get("else", []) if n.get("kind") != "play_se"],
                }
                combo = {
                    "condition": [{"class": c.get("class"), "properties": c.get("properties")} for c in nif.get("conditions", [])],
                    "then_sound": (se_names(nif.get("then", [])) or [None])[0],
                    "else_sound": (se_names(nif.get("else", [])) or [None])[0],
                }
            if cond_present and cond_vals and cond_vals[0]:
                single_sounds[cond_vals[0]] = entry["sounds"][0] if entry["sounds"] else None
            switch_cases.append(entry)
    # Root-level trailing If on FamTableLevel -> loop animation.
    trailing_if = None
    for n in tree["commands"]:
        if n.get("kind") == "if":
            conds = n.get("conditions", [])
            if any("FamTableLevel" in (c.get("class") or "") for c in conds):
                then_anims = [
                    {"kind": x.get("kind"), "anim_da": x.get("anim_da"), "wait": x.get("wait")}
                    for x in n.get("then", []) if x.get("kind", "").startswith(("play_", "preload_"))
                ]
                trailing_if = {
                    "conditions": [{"class": c.get("class"), "properties": c.get("properties")} for c in conds],
                    "then_actions": then_anims,
                    "else_actions": [x.get("kind") for x in n.get("else", [])],
                }
    return {
        "fullscreen_movies": [
            {"movie": n["movie"], "chroma_key": n.get("chroma_key"), "wait": n.get("wait")}
            for n in fullscreen
        ],
        "trick_cutin_tables": [n.get("table") for n in trick],
        "switch_cases": switch_cases,
        "single_sounds": single_sounds,
        "combo": combo,
        "trailing_fam_table_level_if": trailing_if,
        "condition_semantics": {
            "entry_if": {
                "class": "BCS_ChobiCondition_FamTrickCutIn",
                "serialized_properties": {},
                "decoded_defaults": {
                    "Op": "ECBS_CompareOp::Equal (byte +0x38 = 0)",
                    "Value": "EBCS_FamTrickCutIn::None (byte +0x39 = 0)",
                    "bNegate": False,
                },
                "predicate": "computed EBCS_FamTrickCutIn == None (0)",
                "then_branch": "PlayFullscreenMovie T_FAM_RULE_CUTIN (chroma_key=true, wait=false)",
                "else_branch": "Switch on computed EBCS_FamTrickCutIn (Bottle/Rule/Card SE + combo default) then PlayFamTrickCutIn DA_FamTrickCutIn",
            },
            "trailing_if": {
                "class": "BCS_ChobiCondition_FamTableLevel",
                "serialized_properties": {"Value": 4},
                "decoded_defaults": {
                    "Op": "ECBS_CompareOp::Equal (byte +0x38 = 0)",
                    "Value_native_ctor_default": 1,
                },
                "predicate": "computed current table level == 4",
                "then_branch": "PlayFamAnim DA_FamAnim_Idle_C_06_Loop (wait=false)",
            },
            "combo_if": {
                "class": "BCS_ChobiCondition_FamTableLevel",
                "serialized_properties": {"Op": "ECBS_CompareOp::GreaterOrEqual", "Value": 4},
                "predicate": "computed current table level >= 4",
                "then_branch": "PlaySE FemmeTrick_Combo2",
                "else_branch": "PlaySE FemmeTrick_Combo1",
            },
            "compare_op_enum": {
                "Equal": 0, "NotEqual": 1, "Less": 2, "LessOrEqual": 3, "Greater": 4, "GreaterOrEqual": 5,
            },
            "evidence": (
                "Confirmed against the original Windows Shipping executable by tools/gameplay/fam_b17_probe.py: "
                "BCS_ChobiCondition_FamTableLevel ctor 0x144d916e0 writes Op byte +0x38=0 and Value dword +0x3c=1; "
                "evaluator 0x144d91720 tail-jumps to 0x14448d300 (32-bit comparator, ECBS_CompareOp Equal=0..GreaterOrEqual=5 "
                "mapping to sete/setne/setl/setle/setg/setge). BCS_ChobiCondition_FamTrickCutIn ctor 0x144d91800 writes "
                "Op byte +0x38=0 and Value byte +0x39=0; evaluator 0x144d91840 tail-jumps to 0x144d61630 (64-bit comparator). "
                "EBCS_FamTrickCutIn None=0..CardCard=9 corroborated by analysis/gameplay/event_command_schema.json."
            ),
        },
        "condition_semantics_note": (
            "Resolved (b17): switch cases serialize explicit FamTrickCutIn enum Values (Bottle/Rule/Card). "
            "The entry If on FamTrickCutIn serializes no properties; the native ctor defaults are Op=Equal (0), "
            "Value=EBCS_FamTrickCutIn::None (0), bNegate=false, so its predicate is computed trick == None: "
            "ThenCommands plays fullscreen movie T_FAM_RULE_CUTIN and ElseCommands runs the switch/PlayFamTrickCutIn "
            "flow for non-None tricks (Bottle=1..CardCard=9). The trailing root If on FamTableLevel serializes "
            "Value=4 without Op; its native ctor default Op=Equal (0) makes the predicate current table level == 4, "
            "then playing DA_FamAnim_Idle_C_06_Loop. Evidence: native ctor/evaluator/comparator disassembly captured "
            "by tools/gameplay/fam_b17_probe.py (see resolutions.items)."
        ),
    }

def build_scripts(events_dump: dict, main_assets: list[dict], das: dict) -> dict:
    da_script_names = {a["script"]["name"] for a in das["animations"] if a.get("script")}
    das_by_name = das["by_name"]
    scripts_full = {}
    command_class_totals = collections.Counter()
    script_assets_seen = 0

    for asset in sorted(events_dump["assets"], key=lambda a: a["file"]):
        top, children, by_idx = _script_context(asset)
        if top is None:
            continue
        script_assets_seen += 1
        script_name = top["name"]
        pkg_path = file_to_package(asset["file"])
        cmd_exports = [
            e for e in asset["exports"]
            if not e.get("is_top_level") and "Command" in (e.get("class") or "")
        ]
        cc = collections.Counter(e["class"] for e in cmd_exports)
        for cls, n in cc.items():
            command_class_totals[cls] += n
        fam_cmds = []
        movie_cmds = []
        se_cmds = []
        run_scripts = []
        for e in sorted(cmd_exports, key=lambda x: x.get("export_index", 0)):
            cls = e.get("class") or ""
            if cls in FAM_COMMAND_KINDS:
                fam_cmds.append(describe_fam_command(e))
            elif cls == "BCS_ChobiCommand_PlayFullscreenMovie":
                movie_cmds.append(describe_fam_command(e))
            elif cls == "BCS_ChobiCommand_PlaySE":
                se_cmds.append(describe_fam_command(e))
            elif cls == "CBS_Command_RunScript":
                run_scripts.append(describe_fam_command(e))
        is_detail_path = (
            "/EventScript/FamAnim/" in asset["file"]
            or "/Event/EVENT_010/" in asset["file"]
            or script_name == "CS_Battle_FamRule_CutIn"
        )
        full_cmds = []
        if is_detail_path:
            for e in sorted(cmd_exports, key=lambda x: x.get("export_index", 0)):
                cls = e.get("class") or ""
                if cls == "CBS_Command_Comment":
                    continue
                full_cmds.append(describe_fam_command(e))
        rec = {
            "name": script_name,
            "package_path": pkg_path,
            "source_file": asset["file"],
            "export_count": len(asset["exports"]),
            "command_class_counts": dict(sorted(cc.items())),
            "fam_commands": fam_cmds,
            "movie_commands": movie_cmds,
            "se_commands": se_cmds,
            "run_scripts": run_scripts,
            "full_commands": full_cmds if is_detail_path else None,
            "is_fam_anim_script": "/EventScript/FamAnim/" in pkg_path,
            "is_event_010_script": "/Event/EVENT_010/" in pkg_path,
            "referenced_by_anim_da": sorted(a["name"] for a in das["animations"] if a.get("script") and a["script"]["name"] == script_name),
        }
        scripts_full[script_name] = {"rec": rec, "asset": asset, "top": top, "children": children}

    check("scripts.assets_with_script", script_assets_seen, 126)
    check("scripts.unique_script_names", len(scripts_full), 126)

    # Cut-in script full tree and semantics.
    cutin_name = "CS_Battle_FamRule_CutIn"
    check("scripts.cutin_present", cutin_name in scripts_full, True)
    cutin_asset = scripts_full[cutin_name]["asset"]
    cutin_tree, cutin_res = build_command_tree(cutin_asset)
    cutin_nodes = list(_walk_cmd_nodes(cutin_tree["commands"]))
    cutin_sem = summarize_cutin_tree(cutin_tree)
    scripts_full[cutin_name]["rec"]["tree"] = cutin_tree
    scripts_full[cutin_name]["rec"]["tree_ref_resolution"] = cutin_res
    scripts_full[cutin_name]["rec"]["cutin_semantics"] = cutin_sem
    check("scripts.cutin_ref_errors", len(cutin_res["errors"]), 0,
          detail=str(cutin_res["errors"][:3]) if cutin_res["errors"] else None)
    check("scripts.cutin_tree_node_count", len(cutin_nodes), scripts_full[cutin_name]["rec"]["export_count"] - 1)
    check("scripts.cutin_entry_waits",
          [n.get("seconds") for n in cutin_nodes if n.get("kind") == "wait"], [0.33])
    check("scripts.cutin_switch_count",
          sum(1 for n in cutin_nodes if n.get("kind") == "switch"), 1)
    check("scripts.cutin_semantics_single_sounds", cutin_sem["single_sounds"],
          {"Bottle": "FemmeTrick_Bottle", "Rule": "FemmeTrick_Rule", "Card": "FemmeTrick_Card"})
    check("scripts.cutin_semantics_fullscreen_movie",
          [(m.get("movie") or {}).get("name") for m in cutin_sem["fullscreen_movies"]], ["T_FAM_RULE_CUTIN"])
    check("scripts.cutin_semantics_combo_then", cutin_sem["combo"].get("then_sound"), "FemmeTrick_Combo2")
    check("scripts.cutin_semantics_combo_else", cutin_sem["combo"].get("else_sound"), "FemmeTrick_Combo1")
    trailing = cutin_sem.get("trailing_fam_table_level_if") or {}
    check("scripts.cutin_semantics_trailing_idle_loop",
          [a.get("anim_da") for a in trailing.get("then_actions", [])], ["DA_FamAnim_Idle_C_06_Loop"])
    entry_if_node = next(n for n in cutin_tree.get("commands", []) if n.get("kind") == "if")
    entry_conditions = [
        {"class": c.get("class"), "properties": c.get("properties")}
        for c in entry_if_node.get("conditions", [])
    ]
    check("scripts.cutin_entry_condition_serialized", entry_conditions,
          [{"class": "BCS_ChobiCondition_FamTrickCutIn", "properties": {}}])
    check("scripts.cutin_trailing_condition_serialized",
          (trailing.get("conditions") or []),
          [{"class": "BCS_ChobiCondition_FamTableLevel", "properties": {"Value": 4}}])

    # Exact Fam command totals across all scripts.
    expected_fam_totals = {
        "BCS_ChobiCommand_PlayFamAnim": 95,
        "BCS_ChobiCommand_PlaySearchFamAnim": 309,
        "BCS_ChobiCommand_PlayFamAnimNoVoice": 6,
        "BCS_ChobiCommand_PlayFamAnimKeepCamera": 2,
        "BCS_ChobiCommand_PreloadFamAnim": 2,
        "BCS_ChobiCommand_PlayFamTrickCutIn": 1,
        "BCS_ChobiCommand_PreloadFamTrickCutIn": 1,
    }
    for cls, exp_n in expected_fam_totals.items():
        check(f"scripts.total.{cls}", command_class_totals.get(cls, 0), exp_n)
    check("scripts.total.PlayFullscreenMovie", command_class_totals.get("BCS_ChobiCommand_PlayFullscreenMovie", 0), 9)
    total_playse = command_class_totals.get("BCS_ChobiCommand_PlaySE", 0)
    check("scripts.total.PlaySE", total_playse, 116)

    # Reference usage across all scripts.
    by_da = {}
    by_tag = {}
    fam_ref_kind_counts = collections.defaultdict(lambda: collections.Counter())
    se_usage = collections.defaultdict(lambda: {"count": 0, "scripts": collections.defaultdict(list)})
    movie_usage = collections.defaultdict(list)
    run_script_targets = collections.Counter()
    for sname, holder in scripts_full.items():
        rec = holder["rec"]
        pkg = rec["package_path"]
        for c in rec["fam_commands"]:
            kind = c.get("kind")
            fam_ref_kind_counts[kind][c.get("anim_kind")] += 1
            if c.get("anim_kind") == "path":
                da = c.get("anim_da")
                bucket = by_da.setdefault(da, {"da": da, "exists": da in das_by_name, "references": []})
                ref = next((r for r in bucket["references"] if r["script"] == sname and r["command"] == kind), None)
                if ref is None:
                    ref = {"script": sname, "package_path": pkg, "command": kind, "count": 0, "export_indices": []}
                    bucket["references"].append(ref)
                ref["count"] += 1
                ref["export_indices"].append(c.get("export_index"))
            elif c.get("anim_kind") == "tag":
                tag = c.get("anim_tag")
                bucket = by_tag.setdefault(tag, {"tag": tag, "references": []})
                ref = next((r for r in bucket["references"] if r["script"] == sname and r["command"] == kind), None)
                if ref is None:
                    ref = {"script": sname, "package_path": pkg, "command": kind, "count": 0, "export_indices": []}
                    bucket["references"].append(ref)
                ref["count"] += 1
                ref["export_indices"].append(c.get("export_index"))
        for c in rec["se_commands"]:
            snd = c.get("sound") or {}
            snd_name = snd.get("name")
            if snd_name:
                e = se_usage[snd_name]
                e["count"] += 1
                e["scripts"][sname].append(c.get("export_index"))
        for c in rec["movie_commands"]:
            mv = c.get("movie") or {}
            mv_name = mv.get("name")
            if mv_name:
                movie_usage[mv_name].append({
                    "script": sname,
                    "package_path": pkg,
                    "export_index": c.get("export_index"),
                    "is_fam_movie": c.get("is_fam_movie"),
                    "chroma_key": c.get("chroma_key"),
                    "wait": c.get("wait"),
                    "keep_on_end": c.get("keep_on_end"),
                })
        for c in rec["run_scripts"]:
            target = (c.get("script") or {}).get("name")
            if target:
                run_script_targets[target] += 1

    unresolved_da_refs = sorted(k for k, v in by_da.items() if not v["exists"])
    check("scripts.all_path_anim_refs_resolve", len(unresolved_da_refs), 0, detail=str(unresolved_da_refs))
    for bucket in by_da.values():
        bucket["references"].sort(key=lambda r: (r["script"], r["command"]))
        bucket["reference_count"] = sum(r["count"] for r in bucket["references"])
        bucket["script_count"] = len({r["script"] for r in bucket["references"]})
    for bucket in by_tag.values():
        bucket["references"].sort(key=lambda r: (r["script"], r["command"]))
        bucket["reference_count"] = sum(r["count"] for r in bucket["references"])
        bucket["script_count"] = len({r["script"] for r in bucket["references"]})
    fam_kind_summary = {
        kind: {"total": sum(cnt.values()), "path": cnt.get("path", 0), "tag": cnt.get("tag", 0)}
        for kind, cnt in sorted(fam_ref_kind_counts.items())
    }
    check("scripts.path_refs_total", sum(v["path"] for v in fam_kind_summary.values()), 388)
    check("scripts.tag_refs_total", sum(v["tag"] for v in fam_kind_summary.values()), 26)
    check("scripts.tag_refs_namespace",
          all(t.startswith("Bacchus.Anim.Fam.MainGame.") for t in by_tag), True)
    check("scripts.tag_refs_count", len(by_tag), 16)

    # Relevant script selection for per-script records.
    relevant_names = []
    for sname, holder in scripts_full.items():
        rec = holder["rec"]
        has_fam = bool(rec["fam_commands"]) or any(m.get("is_fam_movie") for m in rec["movie_commands"])
        if (
            rec["is_fam_anim_script"]
            or rec["is_event_010_script"]
            or sname == cutin_name
            or sname == "CS_Battle_FamRule_Suggest"
            or rec["referenced_by_anim_da"]
            or has_fam
        ):
            relevant_names.append(sname)
    relevant_names.sort()
    relevant_scripts = {n: scripts_full[n]["rec"] for n in relevant_names}
    check("scripts.relevant_count", len(relevant_names) >= 39, True, detail=f"{len(relevant_names)} relevant scripts")

    # Unresolved RunScript targets: resolved in b17 as absent/dead references.
    run_script_targets_unresolved = sorted(t for t in run_script_targets if t not in scripts_full)
    check("scripts.run_script_targets_unresolved", run_script_targets_unresolved, ["CS_EVENT_060_00"])
    se_usage_flat = {}
    for name, e in sorted(se_usage.items()):
        se_usage_flat[name] = {
            "count": e["count"],
            "scripts": [{"script": s, "export_indices": sorted(ix)} for s, ix in sorted(e["scripts"].items())],
        }
    movie_usage_flat = {k: sorted(v, key=lambda x: (x["script"], x["export_index"])) for k, v in sorted(movie_usage.items())}

    check("scripts.fam_movie_refs_present", "T_FAM_RULE_CUTIN" in movie_usage_flat, True)

    summary = {
        "event_script_assets": len(events_dump["assets"]),
        "script_asset_count": len(scripts_full),
        "relevant_script_count": len(relevant_names),
        "relevant_scripts": relevant_names,
        "command_export_total": sum(command_class_totals.values()),
        "command_export_total_definition": (
            "Count of all non-top-level exports in the 126 extracted CBS_ScriptAsset packages whose class name "
            "contains 'Command' (CBS_Command_* and BCS_ChobiCommand_*), including flow/comment/weight/case "
            "nodes as well as gameplay commands. This is a raw export count, not a count of distinct gameplay actions."
        ),
        "command_class_totals": dict(sorted(command_class_totals.items())),
        "fam_command_totals": {cls: command_class_totals.get(cls, 0) for cls in sorted(expected_fam_totals)},
        "fam_ref_totals_by_kind": fam_kind_summary,
        "path_ref_unique_das": len(by_da),
        "named_tag_refs": len(by_tag),
        "tag_refs": sorted(by_tag.keys()),
        "playse_total": total_playse,
        "distinct_playse_names": len(se_usage_flat),
        "movie_command_total": command_class_totals.get("BCS_ChobiCommand_PlayFullscreenMovie", 0),
        "movie_usage_names": sorted(movie_usage_flat.keys()),
        "run_script_targets": dict(sorted(run_script_targets.items())),
        "run_script_targets_unresolved": run_script_targets_unresolved,
        "run_script_targets_unresolved_details": {
            "CS_EVENT_060_00": {
                "status": "resolved_absent_dead_reference",
                "iostore_package_matches": 0,
                "iostore_record_count": 4201,
                "pak_data_row_matches": 0,
                "pak_data_row_count": 4633,
                "decoded_script_asset_matches": 0,
                "decoded_script_asset_count": len(scripts_full),
                "only_dangling_reference": {
                    "asset": "/Game/Bacchus/EventScript/Search/CS_Serach_ConfirmFinishSearch",
                    "export_index": 44,
                    "export_class": "CBS_Command_RunScript",
                    "parent_case_export_index": 20,
                    "script_path": "/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00.CS_EVENT_060_00",
                },
                "sibling_exists": "/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_01",
                "sibling_referenced_by": "CS_EVENT_070_00 export 43 (CBS_Command_RunScript)",
                "evidence": "tools/gameplay/fam_b17_probe.py:probe_cs_event_060_00 over analysis/iostore/packages.jsonl (4,201 records: 4,179 uasset + 22 umap), analysis/pak/pak_entries.tsv (4,633 data rows) and analysis/gameplay/event_scripts_decoded.json (126 assets).",
            },
        },
        "cutin_tree_node_count": len(cutin_nodes),
        "cutin_script": cutin_name,
        "notes": [
            "PlayFamAnim / PlaySearchFamAnim / PlayFamAnimNoVoice / PlayFamAnimKeepCamera / PreloadFamAnim target either a direct DA path (anim_kind=path) or a GameplayTag (anim_kind=tag) resolved through CT_MovieSource_Fam_V3.",
            "All direct DA path references in the 126 EventScript scripts resolve to the 72 DA_FamAnim_* assets; tag references use the Bacchus.Anim.Fam.MainGame.* namespace.",
            "CS_FamAnim_Drink_* scripts only RunScript (CS_Battle_Drink_High/Low) and Wait seconds; CS_FamAnim_Win_00 plays CameraShake + PlaySE(FamPunch) and waits; CS_Battle_FamRule_CutIn contains the full FamRule trick cut-in flow.",
            "Resolved (b17): CS_EVENT_060_00 is absent from the full cooked package inventory (0/4,201 IoStore packages, 0/4,633 pak data rows, 0/126 decoded scripts); it is a dead reference from CS_Serach_ConfirmFinishSearch export 44 only. CS_EVENT_060_01 exists and is referenced by CS_EVENT_070_00 export 43.",
            "Resolved (b17): CS_Battle_FamRule_CutIn condition polarity is confirmed from native constructor defaults: entry FamTrickCutIn (Op=Equal, Value=None) plays the T_FAM_RULE_CUTIN movie when there is no trick and runs the switch/PlayFamTrickCutIn flow for non-None tricks; trailing FamTableLevel (Op=Equal, serialized Value=4) plays DA_FamAnim_Idle_C_06_Loop when current table level == 4.",
        ],
    }
    return {
        "summary": summary,
        "scripts": relevant_scripts,
        "all_script_names": sorted(scripts_full.keys()),
        "by_da_path": dict(sorted(by_da.items())),
        "by_tag": dict(sorted(by_tag.items())),
        "se_usage_by_name": se_usage_flat,
        "movie_usage": movie_usage_flat,
        "cutin_script": scripts_full[cutin_name]["rec"],
        "cutin_semantics": cutin_sem,
        "cutin_tree_node_count": len(cutin_nodes),
        "run_script_targets_unresolved": run_script_targets_unresolved,
    }

# ---------------------------------------------------------------------------
# 10. Fam trick / skill-item data and cut-in sequence map
# ---------------------------------------------------------------------------


def _string_table(v):
    if not isinstance(v, dict):
        return None
    return {"table": v.get("table"), "key": v.get("key")}


def _short_or_none(v):
    if v is None or v == "None":
        return None
    return short_ref(v)


def build_trick(trick_assets: list[dict], flipbooks: dict, scripts: dict) -> dict:
    by_basename = {a["file"].rsplit("/", 1)[-1]: a for a in trick_assets}

    # DA_FamTrickCutIn -> flipbook map.
    cutin_asset = by_basename["DA_FamTrickCutIn.uasset"]
    cutin_top = next(e for e in cutin_asset["exports"] if e.get("is_top_level") and e.get("class") == "BCS_FamTrickCutInDataAsset")
    cutin_props = props_of(cutin_top)
    cutin_entries = (cutin_props.get("Flipbooks") or {}).get("entries", [])
    trick_map = []
    for entry in cutin_entries:
        raw_key = entry.get("key")
        enum_key = strip_enum(raw_key)
        raw_val = entry.get("value")
        path = ref_path(raw_val) or (parse_ref(raw_val) or {}).get("package_path") or raw_val
        name = asset_name_from_path(path)
        fb = flipbooks["by_name"].get(name)
        seq_key = name.replace("PF_FAM_TRICK_", "", 1) if name else None
        seq = flipbooks["trick_sequences"].get(seq_key)
        trick_map.append({
            "enum_key": enum_key,
            "enum_key_raw": raw_key,
            "flipbook": name,
            "flipbook_path": path,
            "resolves": fb is not None,
            "num_frames": fb["num_frames"] if fb else None,
            "fps": fb["fps"] if fb else None,
            "duration_seconds": fb["duration_seconds"] if fb else None,
            "unique_sprite_count": fb["unique_sprite_count"] if fb else None,
            "runs": seq["runs"] if seq else None,
        })
    check("trick.cutin_table_entries", len(trick_map), 9)
    check("trick.cutin_table_keys", [e["enum_key"] for e in trick_map],
          ["Bottle", "Rule", "Card", "BottleBottle", "BottleRule", "BottleCard", "RuleRule", "RuleCard", "CardCard"])
    check("trick.cutin_table_all_resolve", all(e["resolves"] for e in trick_map), True)
    expected_trick_flipbooks = sorted([
        "PF_FAM_TRICK_TYPE-BOTTLE", "PF_FAM_TRICK_TYPE-RULE", "PF_FAM_TRICK_TYPE-CARD",
        "PF_FAM_TRICK_TYPE-BOTTLE-BOTTLE", "PF_FAM_TRICK_TYPE-BOTTLE-RULE", "PF_FAM_TRICK_TYPE-BOTTLE-CARD",
        "PF_FAM_TRICK_TYPE-RULE-RULE", "PF_FAM_TRICK_TYPE-RULE-CARD", "PF_FAM_TRICK_TYPE-CARD-CARD",
    ])
    check("trick.cutin_flipbook_names_match_sequences",
          sorted(e["flipbook"] for e in trick_map), expected_trick_flipbooks)
    # Map flipbook name -> enum key for sequence join.
    for e in trick_map:
        e["is_double"] = e["enum_key"] in ("BottleBottle", "BottleRule", "BottleCard", "RuleRule", "RuleCard", "CardCard")

    # Skill items.
    skill_items = []
    effect_classes = collections.Counter()
    unresolved_effects = []
    for fname in sorted(by_basename):
        if not re.match(r"^DA_FamSkillItem_\d{4}\.uasset$", fname):
            continue
        asset = by_basename[fname]
        top = next(e for e in asset["exports"] if e.get("is_top_level") and e.get("class") == "BCS_FamSkillItemDataAsset")
        props = props_of(top)
        effects_by_name = {e["name"]: e for e in asset["exports"] if not e.get("is_top_level")}
        cat_raw = props.get("CutInCategory")
        cutin_cat = strip_enum(cat_raw) if cat_raw not in (None, "None") else None
        if cutin_cat == "None":
            cutin_cat = None
        skill_entries = []
        for se in (props.get("SkillDataMap") or {}).get("entries", []):
            v = se.get("value") or {}
            ranks = []
            for re_entry in (v.get("RankDataMap") or {}).get("entries", []):
                rv = re_entry.get("value") or {}
                effs = []
                for ref in (rv.get("SkillEffects") or {}).get("items", []):
                    pr = parse_ref(ref)
                    ename = pr["subobject_name"] if pr and pr["subobject_name"] else (pr["object_name"] if pr else short_ref(ref))
                    ex = effects_by_name.get(ename)
                    ep = props_of(ex) if ex else {}
                    eff_cls_raw = ep.get("FamAbilityClass")
                    if not ep:
                        unresolved_effects.append({"item": top["name"], "effect": ename or ref})
                    effs.append({
                        "effect_export": ename,
                        "export_class": ex.get("class") if ex else None,
                        "resolves": ex is not None,
                        "fam_ability_class": short_ref(eff_cls_raw) if eff_cls_raw else None,
                        "fam_ability_class_raw": eff_cls_raw,
                        "event_magnitude": ep.get("EventMagnitude"),
                    })
                ranks.append({
                    "rank": re_entry.get("key"),
                    "skill_description_main": _string_table(rv.get("SkillDescriptionMain")),
                    "effects": effs,
                })
            skill_entries.append({
                "skill_type": strip_enum(se.get("key")),
                "skill_type_raw": se.get("key"),
                "icons": [short_ref(x) for x in ((v.get("Icons") or {}).get("items", []))],
                "skill_name": _string_table(v.get("SkillName")),
                "force_move_to_select_glass": v.get("bForceMoveToSelectGlass"),
                "ranks": ranks,
                "skill_video": _short_or_none(v.get("SkillVideo")),
                "skill_script": _short_or_none(v.get("SkillScript")),
                "reaction_script": _short_or_none(v.get("ReactionScript")),
                "after_cheer_script": _short_or_none(v.get("AfterCheerScript")),
            })
        rec = {
            "name": top["name"],
            "package_path": file_to_package(asset["file"]),
            "source_file": asset["file"],
            "skill_item_id": props.get("SkillItemID"),
            "cutin_category": cutin_cat,
            "cutin_category_raw": cat_raw,
            "item_name": _string_table(props.get("ItemName")),
            "icon": short_ref(props.get("Icon")) if props.get("Icon") else None,
            "skills": skill_entries,
        }
        skill_items.append(rec)
        for sk in skill_entries:
            for rk in sk["ranks"]:
                for ef in rk["effects"]:
                    if ef["fam_ability_class"]:
                        effect_classes[ef["fam_ability_class"]] += 1
    skill_items.sort(key=lambda r: r["skill_item_id"])
    check("trick.skill_item_count", len(skill_items), 19)
    check("trick.skill_item_ids", [r["skill_item_id"] for r in skill_items], list(range(1, 20)))
    check("trick.skill_effects_all_resolve", len(unresolved_effects), 0, detail=str(unresolved_effects[:3]))
    by_cat = collections.defaultdict(list)
    for r in skill_items:
        by_cat[r["cutin_category"] or "None"].append(r["skill_item_id"])
    by_cat = {k: sorted(v) for k, v in sorted(by_cat.items())}
    check("trick.skill_categories", by_cat,
          {"Bottle": [3, 4, 6, 8, 11], "Card": [7, 9, 12, 15, 16], "None": [5, 10, 18], "Rule": [1, 2, 13, 14, 17, 19]})
    all_effect_records = []
    for r in skill_items:
        for sk in r["skills"]:
            for rk in sk["ranks"]:
                for ef in rk["effects"]:
                    all_effect_records.append({
                        "skill_item_id": r["skill_item_id"],
                        "cutin_category": r["cutin_category"],
                        "rank": rk["rank"],
                        "fam_ability_class": ef["fam_ability_class"],
                        "event_magnitude": ef["event_magnitude"],
                    })
    items_with_effects = sorted({e["skill_item_id"] for e in all_effect_records})
    items_without_effects = sorted(set(range(1, 20)) - set(items_with_effects))
    check("trick.effect_records_total", len(all_effect_records), 20)
    check("trick.items_with_effects_count", len(items_with_effects), 18)
    check("trick.items_without_effects", items_without_effects, [10])
    check("trick.multi_effect_items", sorted(
        {e["skill_item_id"] for e in all_effect_records
         if sum(1 for x in all_effect_records if x["skill_item_id"] == e["skill_item_id"]) > 1}
    ), [1, 2])

    # Deck template.
    deck_asset = by_basename["DA_FamSkillItem_Deck.uasset"]
    deck_top = next(e for e in deck_asset["exports"] if e.get("is_top_level") and e.get("class") == "BCS_SkillItemDeckDataAsset")
    deck_items = (props_of(deck_top).get("DeckItems") or {}).get("items", [])
    populated = sum(1 for it in deck_items if it.get("SkillItemDataAsset") not in (None, "None"))
    deck = {
        "name": deck_top["name"],
        "package_path": file_to_package(deck_asset["file"]),
        "slot_count": len(deck_items),
        "populated_slot_count": populated,
        "slots": [
            {"index": i, "skill_item_data_asset": it.get("SkillItemDataAsset"), "need_round_count": it.get("NeedRoundCount")}
            for i, it in enumerate(deck_items)
        ],
        "note": "Cooked template deck has 20 empty slots (SkillItemDataAsset=None) at build time; runtime deck contents are populated by gameplay code / save data, not this asset.",
    }
    check("trick.deck_slots", deck["slot_count"], 20)
    check("trick.deck_populated", populated, 0)

    # Localisation table keys (text itself is intentionally not copied).
    loc_asset = by_basename["DA_LocalizeTextData_FamRule.uasset"]
    loc_top = next(e for e in loc_asset["exports"] if e.get("is_top_level"))
    loc_props = props_of(loc_top)
    languages = list((loc_props.get("Languages") or {}).get("items", []))
    loc_entries = (loc_props.get("LocalizeTexts") or {}).get("items", [])
    loc_keys = [x.get("Key") for x in loc_entries]
    needed_keys = set()
    for r in skill_items:
        if r["item_name"] and r["item_name"].get("key"):
            needed_keys.add(r["item_name"]["key"])
        for sk in r["skills"]:
            if sk["skill_name"] and sk["skill_name"].get("key"):
                needed_keys.add(sk["skill_name"]["key"])
            for rk in sk["ranks"]:
                d = rk.get("skill_description_main") or {}
                if d.get("key"):
                    needed_keys.add(d["key"])
    missing_loc = sorted(k for k in needed_keys if k not in set(loc_keys))
    check("trick.localize_languages", len(languages), 15)
    check("trick.localize_text_count", len(loc_entries), 38)
    check("trick.localize_missing_skill_keys_observed", missing_loc,
          ["SYS_01RUL_10_00", "SYS_01RUL_10_01"],
          detail="item 10 references SYS_01RUL_10_* while table carries SYS_01RUL_PV_*; recorded as an observed content gap")
    localize = {
        "asset": loc_top["name"],
        "package_path": file_to_package(loc_asset["file"]),
        "asset_class": loc_top.get("class"),
        "languages": languages,
        "language_count": len(languages),
        "key_count": len(loc_keys),
        "keys": sorted(loc_keys),
        "skill_referenced_key_count": len(needed_keys),
        "missing_skill_keys": missing_loc,
        "note": "Only language codes, key names and counts are recorded; translated strings are intentionally omitted from this derived manifest.",
        "missing_skill_keys_note": "DA_FamSkillItem_0010 references SYS_01RUL_10_00/SYS_01RUL_10_01 but the table ships SYS_01RUL_PV_00/SYS_01RUL_PV_01 and no SYS_01RUL_10_* entries; all other 18 items have both keys present.",
    }

    # Other selected trick-area assets.
    other_assets = []
    for asset in sorted(trick_assets, key=lambda a: a["file"]):
        tops = [e for e in asset["exports"] if e.get("is_top_level")]
        pc = primary_class(asset)
        fname = asset["file"].rsplit("/", 1)[-1]
        if fname in ("DA_FamTrickCutIn.uasset", "DA_FamSkillItem_Deck.uasset", "DA_LocalizeTextData_FamRule.uasset"):
            continue
        if re.match(r"^DA_FamSkillItem_\d{4}\.uasset$", fname):
            continue
        other_assets.append({
            "name": fname[: -len(".uasset")],
            "package_path": file_to_package(asset["file"]),
            "primary_class": pc,
            "top_level_exports": [
                {"name": e["name"], "class": e.get("class")}
                for e in sorted(tops, key=lambda x: x.get("export_index", 0))
            ],
            "all_top_classes": sorted({e.get("class") for e in tops if e.get("class")}),
        })
    check("trick.other_assets_count", len(other_assets), 7,
          detail="3 UI widgets + 4 skill-effect Blueprint/GA packages")
    check("trick.other_asset_names", [a["name"] for a in other_assets], [
        "WB_MainGame_CurrentFamRule", "WB_MainGame_FamTrickHelpDialog", "WB_MainGame_SuggestFamRule",
        "GA_FamSkillEffect_ReverseGlassSelect", "GA_FamSkillEffect_ZeroTP",
        "BP_FamSkillEffect_ForceZeroCheerTP", "BP_SkillEffect_CancelFamSkill",
    ])

    cutin_sem = scripts["cutin_semantics"]
    cutin_script_rec = scripts["scripts"].get("CS_Battle_FamRule_CutIn") or {}
    suggest_rec = scripts["scripts"].get("CS_Battle_FamRule_Suggest") or {}
    try:
        suggest_preload = [c for c in suggest_rec.get("fam_commands", []) if c.get("kind") == "preload_fam_trick_cutin"]
    except Exception:
        suggest_preload = []
    cutin_flow = {
        "script": "CS_Battle_FamRule_CutIn",
        "package_path": "/Game/Bacchus/EventScript/Battle/CS_Battle_FamRule_CutIn",
        "entry_wait_seconds": 0.33,
        "entry_wait_check": "Wait 0.33 s is the only Wait command in the cut-in tree; CS_Battle_FamRule_CutIn top-level command order is validated by the generator.",
        "branch_condition": "BCS_ChobiCondition_FamTrickCutIn (entry If serializes no properties; native ctor defaults Op=ECBS_CompareOp::Equal (0), Value=EBCS_FamTrickCutIn::None (0), bNegate=false -> predicate computed_trick == None)",
        "then_branch_fullscreen_movie": cutin_sem["fullscreen_movies"],
        "else_branch_trick_cutin": cutin_sem["trick_cutin_tables"],
        "branch_note": "Resolved (b17): the entry If on BCS_ChobiCondition_FamTrickCutIn serializes no Op/Value properties, so it uses the native constructor defaults Op=Equal (byte +0x38=0), Value=EBCS_FamTrickCutIn::None (byte +0x39=0), bNegate=false (verified in the shipping executable by tools/gameplay/fam_b17_probe.py). Evaluating computed EBCS_FamTrickCutIn == None gives true when there is no trick, so ThenCommands plays the fullscreen movie T_FAM_RULE_CUTIN and ElseCommands runs the switch (Bottle/Rule/Card SE) then PlayFamTrickCutIn DA_FamTrickCutIn for a non-None trick (Bottle=1..CardCard=9).",
        "switch_cases": cutin_sem["switch_cases"],
        "single_sounds": cutin_sem["single_sounds"],
        "combo": cutin_sem["combo"],
        "trailing_fam_table_level_if": cutin_sem["trailing_fam_table_level_if"],
        "condition_semantics_note": cutin_sem["condition_semantics_note"],
        "suggest_preload_commands": suggest_preload,
    }
    summary = {
        "cutin_table": {
            "asset": "/Game/Bacchus/Gameplay/MainGame/SkillItem/FamSkill/DA_FamTrickCutIn",
            "entry_count": len(trick_map),
            "single_keys": [e["enum_key"] for e in trick_map if not e["is_double"]],
            "double_keys": [e["enum_key"] for e in trick_map if e["is_double"]],
            "all_9_flipbooks": "42 frames, 24 fps, 1.75 s each; 11 unique sprites across the shared trick sprite pool",
        },
        "skill_items": {
            "count": len(skill_items),
            "by_cutin_category": by_cat,
            "ability_classes": dict(sorted(effect_classes.items())),
            "effect_records": len(all_effect_records),
            "items_with_effects": items_with_effects,
            "items_without_effects": items_without_effects,
            "multi_effect_items": [1, 2],
        },
        "flow_summary": {
            "entry": "Wait 0.33 s -> If FamTrickCutIn (native defaults Op=Equal, Value=None -> computed_trick == None): ThenCommands plays fullscreen movie T_FAM_RULE_CUTIN (chroma key, non-waiting) over the scene when no trick is active; ElseCommands (non-None trick) runs the Bottle/Rule/Card SE switch then plays the in-scene DA_FamTrickCutIn flipbook cut-in.",
            "single_trick_sounds": cutin_sem["single_sounds"],
            "double_trick_sounds": {
                "combo1": cutin_sem["combo"].get("else_sound"),
                "combo2": cutin_sem["combo"].get("then_sound"),
                "threshold_condition": cutin_sem["combo"].get("condition"),
                "threshold_semantics": "Explicit ECBS_CompareOp::GreaterOrEqual with Value 4 on BCS_ChobiCondition_FamTableLevel in the default switch case.",
            },
            "post_cutin_idle_loop": cutin_sem.get("trailing_fam_table_level_if"),
            "post_cutin_condition_note": "Resolved (b17): trailing root If serializes BCS_ChobiCondition_FamTableLevel Value=4 with no Op; native ctor default Op=ECBS_CompareOp::Equal (byte +0x38=0) makes the predicate current table level == 4, then-playing DA_FamAnim_Idle_C_06_Loop (wait=false). Verified in the shipping executable by tools/gameplay/fam_b17_probe.py (ctor 0x144d916e0, evaluator 0x144d91720 -> comparator 0x14448d300).",
        },
        "notes": [
            "DA_FamTrickCutIn maps 9 EBCS_FamTrickCutIn enum keys to 9 PF_FAM_TRICK_* flipbooks; each flipbook is 42 keyframes at 24 fps (1.75 s).",
            "19 DA_FamSkillItem_* assets carry SkillItemID 1..19, a localisation key, icon, skill type ActiveSkill and one RankDataMap rank with SkillDescriptionMain. 18 items reference Fam ability effects (20 effect records total; only items 1 and 2 have two effects each); item 10 has no SkillEffects, its SYS_01RUL_10_* localisation keys are absent from DA_LocalizeTextData_FamRule (which carries SYS_01RUL_PV_00/PV_01 instead), and its CutInCategory is None.",
            "CutInCategory splits items into Bottle (5), Card (5), Rule (6) and None (3 items do not trigger a trick cut-in category).",
            "The cut-in script selects single SE by FamTrickCutIn enum (Bottle/Rule/Card); the default switch case uses explicit FamTableLevel GreaterOrEqual 4 to choose FemmeTrick_Combo2 vs FemmeTrick_Combo1.",
            "Resolved (b17): entry If FamTrickCutIn serializes no Op/Value and uses native ctor defaults Op=Equal, Value=None -> predicate computed_trick == None; ThenCommands (T_FAM_RULE_CUTIN movie) is the no-trick branch and ElseCommands (switch + PlayFamTrickCutIn) is the non-None trick branch.",
            "Resolved (b17): trailing root If FamTableLevel serializes Value=4 with no Op; native ctor default Op=Equal gives predicate current table level == 4 and then plays DA_FamAnim_Idle_C_06_Loop. DA_FamSkillItem_Deck runtime composition remains unresolved (asset has 20 empty slots).",
        ],
    }
    return {
        "summary": summary,
        "cutin_table": trick_map,
        "skill_items": skill_items,
        "skill_effects": all_effect_records,
        "deck": deck,
        "localize": localize,
        "other_assets": other_assets,
        "cutin_flow": cutin_flow,
    }


# ---------------------------------------------------------------------------
# 11. Fam audio banks (SE + Voice SoundWaves)
# ---------------------------------------------------------------------------


def build_audio(audio_dump: dict, scripts: dict) -> dict:
    waves = []
    se_usage = scripts["se_usage_by_name"]
    for asset in sorted(audio_dump["assets"], key=lambda a: a["file"]):
        top = next(e for e in asset["exports"] if e.get("is_top_level") and e.get("class") == "SoundWave")
        props = props_of(top)
        pkg = file_to_package(asset["file"])
        folder = "SE" if "/Audio/SE/" in pkg else ("Voice" if "/Audio/Voice/" in pkg else "other")
        usage = se_usage.get(top["name"])
        rec = {
            "name": top["name"],
            "package_path": pkg,
            "source_file": asset["file"],
            "folder": folder,
            "duration_seconds": props.get("Duration"),
            "total_samples": props.get("TotalSamples"),
            "sample_rate": props.get("SampleRate"),
            "channels": props.get("NumChannels"),
            "sound_class": short_ref(props.get("SoundClassObject")) if props.get("SoundClassObject") else None,
            "playse_reference_count": usage["count"] if usage else 0,
            "playse_scripts": usage["scripts"] if usage else [],
        }
        waves.append(rec)
    waves.sort(key=lambda w: (w["folder"], w["name"]))
    check("audio.total", len(waves), 52)
    check("audio.folders", dict(sorted(collections.Counter(w["folder"] for w in waves).items())),
          {"SE": 15, "Voice": 37})
    check("audio.all_48k", all(w["sample_rate"] == 48000 for w in waves), True)
    se = [w for w in waves if w["folder"] == "SE"]
    voice = [w for w in waves if w["folder"] == "Voice"]
    check("audio.se_count", len(se), 15)
    check("audio.voice_count", len(voice), 37)
    check("audio.se_stereo", all(w["channels"] == 2 for w in se), True)
    check("audio.voice_mono", all(w["channels"] == 1 for w in voice), True)
    se_referenced = sorted(w["name"] for w in se if w["playse_reference_count"] > 0)
    return {
        "summary": {
            "total": len(waves),
            "folders": {"SE": len(se), "Voice": len(voice)},
            "sample_rates": dict(sorted(collections.Counter(str(w["sample_rate"]) for w in waves).items())),
            "channels": dict(sorted(collections.Counter(w["channels"] for w in waves).items())),
            "channels_by_folder": {
                "SE": dict(sorted(collections.Counter(str(w["channels"]) for w in se).items())),
                "Voice": dict(sorted(collections.Counter(str(w["channels"]) for w in voice).items())),
            },
            "sound_classes": dict(sorted(collections.Counter(str(w["sound_class"]) for w in waves).items())),
            "se_total_duration_seconds": round(sum(w["duration_seconds"] or 0 for w in se), 6),
            "voice_total_duration_seconds": round(sum(w["duration_seconds"] or 0 for w in voice), 6),
            "se_referenced_by_scripts": se_referenced,
            "se_not_directly_referenced_by_playse": sorted(w["name"] for w in se if not w["playse_reference_count"]),
            "voice_directly_referenced_by_playse": sorted(w["name"] for w in voice if w["playse_reference_count"] > 0),
            "notes": [
                "52 SoundWave metadata assets at 48 kHz: 15 stereo SE under Bacchus/Audio/SE and 37 mono Voice under Bacchus/Audio/Voice.",
                "Sizes shown are metadata durations from the SoundWave assets, not decoded audio payload lengths. Raw .wem/.wav payloads were not extracted or committed (task scope is metadata/inventory).",
                "Voice clips are named BATTLE_CHEERS_PHASE*/BATTLE_D-HIGH_PHASE*/BATTLE_D-LOW_PHASE* and are triggered through the dialogue/voice system rather than direct BCS_ChobiCommand_PlaySE in EventScript.",
                "Resolved (b17): 13/15 Fam SE waves are directly referenced by EventScript PlaySE (CloseFamDoor, Drinking, FamPunch, FemmeTrick_Bottle/Card/Combo1/Combo2/Rule, KeyPuke, LEVEL4_OVERKILL_PUKE_SE, OpenFamDoor, PaperPuke, SealFemme); 2 SE waves (CheersReaction, DrinkingReaction) have no direct PlaySE; 0/37 Voice waves are referenced by PlaySE. EventScripts carry 74 distinct PlaySE names; the other 61 names refer to non-Fam sound assets outside this 52-wave set.",
            ],
        },
        "waves": waves,
    }

# ---------------------------------------------------------------------------
# 12. Playback architecture (BP_BT0000, media player, materials, event script)
# ---------------------------------------------------------------------------

def build_playback(main_assets: list[dict], das: dict, flipbooks: dict, mouth: dict, choosers: dict, repo: Path) -> dict:
    by_file = {a["file"]: a for a in main_assets}

    def asset_by_basename(basename):
        for f, a in by_file.items():
            if f.rsplit("/", 1)[-1] == basename:
                return a
        return None

    bt_asset = asset_by_basename("BP_BT0000.uasset")
    check("playback.bp_bt0000_present", bt_asset is not None, True)
    bt_exports = bt_asset["exports"]
    bt_by_name = {}
    for e in bt_exports:
        # Prefer top-level class export when names collide with a component.
        if e["name"] not in bt_by_name or e.get("is_top_level"):
            bt_by_name[e["name"]] = e
    components = []
    for e in bt_exports:
        cls = e.get("class") or ""
        if cls.endswith("Component") or cls == "BCS_MediaPlayerHandler":
            if e.get("is_top_level"):
                continue
            p = compact_props(e)
            components.append({
                "export_name": e["name"],
                "export_index": e.get("export_index"),
                "class": cls,
                "outer_index": e.get("outer_index"),
                "properties": p,
            })
    # Identify the generated component variables (outer = BlueprintGeneratedClass/default object).
    gen_components = {c["export_name"]: c for c in components}

    def find_comp(export_name):
        c = gen_components.get(export_name)
        return c

    def cprop(name, *keys, default=None):
        c = find_comp(name)
        if not c:
            return default
        cur = c["properties"]
        for k in keys:
            if not isinstance(cur, dict):
                return default
            cur = cur.get(k)
            if cur is None:
                return default
        return cur

    comp_summary = {
        "root": {
            "component": "PaperFlipbook_Root_GEN_VARIABLE",
            "class": find_comp("PaperFlipbook_Root_GEN_VARIABLE")["class"] if find_comp("PaperFlipbook_Root_GEN_VARIABLE") else None,
            "relative_location": cprop("PaperFlipbook_Root_GEN_VARIABLE", "RelativeLocation"),
            "relative_scale": cprop("PaperFlipbook_Root_GEN_VARIABLE", "RelativeScale3D"),
        },
        "flipbook_front": {
            "component": "PaperFlipbook_Front_GEN_VARIABLE",
            "class": find_comp("PaperFlipbook_Front_GEN_VARIABLE")["class"] if find_comp("PaperFlipbook_Front_GEN_VARIABLE") else None,
            "relative_rotation": cprop("PaperFlipbook_Front_GEN_VARIABLE", "RelativeRotation"),
            "relative_location": cprop("PaperFlipbook_Front_GEN_VARIABLE", "RelativeLocation"),
            "override_materials": cprop("PaperFlipbook_Front_GEN_VARIABLE", "OverrideMaterials"),
            "render_custom_depth": cprop("PaperFlipbook_Front_GEN_VARIABLE", "bRenderCustomDepth"),
            "custom_depth_stencil_write_mask": cprop("PaperFlipbook_Front_GEN_VARIABLE", "CustomDepthStencilWriteMask"),
            "custom_depth_stencil_value": cprop("PaperFlipbook_Front_GEN_VARIABLE", "CustomDepthStencilValue"),
            "visible": cprop("PaperFlipbook_Front_GEN_VARIABLE", "bVisible"),
            "collision": cprop("PaperFlipbook_Front_GEN_VARIABLE", "CollisionEnabled"),
        },
        "flipbook_back": {
            "component": "PaperFlipbook_Back_GEN_VARIABLE",
            "class": find_comp("PaperFlipbook_Back_GEN_VARIABLE")["class"] if find_comp("PaperFlipbook_Back_GEN_VARIABLE") else None,
            "relative_rotation": cprop("PaperFlipbook_Back_GEN_VARIABLE", "RelativeRotation"),
            "relative_location": cprop("PaperFlipbook_Back_GEN_VARIABLE", "RelativeLocation"),
            "override_materials": cprop("PaperFlipbook_Back_GEN_VARIABLE", "OverrideMaterials"),
            "render_custom_depth": cprop("PaperFlipbook_Back_GEN_VARIABLE", "bRenderCustomDepth"),
            "custom_depth_stencil_value": cprop("PaperFlipbook_Back_GEN_VARIABLE", "CustomDepthStencilValue"),
            "visible": cprop("PaperFlipbook_Back_GEN_VARIABLE", "bVisible"),
            "collision": cprop("PaperFlipbook_Back_GEN_VARIABLE", "CollisionEnabled"),
        },
        "movie_plane": {
            "component": "PlaneMovie_GEN_VARIABLE",
            "class": find_comp("PlaneMovie_GEN_VARIABLE")["class"] if find_comp("PlaneMovie_GEN_VARIABLE") else None,
            "static_mesh": cprop("PlaneMovie_GEN_VARIABLE", "StaticMesh"),
            "override_materials": cprop("PlaneMovie_GEN_VARIABLE", "OverrideMaterials"),
            "relative_location": cprop("PlaneMovie_GEN_VARIABLE", "RelativeLocation"),
            "relative_rotation": cprop("PlaneMovie_GEN_VARIABLE", "RelativeRotation"),
            "relative_scale": cprop("PlaneMovie_GEN_VARIABLE", "RelativeScale3D"),
            "render_custom_depth": cprop("PlaneMovie_GEN_VARIABLE", "bRenderCustomDepth"),
            "custom_depth_stencil_value": cprop("PlaneMovie_GEN_VARIABLE", "CustomDepthStencilValue"),
            "collision": cprop("PlaneMovie_GEN_VARIABLE", "CollisionEnabled"),
        },
        "paper_zd": {
            "component": "PaperZDAnimation",
            "class": find_comp("PaperZDAnimation")["class"] if find_comp("PaperZDAnimation") else None,
            "render_component_ref": cprop("PaperZDAnimation", "RenderComponentRef"),
        },
        "lip_sync": {
            "component": "FamLipSync",
            "class": find_comp("FamLipSync")["class"] if find_comp("FamLipSync") else None,
            "mouth_table": cprop("FamLipSync", "MouthTable"),
        },
        "drinker_status": {
            "component": "DrinkerStatus",
            "class": find_comp("DrinkerStatus")["class"] if find_comp("DrinkerStatus") else None,
            "properties": find_comp("DrinkerStatus")["properties"] if find_comp("DrinkerStatus") else {},
        },
        "media_handlers": [
            {
                "component": c["export_name"],
                "class": c["class"],
                "properties": c["properties"],
            }
            for c in components if "MediaPlayerHandler" in c["export_name"]
        ],
    }
    check("playback.root_component", comp_summary["root"]["class"] is not None, True)
    check("playback.front_component", comp_summary["flipbook_front"]["class"] == "PaperFlipbookComponent", True)
    check("playback.back_component", comp_summary["flipbook_back"]["class"] == "PaperFlipbookComponent", True)
    check("playback.movie_plane_component", comp_summary["movie_plane"]["class"] == "StaticMeshComponent", True)
    check("playback.media_handlers", len(comp_summary["media_handlers"]), 2)
    check("playback.lip_sync_mouth_table",
          short_ref((cprop("FamLipSync", "MouthTable") or {}).get("Asset") if isinstance(cprop("FamLipSync", "MouthTable"), dict) else cprop("FamLipSync", "MouthTable")),
          "DA_FamMouthTable")

    # Blueprint class/default metadata and functions.
    bp_defaults = {}
    for e in bt_exports:
        if e["name"] == "Default__BP_BT0000_C":
            bp_defaults = compact_props(e)
            break
    bp_class = next((e for e in bt_exports if e.get("is_top_level") and e.get("class") == "BlueprintGeneratedClass"), None)
    bp_functions = sorted(
        {
            e["name"] for e in bt_exports
            if e.get("class") == "Function" or (e.get("class") or "").endswith("Function")
        }
    )
    if not bp_functions:
        # Fall back to default object's function properties (dumper shape).
        bp_functions = sorted(k for k in bp_defaults.keys() if k not in ("ComponentTags",))
    scl = next((e for e in bt_exports if e.get("class") == "SimpleConstructionScript"), None)
    scs_nodes = []
    for e in bt_exports:
        cls = e.get("class") or ""
        if "SCS" in cls and "Node" in cls:
            scs_nodes.append({
                "export_name": e["name"],
                "class": cls,
                "properties": compact_props(e),
            })
    scs_nodes.sort(key=lambda c: c["export_name"])
    bp_meta = {
        "class_export": bp_class["name"] if bp_class else None,
        "package_path": "/Game/Bacchus/Gameplay/Character/Fam/BP_BT0000",
        "default_export_properties": bp_defaults,
        "function_names": bp_functions,
        "scs_node_count": len(scs_nodes),
        "scs_nodes": scs_nodes,
        "component_count": len(components),
        "components": sorted(
            [{"export_name": c["export_name"], "class": c["class"], "properties": c["properties"]} for c in components],
            key=lambda c: c["export_name"],
        ),
    }
    check("playback.bp_functions_include_play", any("Play" in f for f in bp_functions), True,
          detail=str(bp_functions))
    check("playback.bp_scs_node_count", len(scs_nodes) > 0, True)

    # Supporting gameplay assets.
    def top_export(basename, cls=None):
        a = asset_by_basename(basename)
        if a is None:
            return None, None
        for e in a["exports"]:
            if e.get("is_top_level") and (cls is None or e.get("class") == cls):
                return a, e
        return a, None

    _, init_da = top_export("Data_Initialize_Fam.uasset")
    _, select_alg = top_export("DA_Fam_SelectGrassAlgorithm.uasset")
    mp0_a, mp0 = top_export("MP_MainGame_Fam_00.uasset", "MediaPlayer")
    mp1_a, mp1 = top_export("MP_MainGame_Fam_01.uasset", "MediaPlayer")
    mt0_a, mt0 = top_export("MT_MainGame_Fam_00.uasset", "MediaTexture")
    mt1_a, mt1 = top_export("MT_MainGame_Fam_01.uasset", "MediaTexture")
    _, mi = top_export("MI_Fam_Movie.uasset", "MaterialInstanceConstant")
    check("playback.media_player_assets", all(x is not None for x in (mp0, mp1, mt0, mt1, mi, init_da)), True)

    def mp_rec(exp):
        if exp is None:
            return None
        p = compact_props(exp)
        return {
            "name": exp["name"],
            "properties": p,
            "play_on_open": p.get("PlayOnOpen"),
            "player_guid": p.get("PlayerGuid"),
        }

    def mt_rec(exp):
        if exp is None:
            return None
        p = compact_props(exp)
        return {"name": exp["name"], "properties": p, "media_player": p.get("MediaPlayer")}

    mi_props = compact_props(mi) if mi else {}
    media_player = {
        "media_players": [mp_rec(mp0), mp_rec(mp1)],
        "media_textures": [mt_rec(mt0), mt_rec(mt1)],
        "movie_material_instance": {
            "name": "MI_Fam_Movie",
            "package_path": "/Game/Bacchus/Art/Character/Fam/MI_Fam_Movie",
            "properties": mi_props,
            "parent": mi_props.get("Parent"),
            "scalar_parameters": mi_props.get("ScalarParameterValues"),
            "texture_parameters": mi_props.get("TextureParameterValues"),
            "static_switch_parameters": (
                ((mi_props.get("StaticParametersRuntime") or {}).get("StaticSwitchParameters")
                 if isinstance(mi_props.get("StaticParametersRuntime"), dict) else None)
            ),
            "referenced_default_textures": mi_props.get("ReferencedDefaultTextures"),
            "base_property_overrides": mi_props.get("BasePropertyOverrides"),
        },
        "drinker_data": {
            "name": init_da["name"] if init_da else None,
            "class": init_da.get("class") if init_da else None,
            "properties": compact_props(init_da) if init_da else {},
        },
        "bartender_select_glass_algorithm": {
            "name": select_alg["name"] if select_alg else None,
            "class": select_alg.get("class") if select_alg else None,
            "properties": compact_props(select_alg) if select_alg else {},
        },
        "material_notes": [
            "MI_Fam_Movie parents to BaseM_ChromaKey with static switch UseMouthOverlay=true, Masked blend mode, Unlit shading model and OpacityMaskClipValue 0.3333.",
            "PlaneMovie uses /Engine/BasicShapes/Plane rotated (Pitch 0, Yaw -90, Roll 90), scaled (2.816, 1.584, 5.28) at Z=170, overriding material MI_Fam_Movie with custom depth/stencil value 1.",
            "Front flipbook uses BaseM_SpriteMaterial_DisableDepthTest_CustomDepth with custom depth stencil write mask ERSM_1; Back flipbook uses MI_SpriteMaterialMask with custom depth value 1, giving the layered front/back read.",
            "Two MediaPlayer/MediaTexture pairs (MP/MT_MainGame_Fam_00/01) are held by the two BCS_MediaPlayerHandler components, allowing cross-fading/alternating movie playback.",
        ],
    }
    check("playback.movie_material_parent", media_player["movie_material_instance"]["parent"], "BaseM_ChromaKey")

    # DA_EventScript_FamAnim_Drink_Strong: one camera offset animation command.
    drink_script_a = asset_by_basename("DA_EventScript_FamAnim_Drink_Strong.uasset")
    drink_script = None
    if drink_script_a:
        non_top = [e for e in drink_script_a["exports"] if not e.get("is_top_level")]
        drink_script = {
            "name": next((e["name"] for e in drink_script_a["exports"] if e.get("is_top_level")), None),
            "package_path": file_to_package(drink_script_a["file"]),
            "commands": [
                {
                    "export_name": e["name"],
                    "class": e.get("class"),
                    "properties": compact_props(e),
                }
                for e in sorted(non_top, key=lambda x: x.get("export_index", 0))
            ],
        }
    check("playback.drink_script_commands", len(drink_script["commands"]) if drink_script else 0, 1)

    # Curve keys: use the extracted FRichCurveKey records from curves.json so
    # both CurveVector (FloatCurves) and CurveFloat (FloatCurve) assets are
    # fully captured (b17).
    curves_path = repo / "analysis" / "gameplay" / "extracted" / "data" / "curves.json"
    curves_doc = load_json(curves_path)
    check("playback.curve_source_assets", len(curves_doc.get("assets", [])), 6)
    curve_vectors = {}
    for asset in sorted(curves_doc.get("assets", []), key=lambda a: a["name"]):
        props = asset.get("properties") or {}
        if "FloatCurves" in props:
            prop_name = "FloatCurves"
        elif "FloatCurve" in props:
            prop_name = "FloatCurve"
        else:
            raise ValueError(f"curve asset {asset.get('name')} has neither FloatCurves nor FloatCurve")
        keys = (props.get(prop_name) or {}).get("Keys")
        if not isinstance(keys, list):
            raise ValueError(f"curve asset {asset.get('name')} property {prop_name} has no Keys list")
        curve_vectors[asset["name"]] = {
            "package_path": asset["asset"],
            "class": asset["className"],
            "curve_property": prop_name,
            "key_count": len(keys),
            "keys": keys,
        }
    expected_curve_names = sorted([
        "CurveVector_FamAnim_DrinkStrong",
        "CurveVector_FamAnim_Idle_C_01",
        "CurveVector_CameraOffset_Drink",
        "CurveFloat_WaitSelectedGlass_EmissivePlane",
        "CurveFloat_GlassMoveToCenter",
        "CurveFloat_WinItemDrop",
    ])
    check("playback.curve_assets_loaded", len(curve_vectors), 6, detail=str(sorted(curve_vectors.keys())))
    check("playback.curve_asset_names", sorted(curve_vectors.keys()), expected_curve_names)
    check("playback.curve_key_total", sum(v["key_count"] for v in curve_vectors.values()), 13)
    check("playback.curve_key_counts", {k: v["key_count"] for k, v in curve_vectors.items()}, {
        "CurveFloat_GlassMoveToCenter": 2,
        "CurveFloat_WaitSelectedGlass_EmissivePlane": 3,
        "CurveFloat_WinItemDrop": 2,
        "CurveVector_CameraOffset_Drink": 3,
        "CurveVector_FamAnim_DrinkStrong": 1,
        "CurveVector_FamAnim_Idle_C_01": 2,
    })
    check("playback.curve_properties", {k: v["curve_property"] for k, v in curve_vectors.items()}, {
        "CurveFloat_GlassMoveToCenter": "FloatCurve",
        "CurveFloat_WaitSelectedGlass_EmissivePlane": "FloatCurve",
        "CurveFloat_WinItemDrop": "FloatCurve",
        "CurveVector_CameraOffset_Drink": "FloatCurves",
        "CurveVector_FamAnim_DrinkStrong": "FloatCurves",
        "CurveVector_FamAnim_Idle_C_01": "FloatCurves",
    })

    # Animation object classes catalog across all DAs.
    obj_classes = {}
    for da in das["animations"]:
        for obj in da.get("animation_objects", []):
            cname = obj.get("class")
            slot = obj_classes.setdefault(cname, {"count": 0, "das": [], "sample_properties": obj.get("properties", {})})
            slot["count"] += 1
            slot["das"].append(da["name"])
    for v in obj_classes.values():
        v["das"] = sorted(v["das"])

    # Summary of how each phase is driven.
    phase_drivers = []
    for phase_key, g in das["summary"]["phases"].items():
        names = g["animations"]
        media_n = sum(1 for n in names if das["by_name"][n]["backend"] == "media")
        fb_n = sum(1 for n in names if das["by_name"][n]["backend"] == "flipbook")
        phase_drivers.append({
            "phase": g["phase"],
            "phase_key": phase_key,
            "count": g["count"],
            "media": media_n,
            "flipbook": fb_n,
            "animation_objects": sum(1 for n in names if das["by_name"][n]["animation_objects"]),
            "scripts": sorted({das["by_name"][n]["script"]["name"] for n in names if das["by_name"][n].get("script")}),
        })

    reconstruction_plan = [
        {
            "step": 1,
            "title": "Movie assets on PS4",
            "detail": "Use the 54 extracted Fam mp4s: transcode the 53 2560x1440 Main@L5.0 files to 1080p H.264 Main@L4.2 and remux T_FAM_RULE_CUTIN.mp4 with faststart. Render them on PlaneMovie via MI_Fam_Movie (BaseM_ChromaKey, masked, unlit) fed by MediaTexture MT_MainGame_Fam_00/01 and two MediaPlayer handlers.",
        },
        {
            "step": 2,
            "title": "Flipbook front/back display",
            "detail": "Decode the 30 PaperFlipbooks from compiled KeyFrames (15 character flipbooks totaling 328 frames, 9 trick flipbooks at 42 frames / 24 fps each, 6 EVENT_010 flipbooks totaling 58 frames; FramesPerSecond falls back to 15 fps on 6 flipbooks); drive PaperFlipbook_Front (custom-depth stencil material) and PaperFlipbook_Back (mask material) at 15/24 fps from each DA's FlipbookFront/FlipbookBack, honouring bLooping and bKeepLoaded.",
        },
        {
            "step": 3,
            "title": "Lip-sync mouth overlay",
            "detail": "When MI_Fam_Movie.UseMouthOverlay is set, sample DA_FamMouthTable per frame: select clip by current animation/standby, choose SmallOpen (A1) vs LargeOpen (A2) by open amount, apply FrameOffsetY and FrameVariants texture selection (only STANDBY_A_TYPEA_03 has variants V1/V2), and composite the 24 mouth textures over the main image at Image/Texture positions.",
        },
        {
            "step": 4,
            "title": "Chooser-driven animation selection",
            "detail": "Evaluate CT_MovieSource_Fam_V3 root tag column (All, InputInRowValue, exact=false) against the 17 GameplayTags to select direct DAs or a subtable; evaluate subtable rows (AlcoholCurrent, CurrentGameLevel ranges, bIsMultipleOfTenRound bool, Idle CurrentPhase) to pick the A/B/C variant DA or fallback. Demo table is the 14-row subset.",
        },
        {
            "step": 5,
            "title": "Animation object modifiers",
            "detail": "Apply BP_FamAnim_Offset_C Z offsets, BP_FamAnim_Timeline_C curve vectors, BP_FamAnim_DrinkStrong_C_C display transform (offset 0,-5,-12, scale 1.2, start 4.1 s, keep alive), BP_FamAnim_RunEventScript_C script, and DA_EventScript_FamAnim_Drink_Strong camera offset when their DA lists them.",
        },
        {
            "step": 6,
            "title": "Trick cut-in",
            "detail": "On the cut-in trigger run CS_Battle_FamRule_CutIn: after 0.33 s evaluate the entry If on BCS_ChobiCondition_FamTrickCutIn. It serializes no Op/Value, so native ctor defaults apply (Op=Equal, Value=None): computed_trick == None is true when no trick is active and ThenCommands plays the fullscreen T_FAM_RULE_CUTIN movie; for a non-None trick (Bottle=1..CardCard=9) ElseCommands switches on the enum to play FemmeTrick_Bottle/Rule/Card SE and then PlayFamTrickCutIn, which maps the enum key to its PF_FAM_TRICK_* flipbook via DA_FamTrickCutIn. The default switch case picks FemmeTrick_Combo2 when explicit FamTableLevel GreaterOrEqual 4 holds, else FemmeTrick_Combo1. A trailing root If serializes FamTableLevel Value=4 with no Op; native default Op=Equal makes it current table level == 4, then-playing DA_FamAnim_Idle_C_06_Loop (the media-backed loop asset, not a flipbook). Skill items 1..19 map to Bottle/Card/Rule/None and carry ability effect references.",
        },
        {
            "step": 7,
            "title": "EventScript command execution",
            "detail": "Execute the EventScript command trees in the relevant scripts: PlayFamAnim (path or tag), PlaySearchFamAnim (path/tag + optional HoldFirstFrame), PlayFamAnimNoVoice, PlayFamAnimKeepCamera (with player animation and optional script), PreloadFamAnim, PlayFamTrickCutIn/Preload, PlayFullscreenMovie, PlaySE, Wait, Dialogue, CameraShake, and RunScript; 388 path refs and 26 tag refs across the 126 scripts all resolve.",
        },
        {
            "step": 8,
            "title": "Audio",
            "detail": "Load the 15 SE and 37 Voice SoundWaves (48 kHz stereo) as raw audio resources; bind PlaySE names to SE waves, voice clips to dialogue/voice playback. Durations are in the manifest; PS4 audio path is Fedora/OpenAL-style or sceAudioOut via the clean-room runtime.",
        },
        {
            "step": 9,
            "title": "Acceptance checks",
            "detail": "Verify frames/seconds on hardware preview against each flipbook's compiled counts and fps; verify chooser rows return expected DAs for scripted test inputs; verify trick cut-in SE/movie/flipbook selection per enum; verify 54 movies decode on PS4 at 1080p L4.2 and T_FAM_RULE_CUTIN is faststart; verify mouth overlay positions and 24 textures; verify all 52 audio assets are present.",
        },
    ]

    return {
        "bp_bt0000": {
            "asset": "/Game/Bacchus/Gameplay/Character/Fam/BP_BT0000",
            "export_count": len(bt_exports),
            "components": comp_summary,
            "blueprint": bp_meta,
        },
        "media_player": media_player,
        "drink_strong_event_script": drink_script,
        "curve_vectors": dict(sorted(curve_vectors.items())),
        "animation_object_classes": dict(sorted((k or "None", v) for k, v in obj_classes.items())),
        "phase_drivers": phase_drivers,
        "reconstruction_plan": reconstruction_plan,
        "limitations": [
            "Blueprint function bodies/bytecode (BP_BT0000, GA_MainGame_*, animation object BPs, widgets) are not decompiled; condition defaults and predicates are confirmed from native C++ constructors/evaluators, but gameplay callers and Blueprint graph logic are inferred from serialized defaults, component graphs and SCS nodes.",
            "MediaPlayer/PaperZD/PaperFlipbook C++ runtime behavior lives in engine/plugin code and is inferred from serialized properties and observed references, not executed on a PS4.",
            "Chooser evaluation is implemented from serialized rows/column settings and GameplayTag containment semantics in tools/gameplay/fam_chooser_eval.py; it passes its 143 self-test vectors but is not executed by the Unreal runtime on PS4.",
            "Raw audio payloads are not included; only SoundWave metadata durations and EventScript PlaySE name references are reported, and Voice clip selection inside the dialogue/voice system is not decoded.",
            "Cooked template DA_FamSkillItem_Deck has 20 empty slots; runtime deck composition is not present in the asset and remains unresolved.",
            "Runtime inputs to the cut-in conditions (the computed EBCS_FamTrickCutIn value from up to two item categories and the current FamTableLevel) are identified from native evaluator helpers but not traced through every gameplay caller/save-data path.",
            "The CS_EVENT_060_00 RunScript target is absent from the full cooked Windows package set and is recorded as a dead reference; any editor-only or removed script content cannot be recovered from the shipping build.",
        ],
    }


# ---------------------------------------------------------------------------
# Assembly
# ---------------------------------------------------------------------------


def build_resolutions(packages: dict, movies: dict, das: dict, flipbooks: dict,
                      choosers: dict, scripts: dict, trick: dict, audio: dict,
                      playback: dict) -> dict:
    """Structured b17 resolutions of the b11 open questions and bindings."""
    anims = das["animations"]
    movie_by_source = {m["media_source"]: m for m in movies["movies"]}
    typeb = movie_by_source["T_FAM_STANDBY_A_TYPEB_01"]
    cutin_movie = movie_by_source["T_FAM_RULE_CUTIN"]
    media_groups = collections.defaultdict(list)
    for a in anims:
        med = a.get("media")
        if med:
            media_groups[med["source_name"]].append(a["name"])
    shared_groups = {k: sorted(v) for k, v in sorted(media_groups.items()) if len(v) > 1}
    check("resolutions.movie_media_groups_unique", len(media_groups), 53)
    check("resolutions.movie_media_groups_shared", len(shared_groups), 9)
    check("resolutions.cutin_movie_script_reference",
          [(r.get("script"), r.get("export_index")) for r in cutin_movie.get("script_references", [])],
          [("CS_Battle_FamRule_CutIn", 2)])
    check("resolutions.typeb_file_path", typeb["file_path"], "./Bacchus/Movie/Fam/T_FAM_STANDBY_A_TYPEB.mp4")
    check("resolutions.typeb_virtual_path_matches", typeb["virtual_path_matches_pak"], True)
    check("resolutions.typeb_stem_mismatch", typeb["filename_stem_matches_source_name"], False)
    check("resolutions.typeb_sha256", typeb["sha256"],
          "44ea0ca393b451ae0cc982f2d0420a8c4f545d6396858628ebbce03df7acbf39")
    check("resolutions.typeb_da", typeb["referenced_by_das"], ["DA_FamAnim_Idle_B_00"])
    check("resolutions.typeb_ucas_ref", (typeb.get("ucas_reference") or {}).get("media_source_ref"),
          "./Bacchus/Movie/Fam/T_FAM_STANDBY_A_TYPEB.mp4")

    flipbook_das = [a for a in anims if a.get("backend") == "flipbook"]
    fb_names = {fb["name"] for fb in flipbooks["flipbooks"]}
    fb_refs = {a["name"]: [a["flipbook"].get("front"), a["flipbook"].get("back")] for a in flipbook_das}
    referenced_fb = {n for pair in fb_refs.values() for n in pair}
    unused_fb = sorted(fb_names - referenced_fb)
    idle_c06 = next(a for a in anims if a["name"] == "DA_FamAnim_Idle_C_06_Loop")
    idle_c02 = next(a for a in anims if a["name"] == "DA_FamAnim_Idle_C_02")
    check("resolutions.idle_c_06_loop_backend", idle_c06["backend"], "media")
    check("resolutions.idle_c_06_loop_source", idle_c06["media"]["source_name"], "T_FAM_STANDBY_A_TYPEC_06")
    check("resolutions.idle_c_06_loop_frames", idle_c06["media"]["video"]["nb_frames"], 19)
    check("resolutions.idle_c_06_loop_loop", idle_c06["media_player_options"]["loop"], "Enabled")
    check("resolutions.idle_c_02_backend", idle_c02["backend"], "flipbook")
    check("resolutions.idle_c_02_flipbooks",
          [idle_c02["flipbook"]["front"], idle_c02["flipbook"]["back"]],
          ["PF_FAM_STANDBY_A_TYPEC_02_FRONT", "PF_FAM_STANDBY_A_TYPEC_02_BACK"])
    check("resolutions.idle_c_02_frames",
          [idle_c02["flipbook"]["front_frames"], idle_c02["flipbook"]["back_frames"]], [6, 6])

    se = [w for w in audio["waves"] if w["folder"] == "SE"]
    voice = [w for w in audio["waves"] if w["folder"] == "Voice"]
    se_referenced = sorted(w["name"] for w in se if w["playse_reference_count"] > 0)
    se_unreferenced = sorted(w["name"] for w in se if w["playse_reference_count"] == 0)
    voice_referenced = sorted(w["name"] for w in voice if w["playse_reference_count"] > 0)
    check("resolutions.se_referenced_count", len(se_referenced), 13)
    check("resolutions.se_unreferenced", se_unreferenced, ["CheersReaction", "DrinkingReaction"])
    check("resolutions.voice_direct_playse", voice_referenced, [])
    check("resolutions.playse_distinct_names", len(scripts["se_usage_by_name"]), 74)

    curve_assets = [
        {
            "name": name,
            "class": c["class"],
            "curve_property": c["curve_property"],
            "key_count": c["key_count"],
        }
        for name, c in playback["curve_vectors"].items()
    ]
    items = [
        {
            "id": "b11.open.1_cs_event_060_00",
            "status": "resolved",
            "question": "Does CS_EVENT_060_00 exist somewhere in the full package set, or is the RunScript target dead?",
            "answer": (
                "Dead reference in the shipping Windows build: the script package is absent from the complete IoStore "
                "catalogue (0/4,201 packages: 4,179 uasset + 22 umap), the pak data entries (0/4,633 rows) and the "
                "decoded script set (0/126 assets). The only reference is a dangling Path in "
                "CS_Serach_ConfirmFinishSearch export 44 (CBS_Command_RunScript, parent Case export 20, case 0, "
                "DemoBuild+HasKey path): /Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00. The sibling "
                "CS_EVENT_060_01 exists and is referenced by CS_EVENT_070_00 export 43."
            ),
            "evidence": {
                "iostore": {
                    "path": "analysis/iostore/packages.jsonl",
                    "record_count": 4201,
                    "package_types": {"uasset": 4179, "umap": 22},
                    "matches_cs_event_060_00": [],
                    "matches_cs_event_060_01": ["/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_01"],
                },
                "pak": {
                    "path": "analysis/pak/pak_entries.tsv",
                    "data_row_count": 4633,
                    "matches_cs_event_060_00": [],
                    "matches_cs_event_060_01": [],
                },
                "decoded_scripts": {
                    "path": "analysis/gameplay/event_scripts_decoded.json",
                    "asset_count": 126,
                    "matches_cs_event_060_00": [],
                    "matches_cs_event_060_01": ["/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_01"],
                },
                "dangling_reference": {
                    "asset": "/Game/Bacchus/EventScript/Search/CS_Serach_ConfirmFinishSearch",
                    "export_index": 44,
                    "export_class": "CBS_Command_RunScript",
                    "parent_case_export_index": 20,
                    "script_path": "/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00.CS_EVENT_060_00",
                },
                "sibling_reference": {
                    "referencing_asset": "/Game/Bacchus/EventScript/Event/EVENT_070/CS_EVENT_070_00",
                    "export_index": 43,
                    "export_class": "CBS_Command_RunScript",
                    "script_path": "/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_01.CS_EVENT_060_01",
                },
                "probe": "tools/gameplay/fam_b17_probe.py:probe_cs_event_060_00",
            },
            "manifest_refs": [
                "scripts.summary.run_script_targets_unresolved",
                "scripts.summary.run_script_targets_unresolved_details.CS_EVENT_060_00",
                "scripts.summary.notes",
            ],
            "remaining_unknowns": [
                "The referenced script content itself cannot be recovered from the shipping build; editor-only/removed content is not present."
            ],
        },
        {
            "id": "b11.open.2_cutin_condition_defaults",
            "status": "resolved",
            "question": "What are the Blueprint/native defaults for BCS_ChobiCondition_FamTrickCutIn and BCS_ChobiCondition_FamTableLevel, and which branch/operator applies?",
            "answer": (
                "Confirmed against the original Windows Shipping executable. BCS_ChobiCondition_FamTrickCutIn ctor "
                "0x144d91800 writes Op byte +0x38=0 (ECBS_CompareOp::Equal) and Value byte +0x39=0 "
                "(EBCS_FamTrickCutIn::None); base ctor CBS_Condition 0x14447e970 sets bNegate +0x28=0. The entry If "
                "serializes no properties and therefore evaluates computed_trick == None: ThenCommands plays the "
                "fullscreen movie T_FAM_RULE_CUTIN when no trick is active; ElseCommands runs for a non-None trick "
                "(Bottle=1..CardCard=9), switching single SE and then playing DA_FamTrickCutIn. "
                "BCS_ChobiCondition_FamTableLevel ctor 0x144d916e0 writes Op byte +0x38=0 (Equal) and native Value "
                "dword +0x3c=1; the cooked trailing If serializes Value=4, so it evaluates current_table_level == 4 "
                "and then plays DA_FamAnim_Idle_C_06_Loop. The combo If serializes Op=GreaterOrEqual and Value=4, "
                "which evaluates current_table_level >= 4 (FemmeTrick_Combo2 vs FemmeTrick_Combo1). Comparator "
                "0x14448d300 (32-bit, table 0x14448d34c) and 0x144d61630 (64-bit, table 0x144d6167c) map op 0..5 "
                "to sete/setne/setl/setle/setg/setge and return false out of range."
            ),
            "evidence": {
                "shipping_exe": {
                    "bytes": 151393064,
                    "sha256": "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082",
                    "role": "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe (original Windows build; never committed)",
                },
                "schema": "analysis/gameplay/event_command_schema.json: ECBS_CompareOp Equal=0..GreaterOrEqual=5; EBCS_FamTrickCutIn None=0..CardCard=9",
                "FamTrickCutIn": {
                    "ctor": "0x144d91800", "ctor_op_byte_0x38": 0, "ctor_value_byte_0x39": 0,
                    "bNegate": False, "base_ctor": "0x14447e970",
                    "evaluator": "0x144d91840", "comparator": "0x144d61630", "jump_table": "0x144d6167c",
                    "predicate": "computed_trick == None (0)",
                    "then": "PlayFullscreenMovie T_FAM_RULE_CUTIN (chroma_key=true, wait=false)",
                    "else": "Switch on computed EBCS_FamTrickCutIn (Bottle/Rule/Card SE + combo default) then PlayFamTrickCutIn DA_FamTrickCutIn",
                },
                "FamTableLevel": {
                    "ctor": "0x144d916e0", "ctor_op_byte_0x38": 0, "ctor_value_dword_0x3c": 1,
                    "serialized_value": 4, "evaluator": "0x144d91720",
                    "comparator": "0x14448d300", "jump_table": "0x14448d34c",
                    "predicate": "current_table_level == 4",
                    "then": "PlayFamAnim DA_FamAnim_Idle_C_06_Loop (wait=false)",
                },
                "combo_if": {
                    "serialized_properties": {"Op": "ECBS_CompareOp::GreaterOrEqual", "Value": 4},
                    "predicate": "current_table_level >= 4",
                    "then": "PlaySE FemmeTrick_Combo2", "else": "PlaySE FemmeTrick_Combo1",
                },
                "trick_pair_combiner": "0x144dce340 maps up to two item category bytes (item +0x154) to EBCS_FamTrickCutIn 0..9",
                "probe": "tools/gameplay/fam_b17_probe.py:analyze_native_conditions + probe_cutin_conditions",
            },
            "manifest_refs": [
                "scripts.cutin_semantics.condition_semantics",
                "scripts.cutin_semantics.condition_semantics_note",
                "trick_sequence.cutin_flow.branch_condition",
                "trick_sequence.cutin_flow.branch_note",
                "trick_sequence.summary.flow_summary",
                "playback.reconstruction_plan[5]",
            ],
            "remaining_unknowns": [
                "Blueprint/gameplay callers that compute the EBCS_FamTrickCutIn and current FamTableLevel inputs are not decompiled; the condition evaluation itself is confirmed."
            ],
        },
        {
            "id": "b11.open.3_curve_key_data",
            "status": "resolved",
            "question": "Dump FRichCurveKey values for the CurveVector assets if exact camera/timeline curves are needed.",
            "answer": (
                "All 6 extracted curve assets (3 CurveVector + 3 CurveFloat) are captured with all 13 "
                "FRichCurveKey records (InterpMode, TangentMode, TangentWeightMode, Time, Value, Arrive/Leave "
                "tangent and weights) in playback.curve_vectors, sourced from analysis/gameplay/extracted/data/curves.json."
            ),
            "evidence": {
                "source": {
                    "path": "analysis/gameplay/extracted/data/curves.json",
                    "bytes": 4081,
                    "sha256": "cd4ecc396caf96f7d9f12014c3b2444ae6b1c113b04068eacd2dac708f0fe885",
                    "asset_count": 6,
                },
                "assets": curve_assets,
                "total_keys": 13,
                "probe": "tools/gameplay/fam_b17_probe.py:probe_curves",
            },
            "manifest_refs": ["sources.repo_inputs.curves", "playback.curve_vectors"],
            "remaining_unknowns": [],
        },
        {
            "id": "b11.chooser_semantics",
            "status": "resolved_inferred",
            "question": "What are the chooser table row/filter/fallback semantics for CT_MovieSource_Fam_V3 and _Demo?",
            "answer": (
                "Documented evaluator tools/gameplay/fam_chooser_eval.py implements serialized row-order first-match "
                "evaluation, root hierarchical tag containment (All / InputInRowValue / exact=false), Idle tag "
                "equality (Any / RowValueInInput / exact=true), inclusive numeric ranges for AlcoholCurrent and "
                "CurrentGameLevel, bIsMultipleOfTenRound MatchAny/MatchFalse/MatchTrue, CurrentPhase output float, "
                "and fallback DA_FamAnim_Idle_A_00 (phase 0.0). Self-test passes 143/143 vectors (V3 124, Demo 19) "
                "with zero exact-only invariance mismatches."
            ),
            "evidence_level": "inferred from serialized rows/column settings and validated by self-test; not native disassembly",
            "evidence": {
                "evaluator": "tools/gameplay/fam_chooser_eval.py",
                "semantics": choosers["summary"]["semantics"],
                "self_test": {
                    "cases": 143, "passed": 143, "failed": 0,
                    "by_table": {"CT_MovieSource_Fam_V3": 124, "CT_MovieSource_Fam_V3_Demo": 19},
                    "exact_only_invariance_mismatches": [],
                },
                "samples": [
                    {
                        "label": "v3_drink_strong_l5_false_36",
                        "query": {"tags": ["Bacchus.Anim.Fam.MainGame.Drink.Strong"], "level": 5, "alcohol": 36, "multiple_of_ten": False},
                        "result": "DA_FamAnim_Drink_Strong_B_00", "path": [7, 7], "fallback_used": False,
                    },
                    {
                        "label": "v3_idle_smile",
                        "query": {"tags": ["Bacchus.Anim.Fam.MainGame.Idle.Smile"], "level": 5, "alcohol": 999, "multiple_of_ten": True},
                        "result": "DA_FamAnim_STANDBY_A_TYPEA_02", "path": [3, 18], "fallback_used": False,
                        "outputs": {"CurrentPhase": 0.0},
                    },
                    {
                        "label": "v3_unknown_idle_tag_fallback",
                        "query": {"tags": ["Bacchus.Anim.Fam.MainGame.Idle.Unknown"], "level": 5, "alcohol": 0, "multiple_of_ten": False},
                        "result": "DA_FamAnim_Idle_A_00", "path": [], "fallback_used": True, "fallback_reason": "root_unmatched",
                    },
                    {
                        "label": "demo_final_cheers_fallback",
                        "query": {"tags": ["Bacchus.Anim.Fam.MainGame.FinalCheers"], "level": 1, "alcohol": 0, "multiple_of_ten": False},
                        "result": "DA_FamAnim_Idle_A_00", "path": [], "fallback_used": True, "fallback_reason": "root_unmatched",
                    },
                ],
                "probe": "tools/gameplay/fam_b17_probe.py:probe_chooser",
            },
            "manifest_refs": ["choosers.summary.semantics", "choosers.summary.notes", "choosers.tables"],
            "remaining_unknowns": [
                "Evaluator is clean-room Python; not executed inside Unreal Engine/PS4 runtime, and Blueprint wrapper behavior around the chooser is not decompiled."
            ],
        },
        {
            "id": "b11.binding.movies",
            "status": "resolved",
            "question": "Are all movie/media source bindings unambiguous, and what about the media source not referenced by a DA?",
            "answer": (
                "54 FileMediaSource assets join 54 extracted mp4s (all cross/decode checks pass). 62 media-backed DAs "
                "share 53 unique sources; 9 sources are shared by two DAs (Drink Weak A_00 + NoVoice, Drink Final C_00 "
                "+ Strong C_00, Idle A_00..04 + STANDBY A_TYPEA_01..05, Idle C_06 + C_06_Loop, Idle C_07 + Result "
                "Final C_00). T_FAM_RULE_CUTIN is the only source unreferenced by a DA; it is referenced by "
                "CS_Battle_FamRule_CutIn export 2 PlayFullscreenMovie (chroma_key=true, wait=false) and is the "
                "1920x1080 Main@L4.2 no-audio, non-faststart movie."
            ),
            "evidence": {
                "media_sources": 54,
                "movies_matched": 54,
                "media_backed_das": 62,
                "unique_media_sources": 53,
                "shared_groups": shared_groups,
                "unreferenced_by_da": movies["summary"]["unreferenced_media_sources"],
                "cutin_movie": {
                    "media_source": "T_FAM_RULE_CUTIN",
                    "script_references": cutin_movie.get("script_references", []),
                    "chroma_key": True,
                    "wait": False,
                    "resolution": "1920x1080",
                    "profile_level": "Main@L4.2",
                    "audio": [],
                    "faststart": False,
                },
                "probe": "tools/gameplay/fam_b17_probe.py:probe_bindings",
            },
            "manifest_refs": ["movies", "animations.summary.backends"],
            "remaining_unknowns": [],
        },
        {
            "id": "b11.binding.typeb_mapping",
            "status": "resolved",
            "question": "How does media source T_FAM_STANDBY_A_TYPEB_01 map to T_FAM_STANDBY_A_TYPEB.mp4?",
            "answer": (
                "The FileMediaSource asset is named T_FAM_STANDBY_A_TYPEB_01 (package "
                "/Game/Bacchus/Movie/Fam/T_FAM_STANDBY_A_TYPEB_01) while its FilePath is "
                "./Bacchus/Movie/Fam/T_FAM_STANDBY_A_TYPEB.mp4. That FilePath equals the pak-relative path "
                "(virtual_path_matches_pak=true), the extracted video manifest entry and the UCAS media_source_ref; "
                "bytes/sha256 match the pak mp4 (969,718 bytes, sha256 44ea0ca393b451ae0cc982f2d0420a8c4f545d6396858628ebbce03df7acbf39, "
                "24 frames, 1.0 s, 2560x1440 Main@L5.0, AAC stereo). The source is referenced by DA_FamAnim_Idle_B_00. "
                "Resolution: map by FilePath virtual path, not by asset-name stem; the _01 suffix is not part of the mp4 name."
            ),
            "evidence": {
                "media_source": "T_FAM_STANDBY_A_TYPEB_01",
                "package_path": typeb["media_source_package"],
                "file_path": typeb["file_path"],
                "expected_file_path_from_pak": typeb["expected_file_path_from_pak"],
                "virtual_path_matches_pak": typeb["virtual_path_matches_pak"],
                "filename_stem_matches_source_name": typeb["filename_stem_matches_source_name"],
                "filename": typeb["filename"],
                "bytes": typeb["bytes"],
                "sha256": typeb["sha256"],
                "duration_seconds": typeb["duration_seconds"],
                "video": typeb["video"],
                "referenced_by_das": typeb["referenced_by_das"],
                "ucas_reference": typeb.get("ucas_reference"),
            },
            "manifest_refs": ["movies.movies[media_source=T_FAM_STANDBY_A_TYPEB_01]", "movies.summary.mismatches"],
            "remaining_unknowns": [],
        },
        {
            "id": "b11.binding.flipbooks",
            "status": "resolved",
            "question": "Are flipbook bindings unambiguous, and what is the correct Idle_C_06/Idle_C_02 backend assignment?",
            "answer": (
                "30 PaperFlipbooks exist (15 character / 328 frames, 6 event_010 / 58 frames, 9 trick / 42 frames "
                "at 24 fps / 1.75 s). The 10 flipbook-backed Fam DAs reference 20 unique FRONT/BACK flipbooks and all "
                "20 resolve. The 9 PF_FAM_TRICK_TYPE-* flipbooks are referenced by DA_FamTrickCutIn, and "
                "PF_FAM_CHEERS_A_TYPEA is the only flipbook not referenced by any dumped Fam DA. b11 report line 39 "
                "correction: DA_FamAnim_Idle_C_06_Loop is media-backed by T_FAM_STANDBY_A_TYPEC_06 (19 frames, "
                "0.791667 s, MediaPlayerOptions.loop=Enabled); DA_FamAnim_Idle_C_02 is the flipbook DA, with front/back "
                "PF_FAM_STANDBY_A_TYPEC_02_FRONT/BACK (6+6 frames, 0.4 s, loop=true, keep_loaded=true)."
            ),
            "evidence": {
                "flipbook_total": 30,
                "by_area": flipbooks["summary"]["by_area"],
                "flipbook_backed_das": 10,
                "referenced_flipbooks": len(referenced_fb),
                "all_references_resolve": not (referenced_fb - fb_names),
                "unused_flipbooks_not_referenced_by_fam_das": unused_fb,
                "trick_flipbooks_referenced_by": "DA_FamTrickCutIn (9 EBCS_FamTrickCutIn keys)",
                "idle_c_06_loop": {
                    "backend": idle_c06["backend"],
                    "media_source": idle_c06["media"]["source_name"],
                    "mp4_filename": idle_c06["media"].get("mp4_filename"),
                    "nb_frames": idle_c06["media"]["video"]["nb_frames"],
                    "duration_seconds": idle_c06["media"]["duration_seconds"],
                    "loop": idle_c06["media_player_options"]["loop"],
                    "flipbook": idle_c06.get("flipbook"),
                },
                "idle_c_02": {
                    "backend": idle_c02["backend"],
                    "front": idle_c02["flipbook"]["front"],
                    "back": idle_c02["flipbook"]["back"],
                    "front_frames": idle_c02["flipbook"]["front_frames"],
                    "back_frames": idle_c02["flipbook"]["back_frames"],
                    "front_duration_seconds": idle_c02["flipbook"]["front_duration_seconds"],
                    "loop": idle_c02["flipbook"]["loop"],
                    "keep_loaded": idle_c02["flipbook"]["keep_loaded"],
                },
                "probe": "tools/gameplay/fam_b17_probe.py:probe_bindings",
            },
            "manifest_refs": ["flipbooks", "animations.animations[name=DA_FamAnim_Idle_C_06_Loop]", "animations.animations[name=DA_FamAnim_Idle_C_02]"],
            "remaining_unknowns": [
                "PF_FAM_CHEERS_A_TYPEA has no serialized reference from the dumped Fam DAs; its runtime use (if any) is outside the dumped set."
            ],
        },
        {
            "id": "b11.binding.audio",
            "status": "resolved",
            "question": "Which Fam SE/Voice waves bind to EventScript PlaySE, and which have no direct reference?",
            "answer": (
                "52 SoundWave metadata assets: 15 stereo SE + 37 mono Voice, all 48 kHz. 13/15 SE waves are directly "
                "referenced by EventScript PlaySE (CloseFamDoor, Drinking, FamPunch, FemmeTrick_Bottle/Card/Combo1/"
                "Combo2/Rule, KeyPuke, LEVEL4_OVERKILL_PUKE_SE, OpenFamDoor, PaperPuke, SealFemme). 2 SE waves "
                "(CheersReaction, DrinkingReaction) have no direct PlaySE. 0/37 Voice waves have a direct PlaySE; "
                "Voice clips use the dialogue/voice path instead. EventScripts carry 74 distinct PlaySE names, so the "
                "other 61 names refer to non-Fam sound assets outside this 52-wave set."
            ),
            "evidence": {
                "total_waves": len(audio["waves"]),
                "se_count": len(se),
                "voice_count": len(voice),
                "se_referenced_by_playse": se_referenced,
                "se_not_referenced_by_playse": se_unreferenced,
                "voice_directly_referenced_by_playse": voice_referenced,
                "distinct_playse_names_in_scripts": len(scripts["se_usage_by_name"]),
                "playse_names_non_fam_count": len(scripts["se_usage_by_name"]) - len(se_referenced),
                "probe": "tools/gameplay/fam_b17_probe.py:probe_bindings",
            },
            "manifest_refs": ["audio.summary", "audio.waves", "scripts.se_usage_by_name"],
            "remaining_unknowns": [
                "Dialogue/voice-system selection of the 37 Voice waves is not decoded; raw audio payloads remain out of scope."
            ],
        },
        {
            "id": "b11.open.4_deck_runtime_composition",
            "status": "blocked",
            "question": "Populate DA_FamSkillItem_Deck runtime composition from gameplay code (asset slots are empty).",
            "answer": (
                "Blocked on cooked data: DA_FamSkillItem_Deck contains 20 slots, all with SkillItemDataAsset=None "
                "(need_round_count=0). The deck is a runtime-populated data object; its composition is not serialized "
                "in the asset and no gameplay code/save fixture in the dumped set fills it."
            ),
            "evidence": {
                "asset": trick["deck"]["package_path"],
                "slot_count": trick["deck"]["slot_count"],
                "populated_slot_count": trick["deck"]["populated_slot_count"],
                "note": trick["deck"]["note"],
            },
            "manifest_refs": ["trick_sequence.deck"],
            "remaining_unknowns": [
                "Runtime deck initialization and save-data contents remain unknown; unblock by observing/decoding the gameplay deck-building code or a live save file."
            ],
        },
    ]
    check("resolutions.item_ids", [i["id"] for i in items], [
        "b11.open.1_cs_event_060_00",
        "b11.open.2_cutin_condition_defaults",
        "b11.open.3_curve_key_data",
        "b11.chooser_semantics",
        "b11.binding.movies",
        "b11.binding.typeb_mapping",
        "b11.binding.flipbooks",
        "b11.binding.audio",
        "b11.open.4_deck_runtime_composition",
    ])
    return {
        "schema": "dgps4.fam-resolutions.v1",
        "probe": {
            "script": "tools/gameplay/fam_b17_probe.py",
            "chooser_evaluator": "tools/gameplay/fam_chooser_eval.py",
            "shipping_exe": {
                "bytes": 151393064,
                "sha256": "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082",
                "role": "original Windows Shipping executable; never committed",
            },
        },
        "items": items,
        "b11_corrections": [
            {
                "source": "reports/tasks/b11.md line 39: listed DA_FamAnim_Idle_C_06_Loop as the flipbook",
                "corrected": (
                    "DA_FamAnim_Idle_C_06_Loop is media-backed by T_FAM_STANDBY_A_TYPEC_06 (19 frames, 0.791667 s, "
                    "loop=Enabled); DA_FamAnim_Idle_C_02 is the flipbook-backed Idle C_02 DA with "
                    "PF_FAM_STANDBY_A_TYPEC_02_FRONT/BACK (6+6 frames, 0.4 s, loop=true, keep_loaded=true)."
                ),
                "evidence": "animations.animations[] media/flipbook fields; tools/gameplay/fam_b17_probe.py:probe_bindings",
            }
        ],
    }


def build_document(typed_dir: Path, repo: Path) -> dict:
    dumps = {}
    for key, fname in DUMP_FILES:
        dumps[key] = load_dump(typed_dir / fname)
    sources = build_sources(typed_dir, repo, dumps)
    packages = build_package_inventory(repo, dumps)
    main_assets = dumps["main"]["assets"]
    animation_assets, sprite_to_texture = build_animation_assets(main_assets)
    flipbooks = build_flipbooks(main_assets, sprite_to_texture)
    mouth = build_mouth(main_assets, animation_assets["mouth_textures"])
    manifest = load_json(repo / "analysis" / "video" / "extracted_manifest.json")
    movies = build_movies(main_assets, manifest)
    das = build_das(main_assets, flipbooks, dumps["event_scripts"])
    attach_movies_and_das(movies, das)
    choosers = build_choosers(main_assets, das)
    scripts = build_scripts(dumps["event_scripts"], main_assets, das)
    trick = build_trick(dumps["trick"]["assets"], flipbooks, scripts)
    audio = build_audio(dumps["audio"], scripts)
    playback = build_playback(main_assets, das, flipbooks, mouth, choosers, repo)

    # Attach script back-references to movies and DAs.
    movie_by_name = {m["media_source"]: m for m in movies["movies"] if m.get("manifest_match")}
    # Movies referenced by PlayFullscreenMovie across all scripts (usage already computed over 126).
    for mv_name, uses in scripts["movie_usage"].items():
        if mv_name in movie_by_name:
            movie_by_name[mv_name]["script_references"] = uses
    # Attach script usage to DAs by path.
    for da in das["animations"]:
        usage = scripts["by_da_path"].get(da["name"])
        da["script_command_references"] = usage["references"] if usage else []
        da["script_command_ref_count"] = sum(r["count"] for r in usage["references"]) if usage else 0
        da["referenced_by_script_path"] = bool(usage)
    # Tag references per DA (a DA can be reachable through tags/choosers only).
    referenced_path_das = set(scripts["by_da_path"].keys())
    direct_script_das = {a["name"] for a in das["animations"] if a.get("script")}
    chooser_assets = set(choosers["summary"]["referenced_das"])
    reach = {}
    for a in das["animations"]:
        reasons = []
        if a["name"] in chooser_assets:
            reasons.append("chooser_table")
        if a["name"] in referenced_path_das:
            reasons.append("script_path")
        if a["name"] in direct_script_das:
            reasons.append("script_on_da")
        reach[a["name"]] = reasons
    das["summary"]["reachability"] = {
        "chooser_referenced": len(chooser_assets),
        "script_path_referenced": len(referenced_path_das),
        "script_on_da": len(direct_script_das),
        "unreferenced_by_any": sorted(n for n, r in reach.items() if not r),
        "by_da": {k: v for k, v in sorted(reach.items())},
    }

    resolutions = build_resolutions(
        packages, movies, das, flipbooks, choosers, scripts, trick, audio, playback
    )

    # Headline numbers for report/spot checks.
    headline = {
        "selected_packages_union": packages["union_asset_count"],
        "main_assets": len(main_assets),
        "all_event_scripts": len(dumps["event_scripts"]["assets"]),
        "trick_assets": len(dumps["trick"]["assets"]),
        "audio_assets": len(dumps["audio"]["assets"]),
        "animation_das": len(das["animations"]),
        "media_backed_das": das["summary"]["backends"].get("media"),
        "flipbook_backed_das": das["summary"]["backends"].get("flipbook"),
        "movies": movies["summary"]["count"],
        "flipbooks": flipbooks["summary"]["total"],
        "sprites": animation_assets["summary"]["sprites"]["count"],
        "textures": animation_assets["summary"]["textures"]["total"],
        "mouth_clips": mouth["summary"]["clip_count"],
        "chooser_tables": 2,
        "event_scripts_with_script": scripts["summary"]["script_asset_count"],
        "relevant_scripts": scripts["summary"]["relevant_script_count"],
        "script_command_exports": scripts["summary"]["command_export_total"],
        "trick_skill_items": trick["summary"]["skill_items"]["count"],
        "trick_cutin_entries": trick["summary"]["cutin_table"]["entry_count"],
        "audio_waves": audio["summary"]["total"],
    }

    # All checks must pass; generator refuses to emit a manifest otherwise.
    failures = [c for c in CHECKS if not c["ok"]]
    validation = {
        "total": len(CHECKS),
        "passed": len(CHECKS) - len(failures),
        "failed": len(failures),
        "all_ok": len(failures) == 0,
        "checks": CHECKS,
    }
    doc = {
        "schema": SCHEMA,
        "generator": GENERATOR,
        "generator_version": GENERATOR_VERSION,
        "headline": headline,
        "sources": sources,
        "packages": packages,
        "animations": {
            "summary": das["summary"],
            "animations": das["animations"],
        },
        "movies": movies,
        "flipbooks": flipbooks,
        "textures_sprites": animation_assets,
        "mouth": mouth,
        "choosers": choosers,
        "scripts": scripts,
        "trick_sequence": trick,
        "audio": audio,
        "playback": playback,
        "resolutions": resolutions,
        "validation": validation,
    }
    if failures:
        def _brief(v):
            s = repr(v)
            return s if len(s) <= 240 else s[:240] + f"...[{len(s)} chars]"
        raise AssertionError(
            f"{len(failures)} validation check(s) failed: "
            + "; ".join(f"{c['id']}: expected {_brief(c['expected'])} got {_brief(c['actual'])}" for c in failures[:40])
        )
    return doc


def write_json(path: Path, doc: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(doc, ensure_ascii=True, indent=2, sort_keys=False)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
        fh.write("\n")


def main(argv=None) -> int:
    default_tmp = Path(tempfile.gettempdir())
    default_repo = Path(__file__).resolve().parents[2]
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--typed-dir", type=Path, default=default_tmp,
                    help="directory containing fam_typed_main.json and sibling dumps (default: %%TEMP%%)")
    ap.add_argument("--repo", type=Path, default=default_repo,
                    help="repository root (default: derived from this script path)")
    ap.add_argument("--out", type=Path, default=None,
                    help="output JSON path (default: <repo>/analysis/gameplay/fam_animations.json)")
    args = ap.parse_args(argv)
    repo = args.repo.resolve()
    out = args.out or (repo / "analysis" / "gameplay" / "fam_animations.json")
    doc = build_document(args.typed_dir.resolve(), repo)
    write_json(out, doc)
    h = hashlib.sha256()
    with open(out, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    v = doc["validation"]
    print(f"wrote {out}")
    print(f"bytes={out.stat().st_size} sha256={h.hexdigest()}")
    print(f"validation={v['passed']}/{v['total']} failed={v['failed']}")
    print("headline=" + json.dumps(doc["headline"], sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
