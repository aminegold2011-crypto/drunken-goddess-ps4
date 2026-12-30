#!/usr/bin/env python3
"""Shared loading / normalization helpers for the p10 UI recovery generator.

All paths are repository-relative.  Files are UTF-8 JSON with LF newlines.
No timestamps or host-absolute paths are ever written into generated outputs.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

SCHEMA_FLOW = "dgps4.recovered_ui_flow/1"
SCHEMA_MAP = "dgps4.widget_assets_map/1"
SCHEMA_GOLDEN = "dgps4.screen_tree_golden/1"

OUT_FLOW = "analysis/ui/recovered_ui_flow.json"
OUT_MAP = "analysis/ui/widget_assets_map.json"
OUT_GOLDEN = "tests/ui/goldens/screen_trees.json"

GENERATOR = {
    "name": "tools/ui/build_recovered_ui_flow.py",
    "version": "1.0.0",
    "command": "python tools/ui/build_recovered_ui_flow.py",
    "check_command": "python tools/ui/build_recovered_ui_flow.py --check",
}

LAYOUT_DIR = "analysis/ui/layouts/widgets"

BUNDLE_ASSET_COLLECTIONS = (
    "external_datasets",
    "fonts",
    "sounds",
    "textures",
    "videos",
    "widgets",
)

# Input files consumed structurally by the generator.  Optional extra evidence
# files are hashed for provenance but not parsed.
REQUIRED_INPUTS = (
    "analysis/ui/inputs/r13_registry.json",
    "analysis/ui/inputs/resolution_register.json",
    "analysis/ui/inputs/native/native_ui_evidence.json",
    "analysis/ui/inputs/native/runtime_key_literals.json",
    "analysis/ui/inputs/p44/ui_nav_rules.json",
    "analysis/ui/inputs/p44/ui_blueprint_behavior.json",
    "analysis/ui/inputs/p44/ui_functions.json",
    "analysis/ui/inputs/p53/blueprint_evidence.json",
    "analysis/ui/inputs/p53/widget_assets_map_p53.json",
    "analysis/ui/runtime/ui_layouts_bundle.json",
    "analysis/ui/umg_bytecode_lift.json",
    "data/localization/localization.json",
    "analysis/text/localization_map.json",
    "data/ui/font_manifest.json",
    "analysis/fonts/font_atlas_manifest.json",
    "analysis/textures/texture_inventory.json",
    "analysis/textures/texture_fragment.json",
    "analysis/video/video_inventory.json",
    "analysis/video/video_fragment.json",
    "data/audio/audio_catalog.json",
    "analysis/gameplay/extracted/index.json",
    "data/gameplay/tips.json",
)

EXTRA_EVIDENCE_INPUTS = (
    "analysis/ui/inputs/native/deck_bonus_calc_disassembly.txt",
    "analysis/ui/inputs/p53/ui_asset_hashes.json",
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_text(text: str) -> str:
    return sha256_bytes(text.encode("utf-8"))


def canonical_json_sha256(raw: bytes) -> str:
    """x07 dataset digest: sha256 of UTF-8 JSON re-serialized indent=2/sorted + LF."""
    doc = json.loads(raw.decode("utf-8"))
    canonical = (json.dumps(doc, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")
    return sha256_bytes(canonical)


def repair_cp437(text):
    """Repeatedly undo cp437->utf8 mojibake until stable.

    Safe for already-correct Unicode: strings containing codepoints outside
    cp437 raise UnicodeEncodeError and are returned unchanged.
    """
    if not isinstance(text, str):
        return text
    cur = text
    for _ in range(4):
        try:
            nxt = cur.encode("cp437").decode("utf-8")
        except (UnicodeEncodeError, UnicodeDecodeError):
            break
        if nxt == cur:
            break
        cur = nxt
    return cur


def canon_package(path: str) -> str:
    """Canonical UE package path: repair mojibake, drop .ObjectName suffix."""
    u = repair_cp437(path or "")
    if "/" in u:
        head, last = u.rsplit("/", 1)
        if "." in last:
            last = last.split(".", 1)[0]
        u = head + "/" + last
    return u


def load_json(relpath: str):
    with (REPO / relpath).open("r", encoding="utf-8") as fh:
        return json.load(fh)


def dump_json(obj) -> bytes:
    return (json.dumps(obj, ensure_ascii=False, indent=1, sort_keys=True) + "\n").encode("utf-8")


def write_output(relpath: str, obj) -> bytes:
    data = dump_json(obj)
    target = REPO / relpath
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    return data


def display_path(path: Path) -> str:
    return path.resolve().relative_to(REPO).as_posix()


class Provenance:
    """Collects sha256/bytes for every input read by the generator."""

    def __init__(self):
        self.entries = {}

    def add_file(self, relpath: str, role: str = "input"):
        p = REPO / relpath
        data = p.read_bytes()
        rec = {
            "path": relpath,
            "role": role,
            "sha256": sha256_bytes(data),
            "bytes": len(data),
        }
        self.entries[relpath] = rec
        return rec

    def add_directory(self, relpath: str, role: str = "input"):
        root = REPO / relpath
        files = sorted(p for p in root.rglob("*.json") if p.is_file())
        lines = []
        total = 0
        for p in files:
            data = p.read_bytes()
            total += len(data)
            lines.append(f"{p.relative_to(REPO).as_posix()}:{sha256_bytes(data)}\n")
        rec = {
            "path": relpath,
            "role": role,
            "kind": "directory",
            "file_count": len(files),
            "sha256": sha256_text("".join(lines)),
            "bytes": total,
        }
        self.entries[relpath] = rec
        return rec

    def finalize(self):
        entries = [self.entries[k] for k in sorted(self.entries)]
        lines = "".join(f"{e['path']}:{e['sha256']}\n" for e in entries)
        return {
            "input_count": len(entries),
            "entries": entries,
            "input_digest_algorithm": "sha256 over sorted '<path>:<sha256>\\n' lines",
            "input_digest_sha256": sha256_text(lines),
        }


class UiData:
    """Loads every p10 input and exposes normalized lookups."""

    def __init__(self):
        self.prov = Provenance()
        self.layout_files = sorted(
            p for p in (REPO / LAYOUT_DIR).rglob("*.json") if p.is_file()
        )
        self.prov.add_directory(LAYOUT_DIR, role="layouts")
        # layout files are also registered individually for exact per-file provenance
        self.layout_prov = {}
        for p in self.layout_files:
            rel = p.relative_to(REPO).as_posix()
            data = p.read_bytes()
            self.layout_prov[rel] = {"path": rel, "sha256": sha256_bytes(data), "bytes": len(data)}

        self.r13 = self._load("analysis/ui/inputs/r13_registry.json")
        self.reg = self._load("analysis/ui/inputs/resolution_register.json")
        self.native = self._load("analysis/ui/inputs/native/native_ui_evidence.json")
        self.key_literals = self._load("analysis/ui/inputs/native/runtime_key_literals.json")
        self.nav = self._load("analysis/ui/inputs/p44/ui_nav_rules.json")
        self.behavior = self._load("analysis/ui/inputs/p44/ui_blueprint_behavior.json")
        self.functions = self._load("analysis/ui/inputs/p44/ui_functions.json")
        self.bp_evidence = self._load("analysis/ui/inputs/p53/blueprint_evidence.json")
        self.p53 = self._load("analysis/ui/inputs/p53/widget_assets_map_p53.json")
        self.bundle = self._load("analysis/ui/runtime/ui_layouts_bundle.json")
        self.lift = self._load("analysis/ui/umg_bytecode_lift.json")
        self.loc = self._load("data/localization/localization.json")
        self.loc_map = self._load("analysis/text/localization_map.json")
        self.font_manifest = self._load("data/ui/font_manifest.json")
        self.font_atlas = self._load("analysis/fonts/font_atlas_manifest.json")
        self.tex_inventory = self._load("analysis/textures/texture_inventory.json")
        self.tex_fragment = self._load("analysis/textures/texture_fragment.json")
        self.video_inventory = self._load("analysis/video/video_inventory.json")
        self.video_fragment = self._load("analysis/video/video_fragment.json")
        self.audio_catalog = self._load("data/audio/audio_catalog.json")
        self.extracted_index = self._load("analysis/gameplay/extracted/index.json")
        self.tips_data = self._load("data/gameplay/tips.json")

        for rel in EXTRA_EVIDENCE_INPUTS:
            self.prov.add_file(rel, role="evidence")
        dataset_paths = sorted(
            v["dataset_path"] for v in self.bundle["assets"]["external_datasets"].values()
        )
        for rel in dataset_paths:
            self.prov.add_file(rel, role="dataset")

        # Layouts keyed by asset name
        self.layouts = {}
        self.layout_rel = {}
        for p in self.layout_files:
            rel = p.relative_to(REPO).as_posix()
            doc = json.loads(p.read_text(encoding="utf-8"))
            self.layouts[doc["asset_name"]] = doc
            self.layout_rel[doc["asset_name"]] = rel

        # p53 assets keyed by canonical package
        self.p53_by_canon = {}
        for a in self.p53["assets"]:
            key = canon_package(a["package"])
            if key in self.p53_by_canon:
                raise ValueError(f"duplicate canonical p53 package: {key}")
            self.p53_by_canon[key] = a

        # Bundle asset bindings keyed by canonical ue_path (list preserves layer order)
        self.bundle_bindings = {}
        for coll in BUNDLE_ASSET_COLLECTIONS:
            for key, rec in self.bundle["assets"][coll].items():
                ue_path = rec.get("ue_path")
                if not ue_path:
                    continue
                cp = canon_package(ue_path)
                entry = self._bundle_binding_entry(coll, key, rec)
                self.bundle_bindings.setdefault(cp, []).append(entry)
        for cp in self.bundle_bindings:
            self.bundle_bindings[cp].sort(key=lambda e: (e["collection"], e["key"]))

        # External dataset lookup by canonical package
        self.dataset_by_canon = {}
        for key, rec in self.bundle["assets"]["external_datasets"].items():
            self.dataset_by_canon[canon_package(rec["ue_path"])] = rec

        # localization lookup
        self.languages = sorted(self.loc["languages"])
        self._loc_cache = {}
        self._extracted_index = {}
        for path, rec in self.extracted_index["files"].items():
            self._extracted_index[path] = rec

        # Texture inventory keyed by canonical package
        self.tex_inv_by_canon = {}
        for rec in self.tex_inventory["textures"]:
            self.tex_inv_by_canon[canon_package(rec["asset_path"])] = rec

        # video fragment entries keyed by sha256 and path
        self.video_frag_by_path = {}
        for rec in self.video_fragment.get("entries", []):
            self.video_frag_by_path[rec.get("path")] = rec

        self._texts_by_package = {}
        self._build_bundle_texts()
        self._runtime_text = self._build_runtime_text_keys()

    # -- loading -----------------------------------------------------------
    def _load(self, rel: str):
        self.prov.add_file(rel, role="input")
        return load_json(rel)

    def _bundle_binding_entry(self, coll, key, rec):
        out = {
            "collection": coll,
            "key": key,
            "name": rec.get("name") or rec.get("asset_name") or rec.get("dataset_asset"),
            "role": rec.get("role") or rec.get("kind") or rec.get("class") or coll,
            "class": rec.get("class"),
            "runtime_path": rec.get("runtime_path"),
        }
        for field in ("sha256", "converted_bytes", "size_bytes", "format_duration_s", "ue_path"):
            if field in rec:
                out[field] = rec[field]
        if coll == "external_datasets":
            out["dataset_path"] = rec.get("dataset_path")
            out["dataset_sha256"] = rec.get("dataset_sha256")
            out["dataset_kind"] = rec.get("dataset_kind")
            out["runtime_path"] = None
        return out

    # -- localization / texts ---------------------------------------------
    def localized_key(self, key: str):
        if key in self._loc_cache:
            return self._loc_cache[key]
        ki = self.loc_map["key_index"].get(key)
        if not ki:
            self._loc_cache[key] = None
            return None
        ns = ki["namespace"]
        entry = self.loc["entries"].get(f"{ns}.{key}")
        if entry is None:
            entry = self.loc["entries"].get(key)
        if entry is None:
            self._loc_cache[key] = None
            return None
        localized = {lang: entry.get(lang) for lang in self.languages}
        out = {
            "namespace": ns,
            "table": ki.get("table"),
            "localized": localized,
            "complete": all(localized.get(lang) is not None for lang in self.languages),
        }
        self._loc_cache[key] = out
        return out

    def resolve_text(self, t: dict) -> dict:
        kind = t.get("kind")
        rec = {
            "location": t.get("location"),
            "scope": t.get("scope"),
            "property": t.get("property"),
            "widget_path": t.get("widget_path"),
            "kind": kind,
            "history_type": t.get("history_type"),
            "key": t.get("key") or "",
            "namespace": t.get("namespace") or "",
            "table": t.get("table") or "",
            "source_table": t.get("source_table") or "",
            "text": t.get("text") or "",
            "source_string": t.get("source_string") or "",
            "flags": t.get("flags"),
            "resolved": False,
            "resolved_by": "unresolved",
            "localized": None,
        }
        for opt in ("cdo_class", "culture_invariant_string", "key_resolved"):
            if opt in t:
                rec[opt] = t[opt]
        if kind == "string_table":
            kres = self.localized_key(rec["key"])
            if kres and kres["complete"]:
                rec["resolved"] = True
                rec["resolved_by"] = "localization"
                rec["namespace"] = kres["namespace"]
                rec["table"] = kres["table"] or rec["table"]
                rec["localized"] = kres["localized"]
            elif kres:
                rec["localized"] = kres["localized"]
                rec["resolved_by"] = "localization_incomplete"
        elif kind == "literal":
            rec["resolved"] = True
            rec["resolved_by"] = "base_literal"
        elif kind == "culture_invariant":
            rec["resolved"] = True
            rec["resolved_by"] = "culture_invariant"
        return rec

    def _build_bundle_texts(self):
        for pkg_name, pkg in self.bundle["packages"].items():
            resolved = [self.resolve_text(t) for t in pkg.get("texts", [])]
            resolved.sort(key=lambda r: (r["scope"], r["location"]))
            self._texts_by_package[pkg_name] = resolved

    def package_texts(self, pkg_name: str):
        return self._texts_by_package.get(pkg_name, [])

    def _build_runtime_text_keys(self):
        """Resolve the 35 runtime TextConst keys (21 SYS_* + 14 GUID literals)."""
        lift_sources = {}
        for pkn, pk in self.lift["packages"].items():
            for tc in (pk.get("summary", {}).get("text_consts") or []):
                k = tc.get("key")
                src = tc.get("source")
                if k and src:
                    lift_sources.setdefault(k, []).append({"package": pkn, "source": src})

        beh_lines = {}
        for pkn, pk in self.behavior["packages"].items():
            for h in pk.get("significant_handlers", []):
                for line in h.get("lines", []):
                    if "TextConst" in line and "key=\"" in line:
                        m = re.search(
                            r"TextConst\[[^\]]*\]\{source=\"((?:[^\"\\]|\\.)*)\", key=\"([0-9A-F]{32})\"",
                            line,
                        )
                        if m:
                            src, key = m.group(1), m.group(2)
                            beh_lines.setdefault(key, []).append({
                                "package": pkn,
                                "function": h.get("function"),
                                "source": src,
                            })

        out = []
        for item in sorted(self.behavior.get("text_keys", []), key=lambda x: x["key"]):
            key = item["key"]
            refs = sorted(
                ({"package": r["package"], "function": r["function"], "offset": r["offset"]}
                 for r in item.get("references", [])),
                key=lambda r: (r["package"], r["function"], r["offset"]),
            )
            if key.startswith("SYS_"):
                kres = self.localized_key(key)
                rec = {
                    "key": key,
                    "kind": "string_table",
                    "namespace": kres["namespace"] if kres else "",
                    "table": kres["table"] if kres else "",
                    "source_string": "",
                    "resolved": bool(kres and kres["complete"]),
                    "resolved_by": "localization" if (kres and kres["complete"]) else "unresolved",
                    "localized": kres["localized"] if kres else None,
                    "references": refs,
                    "source_evidence": "analysis/ui/inputs/p44/ui_blueprint_behavior.json text_keys + data/localization/localization.json",
                }
            else:
                source = None
                evidence = None
                for cand in lift_sources.get(key, []):
                    source = repair_cp437(cand["source"])
                    evidence = f"analysis/ui/umg_bytecode_lift.json packages.{cand['package']}.summary.text_consts"
                    break
                if source is None:
                    rk = self.key_literals.get(key, {})
                    strs = [s for s in rk.get("source_strings_before_key", []) if s]
                    if strs:
                        source = repair_cp437(strs[0])
                        evidence = f"analysis/ui/inputs/native/runtime_key_literals.json ({rk.get('file')})"
                if source is None:
                    for cand in beh_lines.get(key, []):
                        raw = cand["source"]
                        if raw:
                            decoded = raw.replace("\\n", "\n").replace("\\t", "\t").replace('\\"', '"')
                            source = repair_cp437(decoded)
                            evidence = (
                                "analysis/ui/inputs/p44/ui_blueprint_behavior.json "
                                f"{cand['package']}::{cand['function']} TextConst source"
                            )
                            break
                rec = {
                    "key": key,
                    "kind": "literal",
                    "namespace": "",
                    "table": "",
                    "source_string": source if source is not None else "",
                    "resolved": source is not None,
                    "resolved_by": "literal_source" if source is not None else "unresolved",
                    "localized": None,
                    "references": refs,
                    "source_evidence": evidence,
                }
            out.append(rec)
        return out

    @property
    def runtime_text_keys(self):
        return self._runtime_text

    # -- assets ------------------------------------------------------------
    def artifact_for_p53(self, a):
        """Build the recovered artifact block for one p53 asset record."""
        roles = set(a.get("roles", []))
        derived = a.get("derived") or {}
        cp = canon_package(a["package"])
        bindings = list(self.bundle_bindings.get(cp, []))
        dataset = self.dataset_by_canon.get(cp)
        name = a["asset_name"]
        artifact = None
        status = "package_hash_only_no_decoder"
        kind = "package_hash_only"
        gap = "asset_payloads_without_committed_decoder"

        if "widget" in roles:
            layout_rel = self.layout_rel.get(name)
            layout = self.layouts.get(name)
            pkg = self.bundle["packages"].get(name, {})
            artifact = {
                "kind": "widget_layout",
                "layout_file": layout_rel,
                "layout_sha256": self.layout_prov[layout_rel]["sha256"] if layout_rel else None,
                "bundle_package_file": f"analysis/ui/runtime/packages/{name}.json",
                "class": pkg.get("class") or layout.get("widget_blueprint", {}).get("class_export"),
                "parent_class": pkg.get("parent_class"),
                "root_widget": pkg.get("root_widget"),
                "root_widget_class": pkg.get("root_widget_class"),
                "native_rooted": pkg.get("native_rooted"),
                "counts": pkg.get("counts"),
                "runtime_bindings": bindings,
            }
            status = "resolved_widget_layout"
            kind = "widget"
            gap = None
        elif "media_texture" in roles:
            artifact = {
                "kind": "media_texture",
                "note": "MediaTexture is a runtime target for a MediaPlayer; its output pixels are produced by playback, not stored as a static image.",
                "runtime_bindings": bindings,
            }
            status = "runtime_owned_no_static_source"
            kind = "media_texture"
            gap = "media_player_runtime_source_binding"
        elif "texture_array" in roles or ("texture" in roles and (derived.get("slices") or 1) > 1):
            inv = self.tex_inv_by_canon.get(cp)
            layers = []
            if inv:
                for idx, f in enumerate(inv.get("converted_files", [])):
                    layers.append({
                        "index": idx,
                        "filename": f.get("filename"),
                        "bytes": f.get("bytes"),
                        "sha256": f.get("sha256"),
                    })
            artifact = {
                "kind": "texture_array",
                "inventory_match": derived.get("inventory_match"),
                "asset_class": derived.get("asset_class"),
                "export_class": derived.get("export_class"),
                "status": derived.get("status"),
                "width": derived.get("width"),
                "height": derived.get("height"),
                "slices": derived.get("slices"),
                "container_format": derived.get("container_format"),
                "decoded_pixel_format": derived.get("decoded_pixel_format"),
                "mip_count": derived.get("mip_count"),
                "virtual_texture": derived.get("virtual_texture"),
                "size_category": derived.get("size_category"),
                "converted_principal": derived.get("converted_principal"),
                "converted_bytes_total": derived.get("converted_bytes_total"),
                "layers": layers,
                "runtime_bindings": bindings,
            }
            status = "resolved_texture_array" if bindings else "extracted_no_runtime_binding"
            kind = "texture_array"
            gap = None if bindings else "extracted_asset_without_ui_bundle_binding"
        elif "texture" in roles:
            inv = self.tex_inv_by_canon.get(cp)
            files = []
            if inv:
                for idx, f in enumerate(inv.get("converted_files", [])):
                    files.append({
                        "index": idx,
                        "filename": f.get("filename"),
                        "bytes": f.get("bytes"),
                        "sha256": f.get("sha256"),
                    })
            artifact = {
                "kind": "texture",
                "inventory_match": derived.get("inventory_match"),
                "asset_class": derived.get("asset_class"),
                "export_class": derived.get("export_class"),
                "status": derived.get("status"),
                "width": derived.get("width"),
                "height": derived.get("height"),
                "slices": derived.get("slices", 1),
                "container_format": derived.get("container_format"),
                "decoded_pixel_format": derived.get("decoded_pixel_format"),
                "mip_count": derived.get("mip_count"),
                "virtual_texture": derived.get("virtual_texture"),
                "size_category": derived.get("size_category"),
                "converted_principal": derived.get("converted_principal"),
                "converted_bytes_total": derived.get("converted_bytes_total"),
                "converted_files": files,
                "runtime_bindings": bindings,
            }
            if bindings:
                status = "resolved_texture"
                gap = None
                # paper sprite texture binding points at a PaperSprite package
                if any(b["role"] == "paper_sprite_texture" for b in bindings):
                    status = "resolved_paper_sprite_texture"
            else:
                status = "extracted_no_runtime_binding"
                gap = "extracted_asset_without_ui_bundle_binding"
            kind = "texture"
        elif "font" in roles:
            faces = derived.get("fallback_faces") or []
            df = derived.get("default_face") or {}
            atlas = self.font_atlas.get("faces", {}).get(df.get("id"), {})
            artifact = {
                "kind": "font",
                "manifest_match": derived.get("manifest_match"),
                "role": derived.get("role"),
                "font_kind": derived.get("kind"),
                "source_composite": derived.get("source_composite"),
                "asset_path": derived.get("asset_path"),
                "cache_type": derived.get("cache_type"),
                "subtypeface_count": derived.get("subtypeface_count"),
                "default_face": {
                    "id": df.get("id"),
                    "present": df.get("present"),
                    "stem": df.get("stem"),
                    "family": df.get("family"),
                    "style": df.get("style"),
                    "format": df.get("format"),
                    "glyph_count": df.get("glyph_count"),
                    "cmap_codepoints": df.get("cmap_codepoints"),
                    "bytes": df.get("bytes"),
                    "sha256": df.get("sha256"),
                    "asset_path": df.get("asset_path"),
                    "source_asset": df.get("source_asset"),
                    "atlas": df.get("atlas"),
                },
                "fallback_faces": [
                    {
                        "id": f.get("id"),
                        "present": f.get("present"),
                        "stem": f.get("stem"),
                        "format": f.get("format"),
                        "glyph_count": f.get("glyph_count"),
                        "bytes": f.get("bytes"),
                        "sha256": f.get("sha256"),
                        "asset_path": f.get("asset_path"),
                    }
                    for f in faces
                ],
                "atlas_face_present": df.get("id") in atlas if df.get("id") else False,
                "runtime_bindings": bindings,
            }
            status = "resolved_font" if bindings else "extracted_no_runtime_binding"
            kind = "font"
            gap = None if bindings else "extracted_asset_without_ui_bundle_binding"
        elif "sound_wave" in roles:
            cat = derived.get("audio_catalog") or {}
            artifact = {
                "kind": "sound_wave",
                "inventory_match": derived.get("inventory_match"),
                "asset_class": derived.get("asset_class"),
                "export_name": derived.get("export_name"),
                "category": derived.get("category"),
                "duration_s": derived.get("duration_s"),
                "streaming_chunks": derived.get("streaming_chunks"),
                "streaming_bytes": derived.get("streaming_bytes"),
                "ubulk_bytes": derived.get("ubulk_bytes"),
                "audio_catalog": {
                    "asset_id": cat.get("asset_id"),
                    "registry_path": cat.get("registry_path"),
                    "category": cat.get("category"),
                    "bus": cat.get("bus"),
                    "residency": cat.get("residency"),
                    "format": cat.get("format"),
                    "codec": cat.get("codec"),
                    "raw_size": cat.get("raw_size"),
                    "sha256": cat.get("sha256"),
                    "priority": cat.get("priority"),
                    "loop": cat.get("loop"),
                    "meta": cat.get("meta"),
                },
                "runtime_bindings": bindings,
            }
            status = "resolved_sound_wave" if cat else "package_hash_only_no_decoder"
            kind = "sound_wave"
            gap = None if cat else "asset_payloads_without_committed_decoder"
        elif "sound_cue" in roles:
            artifact = {
                "kind": "sound_cue",
                "inventory_match": derived.get("inventory_match"),
                "asset_class": derived.get("asset_class"),
                "sound_class": derived.get("sound_class"),
                "exports": derived.get("exports"),
                "imports": derived.get("imports"),
                "runtime_bindings": bindings,
            }
            status = "kismet_only_imports"
            kind = "sound_cue"
            gap = "sound_cue_imports_only"
        elif "media_player" in roles:
            artifact = {
                "kind": "media_player",
                "inventory_match": derived.get("inventory_match"),
                "asset_class": derived.get("asset_class"),
                "exports": derived.get("exports"),
                "imports": derived.get("imports"),
                "uasset_bytes": derived.get("uasset_bytes"),
                "source_link_note": derived.get("source_link_note"),
                "runtime_bindings": bindings,
            }
            status = "runtime_owned_no_static_source"
            kind = "media_player"
            gap = "media_player_runtime_source_binding"
        elif "media_source" in roles:
            vf = derived.get("video_fragment") or {}
            artifact = {
                "kind": "video",
                "inventory_match": derived.get("inventory_match"),
                "movie_name": derived.get("movie_name"),
                "category": derived.get("category"),
                "relative_path": derived.get("relative_path"),
                "pak_path": derived.get("pak_path"),
                "data_size": derived.get("data_size"),
                "sha256": derived.get("sha256"),
                "container": derived.get("container"),
                "video": derived.get("video"),
                "audio": derived.get("audio"),
                "companion_asset": derived.get("companion_asset"),
                "video_fragment": {
                    "path": vf.get("path"),
                    "sha256": vf.get("sha256"),
                    "raw_size": vf.get("raw_size"),
                    "meta": vf.get("meta"),
                } if vf else None,
                "runtime_bindings": bindings,
            }
            status = "resolved_video" if vf and bindings else (
                "resolved_video_no_ui_binding" if vf else "package_hash_only_no_decoder"
            )
            kind = "video"
            gap = None if bindings and vf else (
                "video_not_in_ui_bundle" if vf else "asset_payloads_without_committed_decoder"
            )
        elif dataset is not None:
            rel = dataset["dataset_path"]
            idx_key = rel[len("analysis/gameplay/extracted/"):] if rel.startswith("analysis/gameplay/extracted/") else rel
            idx = self._extracted_index.get(idx_key)
            raw_bytes = (REPO / rel).read_bytes()
            file_sha = sha256_bytes(raw_bytes)
            canon_sha = canonical_json_sha256(raw_bytes)
            artifact = {
                "kind": "dataset",
                "dataset_asset": dataset.get("dataset_asset"),
                "dataset_kind": dataset.get("dataset_kind"),
                "dataset_path": rel,
                "dataset_sha256": dataset.get("dataset_sha256"),
                "dataset_canonical_sha256": canon_sha,
                "dataset_file_sha256": file_sha,
                "dataset_hash_matches": canon_sha == dataset.get("dataset_sha256"),
                "dataset_raw_file_matches_canonical": file_sha == canon_sha,
                "extracted_index": {
                    "category": idx.get("category"),
                    "record_count": idx.get("recordCount"),
                    "bytes": idx.get("bytes"),
                    "sha256": idx.get("sha256"),
                } if idx else None,
                "runtime_bindings": bindings,
            }
            status = "resolved_dataset"
            kind = "dataset"
            gap = None
        elif "script_asset" in roles:
            artifact = {
                "kind": "event_script",
                "note": "EventScript asset; no dataset binding in the UI bundle and no committed payload decoder for this package.",
                "runtime_bindings": bindings,
            }
            status = "kismet_only_no_decoder"
            kind = "event_script"
            gap = "script_assets_kismet_only"
        elif "paper_sprite" in roles:
            artifact = {
                "kind": "paper_sprite",
                "note": "PaperSprite package payload (sprite geometry/flipbook) is not decoded here; the linked texture T_GLASS_A_TYPEA_LOOP_0001 is recovered as a paper_sprite_texture in the UI bundle.",
                "runtime_bindings": bindings,
            }
            status = "partial_texture_only_no_decoder"
            kind = "paper_sprite"
            gap = "asset_payloads_without_committed_decoder"
        elif "class_ref" in roles or "soft_object_ref" in roles:
            artifact = {
                "kind": "class_or_soft_reference",
                "note": "Referenced only as a class/soft-object path in layout defaults or Kismet; package payload is not decoded here.",
                "runtime_bindings": bindings,
            }
            status = "package_hash_only_no_decoder"
            kind = "class_or_soft_reference"
            gap = "asset_payloads_without_committed_decoder"
        else:
            # material / material_instance / niagara_system
            artifact = {
                "kind": kind,
                "note": "Package path, payload hash and reference sites recorded; shader/fx payload graph is not decoded by this task.",
                "runtime_bindings": bindings,
            }
            status = "package_hash_only_no_decoder"
            gap = "asset_payloads_without_committed_decoder"

        return {
            "status": status,
            "artifact_kind": kind,
            "gap": gap,
            "artifact": artifact,
            "runtime_bindings": bindings,
        }

    def resolve_layout_ref(self, ref: dict) -> dict:
        """Resolve one layout asset_ref record to bundle/p53/engine evidence."""
        object_path = ref.get("path") or ""
        cp = canon_package(object_path)
        p53a = self.p53_by_canon.get(cp)
        bindings = self.bundle_bindings.get(cp, [])
        dataset = self.dataset_by_canon.get(cp)
        ref_class = ref.get("class")
        if cp.startswith("/Script/"):
            return {
                "status": "engine_internal_enum",
                "canonical_path": cp,
                "p53_asset_name": None,
                "p53_roles": [],
                "runtime_bindings": [],
                "dataset_path": None,
                "note": f"{ref_class or 'Engine class'} referenced as a class/enum symbol, not a cooked game package.",
            }
        if dataset is not None:
            return {
                "status": "resolved_dataset",
                "canonical_path": cp,
                "p53_asset_name": p53a["asset_name"] if p53a else None,
                "p53_roles": p53a["roles"] if p53a else [],
                "runtime_bindings": [],
                "dataset_path": dataset["dataset_path"],
                "dataset_sha256": dataset["dataset_sha256"],
                "note": "External dataset committed under analysis/gameplay/extracted.",
            }
        if bindings:
            return {
                "status": "resolved_runtime_asset",
                "canonical_path": cp,
                "p53_asset_name": p53a["asset_name"] if p53a else None,
                "p53_roles": p53a["roles"] if p53a else [],
                "runtime_bindings": bindings,
                "dataset_path": None,
                "note": "Bound to committed runtime asset path(s) in analysis/ui/runtime/ui_layouts_bundle.json.",
            }
        if p53a is not None:
            roles = set(p53a["roles"])
            if "media_player" in roles:
                status = "runtime_owned_no_static_source"
            elif "sound_cue" in roles:
                status = "kismet_only_imports"
            elif "paper_sprite" in roles:
                status = "partial_texture_only_no_decoder"
            else:
                status = "package_hash_only_no_decoder"
            return {
                "status": status,
                "canonical_path": cp,
                "p53_asset_name": p53a["asset_name"],
                "p53_roles": p53a["roles"],
                "runtime_bindings": [],
                "dataset_path": None,
                "note": f"p53 asset roles={','.join(p53a['roles'])}; package hash and reference sites recorded, payload not converted into the UI runtime bundle.",
            }
        return {
            "status": "unresolved",
            "canonical_path": cp,
            "p53_asset_name": None,
            "p53_roles": [],
            "runtime_bindings": [],
            "dataset_path": None,
            "note": "No p53 asset or bundle binding matched this reference path.",
        }

    def runtime_bindings_from_cp(self, canon_path: str):
        return self.bundle_bindings.get(canon_path, [])
