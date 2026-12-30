#!/usr/bin/env python3
"""Compile e06 UI widget layouts into a runtime UI data bundle (task x07).

Inputs (all committed, deterministic JSON):
  analysis/ui/layouts/index.json
  analysis/ui/layouts/screens.json
  analysis/ui/layouts/widgets/**/*.json          (101 widget layout packages)
  analysis/textures/texture_inventory.json       (texture resolution)
  analysis/fonts/font_inventory.json             (font stack resolution)
  analysis/audio/audio_inventory.json            (SoundWave / media resolution)
  analysis/audio/extracted_manifest.json         (decoded SE wav paths)
  analysis/text/localization_map.json            (StringTable key -> logical table)
  analysis/gameplay/extracted/data/game_levels.json
  analysis/gameplay/extracted/...                (external data-asset targets)

Outputs:
  analysis/ui/runtime/ui_layouts_bundle.json     dgps4.ui_runtime_bundle/1
  analysis/ui/runtime/reference_integrity.json   dgps4.ui_reference_integrity/1
  analysis/ui/ui_fragment.json                   dg.asset-fragment/1

The compiler is Python 3 standard library only, reads no original game
binaries, embeds no timestamps or host paths, and produces byte-identical
output on repeated runs for identical inputs.

Usage:
  python tools/assets/compile_ui_layouts.py
  python tools/assets/compile_ui_layouts.py --check
  python tools/assets/compile_ui_layouts.py --repo <repo> --out-bundle <file>
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

SCHEMA_BUNDLE = "dgps4.ui_runtime_bundle/1"
SCHEMA_REPORT = "dgps4.ui_reference_integrity/1"
SCHEMA_FRAGMENT = "dg.asset-fragment/1"
GENERATOR = "tools/assets/compile_ui_layouts.py"
GENERATOR_VERSION = "1.0.0"
PRODUCER = "x07-ui-layouts/1.0"

BUNDLE_DEFAULT_REL = "analysis/ui/runtime/ui_layouts_bundle.json"
REPORT_DEFAULT_REL = "analysis/ui/runtime/reference_integrity.json"
FRAGMENT_DEFAULT_REL = "analysis/ui/ui_fragment.json"

IDPATH_RE = re.compile(r"^[a-z0-9][a-z0-9._-]*(/[a-z0-9][a-z0-9._-]*)*$")
DOS_RESERVED = {
    "con", "prn", "aux", "nul",
    *(f"com{i}" for i in range(1, 10)),
    *(f"lpt{i}" for i in range(1, 10)),
}
_SLUG_BAD_RE = re.compile(r"[^a-z0-9._-]+")
_SLUG_USCORE_RE = re.compile(r"_+")


class CompileError(RuntimeError):
    """Raised when committed inputs are inconsistent or incomplete."""


# ---------------------------------------------------------------------------
# Generic helpers
# ---------------------------------------------------------------------------


def load_json(path: Path) -> Any:
    try:
        with path.open("r", encoding="utf-8") as fh:
            return json.load(fh)
    except FileNotFoundError as exc:
        raise CompileError(f"missing input: {path}") from exc
    except json.JSONDecodeError as exc:
        raise CompileError(f"invalid JSON in {path}: {exc}") from exc


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def dump_json_bytes(obj: Any) -> bytes:
    """Canonical deterministic JSON encoding: UTF-8, sorted keys, LF, 2 spaces."""
    text = json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True)
    return (text + "\n").encode("utf-8")


def slug_segment(text: str, max_len: int = 64) -> str:
    """Lowercase an idpath segment; hash-overflow long segments deterministically."""
    raw = str(text)
    slug = _SLUG_BAD_RE.sub("_", raw.lower())
    slug = _SLUG_USCORE_RE.sub("_", slug).strip("_.")
    if len(slug) > max_len:
        digest = hashlib.sha1(raw.encode("utf-8")).hexdigest()[:8]
        head = slug[: max_len - 9].rstrip("_.")
        slug = f"{head or 'x'}_{digest}"
    if not slug:
        slug = "x"
    # Defensive: idpath forbids segments ending in '.' and DOS device names.
    slug = slug.rstrip(".")
    if not slug:
        slug = "x"
    if slug.split(".", 1)[0] in DOS_RESERVED:
        digest = hashlib.sha1(raw.encode("utf-8")).hexdigest()[:8]
        slug = f"{slug[: max_len - 9]}_{digest}"
    return slug


def slug_path(rel: str) -> str:
    parts = [p for p in str(rel).replace("\\", "/").split("/") if p not in ("", ".")]
    return "/".join(slug_segment(p) for p in parts)


def snake_name(name: str) -> str:
    s = re.sub(r"[^0-9A-Za-z]+", "_", str(name))
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", s)
    s = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1_\2", s)
    s = _SLUG_USCORE_RE.sub("_", s).strip("_").lower()
    return s or "x"


def validate_idpath(path: str) -> None:
    if not isinstance(path, str) or not (3 <= len(path) <= 120):
        raise CompileError(f"invalid runtime path length: {path!r}")
    if not IDPATH_RE.match(path):
        raise CompileError(f"invalid runtime path: {path!r}")
    for seg in path.split("/"):
        if not (1 <= len(seg) <= 64):
            raise CompileError(f"runtime path segment length: {path!r}")
        if seg.endswith(".") or seg in (".", ".."):
            raise CompileError(f"invalid runtime path segment: {path!r}")
        if seg.split(".", 1)[0] in DOS_RESERVED:
            raise CompileError(f"reserved runtime path segment: {path!r}")


def ue_package_path(path: str | None) -> str:
    """Strip the .Object / :SubObject suffix from a UE object path."""
    if not path:
        return ""
    p = str(path).split(":", 1)[0]
    head, sep, tail = p.rpartition("/")
    if "." in tail:
        tail = tail.split(".", 1)[0]
    return f"{head}{sep}{tail}" if sep else tail


def strip_enum(value: Any, prefix: str) -> Any:
    if isinstance(value, str) and value.startswith(prefix):
        out = value[len(prefix):]
        if prefix == "EHorizontalAlignment::HAlign_":
            return out.lower()
        if prefix == "EVerticalAlignment::VAlign_":
            return out.lower()
        return out
    return value


def normalize_visibility(value: Any) -> Any:
    if isinstance(value, str) and value.startswith("ESlateVisibility::"):
        return value[len("ESlateVisibility::"):]
    return value


def sorted_counter(counter: Counter) -> dict[str, int]:
    return {str(k): int(counter[k]) for k in sorted(counter, key=str)}


# ---------------------------------------------------------------------------
# Canonical runtime path derivations (forward-compatible conventions)
# ---------------------------------------------------------------------------


TEXTURE_PREFIX = "textures/ui/"
FONT_STACK_PREFIX = "fonts/stacks/"
FONT_FACE_PREFIX = "fonts/faces/"
SOUND_SE_PREFIX = "audio/se/"
VIDEO_PREFIX = "video/"
WIDGET_PREFIX = "ui/widgets/"


def compute_texture_runtime_path(record: dict[str, Any]) -> str | None:
    """textures/ui/<slugged relative imported path without .png>.

    UI textures drop the 'Bacchus/Art/UI/' prefix; other imported textures keep
    'art/' or 'eventscript/' (or 'other/') scoped prefixes. Paths > 120 chars
    collapse to textures/ui/<leaf>_<sha1(asset_path)[:8]>.
    """
    converted = record.get("converted_filename")
    if not converted:
        return None
    rel = str(converted).replace("\\", "/")
    if rel.lower().endswith(".png"):
        rel = rel[:-4]
    if rel.startswith("Bacchus/Art/UI/"):
        rel = rel[len("Bacchus/Art/UI/"):]
    elif rel.startswith("Bacchus/Art/"):
        rel = "art/" + rel[len("Bacchus/Art/"):]
    elif rel.startswith("Bacchus/EventScript/"):
        rel = "eventscript/" + rel[len("Bacchus/EventScript/"):]
    elif rel.startswith("Bacchus/"):
        rel = "other/" + rel[len("Bacchus/"):]
    rel_slug = slug_path(rel)
    path = f"{TEXTURE_PREFIX}{rel_slug}"
    if len(path) > 120:
        leaf = rel_slug.rsplit("/", 1)[-1] if rel_slug else "x"
        if len(leaf) > 55:
            leaf = leaf[:55].rstrip("_.")
        digest = hashlib.sha1(str(record["asset_path"]).encode("utf-8")).hexdigest()[:8]
        path = f"{TEXTURE_PREFIX}{leaf or 'x'}_{digest}"
    return path


def compute_sound_runtime_path(name: str) -> str:
    return f"{SOUND_SE_PREFIX}{slug_segment(name)}"


def compute_video_runtime_path(movie_rel: str) -> str:
    return f"{VIDEO_PREFIX}{slug_path(movie_rel)}"


def compute_widget_runtime_path(asset_name: str) -> str:
    return f"{WIDGET_PREFIX}{slug_segment(asset_name)}"


# ---------------------------------------------------------------------------
# Reference classification vocabulary
# ---------------------------------------------------------------------------


REASONS: dict[str, str] = {
    "material_not_converted": (
        "Material assets are not converted by the UI layout compiler; "
        "no committed runtime material payload exists for this reference."
    ),
    "material_instance_not_converted": (
        "MaterialInstanceConstant assets are not converted by the UI layout "
        "compiler; no committed runtime material payload exists."
    ),
    "niagara_not_converted": (
        "Niagara systems are not converted; FX runtime is outside the UI "
        "layout bundle."
    ),
    "paper_sprite_not_converted": (
        "PaperSprite assets are not converted; the underlying Texture2D is "
        "resolved separately as related_texture_runtime_path."
    ),
    "texture_array_not_converted": (
        "Texture2DArray assets are not converted as GPU texture arrays; the "
        "extracted layer PNGs are listed as related layer_texture_paths."
    ),
    "media_player_runtime_object": (
        "MediaPlayer is a runtime-owned media object with no standalone "
        "payload; the bundle records its identity for runtime media setup."
    ),
    "engine_script_enum": (
        "Reference targets an engine script enum (ESlateVisibility), not a "
        "game data asset."
    ),
    "navigation_rules_not_serialized": (
        "WidgetNavigation subobject presence is captured, but e06 layouts do "
        "not serialize navigation direction rules."
    ),
    "local_subobject_not_serialized": (
        "Local UE export subobject reference; no runtime payload exists."
    ),
}

RESOLVED_STATUSES = ("resolved", "external_dataset")
EXPLAINED_UNRESOLVED_STATUSES = ("not_converted", "runtime_owned", "engine_internal")

# External data assets that already have committed extracted datasets.
# name -> (expected_class, expected_package_path, dataset_rel_path, kind)
EXTERNAL_DATASETS: dict[str, tuple[str, str, str, str]] = {
    "DA_Drink_0010": ("BCS_DrinkDataAsset", "/Game/Bacchus/Gameplay/MainGame/Drink/DA_Drink_0010", "analysis/gameplay/extracted/data/drinks.json", "assets"),
    "DA_Drink_0020": ("BCS_DrinkDataAsset", "/Game/Bacchus/Gameplay/MainGame/Drink/DA_Drink_0020", "analysis/gameplay/extracted/data/drinks.json", "assets"),
    "DA_Drink_0040": ("BCS_DrinkDataAsset", "/Game/Bacchus/Gameplay/MainGame/Drink/DA_Drink_0040", "analysis/gameplay/extracted/data/drinks.json", "assets"),
    "DA_SkillItemV2_0001": ("BCS_SkillItemDataAsset", "/Game/Bacchus/Gameplay/MainGame/SkillItem/DA_SkillItemV2_0001", "analysis/gameplay/extracted/data/skill_items.json", "assets"),
    "DA_SkillItemV2_0003": ("BCS_SkillItemDataAsset", "/Game/Bacchus/Gameplay/MainGame/SkillItem/DA_SkillItemV2_0003", "analysis/gameplay/extracted/data/skill_items.json", "assets"),
    "DA_StaffRoll": ("BCS_StaffRollDataAsset", "/Game/Bacchus/EventScript/StaffRoll/DA_StaffRoll", "analysis/gameplay/extracted/ui/staff_rolls.json", "assets"),
    "DA_Tips": ("BCS_TipsDataAsset", "/Game/Bacchus/Gameplay/MainGame/Tips/DA_Tips", "analysis/gameplay/extracted/data/tips.json", "assets"),
    "CS_Menu_Exit": ("CBS_ScriptAsset", "/Game/Bacchus/EventScript/Menu/CS_Menu_Exit", "analysis/gameplay/extracted/event_scripts/menu.json", "assets"),
    "DT_PlayerLevelStatus": ("DataTable", "/Game/Bacchus/Gameplay/MainGame/DT_PlayerLevelStatus", "analysis/gameplay/extracted/data/tables/DT_PlayerLevelStatus.json", "single_table"),
}


def font_face_metadata(entry: dict[str, Any], stem: str, variants: int = 1) -> dict[str, Any]:
    coverage = entry.get("glyph_coverage") or {}
    sha = entry.get("sha256") or {}
    return {
        "stem": stem,
        "runtime_path": f"{FONT_FACE_PREFIX}{snake_name(stem)}",
        "type": entry.get("type"),
        "font_file_path": entry.get("font_file_path"),
        "font_bytes": entry.get("font_bytes"),
        "payload_bytes": entry.get("payload_bytes"),
        "glyph_count": coverage.get("total_cmap_codepoints"),
        "sha256": {
            "font_data": sha.get("font_data"),
            "extracted_payload": sha.get("extracted_payload"),
        },
        "source_variant_count": variants,
    }


class RefResolver:
    """Resolve UE asset references to canonical runtime paths or reasons."""

    def __init__(
        self,
        repo: Path,
        index_doc: dict[str, Any],
        texture_inv: dict[str, Any],
        font_inv: dict[str, Any],
        audio_inv: dict[str, Any],
        extracted_manifest: dict[str, Any],
    ) -> None:
        self.repo = repo
        self.index_doc = index_doc
        self.texture_inv = texture_inv
        self.font_inv = font_inv
        self.audio_inv = audio_inv
        self.extracted_manifest = extracted_manifest

        self.widget_by_package: dict[str, dict[str, Any]] = {}
        self.widget_by_asset: dict[str, dict[str, Any]] = {}
        for pkg in index_doc.get("packages", []):
            self.widget_by_package[pkg["package"]] = pkg
            self.widget_by_asset[pkg["asset_name"]] = pkg

        self.textures_by_asset: dict[str, dict[str, Any]] = {}
        for tex in texture_inv.get("textures", []):
            self.textures_by_asset.setdefault(tex["asset_path"], tex)

        self.sounds_by_path: dict[str, dict[str, Any]] = {}
        for sw in audio_inv.get("sound_waves", []):
            self.sounds_by_path.setdefault(sw["internal_path"], sw)

        self.extracted_sounds: dict[str, dict[str, Any]] = {}
        for asset in extracted_manifest.get("assets", []):
            src = asset.get("source_asset")
            if src and src not in self.extracted_sounds:
                self.extracted_sounds[src] = asset

        media = audio_inv.get("media", {})
        self.fms_by_path: dict[str, dict[str, Any]] = {}
        for fms in media.get("file_media_sources", []):
            self.fms_by_path.setdefault(fms["internal_path"], fms)
        self.movies_by_rel: dict[str, dict[str, Any]] = {}
        for mov in media.get("movies", []):
            self.movies_by_rel.setdefault(mov["rel_path"], mov)
        self.media_players_by_path: dict[str, dict[str, Any]] = {}
        for mp in media.get("media_players", []):
            self.media_players_by_path.setdefault(mp["internal_path"], mp)

        # Font inventory indexes.
        self.face_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for face in font_inv.get("fonts", []):
            self.face_groups[face["stem"]].append(face)
        self.composite_by_name: dict[str, dict[str, Any]] = {}
        self.wrapper_by_name: dict[str, dict[str, Any]] = {}
        for pkg_path, comp in (font_inv.get("composite_fonts") or {}).items():
            kind = comp.get("kind")
            if kind == "game-composite-font" and comp.get("composite_name"):
                self.composite_by_name[comp["composite_name"]] = comp
            elif kind == "font-face-wrapper":
                stem = Path(str(pkg_path)).stem
                self.wrapper_by_name[stem] = comp

        # External datasets: load and verify once.
        self.external_docs: dict[str, dict[str, Any]] = {}
        for name, (_cls, _path, rel, _kind) in EXTERNAL_DATASETS.items():
            if rel not in self.external_docs:
                doc = load_json(repo / rel)
                self.external_docs[rel] = {
                    "doc": doc,
                    "sha256": sha256_bytes(dump_json_bytes(doc)),
                }

        # Registries for canonical runtime assets.
        self.texture_assets: dict[str, dict[str, Any]] = {}
        self._texture_path_by_key: dict[tuple[str, str], str] = {}
        self._texture_owner: dict[str, str] = {}
        self.font_assets: dict[str, dict[str, Any]] = {}
        self.sound_assets: dict[str, dict[str, Any]] = {}
        self.video_assets: dict[str, dict[str, Any]] = {}
        self.widget_assets: dict[str, dict[str, Any]] = {}
        self.external_assets: dict[str, dict[str, Any]] = {}
        self.canvas_assets: dict[str, dict[str, Any]] = {
            "textures": self.texture_assets,
            "fonts": self.font_assets,
            "sounds": self.sound_assets,
            "videos": self.video_assets,
            "widgets": self.widget_assets,
            "external_datasets": self.external_assets,
        }
        self._cache: dict[tuple[Any, str], dict[str, Any]] = {}

    # -- texture registry ---------------------------------------------------

    def _register_texture(
        self,
        *,
        key: tuple[str, str],
        owner: str,
        name: str,
        asset_path: str,
        converted_filename: str,
        width: int | None,
        height: int | None,
        sha256: str | None,
        converted_bytes: int | None,
        role: str,
        related_to: str | None = None,
        asset_class: str = "Texture2D",
    ) -> str:
        existing = self._texture_path_by_key.get(key)
        if existing is not None:
            return existing
        base_record = {
            "asset_path": asset_path,
            "converted_filename": converted_filename,
        }
        base = compute_texture_runtime_path(base_record)
        if base is None:
            raise CompileError(f"texture has no converted filename: {asset_path}")
        candidate = base
        if candidate in self._texture_owner and self._texture_owner[candidate] != owner:
            digest = hashlib.sha1(f"{owner}:{converted_filename}".encode("utf-8")).hexdigest()[:8]
            leaf = candidate.rsplit("/", 1)[-1]
            prefix = candidate[: len(candidate) - len(leaf)]
            candidate = f"{prefix}{leaf[: 64 - 9]}_{digest}"
        validate_idpath(candidate)
        self._texture_path_by_key[key] = candidate
        self._texture_owner[candidate] = owner
        entry: dict[str, Any] = {
            "name": name,
            "class": asset_class,
            "ue_path": asset_path,
            "runtime_path": candidate,
            "source_converted_filename": converted_filename,
            "width": width,
            "height": height,
            "sha256": sha256,
            "converted_bytes": converted_bytes,
            "role": role,
        }
        if related_to:
            entry["related_to"] = related_to
        self.texture_assets[candidate] = entry
        return candidate

    def _register_texture_record(self, tex: dict[str, Any], role: str, related_to: str | None = None) -> str | None:
        if tex.get("status") != "extracted" or not tex.get("converted_filename"):
            return None
        name = tex.get("export_name") or tex["asset_path"].rsplit("/", 1)[-1]
        return self._register_texture(
            key=("record", tex["asset_path"]),
            owner=tex["asset_path"],
            name=name,
            asset_path=tex["asset_path"],
            converted_filename=tex["converted_filename"],
            width=tex.get("output_width", tex.get("width")),
            height=tex.get("output_height", tex.get("height")),
            sha256=tex.get("sha256"),
            converted_bytes=tex.get("converted_bytes"),
            role=role,
            related_to=related_to,
            asset_class=tex.get("asset_class", "Texture2D"),
        )

    # -- fonts --------------------------------------------------------------

    def _resolve_font(self, ref_name: str) -> dict[str, Any]:
        comp = self.composite_by_name.get(ref_name)
        wrapper_name = None
        if comp is None:
            wrapper = self.wrapper_by_name.get(ref_name)
            if wrapper is None:
                # Fallback: accept a face stem directly.
                if ref_name in self.face_groups:
                    comp = {"kind": "font-face-wrapper", "referenced_font_tokens": [ref_name]}
                else:
                    return {}
            else:
                comp = wrapper
                wrapper_name = ref_name
        kind = comp.get("kind")
        tokens = list(comp.get("referenced_font_tokens") or [])
        missing = [t for t in tokens if t not in self.face_groups]
        if missing:
            raise CompileError(f"font {ref_name}: missing face entries for tokens {missing}")
        faces: list[dict[str, Any]] = []
        for token in tokens:
            variants = self.face_groups[token]
            # Prefer ufont, then converted/game payload, then larger font bytes.
            ordered = sorted(
                variants,
                key=lambda e: (
                    0 if e.get("type") == "ufont" else 1,
                    0 if str(e.get("font_file_path") or "").startswith("converted/") else 1,
                    -(e.get("font_bytes") or 0),
                    str(e.get("id") or ""),
                ),
            )
            faces.append(font_face_metadata(ordered[0], token, len(variants)))
        if kind == "game-composite-font":
            stack_name = comp.get("composite_name") or ref_name
            runtime_path = f"{FONT_STACK_PREFIX}{snake_name(stack_name)}"
            if not tokens:
                raise CompileError(f"composite font {ref_name} has no referenced_font_tokens")
            validate_idpath(runtime_path)
            out = {
                "kind": "composite_stack",
                "runtime_path": runtime_path,
                "stack_name": stack_name,
                "face_count": len(faces),
                "faces": faces,
            }
        else:
            if len(tokens) != 1:
                raise CompileError(f"font wrapper {ref_name}: expected one face token, got {tokens}")
            face = faces[0]
            runtime_path = face["runtime_path"]
            if wrapper_name:
                expected = f"{FONT_FACE_PREFIX}{snake_name(wrapper_name[:-5] if wrapper_name.endswith('_Font') else wrapper_name)}"
                if runtime_path != expected:
                    raise CompileError(f"font wrapper {ref_name}: {runtime_path} != {expected}")
            validate_idpath(runtime_path)
            out = {
                "kind": "face_wrapper",
                "runtime_path": runtime_path,
                "wrapper_name": ref_name,
                "face_count": 1,
                "faces": faces,
            }
        return out

    # -- resolution ---------------------------------------------------------

    def _base_result(
        self,
        *,
        name: str,
        declared_class: Any,
        ue_path: str,
        status: str,
        runtime_path: str | None = None,
        reason_code: str | None = None,
        **extra: Any,
    ) -> dict[str, Any]:
        effective_class = extra.pop("class_override", declared_class)
        result: dict[str, Any] = {
            "name": name,
            "class": effective_class,
            "declared_class": declared_class,
            "ue_path": ue_path,
            "status": status,
        }
        if runtime_path is not None:
            result["runtime_path"] = runtime_path
        if reason_code is not None:
            result["reason_code"] = reason_code
            result["reason"] = REASONS.get(reason_code, reason_code)
        result.update(extra)
        return result

    def resolve(self, declared_class: Any, name: str, ue_path: str, kind: str = "object_ref") -> dict[str, Any]:
        cls = declared_class if isinstance(declared_class, str) else None
        cache_key = (cls, ue_path)
        cached = self._cache.get(cache_key)
        if cached is None:
            cached = self._resolve_uncached(cls, name, ue_path)
            self._cache[cache_key] = cached
        out = dict(cached)
        out["kind"] = kind
        return out

    def _resolve_uncached(self, cls: str | None, name: str, ue_path: str) -> dict[str, Any]:
        pkg_path = ue_package_path(ue_path)

        if cls == "Texture2D":
            tex = self.textures_by_asset.get(pkg_path)
            if tex is None:
                return self._base_result(
                    name=name, declared_class=cls, ue_path=ue_path,
                    status="missing", extra_note="texture_not_in_inventory",
                )
            runtime_path = self._register_texture_record(tex, "direct")
            if runtime_path is None:
                return self._base_result(
                    name=name, declared_class=cls, ue_path=ue_path,
                    status="missing", extra_note="texture_not_extracted",
                )
            return self._base_result(
                name=name, declared_class=cls, ue_path=ue_path,
                status="resolved", runtime_path=runtime_path,
                source_status=tex.get("status"),
                width=tex.get("output_width", tex.get("width")),
                height=tex.get("output_height", tex.get("height")),
            )

        if cls == "Font":
            info = self._resolve_font(name)
            if not info:
                return self._base_result(
                    name=name, declared_class=cls, ue_path=ue_path,
                    status="missing", extra_note="font_not_in_inventory",
                )
            runtime_path = info["runtime_path"]
            entry = {
                "name": name,
                "class": "Font",
                "ue_path": ue_path,
                "runtime_path": runtime_path,
                **info,
            }
            # First alias wins deterministically; same runtime path is shared.
            self.font_assets.setdefault(runtime_path, entry)
            return self._base_result(
                name=name, declared_class=cls, ue_path=ue_path,
                status="resolved", runtime_path=runtime_path,
                font_kind=info["kind"], face_count=info["face_count"],
            )

        if cls == "SoundWave":
            sw = self.sounds_by_path.get(pkg_path)
            if sw is None:
                return self._base_result(
                    name=name, declared_class=cls, ue_path=ue_path,
                    status="missing", extra_note="sound_not_in_inventory",
                )
            runtime_path = compute_sound_runtime_path(sw.get("export_name") or name)
            validate_idpath(runtime_path)
            ext = self.extracted_sounds.get(sw["internal_path"])
            entry = {
                "name": sw.get("export_name") or name,
                "class": "SoundWave",
                "ue_path": sw["internal_path"],
                "runtime_path": runtime_path,
                "category": sw.get("category"),
                "duration_s": sw.get("duration_s"),
                "sound_class": sw.get("sound_class"),
                "extracted_wav_path": ext.get("path") if ext else None,
                "extracted_wav_bytes": ext.get("bytes") if ext else None,
            }
            self.sound_assets.setdefault(runtime_path, entry)
            return self._base_result(
                name=name, declared_class=cls, ue_path=ue_path,
                status="resolved", runtime_path=runtime_path,
                duration_s=sw.get("duration_s"),
                extracted_wav_path=entry["extracted_wav_path"],
            )

        if cls == "FileMediaSource":
            fms = self.fms_by_path.get(pkg_path)
            if fms is None:
                return self._base_result(
                    name=name, declared_class=cls, ue_path=ue_path,
                    status="missing", extra_note="file_media_source_not_in_inventory",
                )
            movie_rel = fms.get("movie_rel")
            movie = self.movies_by_rel.get(movie_rel) if movie_rel else None
            if not movie_rel or movie is None:
                return self._base_result(
                    name=name, declared_class=cls, ue_path=ue_path,
                    status="missing", extra_note="movie_not_in_inventory",
                )
            runtime_path = compute_video_runtime_path(movie_rel)
            validate_idpath(runtime_path)
            entry = {
                "name": name,
                "class": "FileMediaSource",
                "ue_path": fms["internal_path"],
                "runtime_path": runtime_path,
                "movie_rel": movie_rel,
                "size_bytes": movie.get("size_bytes"),
                "sha256": movie.get("sha256"),
                "format_duration_s": movie.get("format_duration_s"),
            }
            self.video_assets.setdefault(runtime_path, entry)
            return self._base_result(
                name=name, declared_class=cls, ue_path=ue_path,
                status="resolved", runtime_path=runtime_path,
                movie_rel=movie_rel,
            )

        if cls == "WidgetBlueprintGeneratedClass":
            pkg = self.widget_by_package.get(pkg_path)
            if pkg is None:
                return self._base_result(
                    name=name, declared_class=cls, ue_path=ue_path,
                    status="missing", extra_note="widget_package_not_in_index",
                )
            runtime_path = compute_widget_runtime_path(pkg["asset_name"])
            validate_idpath(runtime_path)
            entry = {
                "name": pkg["asset_name"],
                "class": "WidgetBlueprintGeneratedClass",
                "ue_path": pkg["package"],
                "runtime_path": runtime_path,
                "asset_name": pkg["asset_name"],
                "generated_class": pkg.get("class"),
                "screens": pkg.get("screen_groups", []),
                "primary_screen": pkg.get("screen_primary"),
            }
            self.widget_assets.setdefault(runtime_path, entry)
            return self._base_result(
                name=name, declared_class=cls, ue_path=ue_path,
                status="resolved", runtime_path=runtime_path,
                bundle_package=pkg["asset_name"],
            )

        if cls == "Texture2DArray":
            tex = self.textures_by_asset.get(pkg_path)
            layers: list[str] = []
            if tex is not None:
                for i, layer in enumerate(tex.get("converted_files") or []):
                    fname = layer.get("filename")
                    if not fname:
                        continue
                    owner = f"{tex['asset_path']}#layer_{i:03d}"
                    path = self._register_texture(
                        key=("layer", fname),
                        owner=owner,
                        name=f"{tex.get('export_name') or name}_layer_{i:03d}",
                        asset_path=tex["asset_path"],
                        converted_filename=fname,
                        width=layer.get("width"),
                        height=layer.get("height"),
                        sha256=layer.get("sha256"),
                        converted_bytes=layer.get("bytes"),
                        role="texture_array_layer",
                        related_to=ue_path,
                    )
                    layers.append(path)
            return self._base_result(
                name=name, declared_class=cls, ue_path=ue_path,
                status="not_converted", reason_code="texture_array_not_converted",
                layer_texture_paths=layers, layer_count=len(layers),
                source_status=tex.get("status") if tex else None,
            )

        if cls == "PaperSprite":
            related_path = None
            related_asset = None
            if pkg_path.endswith("_Sprite"):
                candidate = pkg_path[: -len("_Sprite")]
                tex = self.textures_by_asset.get(candidate)
                if tex is not None:
                    related_asset = candidate
                    related_path = self._register_texture_record(
                        tex, "paper_sprite_texture", related_to=ue_path
                    )
            return self._base_result(
                name=name, declared_class=cls, ue_path=ue_path,
                status="not_converted", reason_code="paper_sprite_not_converted",
                related_texture_asset_path=related_asset,
                related_texture_runtime_path=related_path,
            )

        if cls == "MediaPlayer":
            mp = self.media_players_by_path.get(pkg_path)
            extra: dict[str, Any] = {}
            if mp is not None:
                extra["source_package_path"] = mp.get("package_path")
            return self._base_result(
                name=name, declared_class=cls, ue_path=ue_path,
                status="runtime_owned", reason_code="media_player_runtime_object",
                **extra,
            )

        if cls == "Material":
            return self._base_result(
                name=name, declared_class=cls, ue_path=ue_path,
                status="not_converted", reason_code="material_not_converted",
            )

        if cls == "MaterialInstanceConstant":
            return self._base_result(
                name=name, declared_class=cls, ue_path=ue_path,
                status="not_converted", reason_code="material_instance_not_converted",
            )

        if cls == "NiagaraSystem":
            return self._base_result(
                name=name, declared_class=cls, ue_path=ue_path,
                status="not_converted", reason_code="niagara_not_converted",
            )

        if cls == "Class" and pkg_path == "/Script/UMG":
            return self._base_result(
                name=name, declared_class=cls, ue_path=ue_path,
                status="engine_internal", reason_code="engine_script_enum",
            )

        if cls is None:
            # Soft object reference with no class: infer from inventories.
            tex = self.textures_by_asset.get(pkg_path)
            if tex is not None and tex.get("asset_class") == "Texture2D":
                runtime_path = self._register_texture_record(tex, "direct")
                if runtime_path is not None:
                    return self._base_result(
                        name=name, declared_class=None, ue_path=ue_path,
                        status="resolved", runtime_path=runtime_path,
                        class_override="Texture2D",
                        inferred_class=True,
                        resolution="inferred_texture2d_from_package_path",
                        source_status=tex.get("status"),
                        width=tex.get("output_width", tex.get("width")),
                        height=tex.get("output_height", tex.get("height")),
                    )
            pkg = self.widget_by_package.get(pkg_path)
            if pkg is not None:
                runtime_path = compute_widget_runtime_path(pkg["asset_name"])
                validate_idpath(runtime_path)
                entry = {
                    "name": pkg["asset_name"],
                    "class": "WidgetBlueprintGeneratedClass",
                    "ue_path": pkg["package"],
                    "runtime_path": runtime_path,
                    "asset_name": pkg["asset_name"],
                    "generated_class": pkg.get("class"),
                    "screens": pkg.get("screen_groups", []),
                    "primary_screen": pkg.get("screen_primary"),
                }
                self.widget_assets.setdefault(runtime_path, entry)
                return self._base_result(
                    name=name, declared_class=None, ue_path=ue_path,
                    status="resolved", runtime_path=runtime_path,
                    class_override="WidgetBlueprintGeneratedClass",
                    inferred_class=True,
                    resolution="inferred_widget_class_from_package_index",
                    bundle_package=pkg["asset_name"],
                )
            return self._base_result(
                name=name, declared_class=cls, ue_path=ue_path,
                status="unresolved",
                extra_note="None-class soft object could not be matched to texture or widget inventory",
            )

        if cls in ("BCS_DrinkDataAsset", "BCS_SkillItemDataAsset", "BCS_StaffRollDataAsset",
                   "BCS_TipsDataAsset", "CBS_ScriptAsset", "DataTable"):
            spec = EXTERNAL_DATASETS.get(name)
            if spec is None:
                return self._base_result(
                    name=name, declared_class=cls, ue_path=ue_path,
                    status="unresolved", extra_note="external_data_asset_not_in_dataset_map",
                )
            exp_cls, exp_path, rel, data_kind = spec
            if cls != exp_cls or pkg_path != exp_path:
                return self._base_result(
                    name=name, declared_class=cls, ue_path=ue_path,
                    status="unresolved",
                    extra_note=f"external_data_asset_spec_mismatch expected {exp_cls} {exp_path}",
                )
            info = self.external_docs[rel]
            doc = info["doc"]
            if data_kind == "assets":
                assets = doc.get("assets") or []
                found = any((a.get("name") == name or ue_package_path(a.get("asset", "")) == exp_path)
                            for a in assets if isinstance(a, dict))
            else:
                found = doc.get("name") == name or ue_package_path(doc.get("asset", "")) == exp_path
            if not found:
                return self._base_result(
                    name=name, declared_class=cls, ue_path=ue_path,
                    status="unresolved", extra_note=f"asset_not_found_in_dataset:{rel}",
                )
            entry = {
                "name": name,
                "class": cls,
                "ue_path": exp_path,
                "dataset_path": rel,
                "dataset_asset": name,
                "dataset_kind": data_kind,
                "dataset_sha256": info["sha256"],
            }
            self.external_assets.setdefault(name, entry)
            return self._base_result(
                name=name, declared_class=cls, ue_path=ue_path,
                status="external_dataset",
                dataset_path=rel,
                dataset_asset=name,
                dataset_kind=data_kind,
                dataset_sha256=info["sha256"],
            )

        return self._base_result(
            name=name, declared_class=cls, ue_path=ue_path,
            status="unresolved", extra_note="unhandled_reference_class",
        )

    def resolve_local_ref(self, raw: dict[str, Any]) -> dict[str, Any]:
        """Normalize a nested object reference appearing inside widget properties."""
        cls = raw.get("class")
        name = raw.get("name") or ""
        path = raw.get("path") or ""
        kind = raw.get("kind") or ""
        if kind == "export" or (isinstance(path, str) and ":" in path):
            reason = "navigation_rules_not_serialized" if cls == "WidgetNavigation" else "local_subobject_not_serialized"
            out: dict[str, Any] = {
                "name": name,
                "class": cls,
                "declared_class": cls,
                "ue_path": path,
                "kind": kind,
                "status": "runtime_owned",
                "reason_code": reason,
                "reason": REASONS[reason],
            }
            if "export_index" in raw:
                out["export_index"] = raw["export_index"]
            return out
        result = self.resolve(cls, name, path, kind or "object_ref")
        return result


# ---------------------------------------------------------------------------
# Text / FText / slot / property normalization
# ---------------------------------------------------------------------------


FOCUSABLE_NATIVE = {"Button", "CheckBox", "Slider", "EditableText", "ComboBoxString"}


def is_ftext_dict(obj: Any) -> bool:
    if not isinstance(obj, dict):
        return False
    if "history_type" not in obj:
        return False
    return "localized_string" in obj or "culture_invariant_string" in obj


def is_ref_dict(obj: Any) -> bool:
    return isinstance(obj, dict) and {"name", "class", "path", "kind"}.issubset(obj.keys())


def normalize_ftext(raw: dict[str, Any], loc_index: dict[str, Any], missing_keys: list[str]) -> dict[str, Any]:
    ht = raw.get("history_type")
    table = raw.get("table")
    if ht == "StringTableEntry" or (table is not None and "key" in raw and "culture_invariant_string" not in raw):
        key = raw.get("key", "")
        lk = loc_index.get(key)
        if lk is None and key not in missing_keys:
            missing_keys.append(key)
        return {
            "kind": "string_table",
            "key": key,
            "table": lk.get("table") if lk else None,
            "source_table": table,
            "namespace": lk.get("namespace", "") if lk else raw.get("namespace", ""),
            "history_type": ht,
            "flags": raw.get("flags"),
            "text": raw.get("text", ""),
            "source_string": raw.get("source_string", ""),
            "localized_string": raw.get("localized_string", ""),
            "key_resolved": lk is not None,
        }
    if "culture_invariant_string" in raw:
        ci = raw.get("culture_invariant_string")
        return {
            "kind": "culture_invariant",
            "key": raw.get("key", ""),
            "history_type": ht,
            "flags": raw.get("flags"),
            "text": raw.get("text", ""),
            "source_string": ci if ci is not None else raw.get("source_string", ""),
            "localized_string": raw.get("localized_string", ci if ci is not None else ""),
            "culture_invariant_string": ci,
        }
    return {
        "kind": "literal",
        "key": raw.get("key", ""),
        "namespace": raw.get("namespace", ""),
        "history_type": ht,
        "flags": raw.get("flags"),
        "text": raw.get("text", ""),
        "source_string": raw.get("source_string", ""),
        "localized_string": raw.get("localized_string", ""),
    }


def normalize_text_entry(raw: dict[str, Any], loc_index: dict[str, Any], missing_keys: list[str]) -> dict[str, Any]:
    rec = normalize_ftext(raw, loc_index, missing_keys)
    rec["location"] = raw.get("location", "")
    rec["scope"] = "unknown"
    loc = rec["location"]
    if loc.startswith("widget:"):
        body = loc[len("widget:"):]
        if "." in body:
            wpath, prop = body.rsplit(".", 1)
        else:
            wpath, prop = body, ""
        rec["scope"] = "widget"
        rec["widget_path"] = wpath
        rec["property"] = prop
    elif loc.startswith("default:"):
        body = loc[len("default:"):]
        if "." in body:
            cdo, prop = body.rsplit(".", 1)
        else:
            cdo, prop = body, ""
        full = cdo[len("Default__"):] if cdo.startswith("Default__") else cdo
        if "." in full:
            # Nested struct CDO, e.g. Default__WB_CommonDialogue_ForSearch_C.InteractPointData
            owner, struct = full.split(".", 1)
            rec["cdo_class"] = owner
            rec["cdo_struct"] = struct
        else:
            rec["cdo_class"] = full
        rec["scope"] = "default"
        rec["property"] = prop
    return rec


def normalize_ref_value(raw: dict[str, Any], resolver: RefResolver) -> dict[str, Any]:
    res = resolver.resolve_local_ref(raw)
    out: dict[str, Any] = {
        "name": res.get("name"),
        "class": res.get("class"),
        "ue_path": res.get("ue_path"),
        "kind": res.get("kind"),
        "status": res.get("status"),
    }
    declared = res.get("declared_class")
    if declared != res.get("class"):
        out["declared_class"] = declared
    for key in sorted(res.keys()):
        if key in {"name", "class", "declared_class", "ue_path", "kind", "status"}:
            continue
        out[key] = res[key]
    return out


def normalize_property_value(
    value: Any,
    resolver: RefResolver,
    loc_index: dict[str, Any],
    missing_keys: list[str],
) -> Any:
    if isinstance(value, dict):
        if is_ftext_dict(value):
            return normalize_ftext(value, loc_index, missing_keys)
        if is_ref_dict(value):
            return normalize_ref_value(value, resolver)
        return {
            k: normalize_property_value(v, resolver, loc_index, missing_keys)
            for k, v in value.items()
        }
    if isinstance(value, list):
        return [normalize_property_value(v, resolver, loc_index, missing_keys) for v in value]
    return value


def normalize_slot(slot: dict[str, Any] | None) -> dict[str, Any] | None:
    if slot is None:
        return None
    out: dict[str, Any] = {
        "class": slot.get("class"),
        "order": slot.get("order", 0),
    }
    if "export_index" in slot:
        out["export_index"] = slot["export_index"]
    if "padding" in slot:
        p = slot["padding"]
        out["padding"] = {
            "left": p.get("left", 0.0),
            "top": p.get("top", 0.0),
            "right": p.get("right", 0.0),
            "bottom": p.get("bottom", 0.0),
        }
    if "horizontal_alignment" in slot:
        out["horizontal_alignment"] = strip_enum(slot["horizontal_alignment"], "EHorizontalAlignment::HAlign_")
    if "vertical_alignment" in slot:
        out["vertical_alignment"] = strip_enum(slot["vertical_alignment"], "EVerticalAlignment::VAlign_")
    if "size" in slot:
        size = slot["size"] or {}
        out["size"] = {
            "rule": strip_enum(size.get("rule", ""), "ESlateSizeRule::").lower(),
            "value": size.get("value", 0.0),
        }
    if "row" in slot or "column" in slot or "layer" in slot:
        out["row"] = slot.get("row", 0)
        out["column"] = slot.get("column", 0)
        out["layer"] = slot.get("layer", 0)
    if slot.get("class") == "CanvasPanelSlot":
        ld = slot.get("layout_data") or {}
        anchors = ld.get("anchors") or {}
        amin = anchors.get("min") or {}
        amax = anchors.get("max") or {}
        offsets = ld.get("offsets") or {}
        alignment = ld.get("alignment") or {}
        out["layout_data"] = {
            "anchors": {
                "min": {"x": amin.get("x", 0.0), "y": amin.get("y", 0.0)},
                "max": {"x": amax.get("x", 0.0), "y": amax.get("y", 0.0)},
            },
            "offsets": {
                "left": offsets.get("left", 0.0),
                "top": offsets.get("top", 0.0),
                "right": offsets.get("right", 0.0),
                "bottom": offsets.get("bottom", 0.0),
            },
            "alignment": {"x": alignment.get("x", 0.0), "y": alignment.get("y", 0.0)},
        }
        out["auto_size"] = slot.get("auto_size", False)
        out["z_order"] = slot.get("z_order", 0)
    return out


def is_ui_nav_hierarchy(hierarchy: list[str]) -> bool:
    return any(str(h).startswith("UINav") for h in (hierarchy or []))


def normalize_widget_node(
    wd: dict[str, Any],
    resolver: RefResolver,
    loc_index: dict[str, Any],
    missing_keys: list[str],
) -> dict[str, Any]:
    raw_props = wd.get("properties") or {}
    props = normalize_property_value(raw_props, resolver, loc_index, missing_keys)
    ui_nav = is_ui_nav_hierarchy(wd.get("class_hierarchy") or [])
    node: dict[str, Any] = {
        "path": wd["path"],
        "name": wd["name"],
        "export_index": wd.get("export_index"),
        "class": wd["class"],
        "class_hierarchy": list(wd.get("class_hierarchy") or []),
        "parent": wd.get("parent"),
        "depth": wd.get("depth"),
        "slot": normalize_slot(wd.get("slot")),
        "visibility": normalize_visibility(wd.get("visibility")),
        "render_opacity": wd.get("render_opacity", 1.0),
        "properties": props,
        "children": list(wd.get("children") or []),
    }
    if wd.get("b_is_variable"):
        node["b_is_variable"] = True
    if "text" in wd:
        node["text"] = normalize_ftext(wd["text"], loc_index, missing_keys)
    if "font" in wd:
        node["font"] = normalize_property_value(wd["font"], resolver, loc_index, missing_keys)
    if "render_transform" in wd:
        node["render_transform"] = normalize_property_value(wd["render_transform"], resolver, loc_index, missing_keys)
    if "render_transform_pivot" in wd:
        node["render_transform_pivot"] = normalize_property_value(
            wd["render_transform_pivot"], resolver, loc_index, missing_keys
        )

    nav_prop = props.get("Navigation")
    if isinstance(nav_prop, dict):
        node["navigation"] = {
            "present": True,
            "class": "WidgetNavigation",
            "widget_navigation": nav_prop.get("name"),
            "export_index": nav_prop.get("export_index"),
            "rules_extracted": False,
        }

    if "IsFocusable" in raw_props:
        focusable = bool(raw_props["IsFocusable"])
        source = "explicit"
    else:
        native_focusable = any(h in FOCUSABLE_NATIVE for h in (wd.get("class_hierarchy") or []))
        focused_default = ui_nav or native_focusable
        focusable = bool(focused_default)
        source = "inferred_class" if focused_default else "class_default"
    node["focus"] = {
        "focusable": focusable,
        "source": source,
        "ui_nav": bool(ui_nav),
    }
    return node


# ---------------------------------------------------------------------------
# Animations and dynamic bindings
# ---------------------------------------------------------------------------


def normalize_easing(easing: dict[str, Any] | None) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key in sorted((easing or {}).keys()):
        val = (easing or {})[key]
        if isinstance(val, dict):
            out[key] = {"name": val.get("name"), "class": val.get("class")}
        else:
            out[key] = val
    return out


def normalize_extra(extra: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, val in (extra or {}).items():
        if key == "Enum" and isinstance(val, dict):
            out["enum"] = val.get("name")
        elif isinstance(val, dict) and is_ref_dict(val):
            out[key] = {"name": val.get("name"), "class": val.get("class"), "ue_path": val.get("path")}
        else:
            out[key] = val
    return out


def normalize_section(section: dict[str, Any]) -> dict[str, Any]:
    channels_out: dict[str, list[dict[str, Any]]] = {}
    for cname, chans in (section.get("channels") or {}).items():
        out_chans: list[dict[str, Any]] = []
        for ch in chans or []:
            c: dict[str, Any] = {
                "pre_infinity_extrap": ch.get("pre_infinity_extrap"),
                "post_infinity_extrap": ch.get("post_infinity_extrap"),
                "has_default_value": ch.get("has_default_value"),
                "default_value": ch.get("default_value"),
                "keys": list(ch.get("keys") or []),
            }
            if "tick_resolution" in ch:
                c["tick_resolution"] = ch["tick_resolution"]
            if "enum" in ch:
                ev = ch["enum"]
                c["enum"] = ev.get("name") if isinstance(ev, dict) else ev
            out_chans.append(c)
        channels_out[cname] = out_chans
    return {
        "export": section.get("export"),
        "export_index": section.get("export_index"),
        "class": section.get("class"),
        "signature": section.get("signature"),
        "range": section.get("range"),
        "easing": normalize_easing(section.get("easing")),
        "properties": section.get("properties") or {},
        "channels": channels_out,
    }


def normalize_animation(anim: dict[str, Any]) -> dict[str, Any]:
    bindings_out: list[dict[str, Any]] = []
    for binding in anim.get("bindings") or []:
        tracks_out: list[dict[str, Any]] = []
        for track in binding.get("tracks") or []:
            pb = track.get("property_binding") or {}
            tr: dict[str, Any] = {
                "export": track.get("export"),
                "export_index": track.get("export_index"),
                "class": track.get("class"),
                "property": {
                    "name": pb.get("property_name"),
                    "path": pb.get("property_path"),
                    "use_class_lookup": pb.get("use_class_lookup"),
                },
                "section_count": track.get("section_count", len(track.get("sections") or [])),
                "sections": [normalize_section(s) for s in (track.get("sections") or [])],
            }
            if track.get("signature") is not None:
                tr["signature"] = track["signature"]
            if track.get("extra"):
                tr["extra"] = normalize_extra(track["extra"])
            tracks_out.append(tr)
        bindings_out.append({
            "object_guid": binding.get("object_guid"),
            "widget": binding.get("widget_name"),
            "track_count": binding.get("track_count", len(tracks_out)),
            "tracks": tracks_out,
        })

    anim_bindings: list[dict[str, Any]] = []
    for ab in anim.get("animation_bindings") or []:
        db = ab.get("dynamic_binding") or {}
        fn = db.get("function")
        rp = db.get("resolve_params_property") or {}
        dynamic = None
        if fn is not None or rp.get("path") or rp.get("resolved_owner") is not None:
            dynamic = {
                "function": fn.get("name") if isinstance(fn, dict) else fn,
                "resolve_params_path": rp.get("path") or [],
                "resolved_owner": rp.get("resolved_owner"),
            }
        anim_bindings.append({
            "widget": ab.get("widget_name"),
            "slot_widget": ab.get("slot_widget_name"),
            "guid": ab.get("animation_guid"),
            "is_root_widget": ab.get("is_root_widget"),
            "dynamic_binding": dynamic,
        })

    possessables = [
        {
            "name": p.get("name"),
            "guid": p.get("guid"),
            "parent_guid": p.get("parent_guid"),
            "tags": list(p.get("tags") or []),
        }
        for p in (anim.get("possessables") or [])
    ]

    return {
        "name": anim.get("name"),
        "export_index": anim.get("export_index"),
        "display_label": anim.get("display_label"),
        "signature": anim.get("signature"),
        "movie_scene": anim.get("movie_scene"),
        "playback_range": anim.get("playback_range"),
        "display_rate": anim.get("display_rate"),
        "possessables": possessables,
        "animation_bindings": anim_bindings,
        "bindings": bindings_out,
    }


def animation_metrics(anim: dict[str, Any]) -> dict[str, int]:
    tracks = 0
    sections = 0
    channels = 0
    keys = 0
    for b in anim.get("bindings") or []:
        for t in b.get("tracks") or []:
            tracks += 1
            for s in t.get("sections") or []:
                sections += 1
                for chs in (s.get("channels") or {}).values():
                    for ch in chs or []:
                        channels += 1
                        keys += len(ch.get("keys") or [])
    return {
        "tracks": tracks,
        "sections": sections,
        "channels": channels,
        "keys": keys,
        "animation_bindings": len(anim.get("animation_bindings") or []),
        "possessables": len(anim.get("possessables") or []),
    }


def normalize_dynamic_bindings(wb: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for obj in wb.get("dynamic_binding_objects") or []:
        bindings: list[dict[str, Any]] = []
        props = obj.get("properties") or {}
        for prop_name in sorted(props.keys()):
            val = props[prop_name]
            if isinstance(val, list):
                for entry in val:
                    if isinstance(entry, dict):
                        bindings.append({
                            "array_property": prop_name,
                            "component": entry.get("ComponentPropertyName"),
                            "delegate": entry.get("DelegatePropertyName"),
                            "function": entry.get("FunctionNameToBind"),
                        })
                    else:
                        bindings.append({"array_property": prop_name, "raw": entry})
            else:
                bindings.append({"array_property": prop_name, "raw": val})
        out.append({
            "export": obj.get("export"),
            "export_index": obj.get("export_index"),
            "class": obj.get("class"),
            "bindings": bindings,
        })
    return out


# ---------------------------------------------------------------------------
# Input loading and validation
# ---------------------------------------------------------------------------


FIXED_INPUTS = (
    "analysis/ui/layouts/index.json",
    "analysis/ui/layouts/screens.json",
    "analysis/textures/texture_inventory.json",
    "analysis/fonts/font_inventory.json",
    "analysis/audio/audio_inventory.json",
    "analysis/audio/extracted_manifest.json",
    "analysis/text/localization_map.json",
    "analysis/gameplay/extracted/data/game_levels.json",
)


def file_record(repo: Path, rel: str) -> dict[str, Any]:
    path = repo / rel
    try:
        data = path.read_bytes()
    except FileNotFoundError as exc:
        raise CompileError(f"missing input: {rel}") from exc
    return {"path": rel.replace("\\", "/"), "bytes": len(data), "sha256": sha256_bytes(data)}


def load_source_bundle(repo: Path) -> dict[str, Any]:
    index = load_json(repo / "analysis/ui/layouts/index.json")
    screens_doc = load_json(repo / "analysis/ui/layouts/screens.json")
    if index.get("schema") != "dgps4.ui_layout_index/1":
        raise CompileError(f"unexpected index schema: {index.get('schema')!r}")
    if screens_doc.get("schema") != "dgps4.ui_layout_screen_map/1" and screens_doc.get("schema") != "dgps4.ui_layout_screens/1":
        raise CompileError(f"unexpected screens schema: {screens_doc.get('schema')!r}")

    raw_packages: dict[str, dict[str, Any]] = {}
    layouts_root = repo / "analysis/ui/layouts"
    index_pkgs = index.get("packages") or []
    for pkg in index_pkgs:
        asset_name = pkg["asset_name"]
        if asset_name in raw_packages:
            raise CompileError(f"duplicate package asset_name in index: {asset_name}")
        rel = f"analysis/ui/layouts/{pkg['widget_output'].replace(chr(92), '/')}"
        doc = load_json(repo / rel)
        if doc.get("schema") != "dgps4.ui_widget_layout/1":
            raise CompileError(f"{rel}: unexpected schema {doc.get('schema')!r}")
        if doc.get("asset_name") != asset_name or doc.get("package") != pkg.get("package"):
            raise CompileError(f"{rel}: asset_name/package mismatch with index")
        if doc.get("file") != pkg.get("file"):
            raise CompileError(f"{rel}: file mismatch with index")
        c = doc.get("counts") or {}
        if c.get("widgets") != len(doc.get("widgets") or []):
            raise CompileError(f"{rel}: widget count mismatch ({c.get('widgets')} != {len(doc.get('widgets') or [])})")
        if c.get("texts") != len(doc.get("texts") or []):
            raise CompileError(f"{rel}: text count mismatch")
        if c.get("animations") != len(doc.get("animations") or []):
            raise CompileError(f"{rel}: animation count mismatch")
        if c.get("asset_refs") != len(doc.get("asset_refs") or []):
            raise CompileError(f"{rel}: asset_refs count mismatch")
        actual_slots = sum(1 for w in (doc.get("widgets") or []) if w.get("slot"))
        if c.get("widget_slots") != actual_slots:
            raise CompileError(f"{rel}: widget_slots count mismatch ({c.get('widget_slots')} != {actual_slots})")
        for problem_key in ("orphan_widget_paths", "unresolved_refs", "issues"):
            if doc.get(problem_key):
                raise CompileError(f"{rel}: non-empty {problem_key}: {doc[problem_key]!r}")
        for w in doc.get("widgets") or []:
            if not w.get("reachable_from_root", True):
                raise CompileError(f"{rel}: unreachable widget {w.get('path')!r}")
        raw_packages[asset_name] = doc

    counts = index.get("counts") or {}
    if len(index_pkgs) != counts.get("packages"):
        raise CompileError("index package list length != counts.packages")
    sums: Counter = Counter()
    for doc in raw_packages.values():
        c = doc.get("counts") or {}
        for key in ("exports", "widgets", "widgets_reachable", "slot_exports", "widget_slots",
                    "texts", "animations", "asset_refs", "unresolved_refs", "issues"):
            sums[key] += c.get(key, 0)
    for key in ("exports", "widgets", "widgets_reachable", "slot_exports", "widget_slots",
                "texts", "animations", "asset_refs", "unresolved_refs", "issues"):
        expected = counts.get(key)
        if expected is not None and sums[key] != expected:
            raise CompileError(f"index count mismatch for {key}: sum={sums[key]} index={expected}")

    # Screen membership validation and bundle screen entries.
    screen_order = list(screens_doc.get("screen_order") or [])
    if len(screen_order) != len(set(screen_order)):
        raise CompileError("duplicate screen id in screen_order")
    raw_screens = {sc["id"]: sc for sc in (screens_doc.get("screens") or [])}
    unknown_sc = set(raw_screens) - set(screen_order)
    if unknown_sc:
        raise CompileError(f"screens not listed in screen_order: {sorted(unknown_sc)}")
    primary_of: dict[str, str] = {}
    secondary_of: dict[str, list[str]] = defaultdict(list)
    for sid in screen_order:
        sc = raw_screens.get(sid)
        if not sc:
            continue
        for p in sc.get("primary_packages") or []:
            an = p["asset_name"]
            if an in primary_of:
                raise CompileError(f"package {an} is primary in both {primary_of[an]} and {sid}")
            primary_of[an] = sid
        for p in sc.get("secondary_packages") or []:
            an = p["asset_name"]
            if sid not in secondary_of[an]:
                secondary_of[an].append(sid)
    for pkg in index_pkgs:
        an = pkg["asset_name"]
        if primary_of.get(an) != pkg.get("screen_primary"):
            raise CompileError(f"{an}: screens.json primary {primary_of.get(an)!r} != index {pkg.get('screen_primary')!r}")
        expected_groups = {p for p in [primary_of.get(an), *secondary_of.get(an, [])] if p}
        if set(pkg.get("screen_groups") or []) != expected_groups:
            raise CompileError(f"{an}: screen groups mismatch: {pkg.get('screen_groups')} != {sorted(expected_groups)}")

    screens_bundle: list[dict[str, Any]] = []
    for order, sid in enumerate(screen_order):
        sc = raw_screens.get(sid) or {}
        primary = [p["asset_name"] for p in (sc.get("primary_packages") or [])]
        secondary = [p["asset_name"] for p in (sc.get("secondary_packages") or [])]
        combined = list(primary)
        for an in secondary:
            if an not in combined:
                combined.append(an)
        package_count = sc.get("package_count", len(combined))
        if package_count != len(combined):
            raise CompileError(f"screen {sid}: package_count mismatch")
        totals = sc.get("totals") or {
            "widgets": 0, "widget_slots": 0, "texts": 0, "animations": 0, "asset_refs": 0,
        }
        screens_bundle.append({
            "id": sid,
            "order": order,
            "package_count": package_count,
            "primary_packages": primary,
            "secondary_packages": secondary,
            "packages": combined,
            "totals": totals,
            "empty": package_count == 0,
        })

    # Provenance input list (fixed inputs + external datasets + widget layouts).
    widget_rels = sorted(
        f"analysis/ui/layouts/{pkg['widget_output'].replace(chr(92), '/')}"
        for pkg in index_pkgs
    )
    input_rels = sorted(set(FIXED_INPUTS) | set(widget_rels) | {spec[2] for spec in EXTERNAL_DATASETS.values()})
    input_records = [file_record(repo, rel) for rel in input_rels]
    digest_lines = "".join(f"{r['path']}:{r['sha256']}\n" for r in input_records)
    input_digest = sha256_bytes(digest_lines.encode("utf-8"))

    return {
        "index": index,
        "screens_doc": screens_doc,
        "screens": screens_bundle,
        "raw_packages": raw_packages,
        "index_pkgs": index_pkgs,
        "primary_of": primary_of,
        "secondary_of": dict(secondary_of),
        "input_records": input_records,
        "input_digest": input_digest,
    }


# ---------------------------------------------------------------------------
# Localization and levels
# ---------------------------------------------------------------------------


def build_localization(
    loc_map_doc: dict[str, Any],
    raw_packages: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    key_index = loc_map_doc.get("key_index") or {}
    occurrences: Counter = Counter()
    packages_for: dict[str, set[str]] = defaultdict(set)
    source_tables: dict[str, set[str]] = defaultdict(set)
    missing: list[str] = []
    for asset_name in sorted(raw_packages):
        doc = raw_packages[asset_name]
        for t in doc.get("texts") or []:
            if t.get("history_type") == "StringTableEntry" or t.get("table") is not None:
                key = t.get("key", "")
                occurrences[key] += 1
                packages_for[key].add(asset_name)
                if t.get("table"):
                    source_tables[key].add(t["table"])
                if key not in key_index and key not in missing:
                    missing.append(key)
    text_keys: dict[str, Any] = {}
    used_tables: set[str] = set()
    for key in sorted(occurrences):
        lk = key_index.get(key)
        table = lk.get("table") if lk else None
        if table:
            used_tables.add(table)
        text_keys[key] = {
            "table": table,
            "namespace": lk.get("namespace", "") if lk else "",
            "occurrences": occurrences[key],
            "packages": sorted(packages_for[key]),
            "source_tables": sorted(source_tables[key]),
        }
    loc_tables = {
        t.get("table"): t.get("asset_path")
        for t in (loc_map_doc.get("tables") or [])
        if isinstance(t, dict) and t.get("table")
    }
    languages = []
    for lang in (loc_map_doc.get("languages") or []):
        if isinstance(lang, dict):
            languages.append(lang.get("id"))
        elif isinstance(lang, str):
            languages.append(lang)
    by_table = Counter(v["table"] for v in text_keys.values() if v.get("table"))
    return {
        "source": "analysis/text/localization_map.json",
        "languages": languages,
        "language_count": len(languages),
        "used_tables": {
            t: {"asset_path": loc_tables.get(t)}
            for t in sorted(used_tables)
        },
        "text_keys": text_keys,
        "missing_keys": sorted(missing),
        "counts": {
            "keys": len(text_keys),
            "occurrences": sum(occurrences.values()),
            "by_logical_table": sorted_counter(by_table),
        },
    }


LEVEL_UI_SCREEN_GROUPS = {
    "gameplay": {
        "screens": [
            "main_hud", "bar_drink", "result", "choice", "search_mode",
            "game_over", "common_ui", "fx_misc", "engine_common",
        ],
        "basis": (
            "inferred from screen ids and widget folders (MainGame, SearchMode, "
            "result/choice screens); game_levels.json contains no serialized "
            "screen or widget references"
        ),
    },
    "shell": {
        "screens": [
            "boot", "title", "game_menu", "settings", "ending", "comic", "tips",
        ],
        "basis": (
            "inferred shared front-end/menu/story screens reachable across the "
            "level flow; game_levels.json contains no serialized screen links"
        ),
    },
}


def build_levels(repo: Path, screens_bundle: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    gl = load_json(repo / "analysis/gameplay/extracted/data/game_levels.json")
    assets = gl.get("assets") or []
    screen_ids = {s["id"] for s in screens_bundle}
    for group in LEVEL_UI_SCREEN_GROUPS.values():
        missing = [s for s in group["screens"] if s not in screen_ids]
        if missing:
            raise CompileError(f"level UI screen group references unknown screens: {missing}")
    levels: list[dict[str, Any]] = []
    for asset in assets:
        name = asset.get("name")
        props = asset.get("properties") or {}
        idx_raw = props.get("LevelIndex")
        if idx_raw is not None:
            level_index = idx_raw
            idx_source = "explicit"
        else:
            m = re.search(r"(\d+)$", str(name))
            level_index = int(m.group(1)) if m else None
            idx_source = "inferred_from_asset_name"
        rounds = []
        for r in props.get("Rounds") or []:
            if isinstance(r, dict):
                rounds.append({
                    "internal_level": r.get("InternalLevel"),
                    "fam_table_level": r.get("FamTableLevel"),
                    "fam_alcohol_max": r.get("FamAlcoholMax"),
                    "reroll_cost_base_override": r.get("RerollCostBaseOverride"),
                })
        adv = props.get("AdvanceCondition") or {}
        req_keys = []
        for ki in adv.get("RequiredKeyItems") or []:
            if isinstance(ki, dict) and ki.get("asset"):
                req_keys.append(ki["asset"])
        fam_items = []
        for fi in props.get("FamSkillItems") or []:
            if isinstance(fi, dict):
                skill = fi.get("SkillItem") or {}
                fam_items.append({
                    "asset": skill.get("asset") if isinstance(skill, dict) else skill,
                    "weight": fi.get("Weight"),
                    "weight_scaling": fi.get("WeightScaling"),
                    "change_cost": fi.get("ChangeCost"),
                })
        combos = []
        for fc in props.get("FamSkillCombos") or []:
            if isinstance(fc, dict):
                skill = fc.get("SkillItem") or {}
                partner = fc.get("PartnerSkillItem") or {}
                combos.append({
                    "random_pair": fc.get("bRandomPair"),
                    "skill_item": skill.get("asset") if isinstance(skill, dict) else skill,
                    "partner_skill_item": partner.get("asset") if isinstance(partner, dict) else partner,
                    "weight": fc.get("Weight"),
                    "weight_scaling": fc.get("WeightScaling"),
                    "change_cost": fc.get("ChangeCost"),
                })
        battle_bgm = []
        for bb in props.get("BattleBGMByAlcohol") or []:
            if isinstance(bb, dict):
                snd = bb.get("Sound") or {}
                battle_bgm.append({
                    "min_alcohol": bb.get("MinAlcohol"),
                    "sound": snd.get("asset") if isinstance(snd, dict) else snd,
                })
        lost_on_start = []
        for ki in props.get("KeyItemsLostOnLevelStart") or []:
            if isinstance(ki, dict) and ki.get("asset"):
                lost_on_start.append(ki["asset"])
        returned_on_win = []
        for kr in props.get("KeyItemsReturnedOnWin") or []:
            if isinstance(kr, dict):
                returned_on_win.append({
                    "level_win_count": kr.get("LevelWinCount"),
                    "key_items": [
                        k.get("asset") for k in (kr.get("KeyItems") or [])
                        if isinstance(k, dict) and k.get("asset")
                    ],
                })
        advance = {
            "enabled": adv.get("bEnabled"),
            "required_key_item_assets": req_keys,
            "required_level_win_count": adv.get("RequiredLevelWinCount"),
            "require_script_approval": adv.get("bRequireScriptApproval", False),
        }
        rec: dict[str, Any] = {
            "name": name,
            "asset": asset.get("asset"),
            "class": asset.get("className"),
            "level_index": level_index,
            "level_index_source": idx_source,
            "round_count": len(rounds),
            "rounds": rounds,
            "advance_condition": advance,
            "search_bgm": (props.get("SearchBGM") or {}).get("asset") if isinstance(props.get("SearchBGM"), dict) else None,
            "level_look": (props.get("LevelLook") or {}).get("asset") if isinstance(props.get("LevelLook"), dict) else None,
            "reroll_cost_base": props.get("RerollCostBase"),
            "battle_bgm_by_alcohol": battle_bgm,
            "key_items_lost_on_level_start": lost_on_start,
            "key_items_returned_on_win": returned_on_win,
            "fam_skill_item_count": len(fam_items),
            "fam_skill_items": fam_items,
            "fam_skill_combo_base_chance": props.get("FamSkillComboBaseChance"),
            "fam_skill_combos": combos,
            "ui_screen_groups": sorted(LEVEL_UI_SCREEN_GROUPS.keys()),
            "ui_screen_groups_basis": "inferred_no_serialized_level_screen_links",
        }
        if "SearchFamTexture" in props:
            sft = props.get("SearchFamTexture")
            rec["search_fam_texture"] = sft.get("asset") if isinstance(sft, dict) else sft
        levels.append(rec)
    levels.sort(key=lambda x: (x["level_index"] if x["level_index"] is not None else 999, str(x["name"])))
    info = {
        "ui_screen_groups": LEVEL_UI_SCREEN_GROUPS,
        "levels": len(levels),
        "basis": (
            "No serialized widget/screen references exist in game_levels.json; "
            "each level maps to the shared gameplay and shell screen groups, "
            "with per-level rules/keys kept from the extracted level assets."
        ),
    }
    return levels, info


# ---------------------------------------------------------------------------
# Asset-reference aggregation and reference integrity
# ---------------------------------------------------------------------------


def aggregate_refs(
    raw_packages: dict[str, dict[str, Any]],
    resolver: RefResolver,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    groups: dict[tuple[Any, Any, Any], dict[str, Any]] = {}
    for asset_name in sorted(raw_packages):
        doc = raw_packages[asset_name]
        for entry in doc.get("asset_refs") or []:
            key = (entry.get("kind"), entry.get("class"), entry.get("path"))
            g = groups.get(key)
            if g is None:
                g = {
                    "name": entry.get("name"),
                    "class": entry.get("class"),
                    "kind": entry.get("kind"),
                    "ue_path": entry.get("path"),
                    "entries": 0,
                    "referenced_by": [],
                    "packages": set(),
                }
                groups[key] = g
            g["entries"] += 1
            for rb in entry.get("referenced_by") or []:
                g["referenced_by"].append(rb)
            g["packages"].add(asset_name)

    # Deterministic pre-resolution order so asset registries are stable.
    ordered_keys = sorted(groups.keys(), key=lambda k: (str(k[1] or ""), str(k[2] or ""), str(k[0] or ""), str(k[1] or "")))
    for key in ordered_keys:
        g = groups[key]
        resolver.resolve(g["class"], g["name"], g["ue_path"], g["kind"] or "object_ref")

    refs: list[dict[str, Any]] = []
    for key in ordered_keys:
        g = groups[key]
        res = resolver.resolve(g["class"], g["name"], g["ue_path"], g["kind"] or "object_ref")
        rec: dict[str, Any] = {
            "name": g["name"],
            "declared_class": g["class"],
            "class": res.get("class"),
            "kind": g["kind"],
            "ue_path": g["ue_path"],
            "occurrences": len(g["referenced_by"]),
            "asset_ref_entries": g["entries"],
            "packages": sorted(g["packages"]),
            "referenced_by": sorted(g["referenced_by"]),
        }
        for k in sorted(res.keys()):
            if k in {"name", "class", "declared_class", "ue_path", "kind"}:
                continue
            rec[k] = res[k]
        refs.append(rec)
    return refs, groups


def is_resolved_ref(ref: dict[str, Any]) -> bool:
    return ref.get("status") in RESOLVED_STATUSES


def is_explained_unresolved_ref(ref: dict[str, Any]) -> bool:
    return (
        ref.get("status") in EXPLAINED_UNRESOLVED_STATUSES
        and isinstance(ref.get("reason_code"), str)
        and bool(ref.get("reason_code"))
    )


def is_unexplained_ref(ref: dict[str, Any]) -> bool:
    return not (is_resolved_ref(ref) or is_explained_unresolved_ref(ref))


# ---------------------------------------------------------------------------
# Package normalization and bundle/report assembly
# ---------------------------------------------------------------------------


def normalize_package(
    pkg: dict[str, Any],
    doc: dict[str, Any],
    primary_of: dict[str, str],
    secondary_of: dict[str, list[str]],
    loc_index: dict[str, Any],
    resolver: RefResolver,
    missing_keys: list[str],
    bad_text_bindings: list[dict[str, Any]],
    default_cdo_mismatches: list[dict[str, Any]],
) -> tuple[dict[str, Any], dict[str, Any]]:
    asset_name = pkg["asset_name"]
    raw_widgets = doc.get("widgets") or []
    nodes: list[dict[str, Any]] = []
    widget_paths: set[str] = set()
    for wd in raw_widgets:
        node = normalize_widget_node(wd, resolver, loc_index, missing_keys)
        nodes.append(node)
        widget_paths.add(node["path"])
    if len(widget_paths) != len(nodes):
        raise CompileError(f"{asset_name}: duplicate widget paths")
    for node in nodes:
        for child in node["children"]:
            if child not in widget_paths:
                raise CompileError(f"{asset_name}: child path not in widget list: {child!r}")
        if node["parent"] is not None and node["parent"] not in widget_paths:
            raise CompileError(f"{asset_name}: parent path not in widget list: {node['parent']!r}")

    texts: list[dict[str, Any]] = []
    for raw_t in doc.get("texts") or []:
        rec = normalize_text_entry(raw_t, loc_index, missing_keys)
        if rec["scope"] == "widget":
            if rec.get("widget_path") not in widget_paths:
                bad_text_bindings.append({
                    "package": asset_name,
                    "location": rec["location"],
                    "reason": "widget_path_not_found",
                })
        elif rec["scope"] == "default":
            if rec.get("cdo_class") != pkg.get("class"):
                info = {
                    "package": asset_name,
                    "location": rec["location"],
                    "reason": "cdo_class_mismatch",
                    "cdo_class": rec.get("cdo_class"),
                    "package_class": pkg.get("class"),
                }
                default_cdo_mismatches.append(info)
                bad_text_bindings.append(info)
        else:
            bad_text_bindings.append({
                "package": asset_name,
                "location": rec["location"],
                "reason": "unknown_location_scope",
            })
        texts.append(rec)

    animations = [normalize_animation(a) for a in (doc.get("animations") or [])]
    anim_totals: Counter = Counter()
    for anim in animations:
        anim_totals.update(animation_metrics(anim))

    wb = doc.get("widget_blueprint") or {}
    dynamic_bindings = normalize_dynamic_bindings(wb)
    dynamic_entry_count = sum(len(d.get("bindings") or []) for d in dynamic_bindings)
    animation_names = list(wb.get("animation_names") or [a.get("name") for a in animations])

    primary = primary_of.get(asset_name) or (doc.get("screens") or {}).get("primary")
    secondary = list(secondary_of.get(asset_name) or [])
    groups = list(pkg.get("screen_groups") or [])
    runtime_path = compute_widget_runtime_path(asset_name)
    validate_idpath(runtime_path)

    ui_nav_widgets = sum(1 for n in nodes if (n.get("focus") or {}).get("ui_nav"))
    focusable_widgets = sum(1 for n in nodes if (n.get("focus") or {}).get("focusable"))
    explicit_focusable = sum(1 for n in nodes if (n.get("focus") or {}).get("source") == "explicit")
    explicit_focusable_false = sum(
        1 for n in nodes
        if (n.get("focus") or {}).get("source") == "explicit" and not (n.get("focus") or {}).get("focusable")
    )
    inferred_focusable = sum(1 for n in nodes if (n.get("focus") or {}).get("source") == "inferred_class")
    navigation_widgets = sum(1 for n in nodes if "navigation" in n)
    inline_texts = sum(1 for n in nodes if "text" in n)
    font_nodes = sum(1 for n in nodes if "font" in n)
    root_widget = doc.get("root_widget")
    root_widget_class = pkg.get("root_widget_class")
    if root_widget_class is None and root_widget in widget_paths:
        for n in nodes:
            if n["path"] == root_widget:
                root_widget_class = n["class"]
                break

    text_by_scope = Counter(t.get("scope") for t in texts)
    text_by_kind = Counter(t.get("kind") for t in texts)
    text_by_history = Counter(t.get("history_type") for t in texts)
    slot_classes = Counter(n["slot"]["class"] for n in nodes if n.get("slot"))

    pkg_record: dict[str, Any] = {
        "asset_name": asset_name,
        "package": pkg["package"],
        "file": pkg["file"],
        "class": pkg.get("class"),
        "parent_class": pkg.get("parent_class"),
        "class_hierarchy": list(pkg.get("class_hierarchy") or doc.get("class_hierarchy") or []),
        "runtime_path": runtime_path,
        "screens": {
            "primary": primary,
            "secondary": secondary,
            "groups": groups,
        },
        "root_widget": root_widget,
        "root_widget_class": root_widget_class,
        "native_rooted": len(nodes) == 0,
        "counts": {
            "exports": (doc.get("counts") or {}).get("exports"),
            "widgets": len(nodes),
            "widget_slots": sum(slot_classes.values()),
            "texts": len(texts),
            "animations": len(animations),
            "asset_refs": len(doc.get("asset_refs") or []),
            "dynamic_bindings": dynamic_entry_count,
            "navigation_widgets": navigation_widgets,
            "ui_nav_widgets": ui_nav_widgets,
            "focusable_widgets": focusable_widgets,
            "explicit_focusable_widgets": explicit_focusable,
            "explicit_focusable_false": explicit_focusable_false,
            "inferred_focusable_widgets": inferred_focusable,
            "inline_texts": inline_texts,
            "font_nodes": font_nodes,
        },
        "slot_class_counts": sorted_counter(slot_classes),
        "text_counts": {
            "by_scope": sorted_counter(text_by_scope),
            "by_kind": sorted_counter(text_by_kind),
            "by_history": sorted_counter(text_by_history),
        },
        "animation_names": animation_names,
        "widgets": nodes,
        "texts": texts,
        "animations": animations,
        "dynamic_bindings": dynamic_bindings,
    }
    stats = {
        "asset_name": asset_name,
        "widgets": len(nodes),
        "slots": sum(slot_classes.values()),
        "texts": len(texts),
        "text_by_scope": text_by_scope,
        "text_by_kind": text_by_kind,
        "text_by_history": text_by_history,
        "animations": len(animations),
        "animation_tracks": anim_totals.get("tracks", 0),
        "animation_sections": anim_totals.get("sections", 0),
        "animation_channels": anim_totals.get("channels", 0),
        "animation_keys": anim_totals.get("keys", 0),
        "animation_bindings": anim_totals.get("animation_bindings", 0),
        "possessables": anim_totals.get("possessables", 0),
        "asset_ref_entries": len(doc.get("asset_refs") or []),
        "dynamic_binding_packages": 1 if dynamic_bindings else 0,
        "dynamic_binding_entries": dynamic_entry_count,
        "navigation_widgets": navigation_widgets,
        "ui_nav_widgets": ui_nav_widgets,
        "focusable_widgets": focusable_widgets,
        "explicit_focusable": explicit_focusable,
        "explicit_focusable_false": explicit_focusable_false,
        "inferred_focusable": inferred_focusable,
        "inline_texts": inline_texts,
        "font_nodes": font_nodes,
        "slot_classes": slot_classes,
        "native_rooted": 1 if not nodes else 0,
    }
    return pkg_record, stats


def _bundle_conventions() -> dict[str, Any]:
    return {
        "json_encoding": (
            "UTF-8, ensure_ascii=false, indent=2, sorted keys, LF line endings, "
            "single trailing newline; no timestamps or absolute host paths"
        ),
        "runtime_paths": {
            "textures": "textures/ui/<slugged relative path without .png> (UI root stripped; art/ and eventscript/ kept for non-UI sources)",
            "fonts": "fonts/stacks/<snake(composite_font_name)> for composite Font assets; fonts/faces/<snake(face_stem)> for face wrappers and individual faces",
            "sounds": "audio/se/<slug(sound_wave_name)> (lowercase, no extension)",
            "videos": "video/<slugged movie_rel> (keeps .mp4 so loose video entries remain valid)",
            "widgets": "ui/widgets/<lowercase asset_name> (points at a package in this bundle)",
        },
        "idpath": (
            "Every runtime_path obeys the dg.asset-manifest idpath rules "
            "(lowercase ASCII [a-z0-9._-], 3..120 chars, segments <=64, no trailing dots)."
        ),
        "reference_statuses": {
            "resolved": "runtime_path points at a canonical runtime asset path (texture/font/sound/video/widget).",
            "external_dataset": "asset resolves to an already committed extracted gameplay/localization dataset outside this UI bundle (dataset_path + dataset_asset).",
            "not_converted": "reference is known but intentionally not converted; reason_code explains it (materials, Niagara, PaperSprite, Texture2DArray).",
            "runtime_owned": "runtime object with no standalone payload; reason_code explains it (MediaPlayer; local WidgetNavigation subobject).",
            "engine_internal": "engine script/enum reference (ESlateVisibility); not a game data asset.",
            "missing/unresolved": "would be reported as unexplained (must be 0).",
        },
        "normalization": {
            "visibility": "ESlateVisibility:: prefix stripped (Visible, HitTestInvisible, Collapsed, SelfHitTestInvisible, Hidden).",
            "slot_alignment": "EHorizontalAlignment::HAlign_ / EVerticalAlignment::VAlign_ prefixes stripped and lowercased; slot size rule ESlateSizeRule:: stripped and lowercased.",
            "ftext": "Normalized to kind=string_table|literal|culture_invariant with logical table/namespace from analysis/text/localization_map.json (source_table retains the DA_LocalizeTextData_* asset name).",
            "object_refs": "Nested object refs become {name,class,ue_path,kind,status} plus runtime_path or reason_code-related fields; inferred None-class refs keep declared_class=null and inferred_class=true.",
            "animations": "Skeletons/curves retained (track property bindings, section ranges/easing names, channel keys); UE path refs in easing are reduced to name/class, channel enum refs to enum name; frame units and display_rate are kept verbatim.",
            "focus": "Node.focus is present on every widget as {focusable,source,ui_nav}; explicit IsFocusable wins (source=explicit), else UINav hierarchy or native Button/CheckBox/Slider/EditableText/ComboBoxString is inferred focusable (source=inferred_class), else class_default.",
            "navigation": "Navigation properties are WidgetNavigation subobject refs; bundle records presence/export_index but e06 layouts do not serialize direction rules (rules_extracted=false).",
        },
        "forward_compatibility": [
            "Texture/font/audio/video converter fragments (x01/x02/x03/x04/x13/r10) must emit these runtime_path values for the referenced assets, or update the x07 path resolver and regenerate this bundle.",
            "External datasets remain at their committed analysis/gameplay/extracted/... paths; they are not copied into this UI bundle and are not declared as UI fragment entries.",
            "Video runtime paths are loose-style video/<rel>.mp4; UI preload fragment only packs this JSON dataset, not video payloads.",
        ],
    }


def compile_all(repo: Path) -> dict[str, Any]:
    repo = Path(repo).resolve()
    src = load_source_bundle(repo)
    index = src["index"]
    raw_packages = src["raw_packages"]

    texture_inv = load_json(repo / "analysis/textures/texture_inventory.json")
    font_inv = load_json(repo / "analysis/fonts/font_inventory.json")
    audio_inv = load_json(repo / "analysis/audio/audio_inventory.json")
    extracted_manifest = load_json(repo / "analysis/audio/extracted_manifest.json")
    loc_map_doc = load_json(repo / "analysis/text/localization_map.json")

    resolver = RefResolver(repo, index, texture_inv, font_inv, audio_inv, extracted_manifest)
    refs, _ref_groups = aggregate_refs(raw_packages, resolver)

    index_by_name = {p["asset_name"]: p for p in src["index_pkgs"]}
    loc_index = loc_map_doc.get("key_index") or {}
    missing_keys: list[str] = []
    bad_text_bindings: list[dict[str, Any]] = []
    cdo_mismatches: list[dict[str, Any]] = []

    packages: dict[str, Any] = {}
    total = Counter()
    slot_counts: Counter = Counter()
    text_scope: Counter = Counter()
    text_kind: Counter = Counter()
    text_hist: Counter = Counter()
    animation_packages = 0
    dynamic_packages = 0
    ui_nav_packages = 0
    native_rooted_packages: list[str] = []

    for asset_name in sorted(raw_packages):
        pkg = index_by_name[asset_name]
        doc = raw_packages[asset_name]
        rec, st = normalize_package(
            pkg, doc, src["primary_of"], src["secondary_of"],
            loc_index, resolver, missing_keys, bad_text_bindings, cdo_mismatches,
        )
        packages[asset_name] = rec
        for key in (
            "widgets", "slots", "texts", "animations", "animation_tracks",
            "animation_sections", "animation_channels", "animation_keys",
            "animation_bindings", "possessables", "asset_ref_entries",
            "dynamic_binding_entries", "navigation_widgets", "ui_nav_widgets",
            "focusable_widgets", "explicit_focusable", "explicit_focusable_false",
            "inferred_focusable", "inline_texts", "font_nodes",
        ):
            total[key] += st.get(key, 0)
        slot_counts.update(st["slot_classes"])
        text_scope.update(st["text_by_scope"])
        text_kind.update(st["text_by_kind"])
        text_hist.update(st["text_by_history"])
        if st["animations"]:
            animation_packages += 1
        if st["dynamic_binding_packages"]:
            dynamic_packages += 1
        if st["ui_nav_widgets"]:
            ui_nav_packages += 1
        if st["native_rooted"]:
            native_rooted_packages.append(asset_name)

    loc_section = build_localization(loc_map_doc, raw_packages)
    missing_loc = sorted(set(loc_section.get("missing_keys") or []) | set(missing_keys))
    loc_section["missing_keys"] = missing_loc
    loc_section["counts"]["keys_resolved"] = sum(1 for v in loc_section["text_keys"].values() if v.get("table"))
    loc_section["counts"]["keys_missing"] = len(missing_loc)

    levels, level_info = build_levels(repo, src["screens"])

    # ---- asset registry summaries ----------------------------------------
    texture_roles = Counter(e.get("role") for e in resolver.texture_assets.values())
    font_face_paths = sorted({
        face["runtime_path"]
        for entry in resolver.font_assets.values()
        for face in (entry.get("faces") or [])
    })
    layer_paths = sorted(
        p for p, e in resolver.texture_assets.items() if e.get("role") == "texture_array_layer"
    )
    sprite_paths = sorted(
        p for p, e in resolver.texture_assets.items() if e.get("role") == "paper_sprite_texture"
    )
    sounds_missing_wav = sorted(
        e.get("name") for e in resolver.sound_assets.values() if not e.get("extracted_wav_path")
    )
    runtime_asset_counts = {
        "textures_total": len(resolver.texture_assets),
        "textures_direct": texture_roles.get("direct", 0),
        "texture_array_layers": len(layer_paths),
        "paper_sprite_textures": len(sprite_paths),
        "fonts_total": len(resolver.font_assets),
        "font_faces_total": len(font_face_paths),
        "sounds_total": len(resolver.sound_assets),
        "videos_total": len(resolver.video_assets),
        "widgets_total": len(resolver.widget_assets),
        "external_datasets_total": len(resolver.external_assets),
    }

    # ---- integrity report -------------------------------------------------
    status_counts = Counter(r.get("status") for r in refs)
    status_occ: Counter = Counter()
    for r in refs:
        status_occ[r.get("status")] += r.get("occurrences", 0)
    reason_counts = Counter(r.get("reason_code") for r in refs if r.get("reason_code"))
    declared_counts = Counter(
        "None" if r.get("declared_class") is None else r.get("declared_class") for r in refs
    )
    effective_counts = Counter(
        "None" if r.get("class") is None else r.get("class") for r in refs
    )
    unresolved_explained = [r for r in refs if is_explained_unresolved_ref(r)]
    unresolved_unexplained = [r for r in refs if is_unexplained_ref(r)]
    resolved_refs = [r for r in refs if is_resolved_ref(r)]
    data_missing = [
        {
            "name": r.get("name"),
            "class": r.get("class"),
            "ue_path": r.get("ue_path"),
            "status": r.get("status"),
            "note": r.get("extra_note"),
        }
        for r in refs
        if r.get("status") in ("missing", "unresolved")
    ]
    integrity_summary: dict[str, Any] = {
        "unique_refs": len(refs),
        "asset_ref_entries": sum(r.get("asset_ref_entries", 0) for r in refs),
        "reference_occurrences": sum(r.get("occurrences", 0) for r in refs),
        "status_counts": sorted_counter(status_counts),
        "status_occurrence_counts": sorted_counter(status_occ),
        "reason_code_counts": sorted_counter(reason_counts),
        "declared_class_counts": sorted_counter(declared_counts),
        "effective_class_counts": sorted_counter(effective_counts),
        "resolved_refs": status_counts.get("resolved", 0),
        "external_dataset_refs": status_counts.get("external_dataset", 0),
        "resolved_or_external_refs": len(resolved_refs),
        "explained_unresolved_refs": len(unresolved_explained),
        "unexplained_unresolved_refs": len(unresolved_unexplained),
        "not_converted_refs": status_counts.get("not_converted", 0),
        "runtime_owned_refs": status_counts.get("runtime_owned", 0),
        "engine_internal_refs": status_counts.get("engine_internal", 0),
        "missing_runtime_assets": len(data_missing),
        "localization_keys_referenced": len(loc_section["text_keys"]),
        "localization_keys_resolved": loc_section["counts"]["keys_resolved"],
        "localization_keys_missing": len(missing_loc),
        "localization_key_occurrences": loc_section["counts"]["occurrences"],
        "text_bindings_total": total["texts"],
        "text_bindings_widget": text_scope.get("widget", 0),
        "text_bindings_default": text_scope.get("default", 0),
        "text_bindings_bad": len(bad_text_bindings),
        "default_cdo_mismatches": len(cdo_mismatches),
        "sounds_without_extracted_wav": len(sounds_missing_wav),
        "related_runtime_assets": {
            "texture_array_layer_paths": len(layer_paths),
            "paper_sprite_texture_paths": len(sprite_paths),
        },
    }

    report: dict[str, Any] = {
        "schema": SCHEMA_REPORT,
        "generator": {
            "tool": GENERATOR,
            "version": GENERATOR_VERSION,
            "producer": PRODUCER,
        },
        "summary": integrity_summary,
        "by_status": integrity_summary["status_counts"],
        "by_reason_code": integrity_summary["reason_code_counts"],
        "by_declared_class": integrity_summary["declared_class_counts"],
        "refs": refs,
        "unexplained": unresolved_unexplained,
        "missing": {
            "runtime_assets": data_missing,
            "localization_keys": missing_loc,
            "text_bindings": bad_text_bindings,
            "sounds_without_extracted_wav": sounds_missing_wav,
        },
        "related_runtime_assets": {
            "texture_array_layer_paths": layer_paths,
            "paper_sprite_texture_paths": sprite_paths,
            "font_face_paths": font_face_paths,
        },
    }

    # ---- bundle summary ---------------------------------------------------
    screens = src["screens"]
    summary: dict[str, Any] = {
        "screens": len(screens),
        "screens_with_packages": sum(1 for s in screens if not s["empty"]),
        "levels": len(levels),
        "packages": len(packages),
        "packages_with_widgets": sum(1 for p in packages.values() if p["counts"]["widgets"] > 0),
        "native_rooted_packages": sorted(native_rooted_packages),
        "widgets": total["widgets"],
        "widget_slots": total["slots"],
        "slot_class_counts": sorted_counter(slot_counts),
        "texts": total["texts"],
        "texts_by_scope": sorted_counter(text_scope),
        "texts_by_kind": sorted_counter(text_kind),
        "texts_by_history": sorted_counter(text_hist),
        "inline_texts": total["inline_texts"],
        "font_nodes": total["font_nodes"],
        "animations": total["animations"],
        "animation_packages": animation_packages,
        "animation_tracks": total["animation_tracks"],
        "animation_sections": total["animation_sections"],
        "animation_channels": total["animation_channels"],
        "animation_keys": total["animation_keys"],
        "animation_bindings": total["animation_bindings"],
        "animation_possessables": total["possessables"],
        "dynamic_binding_packages": dynamic_packages,
        "dynamic_binding_entries": total["dynamic_binding_entries"],
        "navigation_widgets": total["navigation_widgets"],
        "focusable_widgets": total["focusable_widgets"],
        "explicit_focusable_widgets": total["explicit_focusable"],
        "explicit_focusable_false": total["explicit_focusable_false"],
        "inferred_focusable_widgets": total["inferred_focusable"],
        "ui_nav_packages": ui_nav_packages,
        "ui_nav_widgets": total["ui_nav_widgets"],
        "localization_keys": len(loc_section["text_keys"]),
        "localization_keys_missing": len(missing_loc),
        "localization_key_occurrences": loc_section["counts"]["occurrences"],
        "unique_asset_refs": integrity_summary["unique_refs"],
        "asset_ref_entries": integrity_summary["asset_ref_entries"],
        "reference_occurrences": integrity_summary["reference_occurrences"],
        "reference_status_counts": integrity_summary["status_counts"],
        "reference_reason_code_counts": integrity_summary["reason_code_counts"],
        "resolved_or_external_refs": integrity_summary["resolved_or_external_refs"],
        "explained_unresolved_refs": integrity_summary["explained_unresolved_refs"],
        "unexplained_unresolved_refs": integrity_summary["unexplained_unresolved_refs"],
        "runtime_assets": runtime_asset_counts,
    }

    provenance = {
        "task": "x07",
        "source_schema": "dgps4.ui_widget_layout/1",
        "source_screens_schema": src["screens_doc"].get("schema"),
        "input_digest_algorithm": "sha256 over sorted '<path>:<sha256>\\n' lines of inputs",
        "input_digest_sha256": src["input_digest"],
        "input_count": len(src["input_records"]),
        "inputs": src["input_records"],
        "notes": [
            "Compiled from committed e06 layouts (dgps4.ui_widget_layout/1) and committed analysis inventories; no original game binaries are read or embedded.",
            "Deterministic output: no timestamps, no absolute host paths, sorted keys, UTF-8, LF.",
            "Canonical runtime paths are defined by x07 for textures, fonts, sounds, videos, and widget pointers; converter fragments for those assets must match them or this resolver must be updated together with a regenerated bundle.",
            "External gameplay data assets resolve to already committed extracted dataset files (dataset_path/dataset_asset) and are not repacked into this UI bundle.",
            "e06 does not serialize WidgetNavigation direction rules; navigation metadata records presence and subobject identity only (rules_extracted=false).",
            "Level-to-screen associations are inferred shared groups: game_levels.json has no serialized screen/widget references.",
            "WB_OverkillBonus has no serialized WidgetTree nodes (native-rooted) and is represented with an empty widgets list.",
        ],
    }

    bundle: dict[str, Any] = {
        "schema": SCHEMA_BUNDLE,
        "generator": {
            "tool": GENERATOR,
            "version": GENERATOR_VERSION,
            "producer": PRODUCER,
        },
        "provenance": provenance,
        "conventions": _bundle_conventions(),
        "summary": summary,
        "screens": screens,
        "level_ui_screen_groups": level_info["ui_screen_groups"],
        "levels": levels,
        "levels_info": {
            "basis": level_info["basis"],
            "ui_screen_groups": sorted(level_info["ui_screen_groups"].keys()),
            "count": len(levels),
        },
        "localization": loc_section,
        "assets": {
            "textures": resolver.texture_assets,
            "fonts": resolver.font_assets,
            "sounds": resolver.sound_assets,
            "videos": resolver.video_assets,
            "widgets": resolver.widget_assets,
            "external_datasets": resolver.external_assets,
        },
        "reference_integrity": {
            "report_path": REPORT_DEFAULT_REL,
            "summary": integrity_summary,
        },
        "packages": packages,
    }

    bundle_bytes = dump_json_bytes(bundle)
    report["bundle_artifact"] = {
        "path": BUNDLE_DEFAULT_REL,
        "schema": SCHEMA_BUNDLE,
        "bytes": len(bundle_bytes),
        "sha256": sha256_bytes(bundle_bytes),
    }
    report_bytes = dump_json_bytes(report)

    fragment: dict[str, Any] = {
        "schema": SCHEMA_FRAGMENT,
        "producer": PRODUCER,
        "source_root": ".",
        "notes": (
            "UI runtime layout dataset compiled by x07 from e06 layouts "
            "(dgps4.ui_runtime_bundle/1); logical asset path data/ui/layouts."
        ),
        "entries": [
            {
                "path": "data/ui/layouts",
                "type": "data",
                "format": "json",
                "source": "runtime/ui_layouts_bundle.json",
                "residency": "preload",
                "priority": 32,
                "codec": "auto",
                "meta": {
                    "dataset": "ui_layouts",
                    "encoding": "utf-8",
                    "schema": SCHEMA_BUNDLE,
                },
                "raw_size": len(bundle_bytes),
                "sha256": sha256_bytes(bundle_bytes),
            }
        ],
    }
    fragment_bytes = dump_json_bytes(fragment)

    return {
        "bundle": bundle,
        "report": report,
        "fragment": fragment,
        "summary": summary,
        "outputs": {
            BUNDLE_DEFAULT_REL: bundle_bytes,
            REPORT_DEFAULT_REL: report_bytes,
            FRAGMENT_DEFAULT_REL: fragment_bytes,
        },
    }


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _build_arg_parser() -> argparse.ArgumentParser:
    default_repo = Path(__file__).resolve().parents[2]
    ap = argparse.ArgumentParser(
        description="Compile e06 UI layouts into dgps4.ui_runtime_bundle/1, reference integrity report and dg.asset-fragment/1 fragment.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    ap.add_argument("--repo", default=str(default_repo), metavar="DIR", help="repository root")
    ap.add_argument("--out-bundle", default=None, metavar="FILE", help="override output bundle path")
    ap.add_argument("--out-report", default=None, metavar="FILE", help="override output integrity report path")
    ap.add_argument("--out-fragment", default=None, metavar="FILE", help="override output fragment path")
    ap.add_argument("--check", action="store_true", help="do not write; fail if outputs differ from generated bytes")
    ap.add_argument("--quiet", action="store_true", help="suppress summary output")
    return ap


def _print_summary(summary: dict[str, Any], result: dict[str, Any], out_map: dict[str, Path], check: bool) -> None:
    lines = [
        f"x07 UI layout compiler ({GENERATOR_VERSION})",
        f"  packages={summary['packages']} widgets={summary['widgets']} slots={summary['widget_slots']} "
        f"texts={summary['texts']} animations={summary['animations']}",
        f"  screens={summary['screens']} (with packages {summary['screens_with_packages']}) levels={summary['levels']}",
        f"  refs: unique={summary['unique_asset_refs']} entries={summary['asset_ref_entries']} "
        f"occurrences={summary['reference_occurrences']} statuses={summary['reference_status_counts']}",
        f"  unexplained_unresolved_refs={summary['unexplained_unresolved_refs']} "
        f"missing_localization_keys={summary['localization_keys_missing']}",
        f"  assets: {summary['runtime_assets']}",
    ]
    for rel, path in out_map.items():
        data = result["outputs"][rel]
        lines.append(f"  {'checked' if check else 'wrote'} {rel} ({len(data)} bytes, sha256 {sha256_bytes(data)[:16]}...)")
    print("\n".join(lines))


def main(argv: list[str] | None = None) -> int:
    args = _build_arg_parser().parse_args(argv)
    repo = Path(args.repo).resolve()
    result = compile_all(repo)
    out_map = {
        BUNDLE_DEFAULT_REL: Path(args.out_bundle).resolve() if args.out_bundle else repo / BUNDLE_DEFAULT_REL,
        REPORT_DEFAULT_REL: Path(args.out_report).resolve() if args.out_report else repo / REPORT_DEFAULT_REL,
        FRAGMENT_DEFAULT_REL: Path(args.out_fragment).resolve() if args.out_fragment else repo / FRAGMENT_DEFAULT_REL,
    }
    if args.check:
        stale: list[str] = []
        for rel, path in out_map.items():
            expected = result["outputs"][rel]
            if not path.is_file() or path.read_bytes() != expected:
                stale.append(str(path))
        if stale:
            print("out-of-date outputs (rerun tools/assets/compile_ui_layouts.py):", file=sys.stderr)
            for item in stale:
                print(f"  {item}", file=sys.stderr)
            return 1
        if not args.quiet:
            _print_summary(result["summary"], result, out_map, check=True)
        return 0
    for rel, path in out_map.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(result["outputs"][rel])
    if not args.quiet:
        _print_summary(result["summary"], result, out_map, check=False)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except CompileError as exc:
        print(f"compile_ui_layouts: error: {exc}", file=sys.stderr)
        raise SystemExit(2)

