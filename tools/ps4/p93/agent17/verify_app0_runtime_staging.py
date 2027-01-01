#!/usr/bin/env python3
"""Independent /app0 runtime-staging verifier for the PS4 candidate tree (p93 helper agent-17).

Derives the complete set of files that the recovered PS4 runtime reads from its
repo root (/app0, overridden by --repo-root) and asset root (/app0/assets) from
the candidate source tree itself:

  * analysis/bundle_v2/manifest.json  -> assets/manifest.json + 10 packs +
    85 loose video entries (assets/video/movie_XX.mp4)
  * analysis/fonts/font_atlas_manifest.json + data/ui/font_manifest.json
    -> 47 atlas pages under analysis/fonts/atlas/
  * analysis/ui/layouts/index.json -> 101 widget_output layout JSON files
  * analysis/ui/{widget_inventory.json, layouts/screens.json,
    runtime/ui_texture_index.json, runtime/p18_flow_bindings.json}
  * analysis/gameplay/extracted/text/DA_LocalizeTextData_{UI,System}.json
    (EndingCall optional fidelity) + data/localization/localization.json
  * analysis/gameplay/story_bundle.json
  * data/audio/audio_cue_manifest.json
  * video manifest resolution order from src/ps4_app/ps4_entry.cpp
    resolve_movies_manifest() and the 85 movie payloads under movies/ (the
    payloads are hashed against bundle-uniform720-v2's loose entries, which is
    what the bundle manifest declares; the committed prepared manifest's
    output.sha256/bytes are compared separately and fail the audit when they
    differ: VideoService::preloadImpl resolves the path and opens the decoder
    without verifying output.sha256 - video_service.cpp:449-482 - so a
    mismatch is silent at runtime but leaves catalog metadata/dimensions stale.
    Pass --allow-prepared-manifest-payload-mismatch to downgrade that single
    check to a warning for an interim TEST-ONLY tree.)
  * assets/shaders/<file> for every shader in the p92 shader manifest (7)

The extract side is either a live directory (--extract-root; files are
re-hashed here) or a pre-hashed JSON manifest produced by hashing an extract
on another machine (--extract-manifest; {"files":[{"path","bytes","sha256"}]}
or a bare list).  Verification is fail-closed: every required file must exist
with the expected byte count and SHA-256.

Usage:
  python verify_app0_runtime_staging.py --source-root <tree> \
      --extract-root <uroot-dir> [--shader-manifest <json>] [--out <json>]
  python verify_app0_runtime_staging.py --source-root <tree> \
      --extract-manifest <manifest.json> [--shader-manifest <json>] [--out <json>]

Exit codes: 0 all required inputs present and hash-exact; 2 verification
failure; 1 usage/IO/internal error.  Stdlib only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter, OrderedDict
from pathlib import Path

SCHEMA = "dgps4.p93.agent17-app0-runtime-staging/1"
SHA_RE = re.compile(r"^[0-9a-f]{64}$")

# Video manifest candidate order copied from src/ps4_app/ps4_entry.cpp
# resolve_movies_manifest() (launch.movies_manifest_path empty case).
VIDEO_MANIFEST_CANDIDATES = [
    "movies/prepared_movies_manifest.json",
    "assets/prepared_movies_manifest.json",
    "prepared_movies_manifest.json",
    "analysis/video/prepared_movies_manifest.json",
]

GNM_INIT_SHADERS = {"clear.frag.sb", "dg_2d.vert.sb", "dg_2d.frag.sb"}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def norm_rel(rel: str) -> str:
    rel = rel.replace("\\", "/").strip()
    while rel.startswith("./"):
        rel = rel[2:]
    return rel


def safe_rel(rel: str) -> bool:
    if not rel or rel.startswith("/") or rel.endswith("/"):
        return False
    if "\\" in rel or ":" in rel:
        return False
    parts = rel.split("/")
    if any(p in ("", ".", "..") for p in parts):
        return False
    return True


class Required:
    __slots__ = ("path", "bytes", "sha256", "category", "tiers", "bases", "notes")

    def __init__(self, path, bytes_, sha, category, tier, basis, notes=None):
        self.path = path
        self.bytes = bytes_
        self.sha256 = sha
        self.category = category
        self.tiers = [tier]
        self.bases = [basis]
        self.notes = list(notes or [])


class StagingAudit:
    def __init__(self, source_root: Path, shader_manifest_arg: str | None,
                 prepared_manifest_arg: str | None = None):
        self.source = source_root
        self.shader_manifest_arg = shader_manifest_arg
        self.prepared_manifest_arg = prepared_manifest_arg
        self.req: "OrderedDict[str, Required]" = OrderedDict()
        self.conflicts: list[dict] = []
        self.source_missing: list[str] = []
        self.failures: list[str] = []
        self.warnings: list[str] = []
        self.source_inputs: dict = OrderedDict()
        self.notes: list[str] = []
        self.sections: dict = OrderedDict()

    # -- requirement registration -----------------------------------------
    def add(self, path, bytes_, sha, category, tier, basis, notes=None):
        path = norm_rel(path)
        if not safe_rel(path):
            raise ValueError(f"unsafe required path: {path!r} ({basis})")
        if not isinstance(bytes_, int) or bytes_ < 0:
            raise ValueError(f"bad byte count for {path}: {bytes_!r} ({basis})")
        sha = str(sha).lower()
        if not SHA_RE.match(sha):
            raise ValueError(f"bad sha256 for {path}: {sha!r} ({basis})")
        existing = self.req.get(path)
        if existing is None:
            self.req[path] = Required(path, bytes_, sha, category, tier, basis, notes)
            return
        if existing.bytes != bytes_ or existing.sha256 != sha:
            self.conflicts.append({
                "path": path,
                "existing": {"bytes": existing.bytes, "sha256": existing.sha256,
                             "basis": existing.bases[0]},
                "conflicting": {"bytes": bytes_, "sha256": sha, "basis": basis},
            })
        if category not in existing.category.split("+"):
            existing.category += "+" + category
        if tier == "hard_fail":
            existing.tiers = ["hard_fail"] + [t for t in existing.tiers if t != "hard_fail"]
        elif tier not in existing.tiers:
            existing.tiers.append(tier)
        if basis not in existing.bases:
            existing.bases.append(basis)
        for n in notes or []:
            if n not in existing.notes:
                existing.notes.append(n)

    def add_from_source(self, rel, category, tier, basis, notes=None):
        rel = norm_rel(rel)
        p = self.source / rel.replace("/", "/")
        if not p.is_file():
            self.source_missing.append(rel)
            return None
        size = p.stat().st_size
        sha = sha256_file(p)
        self.add(rel, size, sha, category, tier, basis, notes)
        return {"path": rel, "bytes": size, "sha256": sha}

    # -- source-tree derivations -----------------------------------------
    def derive(self):
        src = self.source

        # 1. Bundle manifest + reference pins.
        bundle_rel = "analysis/bundle_v2/manifest.json"
        bundle_path = src / bundle_rel
        if not bundle_path.is_file():
            self.source_missing.append(bundle_rel)
            raise RuntimeError(f"missing source bundle manifest: {bundle_path}")
        bundle = load_json(bundle_path)
        bundle_sha = sha256_file(bundle_path)
        bundle_bytes = bundle_path.stat().st_size
        self.source_inputs["bundle_manifest"] = {
            "path": bundle_rel, "bytes": bundle_bytes, "sha256": bundle_sha,
            "schema": bundle.get("schema"), "build_id": bundle.get("build_id"),
        }
        ref_path = src / "analysis/bundle_v2/reference.json"
        if ref_path.is_file():
            ref = load_json(ref_path)
            ref_checks = []
            for name, exp in (ref.get("files") or {}).items():
                fp = src / "analysis/bundle_v2" / name
                got_bytes = fp.stat().st_size if fp.is_file() else None
                got_sha = sha256_file(fp) if fp.is_file() else None
                ref_checks.append({
                    "name": name,
                    "bytes_ok": got_bytes == exp.get("bytes"),
                    "sha256_ok": got_sha == exp.get("sha256"),
                    "bytes": got_bytes, "sha256": got_sha,
                })
            ref_ok = all(c["bytes_ok"] and c["sha256_ok"] for c in ref_checks)
            self.source_inputs["bundle_reference"] = {
                "path": "analysis/bundle_v2/reference.json",
                "sha256": sha256_file(ref_path),
                "label": ref.get("label"),
                "files_checked": ref_checks,
                "ok": ref_ok,
            }
            if not ref_ok:
                self.failures.append("bundle_v2 reference pins do not match committed bundle files")
        else:
            self.source_inputs["bundle_reference"] = {"present": False}
            self.warnings.append("analysis/bundle_v2/reference.json absent; bundle manifest not pinned")

        self.add("assets/manifest.json", bundle_bytes, bundle_sha,
                 "assets", "hard_fail",
                 "AssetRegistry::mount asset_root=/app0/assets manifest=manifest.json (runtime_engine.cpp:303-320)")

        # 1a. Packs.
        packs = []
        for pack in bundle.get("packs") or []:
            rel = "assets/" + norm_rel(pack["path"])
            self.add(rel, int(pack["bytes"]), pack["sha256"], "assets", "hard_fail",
                     f"bundle manifest pack id={pack.get('id')} (loaded by AssetRegistry mount)")
            packs.append({"id": pack.get("id"), "path": rel, "bytes": pack.get("bytes")})
        self.sections["assets_packs"] = {"count": len(packs), "packs": packs}

        # 1b. Loose entries (85 uniform720 movies).
        loose = []
        loose_by_path = {}
        for e in bundle.get("entries") or []:
            if e.get("storage") == "pack":
                continue
            rel = "assets/" + norm_rel(e["path"])
            self.add(rel, int(e["size"]), e["sha256"], "assets_loose", "fidelity_required",
                     f"bundle manifest loose entry {e.get('path')} (type={e.get('type')})")
            loose.append({"path": rel, "bytes": e.get("size"), "sha256": e.get("sha256"),
                          "type": e.get("type"), "format": e.get("format")})
            loose_by_path[norm_rel(e["path"])] = e
        self.sections["assets_loose"] = {"count": len(loose)}

        # 2. Fonts: atlas manifest, font manifest, 47 pages.
        atlas = self.add_from_source(
            "analysis/fonts/font_atlas_manifest.json", "fonts", "hard_fail",
            "FontAtlasRuntime::open atlas manifest (runtime_engine.cpp:344-352)")
        self.add_from_source(
            "data/ui/font_manifest.json", "fonts", "hard_fail",
            "FontAtlasRuntime::load_font_manifest (font_atlas_runtime.cpp:98-107,273)")
        if atlas:
            doc = load_json(src / "analysis/fonts/font_atlas_manifest.json")
            pages = doc.get("pages") or []
            declared = doc.get("page_count")
            total_declared = doc.get("total_page_bytes")
            total_actual = sum(int(p.get("bytes", 0)) for p in pages)
            if declared is not None and int(declared) != len(pages):
                self.failures.append(f"font atlas manifest page_count={declared} != pages len={len(pages)}")
            if total_declared is not None and int(total_declared) != total_actual:
                self.failures.append(
                    f"font atlas manifest total_page_bytes={total_declared} != sum(pages)={total_actual}")
            for page in pages:
                fn = norm_rel(str(page.get("file", "")))
                self.add("analysis/fonts/atlas/" + fn, int(page["bytes"]), page["sha256"],
                         "fonts_pages", "fidelity_required",
                         f"font_atlas_manifest.json pages[{page.get('index')}] (lazily read by FontAtlasRuntime::read_page_bytes)")
            self.sections["font_atlas"] = {
                "manifest_pages": len(pages),
                "page_count": declared,
                "total_page_bytes": total_actual,
                "pixel_format": doc.get("pixel_format"),
            }

        # 3. UI texture index.
        self.add_from_source(
            "analysis/ui/runtime/ui_texture_index.json", "ui", "hard_fail",
            "DgTextureLibrary::open index_path (runtime_engine.cpp:365-374)")
        self.add_from_source(
            "analysis/ui/runtime/p18_flow_bindings.json", "ui", "hard_fail",
            "UiFlowRuntime::load_bindings_file (runtime_engine.cpp:387-391)")
        self.add_from_source(
            "analysis/ui/widget_inventory.json", "ui", "fidelity_required",
            "WidgetCatalog::load_repo inventory (ui_catalog.cpp:277-279)")

        # 4. UI layouts: index -> 101 widget_output files + screens.json.
        idx_rel = "analysis/ui/layouts/index.json"
        idx_meta = self.add_from_source(
            idx_rel, "ui_layouts", "hard_fail",
            "WidgetCatalog::load_layouts index (ui_catalog.cpp:303-342; runtime_engine.cpp:383-385)")
        if idx_meta:
            idx_doc = load_json(src / idx_rel)
            pkgs = idx_doc.get("packages") or []
            scheme = idx_doc.get("schema")
            if scheme != "dgps4.ui_layout_index/1":
                self.failures.append(f"layouts index schema unexpected: {scheme!r}")
            layouts_dir = src / "analysis/ui/layouts"
            missing_widget_src = []
            for p in pkgs:
                wo = norm_rel(str(p.get("widget_output", "")))
                if not safe_rel(wo):
                    self.failures.append(f"layouts index unsafe widget_output: {wo!r}")
                    continue
                fp = layouts_dir / wo
                if not fp.is_file():
                    missing_widget_src.append("analysis/ui/layouts/" + wo)
                    self.source_missing.append("analysis/ui/layouts/" + wo)
                    continue
                self.add("analysis/ui/layouts/" + wo, fp.stat().st_size, sha256_file(fp),
                         "ui_layouts_widgets", "hard_fail",
                         f"layouts index widget_output asset={p.get('asset_name')} (WidgetCatalog::load_document)")
            self.sections["ui_layouts"] = {
                "schema": scheme,
                "packages": len(pkgs),
                "widget_outputs_required": len(pkgs) - len(missing_widget_src),
                "widget_outputs_missing_from_source": len(missing_widget_src),
            }
        self.add_from_source(
            "analysis/ui/layouts/screens.json", "ui_layouts", "fidelity_required",
            "WidgetCatalog::load_layouts screens.json (ui_catalog.cpp:344-381 warning-only)")

        # 5. Text / localization.
        for table in ("UI", "System"):
            self.add_from_source(
                f"analysis/gameplay/extracted/text/DA_LocalizeTextData_{table}.json",
                "localization", "fidelity_required",
                f"WidgetCatalog::load_repo load_text_tables UI/System (ui_catalog.cpp:281-284)")
        self.add_from_source(
            "analysis/gameplay/extracted/text/DA_LocalizeTextData_EndingCall.json",
            "localization", "optional",
            "ScoringUiBinder EndingCall extra table (scoring_ui.cpp:218-220; fallbacks if absent)")
        self.add_from_source(
            "data/localization/localization.json", "localization", "fidelity_required",
            "WidgetCatalog::load_repo combined localization (ui_catalog.cpp:286-289)")

        # 6. Story bundle.
        self.add_from_source(
            "analysis/gameplay/story_bundle.json", "story", "hard_fail",
            "ScriptLibrary::load_from_file story path (runtime_engine.cpp:421-429)")

        # 7. Audio cue manifest.
        self.add_from_source(
            "data/audio/audio_cue_manifest.json", "audio", "hard_fail",
            "CueManifest::loadFromFile audio manifest (runtime_engine.cpp:490-497)")

        # 8. Optional p44 navigation rules (geometric fallback if absent).
        nav_rel = "analysis/ui/inputs/p44/ui_nav_rules.json"
        nav_src = src / nav_rel
        if nav_src.is_file():
            self.add(nav_rel, nav_src.stat().st_size, sha256_file(nav_src),
                     "ui_optional_nav_rules", "optional",
                     "UiFlowRuntime geometric fallback if absent (ui_flow_runtime.cpp:693-709)")
            self.sections["ui_nav_rules"] = {"present_in_source": True}
        else:
            self.sections["ui_nav_rules"] = {"present_in_source": False}

        # 9. Video manifest candidates + payloads.
        prepared_rel = "analysis/video/prepared_movies_manifest.json"
        tree_prepared_path = src / prepared_rel
        prepared_path = tree_prepared_path
        override_info = None
        if self.prepared_manifest_arg:
            override_path = Path(self.prepared_manifest_arg).resolve()
            if not override_path.is_file():
                raise RuntimeError(f"override prepared movies manifest not found: {override_path}")
            prepared_path = override_path
            override_info = {
                "override": True,
                "override_name": override_path.name,
                "override_bytes": override_path.stat().st_size,
                "override_sha256": sha256_file(override_path),
                "source_tree_manifest_present": tree_prepared_path.is_file(),
                "source_tree_manifest_bytes": (
                    tree_prepared_path.stat().st_size if tree_prepared_path.is_file() else None),
                "source_tree_manifest_sha256": (
                    sha256_file(tree_prepared_path) if tree_prepared_path.is_file() else None),
            }
        if not prepared_path.is_file():
            self.source_missing.append(prepared_rel)
            raise RuntimeError(f"missing source prepared movies manifest: {prepared_path}")
        prepared = load_json(prepared_path)
        prepared_sha = sha256_file(prepared_path)
        prepared_bytes = prepared_path.stat().st_size
        self.source_inputs["prepared_movies_manifest"] = {
            "path": ("override:" + override_info["override_name"]) if override_info else prepared_rel,
            "bytes": prepared_bytes, "sha256": prepared_sha,
            "schema": prepared.get("schema"),
            "videos": len(prepared.get("videos") or []),
            "policy": (prepared.get("policy") if isinstance(prepared.get("policy"), str)
                       else (prepared.get("policy") or {}).get("name") if isinstance(prepared.get("policy"), dict)
                       else None),
        }
        if override_info:
            self.source_inputs["prepared_movies_manifest"]["override"] = override_info
        videos = prepared.get("videos") or []
        if prepared.get("schema") != "dgps4.prepared-movies.v1":
            self.failures.append(f"prepared movies manifest schema unexpected: {prepared.get('schema')!r}")
        if len(videos) != 85:
            self.failures.append(f"prepared movies manifest video count={len(videos)} expected 85")

        payload_vs_manifest = {"match": 0, "mismatch": 0, "mismatches": []}
        unmapped_payloads = []
        safe_rel_violations = []
        for vid in videos:
            rel = norm_rel(str(vid.get("output_relpath", "")))
            idx = vid.get("index")
            out = vid.get("output") or {}
            if not safe_rel(rel):
                safe_rel_violations.append({"index": idx, "output_relpath": rel})
                continue
            if vid.get("app0_path") != "/app0/" + rel:
                safe_rel_violations.append({"index": idx, "output_relpath": rel,
                                            "app0_path": vid.get("app0_path")})
            basename = rel.rsplit("/", 1)[-1]
            bundle_loose = loose_by_path.get("video/" + basename)
            manifest_out = {"bytes": out.get("bytes"), "sha256": out.get("sha256"),
                            "width": out.get("width"), "height": out.get("height")}
            if bundle_loose is None:
                unmapped_payloads.append({"index": idx, "path": rel})
                self.add(rel, int(out["bytes"]), out["sha256"], "movies_payload", "fidelity_required",
                         f"prepared movies manifest videos[index={idx}] output (no bundle loose match)")
                continue
            bundle_expected = {"bytes": bundle_loose.get("size"), "sha256": bundle_loose.get("sha256")}
            self.add(rel, int(bundle_expected["bytes"]), bundle_expected["sha256"],
                     "movies_payload", "fidelity_required",
                     f"bundle-uniform720-v2 loose entry video/{basename} (prepared manifest videos[index={idx}])")
            if (manifest_out["bytes"] == bundle_expected["bytes"]
                    and manifest_out["sha256"] == bundle_expected["sha256"]):
                payload_vs_manifest["match"] += 1
            else:
                payload_vs_manifest["mismatch"] += 1
                payload_vs_manifest["mismatches"].append({
                    "index": idx,
                    "path": rel,
                    "manifest_output": manifest_out,
                    "bundle_uniform720_payload": bundle_expected,
                    "bundle_meta": bundle_loose.get("meta"),
                })
        if safe_rel_violations:
            self.failures.append(
                f"prepared movies manifest has {len(safe_rel_violations)} output_relpath/app0_path violations")
        # Video manifest candidates resolved against the extract (set later);
        # deferred call is stored and invoked from verify().

        self.video = {
            "candidates": VIDEO_MANIFEST_CANDIDATES,
            "source_prepared_manifest": {"bytes": prepared_bytes, "sha256": prepared_sha},
            "prepared_video_count": len(videos),
            "payload_vs_manifest": payload_vs_manifest,
            "unmapped_payloads": unmapped_payloads,
            "safe_rel_violations": safe_rel_violations,
            "winner": None,
            "present_candidates": [],
        }

        # 10. Shaders (p92 7-shader manifest).
        if self.shader_manifest_arg:
            shader_manifest_path = Path(self.shader_manifest_arg)
            shader_manifest_rel = None
        else:
            shader_manifest_rel = None
            for cand in ("reports/evidence/p92/shader-manifest.json",
                         "analysis/rendering/p23_captures/shader_manifest_base.json"):
                if (src / cand).is_file():
                    shader_manifest_rel = cand
                    break
            if shader_manifest_rel is None:
                raise RuntimeError("no shader manifest found in source tree; pass --shader-manifest")
            shader_manifest_path = src / shader_manifest_rel
        if not shader_manifest_path.is_file():
            raise RuntimeError(f"shader manifest not found: {shader_manifest_path}")
        shader_doc = load_json(shader_manifest_path)
        self.source_inputs["shader_manifest"] = {
            "path": shader_manifest_rel or str(shader_manifest_path),
            "bytes": shader_manifest_path.stat().st_size,
            "sha256": sha256_file(shader_manifest_path),
            "shaders": len(shader_doc.get("shaders") or []),
        }
        shader_files = []
        for s in shader_doc.get("shaders") or []:
            fn = norm_rel(str(s.get("file", "")))
            if not safe_rel(fn):
                raise ValueError(f"unsafe shader file name: {fn!r}")
            tier = "hard_fail" if fn in GNM_INIT_SHADERS else "fidelity_required"
            basis = ("GNM device init load_stage (ps4_gnm_device_ps4.cpp:425-427)"
                     if fn in GNM_INIT_SHADERS else
                     "p28 GNM 7-shader set (p92 shader-manifest.json)")
            self.add("assets/shaders/" + fn, int(s["size"]), s["sha256"], "shaders", tier, basis)
            shader_files.append({"file": fn, "bytes": s.get("size"), "sha256": s.get("sha256"),
                                 "loaded_at_gnm_init": fn in GNM_INIT_SHADERS})
        self.sections["shaders"] = {"count": len(shader_files), "shaders": shader_files}
        if len(shader_files) != 7:
            self.failures.append(f"shader manifest has {len(shader_files)} shaders; p28 GNM set requires 7")

    # -- extract side ------------------------------------------------------
    @staticmethod
    def load_extract_manifest(path: Path, meta: dict):
        raw = load_json(path)
        files_in = raw.get("files") if isinstance(raw, dict) else raw
        if not isinstance(files_in, list):
            raise ValueError("extract manifest must be a list or {'files': [...]}")
        index = {}
        for item in files_in:
            rel = norm_rel(str(item["path"]))
            if not safe_rel(rel):
                raise ValueError(f"unsafe extract manifest path: {rel!r}")
            if rel in index:
                raise ValueError(f"duplicate path in extract manifest: {rel}")
            index[rel] = {"bytes": int(item["bytes"]), "sha256": str(item["sha256"]).lower()}
        meta["extract_source"] = {
            "kind": "manifest", "manifest_path": str(path),
            "manifest_sha256": sha256_file(path),
            "listed_root": raw.get("root") if isinstance(raw, dict) else None,
        }
        return index

    @staticmethod
    def hash_extract_root(root: Path, meta: dict):
        if not root.is_dir():
            raise ValueError(f"extract root is not a directory: {root}")
        index = {}
        for p in sorted(root.rglob("*")):
            if not p.is_file():
                continue
            rel = p.relative_to(root).as_posix()
            if not safe_rel(rel):
                raise ValueError(f"unsafe extracted path: {rel!r}")
            index[rel] = {"bytes": p.stat().st_size, "sha256": sha256_file(p)}
        meta["extract_source"] = {"kind": "root", "root": str(root), "file_count": len(index)}
        return index

    # -- verification ------------------------------------------------------
    def verify(self, extract: dict, source_meta: dict, require_payload_match: bool):
        # Resolve video manifest candidates against the extract now.
        present = [c for c in VIDEO_MANIFEST_CANDIDATES if c in extract]
        winner = present[0] if present else None
        self.video["present_candidates"] = present
        self.video["winner"] = winner
        pbytes = self.video["source_prepared_manifest"]["bytes"]
        psha = self.video["source_prepared_manifest"]["sha256"]
        if winner is None:
            self.failures.append(
                "no prepared-movies manifest candidate exists at /app0; ps4_entry resolve_movies_manifest() "
                "returns empty and runtime_engine video init fails: candidates=" + ", ".join(VIDEO_MANIFEST_CANDIDATES))
        else:
            self.add(winner, pbytes, psha, "video_manifest", "hard_fail",
                     f"ps4_entry.cpp resolve_movies_manifest() candidate #{VIDEO_MANIFEST_CANDIDATES.index(winner) + 1} "
                     "(selected by RuntimeEngine + Ps4RuntimePorts)")
        for other in present[1:]:
            if extract[other]["sha256"] != psha or extract[other]["bytes"] != pbytes:
                self.failures.append(
                    f"staged movies manifest candidate {other} differs from the expected prepared movies manifest "
                    f"({psha[:16]}, {pbytes} B)")
        if self.video["payload_vs_manifest"]["mismatch"]:
            msg = (f"staged movie payloads (bundle-uniform720-v2) differ from prepared_movies_manifest output "
                   f"sha256/bytes for {self.video['payload_vs_manifest']['mismatch']}/"
                   f"{self.video['payload_vs_manifest']['match'] + self.video['payload_vs_manifest']['mismatch']} entries "
                   f"(indices: {[m['index'] for m in self.video['payload_vs_manifest']['mismatches']]}); "
                   "VideoService preload does not verify output.sha256 (path+decoder only), metadata is stale for these")
            if require_payload_match:
                self.failures.append(msg)
            else:
                self.warnings.append(msg)
        if self.video["unmapped_payloads"]:
            self.warnings.append(
                f"{len(self.video['unmapped_payloads'])} movie payloads have no bundle loose entry; "
                "verified against prepared manifest output instead")

        results = []
        by_cat = OrderedDict()
        missing_req, missing_opt, mismatches, ok = [], [], [], 0
        for path, r in self.req.items():
            ext = extract.get(path)
            required = "optional" not in r.tiers
            rec = OrderedDict()
            rec["path"] = path
            rec["category"] = r.category
            rec["tier"] = r.tiers[0]
            rec["required"] = required
            rec["expected_bytes"] = r.bytes
            rec["expected_sha256"] = r.sha256
            rec["basis"] = r.bases
            if ext is None:
                status = "missing_required" if required else "missing_optional"
                rec["status"] = status
                rec["present"] = False
                if required:
                    missing_req.append(path)
                else:
                    missing_opt.append(path)
            else:
                rec["present"] = True
                rec["actual_bytes"] = ext["bytes"]
                rec["actual_sha256"] = ext["sha256"]
                if ext["bytes"] == r.bytes and ext["sha256"] == r.sha256:
                    status = "ok"
                    ok += 1
                else:
                    status = "mismatch"
                    mismatches.append({"path": path, "category": r.category, "tier": r.tiers[0],
                                       "basis": r.bases,
                                       "expected": {"bytes": r.bytes, "sha256": r.sha256},
                                       "actual": ext})
                rec["status"] = status
            if r.notes:
                rec["notes"] = r.notes
            results.append(rec)
            cat = by_cat.setdefault(r.category, OrderedDict(
                [("required", 0), ("optional", 0), ("ok", 0), ("missing", 0),
                 ("mismatch", 0), ("expected_bytes", 0)]))
            if required:
                cat["required"] += 1
                cat["expected_bytes"] += r.bytes
            else:
                cat["optional"] += 1
            if status == "ok":
                cat["ok"] += 1
            elif status in ("missing_required", "missing_optional"):
                cat["missing"] += 1
            elif status == "mismatch":
                cat["mismatch"] += 1

        if self.conflicts:
            for c in self.conflicts:
                self.failures.append(
                    f"conflicting expectations for {c['path']}: {c['existing']['sha256'][:12]} vs {c['conflicting']['sha256'][:12]}")
        if self.source_missing:
            self.failures.append(
                f"source tree is missing {len(self.source_missing)} required input files (e.g. {self.source_missing[:5]})")
        for p in missing_req[:50]:
            self.failures.append(f"missing required /app0 input: {p}")
        if len(missing_req) > 50:
            self.failures.append(f"... and {len(missing_req) - 50} more missing required inputs")
        for m in mismatches:
            self.failures.append(
                f"hash/size mismatch for {m['path']}: expected {m['expected']['bytes']}B "
                f"{m['expected']['sha256'][:16]} got {m['actual']['bytes']}B {m['actual']['sha256'][:16]}")

        # Extras summary (files in the extract not required by this contract).
        req_paths = set(self.req)
        extras = sorted(p for p in extract if p not in req_paths)
        top_all = Counter(p.split("/")[0] for p in extract)
        top_extras = Counter(p.split("/")[0] for p in extras)

        required_total = sum(1 for r in self.req.values() if "optional" not in r.tiers)
        optional_total = len(self.req) - required_total
        passed = not self.failures
        summary = OrderedDict([
            ("verdict", "PASS" if passed else "FAIL"),
            ("required_total", required_total),
            ("required_ok", sum(1 for x in results if x["required"] and x["status"] == "ok")),
            ("required_missing", len(missing_req)),
            ("required_mismatch", len([m for m in mismatches if m["tier"] != "optional"])),
            ("optional_total", optional_total),
            ("optional_present", sum(1 for x in results if not x["required"] and x["status"] == "ok")),
            ("optional_missing", len(missing_opt)),
            ("extract_files_total", len(extract)),
            ("extract_files_required_present", sum(1 for x in results if x["present"])),
            ("extract_files_extra", len(extras)),
            ("extract_top_level", dict(sorted(top_all.items()))),
            ("extract_extra_top_level", dict(sorted(top_extras.items()))),
            ("movie_manifest_payload_match", self.video["payload_vs_manifest"]["match"]),
            ("movie_manifest_payload_mismatch", self.video["payload_vs_manifest"]["mismatch"]),
            ("warnings", len(self.warnings)),
            ("failures", len(self.failures)),
        ])

        out = OrderedDict()
        out["schema"] = SCHEMA
        out["tool"] = "tools/ps4/p93/agent17/verify_app0_runtime_staging.py"
        out["summary"] = summary
        out["source_inputs"] = self.source_inputs
        out["sections"] = OrderedDict([
            ("assets_packs", self.sections.get("assets_packs")),
            ("assets_loose", self.sections.get("assets_loose")),
            ("font_atlas", self.sections.get("font_atlas")),
            ("ui_layouts", self.sections.get("ui_layouts")),
            ("ui_nav_rules", self.sections.get("ui_nav_rules")),
            ("video", self.video),
            ("shaders", self.sections.get("shaders")),
        ])
        out["categories"] = by_cat
        out["failures"] = self.failures
        out["warnings"] = self.warnings
        out["notes"] = [
            "Expected hashes for repo-committed analysis/data files are computed from --source-root; "
            "bundle assets come from analysis/bundle_v2/manifest.json (+ reference.json pins); "
            "shaders come from the p92 7-shader manifest; movie payloads are hashed against the "
            "bundle-uniform720-v2 loose entries declared by the same bundle manifest.",
            "tiers: hard_fail = runtime init fails when absent; fidelity_required = required by the "
            "full runtime staging contract (lazy load, render/text/data fidelity); optional = source "
            "code has an explicit fallback.",
        ]
        out["required_files"] = results
        out["extra_files"] = extras
        return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--source-root", required=True, help="candidate source tree checkout")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--extract-root", help="extracted /app0 uroot directory (hashed live)")
    g.add_argument("--extract-manifest", help="pre-hashed extract manifest JSON")
    ap.add_argument("--shader-manifest", default=None,
                    help="p92 shader-manifest.json path (default: reports/evidence/p92/shader-manifest.json "
                         "or analysis/rendering/p23_captures/shader_manifest_base.json in source root)")
    ap.add_argument("--prepared-movies-manifest", default=None,
                    help="override the expected uniform prepared_movies_manifest.json (e.g. the release's "
                         "canonical uniform720 manifest when the source tree still carries the stale "
                         "action-policy manifest); its sha256/bytes become the expected /app0 manifest")
    ap.add_argument("--allow-prepared-manifest-payload-mismatch", action="store_true",
                    help="downgrade prepared_movies_manifest output sha/bytes mismatches vs staged payloads "
                         "to a warning (default: failure; VideoService does not hash payloads so the "
                         "mismatch is silent at runtime)")
    ap.add_argument("--omit-file-lists", action="store_true",
                    help="omit the verbose required_files (351 rows) and extra_files lists from the JSON "
                         "evidence (summary/categories/sections/failures/warnings are kept)")
    ap.add_argument("--out", default=None, help="write JSON evidence to this path")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    source = Path(args.source_root).resolve()
    if not source.is_dir():
        print(f"error: source root not found: {source}", file=sys.stderr)
        return 1
    try:
        audit = StagingAudit(source, args.shader_manifest, args.prepared_movies_manifest)
        audit.derive()
        extract_meta = {}
        if args.extract_root:
            extract = audit.hash_extract_root(Path(args.extract_root).resolve(), extract_meta)
        else:
            extract = audit.load_extract_manifest(Path(args.extract_manifest).resolve(), extract_meta)
        out = audit.verify(extract, extract_meta,
                           not args.allow_prepared_manifest_payload_mismatch)
        out["extract_source"] = extract_meta["extract_source"]
        if args.omit_file_lists:
            for k in ("required_files", "extra_files"):
                out.pop(k, None)
            out["omitted_lists"] = ["required_files", "extra_files"]
    except Exception as exc:  # IO / schema / configuration error
        print(f"error: {exc}", file=sys.stderr)
        return 1

    text = json.dumps(out, indent=1, ensure_ascii=True) + "\n"
    if args.out:
        outp = Path(args.out)
        outp.parent.mkdir(parents=True, exist_ok=True)
        outp.write_text(text, encoding="utf-8", newline="\n")
    s = out["summary"]
    if not args.quiet:
        print(f"[{s['verdict']}] /app0 runtime staging: required={s['required_total']} "
              f"ok={s['required_ok']} missing={s['required_missing']} mismatch={s['required_mismatch']} "
              f"optional={s['optional_present']}/{s['optional_total']} "
              f"extract_files={s['extract_files_total']} warnings={s['warnings']} failures={s['failures']}")
        for cat, c in out["categories"].items():
            print(f"  {cat:20s} required={c['required']:3d} optional={c['optional']:2d} ok={c['ok']:3d} "
                  f"missing={c['missing']:2d} mismatch={c['mismatch']:2d} bytes={c['expected_bytes']}")
        v = out["sections"]["video"]
        if v:
            pvm = v["payload_vs_manifest"]
            print(f"  video_manifest winner={v['winner']} present_candidates={v['present_candidates']} "
                  f"payload_vs_manifest match={pvm['match']} mismatch={pvm['mismatch']}")
        for w in out["warnings"]:
            print(f"  warning: {w}")
        for f in out["failures"][:20]:
            print(f"  failure: {f}")
        if len(out["failures"]) > 20:
            print(f"  ... {len(out['failures']) - 20} more failures")
        if args.out:
            print(f"evidence: {args.out}")
    return 0 if out["summary"]["verdict"] == "PASS" else 2


if __name__ == "__main__":
    sys.exit(main())
